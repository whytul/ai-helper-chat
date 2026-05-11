package com.aihelper.aiservice;

import com.aihelper.context.ApiRequestContextFilter;
import java.time.Duration;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

@Component
public class AiServiceClient {

  private final RestClient restClient;

  public AiServiceClient(AiServiceProperties props, RestClient.Builder builder) {
    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(Duration.ofMillis(props.timeoutMs()));
    factory.setReadTimeout(Duration.ofMillis(props.timeoutMs()));
    // Use the auto-configured RestClient.Builder bean so observation/tracing
    // customizers (incl. W3C traceparent propagation) are applied.
    this.restClient =
        builder
            .baseUrl(props.baseUrl())
            .requestFactory(factory)
            .defaultHeader("Content-Type", MediaType.APPLICATION_JSON_VALUE)
            .build();
  }

  public AiServiceDtos.ChatResponse chat(AiServiceDtos.ChatRequest request) {
    String userId = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
    String requestId = MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC);
    try {
      return restClient
          .post()
          .uri("/api/chat")
          .headers(
              h -> {
                if (userId != null) h.add(ApiRequestContextFilter.USER_ID_HEADER, userId);
                if (requestId != null) h.add(ApiRequestContextFilter.REQUEST_ID_HEADER, requestId);
              })
          .body(request)
          .retrieve()
          .body(AiServiceDtos.ChatResponse.class);
    } catch (RestClientResponseException e) {
      throw new AiServiceException(
          "ai-service responded " + e.getStatusCode() + ": " + e.getResponseBodyAsString(), e);
    } catch (Exception e) {
      throw new AiServiceException("ai-service call failed: " + e.getMessage(), e);
    }
  }

  /** W6-1B 의 ai-service /api/index 호출. MDC userId/requestId 동일 forwarding. */
  public AiServiceDtos.IndexResult index(AiServiceDtos.IndexRequest request) {
    String userId = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
    String requestId = MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC);
    try {
      return restClient
          .post()
          .uri("/api/index")
          .headers(
              h -> {
                if (userId != null) h.add(ApiRequestContextFilter.USER_ID_HEADER, userId);
                if (requestId != null) h.add(ApiRequestContextFilter.REQUEST_ID_HEADER, requestId);
              })
          .body(request)
          .retrieve()
          .body(AiServiceDtos.IndexResult.class);
    } catch (RestClientResponseException e) {
      throw new AiServiceException(
          "ai-service responded " + e.getStatusCode() + ": " + e.getResponseBodyAsString(), e);
    } catch (Exception e) {
      throw new AiServiceException("ai-service call failed: " + e.getMessage(), e);
    }
  }

  public static class AiServiceException extends RuntimeException {
    public AiServiceException(String msg, Throwable cause) {
      super(msg, cause);
    }
  }
}
