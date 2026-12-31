import asyncio
import logging
import math
import os

from openai import AsyncAzureOpenAI, AsyncOpenAI, RateLimitError

from . import cache

log = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DIMENSIONS = 1536  # must match the vector field in the search index
BATCH_SIZE = {"azure": 512, "gemini": 20}   # small batches stay under Gemini's free per-minute limit
RATE_LIMIT_RETRIES = 6
QUERY_CACHE_SECONDS = 7 * 24 * 3600   # the same model gives the same text the same vector
RATE_LIMIT_WAIT_SECONDS = 20

_client: AsyncAzureOpenAI | AsyncOpenAI | None = None
_lock = asyncio.Lock()   # one batch at a time, so parallel documents share the rate limit


def provider() -> str:
    """The embedding provider in use: gemini or azure."""
    name = os.getenv("EMBEDDING_PROVIDER", "azure").strip().lower()
    if name not in BATCH_SIZE:
        raise ValueError(f"EMBEDDING_PROVIDER must be gemini or azure, not {name!r}")
    return name


def get_embeddings_client() -> AsyncAzureOpenAI | AsyncOpenAI:
    global _client
    if _client is None:
        if provider() == "gemini":
            _client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=os.environ["GEMINI_API_KEY"], timeout=60)
        else:
            _client = AsyncAzureOpenAI(
                azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
                api_key=os.environ["AZURE_OPENAI_API_KEY"],
                api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
            )
    return _client


def _model() -> str:
    if provider() == "gemini":
        return os.getenv("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001"
    return os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")


def _unit(vector: list[float]) -> list[float]:
    """Gemini vectors shortened below 3072 dimensions don't come back with length 1."""
    length = math.sqrt(sum(x * x for x in vector))
    return [x / length for x in vector] if length else vector


async def _embed_batch(batch: list[str]) -> list[list[float]]:
    client = get_embeddings_client()
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        try:
            response = await client.embeddings.create(model=_model(), input=batch, dimensions=DIMENSIONS)
            break
        except RateLimitError:
            if attempt == RATE_LIMIT_RETRIES:
                raise
            log.warning("Embedding rate limit reached, waiting %d seconds", RATE_LIMIT_WAIT_SECONDS)
            await asyncio.sleep(RATE_LIMIT_WAIT_SECONDS)
    # Order by index. Gemini leaves the index out when it is 0.
    by_index = {d.index or 0: d.embedding for d in response.data}
    vectors = [by_index[i] for i in sorted(by_index)]
    if sorted(by_index) != list(range(len(batch))) or any(len(v) != DIMENSIONS for v in vectors):
        raise RuntimeError(f"Expected {len(batch)} vectors with {DIMENSIONS} dimensions from {_model()}")
    return [_unit(v) for v in vectors]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Returns one 1536-dimension vector per input text, in order."""
    size = BATCH_SIZE[provider()]
    vectors: list[list[float]] = []
    async with _lock:
        for i in range(0, len(texts), size):
            vectors.extend(await _embed_batch(texts[i : i + size]))
    return vectors


async def embed_query(query: str) -> list[float]:
    """Embed a single search query, or reuse its saved vector: the free tier limits calls per day."""
    key = cache.make_key("query-vector", provider(), _model(), DIMENSIONS, query)
    if saved := await cache.get(key):
        return saved
    vector = (await embed_texts([query]))[0]
    await cache.put(key, vector, QUERY_CACHE_SECONDS)
    return vector
