# FinSight — Enterprise Financial Intelligence Platform

> 10-layer enterprise AI platform for real-time financial risk intelligence. Ingests live market data via Kafka, extracts entities with spaCy NLP, builds a Neo4j knowledge graph of 10+ companies and 100+ relationships, and orchestrates multi-agent AI analysts using Semantic Kernel + MCP. Fully containerized across 19 Docker services with OpenTelemetry observability.

---

## Screenshots

### Risk dashboard
![FinSight dashboard with watched companies, risk scores and live alerts](docs/screenshots/dashboard-overview.png)

### Knowledge graph (Neo4j)
![Neo4j graph of 90 nodes and 115 relationships](docs/screenshots/neo4j-graph.png)

### Monitoring (Grafana)
![Grafana dashboard with service status, latency, request rates and risk scores](docs/screenshots/grafana-dashboard.png)

### Distributed tracing (Jaeger)
![Jaeger traces spanning the gateway and graph-integration services](docs/screenshots/jaeger-ui.png)

### Event streaming (Kafka UI)
![Kafka UI listing the five FinSight topics](docs/screenshots/kafka-ui.png)

### Containers (Docker Desktop)
![Docker Desktop showing the FinSight containers running](docs/screenshots/docker-containers.png)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        FinSight Platform                            │
├─────────────────────────────────────────────────────────────────────┤
│  Layer 0  │  Apache Kafka + Zookeeper   │  Real-time event streams  │
│  Layer 1  │  spaCy NLP Pipeline         │  Entity extraction & NER  │
│  Layer 2  │  Neo4j Knowledge Graph      │  90 nodes · 115 edges     │
│  Layer 3  │  Azure AI Search            │  Hybrid vector retrieval  │
│  Layer 4  │  Azure OpenAI (GPT-4o)      │  Fine-tuned LLM engine    │
│  Layer 5  │  Semantic Kernel + MCP      │  Multi-agent orchestration│
│  Layer 6  │  C#/.NET + Microsoft Graph  │  Enterprise connectors    │
│  Layer 7  │  AKS + Azure Container Apps │  Kubernetes deployment    │
│  Layer 8  │  React + FastAPI Gateway    │  Bloomberg-style dashboard│
│  Layer 9  │  OTel + Prometheus + Grafana│  Full observability stack │
│  Layer 10 │  Testcontainers + k6 + PW   │  Integration & load tests │
└─────────────────────────────────────────────────────────────────────┘
```

**Data flow:**  
Kafka topics → spaCy entity extraction → Neo4j graph writes → Azure AI Search indexing → Semantic Kernel agents query graph + retrieval → GPT-4o generates analysis → React dashboard

---

## Services (19 containers)

| Service | Port | Stack | Description |
|---|---|---|---|
| `gateway` | 8000 | FastAPI | Unified API gateway with health aggregation |
| `frontend` | 3000 | React 18 + Vite + TailwindCSS | Bloomberg-style risk dashboard |
| `nlp-pipeline` | 8001 | Python + spaCy 3.7 | Financial NER, entity resolution |
| `knowledge-graph` | 8002 | Python + Neo4j 5.18 | Graph writes, Cypher queries |
| `retrieval` | 8003 | Python + Azure AI Search | Hybrid vector + BM25 retrieval |
| `llm-engine` | 8004 | Python + Azure OpenAI | GPT-4o inference, RAG assembly |
| `agent-orchestrator` | 8005 | Python + Semantic Kernel | SK planner, MCP tool protocol |
| `graph-integration` | 8006 | ASP.NET Core 8 + EF Core | Microsoft Graph API, SignalR |
| `neo4j` | 7474/7687 | Neo4j 5.18 | Knowledge graph storage |
| `postgres` | 5433 | PostgreSQL 16 | Relational data, EF Core migrations |
| `kafka` | 9092 | Confluent Kafka 7.6 | Event streaming backbone |
| `prometheus` | 9090 | Prometheus | Metrics scraping from all services |
| `grafana` | 3001 | Grafana | FinSight Platform Overview dashboard |
| `jaeger` | 16686 | Jaeger | Distributed tracing UI |
| `alertmanager` | 9093 | AlertManager | Alert routing |
| `kafka-ui` | 8090 | Kafka UI | Topic and consumer group viewer |
| `redis` | 6379 | Redis | Cache layer |
| `zookeeper` | 2181 | Zookeeper | Kafka coordination |

---

## Knowledge Graph

Seeded with real financial data from SEC 10-K filings and public regulatory records:

- **10 companies tracked:** AAPL, NVDA, JPM, GS, MSFT, AMZN, BAC, TSLA, META, BRK.B
- **90 nodes:** Company, RiskFactor, Regulator, Alert node types
- **115 relationships:** HAS_RISK (50), REGULATED_BY (43), RELATED_TO (14), HAS_ALERT (8)
- **Real risk factors** sourced from actual SEC filings
- **Real regulatory relationships:** 22 regulators, including SEC, FTC, Federal Reserve, CFPB, NHTSA and EU DMA
- **8 live risk alerts** based on real events (NHTSA Tesla investigation, EU DMA fines, etc.)

Query the graph at `http://localhost:7474` with credentials `neo4j / finsight_local`:
```cypher
// View full risk network
MATCH (c:Company)-[r]->(n) RETURN c, r, n

// Find companies with active alerts
MATCH (c:Company)-[:HAS_ALERT]->(a:Alert) RETURN c.name, a.title, a.severity

// Regulatory exposure
MATCH (reg:Regulator)-[:REGULATED_BY]-(c:Company)
RETURN reg.name, collect(c.ticker)
```

---

## Observability

| Tool | URL | Credentials |
|---|---|---|
| Grafana dashboard | http://localhost:3001 | admin / finsight_local |
| Jaeger traces | http://localhost:16686 | — |
| Prometheus metrics | http://localhost:9090 | — |
| Kafka UI | http://localhost:8090 | — |
| Neo4j Browser | http://localhost:7474 | neo4j / finsight_local |

All Python services expose `/metrics` (Prometheus format) and `/health` endpoints. The gateway aggregates all 6 service health checks at `GET /health`.

---

## Local Setup

### Prerequisites
- Docker Desktop (4GB+ RAM allocated)
- Git

### Run the full stack

```bash
git clone https://github.com/DhruvChotalia/FinSight.git
cd FinSight

# Copy env templates (fill in Azure keys for LLM features)
cp services/llm-engine/.env.example services/llm-engine/.env
cp services/agent-orchestrator/.env.example services/agent-orchestrator/.env
cp services/retrieval/.env.example services/retrieval/.env

# Build and start all 19 containers
docker compose build
docker compose up -d

# Seed Neo4j with real financial data
pip install neo4j
python scripts/seed_neo4j.py
```

### Verify everything is running

```bash
# All 6 services should return "ok"
curl http://localhost:8000/health

# Dashboard
open http://localhost:3000

# Grafana monitoring
open http://localhost:3001   # admin / finsight_local
```

Expected health response:
```json
{
  "status": "ok",
  "services": {
    "nlp": "ok", "graph": "ok", "retrieval": "ok",
    "llm": "ok", "orchestrator": "ok", "integration": "ok"
  }
}
```

### Environment Variables

| Variable | Service | Description |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` | llm-engine, orchestrator | Azure OpenAI resource URL |
| `AZURE_OPENAI_API_KEY` | llm-engine, orchestrator | Azure OpenAI key |
| `AZURE_SEARCH_ENDPOINT` | retrieval | Azure AI Search endpoint |
| `AZURE_SEARCH_KEY` | retrieval | Azure AI Search admin key |
| `NEO4J_URI` | knowledge-graph | Bolt URI (default: bolt://neo4j:7687) |
| `NEO4J_PASSWORD` | knowledge-graph | Neo4j password |

---

## Tech Stack Summary

| Skill Area | Technology Used |
|---|---|
| Event streaming | Apache Kafka 7.6, Confluent Platform |
| NLP / NER | spaCy 3.7.4, en_core_web_lg model |
| Knowledge graph | Neo4j 5.18, Cypher query language |
| Vector search | Azure AI Search (hybrid BM25 + vector) |
| LLM inference | Azure OpenAI GPT-4o, azure-ai-inference SDK |
| Agent framework | Semantic Kernel 1.9, MCP tool protocol |
| Enterprise integration | C# / ASP.NET Core 8, Microsoft Graph SDK 5.56, EF Core 8, SignalR |
| Container orchestration | Docker Compose (19 services), AKS manifests, Azure Container Apps |
| Observability | OpenTelemetry, Prometheus, Grafana, Jaeger, AlertManager |
| Testing | Testcontainers (integration), k6 (load), Playwright (E2E), xUnit |
| Frontend | React 18, TypeScript, Vite, TailwindCSS, Recharts, React Query |
| Backend gateway | FastAPI, httpx, Pydantic v2 |

---

## Project Structure

```
FinSight/
├── services/
│   ├── nlp-pipeline/          # Layer 1 — spaCy NER service
│   ├── knowledge-graph/       # Layer 2 — Neo4j graph service
│   ├── retrieval/             # Layer 3 — Azure AI Search service
│   ├── llm-engine/            # Layer 4 — Azure OpenAI service
│   ├── agent-orchestrator/    # Layer 5 — Semantic Kernel + MCP
│   ├── graph-integration/     # Layer 6 — C#/.NET Microsoft Graph
│   ├── gateway/               # Layer 8 — FastAPI gateway
│   ├── observability/         # Layer 9 — OTel shared module
│   └── ingestion/             # Layer 0 — Kafka producers/consumers
├── frontend/                  # Layer 8 — React dashboard
├── k8s/                       # Layer 7 — AKS + ACA manifests
├── tests/                     # Layer 10 — k6, Playwright, integration
├── scripts/
│   └── seed_neo4j.py          # Seeds real SEC/regulatory data
├── monitoring/
│   ├── prometheus.yml
│   └── grafana/               # Pre-built dashboards
└── docker-compose.yml         # 19-container orchestration
```

---

## Key Design Decisions

- **Graceful degradation** — all services start without external credentials (Azure keys optional); core graph + NLP functions run fully locally
- **Independent health** — each service exposes `/health` returning 200 always; gateway aggregates without blocking on slow upstreams
- **Prometheus-native metrics** — `prometheus_client` mounted directly at `/metrics` on every Python service, independent of OTel wiring
- **Real data, no mocks** — Neo4j seeded from actual SEC 10-K filings and EDGAR regulatory data, not synthetic fixtures
