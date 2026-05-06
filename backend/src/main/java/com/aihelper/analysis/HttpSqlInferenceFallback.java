package com.aihelper.analysis;

import com.aihelper.aiservice.AiServiceProperties;
import com.aihelper.analysis.AnalysisDtos.SqlAnalysis;
import com.aihelper.context.ApiRequestContextFilter;
import java.time.Duration;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** Calls ai-service {@code /api/infer/sql} and adapts the response to {@link SqlAnalysis}. */
@Component
public class HttpSqlInferenceFallback implements SqlInferenceFallback {

  private static final Logger log = LoggerFactory.getLogger(HttpSqlInferenceFallback.class);

  private final RestClient restClient;

  public HttpSqlInferenceFallback(AiServiceProperties props, RestClient.Builder builder) {
    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(Duration.ofMillis(props.timeoutMs()));
    factory.setReadTimeout(Duration.ofMillis(props.timeoutMs()));
    this.restClient =
        builder
            .baseUrl(props.baseUrl())
            .requestFactory(factory)
            .defaultHeader("Content-Type", MediaType.APPLICATION_JSON_VALUE)
            .build();
  }

  @Override
  public SqlAnalysis fallback(FallbackContext ctx) {
    String userId = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
    String requestId = MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC);

    var body =
        new InferRequest(
            ctx.sql(),
            ctx.statementTypeHint(),
            ctx.parameterType(),
            ctx.resultType(),
            ctx.javaMethodSignature(),
            ctx.knownTables() == null ? List.of() : ctx.knownTables());

    try {
      InferResponse res =
          restClient
              .post()
              .uri("/api/infer/sql")
              .headers(
                  h -> {
                    if (userId != null) h.add(ApiRequestContextFilter.USER_ID_HEADER, userId);
                    if (requestId != null)
                      h.add(ApiRequestContextFilter.REQUEST_ID_HEADER, requestId);
                  })
              .body(body)
              .retrieve()
              .body(InferResponse.class);
      if (res == null) return null;
      return new SqlAnalysis(res.statement_type(), res.tables(), res.confidence());
    } catch (Exception e) {
      log.warn("ai-service inference failed: {}", e.getMessage());
      return null;
    }
  }

  public record InferRequest(
      String sql,
      String statement_type_hint,
      String parameter_type,
      String result_type,
      String java_method_signature,
      List<String> known_tables) {}

  public record InferResponse(
      List<String> tables, String statement_type, String confidence, String reasoning) {}
}
