package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class JavaSourceChunkExtractorTest {

  private final JavaSourceChunkExtractor extractor = new JavaSourceChunkExtractor();

  @Test
  void extractsClassAndMethodChunksWithNaturalKeys() {
    String src =
        """
        package com.example;

        public class OrderService {
            public Order createOrder(Long userId) { return new Order(); }
            public Order updateOrder(Long id, String memo) { return null; }
        }
        """;

    List<Chunk> chunks = extractor.extract(src, "src/main/java/com/example/OrderService.java");

    // class 1 + method 2 = 3.
    assertThat(chunks).hasSize(3);

    // class 청크 — 자연 키, body, payload 검증.
    Chunk classChunk = chunks.get(0);
    assertThat(classChunk.id()).isEqualTo("java_class:com.example.OrderService");
    assertThat(classChunk.text())
        .contains("public class OrderService", "createOrder", "updateOrder");
    Map<String, Object> classP = classChunk.payload();
    assertThat(classP)
        .containsEntry("type", "java_class")
        .containsEntry("class_fq", "com.example.OrderService")
        .containsEntry("file_path", "src/main/java/com/example/OrderService.java")
        .containsKey("line_start")
        .containsKey("line_end");

    // method 청크들 — 시그니처 포함된 자연 키.
    Chunk createChunk = chunks.get(1);
    assertThat(createChunk.id())
        .isEqualTo("java_method:com.example.OrderService.createOrder(Long)");
    assertThat(createChunk.text()).contains("createOrder", "new Order");
    assertThat(createChunk.payload())
        .containsEntry("type", "java_method")
        .containsEntry("method", "createOrder")
        .containsEntry("class_fq", "com.example.OrderService");

    Chunk updateChunk = chunks.get(2);
    assertThat(updateChunk.id())
        .isEqualTo("java_method:com.example.OrderService.updateOrder(Long,String)");
  }

  @Test
  void overloadedMethodsHaveDistinctNaturalKeys() {
    // 같은 이름이라도 시그니처가 다르면 다른 자연 키 — uuid5 충돌 방지.
    String src =
        """
        package com.example;
        public class Calc {
            public int add(int a) { return a; }
            public int add(int a, int b) { return a + b; }
        }
        """;
    List<Chunk> chunks = extractor.extract(src, "Calc.java");
    List<String> ids = chunks.stream().map(Chunk::id).toList();
    assertThat(ids)
        .contains(
            "java_method:com.example.Calc.add(int)", "java_method:com.example.Calc.add(int,int)");
  }

  @Test
  void constructorIsEmittedAsInitMethodChunk() {
    String src =
        """
        package com.example;
        public class A {
            public A(String name) { }
        }
        """;
    List<Chunk> chunks = extractor.extract(src, "A.java");

    // <init> 도 method 청크로 — fqId 패턴은 call_edges 와 일관.
    assertThat(chunks).extracting(Chunk::id).contains("java_method:com.example.A.<init>(String)");
  }

  @Test
  void nestedTypesProduceTheirOwnChunks() {
    String src =
        """
        package com.example;
        public class Outer {
            public void outerM() {}
            public static class Inner {
                public void innerM() {}
            }
        }
        """;
    List<Chunk> chunks = extractor.extract(src, "Outer.java");
    List<String> ids = chunks.stream().map(Chunk::id).toList();
    assertThat(ids)
        .contains(
            "java_class:com.example.Outer",
            "java_method:com.example.Outer.outerM()",
            "java_class:com.example.Outer.Inner",
            "java_method:com.example.Outer.Inner.innerM()");
  }

  @Test
  void filePathInPayloadFallsBackToEmptyString() {
    String src =
        """
        package com.example;
        public class X { public void m() {} }
        """;
    List<Chunk> chunks = extractor.extract(src, null);
    assertThat(chunks.get(0).payload()).containsEntry("file_path", "");
  }

  @Test
  void emptyPackageFqnHasNoLeadingDot() {
    String src = "public class NoPkg { public void m() {} }";
    List<Chunk> chunks = extractor.extract(src, "NoPkg.java");
    assertThat(chunks.get(0).id()).isEqualTo("java_class:NoPkg");
    assertThat(chunks.get(1).id()).isEqualTo("java_method:NoPkg.m()");
  }

  @Test
  void bodyTextIsSourceLineRangeNotAstToString() {
    // AST toString() 은 포맷 변형 가능 — 원본 line range 슬라이스인지 확인.
    String src =
        """
        package com.example;
        public class Foo {
            // 주석도 보존
            public void m() {
                int x =     1; // 공백/주석 그대로
            }
        }
        """;
    List<Chunk> chunks = extractor.extract(src, "Foo.java");
    Chunk mChunk = chunks.stream().filter(c -> c.id().contains(".m(")).findFirst().orElseThrow();
    assertThat(mChunk.text()).contains("// 공백/주석 그대로", "int x =     1");
  }
}
