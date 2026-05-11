package com.aihelper.rag;

import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseProblemException;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.body.BodyDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.Parameter;
import com.github.javaparser.ast.body.TypeDeclaration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Java 소스 → class / method 청크 추출 (W6-1C).
 *
 * <p>자연 키 형식 (uuid5 멱등 보장):
 *
 * <ul>
 *   <li>{@code java_class:{fqn}}
 *   <li>{@code java_method:{fqn}.{methodName}({paramType,paramType,...})} ← 시그니처로 오버로드 구별
 * </ul>
 *
 * <p>본문 텍스트는 원본 source 의 line range 슬라이스 — JavaParser AST {@code toString()} 의 포맷 변형 회피.
 *
 * <p>payload: {@code type / file_path / class_fq / method(메서드만) / line_start / line_end}. file_path
 * 는 호출 측이 보낸 값 그대로(없으면 빈 문자열).
 */
public class JavaSourceChunkExtractor {

  private static final String TYPE_CLASS = "java_class";
  private static final String TYPE_METHOD = "java_method";

  private final JavaParser parser =
      new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21));

  public List<Chunk> extract(String source, String filePath) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    CompilationUnit cu = result.getResult().get();
    String packageName = cu.getPackageDeclaration().map(p -> p.getNameAsString()).orElse("");
    String[] lines = source.split("\n", -1);
    String fp = filePath == null ? "" : filePath;

    List<Chunk> chunks = new ArrayList<>();
    for (TypeDeclaration<?> td : cu.getTypes()) {
      collectType(td, packageName, fp, lines, chunks);
    }
    return chunks;
  }

  private void collectType(
      TypeDeclaration<?> td, String parentPath, String filePath, String[] lines, List<Chunk> out) {
    String name = td.getNameAsString();
    String fqn = parentPath.isEmpty() ? name : parentPath + "." + name;
    int startLine = td.getBegin().map(p -> p.line).orElse(0);
    int endLine = td.getEnd().map(p -> p.line).orElse(0);

    // class 청크 — 자연 키 = type:fqn (line 포함 안 함 → 코드 위치 이동에 멱등).
    Map<String, Object> classPayload = basePayload(TYPE_CLASS, filePath, fqn);
    classPayload.put("line_start", startLine);
    classPayload.put("line_end", endLine);
    out.add(new Chunk(TYPE_CLASS + ":" + fqn, slice(lines, startLine, endLine), classPayload));

    // method / constructor 청크.
    for (BodyDeclaration<?> member : td.getMembers()) {
      String methodName;
      List<Parameter> params;
      int mStart;
      int mEnd;
      if (member instanceof ConstructorDeclaration cd) {
        methodName = "<init>";
        params = cd.getParameters();
        mStart = cd.getBegin().map(p -> p.line).orElse(0);
        mEnd = cd.getEnd().map(p -> p.line).orElse(0);
      } else if (member instanceof MethodDeclaration md) {
        methodName = md.getNameAsString();
        params = md.getParameters();
        mStart = md.getBegin().map(p -> p.line).orElse(0);
        mEnd = md.getEnd().map(p -> p.line).orElse(0);
      } else {
        continue;
      }
      String sig = signatureOf(params);
      String naturalKey = TYPE_METHOD + ":" + fqn + "." + methodName + "(" + sig + ")";

      Map<String, Object> mPayload = basePayload(TYPE_METHOD, filePath, fqn);
      mPayload.put("method", methodName);
      mPayload.put("line_start", mStart);
      mPayload.put("line_end", mEnd);
      out.add(new Chunk(naturalKey, slice(lines, mStart, mEnd), mPayload));
    }

    // 중첩 type 재귀.
    for (BodyDeclaration<?> member : td.getMembers()) {
      if (member instanceof TypeDeclaration<?> nested) {
        collectType(nested, fqn, filePath, lines, out);
      }
    }
  }

  private static Map<String, Object> basePayload(String type, String filePath, String fqn) {
    Map<String, Object> p = new LinkedHashMap<>();
    p.put("type", type);
    p.put("file_path", filePath);
    p.put("class_fq", fqn);
    return p;
  }

  private static String signatureOf(List<Parameter> params) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < params.size(); i++) {
      if (i > 0) sb.append(",");
      sb.append(params.get(i).getTypeAsString());
    }
    return sb.toString();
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
