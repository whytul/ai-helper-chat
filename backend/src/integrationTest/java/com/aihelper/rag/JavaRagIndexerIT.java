package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.aiservice.AiServiceProperties;
import com.aihelper.context.ApiRequestContextFilter;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.web.client.RestClient;

/** JavaRagIndexer → AiServiceClient → /api/index 호출 e2e (MockWebServer 로 ai-service 모킹). */
class JavaRagIndexerIT {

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

  private JavaRagIndexer newIndexer(long timeoutMs) {
    var props =
        new AiServiceProperties(
            server.url("/").toString().replaceAll("/$", ""), timeoutMs, "gemma4:e4b");
    var client = new AiServiceClient(props, RestClient.builder());
    return new JavaRagIndexer(new RagPublisher(client));
  }

  @Test
  void sendsChunksToIndexEndpointWithExpectedShape() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody(
                "{\"indexed\":2,\"ids\":[\"java_class:com.example.A\",\"java_method:com.example.A.m()\"]}"));

    String src =
        """
        package com.example;
        public class A {
            public void m() {}
        }
        """;
    newIndexer(2000).index(src, "src/main/java/com/example/A.java");

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getMethod()).isEqualTo("POST");
    assertThat(req.getPath()).isEqualTo("/api/index");
    assertThat(req.getHeader("Content-Type")).contains("application/json");

    JsonNode body = json.readTree(req.getBody().readUtf8());
    assertThat(body.get("collection").asText()).isEqualTo("code_chunks");
    JsonNode items = body.get("items");
    assertThat(items.isArray()).isTrue();
    assertThat(items).hasSize(2);

    // class 청크 — 자연 키 + payload 메타 검증.
    JsonNode classItem = items.get(0);
    assertThat(classItem.get("id").asText()).isEqualTo("java_class:com.example.A");
    assertThat(classItem.get("text").asText()).contains("public class A");
    JsonNode classPayload = classItem.get("payload");
    assertThat(classPayload.get("type").asText()).isEqualTo("java_class");
    assertThat(classPayload.get("class_fq").asText()).isEqualTo("com.example.A");
    assertThat(classPayload.get("file_path").asText())
        .isEqualTo("src/main/java/com/example/A.java");

    // method 청크 — 시그니처 포함 자연 키.
    JsonNode methodItem = items.get(1);
    assertThat(methodItem.get("id").asText()).isEqualTo("java_method:com.example.A.m()");
    assertThat(methodItem.get("payload").get("method").asText()).isEqualTo("m");
  }

  @Test
  void propagatesUserAndRequestIdHeaders() throws Exception {
    MDC.put(ApiRequestContextFilter.USER_ID_MDC, "alice");
    MDC.put(ApiRequestContextFilter.REQUEST_ID_MDC, "req-77");
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"indexed\":1,\"ids\":[\"java_class:X\"]}"));

    newIndexer(2000).index("public class X {}", "X.java");

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getHeader(ApiRequestContextFilter.USER_ID_HEADER)).isEqualTo("alice");
    assertThat(req.getHeader(ApiRequestContextFilter.REQUEST_ID_HEADER)).isEqualTo("req-77");
  }

  @Test
  void serverErrorIsSwallowedNotPropagated() {
    // best-effort 정책 — ai-service 5xx 가 호출 측(분석 흐름)을 막지 않음.
    server.enqueue(new MockResponse().setResponseCode(500).setBody("boom"));

    var indexer = newIndexer(2000);
    // 예외 던지지 않아야 함.
    indexer.index("public class X {}", "X.java");
  }

  @Test
  void parseFailureIsSwallowedNotPropagated() {
    // 청크 추출 단계 실패도 흡수돼야 함.
    var indexer = newIndexer(2000);
    indexer.index("not a valid java source !!!", "Bad.java");
    // ai-service 는 호출되지 않음 — 사전 검증.
    assertThat(server.getRequestCount()).isZero();
  }
}
