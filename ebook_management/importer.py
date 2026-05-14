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
