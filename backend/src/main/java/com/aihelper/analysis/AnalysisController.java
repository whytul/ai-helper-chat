package com.aihelper.analysis;

import com.aihelper.context.ApiRequestContextFilter;
import com.aihelper.persistence.CallGraphPersistenceService;
import com.aihelper.rag.JavaRagIndexer;
import java.util.List;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 코드 분석 진입점. POST 들은 단일 source/mapper 입력 → 분석 결과 반환. call-graph 는 추가로 결과를 영속화하고 GET 으로 조회 가능 (W4).
 * 분석 결과 영속화가 본격화되는 다른 endpoint 들은 Phase 4 시점에 합류.
 */
@RestController
@RequestMapping("/api/analyze")
public class AnalysisController {

  private final JavaParserService service;
  private final CallGraphPersistenceService callGraphPersistence;
  private final JavaRagIndexer javaRagIndexer;

  public AnalysisController(
      JavaParserService service,
      CallGraphPersistenceService callGraphPersistence,
      JavaRagIndexer javaRagIndexer) {
    this.service = service;
    this.callGraphPersistence = callGraphPersistence;
    this.javaRagIndexer = javaRagIndexer;
  }

  /**
   * Java 소스 1개 → 클래스/메서드/어노테이션 트리 (JavaSourceAnalyzer). {@code index=true} 시 추가로 청크화 → ai-service
   * /api/index 호출 (best-effort, 실패해도 분석 응답은 그대로). {@code filePath} 는 payload 메타로만 박힘 (자연 키엔 미포함 —
   * fqn 기반 멱등).
   */
  @PostMapping(value = "/file", consumes = MediaType.APPLICATION_JSON_VALUE)
  public AnalysisDtos.JavaSourceAnalysis analyze(
      @RequestBody AnalyzeRequest req,
      @RequestParam(defaultValue = "false") boolean index,
      @RequestParam(required = false) String filePath) {
    AnalysisDtos.JavaSourceAnalysis result = service.analyze(req.source());
    if (index) {
      javaRagIndexer.index(req.source(), filePath);
    }
    return result;
  }

  /** Java 소스 1개에서 {@code @RestController} 들의 endpoint 목록 추출. */
  @PostMapping(value = "/controllers", consumes = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.ControllerApiAnalysis> analyzeControllers(
      @RequestBody AnalyzeRequest req) {
    return service.analyzeControllers(req.source());
  }

  /** 단일 mapper.xml + (옵션) Java {@code @Mapper} 인터페이스 매칭. */
  @PostMapping(value = "/mybatis", consumes = MediaType.APPLICATION_JSON_VALUE)
  public AnalysisDtos.MyBatisMapperAnalysis analyzeMyBatis(@RequestBody MyBatisRequest req) {
    return service.analyzeMyBatisMapper(req.xmlSource(), req.javaSource());
  }

  /** 다중 mapper.xml — cross-mapper {@code <include refid="ns.id"/>} 인라인까지 처리. */
  @PostMapping(value = "/mybatis-bundle", consumes = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.MyBatisMapperAnalysis> analyzeMyBatisBundle(
      @RequestBody MyBatisBundleRequest req) {
    return service.analyzeMyBatisBundle(req.xmlSources(), req.javaSource());
  }

  /** Java 소스 1개에서 {@code @Entity} JPA 엔티티 + 관계 추출. */
  @PostMapping(value = "/entities", consumes = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.EntityAnalysis> analyzeEntities(@RequestBody AnalyzeRequest req) {
    return service.analyzeEntities(req.source());
  }

  /**
   * 호출 그래프 추출 + 영속화. created_by 는 MDC userId (X-User-Id 헤더, 없으면 dev fallback). 응답은 runId + edges —
   * runId 로 이후 조회 가능.
   */
  @PostMapping(value = "/call-graph", consumes = MediaType.APPLICATION_JSON_VALUE)
  public AnalysisDtos.CallGraphAnalysis analyzeCallGraph(@RequestBody AnalyzeRequest req) {
    AnalysisDtos.CallGraphAnalysis extracted = service.analyzeCallGraph(req.source());
    String createdBy = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
    Long runId = callGraphPersistence.save(createdBy, extracted.edges());
    return new AnalysisDtos.CallGraphAnalysis(runId, extracted.edges());
  }

  /** 한 분석 run 의 모든 edges. */
  @GetMapping(value = "/runs/{runId}/edges", produces = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.CallEdgeView> edgesByRun(@PathVariable Long runId) {
    return callGraphPersistence.findByRun(runId);
  }

  /** "이 메서드/생성자를 호출하는 측" 검색. resolved=false hint(`?.X.<init>`)도 포함. */
  @GetMapping(value = "/callers/{calleeFqId}", produces = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.CallEdgeView> callersOf(@PathVariable String calleeFqId) {
    return callGraphPersistence.findCallers(calleeFqId);
  }

  /** "이 메서드/생성자가 호출하는 대상" 검색. */
  @GetMapping(value = "/callees/{callerFqId}", produces = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.CallEdgeView> calleesOf(@PathVariable String callerFqId) {
    return callGraphPersistence.findCallees(callerFqId);
  }

  public record AnalyzeRequest(String source) {}

  public record MyBatisRequest(String xmlSource, String javaSource) {}

  public record MyBatisBundleRequest(List<String> xmlSources, String javaSource) {}
}
