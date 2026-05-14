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


def test_compute_hash_streaming_small_chunks():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("hello world")
        f.flush()
        result = compute_hash(Path(f.name), chunk_size=4)
    Path(f.name).unlink()
    expected = hashlib.sha256(b"hello world").hexdigest()
    assert result == expected
    assert len(result) == 64


def test_compute_hash_large_file():
    with tempfile.NamedTemporaryFile(mode="wb", suffix=".bin", delete=False) as f:
        f.write(b"A" * 200000)
        f.flush()
        result = compute_hash(Path(f.name), chunk_size=4096)
    Path(f.name).unlink()
    expected = hashlib.sha256(b"A" * 200000).hexdigest()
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
