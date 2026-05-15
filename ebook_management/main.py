import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import typer
from tqdm import tqdm

from ebook_management.config import load_config
from ebook_management.logging_setup import setup_logging
from ebook_management.scanner import scan_books
from ebook_management.metadata import extract_metadata
from ebook_management.enricher import enrich_metadata
from ebook_management.importer import import_book, ImportResult
from ebook_management.bibtex import export_bibtex

app = typer.Typer()


def _find_calibre_debug() -> str | None:
    """Locate calibre-debug for the current OS."""
    system = platform.system()

    if system == "Windows":
        names = ["calibre-debug.exe", "calibre-debug.bat"]
        for root in [
            os.environ.get("ProgramFiles", "C:\\Program Files"),
            os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"),
        ]:
            for folder in ["Calibre2", "calibre"]:
                exe = os.path.join(root, folder, "calibre-debug.exe")
                if os.path.isfile(exe):
                    return exe
    elif system == "Darwin":
        names = [
            "/Applications/calibre.app/Contents/MacOS/calibre-debug",
            "calibre-debug",
        ]
    else:
        names = ["calibre-debug"]

    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _setup_calibre() -> None:
    """Discover calibre paths via calibre-debug --paths and configure sys."""
    calibre_bin = _find_calibre_debug()
    if calibre_bin is None:
        return

    try:
        result = subprocess.run(
            [calibre_bin, "--paths"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return

    paths: dict[str, str] = {}
    for line in result.stdout.strip().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            paths[key] = value

    if "CALIBRE_EXTENSIONS_PATH" in paths:
        sys.extensions_location = paths["CALIBRE_EXTENSIONS_PATH"]
    if "CALIBRE_RESOURCES_PATH" in paths:
        sys.resources_location = paths["CALIBRE_RESOURCES_PATH"]
    if "CALIBRE_PYTHON_PATH" in paths:
        for p in paths["CALIBRE_PYTHON_PATH"].split(os.pathsep):
            if p and p not in sys.path:
                sys.path.insert(0, p)
HISTORY_PATH = Path(__file__).parent / "run_history.json"
MAX_FAILURES = 50


def _load_history() -> dict:
    if HISTORY_PATH.exists():
        return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    return {}


def _save_history(
    imported: int,
    skipped: int,
    failed: int,
    failures: list[dict],
) -> None:
    existing = _load_history()
    all_failures = existing.get("recent_failures", []) + failures
    history = {
        "last_run": datetime.now(timezone.utc).isoformat(),
        "total_imported": imported + existing.get("total_imported", 0),
        "total_skipped": skipped + existing.get("total_skipped", 0),
        "total_failed": failed + existing.get("total_failed", 0),
        "recent_failures": all_failures[-MAX_FAILURES:],
    }
    tmp_path = HISTORY_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    tmp_path.rename(HISTORY_PATH)


@app.command(name="import")
def import_books(
    force: bool = typer.Option(False, "--force", help="Re-import all files"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Scan only, no writes"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Per-file progress"),
    config_path: Path = typer.Option(Path("config.toml"), "--config"),
    bibtex: bool | None = typer.Option(None, "--bibtex/--no-bibtex", help="Export BibTeX file (default: from config)"),
):
    config = load_config(config_path)
    setup_logging(config)

    do_bibtex = bibtex if bibtex is not None else config.bibtex_enabled

    if not config.source.exists():
        typer.echo(f"Error: source folder not found: {config.source}", err=True)
        raise typer.Exit(code=1)

    if not dry_run and not config.library.exists():
        typer.echo(f"Error: calibre library not found: {config.library}", err=True)
        raise typer.Exit(code=1)

    if dry_run:
        library = None
    else:
        _setup_calibre()
        from calibre.library import db
        library = db(str(config.library)).new_api

    formats = set(config.include_formats)
    imported = 0
    skipped = 0
    failed = 0
    failures: list[dict] = []
    successes: list[tuple] = []
    scan_pbar = None

    def _scan_progress(i: int, total: int, fp: Path) -> None:
        nonlocal scan_pbar
        if verbose:
            typer.echo(f"  Scanning [{i + 1}/{total}] {fp.name}")
        else:
            if scan_pbar is None:
                scan_pbar = tqdm(total=total, desc="Scanning", unit="files")
            scan_pbar.update(1)

    books = list(scan_books(config.source, formats, library, force,
        on_progress=_scan_progress,
        check_hashes=config.check_hashes,
    ))
    if scan_pbar:
        scan_pbar.close()
    total = len(books)

    import_pbar = None if verbose else tqdm(total=total, desc="Importing", unit="books")

    for i, book in enumerate(books):
        if verbose:
            typer.echo(f"[{i + 1}/{total}] {book.path.name}")

        metadata = extract_metadata(book, config.isbn_scan_pages, scan_text=config.update_metadata)
        if config.update_metadata:
            metadata = enrich_metadata(metadata, library, config.critical_fields)

        if dry_run:
            status = "would import" if metadata.has_critical_fields else "missing metadata"
            if verbose:
                typer.echo(f"  -> {status}")
            imported += 1
            if metadata.has_critical_fields:
                successes.append((book, metadata))
            if import_pbar:
                import_pbar.update(1)
                import_pbar.set_postfix(imp=imported)
            continue

        result = import_book(book, metadata, library)
        if result == ImportResult.SUCCESS:
            imported += 1
            successes.append((book, metadata))
        elif result == ImportResult.SKIPPED:
            skipped += 1
            if verbose:
                typer.echo("  -> skipped (already in library)")
        else:
            failed += 1
            failures.append({
                "date": datetime.now(timezone.utc).isoformat(),
                "file": str(book.path),
                "reason": "import failed",
            })
            if verbose:
                typer.echo("  -> FAILED")

        if import_pbar:
            import_pbar.update(1)
            import_pbar.set_postfix(imp=imported, skip=skipped, fail=failed)

    if import_pbar:
        import_pbar.close()

    if not dry_run:
        _save_history(imported, skipped, failed, failures)

    if do_bibtex:
        output_path = config.bibtex_output_path or config.library / "lib.bib"
        if dry_run:
            typer.echo(f"Would export {len(successes)} BibTeX entries to {output_path}")
        elif successes:
            export_bibtex(successes, output_path)
            typer.echo(f"Exported {len(successes)} BibTeX entries to {output_path}")

    typer.echo(f"Imported: {imported}, Skipped: {skipped}, Failed: {failed}")


@app.command()
def status():
    history = _load_history()
    if not history:
        typer.echo("No import history yet. Run 'import' first.")
        return

    typer.echo(f"  Last run:      {history.get('last_run', 'unknown')}")
    typer.echo(f"  Total imported: {history.get('total_imported', 0)}")
    typer.echo(f"  Total skipped:  {history.get('total_skipped', 0)}")
    typer.echo(f"  Total failed:   {history.get('total_failed', 0)}")

    failures = history.get("recent_failures", [])
    if failures:
        typer.echo("\n  Recent failures:")
        for f in failures[-5:]:
            typer.echo(f"    {f['date']}  {f['file']}  {f['reason']}")


if __name__ == "__main__":
    app()
