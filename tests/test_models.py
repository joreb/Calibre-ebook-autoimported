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
