import os
import httpx
from semantic_kernel.functions import kernel_function

GRAPH_URL = os.getenv("GRAPH_SERVICE_URL", "http://knowledge-graph:8002")


class GraphPlugin:
    """
    Semantic Kernel plugin — wraps Layer 2 Neo4j knowledge graph API.
    The planner calls these functions when it needs structured entity/risk data.
    """

    @kernel_function(
        name="get_risk_profile",
        description=(
            "Retrieve the full risk profile for a company from the knowledge graph. "
            "Returns risk factors, regulatory exposures, associated persons, and risk score. "
            "Use this when asked about a company's risks, compliance exposure, or executive connections."
        ),
    )
    async def get_risk_profile(self, ticker: str) -> str:
        """ticker: Stock ticker symbol (e.g. AAPL, TSLA, JPM)"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{GRAPH_URL}/company/{ticker.upper()}/risk-profile")
            if r.status_code == 404:
                return f"No risk profile found for {ticker} in the knowledge graph."
            r.raise_for_status()
            data = r.json()
            lines = [
                f"Company: {data['companyName']} ({data['ticker']})",
                f"Illustrative risk score (demo value, not calculated): {data['riskScore']}/10",
                f"Risk Factors: {', '.join(data['riskFactors']) or 'none recorded'}",
                f"Regulated by: {', '.join(data['regulatoryExposures']) or 'none recorded'}",
                f"Regulators and rules mentioned in its documents (not necessarily its regulators): "
                f"{', '.join(data.get('mentionedRegulators', [])) or 'none recorded'}",
                f"Associated Persons: {', '.join(data['associatedPersons']) or 'none recorded'}",
                f"Documents in Graph: {data['documentCount']}",
            ]
            return "\n".join(lines)

    @kernel_function(
        name="get_risk_evidence",
        description=(
            "Get the risks a company describes in its own SEC 10-K filing, each with the exact sentence "
            "from the filing. Use this when an answer needs proof or quotes for a company's risks."
        ),
    )
    async def get_risk_evidence(self, ticker: str) -> str:
        """ticker: Stock ticker symbol (e.g. AAPL, TSLA, JPM)"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{GRAPH_URL}/company/{ticker.upper()}/risk-evidence")
            r.raise_for_status()
        rows = r.json()
        if not rows:
            return f"No filing evidence is stored for {ticker}."
        return "\n".join(f'- {e["risk"]}: "{e["quote"]}" (10-K filed {e["publishedAt"]})' for e in rows)

    @kernel_function(
        name="get_company_connections",
        description=(
            "Find companies most closely connected to a given company via shared risk factors. "
            "Use this for peer comparison, sector contagion analysis, or correlation research."
        ),
    )
    async def get_company_connections(self, ticker: str) -> str:
        """ticker: Stock ticker symbol"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{GRAPH_URL}/company/{ticker.upper()}/connections")
            r.raise_for_status()
            data = r.json()
            connections = data.get("connections", [])
            if not connections:
                return f"No peer connections found for {ticker}."
            lines = [f"Peers of {ticker} by shared risk exposure:"]
            for c in connections[:5]:
                lines.append(
                    f"  {c['ticker']} ({c['name']}): shared risks = {', '.join(c['sharedRiskFactors'][:3])}"
                )
            return "\n".join(lines)

    @kernel_function(
        name="get_shortest_path",
        description=(
            "Find the shortest relationship path between two companies in the knowledge graph. "
            "Use this to explain indirect exposure or hidden connections between firms."
        ),
    )
    async def get_shortest_path(self, source_ticker: str, target_ticker: str) -> str:
        """source_ticker: Starting company. target_ticker: Destination company."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{GRAPH_URL}/company/{source_ticker.upper()}/path-to/{target_ticker.upper()}"
            )
            if r.status_code == 404:
                return f"No path found between {source_ticker} and {target_ticker} within 6 hops."
            r.raise_for_status()
            data = r.json()
            steps = " → ".join(
                f"{s['node']} ({s.get('relationship', '')})" for s in data["path"]
            )
            return f"Path ({data['pathLength']} hops): {steps}"

    @kernel_function(
        name="get_graph_stats",
        description="Get high-level statistics about the knowledge graph: node and relationship counts.",
    )
    async def get_graph_stats(self) -> str:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{GRAPH_URL}/graph/stats")
            r.raise_for_status()
            d = r.json()
            return (
                f"Graph: {d['totalNodes']} nodes | {d['totalRelationships']} relationships | "
                f"{d['companyCount']} companies | {d['riskFactorCount']} risk factors | "
                f"{d['documentCount']} documents"
            )
