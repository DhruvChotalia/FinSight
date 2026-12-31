import logging
import os
import sys
import time
import uuid

import requests
import schedule
from dotenv import load_dotenv

from base_producer import BaseProducer

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

TOPIC = "raw-news"
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
NEWS_API_URL = "https://newsapi.org/v2/everything"

# Search by name: a short ticker such as GS also matches unrelated articles
COMPANIES = {
    "AAPL": "Apple", "TSLA": "Tesla", "JPM": "JPMorgan", "GS": "Goldman Sachs",
    "BAC": "Bank of America", "MSFT": "Microsoft", "AMZN": "Amazon", "NVDA": "Nvidia",
}
# Only headlines about the company as an investment, not product news or shopping deals
TITLE_QUERY = (
    '"{company}" AND (stock OR shares OR earnings OR revenue OR profit OR analyst OR investors) '
    'NOT (deals OR coupon OR "stock up")'
)
ARTICLES_PER_COMPANY = 5
POLL_HOURS = 2   # 8 companies x 12 polls = 96 requests a day; the free plan allows 100


def fetch_articles(company: str) -> list[dict]:
    resp = requests.get(
        NEWS_API_URL,
        params={"q": TITLE_QUERY.format(company=company), "searchIn": "title", "language": "en",
                "sortBy": "publishedAt", "pageSize": ARTICLES_PER_COMPANY},
        headers={"X-Api-Key": NEWS_API_KEY},   # not in the address, which would put the key in error logs
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("articles", [])


def build_event(ticker: str, article: dict) -> dict | None:
    """The headline goes on the first line. The ID comes from the headline, so a story that
    several sites repeat, or a rerun, updates one document instead of adding another."""
    title, url = (article.get("title") or "").strip(), article.get("url") or ""
    if not title or title == "[Removed]" or not url:
        return None
    description = (article.get("description") or "").strip()
    return {
        "eventId": f"news-{uuid.uuid5(uuid.NAMESPACE_URL, f'{ticker} {title.lower()}')}",
        "source": "news",
        "ticker": ticker,
        "rawContent": f"{title}\n{description}".strip(),
        "url": url,
        "publishedAt": article.get("publishedAt") or "",
    }


def fetch_and_publish(producer: BaseProducer, seen: set[str]) -> int:
    """Publish each company's latest articles, skipping the ones already sent."""
    published = 0
    for ticker, company in COMPANIES.items():
        try:
            events = [e for a in fetch_articles(company) if (e := build_event(ticker, a)) and e["eventId"] not in seen]
            sent = [e["eventId"] for e in events if producer.publish(TOPIC, e, key=ticker)]
            seen.update(sent)
            published += len(sent)
            log.info("%s: %d new articles published", ticker, len(sent))
        except Exception as e:
            log.error("Failed to publish news for %s: %s", ticker, e)
    return published


def main() -> int:
    if not NEWS_API_KEY or NEWS_API_KEY.startswith("your_"):
        log.error("Set NEWS_API_KEY. A free key is available at newsapi.org.")
        return 1
    producer = BaseProducer(KAFKA_SERVERS)
    seen: set[str] = set()
    try:
        fetch_and_publish(producer, seen)
        if "--once" in sys.argv:
            return 0
        log.info("Checking for new articles every %d hours", POLL_HOURS)
        schedule.every(POLL_HOURS).hours.do(fetch_and_publish, producer, seen)
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        return 0
    finally:
        producer.close()


if __name__ == "__main__":
    sys.exit(main())
