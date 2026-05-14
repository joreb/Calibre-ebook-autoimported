from unittest.mock import MagicMock
from ebook_management.models import Metadata
from ebook_management.enricher import enrich_metadata, needs_enrichment


def test_needs_enrichment_all_present():
    m = Metadata(title="Dune", author="Herbert", isbn="1234567890")
    assert needs_enrichment(m, ["title", "author", "isbn"]) is False


def test_needs_enrichment_missing_isbn():
    m = Metadata(title="Dune", author="Herbert")
    assert needs_enrichment(m, ["title", "author", "isbn"]) is True


def test_needs_enrichment_missing_title():
    m = Metadata(author="Herbert", isbn="123")
    assert needs_enrichment(m, ["title", "author"]) is True


def test_needs_enrichment_all_none():
    m = Metadata()
    assert needs_enrichment(m, ["title", "author"]) is True


def test_enrich_metadata_does_nothing_when_no_enrichment_needed():
    m = Metadata(title="Dune", author="Herbert", isbn="1234567890")
    result = enrich_metadata(m, MagicMock(), ["title", "author", "isbn"])
    assert result is m


def test_enrich_metadata_skips_when_library_is_none():
    m = Metadata(title="Dune")
    result = enrich_metadata(m, None, ["title", "author", "isbn"])
    assert result is m


def test_enrich_metadata_attempts_isbn_lookup():
    m = Metadata(isbn="978-3-16-148410-0")

    mock_library = MagicMock()
    mock_library.download_metadata.return_value = Metadata(
        title="Found Title",
        author="Found Author",
        isbn="9783161484100",
        publisher="Test Publisher",
        tags=["test"],
    )

    result = enrich_metadata(m, mock_library, ["title", "author", "isbn"])
    assert result.title == "Found Title"
    assert result.author == "Found Author"


def test_enrich_metadata_merges_partial_results():
    m = Metadata(title="Original Title", isbn="978-3-16-148410-0")

    mock_library = MagicMock()
    mock_library.download_metadata.return_value = Metadata(
        author="Downloaded Author",
        publisher="Downloaded Publisher",
    )

    result = enrich_metadata(m, mock_library, ["title", "author", "isbn"])
    assert result.title == "Original Title"
    assert result.author == "Downloaded Author"
    assert result.publisher == "Downloaded Publisher"


def test_enrich_metadata_handles_download_failure():
    m = Metadata(isbn="978-3-16-148410-0")

    mock_library = MagicMock()
    mock_library.download_metadata.side_effect = RuntimeError("network error")

    result = enrich_metadata(m, mock_library, ["title", "author", "isbn"])
    assert result is m
