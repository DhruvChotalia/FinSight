import logging
import os
import sys
import time

import requests
import schedule
from dotenv import load_dotenv

from base_producer import BaseProducer

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

TOPIC = "raw-market-data"
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
API_KEY = os.getenv("ALPHA_VANTAGE_KEY", "")
API_URL = "https://www.alphavantage.co/query"

TICKERS = ["AAPL", "TSLA", "JPM", "GS", "BAC", "MSFT", "AMZN", "NVDA"]
POLL_HOURS = 12              # 8 companies x 2 polls = 16 requests a day; the free plan allows 25
REQUEST_PAUSE_SECONDS = 2    # the free plan also limits requests per second


class QuoteUnavailable(Exception):
    """No quote came back. The message never contains the API's reply, which can repeat the key."""


def fetch_quote(ticker: str) -> dict:
    try:
        resp = requests.get(
            API_URL, params={"function": "GLOBAL_QUOTE", "symbol": ticker, "apikey": API_KEY}, timeout=20,
        )
    except requests.RequestException as e:   # its message contains the address, and so the key
        raise QuoteUnavailable(type(e).__name__) from None
    if resp.status_code != 200:
        raise QuoteUnavailable(f"HTTP {resp.status_code}")
    quote = resp.json().get("Global Quote")
    if not quote:
        raise QuoteUnavailable("no quote in the reply; the daily limit may be used up")
    return quote


def build_event(ticker: str, quote: dict) -> dict:
    """One document per company, replaced by each newer quote."""
    close = float(quote["05. price"])
    change = float(quote["10. change percent"].rstrip("%"))
    day = quote["07. latest trading day"]
    move = f"{'up' if change >= 0 else 'down'} {abs(change):.2f}%"
    return {
        "eventId": f"market-{ticker}",
        "source": "market-data",
        "ticker": ticker,
        "rawContent": f"{ticker} shares closed at ${close:,.2f} on {day}, {move} from the previous close.",
        "url": "",
        "publishedAt": day,
        "price": {"close": close, "changePercent": change},
    }


def fetch_and_publish(producer: BaseProducer, last_day: dict[str, str]) -> int:
    """Publish each company's latest close, skipping trading days already sent."""
    published = 0
    for ticker in TICKERS:
        try:
            event = build_event(ticker, fetch_quote(ticker))
            if last_day.get(ticker) != event["publishedAt"] and producer.publish(TOPIC, event, key=ticker):
                last_day[ticker] = event["publishedAt"]
                published += 1
                log.info("%s", event["rawContent"])
        except (QuoteUnavailable, KeyError, ValueError) as e:
            log.error("No quote for %s: %s", ticker, e)
        time.sleep(REQUEST_PAUSE_SECONDS)
    return published


def main() -> int:
    if not API_KEY or API_KEY.startswith("your_"):
        log.error("Set ALPHA_VANTAGE_KEY. A free key is available at alphavantage.co.")
        return 1
    producer = BaseProducer(KAFKA_SERVERS)
    last_day: dict[str, str] = {}
    try:
        fetch_and_publish(producer, last_day)
        if "--once" in sys.argv:
            return 0
        log.info("Checking for new closing prices every %d hours", POLL_HOURS)
        schedule.every(POLL_HOURS).hours.do(fetch_and_publish, producer, last_day)
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        return 0
    finally:
        producer.close()


if __name__ == "__main__":
    sys.exit(main())
