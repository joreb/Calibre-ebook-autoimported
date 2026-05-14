import hashlib
from pathlib import Path
from typing import Iterator, Set
from ebook_management.models import Book


def compute_hash(file_path: Path, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def filter_by_format(file_paths: list[Path], formats: Set[str]) -> list[Path]:
    lower_formats = {f.lower() for f in formats}
    return [p for p in file_paths if p.suffix.lstrip(".").lower() in lower_formats]


def scan_books(
    source: Path,
    formats: Set[str],
    library=None,
    force: bool = False,
    on_progress=None,
) -> Iterator[Book]:
    all_files = [p for p in source.rglob("*") if p.is_file()]
    supported = filter_by_format(all_files, formats)

    for i, file_path in enumerate(supported):
        if on_progress is not None:
            on_progress(i, len(supported), file_path)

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
