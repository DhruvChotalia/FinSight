package com.finsight.consumer;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.KafkaHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class IngestionConsumer {

    private static final Logger log = LoggerFactory.getLogger(IngestionConsumer.class);

    private final ObjectMapper objectMapper = new ObjectMapper();
    private final RestTemplate restTemplate = new RestTemplate();

    @Value("${finsight.pipeline.nlp-service-url}")
    private String nlpServiceUrl;

    @KafkaListener(
        topics = {"raw-news", "raw-filings", "raw-market-data"},
        groupId = "finsight-ingestion-group"
    )
    public void consume(
        @Payload String message,
        @Header(KafkaHeaders.RECEIVED_TOPIC) String topic,
        @Header(KafkaHeaders.OFFSET) long offset
    ) {
        try {
            FinancialEvent event = objectMapper.readValue(message, FinancialEvent.class);
            event.setTopic(topic);
            log.info("Received event from topic={} offset={} source={} ticker={}",
                topic, offset, event.getSource(), event.getTicker());
            forwardToNlpPipeline(event);
        } catch (Exception e) {
            log.error("Failed to process message from topic={} offset={}: {}", topic, offset, e.getMessage());
        }
    }

    private void forwardToNlpPipeline(FinancialEvent event) {
        try {
            restTemplate.postForEntity(nlpServiceUrl + "/process", event, Void.class);
            log.debug("Forwarded event {} to NLP pipeline", event.getEventId());
        } catch (Exception e) {
            log.error("Failed to forward event {} to NLP pipeline: {}", event.getEventId(), e.getMessage());
        }
    }
}
