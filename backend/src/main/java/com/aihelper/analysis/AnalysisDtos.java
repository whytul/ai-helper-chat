package com.aihelper.analysis;

import java.util.List;

public final class AnalysisDtos {
  private AnalysisDtos() {}

  public record JavaSourceAnalysis(
      String packageName, List<String> imports, List<TypeAnalysis> types) {}

  public record TypeAnalysis(
      String name,
      String fullyQualifiedName,
      String kind,
      List<String> modifiers,
      List<String> annotations,
      List<FieldAnalysis> fields,
      List<MethodAnalysis> methods,
      List<TypeAnalysis> nestedTypes) {}

  public record FieldAnalysis(
      String name, String type, List<String> modifiers, List<String> annotations) {}

  public record MethodAnalysis(
      String name,
      String returnType,
      List<ParameterAnalysis> parameters,
      List<String> modifiers,
      List<String> annotations,
      String fqId) {}

  public record ParameterAnalysis(String name, String type) {}
}
