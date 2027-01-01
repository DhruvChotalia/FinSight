# FinSight — Enterprise Financial Intelligence Platform

> 10-layer AI platform for financial risk intelligence. It pulls in SEC filings, news and closing prices through Kafka, extracts entities with spaCy, builds a Neo4j knowledge graph, and answers questions with cited sources through a RAG pipeline and Semantic Kernel + MCP agents. It runs locally with Docker Compose and OpenTelemetry observability. Risk scores are illustrative.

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
| Graph algorithms | **Runs locally** with Neo4j Graph Data Science: Louvain community detection groups companies by the risks they share (shown on the dashboard), and shortest path traces how two companies connect |
| Kubernetes | **Tested on GitHub.** When a service or manifest changes, a [workflow](.github/workflows/kubernetes.yml) deploys nine services to a temporary kind cluster and tests them there, including under load |
| Azure Container Apps | **Deployed and tested** on January 1, 2027: the MCP server with the three services its tools need, reading from a free Neo4j Aura database. Calls need a key and the app shuts down when idle. It isn't kept online between demos; see the [test record](docs/azure-deployment.md). [One script](infra/container-apps/deploy.sh) recreates it, and a [workflow](.github/workflows/container-apps.yml) tests the same containers together |
| AKS | Manifests and a deploy workflow are written, **not deployed**. The workflow fails without Azure credentials |

---

## Screenshots

### Risk dashboard
![FinSight dashboard with watched companies, illustrative risk scores and the companies that share risks](docs/screenshots/dashboard-overview.png)

### Company page
![JPMorgan page with its latest closing price, risk factors, regulators and the companies it shares risks with](docs/screenshots/company-detail.png)

### Knowledge graph (Neo4j)
![Neo4j graph of the demo dataset, 71 nodes and 89 relationships](docs/screenshots/neo4j-graph.png)

### MCP server on Azure Container Apps
![Azure portal showing the FinSight MCP server running in Canada Central, with the subscription ID and address covered](docs/screenshots/azure-container-app.png)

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
│  Layer 2  │  Neo4j + Graph Data Science │  Cypher, Louvain, paths   │
│  Layer 3  │  Neo4j or Azure AI Search   │  Keyword + vector search  │
│  Layer 4  │  Gemini, Claude or Azure    │  RAG answers with sources │
│  Layer 5  │  Semantic Kernel + MCP      │  Multi-agent orchestration│
│  Layer 6  │  C#/.NET + Microsoft Graph  │  Enterprise connectors    │
│  Layer 7  │  Kubernetes + Container Apps│  kind tests, Azure demo   │
│  Layer 8  │  React + FastAPI Gateway    │  Bloomberg-style dashboard│
│  Layer 9  │  OTel + Prometheus + Grafana│  Full observability stack │
│  Layer 10 │  Testcontainers + k6 + PW   │  Integration & load tests │
└─────────────────────────────────────────────────────────────────────┘
```

**Layer 4:** RAG engine, plus a [fine-tuned Llama 3.2 3B](services/llm-engine/fine_tuning/README.md) that labels news headlines.

**Data flow:**  
SEC EDGAR, NewsAPI and Alpha Vantage → Kafka → Java consumer → spaCy entity extraction → Neo4j graph and search index → RAG engine and Semantic Kernel agents → React dashboard

---

## Services

`docker compose up` starts the 19 containers below. The ingestion containers are optional (see [Load real data](#load-real-data)).

| Service | Port | Stack | Description |
|---|---|---|---|
| `gateway` | 8000 | FastAPI | Unified API gateway with health aggregation |
| `frontend` | 3000 | React 18 + Vite + TailwindCSS | Bloomberg-style risk dashboard |
| `nlp-pipeline` | 8001 | Python + spaCy 3.7 | Financial NER, entity resolution |
| `knowledge-graph` | 8002 | Python + Neo4j 5.18 | Graph writes, Cypher queries, community detection |
| `retrieval` | 8003 | Python + Neo4j or Azure AI Search | Combined keyword and vector search |
| `llm-engine` | 8004 | Python + Gemini, Claude or Azure | RAG answers with cited sources |
| `agent-orchestrator` | 8005 | Python + Semantic Kernel | SK planner, MCP tool protocol |
| `graph-integration` | 8006 | ASP.NET Core 8 + EF Core | Alerts, SignalR, Teams, Microsoft Graph |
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

The graph has two kinds of data.

**1. Demo data.** [`scripts/seed_neo4j.py`](scripts/seed_neo4j.py) loads a small, hand-curated dataset:

- **10 companies:** AAPL, NVDA, JPM, GS, MSFT, AMZN, BAC, TSLA, META, BRK.B
- **71 nodes:** Company (10), RiskFactor (33), Regulator (20), Alert (8)
- **89 relationships:** HAS_RISK (33), REGULATED_BY (38), RELATED_TO (10), HAS_ALERT (8)

**2. Ingested data.** Filings, news and prices add to it. On December 31, 2026 the local graph held 11 companies, 56 risk factors and 88 documents (40 from SEC filings, 40 news articles, 8 price updates). Seven companies have risks extracted from their own 10-K filings, each with a quote from the filing.

**Communities.** `GET /graph/communities` runs Louvain on the number of risks each pair of companies shares. With the data above, the seven companies with ingested filings form one group (AAPL, AMZN, GS, JPM, MSFT, NVDA, TSLA) and the other four stand alone. That mostly shows which companies have filings loaded, not a hidden market pattern.

**Sources in the demo data.** Every risk factor, regulator link, company link and alert stores a `source_url` and an `as_of` date in Neo4j. They were picked by hand from company reports, regulators and news coverage, not extracted from filings by the pipeline. They are snapshots, mostly from 2023 and 2024, and aren't updated.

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

The stack starts on the placeholder values in each service's `.env.example`. To add a key, create a `.env` file in the same folder with just the values you want to change, then run `docker compose up -d` again. `.env` is git-ignored. Never put real keys in `.env.example`: it is tracked by Git.

For chat and document search, a free Gemini key is enough. Set `GEMINI_API_KEY` in `services/llm-engine/.env`, `services/retrieval/.env` and `services/agent-orchestrator/.env`.

### Load real data

Put your settings in `services/ingestion/producers/.env`. The `ingestion` profile also starts the Kafka consumer, so news and prices need it too:

```bash
# 10-K filings only, needs EDGAR_USER_AGENT (a contact email)
docker compose --profile ingestion up -d

# Filings, headlines (NEWS_API_KEY) and closing prices (ALPHA_VANTAGE_KEY)
docker compose --profile ingestion --profile news --profile market up -d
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
| `LLM_PROVIDER` | llm-engine, agent-orchestrator | `gemini`, `claude` or `azure` |
| `GEMINI_API_KEY` | llm-engine, agent-orchestrator, retrieval | Answers, agents and embeddings |
| `ANTHROPIC_API_KEY` | llm-engine, agent-orchestrator | Only for `LLM_PROVIDER=claude` |
| `SEARCH_PROVIDER` | retrieval | `neo4j` or `azure` |
| `REDIS_URL` | llm-engine, retrieval | Where repeated answers and question vectors are saved |
| `SENTIMENT_MODEL_URL` | llm-engine | Address of the fine-tuned Llama model |
| `SENTIMENT_MODEL_KEY` | llm-engine | Key for that model, only if it is hosted elsewhere |
| `NEWS_API_KEY`, `ALPHA_VANTAGE_KEY`, `EDGAR_USER_AGENT` | ingestion/producers | News, prices and SEC filings |
| `TEAMS__WORKFLOWURL` | graph-integration | Teams workflow link that receives alerts |
| `NEO4J_URI`, `NEO4J_PASSWORD` | knowledge-graph, retrieval | Neo4j connection |

Each `.env.example` lists every setting, including the optional Azure ones.

---

## Tech Stack Summary

| Skill Area | Technology Used |
|---|---|
| Event streaming | Apache Kafka 7.6, Confluent Platform |
| NLP / NER | spaCy 3.7.4, en_core_web_lg model |
| Knowledge graph | Neo4j 5.18, Cypher, Graph Data Science (Louvain) |
| Vector search | Neo4j keyword + vector search with Gemini embeddings; Azure AI Search optional |
| LLM inference | Gemini by default, Claude or Azure optional; Llama 3.2 3B fine-tuned with QLoRA |
| Agent framework | Semantic Kernel 1.9, MCP tool protocol |
| Enterprise integration | C# / ASP.NET Core 8, Microsoft Graph SDK 5.56, EF Core 8, SignalR |
| Container orchestration | Docker Compose; Kubernetes, tested on kind; Azure Container Apps for the MCP server |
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
│   ├── retrieval/             # Layer 3 — Keyword and vector search
│   ├── llm-engine/            # Layer 4 — RAG engine, Llama fine-tuning notebook
│   ├── agent-orchestrator/    # Layer 5 — Semantic Kernel + MCP
│   ├── graph-integration/     # Layer 6 — C#/.NET alerts, Teams, Microsoft Graph
│   ├── gateway/               # Layer 8 — FastAPI gateway
│   ├── observability/         # Layer 9 — OTel shared module
│   └── ingestion/             # Layer 0 — Kafka producers/consumers
├── frontend/                  # Layer 8 — React dashboard
├── k8s/                       # Layer 7 — Kubernetes manifests (tested on kind)
├── infra/
│   ├── container-apps/        # Layer 7 — Container Apps Bicep and setup script
│   └── monitoring/            # Prometheus, Alertmanager, Grafana dashboards
├── tests/                     # Layer 10 — k6, Playwright, integration
├── scripts/
│   └── seed_neo4j.py          # Seeds the hand-curated demo dataset
└── docker-compose.yml         # Runs everything locally
```

---

## Key Design Decisions

- **Graceful degradation** — all services start without API keys; the graph and NLP parts work without any
- **Independent health** — each service exposes `/health`; the gateway combines them and reports `degraded` when one is down
- **Prometheus-native metrics** — `prometheus_client` mounted directly at `/metrics` on every Python service, independent of OTel wiring
- **Demo data, clearly labelled** — Neo4j starts with a hand-curated dataset. Its risk factors, links and alerts each have a source and date, and the risk scores are marked illustrative. The graph and dashboard work without external feeds
