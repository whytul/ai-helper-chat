package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class JpaEntityChunkExtractorTest {

  private final JpaEntityChunkExtractor extractor = new JpaEntityChunkExtractor();

  @Test
  void emitsEntityChunkWithTableAndColumnMetadata() {
    String src =
        """
        package com.example;
        import jakarta.persistence.*;

        @Entity
        @Table(name = "orders")
        public class Order {
            @Id @GeneratedValue
            private Long id;
            @Column(name = "user_id", nullable = false)
            private Long userId;
            @OneToMany(mappedBy = "order")
            private java.util.List<OrderItem> items;
        }
        """;

    List<Chunk> chunks = extractor.extract(src, "src/main/java/com/example/Order.java");

    assertThat(chunks).hasSize(1);
    Chunk c = chunks.get(0);
    assertThat(c.id()).isEqualTo("jpa_entity:com.example.Order");
    assertThat(c.text()).contains("@Entity", "@Table", "user_id");
    Map<String, Object> p = c.payload();
    assertThat(p)
        .containsEntry("type", "jpa_entity")
        .containsEntry("class_fq", "com.example.Order")
        .containsEntry("table_name", "orders")
        .containsEntry("column_count", 2)
        .containsEntry("relation_count", 1);
  }

  @Test
  void nonEntityProducesNoChunks() {
    String src =
        """
        package com.example;
        public class Plain { private String name; }
        """;
    assertThat(extractor.extract(src, "Plain.java")).isEmpty();
  }

  @Test
  void naturalKeyIsDistinctFromJavaClassChunk() {
    // 같은 class 라도 jpa_entity: 와 java_class: 가 다른 자연 키 → 다른 uuid → 충돌 없음.
    String src =
        """
        package com.example;
        import jakarta.persistence.Entity;
        @Entity public class X { }
        """;
    assertThat(extractor.extract(src, "X.java").get(0).id()).isEqualTo("jpa_entity:com.example.X");
  }
}
