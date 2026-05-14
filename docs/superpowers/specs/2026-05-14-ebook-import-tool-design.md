# Ebook Import CLI Tool — Design Spec

**Date:** 2026-05-14
**Status:** Approved

## Overview

A Python CLI tool that recursively scans a source folder (`D:\Books`), extracts and enriches metadata, and imports books into a Calibre library (`D:\Calibre_library`) using `pycalibre`. The Calibre API is the source of truth wherever possible.

## Architecture

Pipeline architecture with four stages. Each stage is an independent, testable module.

```
[Scanner] → [Metadata Extractor] → [Metadata Enricher] → [Importer]
```

### Module map

```
ebook_management/
├── main.py              # CLI entry point (typer)
├── scanner.py           # File discovery + idempotency via Calibre
├── metadata.py          # Embedded metadata extraction + ISBN content parsing
├── enricher.py          # Calibre metadata download plugin wrapper
├── importer.py          # Calibre library import via pycalibre
├── models.py            # Book and Metadata dataclasses
├── config.py            # config.toml loading
└── logging_setup.py     # Logging configuration
```

| Module | Responsibility | Dependencies |
|--------|---------------|-------------|
| `main.py` | Typer CLI, wires pipeline, handles `--force`, `--dry-run`, `--verbose` | All modules |
| `scanner.py` | Walks source dir, yields file paths of supported formats, queries Calibre to skip existing books (unless `--force`) | `models.py`, pycalibre |
| `metadata.py` | Step 1: embedded metadata extraction (EPUB OPF, PDF XMP). Step 2: if ISBN missing, parse book content text for ISBN patterns. Returns Metadata with filled/missing field info | `models.py` |
| `enricher.py` | If critical fields missing: calls Calibre's metadata download plugins via pycalibre with ISBN (or title+author search as fallback). Returns enriched Metadata | `models.py`, pycalibre |
| `importer.py` | Takes file path + Metadata, adds to Calibre library via pycalibre | `models.py`, pycalibre |
| `models.py` | `Book` (path, format, size, hash) and `Metadata` (title, author, isbn, publisher, pub_date, cover_path, tags) dataclasses | None |
| `config.py` | Reads and validates `config.toml` | None |
| `logging_setup.py` | Configures Python logging (console + file) | None |

## Data Flow

```
Sources folder (D:\Books)
        │
        ▼
   [scanner.py]
   Walk tree recursively, filter by supported extensions
   For each file: compute SHA-256 hash
   Query Calibre library — skip if book already exists (unless --force)
        │
        ▼ Book(path, hash, format)
   [metadata.py]
   Step 1: Embedded extraction — EPUB→OPF, PDF→XMP/dc:*, MOBI→PDB header
           Populate Metadata(title, author, isbn, publisher, pub_date, ...)
   Step 2: If ISBN still missing — parse first N pages of book content
           Scan text for ISBN-10 (\d{9}[\dX]) and ISBN-13 (\d{13}) with checksum validation
   Result: Metadata with known and unknown fields
   Check: are title + author + isbn all present?
        │
        ├── Yes ──→ skip enrichment
        │
        └── No (critical fields missing)
                │
                ▼
           [enricher.py]
           If ISBN is known:
             → Call Calibre's metadata download plugins via pycalibre
             → Pass ISBN, Calibre queries its configured sources
           If ISBN is still unknown:
             → Try title+author search via Calibre's metadata plugins
           Merge results into Metadata
                │
                ▼
   [importer.py]
   Build Calibre entry from file path + resolved Metadata
   Add to library at D:\Calibre_library via pycalibre
   If success → log, record for status tracking
   If failure → log error, continue to next file
        │
        ▼
   Report summary: "Imported: N, Skipped: N, Failed: N"
```

## CLI Interface

Built with `typer`. One primary command + `status` subcommand.

```
$ ebook-mgmt import --help

Usage: ebook-mgmt import [OPTIONS]

  Scan D:\Books and import into the Calibre library.

Options:
  --force           Re-import all files, even previously imported ones
  --dry-run         Scan and report what would happen, don't modify anything
  --verbose, -v     Show per-file progress (default: summary only)
  --config PATH     Path to config.toml (default: ./config.toml)
```

```
$ ebook-mgmt status

  Last run:      2026-05-14 15:32
  Total imported: 1,247
  Total skipped:  38
  Total failed:   3

  Recent failures:
    2026-05-14  book.pdf     Corrupt file, no metadata extractable
    2026-05-12  scan_001.pdf Failed ISBN lookup, title too generic
    2026-05-10  thesis.epub  Calibre import error: database locked
```

**Output modes:**
- **Normal**: spinner + summary line at end
- **Verbose** (`-v`): one line per file, plus summary
- **Dry-run** (`--dry-run`): reads files for metadata but doesn't call Calibre write operations

## Configuration

`config.toml` at project root:

```toml
[paths]
source = "D:\\Books"
library = "D:\\Calibre_library"

[formats]
include = ["epub", "pdf", "mobi", "azw3", "djvu", "fb2", "lit", "txt", "html"]

[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]

[logging]
level = "INFO"
file = "ebook_import.log"
```

No API keys needed — Calibre's own plugin configuration handles credentials for metadata sources.

CLI flags (`--force`, `--dry-run`, `--verbose`, `--config`) override config values where applicable.

## Error Handling

### File-level errors (skip, log, continue)
| Situation | Action |
|-----------|--------|
| Unsupported format | Skip, log WARNING |
| File unreadable / corrupt | Skip, log ERROR |
| No metadata extractable after all attempts | Skip, log WARNING |

### Import-level errors (retry or skip)
| Situation | Action |
|-----------|--------|
| Calibre DB locked | Retry 3 times with 2s backoff, then skip |
| Duplicate in Calibre | Skip, log INFO |
| pycalibre unexpected error | Skip, log ERROR with traceback |

### Fatal errors (stop)
| Situation | Action |
|-----------|--------|
| `config.toml` missing or invalid | Exit with message |
| Source folder not found | Exit with message |
| Calibre library not found | Exit with message |

**Principles:**
- One bad file never stops the batch
- Every failure logged with file path and reason
- `status` command lets users review failures later

## Run History

The `status` command reads run history from `ebook_management/run_history.json`:

```json
{
  "last_run": "2026-05-14T15:32:00",
  "total_imported": 1247,
  "total_skipped": 38,
  "total_failed": 3,
  "recent_failures": [
    {
      "date": "2026-05-14T15:32:00",
      "file": "book.pdf",
      "reason": "Corrupt file, no metadata extractable"
    }
  ]
}
```

- Updated at the end of each `import` run
- `recent_failures` capped at 50 entries (FIFO)
- Written atomically (write to temp file, then rename)

## Testing

| Module | Type | What |
|--------|------|------|
| `models.py` | Unit | Dataclass construction, defaults |
| `config.py` | Unit (temp file) | Valid config, missing file, bad TOML |
| `scanner.py` | Unit (temp dir) | Format filtering, empty dirs |
| `metadata.py` | Unit (fixtures) | EPUB/PDF metadata extraction, ISBN regex parsing |
| `enricher.py` | Integration | Calibre metadata download (requires Calibre) |
| `importer.py` | Integration | Import to temp library, idempotency check (requires Calibre) |
| `main.py` | Smoke | `--help`, `--dry-run`, `status` run without crashing |

- `pytest` runner
- Small fixture files in `tests/fixtures/`
- Unit tests mock pycalibre, run without Calibre installed
- Integration tests skip with message if Calibre unavailable
- All tests use temp directories, never touch `D:\Books` or `D:\Calibre_library`

## Dependencies

- `pycalibre` — Calibre library interaction
- `typer` — CLI framework
- `pytest` — test runner (dev dependency)
- `pdfplumber` or `PyPDF2` — PDF text extraction for ISBN parsing

**from user**
## SOURCES OF TRUTH
- https://manual.calibre-ebook.com/develop.html#using-calibre-in-your-projects
- https://manual.calibre-ebook.com/develop.html#api-documentation-for-various-parts-of-calibre
- https://github.com/jgeldart/pycalibre/tree/main
- Do verify if these sources will help you  with  your job
