import logging
import os
from openai import AsyncAzureOpenAI

log = logging.getLogger(__name__)

_client: AsyncAzureOpenAI | None = None


def get_embeddings_client() -> AsyncAzureOpenAI:
    global _client
    if _client is None:
        _client = AsyncAzureOpenAI(
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
        )
    return _client


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Batch embed up to 2048 texts per call using Azure OpenAI text-embedding-3-small.
    Returns one vector (1536 dims) per input text.
    """
    if not texts:
        return []

    deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")
    client = get_embeddings_client()

    # Azure OpenAI batch limit: 2048 inputs per request
    batch_size = 512
    all_vectors: list[list[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        log.debug("Embedding batch %d–%d of %d texts", i, i + len(batch), len(texts))
        response = await client.embeddings.create(
            model=deployment,
            input=batch,
        )
        # Sort by index to preserve order (Azure may return out of order)
        sorted_data = sorted(response.data, key=lambda x: x.index)
        all_vectors.extend([d.embedding for d in sorted_data])

    return all_vectors


async def embed_query(query: str) -> list[float]:
    """Embed a single search query."""
    vectors = await embed_texts([query])
    return vectors[0]
