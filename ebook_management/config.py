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

    return Config(
        source=Path(paths["source"]),
        library=Path(paths["library"]),
        include_formats=formats["include"],
        isbn_scan_pages=metadata["isbn_scan_pages"],
        critical_fields=metadata["critical_fields"],
        log_level=logging_cfg["level"],
        log_file=logging_cfg["file"],
    )
