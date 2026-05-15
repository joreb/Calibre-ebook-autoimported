import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    source: Path
    library: Path
    include_formats: list[str]
    isbn_scan_pages: int
    critical_fields: list[str]
    log_level: str
    log_file: str
    bibtex_enabled: bool = True
    bibtex_output_path: Path | None = None
    update_metadata: bool = True
    check_hashes: bool = True


def load_config(path: Path = Path("config.toml")) -> Config:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"Invalid TOML in config file: {e}") from e

    required_sections = ["paths", "formats", "metadata", "logging"]
    for section in required_sections:
        if section not in data:
            raise ValueError(f"Missing required section [{section}] in config")

    paths = data["paths"]
    formats = data["formats"]
    metadata = data["metadata"]
    logging_cfg = data["logging"]

    bibtex_cfg = data.get("bibtex", {})
    bibtex_enabled = bibtex_cfg.get("enabled", True)
    raw_bibtex_path = bibtex_cfg.get("output_path")
    bibtex_output_path = Path(raw_bibtex_path) if raw_bibtex_path else None

    import_cfg = data.get("import", {})
    update_metadata = import_cfg.get("update_metadata", True)
    check_hashes = import_cfg.get("check_hashes", True)

    return Config(
        source=Path(paths["source"]),
        library=Path(paths["library"]),
        include_formats=formats["include"],
        isbn_scan_pages=metadata["isbn_scan_pages"],
        critical_fields=metadata["critical_fields"],
        log_level=logging_cfg["level"],
        log_file=logging_cfg["file"],
        bibtex_enabled=bibtex_enabled,
        bibtex_output_path=bibtex_output_path,
        update_metadata=update_metadata,
        check_hashes=check_hashes,
    )
