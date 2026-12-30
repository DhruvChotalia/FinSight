"""
Integration tests for the Kafka pipeline against a real Kafka container.
Tests: topic creation, producer publish, consumer receive, message schema validation.
"""
import json
import time
import pytest
from kafka import KafkaProducer, KafkaConsumer
from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import TopicAlreadyExistsError


pytestmark = [pytest.mark.timeout(180)]

TOPICS = ["financial.news", "financial.sec_filings", "financial.processed"]


@pytest.fixture(scope="module")
def admin_client(kafka_bootstrap: str):
    client = KafkaAdminClient(bootstrap_servers=kafka_bootstrap)
    topics = [NewTopic(name=t, num_partitions=1, replication_factor=1) for t in TOPICS]
    try:
        client.create_topics(new_topics=topics)
    except TopicAlreadyExistsError:
        pass
    yield client
    client.close()


@pytest.fixture
def producer(kafka_bootstrap: str, admin_client):
    p = KafkaProducer(
        bootstrap_servers=kafka_bootstrap,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
        acks="all",
        retries=3,
    )
    yield p
    p.close()


@pytest.fixture
def consumer_factory(kafka_bootstrap: str):
    consumers = []
    def _make(topic: str, group_id: str = "test-group"):
        c = KafkaConsumer(
            topic,
            bootstrap_servers=kafka_bootstrap,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            auto_offset_reset="earliest",
            group_id=group_id,
            consumer_timeout_ms=10000,
        )
        consumers.append(c)
        return c
    yield _make
    for c in consumers:
        c.close()


class TestTopicCreation:
    def test_topics_exist(self, admin_client: KafkaAdminClient):
        existing = admin_client.list_topics()
        for topic in TOPICS:
            assert topic in existing


class TestProduceConsume:
    def test_news_message_roundtrip(self, producer: KafkaProducer, consumer_factory):
        payload = {
            "id":        "news-001",
            "ticker":    "AAPL",
            "headline":  "Apple reports record Q4 earnings",
            "source":    "reuters",
            "timestamp": "2024-11-01T10:00:00Z",
        }
        producer.send("financial.news", key="AAPL", value=payload)
        producer.flush()

        consumer = consumer_factory("financial.news", group_id="test-news")
        messages = list(consumer)
        assert len(messages) >= 1
        received = messages[-1].value
        assert received["ticker"] == "AAPL"
        assert received["id"] == "news-001"

    def test_sec_filing_message_schema(self, producer: KafkaProducer, consumer_factory):
        filing = {
            "id":           "10k-aapl-2024",
            "ticker":       "AAPL",
            "filing_type":  "10-K",
            "cik":          "0000320193",
            "content":      "Risk factors include regulatory scrutiny...",
            "filed_at":     "2024-11-01T00:00:00Z",
        }
        producer.send("financial.sec_filings", key="AAPL", value=filing)
        producer.flush()

        consumer = consumer_factory("financial.sec_filings", group_id="test-sec")
        messages = list(consumer)
        assert any(m.value["id"] == "10k-aapl-2024" for m in messages)

    def test_message_key_partitioning(self, producer: KafkaProducer, consumer_factory):
        """Messages with the same key should land in the same partition."""
        tickers = ["AAPL"] * 5
        partitions_seen = set()
        for ticker in tickers:
            future = producer.send("financial.news", key=ticker, value={"ticker": ticker})
            meta = future.get(timeout=10)
            partitions_seen.add(meta.partition)
        producer.flush()
        # Same key → same partition
        assert len(partitions_seen) == 1

    def test_high_throughput_publish(self, producer: KafkaProducer):
        """Publish 1000 messages without error."""
        start = time.time()
        for i in range(1000):
            producer.send("financial.news", key=f"TICK{i % 10}", value={
                "id": f"msg-{i}", "ticker": f"TICK{i % 10}", "content": f"news item {i}"
            })
        producer.flush()
        elapsed = time.time() - start
        # 1000 messages in under 10s is comfortably achievable
        assert elapsed < 10.0, f"High-throughput publish too slow: {elapsed:.2f}s"

    def test_large_payload_handled(self, producer: KafkaProducer, consumer_factory):
        """A realistic 10-K filing (~50KB text) must publish and consume correctly."""
        large_content = "regulatory risk " * 3000  # ~48KB
        payload = {
            "id":          "10k-large-001",
            "ticker":      "JPM",
            "filing_type": "10-K",
            "content":     large_content,
            "filed_at":    "2024-10-01T00:00:00Z",
        }
        producer.send("financial.sec_filings", key="JPM", value=payload)
        producer.flush()

        consumer = consumer_factory("financial.sec_filings", group_id="test-large")
        messages = list(consumer)
        found = next((m for m in messages if m.value.get("id") == "10k-large-001"), None)
        assert found is not None
        assert len(found.value["content"]) > 10_000


class TestConsumerGroupOffsets:
    def test_consumer_group_commits_offset(self, producer: KafkaProducer, consumer_factory):
        """Consumer should commit offset so messages aren't re-consumed."""
        for i in range(3):
            producer.send("financial.news", key="MSFT", value={"id": f"offset-{i}", "ticker": "MSFT"})
        producer.flush()

        # First consumer reads all
        c1 = consumer_factory("financial.news", group_id="offset-test-group")
        first_batch = list(c1)
        assert len(first_batch) >= 3
        c1.commit()
        c1.close()  # leave the group so the second consumer gets the partition

        # Second consumer in same group should see no new messages
        c2 = consumer_factory("financial.news", group_id="offset-test-group")
        second_batch = [m for m in c2 if m.value.get("id", "").startswith("offset-")]
        assert len(second_batch) == 0
