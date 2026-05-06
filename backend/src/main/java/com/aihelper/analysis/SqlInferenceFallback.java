package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.SqlAnalysis;
import java.util.List;

/**
 * Strategy for inferring SQL analysis when the static parser fails. Implementations may delegate to
 * an LLM, return {@code null} when unavailable, etc.
 */
@FunctionalInterface
public interface SqlInferenceFallback {

  SqlAnalysis fallback(FallbackContext context);

  /**
   * Inputs for an inference call. {@code knownTables} is the set of tables already extracted from
   * other statements in the same mapper — used to ground the LLM and reject hallucinated names.
   */
  record FallbackContext(
      String sql,
      String statementTypeHint,
      String parameterType,
      String resultType,
      String javaMethodSignature,
      List<String> knownTables) {}
}
