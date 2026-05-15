import re
from pathlib import Path

from pybtex.database import BibliographyData, Entry, Person

from ebook_management.models import Book, Metadata


def _sanitize_key(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9-]", "", text)


def _parse_authors(author_str: str) -> list[Person]:
    """Split a multi-author string into individual Person objects.

    Handles separators: semicolons, period-space after initials,
    and ' and ' / ' & ' between names.
    """
    name = author_str.strip()
    # Try semicolons first (common in OPF/calibre metadata)
    if ";" in name:
        parts = [p.strip() for p in name.split(";") if p.strip()]
    # "Last, First." patterns joined by period+space or period
    elif re.search(r"\.,\s*[A-Z]", name):
        parts = re.split(r"\.\s*,?\s*(?=[A-Z])", name)
        parts = [p.strip().rstrip(".") for p in parts if p.strip()]
    # " and " or " & " separators
    elif " and " in name.lower():
        parts = [p.strip() for p in re.split(r"\s+and\s+", name, flags=re.IGNORECASE) if p.strip()]
    elif " & " in name:
        parts = [p.strip() for p in name.split(" & ") if p.strip()]
    else:
        parts = [name]

    persons = []
    for part in parts:
        part = part.strip().rstrip(".").rstrip(",")
        if not part:
            continue
        try:
            persons.append(Person(part))
        except Exception:
            if "," in part:
                last, first = part.split(",", 1)
                persons.append(Person(first=first.strip(), last=last.strip()))
            else:
                persons.append(Person(last=part.strip()))
    return persons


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


def _make_entry(metadata: Metadata, book: Book) -> Entry:
    fields: dict[str, str] = {"howpublished": f"{book.format} ebook"}
    persons: dict[str, list[Person]] = {}

    if metadata.title:
        fields["title"] = metadata.title
    if metadata.author:
        persons["author"] = _parse_authors(metadata.author)
    if metadata.isbn:
        fields["isbn"] = metadata.isbn
    if metadata.publisher:
        fields["publisher"] = metadata.publisher
    if metadata.pub_date:
        m = re.search(r"\d{4}", metadata.pub_date)
        if m:
            fields["year"] = m.group(0)
    if metadata.tags:
        fields["keywords"] = ", ".join(metadata.tags)

    return Entry("book", fields=fields, persons=persons)


def format_single_entry(metadata: Metadata, book: Book) -> str:
    key = _make_entry_key(metadata, book)
    entry = _make_entry(metadata, book)
    bib_data = BibliographyData(entries={key: entry})
    return bib_data.to_string("bibtex")


def export_bibtex(entries: list[tuple[Book, Metadata]], output_path: Path) -> None:
    bib_entries: dict[str, Entry] = {}
    for book, meta in entries:
        key = _make_entry_key(meta, book)
        bib_entries[key] = _make_entry(meta, book)

    bib_data = BibliographyData(entries=bib_entries)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(bib_data.to_string("bibtex"), encoding="utf-8")
