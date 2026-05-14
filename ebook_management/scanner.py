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
