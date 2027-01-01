"""
FinSight Neo4j seed script.
Populates the knowledge graph with a hand-curated demo dataset.

Every risk factor, regulator link, company link and alert carries:
  source_url  the page the fact was checked against
  as_of       the date the fact refers to (period end or publication date)
Facts are snapshots and are not updated. Risk scores and alert severities are
illustrative: they were made up for the demo and are not calculated from anything.

To add a fact, open its source first. No source, no fact.
Run with: python scripts/seed_neo4j.py  (this clears the graph first)
"""
import asyncio
import os

from neo4j import AsyncGraphDatabase

# Defaults match docker-compose.yml
URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
AUTH = (os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "finsight_local"))

# ── Sources used more than once ──────────────────────────────────────────────

NVDA_10K = "https://s201.q4cdn.com/141608511/files/doc_financials/2024/ar/2024-annual-report-insert-web-IR-update.pdf"
APPLE_FY24 = "https://www.apple.com/newsroom/pdfs/fy2024-q4/FY24_Q4_Consolidated_Financial_Statements.pdf"
DOJ_APPLE = "https://www.cbsnews.com/news/apple-antitrust-lawsuit-justice-department-iphone-apple-watch-imessage/"
JPM_AR23 = "https://www.jpmorganchase.com/content/dam/jpmc/jpmorgan-chase-and-co/investor-relations/documents/annualreport-2023.pdf"
OCC_JPM = "https://www.occ.gov/news-issuances/news-releases/2024/nr-occ-2024-25.html"
GS_10K24 = "https://www.goldmansachs.com/investor-relations/financials/10k/2024/2024-10-k.pdf"
AMZN_Q324 = "https://ir.aboutamazon.com/news-release/news-release-details/2024/Amazon-com-Announces-Third-Quarter-Results/default.aspx"
FTC_AMZN = "https://www.ftc.gov/news-events/news/press-releases/2023/09/ftc-sues-amazon-illegally-maintaining-monopoly-power"
BAC_10K23 = "https://investor.bankofamerica.com/regulatory-and-other-filings/annual-reports/content/0000070858-24-000122/0000070858-24-000122.pdf"
BAC_HTM = "https://data.sec.gov/api/xbrl/companyconcept/CIK0000070858/us-gaap/HeldToMaturitySecuritiesAccumulatedUnrecognizedHoldingLoss.json"
TSLA_10K24 = "https://ir.tesla.com/_flysystem/s3/sec/000162828025003063/tsla-20241231-gen.pdf"
NHTSA_FSD = "https://static.nhtsa.gov/odi/inv/2024/INOA-PE24031-23232.pdf"
DPC_META = "https://www.dataprotection.ie/en/news-media/press-releases/Data-Protection-Commission-announces-conclusion-of-inquiry-into-Meta-Ireland"
BRK_AR23 = "https://www.berkshirehathaway.com/2023ar/2023ar.pdf"
BRK_10Q = "https://www.berkshirehathaway.com/qtrly/3rdqtr24.pdf"
DMA_GATEKEEPERS = "https://digital-markets-act.ec.europa.eu/commission-designates-six-gatekeepers-under-digital-markets-act-2023-09-06_en"
GSIB_LIST = "https://www.fsb.org/uploads/P261124.pdf"


def fact(text: str, source_url: str, as_of: str) -> dict:
    return {"text": text, "source_url": source_url, "as_of": as_of}


def sec_filer(cik: int, last_10k: str) -> dict:
    """The SEC's own record of the company's filings; as_of is its latest 10-K."""
    return fact("SEC", f"https://data.sec.gov/submissions/CIK{cik:010d}.json", last_10k)


# ── Real companies, sourced facts, illustrative risk scores ──────────────────

COMPANIES = [
    {
        "ticker": "AAPL", "name": "Apple Inc.", "sector": "Technology",
        "risk_score": 32.4, "headquarters": "Cupertino, CA",
        "risk_factors": [
            fact("Concentration risk: iPhone was 51% of FY2024 revenue", APPLE_FY24, "2024-09-28"),
            fact("China exposure: Greater China was 17% of FY2024 revenue", APPLE_FY24, "2024-09-28"),
            fact("Antitrust: DOJ sued in March 2024, alleging a smartphone monopoly", DOJ_APPLE, "2024-03-21"),
        ],
        "regulators": [
            sec_filer(320193, "2026-11-03"),
            fact("DOJ", DOJ_APPLE, "2024-03-21"),
            fact("European Commission", DMA_GATEKEEPERS, "2023-09-06"),
        ],
    },
    {
        "ticker": "NVDA", "name": "NVIDIA Corporation", "sector": "Technology",
        "risk_score": 58.7, "headquarters": "Santa Clara, CA",
        "risk_factors": [
            fact("Export controls: US licence rules on A100, A800, H100, H800 and L40S shipments to China took effect in Oct 2023", NVDA_10K, "2023-10-23"),
            fact("Customer concentration: one indirect customer was about 19% of FY2024 revenue", NVDA_10K, "2024-01-28"),
            fact("Cyclical demand: gaming revenue fell 27% in FY2023", "https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-fourth-quarter-and-fiscal-2023", "2023-01-29"),
        ],
        "regulators": [
            sec_filer(1045810, "2026-02-25"),
            fact("US Department of Commerce", "https://www.cnbc.com/2023/10/17/us-bans-export-of-more-ai-chips-including-nvidia-h800-to-china.html", "2023-10-17"),
            fact("EU competition regulators", NVDA_10K, "2024-01-28"),
        ],
    },
    {
        "ticker": "JPM", "name": "JPMorgan Chase & Co.", "sector": "Financials",
        "risk_score": 44.1, "headquarters": "New York, NY",
        "risk_factors": [
            fact("Credit losses: Q3 2024 provision was $3.1B, up from $1.4B a year earlier", "https://data.sec.gov/api/xbrl/companyconcept/CIK0000019617/us-gaap/ProvisionForLoanLeaseAndOtherLosses.json", "2024-09-30"),
            fact("Basel III endgame: JPMorgan said the 2023 proposal would add $50B in required capital", "https://www.americanbanker.com/articles/jpmorgan-says-bank-regulations-will-add-50-billion-in-required-capital", "2023-10-13"),
            fact("Operational risk: $250M OCC penalty over trade surveillance gaps (March 2024)", OCC_JPM, "2024-03-14"),
        ],
        "regulators": [
            sec_filer(19617, "2026-02-13"),
            fact("OCC", OCC_JPM, "2024-03-14"),
            fact("Federal Reserve", JPM_AR23, "2023-12-31"),
            fact("FDIC", JPM_AR23, "2023-12-31"),
            fact("CFTC", JPM_AR23, "2023-12-31"),
        ],
    },
    {
        "ticker": "GS", "name": "Goldman Sachs Group Inc.", "sector": "Financials",
        "risk_score": 51.3, "headquarters": "New York, NY",
        "risk_factors": [
            fact("Deal activity: investment banking fees fell 16% in 2023 to $6.22B", "https://www.goldmansachs.com/pressroom/press-releases/current/pdfs/2023-q4-results.pdf", "2023-12-31"),
            fact("1MDB: penalties and disgorgement across all agencies totalled about $2.9B (Oct 2020)", "https://www.federalreserve.gov/newsevents/pressreleases/enforcement20201022a.htm", "2020-10-22"),
            fact("Market risk: average daily VaR was $92M in Q3 2024", "https://www.goldmansachs.com/pressroom/press-releases/current/pdfs/2024-q3-results.pdf", "2024-09-30"),
        ],
        "regulators": [
            sec_filer(886982, "2026-02-25"),
            fact("Federal Reserve", GS_10K24, "2024-12-31"),
            fact("FINRA", GS_10K24, "2024-12-31"),
            fact("FCA", GS_10K24, "2024-12-31"),
            fact("MAS", GS_10K24, "2024-12-31"),
        ],
    },
    {
        "ticker": "MSFT", "name": "Microsoft Corporation", "sector": "Technology",
        "risk_score": 28.9, "headquarters": "Redmond, WA",
        "risk_factors": [
            fact("Acquisition risk: $68.7B Activision Blizzard deal closed in Oct 2023", "https://siliconangle.com/2023/10/13/microsoft-finally-closes-68-7b-acquisition-activision-blizzard/", "2023-10-13"),
            fact("Reliance on cloud growth: Azure and other cloud services revenue grew 33% in Q1 FY2025", "https://www.microsoft.com/en-us/investor/earnings/fy-2025-q1/press-release-webcast", "2024-09-30"),
            fact("Antitrust: European Commission objected to Teams bundling in June 2024", "https://techcrunch.com/2024/06/25/eu-accuses-microsoft-of-competition-breach-over-teams-bundling", "2024-06-25"),
            fact("Cybersecurity: Midnight Blizzard email breach disclosed in Jan 2024, by the group behind SolarWinds", "https://www.npr.org/2024/01/20/1225835736/microsoft-russian-hackers-accessed-senior-leaders-emails", "2024-01-20"),
        ],
        "regulators": [
            sec_filer(789019, "2026-07-29"),
            fact("FTC", "https://www.ftc.gov/news-events/news/press-releases/2022/12/ftc-seeks-block-microsoft-corps-acquisition-activision-blizzard-inc", "2022-12-08"),
            fact("European Commission", DMA_GATEKEEPERS, "2023-09-06"),
            fact("CMA", "https://www.gov.uk/government/news/microsoft-concession-a-gamechanger-that-will-promote-competition", "2023-10-13"),
        ],
    },
    {
        "ticker": "AMZN", "name": "Amazon.com Inc.", "sector": "Consumer Discretionary",
        "risk_score": 38.6, "headquarters": "Seattle, WA",
        "risk_factors": [
            fact("Reliance on cloud growth: AWS sales grew 19% year over year in Q3 2024", AMZN_Q324, "2024-09-30"),
            fact("Antitrust: FTC and 17 state attorneys general sued in Sept 2023", FTC_AMZN, "2023-09-26"),
            fact("Thin international margins: $1.3B operating income on $35.9B sales in Q3 2024", AMZN_Q324, "2024-09-30"),
        ],
        "regulators": [
            sec_filer(1018724, "2026-02-06"),
            fact("FTC", FTC_AMZN, "2023-09-26"),
            fact("NLRB", "https://www.nlrb.gov/case/31-CA-319781", "2024-09-30"),
            fact("European Commission", DMA_GATEKEEPERS, "2023-09-06"),
            fact("CCI", "https://techcrunch.com/2021/12/17/india-antitrust-watchdog-fines-amazon-suspends-2019-deal-with-future", "2021-12-17"),
        ],
    },
    {
        "ticker": "BAC", "name": "Bank of America Corporation", "sector": "Financials",
        "risk_score": 47.8, "headquarters": "Charlotte, NC",
        "risk_factors": [
            fact("Rate risk: $85.7B unrealised losses on held-to-maturity securities at Q3 2024", BAC_HTM, "2024-09-30"),
            fact("Office loans: $5.1B reservable criticized office exposure at Q3 2024", "https://investor.bankofamerica.com/regulatory-and-other-filings/quarterly-reports/content/0000070858-24-000280/0000070858-24-000280.pdf", "2024-09-30"),
            fact("Stress test: projected CET1 ratio fell to 9.1% in the Fed's 2024 severely adverse scenario", "https://www.federalreserve.gov/publications/files/2024-dfast-results-20240626.pdf", "2024-06-26"),
        ],
        "regulators": [
            sec_filer(70858, "2026-02-25"),
            fact("Federal Reserve", BAC_10K23, "2023-12-31"),
            fact("OCC", BAC_10K23, "2023-12-31"),
            fact("FDIC", BAC_10K23, "2023-12-31"),
            fact("CFPB", BAC_10K23, "2023-12-31"),
        ],
    },
    {
        "ticker": "TSLA", "name": "Tesla Inc.", "sector": "Consumer Discretionary",
        "risk_score": 72.1, "headquarters": "Austin, TX",
        "risk_factors": [
            fact("CEO dependence: Tesla says Elon Musk does not devote his full time to the company", TSLA_10K24, "2024-12-31"),
            fact("Margin swings: auto gross margin excluding credits was 17.1% in Q3 2024, up from 14.6% in Q2", "https://qz.com/tesla-q3-2024-earnings-evs-elon-musk-profit-robotaxi-ai-1851679736", "2024-09-30"),
            fact("Driver-assistance liability: NHTSA probe of Full Self-Driving covers about 2.4M vehicles", NHTSA_FSD, "2024-10-17"),
            fact("Competition: BYD sold 1.76M battery EVs in 2024, close behind Tesla's 1.79M", "https://electrek.co/2025/01/02/byds-ev-sales-surged-2024-enough-top-tesla/", "2024-12-31"),
            fact("Governance: Tesla does business with other companies tied to its CEO and directors, including SpaceX and X", TSLA_10K24, "2024-12-31"),
        ],
        "regulators": [
            sec_filer(1318605, "2026-01-29"),
            fact("NHTSA", TSLA_10K24, "2024-12-31"),
        ],
    },
    {
        "ticker": "META", "name": "Meta Platforms Inc.", "sector": "Technology",
        "risk_score": 41.2, "headquarters": "Menlo Park, CA",
        "risk_factors": [
            fact("Reality Labs: $4.4B operating loss in Q3 2024", "https://investor.atmeta.com/investor-news/press-release-details/2024/Meta-Reports-Third-Quarter-2024-Results/default.aspx", "2024-09-30"),
            fact("EU privacy: €1.2B GDPR fine in May 2023", DPC_META, "2023-05-22"),
            fact("Teen safety: state attorneys general sued in Oct 2023", "https://ag.ny.gov/press-release/2023/attorney-general-james-and-multistate-coalition-sue-meta-harming-youth", "2023-10-24"),
        ],
        "regulators": [
            sec_filer(1326801, "2026-01-29"),
            fact("FTC", "https://www.ftc.gov/news-events/news/press-releases/2019/07/ftc-imposes-5-billion-penalty-sweeping-new-privacy-restrictions-facebook", "2019-07-24"),
            fact("Irish DPC", DPC_META, "2023-05-22"),
            fact("CMA", "https://www.gov.uk/government/news/cma-orders-meta-to-sell-giphy", "2022-10-18"),
        ],
    },
    {
        "ticker": "BRK.B", "name": "Berkshire Hathaway Inc.", "sector": "Financials",
        "risk_score": 22.8, "headquarters": "Omaha, NE",
        "risk_factors": [
            fact("Succession: Warren Buffett, 94, wrote that Greg Abel would soon replace him as CEO", "https://www.berkshirehathaway.com/letters/2024ltr.pdf", "2025-02-22"),
            fact("BNSF: rail revenue fell 6.9% in 2023 to $23.5B, and coal was 17% of freight revenue", BRK_AR23, "2023-12-31"),
            fact("GEICO: volatile underwriting, with a $3.6B profit in 2023 after a $1.9B loss in 2022", "https://insurancejournal.com/news/national/2024/02/26/762172.htm", "2023-12-31"),
        ],
        "regulators": [
            sec_filer(1067983, "2026-03-02"),
            fact("Nebraska DOI", BRK_AR23, "2023-12-31"),
        ],
    },
]

# ── Inter-company relationships: source, type, target, fact ──────────────────

RELATIONSHIPS = [
    ("NVDA", "SUPPLIER", "MSFT", fact("Microsoft Azure agreed to add tens of thousands of NVIDIA GPUs", "https://nvidianews.nvidia.com/news/nvidia-microsoft-accelerate-cloud-enterprise-ai", "2022-11-16")),
    ("NVDA", "SUPPLIER", "AMZN", fact("AWS offers EC2 instances powered by NVIDIA GPUs", "https://nvidianews.nvidia.com/news/aws-nvidia-strategic-collaboration-for-generative-ai", "2023-11-28")),
    ("MSFT", "DISTRIBUTES_THROUGH", "AAPL", fact("Microsoft distributes Word through Apple's App Store", "https://apps.apple.com/us/app/microsoft-word/id462054704", "2026-12-30")),
    ("MSFT", "COMPETITOR", "AMZN", fact("Azure and AWS held 51% of the cloud market between them in Q3 2024 (20% and 31%)", "https://www.srgresearch.com/articles/cloud-market-growth-surge-continues-in-q3-growth-rate-increases-for-the-fourth-consecutive-quarter", "2024-09-30")),
    ("META", "COMPETITOR", "AAPL", fact("Meta's Quest 3 competes with Apple's Vision Pro headset", "https://www.nbcnews.com/tech/tech-news/mark-zuckerberg-says-metas-quest-3-better-apple-vision-rcna138852", "2024-02-14")),
    ("AAPL", "REGULATORY_PEER", "META", fact("Both designated gatekeepers under the EU Digital Markets Act in Sept 2023", DMA_GATEKEEPERS, "2023-09-06")),
    ("JPM", "REGULATORY_PEER", "BAC", fact("Both on the 2024 list of global systemically important banks", GSIB_LIST, "2024-11-26")),
    ("JPM", "REGULATORY_PEER", "GS", fact("Both on the 2024 list of global systemically important banks", GSIB_LIST, "2024-11-26")),
    ("BRK.B", "MAJOR_SHAREHOLDER", "AAPL", fact("Berkshire's Apple stake was worth $69.9B at Q3 2024, down from $174.3B at the end of 2023", BRK_10Q, "2024-09-30")),
    ("BRK.B", "MAJOR_SHAREHOLDER", "BAC", fact("Berkshire's Bank of America stake was worth $31.7B at Q3 2024", BRK_10Q, "2024-09-30")),
]

# ── Sample alerts. The events are sourced; the severities are illustrative ───

ALERTS = [
    {"ticker": "NVDA", "severity": "HIGH", "title": "AI Chip Export Controls",
     "body": "The US government told NVIDIA that licence requirements for A100, A800, H100, H800 and L40S shipments took effect immediately.",
     "source_url": NVDA_10K, "as_of": "2023-10-23"},
    {"ticker": "JPM", "severity": "MEDIUM", "title": "Basel III Endgame Capital Requirement",
     "body": "The Federal Reserve's Michael Barr outlined a revised proposal that would raise CET1 capital requirements for the largest US banks by 9% in aggregate.",
     "source_url": "https://www.federalreserve.gov/newsevents/speech/barr20240910a.htm", "as_of": "2024-09-10"},
    {"ticker": "TSLA", "severity": "HIGH", "title": "NHTSA Full Self-Driving Investigation",
     "body": "NHTSA opened a preliminary evaluation of Full Self-Driving after four reported crashes in poor visibility, one of them fatal. It covers about 2.4M vehicles.",
     "source_url": NHTSA_FSD, "as_of": "2024-10-17"},
    {"ticker": "META", "severity": "MEDIUM", "title": "EU Digital Markets Act Preliminary Finding",
     "body": "The European Commission told Meta its preliminary view is that the 'pay or consent' advertising model breaches the Digital Markets Act.",
     "source_url": "https://digital-markets-act.ec.europa.eu/commission-sends-preliminary-findings-meta-over-its-pay-or-consent-model-breach-digital-markets-act-2024-07-01_en", "as_of": "2024-07-01"},
    {"ticker": "GS", "severity": "LOW", "title": "GM Credit Card Moving to Barclays",
     "body": "Barclays agreed to take over the General Motors credit card programme from Goldman Sachs, with the change planned for summer 2025.",
     "source_url": "https://www.pymnts.com/?p=2273040", "as_of": "2024-10-14"},
    {"ticker": "BAC", "severity": "HIGH", "title": "Unrealised Losses on Held-to-Maturity Securities",
     "body": "Bank of America reported $85.7B of unrealised losses on held-to-maturity securities at the end of Q3 2024, down from $98.0B at the end of 2023.",
     "source_url": BAC_HTM, "as_of": "2024-09-30"},
    {"ticker": "AAPL", "severity": "MEDIUM", "title": "DOJ Smartphone Monopoly Lawsuit",
     "body": "The Justice Department sued Apple, alleging it illegally thwarts competition in smartphones. The claims cover super apps, messaging, smartwatches and digital wallets.",
     "source_url": DOJ_APPLE, "as_of": "2024-03-21"},
    {"ticker": "AMZN", "severity": "LOW", "title": "FTC Antitrust Lawsuit",
     "body": "The FTC and 17 state attorneys general sued Amazon. They allege it makes Prime eligibility depend on sellers using its fulfilment service.",
     "source_url": FTC_AMZN, "as_of": "2023-09-26"},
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
                    c.risk_score_basis = 'illustrative',
                    c.headquarters = $headquarters
            """, ticker=co["ticker"], name=co["name"], sector=co["sector"],
                risk_score=co["risk_score"], headquarters=co["headquarters"])

            for rf in co["risk_factors"]:
                await s.run("""
                    MATCH (c:Company {ticker: $ticker})
                    MERGE (r:RiskFactor {description: $text})
                    SET r.source_url = $source_url, r.as_of = date($as_of)
                    MERGE (c)-[:HAS_RISK]->(r)
                """, ticker=co["ticker"], **rf)

            for reg in co["regulators"]:
                await s.run("""
                    MATCH (c:Company {ticker: $ticker})
                    MERGE (r:Regulator {name: $text})
                    MERGE (c)-[link:REGULATED_BY]->(r)
                    SET link.source_url = $source_url, link.as_of = date($as_of)
                """, ticker=co["ticker"], **reg)

        print(f"Seeded {len(COMPANIES)} companies with risk factors and regulators")

        # Seed relationships
        for src, rel_type, tgt, rel in RELATIONSHIPS:
            await s.run("""
                MATCH (a:Company {ticker: $src})
                MATCH (b:Company {ticker: $tgt})
                MERGE (a)-[r:RELATED_TO {type: $rel_type, description: $text}]->(b)
                SET r.source_url = $source_url, r.as_of = date($as_of)
            """, src=src, tgt=tgt, rel_type=rel_type, **rel)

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
                    source_url: $source_url,
                    as_of: date($as_of),
                    created_at: datetime()
                })
                MERGE (c)-[:HAS_ALERT]->(a)
            """, **alert)

        print(f"Seeded {len(ALERTS)} risk alerts")

        # Verify
        nodes = (await (await s.run("MATCH (n) RETURN count(n) AS n")).single())["n"]
        rels = (await (await s.run("MATCH ()-[r]->() RETURN count(r) AS n")).single())["n"]
        print(f"\n✅ Graph ready: {nodes} nodes and {rels} relationships in Neo4j")
        print("Open http://localhost:7474 to explore the knowledge graph")
        print("Login: neo4j / finsight_local")
        print('\nRun this Cypher to visualise: MATCH (c:Company)-[r]->(n) RETURN c,r,n LIMIT 100')

    await driver.close()


if __name__ == "__main__":
    asyncio.run(seed())
