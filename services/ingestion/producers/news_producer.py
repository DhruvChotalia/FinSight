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

TOPIC = "raw-news"
TICKERS = ["AAPL", "TSLA", "JPM", "GS", "BAC", "MSFT", "AMZN", "NVDA"]
NEWS_API_KEY = os.getenv("NEWS_API_KEY")
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")


def fetch_and_publish(producer: BaseProducer):
    for ticker in TICKERS:
        try:
            url = (
                f"https://newsapi.org/v2/everything"
                f"?q={ticker}&sortBy=publishedAt&pageSize=5"
                f"&apiKey={NEWS_API_KEY}"
            )
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            articles = resp.json().get("articles", [])
            for article in articles:
                payload = {
                    "source": "news",
                    "ticker": ticker,
                    "rawContent": article.get("description") or article.get("title", ""),
                    "url": article.get("url", ""),
                    "publishedAt": article.get("publishedAt", ""),
                }
                producer.publish(TOPIC, payload, key=ticker)
            log.info("Published %d news articles for %s", len(articles), ticker)
        except Exception as e:
            log.error("Error fetching news for %s: %s", ticker, e)


if __name__ == "__main__":
    producer = BaseProducer(KAFKA_SERVERS)
    log.info("News producer started — polling every 15 minutes")
    fetch_and_publish(producer)
    schedule.every(15).minutes.do(fetch_and_publish, producer)
    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        producer.close()
        log.info("News producer stopped")
