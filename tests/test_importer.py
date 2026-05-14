from pathlib import Path
from unittest.mock import MagicMock
from ebook_management.models import Book, Metadata
from ebook_management.importer import (
    DatabaseLockedError,
    DuplicateError,
    ImportResult,
    import_book,
)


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
