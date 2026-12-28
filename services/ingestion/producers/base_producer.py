import json
import uuid
import logging
from datetime import datetime, timezone
from kafka import KafkaProducer
from kafka.errors import KafkaError

log = logging.getLogger(__name__)


class BaseProducer:
    def __init__(self, bootstrap_servers: str):
        self.producer = KafkaProducer(
            bootstrap_servers=bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            acks="all",
            retries=3,
            max_in_flight_requests_per_connection=1,
        )

    def publish(self, topic: str, payload: dict, key: str = None) -> bool:
        payload.setdefault("eventId", str(uuid.uuid4()))
        payload.setdefault("publishedAt", datetime.now(timezone.utc).isoformat())
        try:
            future = self.producer.send(topic, value=payload, key=key)
            future.get(timeout=10)
            log.debug("Published to topic=%s key=%s", topic, key)
            return True
        except KafkaError as e:
            log.error("Failed to publish to topic=%s: %s", topic, e)
            return False

    def close(self):
        self.producer.flush()
        self.producer.close()
