"""
Checks a hosted copy of FinSight's fine-tuned model, using the llm-engine's own code.

    SENTIMENT_MODEL_URL=https://... SENTIMENT_MODEL_KEY=... python scripts/check_sentiment_model.py
"""

import asyncio
import os
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parents[1] / "services" / "llm-engine"))
from app.sentiment import classify  # noqa: E402

URL = os.environ["SENTIMENT_MODEL_URL"]
START_SECONDS = 400
# Made-up headlines, only for this test
HEADLINES = [
    ("Apple shares jump after profit beats expectations", "Bullish"),
    ("Tesla stock plunges after deliveries miss estimates", "Bearish"),
    ("Microsoft to hold annual shareholder meeting on Tuesday", "Neutral"),
]


def wait_until_ready() -> float:
    start = time.time()
    while time.time() - start < START_SECONDS:
        try:
            if httpx.get(f"{URL}/health", timeout=60).status_code == 200:
                return time.time() - start
        except httpx.HTTPError:
            pass
        time.sleep(3)
    sys.exit(f"FAILED: the model did not start within {START_SECONDS} seconds")


async def main() -> int:
    print(f"Ready after {wait_until_ready():.1f}s")
    failed = False
    for name, headers in (("no key", {}), ("wrong key", {"Authorization": "Bearer wrong"})):
        status = httpx.post(f"{URL}/completion", json={"prompt": "Hi", "n_predict": 1}, headers=headers, timeout=60).status_code
        print(f"{name}: {status}")
        failed |= status != 401
    for headline, expected in HEADLINES:
        start = time.time()
        label = await classify(headline)
        print(f"{label} (expected {expected}) in {time.time() - start:.1f}s: {headline}")
        failed |= label != expected
    print("FAILED" if failed else "PASSED")
    return int(failed)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
