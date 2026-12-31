import logging
from uuid import uuid4

from neo4j import AsyncDriver
from neo4j.exceptions import ClientError
from .models import CompanyPrice, NewsItem, RiskEvidence, RiskProfile, CompanyConnection, GraphStats, ShortestPath, CommunityClusters

from .instrumentation import set_risk_score, timed_query

log = logging.getLogger(__name__)

# The seed script (HAS_RISK, RiskFactor.description) and the NLP ingestion path
# (HAS_RISK_FACTOR, RiskFactor.name) use different names for the same facts, so
# every query accepts both. REGULATED_BY and MENTIONED_WITH_REGULATOR are different
# facts: a filing can mention a regulator that has no authority over the company.


@timed_query("risk_profile")
async def get_risk_profile(driver: AsyncDriver, ticker: str) -> RiskProfile | None:
    """Full risk profile for a company: risk factors, regulators, executives, document count, risk score."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (c:Company {ticker: $ticker})
            OPTIONAL MATCH (c)-[:HAS_RISK|HAS_RISK_FACTOR]->(r:RiskFactor)
            OPTIONAL MATCH (c)-[:REGULATED_BY]->(reg:Regulator)
            OPTIONAL MATCH (c)-[:MENTIONED_WITH_REGULATOR]->(mentioned:Regulator)
            OPTIONAL MATCH (p:Person)-[:ASSOCIATED_WITH]->(c)
            OPTIONAL MATCH (d:Document)-[:MENTIONS_COMPANY]->(c)
            RETURN c.name AS name,
                   c.risk_score AS curatedScore,
                   collect(DISTINCT coalesce(r.name, r.description)) AS riskFactors,
                   collect(DISTINCT reg.name) AS regulators,
                   collect(DISTINCT mentioned.name) AS mentionedRegulators,
                   collect(DISTINCT p.normalizedName) AS persons,
                   count(DISTINCT d) AS docCount
            """,
            ticker=ticker,
        )
        row = await result.single()
        if not row or not row["name"]:
            return None

        # Prefer the curated 0-100 score; derive one only for companies without it.
        if row["curatedScore"] is not None:
            risk_score = min(10.0, row["curatedScore"] / 10)
        else:
            all_regulators = set(row["regulators"]) | set(row["mentionedRegulators"])
            risk_score = min(10.0, len(row["riskFactors"]) * 1.5 + len(all_regulators) * 2.0)
        risk_score = round(risk_score, 2)
        set_risk_score(ticker, risk_score)
        return RiskProfile(
            ticker=ticker,
            companyName=row["name"],
            riskFactors=row["riskFactors"],
            regulatoryExposures=row["regulators"],
            mentionedRegulators=row["mentionedRegulators"],
            associatedPersons=row["persons"],
            documentCount=row["docCount"],
            riskScore=risk_score,
        )


@timed_query("risk_evidence")
async def get_risk_evidence(driver: AsyncDriver, ticker: str) -> list[RiskEvidence]:
    """Every risk found in the company's own filings, with the sentence that backs it."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (c:Company {ticker: $ticker})<-[:PUBLISHED_BY]-(d:Document)-[m:MENTIONS_RISK]->(r:RiskFactor)
            WHERE m.quote IS NOT NULL
            RETURN r.name AS risk, m.quote AS quote, d.publishedAt AS publishedAt, d.url AS url
            ORDER BY risk, d.eventId
            """,
            ticker=ticker,
        )
        return [RiskEvidence(**row) for row in await result.data()]


@timed_query("company_news")
async def get_company_news(driver: AsyncDriver, ticker: str, limit: int = 10) -> list[NewsItem]:
    """The company's latest news, with the sentiment our fine-tuned model gave each headline."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (c:Company {ticker: $ticker})<-[:PUBLISHED_BY]-(d:Document {sourceType: 'news'})
            RETURN split(d.rawContent, '\\n')[0] AS headline, d.sentiment AS sentiment,
                   d.publishedAt AS publishedAt, d.url AS url
            ORDER BY publishedAt DESC
            LIMIT $limit
            """,
            ticker=ticker, limit=limit,
        )
        return [NewsItem(**row) for row in await result.data()]


@timed_query("company_price")
async def get_company_price(driver: AsyncDriver, ticker: str) -> CompanyPrice | None:
    """The company's latest closing price, or None if the market data feed hasn't run."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (c:Company {ticker: $ticker})<-[:PUBLISHED_BY]-(d:Document {sourceType: 'market-data'})
            WHERE d.close IS NOT NULL
            RETURN d.close AS close, d.changePercent AS changePercent, d.publishedAt AS tradingDay
            ORDER BY tradingDay DESC LIMIT 1
            """,
            ticker=ticker,
        )
        rows = await result.data()
        return CompanyPrice(**rows[0]) if rows else None


@timed_query("company_connections")
async def get_company_connections(driver: AsyncDriver, ticker: str) -> list[CompanyConnection]:
    """Companies that share risk factors with the given company — closest risk neighbors."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (c:Company {ticker: $ticker})-[:HAS_RISK|HAS_RISK_FACTOR]->(r:RiskFactor)
                  <-[:HAS_RISK|HAS_RISK_FACTOR]-(other:Company)
            WHERE other.ticker <> $ticker
            RETURN other.ticker AS ticker,
                   other.name   AS name,
                   collect(DISTINCT coalesce(r.name, r.description)) AS sharedRisks,
                   count(r) AS strength
            ORDER BY strength DESC
            LIMIT 10
            """,
            ticker=ticker,
        )
        rows = await result.data()
        return [
            CompanyConnection(
                ticker=row["ticker"] or "",
                name=row["name"],
                sharedRiskFactors=row["sharedRisks"],
                connectionStrength=row["strength"],
            )
            for row in rows
        ]


@timed_query("graph_stats")
async def get_graph_stats(driver: AsyncDriver) -> GraphStats:
    """High-level graph statistics."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (n) WHERE NOT n:Chunk   // search data, stored beside the graph
            WITH labels(n)[0] AS label, count(n) AS cnt
            RETURN label, cnt
            """
        )
        rows = await result.data()
        counts = {row["label"]: row["cnt"] for row in rows if row["label"]}

        rel_result = await session.run("MATCH ()-[r]->() RETURN count(r) AS total")
        rel_row = await rel_result.single()

        return GraphStats(
            totalNodes=sum(counts.values()),
            totalRelationships=rel_row["total"] if rel_row else 0,
            companyCount=counts.get("Company", 0),
            personCount=counts.get("Person", 0),
            riskFactorCount=counts.get("RiskFactor", 0),
            documentCount=counts.get("Document", 0),
        )


@timed_query("shortest_path")
async def get_shortest_path(driver: AsyncDriver, source_ticker: str, target_ticker: str) -> ShortestPath | None:
    """Shortest relationship path between two companies through the knowledge graph."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (src:Company {ticker: $source}), (tgt:Company {ticker: $target})
            MATCH path = shortestPath((src)-[*..6]-(tgt))
            RETURN [node IN nodes(path) | {name: coalesce(node.name, node.normalizedName, ''),
                                           label: labels(node)[0]}] AS nodes,
                   [rel IN relationships(path) | type(rel)] AS rels,
                   length(path) AS pathLength
            LIMIT 1
            """,
            source=source_ticker,
            target=target_ticker,
        )
        row = await result.single()
        if not row:
            return None

        path_steps = []
        for i, node in enumerate(row["nodes"]):
            step = {"node": node["name"], "label": node["label"]}
            if i < len(row["rels"]):
                step["relationship"] = row["rels"][i]
            path_steps.append(step)

        return ShortestPath(
            sourceTicker=source_ticker,
            targetTicker=target_ticker,
            pathLength=row["pathLength"],
            path=path_steps,
        )


@timed_query("top_risk_companies")
async def get_top_risk_companies(driver: AsyncDriver, risk_factor: str, limit: int = 10) -> list[dict]:
    """All companies exposed to a given risk factor, ranked by relationship weight."""
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (c:Company)-[r:HAS_RISK|HAS_RISK_FACTOR]->(rf:RiskFactor)
            WHERE toLower(coalesce(rf.name, rf.description)) CONTAINS toLower($riskFactor)
            RETURN c.ticker AS ticker, c.name AS name,
                   c.sector AS sector, r.weight AS exposureWeight
            ORDER BY exposureWeight DESC
            LIMIT $limit
            """,
            riskFactor=risk_factor,
            limit=limit,
        )
        return await result.data()


@timed_query("community_clusters")
async def get_community_clusters(driver: AsyncDriver) -> CommunityClusters:
    """
    Louvain community detection: companies that share many risk factors end up in one group.
    Without the GDS plugin it lists the companies behind each common risk instead,
    and `method` tells the caller which of the two they got.
    """
    graph = f"risk-{uuid4()}"   # a name per request, so two requests cannot collide
    async with driver.session() as session:
        try:
            projection = await session.run(
                """
                MATCH (a:Company)
                OPTIONAL MATCH (a)-[:HAS_RISK|HAS_RISK_FACTOR]->(r:RiskFactor)<-[:HAS_RISK|HAS_RISK_FACTOR]-(b:Company)
                WHERE elementId(a) < elementId(b)
                WITH a, b, count(DISTINCT r) AS shared
                RETURN gds.graph.project($graph, a, b,
                    {relationshipProperties: {shared: toFloat(shared)}},
                    {undirectedRelationshipTypes: ['*']})
                """,
                graph=graph,
            )
            await projection.consume()
        except ClientError as exc:
            if "Unknown function" not in str(exc):
                raise
            log.warning("GDS not available — listing companies by shared risk instead")
            result = await session.run(
                """
                MATCH (c:Company)-[:HAS_RISK|HAS_RISK_FACTOR]->(r:RiskFactor)
                RETURN coalesce(r.name, r.description) AS riskFactor, collect(DISTINCT c.ticker) AS companies
                ORDER BY size(companies) DESC
                LIMIT 10
                """
            )
            clusters = [
                {"clusterId": i, "companies": row["companies"], "dominantRisk": row["riskFactor"]}
                for i, row in enumerate(await result.data())
            ]
            return CommunityClusters(method="shared-risk", clusters=clusters, totalClusters=len(clusters))

        try:
            result = await session.run(
                """
                CALL gds.louvain.stream($graph, {relationshipWeightProperty: 'shared', concurrency: 1})
                YIELD nodeId, communityId
                WITH communityId, gds.util.asNode(nodeId) AS c ORDER BY c.ticker
                WITH communityId, collect(coalesce(c.ticker, c.name)) AS companies
                RETURN communityId, companies ORDER BY size(companies) DESC, companies[0]
                """,
                graph=graph,
            )
            clusters = [
                {"clusterId": row["communityId"], "companies": row["companies"]}
                for row in await result.data()
            ]
        finally:
            # The projection lives in Neo4j's memory until it is dropped
            await (await session.run("CALL gds.graph.drop($graph, false) YIELD graphName", graph=graph)).consume()

        return CommunityClusters(method="louvain", clusters=clusters, totalClusters=len(clusters))


@timed_query("fulltext_search")
async def fulltext_search(driver: AsyncDriver, query: str, limit: int = 20) -> list[dict]:
    """Full-text search across companies and risk factors."""
    async with driver.session() as session:
        result = await session.run(
            """
            CALL db.index.fulltext.queryNodes('company_fulltext', $searchText)
            YIELD node, score
            RETURN labels(node)[0] AS label, node.name AS name,
                   node.ticker AS ticker, score
            ORDER BY score DESC
            LIMIT $limit
            """,
            searchText=query,  # "query" is the name of run()'s own first argument
            limit=limit,
        )
        return await result.data()
