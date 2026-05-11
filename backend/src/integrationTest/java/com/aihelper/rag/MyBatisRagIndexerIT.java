package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.aiservice.AiServiceProperties;
import com.aihelper.analysis.JavaParserService;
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

class MyBatisRagIndexerIT {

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

  private MyBatisRagIndexer newIndexer() {
    var props =
        new AiServiceProperties(
            server.url("/").toString().replaceAll("/$", ""), 2000, "gemma4:e4b");
    var client = new AiServiceClient(props, RestClient.builder());
    return new MyBatisRagIndexer(new JavaParserService(), new RagPublisher(client));
  }

  @Test
  void singleMapperSendsStatementChunks() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"indexed\":1,\"ids\":[\"x\"]}"));

    String xml =
        """
        <?xml version="1.0" encoding="UTF-8" ?>
        <mapper namespace="com.example.OrderMapper">
            <select id="findById" parameterType="long" resultType="com.example.Order">
                SELECT * FROM orders WHERE id = #{id}
            </select>
        </mapper>
        """;
    newIndexer().index(xml, null, "src/main/resources/mapper/OrderMapper.xml");

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    JsonNode item = json.readTree(req.getBody().readUtf8()).get("items").get(0);
    assertThat(item.get("id").asText()).isEqualTo("mybatis_stmt:com.example.OrderMapper.findById");
    assertThat(item.get("text").asText()).contains("SELECT", "orders");
    JsonNode p = item.get("payload");
    assertThat(p.get("stmt_type").asText()).isEqualTo("SELECT");
    assertThat(p.get("namespace").asText()).isEqualTo("com.example.OrderMapper");
    assertThat(p.get("file_path").asText()).isEqualTo("src/main/resources/mapper/OrderMapper.xml");
  }

  @Test
  void bundleSendsAllMapperStatements() throws Exception {
    server.enqueue(
        new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"indexed\":2,\"ids\":[\"a\",\"b\"]}"));

    String xml1 =
        "<mapper namespace=\"com.example.A\"><select id=\"a1\">SELECT 1</select></mapper>";
    String xml2 =
        "<mapper namespace=\"com.example.B\"><select id=\"b1\">SELECT 2</select></mapper>";

    newIndexer().indexBundle(List.of(xml1, xml2), null);

    RecordedRequest req = server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    JsonNode items = json.readTree(req.getBody().readUtf8()).get("items");
    assertThat(items).hasSize(2);
    // bundle 호출 시 file_path 는 빈 문자열.
    assertThat(items.get(0).get("payload").get("file_path").asText()).isEmpty();
  }

  @Test
  void invalidXmlIsSwallowed() {
    newIndexer().index("<not a mapper/>", null, "bad.xml");
    assertThat(server.getRequestCount()).isZero();
  }
}
