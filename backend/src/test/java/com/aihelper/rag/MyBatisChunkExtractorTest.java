package com.aihelper.rag;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.analysis.JavaParserService;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class MyBatisChunkExtractorTest {

  private final MyBatisChunkExtractor extractor =
      new MyBatisChunkExtractor(new JavaParserService());

  @Test
  void emitsOneChunkPerStatementWithSqlAsBody() {
    String xml =
        """
        <?xml version="1.0" encoding="UTF-8" ?>
        <mapper namespace="com.example.OrderMapper">
            <select id="findById" parameterType="long" resultType="com.example.Order">
                SELECT * FROM orders WHERE id = #{id}
            </select>
            <insert id="insertOrder" parameterType="com.example.Order">
                INSERT INTO orders (user_id, amount) VALUES (#{userId}, #{amount})
            </insert>
        </mapper>
        """;

    List<Chunk> chunks = extractor.extract(xml, null, "src/main/resources/mapper/OrderMapper.xml");

    assertThat(chunks).hasSize(2);

    Chunk select =
        chunks.stream().filter(c -> c.id().contains("findById")).findFirst().orElseThrow();
    assertThat(select.id()).isEqualTo("mybatis_stmt:com.example.OrderMapper.findById");
    assertThat(select.text()).contains("SELECT", "orders", "#{id}");
    Map<String, Object> p = select.payload();
    assertThat(p)
        .containsEntry("type", "mybatis_stmt")
        .containsEntry("namespace", "com.example.OrderMapper")
        .containsEntry("stmt_id", "findById")
        .containsEntry("stmt_type", "SELECT")
        .containsEntry("parameter_type", "long")
        .containsEntry("result_type", "com.example.Order")
        .containsEntry("file_path", "src/main/resources/mapper/OrderMapper.xml");
    // SQL 분석이 됐으면 tables 가 들어옴 (jsqlparser HIGH).
    assertThat(p).containsEntry("tables", List.of("orders"));
    assertThat(p).containsEntry("sql_confidence", "HIGH");

    Chunk insert =
        chunks.stream().filter(c -> c.id().contains("insertOrder")).findFirst().orElseThrow();
    assertThat(insert.payload()).containsEntry("stmt_type", "INSERT");
  }

  @Test
  void bundleEmitsChunksForAllMappersWithEmptyFilePath() {
    String xml1 =
        """
        <?xml version="1.0" encoding="UTF-8" ?>
        <mapper namespace="com.example.A">
            <select id="a1">SELECT 1</select>
        </mapper>
        """;
    String xml2 =
        """
        <?xml version="1.0" encoding="UTF-8" ?>
        <mapper namespace="com.example.B">
            <select id="b1">SELECT 2</select>
        </mapper>
        """;

    List<Chunk> chunks = extractor.extractBundle(List.of(xml1, xml2), null);

    assertThat(chunks).hasSize(2);
    assertThat(chunks)
        .extracting(Chunk::id)
        .containsExactlyInAnyOrder(
            "mybatis_stmt:com.example.A.a1", "mybatis_stmt:com.example.B.b1");
    // bundle 은 file_path 빈 문자열.
    assertThat(chunks.get(0).payload()).containsEntry("file_path", "");
  }
}
