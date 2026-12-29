#!/usr/bin/env bash
# Create the FinSight Kafka topics. Safe to re-run: existing topics are kept.
# Run with: bash scripts/create_kafka_topics.sh
set -euo pipefail

for topic in financial.news sec.filings market.data nlp.entities risk.alerts; do
  docker exec finsight-kafka kafka-topics --bootstrap-server localhost:9092 \
    --create --if-not-exists --topic "$topic" --partitions 3 --replication-factor 1
done

docker exec finsight-kafka kafka-topics --bootstrap-server localhost:9092 --list
