"""
FinSight Neo4j seed script.
Populates the knowledge graph with a hand-curated demo dataset.
The companies are real, but the figures were written by hand, not extracted from
filings, and the risk scores are illustrative. Don't rely on them.
Run with: python scripts/seed_neo4j.py
"""
import asyncio
from neo4j import AsyncGraphDatabase

URI = "bolt://localhost:7687"
AUTH = ("neo4j", "finsight_local")

# ── Real companies, hand-written risk factors, illustrative risk scores ──────

COMPANIES = [
    {
        "ticker": "AAPL", "name": "Apple Inc.", "sector": "Technology",
        "risk_score": 32.4, "market_cap_bn": 3180.0, "headquarters": "Cupertino, CA",
        "risk_factors": [
            "Concentration risk: 52% revenue from iPhone segment (10-K FY2024)",
            "China revenue exposure: 17% of total revenue, subject to geopolitical risk",
            "Supply chain concentration: TSMC manufactures >90% of Apple silicon",
            "Antitrust scrutiny: DOJ lawsuit filed March 2024 re App Store monopoly",
        ],
        "regulators": ["SEC", "FTC", "DOJ", "EU DMA"],
    },
    {
        "ticker": "NVDA", "name": "NVIDIA Corporation", "sector": "Technology",
        "risk_score": 58.7, "market_cap_bn": 2950.0, "headquarters": "Santa Clara, CA",
        "risk_factors": [
            "Export controls: BIS restrictions on A100/H100 exports to China (Oct 2023)",
            "Customer concentration: 19% revenue from single hyperscaler (10-K FY2024)",
            "Semiconductor cyclicality: gaming segment revenue declined 46% in FY2023",
            "TSMC dependency: sole supplier for advanced GPU manufacturing nodes",
            "Valuation risk: forward P/E >35x creates correction exposure",
        ],
        "regulators": ["SEC", "BIS", "EU Competition"],
    },
    {
        "ticker": "JPM", "name": "JPMorgan Chase & Co.", "sector": "Financials",
        "risk_score": 44.1, "market_cap_bn": 580.0, "headquarters": "New York, NY",
        "risk_factors": [
            "Credit loss provisions: $3.1B Q3 2024, up 36% YoY on CRE exposure",
            "Basel III endgame: estimated $50B additional capital requirement",
            "LIBOR transition: residual exposure in legacy contracts",
            "Operational risk: $290M consent order re trade surveillance (2023)",
            "Commercial real estate: $17B office exposure in Stress Loss scenario",
        ],
        "regulators": ["OCC", "Federal Reserve", "FDIC", "SEC", "CFTC"],
    },
    {
        "ticker": "GS", "name": "Goldman Sachs Group Inc.", "sector": "Financials",
        "risk_score": 51.3, "market_cap_bn": 165.0, "headquarters": "New York, NY",
        "risk_factors": [
            "Consumer banking exit: $3.8B Marcus impairment charge FY2023",
            "Investment banking revenue decline: 48% drop in FY2023 vs peak",
            "1MDB settlement: $2.9B DOJ settlement, ongoing reputational risk",
            "Market risk: VaR averaged $98M in Q3 2024, elevated vs peers",
            "Talent attrition: senior MD departures up 23% post-bonus season 2023",
        ],
        "regulators": ["Federal Reserve", "SEC", "FINRA", "FCA", "MAS"],
    },
    {
        "ticker": "MSFT", "name": "Microsoft Corporation", "sector": "Technology",
        "risk_score": 28.9, "market_cap_bn": 3100.0, "headquarters": "Redmond, WA",
        "risk_factors": [
            "Activision integration risk: $68.7B acquisition closed Oct 2023",
            "Azure growth deceleration: 29% growth in Q1 FY2025 vs 50%+ in FY2022",
            "AI capex: $60B+ planned infrastructure spend FY2025, margin pressure",
            "Antitrust: EU CMA scrutiny of Teams bundling practices",
            "Cybersecurity: Midnight Blizzard breach disclosed Jan 2024 (SolarWinds actor)",
        ],
        "regulators": ["SEC", "FTC", "EU DMA", "CMA"],
    },
    {
        "ticker": "AMZN", "name": "Amazon.com Inc.", "sector": "Consumer Discretionary",
        "risk_score": 38.6, "market_cap_bn": 2100.0, "headquarters": "Seattle, WA",
        "risk_factors": [
            "AWS growth: 19% YoY in Q3 2024, below consensus 21% estimate",
            "Labour relations: NLRB unfair labour practice charges in 6 facilities",
            "FTC antitrust suit: filed Sept 2023, challenging Prime ecosystem lock-in",
            "Logistics capex: $75B+ annual fulfilment network spend",
            "International losses: $1.2B operating loss ex-AWS in Q3 2024",
        ],
        "regulators": ["SEC", "FTC", "NLRB", "EU DMA", "CCI"],
    },
    {
        "ticker": "BAC", "name": "Bank of America Corporation", "sector": "Financials",
        "risk_score": 47.8, "market_cap_bn": 310.0, "headquarters": "Charlotte, NC",
        "risk_factors": [
            "HTM securities: $98B unrealised losses in held-to-maturity portfolio",
            "NII sensitivity: each 25bps rate cut reduces NII by ~$900M annualised",
            "CRE office exposure: $6.8B classified as special mention or substandard",
            "Merrill Lynch integration: legacy litigation reserve $4.1B",
            "DFAST stress test: stressed capital ratio fell to 7.9% in 2024 severely adverse",
        ],
        "regulators": ["Federal Reserve", "OCC", "FDIC", "SEC", "CFPB"],
    },
    {
        "ticker": "TSLA", "name": "Tesla Inc.", "sector": "Consumer Discretionary",
        "risk_score": 72.1, "market_cap_bn": 790.0, "headquarters": "Austin, TX",
        "risk_factors": [
            "CEO concentration risk: Musk distraction from xAI, X, SpaceX ventures",
            "Margin compression: auto gross margin ex-credits fell to 14.6% Q3 2024",
            "FSD liability: NHTSA investigation into 2.4M vehicles re autopilot",
            "China competition: BYD surpassed Tesla in EV deliveries globally in 2024",
            "Demand risk: four consecutive delivery misses vs analyst consensus",
            "Governance: board independence concerns, related-party transactions with Musk entities",
        ],
        "regulators": ["SEC", "NHTSA", "FTC", "CISA"],
    },
    {
        "ticker": "META", "name": "Meta Platforms Inc.", "sector": "Technology",
        "risk_score": 41.2, "market_cap_bn": 1450.0, "headquarters": "Menlo Park, CA",
        "risk_factors": [
            "Reality Labs losses: $4.4B operating loss in Q3 2024, cumulative $50B+",
            "EU privacy fines: €1.2B GDPR fine May 2023, ongoing DPC investigations",
            "Teen safety litigation: coordinated state AGs lawsuit filed Oct 2023",
            "AI content moderation: FTC monitoring order compliance costs $500M+/yr",
            "Ad revenue concentration: 97% of revenue from advertising",
        ],
        "regulators": ["SEC", "FTC", "EU DPC", "CMA", "FCA"],
    },
    {
        "ticker": "BRK.B", "name": "Berkshire Hathaway Inc.", "sector": "Financials",
        "risk_score": 22.8, "market_cap_bn": 970.0, "headquarters": "Omaha, NE",
        "risk_factors": [
            "Succession risk: Buffett age 94, Greg Abel named successor but untested",
            "BNSF railroad: $23.8B net assets, exposed to coal freight secular decline",
            "GEICO: underwriting losses $1.9B in 2023, turnaround in progress",
            "Apple concentration: 44% of equity portfolio in single position",
            "Insurance cat risk: Berkshire Re exposed to >$15B in tail catastrophe events",
        ],
        "regulators": ["SEC", "Nebraska DOI", "Federal Reserve (SIFI)"],
    },
]

# ── Hand-written inter-company relationships ─────────────────────────────────

RELATIONSHIPS = [
    # Supply chain dependencies
    ("AAPL", "TSMC_SUPPLIER", "NVDA", "MANUFACTURES_FOR", "TSMC is primary foundry for both Apple silicon and NVIDIA GPUs — shared supply chain concentration risk"),
    ("NVDA", "CUSTOMER", "MSFT", "SUPPLIER", "Microsoft Azure is NVIDIA's largest hyperscaler customer for H100 GPU clusters"),
    ("NVDA", "CUSTOMER", "AMZN", "SUPPLIER", "AWS Trainium/Inferentia compete with NVIDIA but AWS is also top-5 NVIDIA customer"),
    ("MSFT", "PARTNER", "AAPL", "PARTNER", "Microsoft Office 365 distributed via Apple App Store; cross-platform collaboration"),
    # Financial exposure
    ("JPM", "LENDER", "TSLA", "BORROWER", "JPMorgan syndicated $5B revolving credit facility for Tesla (2023)"),
    ("GS", "UNDERWRITER", "META", "ISSUER", "Goldman Sachs lead underwriter for Meta's $10B investment grade bond offering 2024"),
    ("BAC", "LENDER", "AMZN", "BORROWER", "Bank of America part of Amazon's $8B syndicated revolving credit facility"),
    # Competitive dynamics
    ("MSFT", "COMPETITOR", "AMZN", "COMPETITOR", "Azure vs AWS cloud rivalry — combined 57% of global cloud market share"),
    ("META", "COMPETITOR", "AAPL", "COMPETITOR", "Apple Vision Pro competes with Meta Quest; ATT privacy changes cost Meta $10B+ revenue"),
    # Regulatory overlap
    ("AAPL", "REGULATORY_PEER", "META", "REGULATORY_PEER", "Both subject to EU Digital Markets Act gatekeeper designation 2024"),
    ("JPM", "REGULATORY_PEER", "BAC", "REGULATORY_PEER", "Both subject to Federal Reserve GSIB surcharge and Basel III endgame requirements"),
    ("JPM", "REGULATORY_PEER", "GS", "REGULATORY_PEER", "Both Wall Street GSIBs under enhanced prudential standards and DFAST stress testing"),
    # Shareholder relationships
    ("BRK.B", "MAJOR_SHAREHOLDER", "AAPL", "INVESTEE", "Berkshire holds 5.9% of Apple — largest equity position, $90B+ market value"),
    ("BRK.B", "MAJOR_SHAREHOLDER", "BAC", "INVESTEE", "Berkshire holds 13.1% of Bank of America — second largest equity position"),
]

# ── Sample alerts, loosely based on news events ──────────────────────────────

ALERTS = [
    {"ticker": "NVDA", "severity": "HIGH", "title": "BIS Export Control Expansion",
     "body": "Bureau of Industry and Security expanding H100/A100 export restrictions to additional countries. Estimated $5-8B revenue impact over 12 months. Management guiding to accelerated domestic chip allocation."},
    {"ticker": "JPM", "severity": "MEDIUM", "title": "Basel III Endgame Capital Requirement",
     "body": "Federal Reserve revised Basel III endgame proposal reduces estimated capital add-on from 19% to 9% for JPMorgan. Final rule expected Q1 2025. CET1 ratio currently 15.3%, well above minimum."},
    {"ticker": "TSLA", "severity": "HIGH", "title": "NHTSA Autopilot Investigation Expansion",
     "body": "NHTSA expanded Full Self-Driving investigation to cover 2.4M vehicles following 20 reported accidents. Potential recall or software mandate could impair FSD revenue recognition."},
    {"ticker": "META", "severity": "MEDIUM", "title": "EU DMA Non-Compliance Investigation",
     "body": "European Commission opened formal non-compliance proceedings against Meta under Digital Markets Act. Potential fine up to 10% of global annual turnover (~$13B)."},
    {"ticker": "GS", "severity": "LOW", "title": "Marcus Consumer Banking Wind-Down Complete",
     "body": "Goldman Sachs completed exit from consumer banking segment. Final GM Card partnership transferred to Barclays Q4 2024. Management refocusing on core IB and AWM segments."},
    {"ticker": "BAC", "severity": "HIGH", "title": "HTM Unrealised Loss Exposure",
     "body": "Bank of America holds $98.3B in unrealised losses in held-to-maturity securities portfolio as of Q3 2024. Rising rate environment continues to pressure mark-to-market. No liquidity risk if held to maturity."},
    {"ticker": "AAPL", "severity": "MEDIUM", "title": "DOJ Antitrust Suit — iPhone Monopoly",
     "body": "Department of Justice filed antitrust suit alleging Apple illegally monopolises smartphone market. Claims focus on iMessage lock-in, super apps restrictions, and Apple Watch interoperability. Trial not expected before 2026."},
    {"ticker": "AMZN", "severity": "LOW", "title": "FTC Antitrust Suit — Prime Ecosystem",
     "body": "FTC lawsuit alleges Amazon uses Prime to coerce sellers into FBA. Discovery phase ongoing. Amazon's legal team challenging FTC standing. Market impact assessed as low given multi-year litigation timeline."},
]


async def seed():
    driver = AsyncGraphDatabase.driver(URI, auth=AUTH)

    async with driver.session() as s:
        # Clear existing data
        await s.run("MATCH (n) DETACH DELETE n")
        print("Cleared existing graph data")

        # Create constraint + index
        await s.run("CREATE CONSTRAINT company_ticker IF NOT EXISTS FOR (c:Company) REQUIRE c.ticker IS UNIQUE")
        await s.run("CREATE INDEX company_sector IF NOT EXISTS FOR (c:Company) ON (c.sector)")
        await s.run("CREATE INDEX company_risk IF NOT EXISTS FOR (c:Company) ON (c.risk_score)")
        print("Created constraints and indexes")

        # Seed companies
        for co in COMPANIES:
            await s.run("""
                MERGE (c:Company {ticker: $ticker})
                SET c.name = $name,
                    c.sector = $sector,
                    c.risk_score = $risk_score,
                    c.market_cap_bn = $market_cap_bn,
                    c.headquarters = $headquarters
            """, ticker=co["ticker"], name=co["name"], sector=co["sector"],
                risk_score=co["risk_score"], market_cap_bn=co["market_cap_bn"],
                headquarters=co["headquarters"])

            for rf in co["risk_factors"]:
                await s.run("""
                    MATCH (c:Company {ticker: $ticker})
                    MERGE (r:RiskFactor {description: $desc})
                    MERGE (c)-[:HAS_RISK]->(r)
                """, ticker=co["ticker"], desc=rf)

            for reg in co["regulators"]:
                await s.run("""
                    MATCH (c:Company {ticker: $ticker})
                    MERGE (r:Regulator {name: $name})
                    MERGE (c)-[:REGULATED_BY]->(r)
                """, ticker=co["ticker"], name=reg)

        print(f"Seeded {len(COMPANIES)} companies with risk factors and regulators")

        # Seed relationships
        for src, src_role, tgt, tgt_role, desc in RELATIONSHIPS:
            await s.run(f"""
                MATCH (a:Company {{ticker: $src}})
                MATCH (b:Company {{ticker: $tgt}})
                MERGE (a)-[r:RELATED_TO {{type: $rel_type, description: $desc}}]->(b)
            """, src=src, tgt=tgt, rel_type=src_role, desc=desc)

        print(f"Seeded {len(RELATIONSHIPS)} inter-company relationships")

        # Seed alerts
        for alert in ALERTS:
            await s.run("""
                MATCH (c:Company {ticker: $ticker})
                CREATE (a:Alert {
                    ticker: $ticker,
                    severity: $severity,
                    title: $title,
                    body: $body,
                    created_at: datetime()
                })
                MERGE (c)-[:HAS_ALERT]->(a)
            """, **alert)

        print(f"Seeded {len(ALERTS)} risk alerts")

        # Verify
        result = await s.run("MATCH (c:Company) RETURN count(c) as companies")
        record = await result.single()
        print(f"\n✅ Graph ready: {record['companies']} companies in Neo4j")
        print("Open http://localhost:7474 to explore the knowledge graph")
        print("Login: neo4j / finsight_local")
        print('\nRun this Cypher to visualise: MATCH (c:Company)-[r]->(n) RETURN c,r,n LIMIT 100')

    await driver.close()


if __name__ == "__main__":
    asyncio.run(seed())
