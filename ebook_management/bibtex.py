import re
from pathlib import Path
from ebook_management.models import Book, Metadata


def bibtex_escape(text: str) -> str:
    return "{" + text + "}"


def _sanitize_key(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9-]", "", text)


def _make_entry_key(metadata: Metadata, book: Book) -> str:
    if metadata.author and metadata.title:
        author_last = metadata.author.strip().split()[-1]
        year = ""
        if metadata.pub_date:
            m = re.search(r"\d{4}", metadata.pub_date)
            if m:
                year = m.group(0)
        title_first = metadata.title.strip().split()[0]
        key = _sanitize_key(author_last + year + title_first)
        if key:
            return key
    return f"book_{book.hash[:8]}"


def format_single_entry(metadata: Metadata, book: Book) -> str:
    entry_key = _make_entry_key(metadata, book)
    lines = [f"@book{{{entry_key},"]

    if metadata.title:
        lines.append(f"  title = {{{bibtex_escape(metadata.title)}}},")
    if metadata.author:
        lines.append(f"  author = {{{bibtex_escape(metadata.author)}}},")
    if metadata.isbn:
        lines.append(f"  isbn = {{{bibtex_escape(metadata.isbn)}}},")
    if metadata.publisher:
        lines.append(f"  publisher = {{{bibtex_escape(metadata.publisher)}}},")
    if metadata.pub_date:
        m = re.search(r"\d{4}", metadata.pub_date)
        if m:
            lines.append(f"  year = {{{m.group(0)}}},")
    if metadata.tags:
        lines.append(f"  keywords = {{{bibtex_escape(', '.join(metadata.tags))}}},")

    lines.append(f"  howpublished = {{{book.format} ebook}},")
    lines.append("}")
    return "\n".join(lines)


def export_bibtex(entries: list[tuple[Book, Metadata]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bib_entries = [format_single_entry(meta, book) for book, meta in entries]
    content = "\n\n".join(bib_entries) + "\n"
    output_path.write_text(content, encoding="utf-8")
