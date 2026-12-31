"""
Checks FinSight's own fine-tuned model inside the running platform:
1. accuracy through the llm-engine's /sentiment endpoint, on posts the model never saw in training
2. the whole path: Kafka -> Java consumer -> NLP pipeline -> model -> Neo4j -> gateway

Start the platform first: see .github/workflows/sentiment.yml.
"""

import json
import re
import statistics
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parents[2] / "services" / "ingestion" / "producers"))

LLM_ENGINE = "http://localhost:8004"
GATEWAY = "http://localhost:8000"
DATA = "https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment/resolve/main/"
LABELS = ["Bearish", "Bullish", "Neutral"]
POSTS = 150
MIN_ACCURACY = 0.85   # all 2,333 posts gave 0.914; a sample of 150 can land a few points lower

# Made-up headlines, only for this test
HEADLINES = [
    ("AAPL", "Apple shares jump after profit beats expectations", "Bullish"),
    ("TSLA", "Tesla stock plunges after deliveries miss estimates", "Bearish"),
    ("MSFT", "Microsoft to hold annual shareholder meeting on Tuesday", "Neutral"),
]


def wait_until(what: str, check, seconds: int):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            result = check()
            if result:
                return result
        except requests.RequestException:
            pass
        time.sleep(3)
    sys.exit(f"FAILED: {what} took longer than {seconds} seconds")


def load(name: str) -> pd.DataFrame:
    df = pd.read_csv(DATA + name)
    df["key"] = df["text"].map(lambda t: re.sub(r"\W+", " ", re.sub(r"https?://\S+", " ", t).lower()).strip())
    return df[df["key"] != ""].drop_duplicates("key")


def held_out_posts() -> pd.DataFrame:
    """The same test posts as in the training notebook: none of them appear in the training data."""
    test = load("sent_valid.csv")
    test = test[~test["key"].isin(load("sent_train.csv")["key"])]
    return test.sample(POSTS, random_state=1)


def ask_model(text: str) -> str:
    resp = requests.post(f"{LLM_ENGINE}/sentiment", json={"text": text}, timeout=180)
    resp.raise_for_status()
    return resp.json()["label"]


def check_accuracy() -> dict:
    posts, right, times = held_out_posts(), 0, []
    for text, label in zip(posts["text"], posts["label"]):
        start = time.time()
        right += ask_model(text) == LABELS[label]
        times.append(time.time() - start)
    return {"posts": len(posts), "accuracy": round(right / len(posts), 4),
            "median_seconds": round(statistics.median(times), 2), "slowest_seconds": round(max(times), 2)}


def stored_label(event: dict) -> str | None:
    news = requests.get(f"{GATEWAY}/graph/company/{event['ticker']}/news", timeout=20)
    news.raise_for_status()
    return next((n["sentiment"] or "no label" for n in news.json() if n["url"] == event["url"]), None)


def check_whole_path() -> list[dict]:
    from base_producer import BaseProducer
    from news_producer import TOPIC, build_event

    producer = BaseProducer("localhost:9092")
    results = []
    for i, (ticker, headline, expected) in enumerate(HEADLINES):
        event = build_event(ticker, {"title": headline, "description": "Test article.",
                                     "url": f"https://news.test/{i}", "publishedAt": "2026-12-31T12:00:00Z"})
        start = time.time()
        if not producer.publish(TOPIC, event, key=ticker):
            sys.exit("FAILED: Kafka did not accept the article")
        label = wait_until(f"the {ticker} article", lambda: stored_label(event), 180)
        results.append({"headline": headline, "expected": expected, "label": label,
                        "seconds": round(time.time() - start, 1)})
    producer.close()
    return results


def main() -> int:
    wait_until("the sentiment model", lambda: ask_model("Test headline"), 300)
    wait_until("the gateway and graph", lambda: requests.get(f"{GATEWAY}/graph/stats", timeout=20).ok, 300)
    wait_until("the NLP pipeline", lambda: requests.get("http://localhost:8001/health", timeout=20).ok, 300)

    path = check_whole_path()
    accuracy = check_accuracy()
    print(json.dumps({"whole_path": path, "accuracy": accuracy}, indent=2))

    wrong = [r for r in path if r["label"] != r["expected"]]
    if wrong or accuracy["accuracy"] < MIN_ACCURACY:
        print("FAILED")
        return 1
    print("PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
