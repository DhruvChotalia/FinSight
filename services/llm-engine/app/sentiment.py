"""
Labels a news headline Bearish, Bullish or Neutral with FinSight's own fine-tuned Llama 3.2 3B.
The model runs in a separate llama.cpp server (see fine_tuning/README.md).
"""

import os

import httpx

MODEL_NAME = "Llama-3.2-3B-FinSight-Sentiment"
LABELS = ("Bearish", "Bullish", "Neutral")
TIMEOUT_SECONDS = 120   # a CPU needs a few seconds per headline, and more while the model loads

# Must stay exactly the text the model was trained on, including the fixed date.
# The server adds the <|begin_of_text|> token itself.
PROMPT = (
    "<|start_header_id|>system<|end_header_id|>\n\n"
    "Cutting Knowledge Date: December 2023\nToday Date: 01 Jan 2026\n\n"
    "You label the sentiment of financial news posts for investors. "
    "Answer with one word: Bearish, Bullish or Neutral.<|eot_id|>"
    "<|start_header_id|>user<|end_header_id|>\n\n{text}<|eot_id|>"
    "<|start_header_id|>assistant<|end_header_id|>\n\n"
)
# The server can't generate anything except one of the three labels
GRAMMAR = "root ::= " + " | ".join(f'"{label}"' for label in LABELS)


class SentimentUnavailable(Exception):
    """The sentiment model isn't configured or can't be reached."""


def build_prompt(text: str) -> str:
    # Without "<|", text from the web can't imitate the markers that separate the prompt's parts
    return PROMPT.replace("{text}", text.replace("<|", "").strip())


async def classify(text: str) -> str:
    url = os.getenv("SENTIMENT_MODEL_URL", "")
    if not url:
        raise SentimentUnavailable("SENTIMENT_MODEL_URL is not set")
    key = os.getenv("SENTIMENT_MODEL_KEY", "")   # only a model hosted elsewhere needs one
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.post(f"{url}/completion", json={
                "prompt": build_prompt(text), "grammar": GRAMMAR,
                "temperature": 0, "n_predict": 8, "cache_prompt": True,
            }, headers={"Authorization": f"Bearer {key}"} if key else {})
            resp.raise_for_status()
    except httpx.HTTPError as e:
        raise SentimentUnavailable(f"The sentiment model did not answer: {e!r}") from e
    label = resp.json()["content"].strip()
    if label not in LABELS:
        raise SentimentUnavailable(f"Unexpected answer from the sentiment model: {label!r}")
    return label
