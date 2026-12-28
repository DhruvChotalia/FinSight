import os
import httpx
from semantic_kernel.functions import kernel_function

LLM_URL = os.getenv("LLM_ENGINE_URL", "http://llm-engine:8004")


class AnalysisPlugin:
    """
    Semantic Kernel plugin — wraps Layer 4 fine-tuned Llama 3.2 LLM engine.
    The planner calls these when it needs deep analysis or company summaries.
    """

    @kernel_function(
        name="ask_financial_question",
        description=(
            "Ask the fine-tuned financial LLM a specific question about a company or market event. "
            "The LLM automatically retrieves relevant context from the document store and answers "
            "with citations. Use this for deep analytical questions requiring synthesized answers."
        ),
    )
    async def ask_financial_question(
        self,
        query: str,
        ticker: str = "",
        top_k: int = 6,
    ) -> str:
        """
        query: Financial question to answer.
        ticker: Optional company ticker to focus retrieval.
        top_k: Number of context chunks to retrieve.
        """
        payload: dict = {"query": query, "top_k": min(top_k, 15), "temperature": 0.1}
        if ticker:
            payload["ticker"] = ticker.upper()

        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(f"{LLM_URL}/ask", json=payload)
            r.raise_for_status()

        data = r.json()
        citations = data.get("citations", [])
        citation_text = ""
        if citations:
            refs = [
                f"[{c['chunkId']}] {c['sourceType']} | {c.get('publishedAt','')}"
                for c in citations[:3]
            ]
            citation_text = "\n\nSources: " + " | ".join(refs)

        return f"{data['answer']}{citation_text}"

    @kernel_function(
        name="summarize_company",
        description=(
            "Generate a focused summary of a company's risk, performance, regulatory, or sentiment profile. "
            "Returns bullet-point key findings and a narrative paragraph. "
            "Use this for structured company overviews rather than open-ended questions."
        ),
    )
    async def summarize_company(
        self,
        ticker: str,
        focus: str = "risk",
    ) -> str:
        """
        ticker: Company ticker symbol.
        focus: One of: risk | performance | regulatory | sentiment
        """
        payload = {"ticker": ticker.upper(), "focus": focus, "top_k": 8}
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(f"{LLM_URL}/summarize", json=payload)
            r.raise_for_status()

        data = r.json()
        key_points = data.get("keyPoints", [])
        bullets = "\n".join(f"• {p}" for p in key_points) if key_points else ""
        summary = data.get("summary", "")
        return f"{bullets}\n\n{summary}".strip() if bullets else summary
