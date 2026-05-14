from pathlib import Path
from ebook_management.models import Book, Metadata
from ebook_management.bibtex import (
    bibtex_escape,
    _sanitize_key,
    _make_entry_key,
    format_single_entry,
    export_bibtex,
)


def test_bibtex_escape_wraps_in_braces():
    assert bibtex_escape("hello") == "{hello}"


def test_bibtex_escape_special_chars():
    assert bibtex_escape("a & b") == "{a & b}"
    assert bibtex_escape("100%") == "{100%}"
    assert bibtex_escape("foo_bar") == "{foo_bar}"


def test_sanitize_key_keeps_alphanumeric_and_hyphens():
    assert _sanitize_key("Smith-2020Foo") == "Smith-2020Foo"


def test_sanitize_key_removes_spaces_and_special():
    assert _sanitize_key("O'Brien 2020!") == "OBrien2020"


def test_make_entry_key_normal():
    meta = Metadata(title="The Great Gatsby", author="F. Scott Fitzgerald", pub_date="1925")
    book = Book(path=Path("/tmp/g.epub"), format="epub", size=100, hash="abc123def456")
    assert _make_entry_key(meta, book) == "Fitzgerald1925The"


def test_make_entry_key_extracts_year_from_full_date():
    meta = Metadata(title="Dune", author="Frank Herbert", pub_date="1965-08-01")
    book = Book(path=Path("/tmp/d.epub"), format="epub", size=100, hash="deadbeef")
    assert _make_entry_key(meta, book) == "Herbert1965Dune"


def test_make_entry_key_missing_author_falls_back_to_hash():
    meta = Metadata(title="Some Book")
    book = Book(path=Path("/tmp/x.epub"), format="epub", size=100, hash="abcdef1234567890")
    assert _make_entry_key(meta, book) == "book_abcdef12"


def test_make_entry_key_missing_title_falls_back_to_hash():
    meta = Metadata(author="Someone")
    book = Book(path=Path("/tmp/x.epub"), format="epub", size=100, hash="bbbbcccc")
    assert _make_entry_key(meta, book) == "book_bbbbcccc"


def test_make_entry_key_both_missing_falls_back_to_hash():
    meta = Metadata()
    book = Book(path=Path("/tmp/x.pdf"), format="pdf", size=200, hash="deadfeed")
    assert _make_entry_key(meta, book) == "book_deadfeed"


def test_format_single_entry_full_metadata():
    meta = Metadata(
        title="Clean Code", author="Robert C. Martin", isbn="9780136083252",
        publisher="Prentice Hall", pub_date="2008-08-01",
        tags=["programming", "software"],
    )
    book = Book(path=Path("/tmp/c.pdf"), format="pdf", size=5000, hash="aaa111")
    entry = format_single_entry(meta, book)
    assert entry.startswith("@book{")
    assert "title = {{Clean Code}}" in entry
    assert "author = {{Robert C. Martin}}" in entry
    assert "isbn = {{9780136083252}}" in entry
    assert "publisher = {{Prentice Hall}}" in entry
    assert "year = {2008}" in entry
    assert "howpublished = {pdf ebook}" in entry
    assert "keywords = {{programming, software}}" in entry


def test_format_single_entry_minimal_metadata():
    meta = Metadata(title="Unknown")
    book = Book(path=Path("/tmp/x.mobi"), format="mobi", size=300, hash="ccc222")
    entry = format_single_entry(meta, book)
    assert "title" in entry
    assert "howpublished = {mobi ebook}" in entry
    assert "author" not in entry


def test_format_single_entry_escapes_special_characters():
    meta = Metadata(title="Price $100 & 50% Off", author="John_Doe")
    book = Book(path=Path("/tmp/x.epub"), format="epub", size=100, hash="xyz")
    entry = format_single_entry(meta, book)
    assert "title = {{Price $100 & 50% Off}}" in entry
    assert "author = {{John_Doe}}" in entry


def test_format_single_entry_empty_tags_skips_keywords():
    meta = Metadata(title="T", author="A", tags=[])
    book = Book(path=Path("/tmp/x.epub"), format="epub", size=100, hash="abc")
    entry = format_single_entry(meta, book)
    assert "keywords" not in entry


def test_export_bibtex_writes_file(tmp_path):
    meta1 = Metadata(title="Book One", author="Author One")
    meta2 = Metadata(title="Book Two", author="Author Two")
    book1 = Book(path=Path("/tmp/one.epub"), format="epub", size=100, hash="aaa111")
    book2 = Book(path=Path("/tmp/two.pdf"), format="pdf", size=200, hash="bbb222")
    output = tmp_path / "lib.bib"
    export_bibtex([(book1, meta1), (book2, meta2)], output)
    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert "Book One" in content
    assert "Book Two" in content


def test_export_bibtex_creates_parent_dirs(tmp_path):
    meta = Metadata(title="X", author="Y")
    book = Book(path=Path("/tmp/x.epub"), format="epub", size=100, hash="abc")
    output = tmp_path / "subdir" / "deep" / "lib.bib"
    export_bibtex([(book, meta)], output)
    assert output.exists()


def test_export_bibtex_empty_list_writes_newline_only(tmp_path):
    output = tmp_path / "lib.bib"
    export_bibtex([], output)
    assert output.exists()
    assert output.read_text(encoding="utf-8") == "\n"
