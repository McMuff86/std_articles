# Artikel-Generator (GUI)

Minimal Python tool to capture standard articles quickly.

- Start: `python app.py`
- Data file: `./data/articles.json`
- Fields: `id` (required, unique), `name` (required)
- Backup: `articles.bak.json`
- Dependencies: Python Stdlib (`tkinter`, `json`, `pathlib`)

## Usage
1. Enter the article number in "Artikelnummer (id)".
2. Enter the name in "Name".
3. Click "Speichern" or press Enter.
4. Status message shows success or error.

## Behavior
- Creates `./data/articles.json` on first save if missing.
- Prevents duplicate `id`.
- UTF-8 encoding; umlauts supported.
- Atomic save with backup file before overwrite.

## Structure
```
artikel_generator/
├─ app.py
├─ article_store.py
├─ data/
│  └─ articles.json
└─ README.md
```

## Example entries
- id: `pm-ei-kvz-hdf-2490-900-53`, name: `Rahmenkanteln mit HDF Deck`
- id: `pd-we-U570-vl`, name: `Standard Platte Weiss`
