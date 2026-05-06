package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.SqlAnalysis;
import com.aihelper.analysis.SqlInferenceFallback.FallbackContext;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/**
 * Static-first → LLM-fallback chain for SQL analysis. Caches fallback results by SQL text so the
 * same statement is not re-inferred multiple times within a process lifetime.
 */
@Component
public class SqlAnalysisCoordinator {

  private static final Logger log = LoggerFactory.getLogger(SqlAnalysisCoordinator.class);

  private final SqlAnalyzer staticAnalyzer;
  private final SqlInferenceFallback fallback;
  private final Map<String, SqlAnalysis> cache = new ConcurrentHashMap<>();

  public SqlAnalysisCoordinator(SqlAnalyzer staticAnalyzer, SqlInferenceFallback fallback) {
    this.staticAnalyzer = staticAnalyzer;
    this.fallback = fallback;
  }

  /** Returns SqlAnalysis or {@code null} if both static parse and fallback yield nothing. */
  public SqlAnalysis analyze(FallbackContext ctx) {
    SqlAnalysis statResult = staticAnalyzer.analyzeOrNull(ctx.sql());
    if (statResult != null) return statResult;
    if (fallback == null) return null;

    SqlAnalysis cached = cache.get(ctx.sql());
    if (cached != null) return cached;

    SqlAnalysis llmResult;
    try {
      llmResult = fallback.fallback(ctx);
    } catch (Exception e) {
      log.warn("SQL inference fallback failed: {}", e.getMessage());
      return null;
    }
    if (llmResult == null) return null;

    SqlAnalysis grounded = groundAgainstKnownTables(llmResult, ctx.knownTables());
    cache.put(ctx.sql(), grounded);
    return grounded;
  }

  /**
   * If the LLM returned tables we have never seen elsewhere in the analysis run, demote confidence
   * to LOW. This is a guard against LLM hallucination of table names.
   */
  private static SqlAnalysis groundAgainstKnownTables(
      SqlAnalysis result, java.util.List<String> known) {
    if (known == null || known.isEmpty()) return result;
    boolean hasUnknown = result.tables().stream().anyMatch(t -> !known.contains(t));
    if (!hasUnknown) return result;
    String demoted = "HIGH".equals(result.confidence()) ? "MEDIUM" : "LOW";
    return new SqlAnalysis(result.statementType(), result.tables(), demoted);
  }
}
