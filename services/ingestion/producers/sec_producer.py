import os
import logging
import schedule
import time
import requests
from dotenv import load_dotenv
from base_producer import BaseProducer

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

TOPIC = "raw-filings"
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
USER_AGENT = os.getenv("EDGAR_USER_AGENT", "FinSight dev@example.com")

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

HEADERS = {"User-Agent": USER_AGENT}


def fetch_recent_filings(cik: str, ticker: str, filing_type: str = "10-K") -> list[dict]:
    url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        filings = data.get("filings", {}).get("recent", {})
        forms = filings.get("form", [])
        accessions = filings.get("accessionNumber", [])
        dates = filings.get("filingDate", [])
        results = []
        for form, acc, date in zip(forms, accessions, dates):
            if form == filing_type:
                results.append({"accession": acc, "date": date, "form": form})
                if len(results) >= 2:
                    break
        return results
    except Exception as e:
        log.error("Failed to fetch filings for %s: %s", ticker, e)
        return []


def fetch_and_publish(producer: BaseProducer):
    for ticker, cik in COMPANY_CIKS.items():
        filings = fetch_recent_filings(cik, ticker)
        for filing in filings:
            payload = {
                "source": "sec-filing",
                "ticker": ticker,
                "rawContent": f"{filing['form']} filing for {ticker} filed on {filing['date']}",
                "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type={filing['form']}",
                "publishedAt": filing["date"],
                "metadata": {
                    "accessionNumber": filing["accession"],
                    "formType": filing["form"],
                    "cik": cik,
                },
            }
            producer.publish(TOPIC, payload, key=ticker)
        log.info("Published %d filings for %s", len(filings), ticker)


if __name__ == "__main__":
    producer = BaseProducer(KAFKA_SERVERS)
    log.info("SEC EDGAR producer started — polling every 6 hours")
    fetch_and_publish(producer)
    schedule.every(6).hours.do(fetch_and_publish, producer)
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        producer.close()
        log.info("SEC producer stopped")
