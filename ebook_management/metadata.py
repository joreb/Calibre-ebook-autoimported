import os
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from ebook_management.models import Book, Metadata


ISBN10_PATTERN = re.compile(r"\b\d{9}[\dX]\b")
ISBN13_PATTERN = re.compile(r"\b\d{13}\b")
ISBN_CLEAN = re.compile(r"[-\s]")


def validate_isbn_10(isbn: str) -> bool:
    digits = ISBN_CLEAN.sub("", isbn)
    if len(digits) != 10:
        return False
    total = sum((10 - i) * (10 if d == "X" else int(d)) for i, d in enumerate(digits))
    return total % 11 == 0


def validate_isbn_13(isbn: str) -> bool:
    digits = ISBN_CLEAN.sub("", isbn)
    if len(digits) != 13 or not digits.isdigit():
        return False
    total = sum((1 if i % 2 == 0 else 3) * int(d) for i, d in enumerate(digits))
    return total % 10 == 0


def extract_isbn_from_text(text: str) -> str | None:
    for match in re.finditer(r"\b[\d][\d\- ]{8,}[\dX]\b", text):
        candidate = match.group(0)
        cleaned = ISBN_CLEAN.sub("", candidate)
        if len(cleaned) == 13 and validate_isbn_13(cleaned):
            return cleaned
        if len(cleaned) == 10 and validate_isbn_10(cleaned):
            return cleaned
    return None


def _extract_epub_metadata(epub_path: Path) -> Metadata:
    with zipfile.ZipFile(epub_path) as zf:
        container = ElementTree.parse(zf.open("META-INF/container.xml"))
        ns = {"c": "urn:oasis:names:tc:opendocument:xmlns:container"}
        rootfile = container.find(".//c:rootfile", ns)
        opf_path = rootfile.get("full-path")

        opf = ElementTree.parse(zf.open(opf_path))
        opf_ns = {
            "dc": "http://purl.org/dc/elements/1.1/",
            "opf": "http://www.idpf.org/2007/opf",
        }

        title_el = opf.find(".//dc:title", opf_ns)
        creator_el = opf.find(".//dc:creator", opf_ns)
        title = title_el.text if title_el is not None else None
        author = creator_el.text if creator_el is not None else None
        isbn = None

        for identifier in opf.findall(".//dc:identifier", opf_ns):
            ident_text = identifier.text or ""
            if validate_isbn_13(ident_text) or validate_isbn_10(ident_text):
                isbn = ISBN_CLEAN.sub("", ident_text)
                break
            id_attr = identifier.get("id", "").lower()
            if "isbn" in id_attr:
                isbn = ISBN_CLEAN.sub("", ident_text)
                break

    return Metadata(title=title, author=author, isbn=isbn)


def _extract_pdf_metadata(pdf_path: Path) -> Metadata:
    try:
        import fitz
    except ImportError:
        return Metadata()

    try:
        doc = fitz.open(str(pdf_path))
        info = doc.metadata or {}
        doc.close()
        return Metadata(
            title=info.get("title"),
            author=info.get("author"),
        )
    except Exception:
        return Metadata()


def extract_metadata(book: Book, isbn_scan_pages: int = 5, scan_text: bool = True) -> Metadata:
    if book.format == "epub":
        metadata = _extract_epub_metadata(book.path)
    elif book.format == "pdf":
        metadata = _extract_pdf_metadata(book.path)
    else:
        return Metadata()

    if scan_text and metadata.isbn is None:
        text = _read_book_text(book, max_pages=isbn_scan_pages)
        if text:
            metadata.isbn = extract_isbn_from_text(text)

    return metadata


def _read_book_text(book: Book, max_pages: int = 5) -> str | None:
    if book.format == "pdf":
        try:
            os.environ.setdefault("ORT_DISABLE_GPU", "1")
            import fitz
            import pymupdf4llm

            doc = fitz.open(str(book.path))
            page_count = doc.page_count
            pages = list(range(min(max_pages, page_count)))
            text = pymupdf4llm.to_markdown(doc, pages=pages, show_progress=False)
            doc.close()
            return text
        except Exception:
            return None
    if book.format == "txt":
        try:
            return book.path.read_text(encoding="utf-8", errors="ignore")[:10000]
        except Exception:
            return None
    return None
