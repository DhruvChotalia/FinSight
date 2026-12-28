import pytest
from app.chunker import split_into_sentences, chunk_by_sentences, build_chunks, count_tokens
from app.models import ProcessedDocument, ExtractedEntity


def make_doc(content: str, entities: list[ExtractedEntity] | None = None) -> ProcessedDocument:
    return ProcessedDocument(
        eventId="test-001",
        sourceTicker="AAPL",
        sourceType="news",
        publishedAt="2026-12-28",
        url="https://example.com",
        rawContent=content,
        entities=entities or [],
        relations=[],
        entityCount=len(entities or []),
    )


# ── Sentence splitting ────────────────────────────────────────────────────────

def test_split_simple_sentences():
    text = "Apple reported earnings. The stock rose 3%. Analysts were optimistic."
    sentences = split_into_sentences(text)
    assert len(sentences) == 3


def test_split_single_sentence():
    text = "Apple reported record earnings in Q4."
    sentences = split_into_sentences(text)
    assert len(sentences) == 1
    assert sentences[0] == text


def test_split_empty_string():
    assert split_into_sentences("") == []


# ── Chunking ──────────────────────────────────────────────────────────────────

def test_short_text_single_chunk():
    text = "Apple reported Q4 earnings. Revenue beat expectations."
    chunks = chunk_by_sentences(text, max_tokens=400)
    assert len(chunks) == 1
    assert "Apple" in chunks[0]


def test_long_text_multiple_chunks():
    # Repeat a longer sentence enough times to exceed max_tokens=100
    sentence = "Apple reported record quarterly earnings driven by strong iPhone and services revenue. "
    text = sentence * 20  # ~300 tokens, well above max_tokens=100
    chunks = chunk_by_sentences(text, max_tokens=100, overlap_tokens=20)
    assert len(chunks) > 1


def test_chunk_overlap_carries_content():
    sentence = "Credit risk remains elevated for financial institutions. "
    text = sentence * 30
    chunks = chunk_by_sentences(text, max_tokens=200, overlap_tokens=50)
    # Consecutive chunks should share some content (overlap)
    if len(chunks) >= 2:
        words_0 = set(chunks[0].split())
        words_1 = set(chunks[1].split())
        overlap = words_0 & words_1
        assert len(overlap) > 0, "Expected overlap between consecutive chunks"


def test_token_count_within_limit():
    sentence = "Federal Reserve raises interest rates amid inflation concerns. "
    text = sentence * 40
    chunks = chunk_by_sentences(text, max_tokens=300, overlap_tokens=60)
    for chunk in chunks:
        tokens = count_tokens(chunk)
        # Allow slight overage only for single-sentence edge cases
        assert tokens <= 400, f"Chunk token count {tokens} exceeds safety threshold"


# ── build_chunks ──────────────────────────────────────────────────────────────

def test_build_chunks_returns_correct_model():
    doc = make_doc("Apple announced a new product. Shares surged on the news.")
    chunks = build_chunks(doc)
    assert len(chunks) >= 1
    assert chunks[0].eventId == "test-001"
    assert chunks[0].ticker == "AAPL"
    assert chunks[0].chunkId == "test-001_chunk_0"


def test_build_chunks_entity_matching():
    entity = ExtractedEntity(
        text="Apple Inc", label="ORG", normalizedText="Apple Inc", startChar=0, endChar=9
    )
    doc = make_doc("Apple Inc reported record earnings for Q4 2026.", entities=[entity])
    chunks = build_chunks(doc)
    assert any("Apple Inc" in c.entities for c in chunks)


def test_build_chunks_total_chunks_field():
    sentence = "Rising inflation is a key risk factor for bond markets. "
    doc = make_doc(sentence * 30)
    chunks = build_chunks(doc, max_tokens=200)
    total = chunks[0].totalChunks
    assert total == len(chunks)
    for c in chunks:
        assert c.totalChunks == total


def test_build_chunks_empty_content_fallback():
    doc = make_doc("x")
    chunks = build_chunks(doc)
    assert len(chunks) >= 1
