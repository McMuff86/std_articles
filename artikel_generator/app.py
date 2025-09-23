"""
Tkinter GUI for the Article Generator.

Features:
- Two input fields: id, name
- Save button and Enter key to submit
- Inline validation with status label (success/error)
- Writes to ./data/articles.json using the storage utilities
"""

import tkinter as tk
from tkinter import ttk
import os
from pathlib import Path
import webbrowser
import webbrowser

from article_store import load_articles, save_articles, add_article, delete_article, update_article


DATA_PATH = Path(__file__).parent / "data" / "articles.json"


class ArticleApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Artikel-Generator")
        self.geometry("720x520")
        self.resizable(True, True)

        # Modern ttk theme (fallback if not available)
        try:
            style = ttk.Style()
            preferred_theme = "vista" if "vista" in style.theme_names() else "clam"
            style.theme_use(preferred_theme)
        except Exception:
            pass

        # State
        self.data = load_articles(DATA_PATH)
        self.is_edit_mode = False
        self.original_id_for_edit: str | None = None
        self._image_cache: dict[str, tk.PhotoImage] = {}
        self._placeholder_img = self._create_placeholder_image()

        # UI elements
        self._build_ui()

        # Key bindings
        self.bind("<Return>", lambda _e: self.on_save())

    def _build_ui(self) -> None:
        padding = {"padx": 12, "pady": 8}

        container = ttk.Frame(self)
        container.pack(fill=tk.BOTH, expand=True, **padding)

        # Grid weights for expansion
        container.grid_columnconfigure(0, weight=0)
        container.grid_columnconfigure(1, weight=1)
        container.grid_rowconfigure(7, weight=1)

        # ID row
        id_label = ttk.Label(container, text="Artikelnummer (id)")
        id_label.grid(row=0, column=0, sticky=tk.W)
        self.id_var = tk.StringVar()
        id_entry = ttk.Entry(container, textvariable=self.id_var)
        id_entry.grid(row=0, column=1, sticky=tk.EW)

        # Name row
        name_label = ttk.Label(container, text="Name")
        name_label.grid(row=1, column=0, sticky=tk.W)
        self.name_var = tk.StringVar()
        name_entry = ttk.Entry(container, textvariable=self.name_var)
        name_entry.grid(row=1, column=1, sticky=tk.EW)

        # Optional: Image path row
        image_label = ttk.Label(container, text="Bild (optional, Pfad/URL)")
        image_label.grid(row=2, column=0, sticky=tk.W)
        self.image_var = tk.StringVar()
        image_entry = ttk.Entry(container, textvariable=self.image_var)
        image_entry.grid(row=2, column=1, sticky=tk.EW)

        # Optional: CAD .3dm path row
        cad_label = ttk.Label(container, text="CAD (.3dm) (optional, Pfad/URL)")
        cad_label.grid(row=3, column=0, sticky=tk.W)
        self.cad_var = tk.StringVar()
        cad_entry = ttk.Entry(container, textvariable=self.cad_var)
        cad_entry.grid(row=3, column=1, sticky=tk.EW)

        # Action buttons row
        actions = ttk.Frame(container)
        actions.grid(row=4, column=1, sticky=tk.W, pady=(2, 0))
        save_btn = ttk.Button(actions, text="Speichern", command=self.on_save)
        save_btn.pack(side=tk.LEFT)
        edit_btn = ttk.Button(actions, text="Ändern", command=self.on_edit)
        edit_btn.pack(side=tk.LEFT, padx=(8, 0))
        open_img_btn = ttk.Button(actions, text="Bild öffnen", command=self.on_open_image)
        open_img_btn.pack(side=tk.LEFT, padx=(8, 0))
        open_cad_btn = ttk.Button(actions, text="CAD öffnen", command=self.on_open_cad)
        open_cad_btn.pack(side=tk.LEFT, padx=(8, 0))
        delete_btn = ttk.Button(actions, text="Löschen", command=self.on_delete)
        delete_btn.pack(side=tk.LEFT, padx=(8, 0))

        # Status label
        self.status_var = tk.StringVar(value="")
        self.status_label = ttk.Label(container, textvariable=self.status_var, foreground="#444")
        self.status_label.grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=(6, 0))

        # Search row
        search_label = ttk.Label(container, text="Suche (id oder Name)")
        search_label.grid(row=6, column=0, sticky=tk.W, pady=(8, 0))
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(container, textvariable=self.search_var)
        search_entry.grid(row=6, column=1, sticky=tk.EW, pady=(8, 0))
        self.search_var.trace_add("write", lambda *_: self._filter_and_show())

        # Treeview for articles list
        tree_container = ttk.Frame(container)
        tree_container.grid(row=7, column=0, columnspan=2, sticky=tk.NSEW, pady=(6, 0))
        tree_container.grid_columnconfigure(0, weight=1)
        tree_container.grid_rowconfigure(0, weight=1)

        # Desired column order: ID, Name, Image, CAD
        columns = ("id", "name", "image_path", "cad_3dm_path")
        self.tree = ttk.Treeview(tree_container, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="Name")
        self.tree.heading("image_path", text="Image")
        self.tree.heading("cad_3dm_path", text="CAD (.3dm)")
        self.tree.column("id", width=200, anchor=tk.W)
        self.tree.column("name", width=300, anchor=tk.W)
        self.tree.column("image_path", width=300, anchor=tk.W)
        self.tree.column("cad_3dm_path", width=300, anchor=tk.W)

        yscroll = ttk.Scrollbar(tree_container, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=yscroll.set)

        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        yscroll.grid(row=0, column=1, sticky=tk.NS)
        # Double-click opens image if present
        self.tree.bind("<Double-1>", lambda _e: self.on_open_image())

        # Initial population
        self._filter_and_show()

        # Focus first field
        id_entry.focus_set()

    def set_status(self, message: str, is_error: bool = False) -> None:
        self.status_var.set(message)
        self.status_label.configure(foreground=("#b00020" if is_error else "#006400"))

    def on_save(self) -> None:
        article_id = self.id_var.get()
        name = self.name_var.get()
        image_path = self.image_var.get() if hasattr(self, "image_var") else ""
        cad_path = self.cad_var.get() if hasattr(self, "cad_var") else ""

        if self.is_edit_mode and self.original_id_for_edit:
            ok, msg = update_article(
                self.data,
                self.original_id_for_edit,
                article_id,
                name,
                image_path or None,
                cad_path or None,
            )
        else:
            ok, msg = add_article(self.data, article_id, name, image_path or None, cad_path or None)
        if not ok:
            self.set_status(msg, is_error=True)
            return

        try:
            save_articles(DATA_PATH, self.data)
        except Exception as exc:
            self.set_status(f"Save failed: {exc}", is_error=True)
            return

        # Success: clear inputs, reset edit mode and inform the user
        self.id_var.set("")
        self.name_var.set("")
        if hasattr(self, "image_var"):
            self.image_var.set("")
        if hasattr(self, "cad_var"):
            self.cad_var.set("")
        if self.is_edit_mode:
            self.set_status("Updated successfully.", is_error=False)
        else:
            self.set_status("Saved successfully.", is_error=False)
        self.is_edit_mode = False
        self.original_id_for_edit = None

        # Refresh list view to include the newly added article
        self._filter_and_show()

    def on_delete(self) -> None:
        """Delete the currently selected item in the list (by id)."""
        if not hasattr(self, "tree"):
            return
        selection = self.tree.selection()
        if not selection:
            self.set_status("Select an item to delete.", is_error=True)
            return
        values = self.tree.item(selection[0], "values")
        if not values:
            self.set_status("Invalid selection.", is_error=True)
            return
        article_id = values[0]

        ok, msg = delete_article(self.data, article_id)
        if not ok:
            self.set_status(msg, is_error=True)
            return

        try:
            save_articles(DATA_PATH, self.data)
        except Exception as exc:
            self.set_status(f"Delete failed: {exc}", is_error=True)
            return

        self.set_status("Deleted successfully.", is_error=False)
        self._filter_and_show()

    def on_edit(self) -> None:
        """Load selected item into input fields for editing."""
        if not hasattr(self, "tree"):
            return
        selection = self.tree.selection()
        if not selection:
            self.set_status("Select an item to edit.", is_error=True)
            return
        values = self.tree.item(selection[0], "values")
        if not values:
            self.set_status("Invalid selection.", is_error=True)
            return
        # Map by column name for robustness
        col_names = list(self.tree["columns"])  # [id, name, image_path, cad_3dm_path]
        row = {name: (values[idx] if idx < len(values) else "") for idx, name in enumerate(col_names)}
        self.original_id_for_edit = str(row.get("id", ""))
        self.is_edit_mode = True
        self.id_var.set(str(row.get("id", "")))
        self.name_var.set(str(row.get("name", "")))
        if hasattr(self, "image_var"):
            self.image_var.set(str(row.get("image_path", "")))
        if hasattr(self, "cad_var"):
            self.cad_var.set(str(row.get("cad_3dm_path", "")))
        self.set_status("Loaded for editing.", is_error=False)
        # Focus first field for quick editing
        try:
            self.focus_force()
        except Exception:
            pass

    def _filter_and_show(self) -> None:
        """Filter articles by the search query and show them in the treeview."""
        query = (self.search_var.get() if hasattr(self, "search_var") else "").strip().lower()
        articles = list(self.data.get("articles", []))

        # Sort by id for stable ordering
        articles.sort(key=lambda a: str(a.get("id", "")).lower())

        if query:
            def matches(item: dict) -> bool:
                id_val = str(item.get("id", "")).lower()
                name_val = str(item.get("name", "")).lower()
                return query in id_val or query in name_val
            filtered = [it for it in articles if matches(it)]
        else:
            filtered = articles

        # Replace tree items
        if hasattr(self, "tree"):
            for iid in self.tree.get_children():
                self.tree.delete(iid)
            for item in filtered:
                self.tree.insert(
                    "",
                    tk.END,
                    values=(
                        item.get("id", ""),
                        item.get("name", ""),
                        item.get("image_path", ""),
                        item.get("cad_3dm_path", ""),
                    ),
                )

    def _create_placeholder_image(self) -> tk.PhotoImage:
        """Create a small placeholder image to use when no image is available."""
        img = tk.PhotoImage(width=48, height=32)
        # Fill with light gray background
        img.put("#dddddd", to=(0, 0, 48, 32))
        # Draw a darker border
        img.put("#aaaaaa", to=(0, 0, 47, 1))
        img.put("#aaaaaa", to=(0, 31, 47, 32))
        img.put("#aaaaaa", to=(0, 0, 1, 31))
        img.put("#aaaaaa", to=(47, 0, 48, 31))
        return img

    # _resolve_photo removed in favor of explicit open-image action

    def on_open_image(self) -> None:
        """Open the image for the selected row, if available.

        - PNG/GIF: show in a simple Toplevel viewer
        - http/https: open in default browser
        - Other local types: open via default associated app (Windows)
        """
        if not hasattr(self, "tree"):
            return
        selection = self.tree.selection()
        if not selection:
            self.set_status("Select an item with an image.", is_error=True)
            return
        values = self.tree.item(selection[0], "values")
        if not values:
            self.set_status("Invalid selection.", is_error=True)
            return
        col_names = list(self.tree["columns"])  # [image_path, id, name, cad_3dm_path]
        row = {name: (values[idx] if idx < len(values) else "") for idx, name in enumerate(col_names)}
        path_val = str(row.get("image_path", "")).strip()
        if not path_val:
            self.set_status("No image path for this item.", is_error=True)
            return
        # URL: open in browser
        if path_val.lower().startswith("http://") or path_val.lower().startswith("https://"):
            try:
                webbrowser.open(path_val)
                self.set_status("Opened image URL.", is_error=False)
            except Exception as exc:
                self.set_status(f"Open failed: {exc}", is_error=True)
            return
        # Resolve local path
        candidate = Path(__file__).parent / path_val if not os.path.isabs(path_val) else Path(path_val)
        if not candidate.exists():
            self.set_status("Image file not found.", is_error=True)
            return
        ext = candidate.suffix.lower()
        if ext in {".png", ".gif"}:
            try:
                img = tk.PhotoImage(file=str(candidate))
                viewer = tk.Toplevel(self)
                viewer.title(str(candidate.name))
                lbl = ttk.Label(viewer, image=img)
                lbl.image = img  # keep reference
                lbl.pack()
                self.set_status("Image opened.", is_error=False)
            except Exception as exc:
                self.set_status(f"Open failed: {exc}", is_error=True)
        else:
            try:
                os.startfile(str(candidate))  # Windows default app
                self.set_status("Image opened in default app.", is_error=False)
            except Exception as exc:
                self.set_status(f"Open failed: {exc}", is_error=True)

    def on_open_cad(self) -> None:
        """Open the CAD (.3dm) file for the selected row using the default app or URL."""
        if not hasattr(self, "tree"):
            return
        selection = self.tree.selection()
        if not selection:
            self.set_status("Select an item with a CAD path.", is_error=True)
            return
        values = self.tree.item(selection[0], "values")
        if not values:
            self.set_status("Invalid selection.", is_error=True)
            return
        col_names = list(self.tree["columns"])  # [id, name, image_path, cad_3dm_path]
        row = {name: (values[idx] if idx < len(values) else "") for idx, name in enumerate(col_names)}
        path_val = str(row.get("cad_3dm_path", "")).strip()
        if not path_val:
            self.set_status("No CAD path for this item.", is_error=True)
            return
        if path_val.lower().startswith("http://") or path_val.lower().startswith("https://"):
            try:
                webbrowser.open(path_val)
                self.set_status("Opened CAD URL.", is_error=False)
            except Exception as exc:
                self.set_status(f"Open failed: {exc}", is_error=True)
            return
        candidate = Path(__file__).parent / path_val if not os.path.isabs(path_val) else Path(path_val)
        if not candidate.exists():
            self.set_status("CAD file not found.", is_error=True)
            return
        try:
            os.startfile(str(candidate))
            self.set_status("CAD opened in default app.", is_error=False)
        except Exception as exc:
            self.set_status(f"Open failed: {exc}", is_error=True)


if __name__ == "__main__":
    app = ArticleApp()
    app.mainloop()


