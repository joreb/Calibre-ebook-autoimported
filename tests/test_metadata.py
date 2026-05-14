import zipfile
from pathlib import Path
from ebook_management.models import Book, Metadata
from ebook_management.metadata import (
    extract_metadata,
    extract_isbn_from_text,
    validate_isbn_10,
    validate_isbn_13,
)


def make_minimal_epub(tmp_path: Path, title: str, creator: str, isbn: str | None = None) -> Path:
    container_xml = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

    isbn_meta = f'<dc:identifier id="isbn">{isbn}</dc:identifier>' if isbn else ""
    opf_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<package version="2.0" unique-identifier="bookid" xmlns="http://www.idpf.org/2007/opf"
         xmlns:dc="http://purl.org/dc/elements/1.1/"
         xmlns:opf="http://www.idpf.org/2007/opf">
  <metadata>
    <dc:title>{title}</dc:title>
    <dc:creator opf:role="aut">{creator}</dc:creator>
    {isbn_meta}
    <dc:identifier id="bookid">urn:uuid:test</dc:identifier>
  </metadata>
</package>"""

    epub_path = tmp_path / "test.epub"
    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr("META-INF/container.xml", container_xml)
        zf.writestr("content.opf", opf_content)
    return epub_path


def test_extract_metadata_from_epub(tmp_path: Path):
    epub_path = make_minimal_epub(tmp_path, "Test Title", "John Author", "978-3-16-148410-0")
    book = Book(path=epub_path, format="epub", size=1234, hash="abc")
    metadata = extract_metadata(book, isbn_scan_pages=5)
    assert metadata.title == "Test Title"
    assert metadata.author == "John Author"
    assert metadata.isbn == "9783161484100"


def test_extract_metadata_from_epub_no_isbn(tmp_path: Path):
    epub_path = make_minimal_epub(tmp_path, "Title Only", "Some Author")
    book = Book(path=epub_path, format="epub", size=1234, hash="abc")
    metadata = extract_metadata(book, isbn_scan_pages=5)
    assert metadata.title == "Title Only"
    assert metadata.author == "Some Author"
    assert metadata.isbn is None


def test_extract_metadata_unsupported_format(tmp_path: Path):
    txt_file = tmp_path / "test.txt"
    txt_file.write_text("hello")
    book = Book(path=txt_file, format="txt", size=5, hash="abc")
    metadata = extract_metadata(book, isbn_scan_pages=5)
    assert metadata.title is None


def test_validate_isbn_10_valid():
    assert validate_isbn_10("0-306-40615-2") is True


def test_validate_isbn_10_invalid():
    assert validate_isbn_10("0-306-40615-9") is False
    assert validate_isbn_10("1234") is False


def test_validate_isbn_13_valid():
    assert validate_isbn_13("978-3-16-148410-0") is True


def test_validate_isbn_13_invalid():
    assert validate_isbn_13("978-3-16-148410-1") is False
    assert validate_isbn_13("1234") is False


def test_extract_isbn_from_text_finds_isbn_13():
    text = "This book has ISBN 978-3-16-148410-0 in the text."
    result = extract_isbn_from_text(text)
    assert result == "9783161484100"


def test_extract_isbn_from_text_finds_isbn_10():
    text = "ISBN 0-306-40615-2 is the identifier."
    result = extract_isbn_from_text(text)
    assert result == "0306406152"


def test_extract_isbn_from_text_no_isbn():
    text = "This text has no ISBN."
    result = extract_isbn_from_text(text)
    assert result is None


def test_extract_isbn_from_text_returns_first_valid():
    text = "ISBN 978-3-16-148410-0 and ISBN 978-0-123-45678-9"
    result = extract_isbn_from_text(text)
    assert result == "9783161484100"
