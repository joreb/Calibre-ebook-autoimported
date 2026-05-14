# ebook-management

Python CLI tool to recursively scan a folder for ebooks, extract/enrich metadata, import into a Calibre library, and export BibTeX.

## Prerequisites

- **Python 3.13+** (the `pyproject.toml` requires `>=3.14`, but the tool works on 3.13 as well)
- **[Calibre](https://calibre-ebook.com/)** -- only required for real imports (dry-run works without it)
- **[uv](https://docs.astral.sh/uv/)** -- package manager and virtual environment tool

## Installation

```bash
git clone <repo-url> ebook_management
cd ebook_management
uv sync
```

Then edit `config.toml` to point at your source folder and Calibre library (see Configuration below).

## Configuration

All settings live in `config.toml` at the project root. There are five sections:

### `[paths]`

```toml
[paths]
source = "/mnt/d/Books"
library = "/mnt/d/Calibre_library"
```

| Key | Description |
|-----|-------------|
| `source` | Root folder scanned recursively for ebooks (read-only; never modified) |
| `library` | Path to your Calibre library folder (must exist for real imports) |

### `[formats]`

```toml
[formats]
include = ["epub", "pdf", "mobi", "azw3", "djvu", "fb2", "lit", "txt", "html"]
```

Case-insensitive list of file extensions to scan. Files with other extensions are silently ignored.

### `[metadata]`

```toml
[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]
```

| Key | Description |
|-----|-------------|
| `isbn_scan_pages` | Number of pages to scan from the beginning of each PDF when searching for an ISBN |
| `critical_fields` | Fields that must be present for a book to be considered "ready" -- if any are missing after extraction, the enricher will attempt to download them from Calibre's metadata sources |

### `[logging]`

```toml
[logging]
level = "INFO"
file = "ebook_import.log"
```

Produces dual output: console at `level` (typically `INFO`) and a debug-level file log at `file`.

### `[bibtex]`

```toml
[bibtex]
enabled = true
# output_path = "/path/to/lib.bib"   # optional, defaults to {library}/lib.bib
```

| Key | Description |
|-----|-------------|
| `enabled` | Whether BibTeX export runs automatically after import (`true`/`false`) |
| `output_path` | Where to write the `.bib` file; defaults to `lib.bib` inside your Calibre library folder |

## Usage

Run all commands from the project root (`/mnt/d/Work/Github/ebook_management`).

### Dry-run (safe, works anywhere, no Calibre needed)

Scans the source folder and reports what it *would* import, without touching your Calibre library:

```bash
uv run python -m ebook_management.main import --dry-run --verbose
```

With `--verbose`, each file is printed as it is scanned. Without it, you get a progress counter every 50 files.

### Real import (requires Calibre)

Real imports must run inside Calibre's Python environment so the `calibre.library.db` module is available. From a **Windows terminal** (not WSL):

```bash
calibre-debug -c "from ebook_management.main import app; app(['import'])"
```

You can also pass flags inside the list:

```bash
calibre-debug -c "from ebook_management.main import app; app(['import', '--verbose', '--force'])"
```

### BibTeX export

BibTeX export runs automatically after import when `bibtex.enabled = true` in `config.toml`. You can also control it explicitly:

```bash
# Force BibTeX export on
uv run python -m ebook_management.main import --dry-run --bibtex

# Suppress BibTeX export
uv run python -m ebook_management.main import --no-bibtex
```

Output is written to the path configured in `[bibtex].output_path` (defaults to `{library}/lib.bib`). Entries use auto-generated BibTeX keys in the format `AuthorLastNameYearFirstWordOfTitle` (e.g., `Orwell1984Nineteen`).

### Check status

View cumulative import history and recent failures:

```bash
uv run python -m ebook_management.main status
```

Example output:

```
  Last run:      2026-05-15T14:30:00+00:00
  Total imported: 127
  Total skipped:  43
  Total failed:   2

  Recent failures:
    2026-05-15T14:30:00+00:00  /mnt/d/Books/broken.epub  import failed
```

History is stored in `ebook_management/run_history.json` (written atomically to prevent corruption).

### All flags

| Flag | Description |
|------|-------------|
| `--force` | Re-import files even if they already exist in the Calibre library |
| `--dry-run` | Scan and report only -- no writes to Calibre or run history |
| `--verbose`, `-v` | Print per-file progress during scanning and import |
| `--config <path>` | Path to a config file (default: `config.toml`) |
| `--bibtex` / `--no-bibtex` | Override the `bibtex.enabled` config setting for this run |

## How it works

```
Scanner -> Metadata Extractor -> Enricher -> Importer -> BibTeX Export
```

1. **Scanner** (`scanner.py`) -- Recursively walks the source directory with `rglob`, filters by configured formats, computes a SHA-256 hash for each file, and skips books already known to the Calibre library (unless `--force` is set).

2. **Metadata Extractor** (`metadata.py`) -- Extracts title, author, ISBN, publisher, and publication date from each book. EPUBs are parsed via ZIP+XML (OPF); PDFs are scanned with pdfplumber; ISBNs are validated (both ISBN-10 and ISBN-13).

3. **Enricher** (`enricher.py`) -- If any `critical_fields` (title, author, ISBN) are missing after extraction, calls `library.download_metadata()` to fetch them from Calibre's configured metadata sources. Failures are silent -- the original metadata is returned unchanged.

4. **Importer** (`importer.py`) -- Adds each book to the Calibre library with retry logic (3 attempts, 2-second delay). Handles `DatabaseLockedError` (retries), `DuplicateError` (skips), and general errors (logs failure).

5. **BibTeX Export** (`bibtex.py`) -- Generates `@book` entries using pybtex with auto-generated keys (`AuthorYearTitle`). Exports to a `.bib` file after a successful import.

### Data model

- **Book** (`models.py`): `path`, `format`, `size`, `hash`
- **Metadata** (`models.py`): `title`, `author`, `isbn`, `publisher`, `pub_date`, `cover_path`, `tags`

## Running tests

```bash
uv run pytest tests/ -v
```

All pipeline stages (scanner, metadata extractor, enricher, importer, bibtex exporter) are mocked in integration tests. Tests that reach code paths importing `calibre` use `@patch.dict("sys.modules", ...)` to stub the module, so they run anywhere without Calibre installed.

Linting:

```bash
uv run ruff check .
```

## Known limitations

- **Real imports require `calibre-debug`**: The `calibre.library.db` module is only available inside Calibre's embedded Python. Dry-runs work from anywhere, but actual imports must be launched via `calibre-debug` from a Windows terminal.
- **WSL2 cross-filesystem I/O**: Scanning `/mnt/d/Books` from WSL2 goes through the 9P network filesystem layer, which is significantly slower than native NTFS access. Large libraries will be slow to scan from WSL. Consider running real imports directly from Windows.
- **EPUB-only ISBN extraction from OPF**: Full OPF metadata parsing is only implemented for EPUB files. PDF ISBN extraction relies on text scanning (`isbn_scan_pages` from the beginning of the file), which may miss ISBNs embedded deeper in the document or encoded in non-text formats.
- **pycalibre lacks `add_books`/`add_format`**: These APIs are not exposed by pycalibre, so the tool uses Calibre's `db_api` directly for import operations.
