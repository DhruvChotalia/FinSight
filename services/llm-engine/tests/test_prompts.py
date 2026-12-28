import pytest
from app.prompts import build_rag_prompt, build_summary_prompt, FINANCIAL_ANALYST_SYSTEM_PROMPT
from app.models import ContextChunk


def make_chunk(i: int) -> ContextChunk:
    return ContextChunk(
        chunkId=f"evt-{i}_chunk_0",
        content=f"Apple reported record Q{i} earnings. Revenue beat consensus estimates.",
        score=0.95 - i * 0.05,
        ticker="AAPL",
        sourceType="news",
        publishedAt=f"2026-1{i}-01",
        url=f"https://example.com/{i}",
        entities=["Apple Inc", "credit risk"],
    )


# ── System prompt ─────────────────────────────────────────────────────────────

def test_system_prompt_contains_key_directives():
    assert "context passages" in FINANCIAL_ANALYST_SYSTEM_PROMPT
    assert "hallucinate" in FINANCIAL_ANALYST_SYSTEM_PROMPT
    assert "[chunk_" in FINANCIAL_ANALYST_SYSTEM_PROMPT


# ── RAG prompt ────────────────────────────────────────────────────────────────

def test_rag_prompt_contains_query():
    chunks = [make_chunk(1), make_chunk(2)]
    prompt = build_rag_prompt("What are Apple's earnings risks?", chunks)
    assert "What are Apple's earnings risks?" in prompt


def test_rag_prompt_numbers_chunks():
    chunks = [make_chunk(i) for i in range(3)]
    prompt = build_rag_prompt("test query", chunks)
    assert "[chunk_0]" in prompt
    assert "[chunk_1]" in prompt
    assert "[chunk_2]" in prompt


def test_rag_prompt_includes_metadata():
    chunks = [make_chunk(1)]
    prompt = build_rag_prompt("query", chunks)
    assert "AAPL" in prompt
    assert "news" in prompt


def test_rag_prompt_empty_chunks():
    prompt = build_rag_prompt("what are risks?", [])
    assert "what are risks?" in prompt


# ── Summary prompt ────────────────────────────────────────────────────────────

def test_summary_prompt_includes_ticker_and_focus():
    chunks = [make_chunk(1), make_chunk(2)]
    prompt = build_summary_prompt("TSLA", "risk", chunks)
    assert "TSLA" in prompt
    assert "risk" in prompt


def test_summary_prompt_numbered_chunks():
    chunks = [make_chunk(i) for i in range(4)]
    prompt = build_summary_prompt("MSFT", "performance", chunks)
    assert "[chunk_0]" in prompt
    assert "[chunk_3]" in prompt


def test_summary_prompt_requests_bullet_points():
    chunks = [make_chunk(1)]
    prompt = build_summary_prompt("GS", "regulatory", chunks)
    assert "bullet" in prompt.lower() or "key" in prompt.lower()


# ── Dataset builder ───────────────────────────────────────────────────────────

def test_training_example_format():
    from app.dataset_builder import build_examples_from_document
    doc = {
        "eventId": "evt-001",
        "rawContent": "Apple faces credit risk due to rising interest rates.",
        "sourceTicker": "AAPL",
        "sourceType": "news",
        "publishedAt": "2026-12-28",
        "entities": [{"text": "Apple", "label": "ORG", "normalizedText": "Apple Inc", "startChar": 0, "endChar": 5}],
        "relations": [{"source": "Apple Inc", "sourceLabel": "ORG", "relation": "HAS_RISK_FACTOR",
                       "target": "credit risk", "targetLabel": "RISK_FACTOR"}],
    }
    examples = build_examples_from_document(doc)
    assert len(examples) == 1
    msgs = examples[0].messages
    assert msgs[0]["role"] == "system"
    assert msgs[1]["role"] == "user"
    assert msgs[2]["role"] == "assistant"
    assert "credit risk" in msgs[1]["content"]


def test_training_example_unknown_relation_skipped():
    from app.dataset_builder import build_examples_from_document
    doc = {
        "rawContent": "Some text.",
        "sourceTicker": "AAPL",
        "sourceType": "news",
        "publishedAt": "2026-12-28",
        "relations": [{"source": "X", "sourceLabel": "ORG", "relation": "UNKNOWN_REL",
                       "target": "Y", "targetLabel": "ORG"}],
    }
    examples = build_examples_from_document(doc)
    assert len(examples) == 0
