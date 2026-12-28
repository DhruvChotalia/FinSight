"""
Fine-tuning dataset builder.

Converts ProcessedDocuments (from Neo4j or the retrieval index) into Llama 3.2
instruction-tuning JSONL format:
  {"messages": [
      {"role": "system",    "content": "..."},
      {"role": "user",      "content": "<context>\n\nQuestion: ..."},
      {"role": "assistant", "content": "..."}
  ]}

The question-answer pairs are generated from entity+risk relationships extracted
in Layer 1 — no GPT-4 teacher needed; the relationships themselves are the labels.
"""

import json
import logging
from pathlib import Path
from .models import TrainingExample, DatasetStats
from .prompts import FINETUNE_SYSTEM_PROMPT

log = logging.getLogger(__name__)

# Question templates keyed by relation type
_QUESTION_TEMPLATES: dict[str, str] = {
    "HAS_RISK_FACTOR": "What risk factors are associated with {entity}?",
    "MENTIONED_WITH_REGULATOR": "Which regulatory bodies are relevant to {entity}?",
    "ASSOCIATED_WITH": "What is the connection between {source} and {target}?",
}

# Answer templates — grounded answers derived purely from extracted relations
_ANSWER_TEMPLATES: dict[str, str] = {
    "HAS_RISK_FACTOR": (
        "Based on recent financial disclosures, {entity} faces the following risk factor: "
        "{target}. [chunk_0]"
    ),
    "MENTIONED_WITH_REGULATOR": (
        "{entity} has been mentioned in the context of {target}, suggesting regulatory "
        "scrutiny or compliance obligations in that domain. [chunk_0]"
    ),
    "ASSOCIATED_WITH": (
        "{source} and {target} are linked through shared mentions in financial documents, "
        "indicating a material relationship. [chunk_0]"
    ),
}


def _make_example(
    system: str,
    context: str,
    question: str,
    answer: str,
) -> TrainingExample:
    return TrainingExample(messages=[
        {"role": "system",    "content": system},
        {"role": "user",      "content": f"{context}\n\n---\nQuestion: {question}"},
        {"role": "assistant", "content": answer},
    ])


def build_examples_from_document(doc: dict) -> list[TrainingExample]:
    """
    Build training examples from a single ProcessedDocument dict.
    One example per relation found in the document.
    """
    examples: list[TrainingExample] = []
    content = doc.get("rawContent", "")[:1500]   # cap context window
    relations = doc.get("relations", [])

    for rel in relations:
        rel_type = rel.get("relation", "")
        source = rel.get("source", "")
        target = rel.get("target", "")

        q_tmpl = _QUESTION_TEMPLATES.get(rel_type)
        a_tmpl = _ANSWER_TEMPLATES.get(rel_type)
        if not q_tmpl or not a_tmpl:
            continue

        question = q_tmpl.format(entity=source, source=source, target=target)
        answer = a_tmpl.format(entity=source, source=source, target=target)
        context = f"[chunk_0] ({doc.get('sourceType','news')} | {doc.get('sourceTicker','N/A')} | {doc.get('publishedAt','unknown')})\n{content}"

        examples.append(_make_example(FINETUNE_SYSTEM_PROMPT, context, question, answer))

    return examples


def build_dataset(documents: list[dict], output_path: str) -> DatasetStats:
    """
    Convert a list of ProcessedDocument dicts into a fine-tuning JSONL file.
    Each relation in each document produces one training example.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    all_examples: list[TrainingExample] = []
    tickers: set[str] = set()
    source_types: set[str] = set()

    for doc in documents:
        examples = build_examples_from_document(doc)
        all_examples.extend(examples)
        if doc.get("sourceTicker"):
            tickers.add(doc["sourceTicker"])
        if doc.get("sourceType"):
            source_types.add(doc["sourceType"])

    with open(path, "w", encoding="utf-8") as f:
        for ex in all_examples:
            f.write(json.dumps(ex.model_dump()) + "\n")

    log.info("Wrote %d training examples to %s", len(all_examples), output_path)
    return DatasetStats(
        totalExamples=len(all_examples),
        outputPath=str(path.resolve()),
        tickers=sorted(tickers),
        sourceTypes=sorted(source_types),
    )
