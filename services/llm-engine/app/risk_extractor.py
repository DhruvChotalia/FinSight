"""
Finds the risks a filing really describes. The model chooses from a fixed list, so the
same risk has the same name for every company, and must copy a supporting sentence.
A risk is kept only if that sentence appears word for word in the filing.
"""

import asyncio
import json
import logging
import re

from openai import RateLimitError

from .inference_client import chat_complete
from .models import ExtractedRisk, RiskExtraction

log = logging.getLogger(__name__)

RISK_TYPES = {
    "supply chain risk": "suppliers, manufacturing, components, logistics",
    "competition risk": "rivals, pricing pressure, losing market share",
    "demand risk": "customers buying less, or demand that is hard to predict",
    "regulatory risk": "new or changing laws and rules, compliance costs",
    "legal risk": "lawsuits, investigations, fines",
    "cybersecurity risk": "hacking, data breaches, ransomware",
    "privacy risk": "handling of personal data",
    "operational risk": "system outages, process failures, capacity problems",
    "artificial intelligence risk": "developing, using or relying on AI",
    "intellectual property risk": "patents, copyright, trade secrets",
    "product quality risk": "defects, recalls, safety problems",
    "talent risk": "hiring and keeping staff, dependence on key people",
    "macroeconomic risk": "recession, inflation, weak economic conditions",
    "geopolitical risk": "tariffs, export controls, sanctions, war",
    "currency risk": "exchange rates",
    "interest rate risk": "changes in interest rates",
    "credit risk": "borrowers or counterparties that don't pay",
    "liquidity risk": "access to cash and funding",
    "market risk": "changes in the value of investments and trading positions",
    "tax risk": "tax rates, tax disputes",
    "climate risk": "climate change, natural disasters, environmental rules",
    "reputational risk": "damage to the brand or public trust",
    "acquisition risk": "mergers, investments, integrating businesses",
}
SYSTEM_PROMPT = (
    "You extract risks from the risk factors section of a company's annual report.\n"
    "Use only these risk types:\n"
    + "\n".join(f"- {name}: {meaning}" for name, meaning in RISK_TYPES.items())
    + "\n\nList each type that the text describes as a real risk to the company. Skip types it only "
    "mentions in passing. For each one, copy the single sentence that best describes the risk, exactly "
    "as written, without shortening it.\n"
    'Reply with JSON only: [{"risk": "<type>", "quote": "<sentence>"}]. Reply [] if there are none.'
)
MIN_QUOTE_CHARS = 40
RATE_LIMIT_RETRIES = 6
RATE_LIMIT_WAIT_SECONDS = 20

_lock = asyncio.Lock()   # one filing part at a time, to stay under free per-minute limits


def _plain(text: str) -> str:
    """Same text with uniform spaces and quotation marks, so only the words are compared."""
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'}))
    return re.sub(r"\s+", " ", text).strip().lower()


def parse_risks(answer: str, text: str) -> RiskExtraction:
    """Read the model's JSON and drop every risk that the filing doesn't back up."""
    start, end = answer.find("["), answer.rfind("]")
    if start == -1 or end < start:
        raise ValueError("The model did not return a JSON list")
    source = _plain(text)
    risks: dict[str, ExtractedRisk] = {}
    rejected = 0
    for item in json.loads(answer[start:end + 1]):
        name = str(item.get("risk", "")).strip().lower()
        quote = re.sub(r"\s+", " ", str(item.get("quote", ""))).strip()
        if name not in RISK_TYPES or len(quote) < MIN_QUOTE_CHARS or _plain(quote) not in source:
            rejected += 1
            continue
        risks.setdefault(name, ExtractedRisk(name=name, quote=quote))
    return RiskExtraction(risks=list(risks.values()), rejected=rejected)


async def extract_risks(company: str, text: str) -> RiskExtraction:
    async with _lock:
        for attempt in range(RATE_LIMIT_RETRIES + 1):
            try:
                answer, _ = await chat_complete(
                    SYSTEM_PROMPT, f"Company: {company}\n\nText:\n{text}", temperature=0.0, max_tokens=4096,
                )
                break
            except RateLimitError:
                if attempt == RATE_LIMIT_RETRIES:
                    raise
                log.warning("Model rate limit reached, waiting %d seconds", RATE_LIMIT_WAIT_SECONDS)
                await asyncio.sleep(RATE_LIMIT_WAIT_SECONDS)
    result = parse_risks(answer, text)
    log.info("Extracted %d risks for %s, rejected %d", len(result.risks), company, result.rejected)
    return result
