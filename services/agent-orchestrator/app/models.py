from pydantic import BaseModel, Field
from typing import Optional, Any


# ── Requests ──────────────────────────────────────────────────────────────────

class OrchestrateRequest(BaseModel):
    query: str = Field(..., min_length=5, description="Complex financial question for multi-agent resolution")
    ticker: Optional[str] = Field(None, description="Optional company focus")
    agent: str = Field(
        default="planner",
        description="Agent to invoke: planner | risk_analyst | news_monitor",
    )
    max_iterations: int = Field(default=5, ge=1, le=10)


class AgentStepResult(BaseModel):
    step: int
    toolCalled: str
    toolInput: dict[str, Any]
    toolOutput: str
    reasoning: str


class OrchestrateResponse(BaseModel):
    query: str
    answer: str
    agentUsed: str
    steps: list[AgentStepResult]
    toolsInvoked: list[str]
    totalSteps: int


# ── MCP tool definitions (for schema exposure) ────────────────────────────────

class MCPTool(BaseModel):
    name: str
    description: str
    inputSchema: dict[str, Any]


class MCPToolsResponse(BaseModel):
    tools: list[MCPTool]
    serverName: str
    version: str
