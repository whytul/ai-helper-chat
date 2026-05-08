package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.aiservice.AiServiceProperties;
import com.aihelper.context.ApiRequestContextFilter;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.web.client.RestClient;

class HttpSqlInferenceFallbackTest {

  private MockWebServer server;
  private final ObjectMapper json = new ObjectMapper();

  @BeforeEach
  void setUp() throws Exception {
    server = new MockWebServer();
    server.start();
  }

  @AfterEach
  void tearDown() throws Exception {
    MDC.clear();
    server.shutdown();
  }

  private HttpSqlInferenceFallback newFallback(long timeoutMs) {
    var props =
        new AiServiceProperties(
            server.url("/").toString().replaceAll("/$", ""), timeoutMs, "gemma4:e4b");
    return new HttpSqlInferenceFallback(props, RestClient.builder());
  }

  private SqlInferenceFallback.FallbackContext sampleCtx() {
    return new SqlInferenceFallback.FallbackContext(
        "SELECT * FROM users WHERE id = #{id}",
        "SELECT",
        "long",
        "com.foo.User",
        "User findById(Long id)",
        List.of("orders", "users"));
  }

  @Test
  void happyPathSerializesPayloadAndDeserializesResponse() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody(
                "{\"tables\":[\"users\"],\"statement_type\":\"SELECT\","
                    + "\"confidence\":\"HIGH\",\"reasoning\":\"matched users\"}"));

    var fallback = newFallback(2000);
    var result = fallback.fallback(sampleCtx());

    assertThat(result).isNotNull();
    assertThat(result.tables()).containsExactly("users");
    assertThat(result.statementType()).isEqualTo("SELECT");
    assertThat(result.confidence()).isEqualTo("HIGH");

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getMethod()).isEqualTo("POST");
    assertThat(req.getPath()).isEqualTo("/api/infer/sql");
    assertThat(req.getHeader("Content-Type")).contains("application/json");

    JsonNode body = json.readTree(req.getBody().readUtf8());
    assertThat(body.get("sql").asText()).isEqualTo("SELECT * FROM users WHERE id = #{id}");
    assertThat(body.get("statement_type_hint").asText()).isEqualTo("SELECT");
    assertThat(body.get("parameter_type").asText()).isEqualTo("long");
    assertThat(body.get("result_type").asText()).isEqualTo("com.foo.User");
    assertThat(body.get("java_method_signature").asText()).isEqualTo("User findById(Long id)");
    assertThat(body.get("known_tables")).isNotNull();
    assertThat(body.get("known_tables").isArray()).isTrue();
    assertThat(body.get("known_tables").get(0).asText()).isEqualTo("orders");
    assertThat(body.get("known_tables").get(1).asText()).isEqualTo("users");
  }

  @Test
  void propagatesUserAndRequestIdHeadersFromMdc() throws Exception {
    MDC.put(ApiRequestContextFilter.USER_ID_MDC, "alice");
    MDC.put(ApiRequestContextFilter.REQUEST_ID_MDC, "req-123");
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"tables\":[],\"statement_type\":\"SELECT\",\"confidence\":\"LOW\"}"));

    newFallback(2000).fallback(sampleCtx());

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getHeader(ApiRequestContextFilter.USER_ID_HEADER)).isEqualTo("alice");
    assertThat(req.getHeader(ApiRequestContextFilter.REQUEST_ID_HEADER)).isEqualTo("req-123");
  }

  @Test
  void omitsContextHeadersWhenMdcEmpty() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"tables\":[],\"statement_type\":\"SELECT\",\"confidence\":\"LOW\"}"));

    newFallback(2000).fallback(sampleCtx());

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getHeader(ApiRequestContextFilter.USER_ID_HEADER)).isNull();
    assertThat(req.getHeader(ApiRequestContextFilter.REQUEST_ID_HEADER)).isNull();
  }

  @Test
  void serverErrorReturnsNullInsteadOfThrowing() {
    server.enqueue(new MockResponse().setResponseCode(500).setBody("kaboom"));

    var result = newFallback(2000).fallback(sampleCtx());
    assertThat(result).isNull();
  }

  @Test
  void readTimeoutReturnsNullInsteadOfThrowing() {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"tables\":[],\"statement_type\":\"SELECT\",\"confidence\":\"LOW\"}")
            .setBodyDelay(2, TimeUnit.SECONDS));

    var result = newFallback(200).fallback(sampleCtx());
    assertThat(result).isNull();
  }
}
