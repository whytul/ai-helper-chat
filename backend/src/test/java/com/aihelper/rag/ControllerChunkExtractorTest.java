package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ControllerChunkExtractorTest {

  private final ControllerChunkExtractor extractor = new ControllerChunkExtractor();

  @Test
  void emitsOneChunkPerEndpointWithMappingMetadata() {
    String src =
        """
        package com.example;
        import org.springframework.web.bind.annotation.*;

        @RestController
        @RequestMapping("/api/orders")
        public class OrderController {
            @GetMapping("/{id}")
            public Order findById(@PathVariable Long id) { return null; }

            @PostMapping
            public Order create(@RequestBody Order body) { return null; }
        }
        """;

    List<Chunk> chunks = extractor.extract(src, "src/main/java/com/example/OrderController.java");

    assertThat(chunks).hasSize(2);

    // GET /api/orders/{id} — path param 포함 자연 키, RequestMapping basePath 합쳐짐.
    Chunk findChunk = chunks.stream().filter(c -> c.id().contains("GET")).findFirst().orElseThrow();
    assertThat(findChunk.id())
        .isEqualTo("controller_mapping:com.example.OrderController:GET#/api/orders/{id}");
    assertThat(findChunk.text()).contains("@GetMapping", "findById");
    Map<String, Object> p = findChunk.payload();
    assertThat(p)
        .containsEntry("type", "controller_mapping")
        .containsEntry("class_fq", "com.example.OrderController")
        .containsEntry("method", "findById")
        .containsEntry("http_method", "GET")
        .containsEntry("path", "/api/orders/{id}")
        .containsEntry("file_path", "src/main/java/com/example/OrderController.java")
        .containsKeys("line_start", "line_end");

    Chunk postChunk =
        chunks.stream().filter(c -> c.id().contains("POST")).findFirst().orElseThrow();
    assertThat(postChunk.id())
        .isEqualTo("controller_mapping:com.example.OrderController:POST#/api/orders");
  }

  @Test
  void nonControllerTypesProduceNoChunks() {
    String src =
        """
        package com.example;
        public class PlainPojo { public void m() {} }
        """;
    assertThat(extractor.extract(src, "PlainPojo.java")).isEmpty();
  }

  @Test
  void filePathFallsBackToEmptyStringWhenNull() {
    String src =
        """
        package com.example;
        import org.springframework.web.bind.annotation.*;
        @RestController
        public class C { @GetMapping("/x") public String hi() { return "x"; } }
        """;
    assertThat(extractor.extract(src, null).get(0).payload()).containsEntry("file_path", "");
  }
}
