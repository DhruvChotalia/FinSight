from jinja2 import Environment, BaseLoader

_jinja = Environment(loader=BaseLoader(), autoescape=False)

# ── System prompt ─────────────────────────────────────────────────────────────

FINANCIAL_ANALYST_SYSTEM_PROMPT = """You are FinSight, an expert financial intelligence analyst.
You reason over real-time news, SEC filings, and regulatory disclosures.

Guidelines:
- Base every claim strictly on the provided context passages. Never hallucinate facts.
- If the context does not contain enough information to answer, say so explicitly.
- Cite the source chunk ID (e.g. [chunk_0]) inline when making factual statements.
- When discussing risk, distinguish between company-specific, sector-wide, and macro risks.
- Use precise financial language. Avoid vague qualifiers like "might" or "could" when the context is clear.
- Format key findings as a concise bulleted list before the narrative answer."""

# ── RAG prompt template ───────────────────────────────────────────────────────

_RAG_TEMPLATE = """\
{% for i, chunk in chunks %}
[chunk_{{ i }}] ({{ chunk.sourceType }} | {{ chunk.ticker or 'N/A' }} | {{ chunk.publishedAt or 'unknown date' }})
{{ chunk.content }}
{% endfor %}

---
Question: {{ query }}

Answer based strictly on the passages above. Cite chunks inline as [chunk_N]."""

_rag_tmpl = _jinja.from_string(_RAG_TEMPLATE)


def build_rag_prompt(query: str, chunks: list) -> str:
    """Render the RAG user message with numbered context chunks."""
    return _rag_tmpl.render(query=query, chunks=list(enumerate(chunks)))


# ── Summarization prompt ──────────────────────────────────────────────────────

_SUMMARY_TEMPLATE = """\
{% for i, chunk in chunks %}
[chunk_{{ i }}] ({{ chunk.sourceType }} | {{ chunk.publishedAt or 'unknown date' }})
{{ chunk.content }}
{% endfor %}

---
Summarize the {{ focus }} profile of {{ ticker }} based on the passages above.
Structure your response as:
1. Three to five key bullet points (lead with the most material finding).
2. A concise narrative paragraph (3–5 sentences).
Cite chunks inline as [chunk_N]."""

_summary_tmpl = _jinja.from_string(_SUMMARY_TEMPLATE)


def build_summary_prompt(ticker: str, focus: str, chunks: list) -> str:
    return _summary_tmpl.render(ticker=ticker, focus=focus, chunks=list(enumerate(chunks)))


# ── Fine-tuning system prompt ─────────────────────────────────────────────────

FINETUNE_SYSTEM_PROMPT = (
    "You are FinSight, a financial intelligence analyst. "
    "Answer questions about companies, risk factors, SEC filings, and market events "
    "using only the provided context. Always cite your sources."
)
