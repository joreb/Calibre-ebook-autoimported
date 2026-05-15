import time
from enum import Enum, auto

from ebook_management.models import Book, Metadata


class ImportResult(Enum):
    SUCCESS = auto()
    SKIPPED = auto()
    FAILED = auto()


RETRY_MAX = 3
RETRY_DELAY = 2.0


def _to_calibre_metadata(metadata: Metadata):
    from calibre.ebooks.metadata.book.base import Metadata as CalibreMetadata

    title = metadata.title or "Unknown"
    authors = [metadata.author] if metadata.author else ["Unknown"]
    mi = CalibreMetadata(title, authors)
    if metadata.isbn:
        mi.isbn = metadata.isbn
    if metadata.publisher:
        mi.publisher = metadata.publisher
    if metadata.pub_date:
        mi.pubdate = metadata.pub_date
    if metadata.tags:
        mi.tags = metadata.tags
    return mi


def import_book(book: Book, metadata: Metadata, library) -> ImportResult:
    calibre_mi = _to_calibre_metadata(metadata)
    format_map = {book.format.upper(): str(book.path)}

    for attempt in range(RETRY_MAX):
        try:
            ids, duplicates = library.add_books(
                [(calibre_mi, format_map)],
                add_duplicates=True,
            )
            if ids:
                return ImportResult.SUCCESS
            if duplicates:
                return ImportResult.SKIPPED
            return ImportResult.FAILED
        except Exception:
            if attempt < RETRY_MAX - 1:
                time.sleep(RETRY_DELAY)
            else:
                return ImportResult.FAILED

    return ImportResult.FAILED
