import logging
import os
import re
import sys
import time

import requests
import schedule
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from base_producer import BaseProducer

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

TOPIC = "raw-filings"
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
USER_AGENT = os.getenv("EDGAR_USER_AGENT", "")

# CIK numbers for major companies (SEC identifier)
COMPANY_CIKS = {
    "AAPL": "0000320193",
    "TSLA": "0001318605",
    "JPM":  "0000019617",
    "MSFT": "0000789019",
    "AMZN": "0001018724",
    "NVDA": "0001045810",
    "GS":   "0000886982",
}

FILINGS_PER_COMPANY = 1
REQUEST_PAUSE_SECONDS = 0.5   # the SEC allows at most 10 requests per second
PART_MAX_CHARS = 20_000       # keeps spaCy's memory use small on long sections
MIN_SECTION_CHARS = 2_000     # anything shorter is a table of contents entry or cross-reference

BLOCK_TAGS = ["p", "div", "tr", "li", "br", "h1", "h2", "h3", "h4"]
# The heading has a line to itself; "see Item 1A. Risk Factors for details" doesn't match
SECTION_START = re.compile(r"^\s*item\s*1a\s*[.:\-–—]?\s*risk\s+factors\s*\.?\s*$", re.IGNORECASE | re.MULTILINE)
SECTION_END = re.compile(r"^\s*item\s*(?:1b|1c|2)\b", re.IGNORECASE | re.MULTILINE)


def has_contact(user_agent: str) -> bool:
    """The SEC asks automated clients to identify themselves with a contact email."""
    return "@" in user_agent and "example.com" not in user_agent


def html_to_text(html: bytes | str) -> str:
    """Filing HTML to plain text, one line per block element."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()
    for tag in soup.find_all(BLOCK_TAGS):
        tag.append("\n")
    lines = (re.sub(r"\s+", " ", line).strip() for line in soup.get_text().split("\n"))
    return "\n".join(line for line in lines if line)


def extract_risk_factors(text: str) -> str | None:
    """
    The Item 1A (Risk Factors) section of a 10-K, or None if it can't be found.
    The same heading also appears in the table of contents, so take the longest
    span that runs from a heading to the next item.
    """
    best = ""
    for start in SECTION_START.finditer(text):
        end = SECTION_END.search(text, start.end())
        if end and end.start() - start.start() > len(best):
            best = text[start.start():end.start()].strip()
    return best if len(best) >= MIN_SECTION_CHARS else None


def split_text(text: str, max_chars: int = PART_MAX_CHARS) -> list[str]:
    """Split on line breaks so that no part is longer than max_chars."""
    parts, current = [], ""
    for line in text.split("\n"):
        while len(line) > max_chars:
            if current:
                parts.append(current)
                current = ""
            parts.append(line[:max_chars])
            line = line[max_chars:]
        if current and len(current) + len(line) + 1 > max_chars:
            parts.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        parts.append(current)
    return parts


def filing_url(cik: str, accession: str, document: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{document}"


def _get(url: str) -> requests.Response:
    time.sleep(REQUEST_PAUSE_SECONDS)
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
    resp.raise_for_status()
    return resp


def fetch_recent_filings(cik: str, filing_type: str = "10-K") -> list[dict]:
    recent = _get(f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json").json()["filings"]["recent"]
    rows = zip(recent["form"], recent["accessionNumber"], recent["filingDate"], recent["primaryDocument"])
    return [
        {"form": form, "accession": acc, "date": date, "url": filing_url(cik, acc, doc)}
        for form, acc, date, doc in rows
        if form == filing_type and doc
    ][:FILINGS_PER_COMPANY]


def build_events(ticker: str, cik: str, filing: dict, section: str) -> list[dict]:
    """One event per part. IDs come from the accession number, so reruns update instead of duplicating."""
    parts = split_text(section)
    return [
        {
            "eventId": f"{filing['accession']}-1A-{i:02d}",
            "source": "sec-filing",
            "ticker": ticker,
            "rawContent": part,
            "url": filing["url"],
            "publishedAt": filing["date"],
            "metadata": {
                "accessionNumber": filing["accession"],
                "formType": filing["form"],
                "section": "Item 1A",
                "part": i,
                "totalParts": len(parts),
                "cik": cik,
            },
        }
        for i, part in enumerate(parts, start=1)
    ]


def fetch_and_publish(producer: BaseProducer, seen: set[str]) -> int:
    """Publish the risk factors of each company's latest 10-K, skipping filings already sent."""
    published = 0
    for ticker, cik in COMPANY_CIKS.items():
        try:
            for filing in fetch_recent_filings(cik):
                if filing["accession"] in seen:
                    continue
                section = extract_risk_factors(html_to_text(_get(filing["url"]).content))
                if section is None:
                    log.warning("No Item 1A section found for %s in %s", ticker, filing["url"])
                    continue
                events = build_events(ticker, cik, filing, section)
                sent = sum(producer.publish(TOPIC, event, key=ticker) for event in events)
                if sent == len(events):
                    seen.add(filing["accession"])
                published += sent
                log.info("%s 10-K filed %s: %d characters, %d/%d parts published",
                         ticker, filing["date"], len(section), sent, len(events))
        except Exception as e:
            log.error("Failed to publish filings for %s: %s", ticker, e)
    return published


def main() -> int:
    if not has_contact(USER_AGENT):
        log.error("Set EDGAR_USER_AGENT to a name and contact email. The SEC requires one.")
        return 1
    producer = BaseProducer(KAFKA_SERVERS)
    seen: set[str] = set()
    try:
        fetch_and_publish(producer, seen)
        if "--once" in sys.argv:
            return 0
        log.info("Checking for new filings every 6 hours")
        schedule.every(6).hours.do(fetch_and_publish, producer, seen)
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        return 0
    finally:
        producer.close()


if __name__ == "__main__":
    sys.exit(main())
