from unittest.mock import Mock

from rag_service.connectors.wordpress.client import WordPressClient
from rag_service.connectors.wordpress.connector import (
    WordPressConnector,
    WordPressConnectorProfile,
)
from rag_service.connectors.wordpress.mapper import WordPressMetadataMapping
from rag_service.connectors.wordpress.models import WordPressPost
from rag_service.models.canonical_document import CanonicalDocument


def make_page(
    page_id: int,
    title: str,
    *,
    parent: int = 0,
    acf: dict[str, object] | None = None,
) -> WordPressPost:
    slug = title.lower().replace(" ", "-")

    return WordPressPost.model_validate(
        {
            "id": page_id,
            "slug": slug,
            "status": "publish",
            "type": "page",
            "link": f"https://example.com/{slug}/",
            "title": {"rendered": title},
            "content": {"rendered": f"<p>{title} content.</p>"},
            "parent": parent,
            "acf": acf or {},
        }
    )


def test_custom_profile_applies_document_enrichers() -> None:
    page = make_page(10, "Installation")
    client = Mock(spec=WordPressClient)
    client.fetch_all.return_value = [page]

    def enrich(
        records: list[WordPressPost], documents: list[CanonicalDocument]
    ) -> None:
        assert records == [page]
        documents[0].metadata["custom_section"] = "Getting started"

    document = WordPressConnector(
        client, profile=WordPressConnectorProfile(document_enrichers=(enrich,))
    ).fetch_documents()[0]

    assert document.metadata["custom_section"] == "Getting started"
    assert document.document_role == "content"


def test_regular_page_is_not_marked_as_series_content() -> None:
    about_page = make_page(20, "About")

    client = Mock(spec=WordPressClient)
    client.fetch_all.return_value = [about_page]

    connector = WordPressConnector(client)
    documents = connector.fetch_documents()

    document = documents[0]

    assert document.document_role == "content"
    assert "page_role" not in document.metadata
    assert "series_name" not in document.metadata


def test_default_profile_preserves_hierarchy_without_series_semantics() -> None:
    parent_page = make_page(
        30,
        "Documentation",
        acf={"aeo_page_name": "Site-specific collection name"},
    )
    child_page = make_page(31, "Installation", parent=30)
    client = Mock(spec=WordPressClient)
    client.fetch_all.return_value = [parent_page, child_page]

    documents = WordPressConnector(client).fetch_documents()
    child_document = next(
        document for document in documents if document.source_id == "31"
    )

    assert child_document.metadata["parent_title"] == "Documentation"
    assert child_document.metadata["parent_url"] == (
        "https://example.com/documentation/"
    )
    assert "series_name" not in child_document.metadata


def test_custom_profile_maps_multiple_audiences() -> None:
    page = make_page(
        40,
        "Audience Example",
        acf={"target_audience": ["ADMIN", "USER"]},
    )
    client = Mock(spec=WordPressClient)
    client.fetch_all.return_value = [page]

    document = WordPressConnector(
        client,
        profile=WordPressConnectorProfile(
            metadata_mappings=(
                WordPressMetadataMapping(
                    "acf",
                    "target_audience",
                    "audience",
                    value_map={"ADMIN": "Administrator", "USER": "User"},
                ),
                WordPressMetadataMapping("acf", "target_audience", "audience_codes"),
            )
        ),
    ).fetch_documents()[0]

    assert document.metadata["audience"] == [
        "Administrator",
        "User",
    ]
    assert document.metadata["audience_codes"] == ["ADMIN", "USER"]
