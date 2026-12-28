import os
import httpx
from semantic_kernel.functions import kernel_function

RETRIEVAL_URL = os.getenv("RETRIEVAL_SERVICE_URL", "http://retrieval:8003")


class RetrievalPlugin:
    """
    Semantic Kernel plugin — wraps Layer 3 Azure AI Search hybrid retrieval.
    The planner calls these when it needs raw document evidence or news context.
    """

    @kernel_function(
        name="search_documents",
        description=(
            "Search the financial document knowledge base using hybrid retrieval "
            "(vector + BM25 + semantic reranking). Returns the most relevant passages "
            "from SEC filings and news. Use this when you need evidence from raw documents."
        ),
    )
    async def search_documents(
        self,
        query: str,
        ticker: str = "",
        top: int = 5,
    ) -> str:
        """
        query: Natural language search query.
        ticker: Optional ticker to filter results (e.g. AAPL).
        top: Number of results to return (1-10).
        """
        params: dict = {"q": query, "top": min(top, 10), "mode": "hybrid", "semantic": "true"}
        if ticker:
            params["ticker"] = ticker.upper()

        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(f"{RETRIEVAL_URL}/search", params=params)
            r.raise_for_status()

        results = r.json().get("results", [])
        if not results:
            return f"No documents found for query: {query}"

        lines = [f"Top {len(results)} results for '{query}':"]
        for i, res in enumerate(results):
            lines.append(
                f"[{i}] {res['sourceType'].upper()} | {res.get('ticker','N/A')} | "
                f"{res.get('publishedAt','unknown')}\n    {res['content'][:300]}"
            )
        return "\n\n".join(lines)

    @kernel_function(
        name="search_by_risk_factor",
        description=(
            "Search for documents discussing a specific risk factor (e.g. 'credit risk', "
            "'supply chain disruption', 'regulatory investigation'). Returns filings and "
            "news mentioning that risk. Use this to find evidence for a specific risk theme."
        ),
    )
    async def search_by_risk_factor(self, risk_factor: str, top: int = 5) -> str:
        """risk_factor: Risk factor to search for (e.g. 'liquidity risk', 'interest rate risk')."""
        params = {"q": risk_factor, "top": min(top, 10), "mode": "hybrid"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(f"{RETRIEVAL_URL}/search", params=params)
            r.raise_for_status()

        results = r.json().get("results", [])
        if not results:
            return f"No documents found mentioning risk factor: {risk_factor}"

        lines = [f"Documents mentioning '{risk_factor}':"]
        for i, res in enumerate(results):
            lines.append(
                f"[{i}] {res.get('ticker','N/A')} | {res['sourceType']} | {res.get('publishedAt','')}\n"
                f"    {res['content'][:250]}"
            )
        return "\n\n".join(lines)

    @kernel_function(
        name="get_index_stats",
        description="Get the total number of document chunks indexed in Azure AI Search.",
    )
    async def get_index_stats(self) -> str:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{RETRIEVAL_URL}/index/stats")
            r.raise_for_status()
        d = r.json()
        return f"Azure AI Search index '{d['indexName']}': {d['chunkCount']} chunks indexed"
