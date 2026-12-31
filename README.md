# FinSight — Enterprise Financial Intelligence Platform

> 10-layer AI platform for financial risk intelligence. The pipeline supports ingesting news and SEC filings via Kafka, extracts entities with spaCy NLP, builds a Neo4j knowledge graph, and includes multi-agent AI analysts built on Semantic Kernel + MCP. Runs locally as 19 Docker containers with OpenTelemetry observability, on a hand-curated demo dataset of 10 companies, with a source and date for every risk factor, company link and alert, and illustrative risk scores.

---

## Status

| Part | State |
|---|---|
| NLP pipeline, knowledge graph, gateway, dashboard, C# alerts service, tracing and monitoring | **Runs locally** with Docker Compose, no cloud accounts needed |
| Filing, news and price ingestion | **Runs locally.** 10-K risk sections from SEC EDGAR for 7 companies, plus headlines (NewsAPI) and daily closing prices (Alpha Vantage) for 8, go through Kafka and the Java consumer (Compose profiles `ingestion`, `news` and `market`). News and prices need free API keys, filings a contact email |
| LLM answers and AI agents | **Runs locally** with a free Gemini API key. Claude and Azure OpenAI can be selected instead (`LLM_PROVIDER`) |
| Document search | **Runs locally** on Neo4j: keyword and vector search combined, with free Gemini embeddings. Azure AI Search can be selected (`SEARCH_PROVIDER`) but hasn't been run |
| Teams alerts and Microsoft 365 calendar | Alerts are posted to a Teams workflow link and retried if Teams is down. Tested against a stand-in that checks Microsoft's documented format, **not against real Teams**. The calendar needs Microsoft Graph credentials and hasn't been run |
| Llama 3.2 fine-tuning | **Done.** Llama 3.2 3B fine-tuned with QLoRA for financial news sentiment: macro-F1 0.894 on 2,333 held-out posts, against 0.544 before training and 0.744 for TF-IDF. Shrunk to 2 GB for CPUs (macro-F1 0.892), it labels news headlines; a [GitHub workflow](.github/workflows/sentiment.yml) tests this path with the real model. [Model](https://huggingface.co/DhruvChotalia/Llama-3.2-3B-FinSight-Sentiment), [results and method](services/llm-engine/fine_tuning/README.md) |
| AKS and Azure Container Apps | Manifests, Bicep files and a deploy workflow are written, **not deployed**. The deploy workflow fails without Azure credentials |

---

## Screenshots

### Risk dashboard
![FinSight dashboard with watched companies, illustrative risk scores and alerts](docs/screenshots/dashboard-overview.png)

### Knowledge graph (Neo4j)
![Neo4j graph of 71 nodes and 89 relationships](docs/screenshots/neo4j-graph.png)

### Monitoring (Grafana)
![Grafana dashboard with service status, latency, request rates and illustrative risk scores](docs/screenshots/grafana-dashboard.png)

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
│  Layer 2  │  Neo4j Knowledge Graph      │  71 nodes · 89 edges     │
│  Layer 3  │  Azure AI Search            │  Hybrid search, needs keys│
│  Layer 4  │  Azure OpenAI (GPT-4o)      │  RAG engine, needs keys   │
│  Layer 5  │  Semantic Kernel + MCP      │  Multi-agent orchestration│
│  Layer 6  │  C#/.NET + Microsoft Graph  │  Enterprise connectors    │
│  Layer 7  │  AKS + Azure Container Apps │  Manifests, not deployed  │
│  Layer 8  │  React + FastAPI Gateway    │  Bloomberg-style dashboard│
│  Layer 9  │  OTel + Prometheus + Grafana│  Full observability stack │
│  Layer 10 │  Testcontainers + k6 + PW   │  Integration & load tests │
└─────────────────────────────────────────────────────────────────────┘
```

**Layer 4:** RAG engine, plus a [fine-tuned Llama 3.2 3B](services/llm-engine/fine_tuning/README.md) that labels news headlines.

**Data flow (with Azure keys configured):**  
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
| `llm-engine` | 8004 | Python + Azure AI Foundry | RAG assembly and LLM inference |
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
| `kafka-exporter` | — | Kafka Exporter | Kafka metrics for Prometheus |
| `redis` | 6379 | Redis | Saves repeated answers for a day and question vectors for a week |
| `zookeeper` | 2181 | Zookeeper | Kafka coordination |

---

## Knowledge Graph

Seeded by [`scripts/seed_neo4j.py`](scripts/seed_neo4j.py) with a small, hand-curated demo dataset:

- **10 companies tracked:** AAPL, NVDA, JPM, GS, MSFT, AMZN, BAC, TSLA, META, BRK.B
- **71 nodes:** Company (10), RiskFactor (33), Regulator (20), Alert (8)
- **89 relationships:** HAS_RISK (33), REGULATED_BY (38), RELATED_TO (10), HAS_ALERT (8)

**Sources.** Every risk factor, regulator link, company link and alert stores a `source_url` and an `as_of` date in Neo4j. They were picked by hand from company reports, regulators and news coverage, not extracted from filings by the pipeline. They are snapshots, mostly from 2023 and 2024, and aren't updated.

**Illustrative values.** The risk scores and alert severities were made up for the demo. They aren't calculated from anything, and the alerts service raises its alerts from those scores.

Query the graph at `http://localhost:7474` with credentials `neo4j / finsight_local`:
```cypher
// View full risk network
MATCH (c:Company)-[r]->(n) RETURN c, r, n

// Alerts with their sources
MATCH (c:Company)-[:HAS_ALERT]->(a:Alert) RETURN c.name, a.title, a.as_of, a.source_url

// Risk factors with their sources
MATCH (c:Company)-[:HAS_RISK]->(r:RiskFactor) RETURN c.ticker, r.description, r.as_of, r.source_url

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

# Build and start all 19 containers
docker compose build
docker compose up -d

# Seed Neo4j with the demo dataset (this clears the graph first)
pip install neo4j
python scripts/seed_neo4j.py
```

The stack starts on the placeholder values in each service's `.env.example`. To use real Azure keys, copy that file to `.env` in the same folder (git-ignored), fill it in, and point the service's `env_file` entry in `docker-compose.yml` at it. Never put real keys in `.env.example`: it is tracked by Git.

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
| `AZURE_FOUNDRY_ENDPOINT` | llm-engine | Azure AI Foundry endpoint for the chat model |
| `AZURE_FOUNDRY_API_KEY` | llm-engine | Azure AI Foundry key |
| `AZURE_FOUNDRY_DEPLOYMENT_NAME` | llm-engine | Chat model deployment name |
| `AZURE_OPENAI_ENDPOINT` | agent-orchestrator, retrieval | Azure OpenAI resource URL (planner, embeddings) |
| `AZURE_OPENAI_API_KEY` | agent-orchestrator, retrieval | Azure OpenAI key |
| `AZURE_SEARCH_ENDPOINT` | retrieval | Azure AI Search endpoint |
| `AZURE_SEARCH_API_KEY` | retrieval | Azure AI Search admin key |
| `NEO4J_URI` | knowledge-graph | Bolt URI (default: bolt://neo4j:7687) |
| `NEO4J_PASSWORD` | knowledge-graph | Neo4j password |

---

## Tech Stack Summary

| Skill Area | Technology Used |
|---|---|
| Event streaming | Apache Kafka 7.6, Confluent Platform |
| NLP / NER | spaCy 3.7.4, en_core_web_lg model |
| Knowledge graph | Neo4j 5.18, Cypher query language |
| Vector search | Azure AI Search (hybrid BM25 + vector), not configured by default |
| LLM inference | azure-ai-inference SDK, Azure OpenAI GPT-4o planner, not configured by default |
| Agent framework | Semantic Kernel 1.9, MCP tool protocol |
| Enterprise integration | C# / ASP.NET Core 8, Microsoft Graph SDK 5.56, EF Core 8, SignalR |
| Container orchestration | Docker Compose (19 services); AKS manifests and Container Apps Bicep, not deployed |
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
│   ├── llm-engine/            # Layer 4 — RAG engine, Llama fine-tuning notebook
│   ├── agent-orchestrator/    # Layer 5 — Semantic Kernel + MCP
│   ├── graph-integration/     # Layer 6 — C#/.NET Microsoft Graph
│   ├── gateway/               # Layer 8 — FastAPI gateway
│   ├── observability/         # Layer 9 — OTel shared module
│   └── ingestion/             # Layer 0 — Kafka producers/consumers
├── frontend/                  # Layer 8 — React dashboard
├── k8s/                       # Layer 7 — AKS manifests (not deployed)
├── infra/
│   ├── container-apps/        # Layer 7 — Container Apps Bicep (not deployed)
│   └── monitoring/            # Prometheus, Alertmanager, Grafana dashboards
├── tests/                     # Layer 10 — k6, Playwright, integration
├── scripts/
│   └── seed_neo4j.py          # Seeds the hand-curated demo dataset
└── docker-compose.yml         # 19-container orchestration
```

---

## Key Design Decisions

- **Graceful degradation** — all services start without external credentials (Azure keys optional); core graph + NLP functions run fully locally
- **Independent health** — each service exposes `/health`; the gateway combines them and reports `degraded` when one is down
- **Prometheus-native metrics** — `prometheus_client` mounted directly at `/metrics` on every Python service, independent of OTel wiring
- **Demo data, clearly labelled** — Neo4j is seeded with a hand-curated dataset. Its risk factors, links and alerts each have a source and date, and the risk scores are marked illustrative. The graph and dashboard work without external feeds
