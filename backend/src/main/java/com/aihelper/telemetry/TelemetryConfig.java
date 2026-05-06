package com.aihelper.telemetry;

import io.opentelemetry.exporter.logging.LoggingSpanExporter;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Console SpanExporter is always registered so traces are observable in dev without any collector.
 * OTLP exporter is auto-configured by Spring Boot when {@code management.otlp.tracing.endpoint}
 * (or env {@code MANAGEMENT_OTLP_TRACING_ENDPOINT}) is set — leave unset to skip OTLP cleanly.
 */
@Configuration
public class TelemetryConfig {

    @Bean
    public SpanExporter loggingSpanExporter() {
        return LoggingSpanExporter.create();
    }
}
