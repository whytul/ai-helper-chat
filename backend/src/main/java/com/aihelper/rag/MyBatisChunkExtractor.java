package com.aihelper.rag;

import com.aihelper.analysis.AnalysisDtos.MapperStatement;
import com.aihelper.analysis.AnalysisDtos.MyBatisMapperAnalysis;
import com.aihelper.analysis.JavaParserService;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * MyBatis {@code <select|insert|update|delete>} 청크 추출 (W6-1C-2).
 *
 * <p>자연 키: {@code mybatis_stmt:{namespace}.{stmt_id}} ({@link MapperStatement#fqId()} 와 동일 패턴).
 *
 * <p>본문(text): 평탄화된 SQL 본문 ({@code <if>}/{@code <include>} 인라인 처리된 상태). line 정보는 DOM 에서 추적 안 함 —
 * payload 에 미박음 (W6-1C-2 시점 제약).
 *
 * <p>payload: type / file_path / namespace / stmt_id / stmt_type / parameter_type / result_type /
 * tables / sql_confidence.
 */
public class MyBatisChunkExtractor {

  private static final String TYPE = "mybatis_stmt";

  private final JavaParserService javaParser;

  public MyBatisChunkExtractor(JavaParserService javaParser) {
    this.javaParser = javaParser;
  }

  /** 단일 mapper xml → 청크 list. */
  public List<Chunk> extract(String xmlSource, String javaSource, String filePath) {
    MyBatisMapperAnalysis analysis = javaParser.analyzeMyBatisMapper(xmlSource, javaSource);
    return chunksOf(analysis, filePath == null ? "" : filePath);
  }

  /**
   * 다중 mapper (bundle) → 청크 list. bundle 은 호출 측이 파일 경로 ↔ xml 매핑을 들고 있지 않은 흐름이라 file_path 는 빈 문자열 박힘
   * (W6-1C-2). 정확한 path 추적은 다중 파일 입력 도입 시점(W6-1D/Phase 4)에 재검토.
   */
  public List<Chunk> extractBundle(List<String> xmlSources, String javaSource) {
    List<MyBatisMapperAnalysis> all = javaParser.analyzeMyBatisBundle(xmlSources, javaSource);
    List<Chunk> chunks = new ArrayList<>();
    for (MyBatisMapperAnalysis a : all) chunks.addAll(chunksOf(a, ""));
    return chunks;
  }

  private static List<Chunk> chunksOf(MyBatisMapperAnalysis analysis, String filePath) {
    List<Chunk> chunks = new ArrayList<>();
    for (MapperStatement stmt : analysis.statements()) {
      String key = TYPE + ":" + analysis.namespace() + "." + stmt.id();
      Map<String, Object> payload = new LinkedHashMap<>();
      payload.put("type", TYPE);
      payload.put("file_path", filePath);
      payload.put("namespace", analysis.namespace());
      payload.put("stmt_id", stmt.id());
      payload.put("stmt_type", stmt.sqlType());
      if (stmt.parameterType() != null) payload.put("parameter_type", stmt.parameterType());
      if (stmt.resultType() != null) payload.put("result_type", stmt.resultType());
      if (stmt.sqlAnalysis() != null) {
        if (stmt.sqlAnalysis().tables() != null) {
          payload.put("tables", stmt.sqlAnalysis().tables());
        }
        payload.put("sql_confidence", stmt.sqlAnalysis().confidence());
      }
      chunks.add(new Chunk(key, stmt.sql(), payload));
    }
    return chunks;
  }
}
