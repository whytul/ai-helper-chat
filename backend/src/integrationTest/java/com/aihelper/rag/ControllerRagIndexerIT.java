package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.aiservice.AiServiceProperties;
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

class ControllerRagIndexerIT {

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

  private ControllerRagIndexer newIndexer() {
    var props =
        new AiServiceProperties(
            server.url("/").toString().replaceAll("/$", ""), 2000, "gemma4:e4b");
    var client = new AiServiceClient(props, RestClient.builder());
    return new ControllerRagIndexer(new RagPublisher(client));
  }

  @Test
  void sendsEndpointChunksToIndex() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"indexed\":1,\"ids\":[\"x\"]}"));

    String src =
        """
        package com.example;
        import org.springframework.web.bind.annotation.*;
        @RestController
        public class C { @GetMapping("/hi") public String hi() { return "x"; } }
        """;
    newIndexer().index(src, "src/main/java/com/example/C.java");

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getPath()).isEqualTo("/api/index");
    JsonNode body = json.readTree(req.getBody().readUtf8());
    assertThat(body.get("collection").asText()).isEqualTo("code_chunks");
    JsonNode item0 = body.get("items").get(0);
    assertThat(item0.get("id").asText()).isEqualTo("controller_mapping:com.example.C:GET#/hi");
    assertThat(item0.get("payload").get("http_method").asText()).isEqualTo("GET");
  }

  @Test
  void serverErrorIsSwallowedNotPropagated() {
    server.enqueue(new MockResponse().setResponseCode(500));
    newIndexer()
        .index(
            "package com.example; import org.springframework.web.bind.annotation.*;"
                + " @RestController public class C { @GetMapping(\"/x\") public String x()"
                + " { return \"x\"; } }",
            "C.java");
    // 예외 X — best-effort.
  }

  @Test
  void nonControllerProducesNoCall() {
    newIndexer().index("package x; public class Plain { public void m() {} }", "Plain.java");
    assertThat(server.getRequestCount()).isZero();
  }
}
