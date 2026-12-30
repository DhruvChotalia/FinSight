import logging
import os
from azure.search.documents.aio import SearchClient
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
    SemanticConfiguration,
    SemanticSearch,
    SemanticPrioritizedFields,
    SemanticField,
)
from azure.core.credentials import AzureKeyCredential

from . import neo4j_search

log = logging.getLogger(__name__)

_search_client: SearchClient | None = None
_index_client: SearchIndexClient | None = None

INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "finsight-documents")
VECTOR_DIMENSIONS = 1536  # text-embedding-3-small output dimensions


def search_provider() -> str:
    """Where chunks are stored and searched: neo4j (free, local) or azure."""
    name = os.getenv("SEARCH_PROVIDER", "azure").strip().lower()
    if name not in ("neo4j", "azure"):
        raise ValueError(f"SEARCH_PROVIDER must be neo4j or azure, not {name!r}")
    return name


def is_configured() -> bool:
    """False while the endpoint is unset or still the .env.example placeholder."""
    endpoint = os.getenv("AZURE_SEARCH_ENDPOINT", "")
    return bool(endpoint) and "your-search-service" not in endpoint


def _credential() -> AzureKeyCredential:
    return AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"])


def get_search_client() -> SearchClient:
    global _search_client
    if _search_client is None:
        _search_client = SearchClient(
            endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
            index_name=INDEX_NAME,
            credential=_credential(),
        )
    return _search_client


def get_index_client() -> SearchIndexClient:
    global _index_client
    if _index_client is None:
        _index_client = SearchIndexClient(
            endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
            credential=_credential(),
        )
    return _index_client


async def ensure_index_exists() -> None:
    """Create the search index if it doesn't already exist."""
    if search_provider() == "neo4j":
        await neo4j_search.ensure_index_exists()
        return

    client = get_index_client()
    existing = [name async for name in client.list_index_names()]
    if INDEX_NAME in existing:
        log.info("Index '%s' already exists", INDEX_NAME)
        return

    log.info("Creating index '%s'", INDEX_NAME)
    index = SearchIndex(
        name=INDEX_NAME,
        fields=[
            SimpleField(name="chunkId", type=SearchFieldDataType.String, key=True, filterable=True),
            SimpleField(name="eventId", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
            SearchField(
                name="contentVector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=VECTOR_DIMENSIONS,
                vector_search_profile_name="hnsw-profile",
            ),
            SimpleField(name="ticker", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SimpleField(name="sourceType", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SimpleField(name="publishedAt", type=SearchFieldDataType.DateTimeOffset, filterable=True, sortable=True),
            SimpleField(name="chunkIndex", type=SearchFieldDataType.Int32, filterable=True),
            SimpleField(name="totalChunks", type=SearchFieldDataType.Int32),
            SimpleField(name="tokenCount", type=SearchFieldDataType.Int32),
            SearchableField(
                name="entities",
                type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                filterable=True,
                facetable=True,
            ),
            SimpleField(name="url", type=SearchFieldDataType.String),
        ],
        vector_search=VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="hnsw-algo", parameters={"m": 4, "efConstruction": 400})],
            profiles=[VectorSearchProfile(name="hnsw-profile", algorithm_configuration_name="hnsw-algo")],
        ),
        semantic_search=SemanticSearch(
            configurations=[
                SemanticConfiguration(
                    name="semantic-config",
                    prioritized_fields=SemanticPrioritizedFields(
                        content_fields=[SemanticField(field_name="content")],
                        keywords_fields=[SemanticField(field_name="entities")],
                    ),
                )
            ]
        ),
    )
    await client.create_index(index)
    log.info("Index '%s' created successfully", INDEX_NAME)


async def close_clients() -> None:
    global _search_client, _index_client
    await neo4j_search.close()
    if _search_client:
        await _search_client.close()
        _search_client = None
    if _index_client:
        await _index_client.close()
        _index_client = None
