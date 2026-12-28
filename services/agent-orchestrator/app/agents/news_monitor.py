"""
NewsMonitorAgent — specialized agent for real-time news sentiment and event analysis.

Workflow:
1. RetrievalPlugin.search_documents  — latest news chunks for the ticker
2. AnalysisPlugin.ask_financial_question — sentiment + event synthesis
3. GraphPlugin.get_risk_profile       — cross-reference news events with known risk factors
"""

import logging
from semantic_kernel import Kernel
from ..models import AgentStepResult, OrchestrateResponse

log = logging.getLogger(__name__)


async def run_news_monitor(kernel: Kernel, ticker: str, query: str) -> OrchestrateResponse:
    steps: list[AgentStepResult] = []
    tools_invoked: list[str] = []

    # Step 1 — latest news retrieval filtered by source_type=news
    log.info("NewsMonitor step 1: news retrieval for %s", ticker)
    news_results = await kernel.invoke(
        plugin_name="Retrieval",
        function_name="search_documents",
        query=f"{ticker} latest news earnings announcement",
        ticker=ticker,
        top=6,
    )
    steps.append(AgentStepResult(
        step=1, toolCalled="Retrieval.search_documents",
        toolInput={"query": f"{ticker} latest news", "ticker": ticker, "top": 6},
        toolOutput=str(news_results),
        reasoning="Retrieve the most recent news articles for the company using hybrid search.",
    ))
    tools_invoked.append("Retrieval.search_documents")

    # Step 2 — sentiment + event analysis via LLM
    log.info("NewsMonitor step 2: sentiment analysis for %s", ticker)
    sentiment_answer = await kernel.invoke(
        plugin_name="Analysis",
        function_name="ask_financial_question",
        query=f"What is the current market sentiment and key news events for {ticker}? What are the most material recent developments?",
        ticker=ticker,
        top_k=6,
    )
    steps.append(AgentStepResult(
        step=2, toolCalled="Analysis.ask_financial_question",
        toolInput={"query": "sentiment and key news events", "ticker": ticker},
        toolOutput=str(sentiment_answer),
        reasoning="Use the fine-tuned LLM to synthesize sentiment and identify material events from retrieved news.",
    ))
    tools_invoked.append("Analysis.ask_financial_question")

    # Step 3 — cross-reference with knowledge graph risk factors
    log.info("NewsMonitor step 3: risk cross-reference for %s", ticker)
    risk_context = await kernel.invoke(
        plugin_name="Graph",
        function_name="get_risk_profile",
        ticker=ticker,
    )
    steps.append(AgentStepResult(
        step=3, toolCalled="Graph.get_risk_profile",
        toolInput={"ticker": ticker}, toolOutput=str(risk_context),
        reasoning="Cross-reference news events with known risk factors from the knowledge graph.",
    ))
    tools_invoked.append("Graph.get_risk_profile")

    final_answer = (
        f"=== News & Sentiment Monitor: {ticker} ===\n\n"
        f"[Latest News Retrieval]\n{news_results}\n\n"
        f"[Sentiment & Event Analysis]\n{sentiment_answer}\n\n"
        f"[Risk Factor Cross-Reference]\n{risk_context}"
    )

    return OrchestrateResponse(
        query=query,
        answer=final_answer,
        agentUsed="news_monitor",
        steps=steps,
        toolsInvoked=tools_invoked,
        totalSteps=len(steps),
    )
