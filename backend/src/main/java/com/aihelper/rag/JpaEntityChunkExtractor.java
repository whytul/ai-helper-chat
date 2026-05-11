package com.aihelper.rag;

import com.aihelper.analysis.AnalysisDtos.EntityAnalysis;
import com.aihelper.analysis.AnalysisDtos.JavaSourceAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import com.aihelper.analysis.JavaSourceAnalyzer;
import com.aihelper.analysis.JpaEntityAnalyzer;
import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseProblemException;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.body.TypeDeclaration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * JPA {@code @Entity} 청크 추출 (W6-1C-2).
 *
 * <p>자연 키: {@code jpa_entity:{class_fq}}. 같은 클래스의 {@code java_class:} 청크와는 자연 키가 달라 충돌 없음 — payload
 * type 으로 검색 시 사용자 의도 분기.
 *
 * <p>payload: type / file_path / class_fq / table_name / column_count / relation_count / line_start
 * / line_end.
 */
public class JpaEntityChunkExtractor {

  private static final String TYPE = "jpa_entity";

  private final JavaParser parser =
      new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21));
  private final JavaSourceAnalyzer javaAnalyzer = new JavaSourceAnalyzer();
  private final JpaEntityAnalyzer entityAnalyzer = new JpaEntityAnalyzer();

  public List<Chunk> extract(String source, String filePath) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    CompilationUnit cu = result.getResult().get();
    JavaSourceAnalysis java = javaAnalyzer.analyze(cu);
    String[] lines = source.split("\n", -1);
    String fp = filePath == null ? "" : filePath;
    Map<String, TypeDeclaration<?>> typeByFqn = buildTypeIndex(cu);

    List<Chunk> chunks = new ArrayList<>();
    collect(java.types(), typeByFqn, lines, fp, chunks);
    return chunks;
  }

  private void collect(
      List<TypeAnalysis> types,
      Map<String, TypeDeclaration<?>> typeByFqn,
      String[] lines,
      String filePath,
      List<Chunk> out) {
    for (TypeAnalysis t : types) {
      entityAnalyzer
          .analyze(t)
          .ifPresent(entity -> emitEntity(entity, typeByFqn, lines, filePath, out));
      collect(t.nestedTypes(), typeByFqn, lines, filePath, out);
    }
  }

  private void emitEntity(
      EntityAnalysis entity,
      Map<String, TypeDeclaration<?>> typeByFqn,
      String[] lines,
      String filePath,
      List<Chunk> out) {
    TypeDeclaration<?> td = typeByFqn.get(entity.typeFqn());
    if (td == null) return;
    int start = td.getBegin().map(p -> p.line).orElse(0);
    int end = td.getEnd().map(p -> p.line).orElse(0);

    Map<String, Object> payload = new LinkedHashMap<>();
    payload.put("type", TYPE);
    payload.put("file_path", filePath);
    payload.put("class_fq", entity.typeFqn());
    payload.put("table_name", entity.tableName());
    payload.put("column_count", entity.columns().size());
    payload.put("relation_count", entity.relations().size());
    payload.put("line_start", start);
    payload.put("line_end", end);
    out.add(new Chunk(TYPE + ":" + entity.typeFqn(), slice(lines, start, end), payload));
  }

  private static Map<String, TypeDeclaration<?>> buildTypeIndex(CompilationUnit cu) {
    Map<String, TypeDeclaration<?>> map = new HashMap<>();
    // findAll(TypeDeclaration.class) returns raw — cast fqn to String 으로 컴파일러 만족.
    cu.findAll(TypeDeclaration.class)
        .forEach(td -> td.getFullyQualifiedName().ifPresent(fqn -> map.put((String) fqn, td)));
    return map;
  }

  private static String slice(String[] lines, int beginLine, int endLine) {
    if (beginLine <= 0 || endLine <= 0) return "";
    StringBuilder sb = new StringBuilder();
    for (int i = beginLine - 1; i < endLine && i < lines.length; i++) {
      if (sb.length() > 0) sb.append("\n");
      sb.append(lines[i]);
    }
    return sb.toString();
  }
}
