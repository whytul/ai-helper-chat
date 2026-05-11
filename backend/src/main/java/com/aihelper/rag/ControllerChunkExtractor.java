package com.aihelper.rag;

import com.aihelper.analysis.AnalysisDtos.ControllerApiAnalysis;
import com.aihelper.analysis.AnalysisDtos.EndpointAnalysis;
import com.aihelper.analysis.AnalysisDtos.JavaSourceAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import com.aihelper.analysis.ControllerApiAnalyzer;
import com.aihelper.analysis.JavaSourceAnalyzer;
import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseProblemException;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.TypeDeclaration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Spring controller endpoint 청크 추출 (W6-1C-2).
 *
 * <p>자연 키: {@code controller_mapping:{class_fq}:{httpMethod}#{path}}. path param {@code {id}} 는 그대로
 * 포함 — uuid5 변환에 안전.
 *
 * <p>본문: endpoint 메서드의 line range 슬라이스 (어노테이션 포함). payload: type / file_path / class_fq / method /
 * http_method / path / line_start / line_end.
 *
 * <p>endpoint.fqId 가 MethodDeclaration 과 매칭 안 되면(이상 케이스) 해당 endpoint skip.
 */
public class ControllerChunkExtractor {

  private static final String TYPE = "controller_mapping";

  private final JavaParser parser =
      new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21));
  private final JavaSourceAnalyzer javaAnalyzer = new JavaSourceAnalyzer();
  private final ControllerApiAnalyzer controllerAnalyzer = new ControllerApiAnalyzer();

  public List<Chunk> extract(String source, String filePath) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    CompilationUnit cu = result.getResult().get();
    JavaSourceAnalysis java = javaAnalyzer.analyze(cu);
    String[] lines = source.split("\n", -1);
    String fp = filePath == null ? "" : filePath;
    Map<String, MethodDeclaration> methodByFqId = buildMethodIndex(cu);

    List<Chunk> chunks = new ArrayList<>();
    collect(java.types(), methodByFqId, lines, fp, chunks);
    return chunks;
  }

  private void collect(
      List<TypeAnalysis> types,
      Map<String, MethodDeclaration> methodByFqId,
      String[] lines,
      String filePath,
      List<Chunk> out) {
    for (TypeAnalysis t : types) {
      controllerAnalyzer
          .analyze(t)
          .ifPresent(api -> emitEndpoints(api, methodByFqId, lines, filePath, out));
      collect(t.nestedTypes(), methodByFqId, lines, filePath, out);
    }
  }

  private void emitEndpoints(
      ControllerApiAnalysis api,
      Map<String, MethodDeclaration> methodByFqId,
      String[] lines,
      String filePath,
      List<Chunk> out) {
    for (EndpointAnalysis ep : api.endpoints()) {
      MethodDeclaration md = methodByFqId.get(ep.fqId());
      if (md == null) continue;
      int start = md.getBegin().map(p -> p.line).orElse(0);
      int end = md.getEnd().map(p -> p.line).orElse(0);

      String key = TYPE + ":" + api.typeFqn() + ":" + ep.httpMethod() + "#" + ep.path();
      Map<String, Object> payload = new LinkedHashMap<>();
      payload.put("type", TYPE);
      payload.put("file_path", filePath);
      payload.put("class_fq", api.typeFqn());
      payload.put("method", md.getNameAsString());
      payload.put("http_method", ep.httpMethod());
      payload.put("path", ep.path());
      payload.put("line_start", start);
      payload.put("line_end", end);
      out.add(new Chunk(key, slice(lines, start, end), payload));
    }
  }

  private static Map<String, MethodDeclaration> buildMethodIndex(CompilationUnit cu) {
    Map<String, MethodDeclaration> map = new HashMap<>();
    cu.findAll(MethodDeclaration.class)
        .forEach(
            md ->
                md.findAncestor(TypeDeclaration.class)
                    .flatMap(td -> td.getFullyQualifiedName())
                    .ifPresent(fqn -> map.put(fqn + "." + md.getNameAsString(), md)));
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
