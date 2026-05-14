from ebook_management.models import Metadata


def needs_enrichment(metadata: Metadata, critical_fields: list[str]) -> bool:
    for field in critical_fields:
        if not getattr(metadata, field, None):
            return True
    return False


def enrich_metadata(metadata: Metadata, library, critical_fields: list[str]) -> Metadata:
    if not needs_enrichment(metadata, critical_fields):
        return metadata

    if library is None:
        return metadata

    try:
        downloaded = library.download_metadata(metadata)
        if downloaded is None:
            return metadata

        for field in [
            "title", "author", "isbn", "publisher",
            "pub_date", "cover_path", "tags",
        ]:
            downloaded_val = getattr(downloaded, field, None)
            existing_val = getattr(metadata, field, None)
            if not existing_val and downloaded_val:
                setattr(metadata, field, downloaded_val)

    except Exception:
        pass

    return metadata
