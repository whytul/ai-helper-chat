package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class SqlAnalyzerTest {

  private final SqlAnalyzer analyzer = new SqlAnalyzer();

  @Test
  void extractsTablesFromSelectWithMyBatisParams() {
    var result = analyzer.analyzeOrNull("SELECT * FROM users WHERE id = #{id}");
    assertThat(result).isNotNull();
    assertThat(result.statementType()).isEqualTo("SELECT");
    assertThat(result.tables()).containsExactly("users");
  }

  @Test
  void extractsTablesFromJoin() {
    var result =
        analyzer.analyzeOrNull(
            "SELECT u.* FROM users u JOIN departments d ON u.dept_id = d.id WHERE u.id = #{id}");
    assertThat(result).isNotNull();
    assertThat(result.tables()).containsExactlyInAnyOrder("users", "departments");
  }

  @Test
  void detectsInsertUpdateDelete() {
    assertThat(analyzer.analyzeOrNull("INSERT INTO users (name) VALUES (#{name})").statementType())
        .isEqualTo("INSERT");
    assertThat(
            analyzer
                .analyzeOrNull("UPDATE users SET name = #{name} WHERE id = #{id}")
                .statementType())
        .isEqualTo("UPDATE");
    assertThat(analyzer.analyzeOrNull("DELETE FROM users WHERE id = #{id}").statementType())
        .isEqualTo("DELETE");
  }

  @Test
  void returnsNullOnUnparseableSql() {
    assertThat(analyzer.analyzeOrNull("this is not sql")).isNull();
    assertThat(analyzer.analyzeOrNull("")).isNull();
    assertThat(analyzer.analyzeOrNull(null)).isNull();
  }
}
