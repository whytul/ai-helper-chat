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

class JpaEntityRagIndexerIT {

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

  private JpaEntityRagIndexer newIndexer() {
    var props =
        new AiServiceProperties(
            server.url("/").toString().replaceAll("/$", ""), 2000, "gemma4:e4b");
    var client = new AiServiceClient(props, RestClient.builder());
    return new JpaEntityRagIndexer(new RagPublisher(client));
  }

  @Test
  void sendsEntityChunkToIndex() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"indexed\":1,\"ids\":[\"x\"]}"));

    String src =
        """
        package com.example;
        import jakarta.persistence.*;
        @Entity @Table(name = "orders") public class Order {
            @Id private Long id;
        }
        """;
    newIndexer().index(src, "src/main/java/com/example/Order.java");

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getPath()).isEqualTo("/api/index");
    JsonNode item = json.readTree(req.getBody().readUtf8()).get("items").get(0);
    assertThat(item.get("id").asText()).isEqualTo("jpa_entity:com.example.Order");
    assertThat(item.get("payload").get("table_name").asText()).isEqualTo("orders");
  }

  @Test
  void nonEntityProducesNoCall() {
    newIndexer().index("package x; public class Plain {}", "Plain.java");
    assertThat(server.getRequestCount()).isZero();
  }
}
