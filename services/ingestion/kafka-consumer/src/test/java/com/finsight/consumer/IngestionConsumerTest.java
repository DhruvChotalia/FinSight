package com.finsight.consumer;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

import static org.springframework.test.web.client.match.MockRestRequestMatchers.jsonPath;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class IngestionConsumerTest {

    private static final String QUOTE = """
        {"eventId": "market-JPM", "source": "market-data", "ticker": "JPM", "rawContent": "JPM closed at $308.22",
         "price": {"close": 308.22, "changePercent": -0.95}, "somethingNew": true}""";

    private final IngestionConsumer consumer = new IngestionConsumer();
    private MockRestServiceServer nlp;

    @BeforeEach
    void setUp() {
        ReflectionTestUtils.setField(consumer, "nlpServiceUrl", "http://nlp");
        nlp = MockRestServiceServer.bindTo((RestTemplate) ReflectionTestUtils.getField(consumer, "restTemplate")).build();
    }

    @Test
    void forwardsTheEventWithItsPriceAndTopic() {
        nlp.expect(requestTo("http://nlp/process"))
            .andExpect(jsonPath("$.eventId").value("market-JPM"))
            .andExpect(jsonPath("$.price.close").value(308.22))
            .andExpect(jsonPath("$.topic").value("raw-market-data"))
            .andRespond(withSuccess());
        consumer.consume(QUOTE, "raw-market-data", 1);
        nlp.verify();
    }

    @Test
    void aBadMessageOrAFailingServiceDoesNotStopTheConsumer() {
        nlp.expect(requestTo("http://nlp/process")).andRespond(withServerError());
        consumer.consume("not json", "raw-news", 1);
        consumer.consume(QUOTE, "raw-market-data", 2);
        nlp.verify();
    }
}
