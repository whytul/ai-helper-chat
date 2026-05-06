package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.AnnotationAnalysis;
import com.aihelper.analysis.AnalysisDtos.EntityAnalysis;
import com.aihelper.analysis.AnalysisDtos.EntityColumn;
import com.aihelper.analysis.AnalysisDtos.EntityRelation;
import com.aihelper.analysis.AnalysisDtos.FieldAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Specializes a generic {@link TypeAnalysis} into a JPA entity view. Skips types not annotated with
 * {@code @Entity}. Embedded/MappedSuperclass intentionally not handled in W5 (planned for later).
 */
public class JpaEntityAnalyzer {

  private static final Map<String, String> RELATION_KINDS =
      Map.of(
          "OneToOne", "ONE_TO_ONE",
          "OneToMany", "ONE_TO_MANY",
          "ManyToOne", "MANY_TO_ONE",
          "ManyToMany", "MANY_TO_MANY");

  public Optional<EntityAnalysis> analyze(TypeAnalysis type) {
    boolean isEntity = type.annotations().stream().anyMatch(a -> a.name().equals("Entity"));
    if (!isEntity) return Optional.empty();

    String tableName =
        findAnnotation(type.annotations(), "Table")
            .map(a -> a.arguments().get("name"))
            .filter(s -> s != null && !s.isBlank())
            .orElse(type.name());

    List<EntityColumn> columns = new ArrayList<>();
    List<EntityRelation> relations = new ArrayList<>();

    for (FieldAnalysis f : type.fields()) {
      Optional<EntityRelation> relation = relationOf(f);
      if (relation.isPresent()) {
        relations.add(relation.get());
      } else if (!isTransient(f)) {
        columns.add(toColumn(f));
      }
    }

    return Optional.of(
        new EntityAnalysis(type.fullyQualifiedName(), tableName, columns, relations));
  }

  private static Optional<EntityRelation> relationOf(FieldAnalysis f) {
    for (AnnotationAnalysis a : f.annotations()) {
      String kind = RELATION_KINDS.get(a.name());
      if (kind == null) continue;
      String mappedBy = nullIfBlank(a.arguments().get("mappedBy"));
      String joinColumn =
          findAnnotation(f.annotations(), "JoinColumn")
              .map(jc -> jc.arguments().get("name"))
              .filter(s -> s != null && !s.isBlank())
              .orElse(null);
      return Optional.of(new EntityRelation(f.name(), kind, f.type(), mappedBy, joinColumn));
    }
    return Optional.empty();
  }

  private static EntityColumn toColumn(FieldAnalysis f) {
    boolean pk = f.annotations().stream().anyMatch(a -> a.name().equals("Id"));
    boolean generated = f.annotations().stream().anyMatch(a -> a.name().equals("GeneratedValue"));
    Optional<AnnotationAnalysis> col = findAnnotation(f.annotations(), "Column");

    String columnName =
        col.map(a -> a.arguments().get("name"))
            .filter(s -> s != null && !s.isBlank())
            .orElse(f.name());
    Boolean nullable =
        col.map(a -> a.arguments().get("nullable")).map(Boolean::parseBoolean).orElse(null);
    Integer length =
        col.map(a -> a.arguments().get("length"))
            .filter(s -> s != null && !s.isBlank())
            .map(JpaEntityAnalyzer::parseIntOrNull)
            .orElse(null);

    return new EntityColumn(f.name(), columnName, f.type(), pk, generated, nullable, length);
  }

  private static boolean isTransient(FieldAnalysis f) {
    return f.annotations().stream().anyMatch(a -> a.name().equals("Transient"));
  }

  private static Optional<AnnotationAnalysis> findAnnotation(
      List<AnnotationAnalysis> list, String name) {
    return list.stream().filter(a -> a.name().equals(name)).findFirst();
  }

  private static String nullIfBlank(String s) {
    return (s == null || s.isBlank()) ? null : s;
  }

  private static Integer parseIntOrNull(String s) {
    try {
      return Integer.parseInt(s.trim());
    } catch (NumberFormatException e) {
      return null;
    }
  }
}
