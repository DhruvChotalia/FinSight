"""
PlannerAgent — uses Semantic Kernel FunctionChoiceBehavior.Auto to let GPT-4o
dynamically decide which tools to call and in what order for complex queries.

This is the most flexible agent: no hardcoded tool sequence. The LLM reasons
about the query, invokes any combination of Graph/Retrieval/Analysis plugins,
and iterates until it has enough context to answer.
"""

import logging
import os
from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory
from ..kernel_factory import get_auto_execution_settings
from ..models import AgentStepResult, OrchestrateResponse

log = logging.getLogger(__name__)

PLANNER_SYSTEM_PROMPT = """You are FinSight Planner, an autonomous financial intelligence agent.

You have access to three tool groups:
- Graph.*      — query the Neo4j knowledge graph (risk profiles, company connections, paths)
- Retrieval.*  — search the Azure AI Search document store (SEC filings, news)
- Analysis.*   — call the fine-tuned Llama 3.2 LLM for deep analysis and summaries

For any financial question:
1. Decide which tools are needed and in what order.
2. Call them one at a time, using the output of each to inform the next call.
3. After gathering enough context, produce a final, grounded, cited answer.
4. Never fabricate facts. If the tools return no data, say so.

Always cite your sources by tool and query."""


async def run_planner(
    kernel: Kernel,
    query: str,
    ticker: str | None,
    max_iterations: int = 5,
) -> OrchestrateResponse:
    """
    Auto-planning loop using SK FunctionChoiceBehavior.Auto.
    GPT-4o selects and calls tools until it has a complete answer.
    """
    history = ChatHistory()
    history.add_system_message(PLANNER_SYSTEM_PROMPT)

    user_msg = query
    if ticker:
        user_msg = f"[Company focus: {ticker.upper()}]\n\n{query}"
    history.add_user_message(user_msg)

    settings = get_auto_execution_settings(max_iterations=max_iterations)
    chat_service = kernel.get_service("azure-gpt4o")

    log.info("Planner starting for query: %s", query[:80])

    response = await chat_service.get_chat_message_contents(
        chat_history=history,
        settings=settings,
        kernel=kernel,
    )

    # Reconstruct steps from function call metadata in the response
    steps: list[AgentStepResult] = []
    tools_invoked: list[str] = []
    final_answer = ""

    for i, msg in enumerate(response):
        content = str(msg)
        if hasattr(msg, "metadata") and msg.metadata:
            tool_calls = msg.metadata.get("tool_calls", [])
            for tc in tool_calls:
                tool_name = f"{tc.get('plugin', 'Unknown')}.{tc.get('function', 'unknown')}"
                tools_invoked.append(tool_name)
                steps.append(AgentStepResult(
                    step=len(steps) + 1,
                    toolCalled=tool_name,
                    toolInput=tc.get("arguments", {}),
                    toolOutput=tc.get("output", ""),
                    reasoning=tc.get("reasoning", "Auto-selected by planner"),
                ))
        else:
            final_answer = content

    if not final_answer and response:
        final_answer = str(response[-1])

    return OrchestrateResponse(
        query=query,
        answer=final_answer,
        agentUsed="planner",
        steps=steps,
        toolsInvoked=list(dict.fromkeys(tools_invoked)),   # deduplicated, order-preserving
        totalSteps=len(steps),
    )
