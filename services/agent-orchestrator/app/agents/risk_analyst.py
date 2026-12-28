"""
RiskAnalystAgent — specialized agent for comprehensive company risk analysis.

Workflow (hardcoded tool sequence for deterministic risk reports):
1. GraphPlugin.get_risk_profile     — structured risk factors + risk score
2. GraphPlugin.get_company_connections — peer exposure analysis
3. RetrievalPlugin.search_documents  — raw document evidence from filings
4. AnalysisPlugin.summarize_company  — LLM-synthesized risk summary
"""

import logging
from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory
from ..models import AgentStepResult, OrchestrateResponse

log = logging.getLogger(__name__)

RISK_ANALYST_SYSTEM = """You are a senior financial risk analyst at FinSight.
Your task is to produce a comprehensive risk report for a given company.
You have access to a knowledge graph, a document retrieval system, and a fine-tuned LLM.
Always ground your conclusions in retrieved evidence. Be specific and quantitative where possible."""


async def run_risk_analyst(kernel: Kernel, ticker: str, query: str, max_iterations: int = 5) -> OrchestrateResponse:
    steps: list[AgentStepResult] = []
    tools_invoked: list[str] = []

    # Step 1 — knowledge graph risk profile
    log.info("RiskAnalyst step 1: graph risk profile for %s", ticker)
    risk_profile = await kernel.invoke(
        plugin_name="Graph",
        function_name="get_risk_profile",
        ticker=ticker,
    )
    steps.append(AgentStepResult(
        step=1, toolCalled="Graph.get_risk_profile",
        toolInput={"ticker": ticker}, toolOutput=str(risk_profile),
        reasoning="Retrieve structured risk factors and regulatory exposures from the knowledge graph.",
    ))
    tools_invoked.append("Graph.get_risk_profile")

    # Step 2 — peer connections
    log.info("RiskAnalyst step 2: peer connections for %s", ticker)
    connections = await kernel.invoke(
        plugin_name="Graph",
        function_name="get_company_connections",
        ticker=ticker,
    )
    steps.append(AgentStepResult(
        step=2, toolCalled="Graph.get_company_connections",
        toolInput={"ticker": ticker}, toolOutput=str(connections),
        reasoning="Identify peers sharing risk factors for sector-level exposure analysis.",
    ))
    tools_invoked.append("Graph.get_company_connections")

    # Step 3 — document evidence from filings + news
    log.info("RiskAnalyst step 3: document retrieval for %s", ticker)
    evidence = await kernel.invoke(
        plugin_name="Retrieval",
        function_name="search_documents",
        query=f"{ticker} risk factors SEC filing",
        ticker=ticker,
        top=5,
    )
    steps.append(AgentStepResult(
        step=3, toolCalled="Retrieval.search_documents",
        toolInput={"query": f"{ticker} risk factors", "ticker": ticker},
        toolOutput=str(evidence),
        reasoning="Retrieve raw document evidence from SEC filings and news to ground the risk assessment.",
    ))
    tools_invoked.append("Retrieval.search_documents")

    # Step 4 — LLM synthesis
    log.info("RiskAnalyst step 4: LLM risk summary for %s", ticker)
    summary = await kernel.invoke(
        plugin_name="Analysis",
        function_name="summarize_company",
        ticker=ticker,
        focus="risk",
    )
    steps.append(AgentStepResult(
        step=4, toolCalled="Analysis.summarize_company",
        toolInput={"ticker": ticker, "focus": "risk"},
        toolOutput=str(summary),
        reasoning="Synthesize all gathered data into a structured risk summary using the fine-tuned LLM.",
    ))
    tools_invoked.append("Analysis.summarize_company")

    # Combine into final answer
    final_answer = (
        f"=== Risk Report: {ticker} ===\n\n"
        f"[Knowledge Graph Profile]\n{risk_profile}\n\n"
        f"[Peer Risk Connections]\n{connections}\n\n"
        f"[LLM Risk Summary]\n{summary}"
    )

    return OrchestrateResponse(
        query=query,
        answer=final_answer,
        agentUsed="risk_analyst",
        steps=steps,
        toolsInvoked=tools_invoked,
        totalSteps=len(steps),
    )
