package com.aihelper.analysis;

import java.util.List;
import java.util.Map;

public final class AnalysisDtos {
  private AnalysisDtos() {}

  public record JavaSourceAnalysis(
      String packageName, List<String> imports, List<TypeAnalysis> types) {}

  public record TypeAnalysis(
      String name,
      String fullyQualifiedName,
      String kind,
      List<String> modifiers,
      List<AnnotationAnalysis> annotations,
      List<FieldAnalysis> fields,
      List<MethodAnalysis> methods,
      List<TypeAnalysis> nestedTypes) {}

  public record FieldAnalysis(
      String name, String type, List<String> modifiers, List<AnnotationAnalysis> annotations) {}

  public record MethodAnalysis(
      String name,
      String returnType,
      List<ParameterAnalysis> parameters,
      List<String> modifiers,
      List<AnnotationAnalysis> annotations,
      String fqId) {}

  public record ParameterAnalysis(String name, String type, List<AnnotationAnalysis> annotations) {}

  /**
   * Annotation with its argument values. Marker annotations have an empty {@code arguments} map.
   * Single-member annotations expose the value under key {@code "value"}.
   */
  public record AnnotationAnalysis(String name, Map<String, String> arguments) {}

  // ── Controller API specialized view (W5) ────────────────────────────────────

  public record ControllerApiAnalysis(String typeFqn, List<EndpointAnalysis> endpoints) {}

  public record EndpointAnalysis(
      String fqId,
      String httpMethod,
      String path,
      List<EndpointParameter> parameters,
      EndpointBody requestBody,
      String responseType,
      List<String> consumes,
      List<String> produces) {}

  public record EndpointParameter(String name, String type, String in, boolean required) {}

  public record EndpointBody(String type, boolean required) {}

  // ── MyBatis Mapper specialized view (W5) ────────────────────────────────────

  public record MyBatisMapperAnalysis(
      String namespace, String javaSourceFqn, List<MapperStatement> statements) {}

  public record MapperStatement(
      String id,
      String fqId,
      String sqlType,
      String sql,
      String parameterType,
      String resultType,
      String resultMap,
      JavaMethodMatch javaMethod,
      SqlAnalysis sqlAnalysis) {}

  /**
   * Best-effort SQL parse. {@code null} fields when JSqlParser can't parse the statement. {@code
   * confidence} is {@code HIGH} for static parsing, {@code MEDIUM}/{@code LOW} for LLM-inferred.
   */
  public record SqlAnalysis(String statementType, List<String> tables, String confidence) {

    public static SqlAnalysis high(String type, List<String> tables) {
      return new SqlAnalysis(type, tables, "HIGH");
    }
  }

  public record JavaMethodMatch(String returnType, List<ParameterAnalysis> parameters) {}

  // ── JPA Entity specialized view (W5) ────────────────────────────────────────

  public record EntityAnalysis(
      String typeFqn,
      String tableName,
      List<EntityColumn> columns,
      List<EntityRelation> relations) {}

  public record EntityColumn(
      String fieldName,
      String columnName,
      String type,
      boolean primaryKey,
      boolean generated,
      Boolean nullable,
      Integer length) {}

  public record EntityRelation(
      String fieldName, String kind, String targetType, String mappedBy, String joinColumn) {}

  // ── Call graph specialized view (W4) ────────────────────────────────────────

  /**
   * Result of a call-graph extraction. {@code runId} is set after persistence (the parent {@code
   * analysis_runs} row id) and {@code null} when the extractor ran in-memory only (e.g. direct
   * unit-test usage).
   */
  public record CallGraphAnalysis(Long runId, List<CallEdge> edges) {}

  /**
   * Single caller→callee edge. {@code resolved} is true when the callee fqId was resolved by
   * symbol-solver (callee is in this source unit or on the classpath); false when the symbol was
   * unresolvable (external dependency, missing source) — in that case {@code calleeFqId} carries a
   * best-effort textual hint (e.g. {@code "?.methodName"} or unqualified name).
   */
  public record CallEdge(String callerFqId, String calleeFqId, String kind, boolean resolved) {}

  /** Persisted edge view returned by query endpoints (`GET /api/analyze/...`). */
  public record CallEdgeView(
      Long id,
      Long analysisRunId,
      String callerFqId,
      String calleeFqId,
      String kind,
      boolean resolved) {}
}
