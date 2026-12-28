# FinSight — Enterprise Financial Intelligence Platform

An AI-powered financial risk intelligence platform that ingests real-time data streams, processes thousands of financial documents, builds a live knowledge graph of financial entities, and deploys multi-agent AI analysts answering complex risk and market questions.

## Architecture

```
Layer 0  Kafka Real-Time Ingestion      Java Spring Boot consumer · Python producers
Layer 1  NLP Document Processing        spaCy entity extraction · entity resolution
Layer 2  Knowledge Graph                Neo4j · companies, executives, risk relationships
Layer 3  Vector Knowledge Base          Azure AI Search · hybrid retrieval
Layer 4  Fine-Tuned Domain LLM          Llama 3.2 fine-tuned · Hugging Face · Azure AI Foundry
Layer 5  Multi-Agent Orchestration      Semantic Kernel · MCP tool protocol
Layer 6  Enterprise Connectors          C#/.NET · Microsoft Graph API (Teams, SharePoint)
Layer 7  Deployment                     AKS · Azure Container Apps · GitHub Actions CI/CD
Layer 8  Frontend                       React dashboard · FastAPI gateway
```

## Services

| Service | Layer | Stack | Description |
|---|---|---|---|
| `ingestion/producers` | 0 | Python | Kafka producers for news, SEC EDGAR, market data |
| `ingestion/kafka-consumer` | 0 | Java Spring Boot | Consumes Kafka topics, forwards to NLP pipeline |
| `nlp-pipeline` | 1 | Python + spaCy | Entity extraction and resolution |
| `knowledge-graph` | 2 | Python + Neo4j | Graph writes and queries |
| `retrieval` | 3 | Python + Azure AI Search | Document chunking, embedding, hybrid retrieval |
| `agents` | 5 | Python + Semantic Kernel | Multi-agent orchestration with MCP |
| `graph-connector` | 6 | C#/.NET | Microsoft Graph API integration |
| `gateway` | 8 | Python + FastAPI | Unified API gateway |
| `frontend` | 8 | React + TypeScript | Dashboard UI |

## Local Development

### Prerequisites
- Docker Desktop
- Java 21
- Python 3.11+
- Node.js 20+

### Start infrastructure
```bash
docker-compose up -d
```

This starts:
- **Kafka** on `localhost:9092`
- **Kafka UI** on `localhost:8090`
- **Neo4j** on `localhost:7474` (Browser) / `localhost:7687` (Bolt)
- **PostgreSQL** on `localhost:5433`
- **Redis** on `localhost:6379`

### Run producers
```bash
cd services/ingestion/producers
cp .env.example .env   # fill in API keys
pip install -r requirements.txt
python news_producer.py
python sec_producer.py
```

### Run Kafka consumer
```bash
cd services/ingestion/kafka-consumer
mvn spring-boot:run
```

## Environment Variables

| Variable | Service | Description |
|---|---|---|
| `KAFKA_BOOTSTRAP_SERVERS` | All | Kafka broker address |
| `NEWS_API_KEY` | producers | NewsAPI.org key |
| `ALPHA_VANTAGE_KEY` | producers | Alpha Vantage market data key |
| `EDGAR_USER_AGENT` | producers | SEC EDGAR user agent string |
| `NLP_SERVICE_URL` | kafka-consumer | URL of the NLP pipeline service |
