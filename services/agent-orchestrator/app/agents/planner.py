"""
PlannerAgent — uses Semantic Kernel FunctionChoiceBehavior.Auto to let the model
dynamically decide which tools to call and in what order for complex queries.

This is the most flexible agent: no hardcoded tool sequence. The LLM reasons
about the query, invokes any combination of Graph/Retrieval/Analysis plugins,
and iterates until it has enough context to answer.
"""

import logging
import os
from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent, FunctionResultContent
from ..kernel_factory import SERVICE_ID, get_auto_execution_settings
from ..models import AgentStepResult, OrchestrateResponse

log = logging.getLogger(__name__)

PLANNER_SYSTEM_PROMPT = """You are FinSight Planner, an autonomous financial intelligence agent.

You have access to three tool groups:
- Graph.*      — query the Neo4j knowledge graph (risk profiles, company connections, paths)
- Retrieval.*  — search the document store (SEC filings, news)
- Analysis.*   — call the LLM for deep analysis and summaries

For any financial question:
1. Decide which tools are needed and in what order.
2. Call them one at a time, using the output of each to inform the next call.
3. After gathering enough context, produce a final, grounded, cited answer.
4. Never fabricate facts. If the tools return no data, say so.

Always cite your sources by tool and query."""


def _steps_from_history(history: ChatHistory) -> list[AgentStepResult]:
    """The kernel adds every tool call and its result to the chat history as it runs them."""
    calls: dict[str, FunctionCallContent] = {}
    steps: list[AgentStepResult] = []
    for message in history.messages:
        for item in message.items:
            if isinstance(item, FunctionCallContent):
                calls[item.id] = item
            elif isinstance(item, FunctionResultContent):
                call = calls.get(item.id)
                steps.append(AgentStepResult(
                    step=len(steps) + 1,
                    toolCalled=f"{item.plugin_name}.{item.function_name}",
                    toolInput=(call.parse_arguments() or {}) if call else {},
                    toolOutput=str(item.result),
                    reasoning="Chosen by the planner model",
                ))
    return steps


async def run_planner(
    kernel: Kernel,
    query: str,
    ticker: str | None,
    max_iterations: int = 5,
) -> OrchestrateResponse:
    """
    Auto-planning loop using SK FunctionChoiceBehavior.Auto.
    The model selects and calls tools until it has a complete answer.
    """
    history = ChatHistory()
    history.add_system_message(PLANNER_SYSTEM_PROMPT)

    user_msg = query
    if ticker:
        user_msg = f"[Company focus: {ticker.upper()}]\n\n{query}"
    history.add_user_message(user_msg)

    settings = get_auto_execution_settings(max_iterations=max_iterations)
    chat_service = kernel.get_service(SERVICE_ID)

    log.info("Planner starting for query: %s", query[:80])

    response = await chat_service.get_chat_message_contents(
        chat_history=history,
        settings=settings,
        kernel=kernel,
    )

    steps = _steps_from_history(history)
    final_answer = str(response[-1]) if response else ""

    return OrchestrateResponse(
        query=query,
        answer=final_answer,
        agentUsed="planner",
        steps=steps,
        toolsInvoked=list(dict.fromkeys(s.toolCalled for s in steps)),   # deduplicated, order-preserving
        totalSteps=len(steps),
    )
