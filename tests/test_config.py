import tempfile
from pathlib import Path
import pytest
from ebook_management.config import Config, load_config


VALID_TOML = """
[paths]
source = "D:\\\\Books"
library = "D:\\\\Calibre_library"

[formats]
include = ["epub", "pdf"]

[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]

[logging]
level = "INFO"
file = "ebook_import.log"
"""


def test_load_valid_config():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(VALID_TOML)
        f.flush()
        config = load_config(Path(f.name))
    Path(f.name).unlink()

    assert str(config.source) == "D:\\Books"
    assert str(config.library) == "D:\\Calibre_library"
    assert config.include_formats == ["epub", "pdf"]
    assert config.isbn_scan_pages == 5
    assert config.critical_fields == ["title", "author", "isbn"]
    assert config.log_level == "INFO"
    assert config.log_file == "ebook_import.log"


def test_load_config_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_config(Path("/nonexistent/config.toml"))


def test_load_config_bad_toml():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write("this is not valid toml {{{")
        f.flush()
        with pytest.raises(ValueError):
            load_config(Path(f.name))
    Path(f.name).unlink()


def test_load_config_missing_required_section():
    bad_toml = """
[paths]
source = "D:\\\\Books"
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(bad_toml)
        f.flush()
        with pytest.raises(ValueError):
            load_config(Path(f.name))
    Path(f.name).unlink()


def test_load_config_with_bibtex_section():
    toml_str = """
[paths]
source = "D:\\\\Books"
library = "D:\\\\Calibre_library"

[formats]
include = ["epub", "pdf"]

[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]

[logging]
level = "INFO"
file = "ebook_import.log"

[bibtex]
enabled = true
output_path = "/custom/path/lib.bib"
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(toml_str)
        f.flush()
        config = load_config(Path(f.name))
    Path(f.name).unlink()
    assert config.bibtex_enabled is True
    assert config.bibtex_output_path == Path("/custom/path/lib.bib")


def test_load_config_bibtex_defaults():
    """Config without [bibtex] section gets defaults: enabled=True, output_path=None."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(VALID_TOML)
        f.flush()
        config = load_config(Path(f.name))
    Path(f.name).unlink()
    assert config.bibtex_enabled is True
    assert config.bibtex_output_path is None


def test_load_config_bibtex_disabled():
    toml_str = """
[paths]
source = "D:\\\\Books"
library = "D:\\\\Calibre_library"

[formats]
include = ["epub"]

[metadata]
isbn_scan_pages = 5
critical_fields = ["title", "author", "isbn"]

[logging]
level = "INFO"
file = "ebook_import.log"

[bibtex]
enabled = false
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write(toml_str)
        f.flush()
        config = load_config(Path(f.name))
    Path(f.name).unlink()
    assert config.bibtex_enabled is False
