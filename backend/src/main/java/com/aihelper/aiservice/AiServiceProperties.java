package com.aihelper.aiservice;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "ai-service")
public record AiServiceProperties(
        String baseUrl,
        long timeoutMs,
        String defaultModel
) {}
