from pathlib import Path
from unittest.mock import MagicMock, patch

from ebook_management.models import Book, Metadata
from ebook_management.importer import ImportResult, import_book


def _make_fake_calibre_mi(title, authors):
    """Stand-in for CalibreMetadata that the mock returns."""
    mi = MagicMock()
    mi.title = title
    mi.authors = authors
    return mi


@patch("ebook_management.importer._to_calibre_metadata")
def test_import_book_success(mock_to_calibre):
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book", author="Author", isbn="1234567890")

    mock_library = MagicMock()
    mock_library.add_books.return_value = ([1], [])
    mock_to_calibre.return_value = _make_fake_calibre_mi("Test Book", ["Author"])

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.SUCCESS
    mock_library.add_books.assert_called_once()


@patch("ebook_management.importer._to_calibre_metadata")
def test_import_book_duplicate(mock_to_calibre):
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book", author="Author", isbn="1234567890")

    mock_library = MagicMock()
    mock_library.add_books.return_value = ([], [("duplicate", {})])
    mock_to_calibre.return_value = _make_fake_calibre_mi("Test Book", ["Author"])

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.SKIPPED


@patch("ebook_management.importer._to_calibre_metadata")
def test_import_book_failure(mock_to_calibre):
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book")

    mock_library = MagicMock()
    mock_library.add_books.side_effect = RuntimeError("error")
    mock_to_calibre.return_value = _make_fake_calibre_mi("Test Book", ["Unknown"])

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.FAILED


@patch("ebook_management.importer._to_calibre_metadata")
def test_import_book_retries_on_error(mock_to_calibre):
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book")

    mock_library = MagicMock()
    mock_library.add_books.side_effect = [
        RuntimeError("transient error"),
        RuntimeError("transient error"),
        ([1], []),
    ]
    mock_to_calibre.return_value = _make_fake_calibre_mi("Test Book", ["Unknown"])

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.SUCCESS
    assert mock_library.add_books.call_count == 3


@patch("ebook_management.importer._to_calibre_metadata")
def test_import_book_exhausts_retries(mock_to_calibre):
    book = Book(path=Path("/tmp/test.epub"), format="epub", size=100, hash="abc")
    metadata = Metadata(title="Test Book")

    mock_library = MagicMock()
    mock_library.add_books.side_effect = RuntimeError("persistent error")
    mock_to_calibre.return_value = _make_fake_calibre_mi("Test Book", ["Unknown"])

    result = import_book(book, metadata, mock_library)
    assert result == ImportResult.FAILED
    assert mock_library.add_books.call_count == 3


@patch("ebook_management.importer._to_calibre_metadata")
def test_import_book_formats_path_correctly(mock_to_calibre):
    book = Book(path=Path("/tmp/test.PDF"), format="pdf", size=100, hash="abc")
    metadata = Metadata(title="T", author="A", isbn="1234567890")

    mock_library = MagicMock()
    mock_library.add_books.return_value = ([1], [])
    mock_to_calibre.return_value = _make_fake_calibre_mi("T", ["A"])

    import_book(book, metadata, mock_library)

    args = mock_library.add_books.call_args
    books_arg = args[0][0]
    mi, fmt_map = books_arg[0]
    assert fmt_map == {"PDF": "/tmp/test.PDF"}
