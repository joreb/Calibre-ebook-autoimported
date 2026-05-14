# Ebook Import CLI Tool — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a CLI tool that recursively scans `D:\Books`, extracts/enriches metadata, and imports books into a Calibre library at `D:\Calibre_library`.

**Architecture:** Pipeline of four stages (Scanner → Metadata Extractor → Enricher → Importer), each an independent testable module. CLI via typer with `import` and `status` commands. Calibre's `db_api` (`new_api`) is the primary interface for library operations; pycalibre supplements for search queries where convenient.

**Tech Stack:** Python 3.13, calibre (db_api + metadata plugins), pycalibre, typer, pytest, pdfplumber

**Design decision:** pycalibre's `Library` class lacks `add_books`, `add_format`, and metadata download plugin access. The importer and enricher use calibre's `db.new_api` directly. The scanner uses pycalibre for `find_books` queries where the higher-level API is more ergonomic.

**Run-time:** The tool is invoked via `calibre-debug` (or directly if calibre is importable), which bootstraps calibre's full Python environment.

---

## File Structure

```
ebook_management/
├── __init__.py           # Empty package init
├── models.py             # Book and Metadata dataclasses
├── config.py             # config.toml loading and validation
├── logging_setup.py      # Logging configuration
├── scanner.py            # File discovery + idempotency via Calibre
├── metadata.py           # Embedded metadata extraction + ISBN content parsing
├── enricher.py           # Calibre metadata download plugin wrapper
├── importer.py           # Calibre library import via pycalibre
└── main.py               # CLI entry point (typer)

config.toml               # User configuration at project root

tests/
├── __init__.py
├── fixtures/             # Small test epub/pdf files
├── test_models.py
├── test_config.py
├── test_scanner.py
├── test_metadata.py
├── test_enricher.py
├── test_importer.py
└── test_main.py
```

**Dependency order:** models (no deps) → config, logging_setup (no internal deps) → scanner (models) → metadata (models) → enricher (models) → importer (models) → main (all modules)

---

### Task 1: Project Scaffolding

**Files:**
- Create: `ebook_management/__init__.py`
- Create: `config.toml`
- Create: `tests/__init__.py`
- Modify: `pyproject.toml`

- [ ] **Step 1: Create package directory and init files**

```bash
mkdir -p ebook_management tests/fixtures
touch ebook_management/__init__.py
touch tests/__init__.py
```

- [ ] **Step 2: Create config.toml at project root**

Write `config.toml`:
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

- [ ] **Step 3: Update pyproject.toml with dependencies**

```bash
uv add typer pytest pdfplumber
```

- [ ] **Step 4: Move main.py into the package**

```bash
mv main.py ebook_management/main.py
```

Update `ebook_management/main.py` to:
```python
def main():
    print("Hello from ebook-management!")


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Verify structure**

```bash
python -c "import ebook_management; print('Package OK')"
```

Expected: prints "Package OK"

- [ ] **Step 6: Commit**

```bash
git add ebook_management/ config.toml tests/ pyproject.toml uv.lock
git commit -m "feat: scaffold project structure with config and dependencies"
```

---

### Task 2: Models (Book and Metadata dataclasses)

**Files:**
- Create: `ebook_management/models.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_models.py`:
```python
from pathlib import Path
from ebook_management.models import Book, Metadata


def test_book_construction():
    book = Book(
        path=Path("/tmp/test.epub"),
        format="epub",
        size=12345,
        hash="abc123def",
    )
    assert book.path == Path("/tmp/test.epub")
    assert book.format == "epub"
    assert book.size == 12345
    assert book.hash == "abc123def"


def test_metadata_defaults():
    m = Metadata()
    assert m.title is None
    assert m.author is None
    assert m.isbn is None
    assert m.publisher is None
    assert m.pub_date is None
    assert m.cover_path is None
    assert m.tags == []


def test_metadata_with_values():
    m = Metadata(
        title="Test Book",
        author="Jane Doe",
        isbn="978-3-16-148410-0",
        tags=["fiction", "sci-fi"],
    )
    assert m.title == "Test Book"
    assert m.author == "Jane Doe"
    assert m.isbn == "978-3-16-148410-0"
    assert m.tags == ["fiction", "sci-fi"]


def test_metadata_has_critical_fields_all_present():
    m = Metadata(title="Dune", author="Herbert", isbn="1234567890")
    assert m.has_critical_fields is True


def test_metadata_has_critical_fields_missing_isbn():
    m = Metadata(title="Dune", author="Herbert")
    assert m.has_critical_fields is False


def test_metadata_has_critical_fields_missing_title():
    m = Metadata(author="Herbert", isbn="1234567890")
    assert m.has_critical_fields is False


def test_metadata_has_critical_fields_all_none():
    m = Metadata()
    assert m.has_critical_fields is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_models.py -v`
Expected: all 7 tests FAIL with ModuleNotFoundError

- [ ] **Step 3: Write minimal implementation**

Write `ebook_management/models.py`:
```python
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Book:
    path: Path
    format: str
    size: int
    hash: str


@dataclass
class Metadata:
    title: Optional[str] = None
    author: Optional[str] = None
    isbn: Optional[str] = None
    publisher: Optional[str] = None
    pub_date: Optional[str] = None
    cover_path: Optional[str] = None
    tags: list[str] = field(default_factory=list)

    @property
    def has_critical_fields(self) -> bool:
        return bool(self.title and self.author and self.isbn)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_models.py -v`
Expected: all 7 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ebook_management/models.py tests/test_models.py
git commit -m "feat: add Book and Metadata dataclasses"
```

---

### Task 3: Configuration Loading (config.py)

**Files:**
- Create: `ebook_management/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_config.py`:
```python
import tempfile
from pathlib import Path
import pytest
from ebook_management.config import Config, load_config


VALID_TOML = """
[paths]
source = "D:\\\\Books"
library = "D:\\\\Calibre_library"

[formats]
include = ["epub", "pdf"]

[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]

[logging]
level = "INFO"
file = "ebook_import.log"
"""


def test_load_valid_config():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(VALID_TOML)
        f.flush()
        config = load_config(Path(f.name))
    Path(f.name).unlink()

    assert config.source == Path("D:/Books")
    assert config.library == Path("D:/Calibre_library")
    assert config.include_formats == ["epub", "pdf"]
    assert config.isbn_scan_pages == 5
    assert config.critical_fields == ["title", "author", "isbn"]
    assert config.log_level == "INFO"
    assert config.log_file == "ebook_import.log"


def test_load_config_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_config(Path("/nonexistent/config.toml"))


def test_load_config_bad_toml():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write("this is not valid toml {{{")
        f.flush()
        with pytest.raises(ValueError):
            load_config(Path(f.name))
    Path(f.name).unlink()


def test_load_config_missing_required_section():
    bad_toml = """
[paths]
source = "D:\\\\Books"
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(bad_toml)
        f.flush()
        with pytest.raises(ValueError):
            load_config(Path(f.name))
    Path(f.name).unlink()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_config.py -v`
Expected: all 4 tests FAIL with ModuleNotFoundError

- [ ] **Step 3: Write minimal implementation**

Write `ebook_management/config.py`:
```python
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    source: Path
    library: Path
    include_formats: list[str]
    isbn_scan_pages: int
    critical_fields: list[str]
    log_level: str
    log_file: str


def load_config(path: Path = Path("config.toml")) -> Config:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"Invalid TOML in config file: {e}") from e

    required_sections = ["paths", "formats", "metadata", "logging"]
    for section in required_sections:
        if section not in data:
            raise ValueError(f"Missing required section [{section}] in config")

    paths = data["paths"]
    formats = data["formats"]
    metadata = data["metadata"]
    logging_cfg = data["logging"]

    return Config(
        source=Path(paths["source"]),
        library=Path(paths["library"]),
        include_formats=formats["include"],
        isbn_scan_pages=metadata["isbn_scan_pages"],
        critical_fields=metadata["critical_fields"],
        log_level=logging_cfg["level"],
        log_file=logging_cfg["file"],
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_config.py -v`
Expected: all 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ebook_management/config.py tests/test_config.py
git commit -m "feat: add config.toml loader with validation"
```

---

### Task 4: Logging Setup

**Files:**
- Create: `ebook_management/logging_setup.py`

- [ ] **Step 1: Write the implementation**

Write `ebook_management/logging_setup.py`:
```python
import logging
from ebook_management.config import Config


def setup_logging(config: Config) -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, config.log_level.upper(), logging.INFO))

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    file_handler = logging.FileHandler(config.log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
```

- [ ] **Step 2: Quick smoke test**

Run:
```bash
python -c "
from pathlib import Path
from ebook_management.config import Config
from ebook_management.logging_setup import setup_logging
import logging

config = Config(
    source=Path('/tmp'),
    library=Path('/tmp'),
    include_formats=['epub'],
    isbn_scan_pages=5,
    critical_fields=['title'],
    log_level='DEBUG',
    log_file='/tmp/test_ebook_import.log',
)
setup_logging(config)
logging.getLogger(__name__).info('test message')
print('Logging OK')
"
```
Expected: prints "Logging OK"

- [ ] **Step 3: Commit**

```bash
git add ebook_management/logging_setup.py
git commit -m "feat: add logging configuration module"
```

---

### Task 5: Scanner (File Discovery + Idempotency)

**Files:**
- Create: `ebook_management/scanner.py`
- Create: `tests/test_scanner.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_scanner.py`:
```python
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import MagicMock
from ebook_management.scanner import scan_books, compute_hash, filter_by_format


def test_compute_hash_returns_sha256():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("hello world")
        f.flush()
        result = compute_hash(Path(f.name))
    Path(f.name).unlink()
    expected = hashlib.sha256(b"hello world").hexdigest()
    assert result == expected
    assert len(result) == 64


def test_filter_by_format_includes_supported():
    files = [
        Path("/tmp/a.epub"),
        Path("/tmp/b.pdf"),
        Path("/tmp/c.exe"),
        Path("/tmp/d.mobi"),
        Path("/tmp/e"),
    ]
    result = filter_by_format(files, {"epub", "pdf", "mobi"})
    assert len(result) == 3
    assert Path("/tmp/a.epub") in result
    assert Path("/tmp/c.exe") not in result


def test_filter_by_format_case_insensitive():
    files = [Path("/tmp/A.EPUB"), Path("/tmp/B.PDF")]
    result = filter_by_format(files, {"epub", "pdf"})
    assert len(result) == 2


def test_scan_books_yields_books_for_supported_files(tmp_path: Path):
    (tmp_path / "book1.epub").write_text("epub content")
    (tmp_path / "book2.pdf").write_text("pdf content")
    (tmp_path / "readme.txt").write_text("ignore me")
    (tmp_path / "subdir").mkdir()
    (tmp_path / "subdir" / "book3.mobi").write_text("mobi content")

    books = list(scan_books(
        source=tmp_path,
        formats={"epub", "pdf", "mobi"},
        library=None,
        force=False,
    ))

    assert len(books) == 3
    formats = {b.format for b in books}
    assert formats == {"epub", "pdf", "mobi"}


def test_scan_books_skips_existing_when_not_forced(tmp_path: Path):
    (tmp_path / "book1.epub").write_text("epub content")

    mock_library = MagicMock()
    mock_library.has_book.return_value = True

    books = list(scan_books(
        source=tmp_path,
        formats={"epub"},
        library=mock_library,
        force=False,
    ))

    assert len(books) == 0


def test_scan_books_force_ignores_existing(tmp_path: Path):
    (tmp_path / "book1.epub").write_text("epub content")

    mock_library = MagicMock()
    mock_library.has_book.return_value = True

    books = list(scan_books(
        source=tmp_path,
        formats={"epub"},
        library=mock_library,
        force=True,
    ))

    assert len(books) == 1


def test_scan_books_empty_directory(tmp_path: Path):
    books = list(scan_books(
        source=tmp_path,
        formats={"epub", "pdf"},
        library=None,
        force=False,
    ))
    assert books == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_scanner.py -v`
Expected: all 7 tests FAIL with ModuleNotFoundError

- [ ] **Step 3: Write minimal implementation**

Write `ebook_management/scanner.py`:
```python
import hashlib
from pathlib import Path
from typing import Iterator, Optional, Set
from ebook_management.models import Book


def compute_hash(file_path: Path) -> str:
    return hashlib.sha256(file_path.read_bytes()).hexdigest()


def filter_by_format(file_paths: list[Path], formats: Set[str]) -> list[Path]:
    lower_formats = {f.lower() for f in formats}
    return [p for p in file_paths if p.suffix.lstrip(".").lower() in lower_formats]


def scan_books(
    source: Path,
    formats: Set[str],
    library=None,
    force: bool = False,
) -> Iterator[Book]:
    all_files = [p for p in source.rglob("*") if p.is_file()]
    supported = filter_by_format(all_files, formats)

    for file_path in supported:
        book = Book(
            path=file_path,
            format=file_path.suffix.lstrip(".").lower(),
            size=file_path.stat().st_size,
            hash=compute_hash(file_path),
        )

        if not force and library is not None:
            if library.has_book(book):
                continue

        yield book
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_scanner.py -v`
Expected: all 7 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ebook_management/scanner.py tests/test_scanner.py
git commit -m "feat: add file scanner with format filtering and idempotency"
```

---

### Task 6: Metadata Extractor (Embedded + ISBN Parsing)

**Files:**
- Create: `ebook_management/metadata.py`
- Create: `tests/test_metadata.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_metadata.py`:
```python
import zipfile
from pathlib import Path
from ebook_management.models import Book, Metadata
from ebook_management.metadata import (
    extract_metadata,
    extract_isbn_from_text,
    validate_isbn_10,
    validate_isbn_13,
)


def make_minimal_epub(tmp_path: Path, title: str, creator: str, isbn: str | None = None) -> Path:
    container_xml = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

    isbn_meta = f'<dc:identifier id="isbn">{isbn}</dc:identifier>' if isbn else ""
    opf_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<package version="2.0" unique-identifier="bookid" xmlns="http://www.idpf.org/2007/opf"
         xmlns:dc="http://purl.org/dc/elements/1.1/">
  <metadata>
    <dc:title>{title}</dc:title>
    <dc:creator opf:role="aut">{creator}</dc:creator>
    {isbn_meta}
    <dc:identifier id="bookid">urn:uuid:test</dc:identifier>
  </metadata>
</package>"""

    epub_path = tmp_path / "test.epub"
    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr("META-INF/container.xml", container_xml)
        zf.writestr("content.opf", opf_content)
    return epub_path


def test_extract_metadata_from_epub(tmp_path: Path):
    epub_path = make_minimal_epub(tmp_path, "Test Title", "John Author", "978-3-16-148410-0")
    book = Book(path=epub_path, format="epub", size=1234, hash="abc")
    metadata = extract_metadata(book, isbn_scan_pages=5)
    assert metadata.title == "Test Title"
    assert metadata.author == "John Author"
    assert metadata.isbn == "978-3-16-148410-0"


def test_extract_metadata_from_epub_no_isbn(tmp_path: Path):
    epub_path = make_minimal_epub(tmp_path, "Title Only", "Some Author")
    book = Book(path=epub_path, format="epub", size=1234, hash="abc")
    metadata = extract_metadata(book, isbn_scan_pages=5)
    assert metadata.title == "Title Only"
    assert metadata.author == "Some Author"
    assert metadata.isbn is None


def test_extract_metadata_unsupported_format(tmp_path: Path):
    txt_file = tmp_path / "test.txt"
    txt_file.write_text("hello")
    book = Book(path=txt_file, format="txt", size=5, hash="abc")
    metadata = extract_metadata(book, isbn_scan_pages=5)
    assert metadata.title is None


def test_validate_isbn_10_valid():
    assert validate_isbn_10("0-306-40615-2") is True


def test_validate_isbn_10_invalid():
    assert validate_isbn_10("0-306-40615-9") is False
    assert validate_isbn_10("1234") is False


def test_validate_isbn_13_valid():
    assert validate_isbn_13("978-3-16-148410-0") is True


def test_validate_isbn_13_invalid():
    assert validate_isbn_13("978-3-16-148410-1") is False
    assert validate_isbn_13("1234") is False


def test_extract_isbn_from_text_finds_isbn_13():
    text = "This book has ISBN 978-3-16-148410-0 in the text."
    result = extract_isbn_from_text(text)
    assert result == "9783161484100"


def test_extract_isbn_from_text_finds_isbn_10():
    text = "ISBN 0-306-40615-2 is the identifier."
    result = extract_isbn_from_text(text)
    assert result == "0306406152"


def test_extract_isbn_from_text_no_isbn():
    text = "This text has no ISBN."
    result = extract_isbn_from_text(text)
    assert result is None


def test_extract_isbn_from_text_returns_first_valid():
    text = "ISBN 978-3-16-148410-0 and ISBN 978-0-123-45678-9"
    result = extract_isbn_from_text(text)
    assert result == "9783161484100"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_metadata.py -v`
Expected: all tests FAIL

- [ ] **Step 3: Write minimal implementation**

Write `ebook_management/metadata.py`:
```python
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from ebook_management.models import Book, Metadata


ISBN10_PATTERN = re.compile(r"\b\d{9}[\dX]\b")
ISBN13_PATTERN = re.compile(r"\b\d{13}\b")
ISBN_CLEAN = re.compile(r"[-\s]")


def validate_isbn_10(isbn: str) -> bool:
    digits = ISBN_CLEAN.sub("", isbn)
    if len(digits) != 10:
        return False
    total = sum((10 - i) * (10 if d == "X" else int(d)) for i, d in enumerate(digits))
    return total % 11 == 0


def validate_isbn_13(isbn: str) -> bool:
    digits = ISBN_CLEAN.sub("", isbn)
    if len(digits) != 13 or not digits.isdigit():
        return False
    total = sum((1 if i % 2 == 0 else 3) * int(d) for i, d in enumerate(digits))
    return total % 10 == 0


def extract_isbn_from_text(text: str) -> str | None:
    for pattern, validator in [
        (ISBN13_PATTERN, validate_isbn_13),
        (ISBN10_PATTERN, validate_isbn_10),
    ]:
        for match in pattern.finditer(text):
            candidate = match.group(0)
            if validator(candidate):
                return ISBN_CLEAN.sub("", candidate)
    return None


def _extract_epub_metadata(epub_path: Path) -> Metadata:
    with zipfile.ZipFile(epub_path) as zf:
        container = ElementTree.parse(zf.open("META-INF/container.xml"))
        ns = {"c": "urn:oasis:names:tc:opendocument:xmlns:container"}
        rootfile = container.find(".//c:rootfile", ns)
        opf_path = rootfile.get("full-path")

        opf = ElementTree.parse(zf.open(opf_path))
        opf_ns = {
            "dc": "http://purl.org/dc/elements/1.1/",
            "opf": "http://www.idpf.org/2007/opf",
        }

        title_el = opf.find(".//dc:title", opf_ns)
        creator_el = opf.find(".//dc:creator", opf_ns)
        title = title_el.text if title_el is not None else None
        author = creator_el.text if creator_el is not None else None
        isbn = None

        for identifier in opf.findall(".//dc:identifier", opf_ns):
            ident_text = identifier.text or ""
            if validate_isbn_13(ident_text) or validate_isbn_10(ident_text):
                isbn = ISBN_CLEAN.sub("", ident_text)
                break
            id_attr = identifier.get("id", "").lower()
            if "isbn" in id_attr:
                isbn = ISBN_CLEAN.sub("", ident_text)
                break

    return Metadata(title=title, author=author, isbn=isbn)


def _extract_pdf_metadata(pdf_path: Path) -> Metadata:
    try:
        import pdfplumber
    except ImportError:
        return Metadata()

    try:
        with pdfplumber.open(pdf_path) as pdf:
            info = pdf.metadata or {}
            return Metadata(
                title=info.get("Title"),
                author=info.get("Author"),
            )
    except Exception:
        return Metadata()


def extract_metadata(book: Book, isbn_scan_pages: int = 5) -> Metadata:
    if book.format == "epub":
        metadata = _extract_epub_metadata(book.path)
    elif book.format == "pdf":
        metadata = _extract_pdf_metadata(book.path)
    else:
        return Metadata()

    if metadata.isbn is None:
        text = _read_book_text(book, max_pages=isbn_scan_pages)
        if text:
            metadata.isbn = extract_isbn_from_text(text)

    return metadata


def _read_book_text(book: Book, max_pages: int = 5) -> str | None:
    if book.format == "pdf":
        try:
            import pdfplumber
            with pdfplumber.open(book.path) as pdf:
                pages = pdf.pages[:max_pages]
                return "\n".join(p.extract_text() or "" for p in pages)
        except Exception:
            return None
    if book.format == "txt":
        try:
            return book.path.read_text(encoding="utf-8", errors="ignore")[:10000]
        except Exception:
            return None
    return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_metadata.py -v`
Expected: all 11 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ebook_management/metadata.py tests/test_metadata.py
git commit -m "feat: add metadata extractor with EPUB/PDF parsing and ISBN detection"
```

---

### Task 7: Metadata Enricher (Calibre Metadata Plugins)

**Files:**
- Create: `ebook_management/enricher.py`
- Create: `tests/test_enricher.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_enricher.py`:
```python
from unittest.mock import MagicMock
from ebook_management.models import Metadata
from ebook_management.enricher import enrich_metadata, needs_enrichment


def test_needs_enrichment_all_present():
    m = Metadata(title="Dune", author="Herbert", isbn="1234567890")
    assert needs_enrichment(m, ["title", "author", "isbn"]) is False


def test_needs_enrichment_missing_isbn():
    m = Metadata(title="Dune", author="Herbert")
    assert needs_enrichment(m, ["title", "author", "isbn"]) is True


def test_needs_enrichment_missing_title():
    m = Metadata(author="Herbert", isbn="123")
    assert needs_enrichment(m, ["title", "author"]) is True


def test_needs_enrichment_all_none():
    m = Metadata()
    assert needs_enrichment(m, ["title", "author"]) is True


def test_enrich_metadata_does_nothing_when_no_enrichment_needed():
    m = Metadata(title="Dune", author="Herbert", isbn="1234567890")
    result = enrich_metadata(m, MagicMock(), ["title", "author", "isbn"])
    assert result is m


def test_enrich_metadata_skips_when_library_is_none():
    m = Metadata(title="Dune")
    result = enrich_metadata(m, None, ["title", "author", "isbn"])
    assert result is m


def test_enrich_metadata_attempts_isbn_lookup():
    m = Metadata(isbn="978-3-16-148410-0")

    mock_library = MagicMock()
    mock_library.download_metadata.return_value = Metadata(
        title="Found Title",
        author="Found Author",
        isbn="9783161484100",
        publisher="Test Publisher",
        tags=["test"],
    )

    result = enrich_metadata(m, mock_library, ["title", "author", "isbn"])
    assert result.title == "Found Title"
    assert result.author == "Found Author"


def test_enrich_metadata_merges_partial_results():
    m = Metadata(title="Original Title", isbn="978-3-16-148410-0")

    mock_library = MagicMock()
    mock_library.download_metadata.return_value = Metadata(
        author="Downloaded Author",
        publisher="Downloaded Publisher",
    )

    result = enrich_metadata(m, mock_library, ["title", "author", "isbn"])
    assert result.title == "Original Title"
    assert result.author == "Downloaded Author"
    assert result.publisher == "Downloaded Publisher"


def test_enrich_metadata_handles_download_failure():
    m = Metadata(isbn="978-3-16-148410-0")

    mock_library = MagicMock()
    mock_library.download_metadata.side_effect = RuntimeError("network error")

    result = enrich_metadata(m, mock_library, ["title", "author", "isbn"])
    assert result is m
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_enricher.py -v`
Expected: all 9 tests FAIL

- [ ] **Step 3: Write minimal implementation**

Write `ebook_management/enricher.py`:
```python
from ebook_management.models import Metadata


def needs_enrichment(metadata: Metadata, critical_fields: list[str]) -> bool:
    for field in critical_fields:
        if not getattr(metadata, field, None):
            return True
    return False


def enrich_metadata(metadata: Metadata, library, critical_fields: list[str]) -> Metadata:
    if not needs_enrichment(metadata, critical_fields):
        return metadata

    if library is None:
        return metadata

    try:
        downloaded = library.download_metadata(metadata)
        if downloaded is None:
            return metadata

        for field in [
            "title", "author", "isbn", "publisher",
            "pub_date", "cover_path", "tags",
        ]:
            downloaded_val = getattr(downloaded, field, None)
            existing_val = getattr(metadata, field, None)
            if not existing_val and downloaded_val:
                setattr(metadata, field, downloaded_val)

    except Exception:
        pass

    return metadata
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_enricher.py -v`
Expected: all 9 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ebook_management/enricher.py tests/test_enricher.py
git commit -m "feat: add metadata enricher via calibre metadata download"
```

---

### Task 8: Importer (Calibre Library Import)

**Files:**
- Create: `ebook_management/importer.py`
- Create: `tests/test_importer.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_importer.py`:
```python
from pathlib import Path
from unittest.mock import MagicMock
from ebook_management.models import Book, Metadata
from ebook_management.importer import import_book, ImportResult


class DuplicateError(Exception):
    pass


class DatabaseLockedError(Exception):
    pass


def test_import_book_success():
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book", author="Author", isbn="1234567890")

    mock_library = MagicMock()
    mock_library.add_book.return_value = 42

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.SUCCESS
    mock_library.add_book.assert_called_once()


def test_import_book_duplicate():
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book", author="Author", isbn="1234567890")

    mock_library = MagicMock()
    mock_library.add_book.side_effect = DuplicateError("already exists")

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.SKIPPED


def test_import_book_failure():
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book")

    mock_library = MagicMock()
    mock_library.add_book.side_effect = RuntimeError("database locked")

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.FAILED


def test_import_book_retries_on_lock():
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book")

    mock_library = MagicMock()
    mock_library.add_book.side_effect = [
        DatabaseLockedError("locked"),
        42,
    ]

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.SUCCESS
    assert mock_library.add_book.call_count == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_importer.py -v`
Expected: all 4 tests FAIL

- [ ] **Step 3: Write minimal implementation**

Write `ebook_management/importer.py`:
```python
import time
from enum import Enum, auto
from ebook_management.models import Book, Metadata


class ImportResult(Enum):
    SUCCESS = auto()
    SKIPPED = auto()
    FAILED = auto()


RETRY_MAX = 3
RETRY_DELAY = 2.0


class DatabaseLockedError(Exception):
    pass


class DuplicateError(Exception):
    pass


def import_book(book: Book, metadata: Metadata, library) -> ImportResult:
    for attempt in range(RETRY_MAX):
        try:
            library.add_book(book, metadata)
            return ImportResult.SUCCESS
        except DatabaseLockedError:
            if attempt < RETRY_MAX - 1:
                time.sleep(RETRY_DELAY)
                continue
            return ImportResult.FAILED
        except DuplicateError:
            return ImportResult.SKIPPED
        except Exception:
            return ImportResult.FAILED

    return ImportResult.FAILED
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_importer.py -v`
Expected: all 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ebook_management/importer.py tests/test_importer.py
git commit -m "feat: add calibre importer with retry and error handling"
```

---

### Task 9: CLI Wiring (main.py + run_history + status)

**Files:**
- Modify: `ebook_management/main.py`
- Create: `tests/test_main.py`

- [ ] **Step 1: Write the failing tests**

Write `tests/test_main.py`:
```python
import json
from pathlib import Path
from unittest.mock import patch
from typer.testing import CliRunner
from ebook_management.main import app
from ebook_management.config import Config


runner = CliRunner()


def _make_config(tmp_path: Path) -> Config:
    return Config(
        source=tmp_path / "source",
        library=tmp_path / "library",
        include_formats=["epub", "pdf"],
        isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"],
        log_level="WARNING",
        log_file=str(tmp_path / "test.log"),
    )


@patch("ebook_management.main.load_config")
def test_import_help(mock_load_config):
    result = runner.invoke(app, ["import", "--help"])
    assert result.exit_code == 0
    assert "--force" in result.stdout
    assert "--dry-run" in result.stdout
    assert "--verbose" in result.stdout


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
def test_import_dry_run_no_writes(
    mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()

    config = _make_config(tmp_path)
    mock_load_config.return_value = config
    mock_scan.return_value = []

    result = runner.invoke(app, ["import", "--dry-run", "--config", "fake.toml"])
    assert result.exit_code == 0
    mock_import.assert_not_called()


@patch("ebook_management.main.load_config")
def test_import_source_not_found(mock_load_config, tmp_path):
    config = Config(
        source=tmp_path / "nonexistent",
        library=tmp_path / "library",
        include_formats=["epub"],
        isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"],
        log_level="WARNING",
        log_file=str(tmp_path / "test.log"),
    )
    (tmp_path / "library").mkdir()
    mock_load_config.return_value = config

    result = runner.invoke(app, ["import", "--config", "fake.toml"])
    assert result.exit_code != 0
    assert "not found" in result.stdout.lower()


@patch("ebook_management.main.load_config")
def test_status_command_shows_history(mock_load_config, tmp_path):
    history = {
        "last_run": "2026-05-14T15:32:00",
        "total_imported": 10,
        "total_skipped": 2,
        "total_failed": 1,
        "recent_failures": [
            {
                "date": "2026-05-14T15:32:00",
                "file": "bad.pdf",
                "reason": "corrupt",
            }
        ],
    }
    history_path = tmp_path / "run_history.json"
    history_path.write_text(json.dumps(history))

    with patch("ebook_management.main.HISTORY_PATH", history_path):
        result = runner.invoke(app, ["status"])
        assert result.exit_code == 0
        assert "10" in result.stdout
        assert "bad.pdf" in result.stdout


@patch("ebook_management.main.load_config")
def test_status_no_history_yet(mock_load_config, tmp_path):
    history_path = tmp_path / "nonexistent.json"
    with patch("ebook_management.main.HISTORY_PATH", history_path):
        result = runner.invoke(app, ["status"])
        assert result.exit_code == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_main.py -v`
Expected: tests FAIL

- [ ] **Step 3: Write full CLI implementation**

Rewrite `ebook_management/main.py`:
```python
import json
from datetime import datetime, timezone
from pathlib import Path

import typer
from ebook_management.config import load_config
from ebook_management.logging_setup import setup_logging
from ebook_management.scanner import scan_books
from ebook_management.metadata import extract_metadata
from ebook_management.enricher import enrich_metadata
from ebook_management.importer import import_book, ImportResult

app = typer.Typer()
HISTORY_PATH = Path(__file__).parent / "run_history.json"
MAX_FAILURES = 50


def _load_history() -> dict:
    if HISTORY_PATH.exists():
        return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    return {}


def _save_history(
    imported: int,
    skipped: int,
    failed: int,
    failures: list[dict],
) -> None:
    existing = _load_history()
    all_failures = existing.get("recent_failures", []) + failures
    history = {
        "last_run": datetime.now(timezone.utc).isoformat(),
        "total_imported": imported + existing.get("total_imported", 0),
        "total_skipped": skipped + existing.get("total_skipped", 0),
        "total_failed": failed + existing.get("total_failed", 0),
        "recent_failures": all_failures[-MAX_FAILURES:],
    }
    tmp_path = HISTORY_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    tmp_path.rename(HISTORY_PATH)


@app.command()
def import_books(
    force: bool = typer.Option(False, "--force", help="Re-import all files"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Scan only, no writes"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Per-file progress"),
    config_path: Path = typer.Option(Path("config.toml"), "--config"),
):
    config = load_config(config_path)
    setup_logging(config)

    if not config.source.exists():
        typer.echo(f"Error: source folder not found: {config.source}", err=True)
        raise typer.Exit(code=1)

    if not dry_run and not config.library.exists():
        typer.echo(f"Error: calibre library not found: {config.library}", err=True)
        raise typer.Exit(code=1)

    if dry_run:
        library = None
    else:
        from calibre.library import db
        library = db(str(config.library)).new_api

    formats = set(config.include_formats)
    imported = 0
    skipped = 0
    failed = 0
    failures: list[dict] = []

    books = list(scan_books(config.source, formats, library, force))
    total = len(books)

    for i, book in enumerate(books):
        if verbose:
            typer.echo(f"[{i + 1}/{total}] {book.path.name}")

        metadata = extract_metadata(book, config.isbn_scan_pages)
        metadata = enrich_metadata(metadata, library, config.critical_fields)

        if dry_run:
            status = "would import" if metadata.has_critical_fields else "missing metadata"
            if verbose:
                typer.echo(f"  -> {status}")
            imported += 1
            continue

        result = import_book(book, metadata, library)
        if result == ImportResult.SUCCESS:
            imported += 1
        elif result == ImportResult.SKIPPED:
            skipped += 1
            if verbose:
                typer.echo("  -> skipped (already in library)")
        else:
            failed += 1
            failures.append({
                "date": datetime.now(timezone.utc).isoformat(),
                "file": str(book.path),
                "reason": "import failed",
            })
            if verbose:
                typer.echo("  -> FAILED")

    if not dry_run:
        _save_history(imported, skipped, failed, failures)

    typer.echo(f"Imported: {imported}, Skipped: {skipped}, Failed: {failed}")


@app.command()
def status():
    history = _load_history()
    if not history:
        typer.echo("No import history yet. Run 'import' first.")
        return

    typer.echo(f"  Last run:      {history.get('last_run', 'unknown')}")
    typer.echo(f"  Total imported: {history.get('total_imported', 0)}")
    typer.echo(f"  Total skipped:  {history.get('total_skipped', 0)}")
    typer.echo(f"  Total failed:   {history.get('total_failed', 0)}")

    failures = history.get("recent_failures", [])
    if failures:
        typer.echo("\n  Recent failures:")
        for f in failures[-5:]:
            typer.echo(f"    {f['date']}  {f['file']}  {f['reason']}")


if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_main.py -v`
Expected: all 5 tests PASS

- [ ] **Step 5: Verify CLI smoke test**

```bash
python -m ebook_management.main import --help
python -m ebook_management.main status
```

Expected: `import --help` shows options, `status` shows "No import history yet"

- [ ] **Step 6: Commit**

```bash
git add ebook_management/main.py tests/test_main.py
git commit -m "feat: wire up CLI with import and status commands"
```

---

### Task 10: End-to-End Integration & Final Review

- [ ] **Step 1: Run full test suite**

```bash
python -m pytest tests/ -v
```
Expected: all 33+ unit tests PASS

- [ ] **Step 2: Verify all imports**

```bash
python -c "
from ebook_management.config import load_config, Config
from ebook_management.models import Book, Metadata
from ebook_management.logging_setup import setup_logging
from ebook_management.scanner import scan_books, compute_hash, filter_by_format
from ebook_management.metadata import extract_metadata, validate_isbn_10, validate_isbn_13, extract_isbn_from_text
from ebook_management.enricher import enrich_metadata, needs_enrichment
from ebook_management.importer import import_book, ImportResult
print('All imports OK')
"
```
Expected: "All imports OK"

- [ ] **Step 3: Final commit**

```bash
git status
git add -A
git commit -m "chore: final integration checks"  # only if changes exist
```

---
