package com.finsight.consumer;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.Map;

@Data
@NoArgsConstructor
@JsonIgnoreProperties(ignoreUnknown = true)
public class FinancialEvent {
    private String eventId;
    private String source;       // "news" | "sec-filing" | "market-data"
    private String topic;
    private String rawContent;
    private String ticker;       // e.g. "AAPL", "TSLA"
    private String publishedAt;
    private String url;
    private Map<String, Double> price;   // market data only: close, changePercent
}
