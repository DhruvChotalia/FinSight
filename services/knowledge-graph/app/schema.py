import logging
from neo4j import AsyncDriver

log = logging.getLogger(__name__)

# Uniqueness constraints — prevent duplicate nodes, enforce data integrity
CONSTRAINTS = [
    "CREATE CONSTRAINT company_ticker_unique IF NOT EXISTS FOR (c:Company) REQUIRE c.ticker IS UNIQUE",
    "CREATE CONSTRAINT person_name_unique IF NOT EXISTS FOR (p:Person) REQUIRE p.normalizedName IS UNIQUE",
    "CREATE CONSTRAINT risk_factor_name_unique IF NOT EXISTS FOR (r:RiskFactor) REQUIRE r.name IS UNIQUE",
    "CREATE CONSTRAINT regulator_name_unique IF NOT EXISTS FOR (r:Regulator) REQUIRE r.name IS UNIQUE",
    "CREATE CONSTRAINT document_id_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.eventId IS UNIQUE",
]

# Property indexes — fast lookups on frequently queried properties
INDEXES = [
    "CREATE INDEX company_name_index IF NOT EXISTS FOR (c:Company) ON (c.name)",
    "CREATE INDEX company_sector_index IF NOT EXISTS FOR (c:Company) ON (c.sector)",
    "CREATE INDEX document_source_index IF NOT EXISTS FOR (d:Document) ON (d.sourceType)",
    "CREATE INDEX document_published_index IF NOT EXISTS FOR (d:Document) ON (d.publishedAt)",
    "CREATE INDEX risk_category_index IF NOT EXISTS FOR (r:RiskFactor) ON (r.category)",
]

# Full-text indexes — power semantic search over node properties
FULLTEXT_INDEXES = [
    """CREATE FULLTEXT INDEX company_fulltext IF NOT EXISTS
       FOR (c:Company) ON EACH [c.name, c.ticker]""",
    """CREATE FULLTEXT INDEX document_fulltext IF NOT EXISTS
       FOR (d:Document) ON EACH [d.rawContent]""",
    """CREATE FULLTEXT INDEX risk_fulltext IF NOT EXISTS
       FOR (r:RiskFactor) ON EACH [r.name]""",
]


async def initialize_schema(driver: AsyncDriver):
    """Run all constraints and indexes. Safe to call on every startup — IF NOT EXISTS guards are idempotent."""
    async with driver.session() as session:
        for stmt in CONSTRAINTS:
            await session.run(stmt)
        log.info("Schema constraints applied (%d)", len(CONSTRAINTS))

        for stmt in INDEXES:
            await session.run(stmt)
        log.info("Property indexes applied (%d)", len(INDEXES))

        for stmt in FULLTEXT_INDEXES:
            await session.run(stmt)
        log.info("Full-text indexes applied (%d)", len(FULLTEXT_INDEXES))

    log.info("Neo4j schema initialization complete")
