import json
from pathlib import Path
from unittest.mock import patch, MagicMock
from typer.testing import CliRunner
from ebook_management.main import app
from ebook_management.config import Config
from ebook_management.models import Book, Metadata
from ebook_management.importer import ImportResult


runner = CliRunner()


def _make_config(tmp_path: Path) -> Config:
    return Config(
        source=tmp_path / "source",
        library=tmp_path / "library",
        include_formats=["epub", "pdf"],
        isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"],
        log_level="WARNING",
        log_file=str(tmp_path / "test.log"),
    )


@patch("ebook_management.main.load_config")
def test_import_help(mock_load_config):
    result = runner.invoke(app, ["import", "--help"])
    assert result.exit_code == 0
    assert "--force" in result.stdout
    assert "--dry-run" in result.stdout
    assert "--verbose" in result.stdout


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
def test_import_dry_run_no_writes(
    mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()

    config = _make_config(tmp_path)
    mock_load_config.return_value = config
    mock_scan.return_value = []

    result = runner.invoke(app, ["import", "--dry-run", "--config", "fake.toml"])
    assert result.exit_code == 0
    mock_import.assert_not_called()


@patch("ebook_management.main.load_config")
def test_import_source_not_found(mock_load_config, tmp_path):
    config = Config(
        source=tmp_path / "nonexistent",
        library=tmp_path / "library",
        include_formats=["epub"],
        isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"],
        log_level="WARNING",
        log_file=str(tmp_path / "test.log"),
    )
    (tmp_path / "library").mkdir()
    mock_load_config.return_value = config

    result = runner.invoke(app, ["import", "--config", "fake.toml"])
    assert result.exit_code != 0
    output = (result.stdout + result.stderr).lower()
    assert "not found" in output


@patch("ebook_management.main.load_config")
def test_status_command_shows_history(mock_load_config, tmp_path):
    history = {
        "last_run": "2026-05-14T15:32:00",
        "total_imported": 10,
        "total_skipped": 2,
        "total_failed": 1,
        "recent_failures": [
            {
                "date": "2026-05-14T15:32:00",
                "file": "bad.pdf",
                "reason": "corrupt",
            }
        ],
    }
    history_path = tmp_path / "run_history.json"
    history_path.write_text(json.dumps(history))

    with patch("ebook_management.main.HISTORY_PATH", history_path):
        result = runner.invoke(app, ["status"])
        assert result.exit_code == 0
        assert "10" in result.stdout
        assert "bad.pdf" in result.stdout


@patch("ebook_management.main.load_config")
def test_status_no_history_yet(mock_load_config, tmp_path):
    history_path = tmp_path / "nonexistent.json"
    with patch("ebook_management.main.HISTORY_PATH", history_path):
        result = runner.invoke(app, ["status"])
        assert result.exit_code == 0


@patch("ebook_management.main.load_config")
def test_import_help_shows_bibtex_flag(mock_load_config):
    result = runner.invoke(app, ["import", "--help"])
    assert result.exit_code == 0
    assert "--bibtex" in result.stdout
    assert "--no-bibtex" in result.stdout


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
@patch("ebook_management.main.export_bibtex")
@patch.dict("sys.modules", {"calibre": MagicMock(), "calibre.library": MagicMock()})
def test_import_exports_bibtex_by_default(
    mock_export, mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()
    config = Config(source=tmp_path / "source", library=tmp_path / "library",
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=True)
    mock_load_config.return_value = config
    book = Book(path=tmp_path / "t.epub", format="epub", size=100, hash="abc")
    metadata = Metadata(title="T", author="A", isbn="1234567890")
    mock_scan.return_value = [book]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    mock_import.return_value = ImportResult.SUCCESS
    result = runner.invoke(app, ["import", "--config", "fake.toml"])
    assert result.exit_code == 0
    mock_export.assert_called_once()


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
@patch("ebook_management.main.export_bibtex")
@patch.dict("sys.modules", {"calibre": MagicMock(), "calibre.library": MagicMock()})
def test_import_no_bibtex_suppresses_export(
    mock_export, mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()
    config = Config(source=tmp_path / "source", library=tmp_path / "library",
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=True)
    mock_load_config.return_value = config
    book = Book(path=tmp_path / "t.epub", format="epub", size=100, hash="abc")
    metadata = Metadata(title="T", author="A", isbn="1234567890")
    mock_scan.return_value = [book]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    mock_import.return_value = ImportResult.SUCCESS
    result = runner.invoke(app, ["import", "--no-bibtex", "--config", "fake.toml"])
    assert result.exit_code == 0
    mock_export.assert_not_called()


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
def test_import_dry_run_reports_bibtex_intent(
    mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()
    config = Config(source=tmp_path / "source", library=tmp_path / "library",
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=True)
    mock_load_config.return_value = config
    book = Book(path=tmp_path / "t.epub", format="epub", size=100, hash="abc")
    metadata = Metadata(title="T", author="A", isbn="1234567890")
    mock_scan.return_value = [book]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    result = runner.invoke(app, ["import", "--dry-run", "--config", "fake.toml"])
    assert result.exit_code == 0
    assert "Would export" in result.stdout


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
@patch.dict("sys.modules", {"calibre": MagicMock(), "calibre.library": MagicMock()})
def test_import_writes_bibtex_file(
    mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    lib = tmp_path / "library"
    lib.mkdir()
    config = Config(source=tmp_path / "source", library=lib,
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=True)
    mock_load_config.return_value = config
    book = Book(path=tmp_path / "t.epub", format="epub", size=100, hash="abc12345")
    metadata = Metadata(title="Test Book", author="Jane Doe", isbn="9781234567890",
        publisher="Test Press", pub_date="2024", tags=["fiction"])
    mock_scan.return_value = [book]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    mock_import.return_value = ImportResult.SUCCESS
    result = runner.invoke(app, ["import", "--config", "fake.toml"])
    assert result.exit_code == 0
    bib = lib / "lib.bib"
    assert bib.exists()
    content = bib.read_text(encoding="utf-8")
    assert "@book{" in content
    assert "title = {{Test Book}}" in content
    assert "author = {{Jane Doe}}" in content
    assert "isbn = {{9781234567890}}" in content
    assert "year = {2024}" in content
    assert "Exported 1 BibTeX entries" in result.stdout


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
@patch.dict("sys.modules", {"calibre": MagicMock(), "calibre.library": MagicMock()})
def test_import_failed_books_not_in_bibtex(
    mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    lib = tmp_path / "library"
    lib.mkdir()
    config = Config(source=tmp_path / "source", library=lib,
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=True)
    mock_load_config.return_value = config
    book1 = Book(path=tmp_path / "good.epub", format="epub", size=100, hash="aaa")
    book2 = Book(path=tmp_path / "bad.epub", format="epub", size=200, hash="bbb")
    metadata = Metadata(title="T", author="A", isbn="1234567890")
    mock_scan.return_value = [book1, book2]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    mock_import.side_effect = [ImportResult.SUCCESS, ImportResult.FAILED]
    result = runner.invoke(app, ["import", "--config", "fake.toml"])
    assert result.exit_code == 0
    content = (lib / "lib.bib").read_text(encoding="utf-8")
    assert content.count("@book{") == 1


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
@patch.dict("sys.modules", {"calibre": MagicMock(), "calibre.library": MagicMock()})
def test_import_bibtex_disabled_in_config(
    mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()
    config = Config(source=tmp_path / "source", library=tmp_path / "library",
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=False)
    mock_load_config.return_value = config
    book = Book(path=tmp_path / "t.epub", format="epub", size=100, hash="abc")
    metadata = Metadata(title="T", author="A", isbn="1234567890")
    mock_scan.return_value = [book]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    mock_import.return_value = ImportResult.SUCCESS
    result = runner.invoke(app, ["import", "--config", "fake.toml"])
    assert result.exit_code == 0
    assert not (tmp_path / "library" / "lib.bib").exists()


@patch("ebook_management.main.load_config")
@patch("ebook_management.main.scan_books")
@patch("ebook_management.main.extract_metadata")
@patch("ebook_management.main.enrich_metadata")
@patch("ebook_management.main.import_book")
@patch("ebook_management.main.export_bibtex")
@patch.dict("sys.modules", {"calibre": MagicMock(), "calibre.library": MagicMock()})
def test_import_cli_flag_overrides_config(
    mock_export, mock_import, mock_enrich, mock_extract, mock_scan, mock_load_config, tmp_path
):
    """--bibtex flag overrides bibtex_enabled=false in config."""
    (tmp_path / "source").mkdir()
    (tmp_path / "library").mkdir()
    config = Config(source=tmp_path / "source", library=tmp_path / "library",
        include_formats=["epub"], isbn_scan_pages=5,
        critical_fields=["title", "author", "isbn"], log_level="WARNING",
        log_file=str(tmp_path / "test.log"), bibtex_enabled=False)
    mock_load_config.return_value = config
    book = Book(path=tmp_path / "t.epub", format="epub", size=100, hash="abc")
    metadata = Metadata(title="T", author="A", isbn="1234567890")
    mock_scan.return_value = [book]
    mock_extract.return_value = metadata
    mock_enrich.return_value = metadata
    mock_import.return_value = ImportResult.SUCCESS
    result = runner.invoke(app, ["import", "--bibtex", "--config", "fake.toml"])
    assert result.exit_code == 0
    mock_export.assert_called_once()
