import logging
import os
from neo4j import AsyncGraphDatabase, AsyncDriver

log = logging.getLogger(__name__)

_driver: AsyncDriver | None = None


def get_driver() -> AsyncDriver:
    global _driver
    if _driver is None:
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "finsight_local")
        _driver = AsyncGraphDatabase.driver(uri, auth=(user, password))
        log.info("Neo4j driver initialized at %s", uri)
    return _driver


async def close_driver():
    global _driver
    if _driver:
        await _driver.close()
        _driver = None
        log.info("Neo4j driver closed")


async def verify_connectivity():
    driver = get_driver()
    await driver.verify_connectivity()
    log.info("Neo4j connectivity verified")
