package com.aihelper.error;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.context.ApiRequestContextFilter;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;

class GlobalExceptionHandlerTest {

  private final GlobalExceptionHandler handler = new GlobalExceptionHandler();

  @AfterEach
  void clearMdc() {
    MDC.clear();
  }

  @Test
  void aiServiceException_returns502WithCodeAndRequestId() {
    MDC.put(ApiRequestContextFilter.REQUEST_ID_MDC, "req-xyz");
    var ex =
        new AiServiceClient.AiServiceException(
            "ai-service down", new RuntimeException("conn refused"));

    var res = handler.handleAiServiceException(ex);

    assertThat(res.getStatusCode()).isEqualTo(HttpStatus.BAD_GATEWAY);
    ApiError body = res.getBody();
    assertThat(body).isNotNull();
    assertThat(body.code()).isEqualTo("AI_SERVICE_UNAVAILABLE");
    assertThat(body.message()).isEqualTo("ai-service down");
    assertThat(body.requestId()).isEqualTo("req-xyz");
    assertThat(body.timestamp()).isNotNull();
  }

  @Test
  void unexpectedException_returns500WithGenericMessage() {
    var res = handler.handleUnexpected(new IllegalStateException("internals leaked"));

    assertThat(res.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
    assertThat(res.getBody().code()).isEqualTo("INTERNAL_ERROR");
    assertThat(res.getBody().message()).doesNotContain("internals leaked");
  }

  @Test
  void parseProblemException_returns400WithCode() {
    var ex = new com.github.javaparser.ParseProblemException(java.util.List.of());
    var res = handler.handleParseProblem(ex);

    assertThat(res.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    assertThat(res.getBody().code()).isEqualTo("PARSE_ERROR");
  }
}
