# ebook-management

Python CLI tool to recursively scan a folder for ebooks, extract/enrich metadata, import into a Calibre library, and export BibTeX.

## Prerequisites

- **Python 3.14+**
- **[Calibre](https://calibre-ebook.com/)** -- only required for real imports (dry-run works without it)
- **[uv](https://docs.astral.sh/uv/)** -- package manager and virtual environment tool

## Installation

```bash
git clone <repo-url> ebook_management
cd ebook_management
uv sync
```

Edit `config.toml` to point at your source folder and Calibre library (see Configuration below).

## Configuration

All settings live in `config.toml` at the project root. Five sections:

### `[paths]`

```toml
[paths]
source = "/mnt/d/Books"
library = "/mnt/d/Calibre_library"
```

| Key | Description |
|-----|-------------|
| `source` | Root folder scanned recursively for ebooks (read-only) |
| `library` | Path to your Calibre library folder (must exist for real imports) |

### `[formats]`

```toml
[formats]
include = ["epub", "pdf", "mobi", "azw3", "djvu", "fb2", "lit", "txt", "html"]
```

Case-insensitive list of file extensions. Files with other extensions are silently ignored.

### `[metadata]`

```toml
[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]
```

| Key | Description |
|-----|-------------|
| `isbn_scan_pages` | Pages scanned from the start of each PDF when searching for an ISBN |
| `critical_fields` | Fields that must be present for a book to be "ready" -- if any are missing after extraction, the enricher tries to download them from Calibre's metadata sources |

### `[logging]`

```toml
[logging]
level = "INFO"
file = "ebook_import.log"
```

Dual output: console at `level` (typically `INFO`) and a debug-level file log at `file`.

### `[bibtex]`

```toml
[bibtex]
enabled = true
# output_path = "/path/to/lib.bib"   # optional, defaults to {library}/lib.bib
```

| Key | Description |
|-----|-------------|
| `enabled` | Whether BibTeX export runs automatically after import |
| `output_path` | Where to write the `.bib` file; defaults to `lib.bib` inside your Calibre library |

## Usage

All commands run from the project root.

### Dry-run (safe, no Calibre needed)

```bash
uv run python -m ebook_management.main import --dry-run --verbose
```

Scans the source folder and reports what it *would* import without touching your Calibre library. With `--verbose`, each file is printed as it's scanned. Without it, a tqdm progress bar shows scan and import progress.

### Real import (requires Calibre)

From WSL2 (calibre must be installed in WSL):

```bash
uv run python -m ebook_management.main import
```

The tool automatically configures the Python path to find calibre's modules at `/usr/lib/calibre`. No `calibre-debug` wrapper needed.

From Windows (if Calibre is only installed natively):

```bash
calibre-debug -c "from ebook_management.main import app; app(['import'])"
```

### Progress display

In **normal mode** (default), tqdm progress bars show:
- File scanning with hash computation
- Book importing with live `imp`/`skip`/`fail` counters

In **verbose mode** (`-v`/`--verbose`), each file is printed individually.

### BibTeX export

BibTeX export runs automatically after import when `bibtex.enabled = true`. Override per-run:

```bash
uv run python -m ebook_management.main import --bibtex      # force on
uv run python -m ebook_management.main import --no-bibtex   # force off
```

Exports `@book{...}` entries using pybtex. Keys are auto-generated as `AuthorLastNameYearFirstWordOfTitle` (e.g., `Orwell1984Nineteen`), falling back to `book_<hash>` when author/title are missing.

### Check status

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

History is stored in `ebook_management/run_history.json` (written atomically via temp-file rename).

### All flags

| Flag | Description |
|------|-------------|
| `--force` | Re-import files even if they already exist in the Calibre library |
| `--dry-run` | Scan and report only -- no writes to Calibre or run history |
| `--verbose`, `-v` | Per-file detail output instead of tqdm progress bars |
| `--config <path>` | Path to a config file (default: `config.toml`) |
| `--bibtex` / `--no-bibtex` | Override the `bibtex.enabled` config setting |

## Pipeline

```
Scanner -> Metadata Extractor -> Enricher -> Importer -> BibTeX Export
```

1. **Scanner** (`scanner.py`) -- Recursively walks the source directory with `rglob`, filters by configured formats, and computes a SHA-256 hash for each file.

2. **Metadata Extractor** (`metadata.py`) -- Extracts title, author, ISBN, publisher, and publication date. EPUBs via ZIP+XML (OPF), PDFs via PyMuPDF4LLM (markdown text extraction) and fitz (structural metadata). ISBNs are validated (both ISBN-10 and ISBN-13 formats).

3. **Enricher** (`enricher.py`) -- If any `critical_fields` are missing after extraction, calls `library.download_metadata()` to fetch them from Calibre's configured metadata sources. Failures are silent -- original metadata is returned unchanged.

4. **Importer** (`importer.py`) -- Adds books via `library.add_books() [(calibre_mi, format_map)]` with retry logic (3 attempts, 2-second delay). Detects duplicates from Calibre's return value (`SKIPPED`) and handles transient failures with retries (`FAILED` on exhaustion).

5. **BibTeX Export** (`bibtex.py`) -- Generates `@book` entries using pybtex with auto-generated citation keys. Exports all successfully imported books to a `.bib` file.

## Architecture

```
ebook_management/
  main.py           # Typer CLI (import + status commands), run_history.json
  models.py         # Book and Metadata dataclasses
  config.py         # Config dataclass, TOML loader
  logging_setup.py  # Dual console (INFO) + file (DEBUG) handlers
  scanner.py        # Recursive rglob, format filter, SHA-256 hash
  metadata.py       # EPUB (ZIP+XML), PDF (PyMuPDF4LLM + fitz), ISBN validation
  enricher.py       # Calls library.download_metadata() for missing critical_fields
  importer.py       # Retry (3x, 2s delay), add_books() API, duplicate detection
  bibtex.py         # pybtex export: autogenerated keys, @book entries
```

## Running tests

```bash
uv run pytest tests/ -v
```

76 tests. All pipeline stages are mocked. Tests importing `calibre` use `@patch.dict("sys.modules", ...)` so they run without Calibre installed.

## Known limitations

- **WSL2 cross-filesystem I/O**: Scanning `/mnt/d/` from WSL2 goes through the 9P protocol, which is slower than native NTFS. Large libraries will be slow to scan.
- **PDF title/author from embedded metadata only**: Structural metadata (title, author) comes from the PDF's info dict, which many PDFs don't populate. ISBN scanning uses PyMuPDF4LLM's high-quality markdown extraction from the first few pages.
- **Per-book metadata enrichment**: `library.download_metadata()` is called individually per book -- large imports will be slow due to network round-trips.
