import re
import uuid
import tiktoken
from .models import ProcessedDocument, DocumentChunk

_tokenizer = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(_tokenizer.encode(text))


def split_into_sentences(text: str) -> list[str]:
    """Split text into sentences using regex — no NLTK dependency at runtime."""
    # Split on sentence-ending punctuation followed by whitespace and a capital letter
    pattern = r'(?<=[.!?])\s+(?=[A-Z])'
    sentences = re.split(pattern, text.strip())
    return [s.strip() for s in sentences if s.strip()]


def chunk_by_sentences(
    text: str,
    max_tokens: int = 400,
    overlap_tokens: int = 80,
) -> list[str]:
    """
    Sentence-aware chunking: accumulate sentences until max_tokens reached,
    then start a new chunk with overlap from the previous one.
    Preserves sentence boundaries — no sentence is split mid-way.
    """
    sentences = split_into_sentences(text)
    if not sentences:
        return [text] if text.strip() else []

    chunks: list[str] = []
    current_sentences: list[str] = []
    current_tokens = 0

    for sentence in sentences:
        sentence_tokens = count_tokens(sentence)

        # Single sentence exceeds max — split it by words
        if sentence_tokens > max_tokens:
            if current_sentences:
                chunks.append(" ".join(current_sentences))
                current_sentences = []
                current_tokens = 0
            word_chunks = _split_long_sentence(sentence, max_tokens)
            chunks.extend(word_chunks[:-1])
            last = word_chunks[-1]
            current_sentences = [last]
            current_tokens = count_tokens(last)
            continue

        if current_tokens + sentence_tokens > max_tokens and current_sentences:
            chunks.append(" ".join(current_sentences))
            # Overlap: carry over sentences from the end of the previous chunk
            overlap_sentences = _get_overlap_sentences(current_sentences, overlap_tokens)
            current_sentences = overlap_sentences + [sentence]
            current_tokens = sum(count_tokens(s) for s in current_sentences)
        else:
            current_sentences.append(sentence)
            current_tokens += sentence_tokens

    if current_sentences:
        chunks.append(" ".join(current_sentences))

    return chunks


def _split_long_sentence(sentence: str, max_tokens: int) -> list[str]:
    words = sentence.split()
    chunks, current = [], []
    current_tokens = 0
    for word in words:
        wt = count_tokens(word)
        if current_tokens + wt > max_tokens and current:
            chunks.append(" ".join(current))
            current = [word]
            current_tokens = wt
        else:
            current.append(word)
            current_tokens += wt
    if current:
        chunks.append(" ".join(current))
    return chunks


def _get_overlap_sentences(sentences: list[str], overlap_tokens: int) -> list[str]:
    overlap, tokens = [], 0
    for s in reversed(sentences):
        t = count_tokens(s)
        if tokens + t > overlap_tokens:
            break
        overlap.insert(0, s)
        tokens += t
    return overlap


def build_chunks(doc: ProcessedDocument, max_tokens: int = 400, overlap_tokens: int = 80) -> list[DocumentChunk]:
    """
    Convert a ProcessedDocument into a list of DocumentChunks.
    Each chunk carries:
      - sentence-aware content slice
      - entity names that appear in that slice
      - full document metadata (ticker, source, date, url)
    """
    raw_chunks = chunk_by_sentences(doc.rawContent, max_tokens, overlap_tokens)
    if not raw_chunks:
        raw_chunks = [doc.rawContent[:2000]]  # fallback

    entity_names = [e.normalizedText for e in doc.entities]
    total = len(raw_chunks)

    result = []
    for i, content in enumerate(raw_chunks):
        # Only attach entities whose text actually appears in this chunk
        chunk_entities = [
            name for name in entity_names
            if name.lower() in content.lower()
        ]
        result.append(DocumentChunk(
            chunkId=f"{doc.eventId}_chunk_{i}",
            eventId=doc.eventId,
            content=content,
            chunkIndex=i,
            totalChunks=total,
            tokenCount=count_tokens(content),
            ticker=doc.sourceTicker,
            sourceType=doc.sourceType,
            publishedAt=doc.publishedAt,
            url=doc.url,
            entities=chunk_entities,
        ))

    return result
