import json
from pathlib import Path
from unittest.mock import patch
from typer.testing import CliRunner
from ebook_management.main import app
from ebook_management.config import Config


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
