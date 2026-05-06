package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.analysis.AnalysisDtos.SqlAnalysis;
import com.aihelper.analysis.SqlInferenceFallback.FallbackContext;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class SqlAnalysisCoordinatorTest {

  private static FallbackContext ctx(String sql) {
    return new FallbackContext(sql, "SELECT", null, null, null, List.of());
  }

  private static FallbackContext ctxWithKnown(String sql, List<String> known) {
    return new FallbackContext(sql, "SELECT", null, null, null, known);
  }

  @Test
  void staticSuccess_doesNotInvokeFallback() {
    AtomicInteger calls = new AtomicInteger();
    SqlInferenceFallback fallback =
        c -> {
          calls.incrementAndGet();
          return null;
        };
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    SqlAnalysis r = coord.analyze(ctx("SELECT * FROM users WHERE id = ?"));

    assertThat(r).isNotNull();
    assertThat(r.confidence()).isEqualTo("HIGH");
    assertThat(r.tables()).containsExactly("users");
    assertThat(calls.get()).isZero();
  }

  @Test
  void staticFail_invokesFallbackAndReturnsResult() {
    SqlInferenceFallback fallback = c -> new SqlAnalysis("SELECT", List.of("orders"), "MEDIUM");
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    SqlAnalysis r = coord.analyze(ctx("totally not sql"));

    assertThat(r).isNotNull();
    assertThat(r.confidence()).isEqualTo("MEDIUM");
    assertThat(r.tables()).containsExactly("orders");
  }

  @Test
  void cacheHits_skipFallbackOnSecondCall() {
    AtomicInteger calls = new AtomicInteger();
    SqlInferenceFallback fallback =
        c -> {
          calls.incrementAndGet();
          return new SqlAnalysis("SELECT", List.of("t"), "MEDIUM");
        };
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    coord.analyze(ctx("garbage sql"));
    coord.analyze(ctx("garbage sql"));

    assertThat(calls.get()).isEqualTo(1);
  }

  @Test
  void groundsAgainstKnownTables_demotesConfidenceWhenHallucinated() {
    SqlInferenceFallback fallback = c -> new SqlAnalysis("SELECT", List.of("hallucinated"), "HIGH");
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    SqlAnalysis r = coord.analyze(ctxWithKnown("garbage", List.of("users", "orders")));

    assertThat(r.tables()).containsExactly("hallucinated");
    assertThat(r.confidence()).isEqualTo("MEDIUM"); // demoted from HIGH
  }

  @Test
  void groundsAgainstKnownTables_keepsConfidenceWhenAllKnown() {
    SqlInferenceFallback fallback = c -> new SqlAnalysis("SELECT", List.of("users"), "HIGH");
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    SqlAnalysis r = coord.analyze(ctxWithKnown("garbage", List.of("users", "orders")));
    assertThat(r.confidence()).isEqualTo("HIGH");
  }

  @Test
  void fallbackException_returnsNull() {
    SqlInferenceFallback fallback =
        c -> {
          throw new RuntimeException("LLM down");
        };
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    assertThat(coord.analyze(ctx("garbage"))).isNull();
  }

  @Test
  void fallbackReturningNull_returnsNull() {
    SqlInferenceFallback fallback = c -> null;
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    assertThat(coord.analyze(ctx("garbage"))).isNull();
  }

  @Test
  void fallbackReceivesAccumulatedKnownTables_viaContext() {
    List<List<String>> seen = new ArrayList<>();
    SqlInferenceFallback fallback =
        c -> {
          seen.add(List.copyOf(c.knownTables()));
          return new SqlAnalysis("SELECT", List.of("x"), "HIGH");
        };
    var coord = new SqlAnalysisCoordinator(new SqlAnalyzer(), fallback);

    coord.analyze(ctxWithKnown("garbage 1", List.of()));
    coord.analyze(ctxWithKnown("garbage 2", List.of("a", "b")));

    assertThat(seen.get(0)).isEmpty();
    assertThat(seen.get(1)).containsExactly("a", "b");
  }
}
