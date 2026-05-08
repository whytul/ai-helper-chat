package com.aihelper.analysis;

import com.aihelper.context.ApiRequestContextFilter;
import com.aihelper.persistence.CallGraphPersistenceService;
import java.util.List;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/analyze")
public class AnalysisController {

  private final JavaParserService service;
  private final CallGraphPersistenceService callGraphPersistence;

  public AnalysisController(
      JavaParserService service, CallGraphPersistenceService callGraphPersistence) {
    this.service = service;
    this.callGraphPersistence = callGraphPersistence;
  }

  @PostMapping(value = "/file", consumes = MediaType.APPLICATION_JSON_VALUE)
  public AnalysisDtos.JavaSourceAnalysis analyze(@RequestBody AnalyzeRequest req) {
    return service.analyze(req.source());
  }

  @PostMapping(value = "/controllers", consumes = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.ControllerApiAnalysis> analyzeControllers(
      @RequestBody AnalyzeRequest req) {
    return service.analyzeControllers(req.source());
  }

  @PostMapping(value = "/mybatis", consumes = MediaType.APPLICATION_JSON_VALUE)
  public AnalysisDtos.MyBatisMapperAnalysis analyzeMyBatis(@RequestBody MyBatisRequest req) {
    return service.analyzeMyBatisMapper(req.xmlSource(), req.javaSource());
  }

  @PostMapping(value = "/mybatis-bundle", consumes = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.MyBatisMapperAnalysis> analyzeMyBatisBundle(
      @RequestBody MyBatisBundleRequest req) {
    return service.analyzeMyBatisBundle(req.xmlSources(), req.javaSource());
  }

  @PostMapping(value = "/entities", consumes = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.EntityAnalysis> analyzeEntities(@RequestBody AnalyzeRequest req) {
    return service.analyzeEntities(req.source());
  }

  @PostMapping(value = "/call-graph", consumes = MediaType.APPLICATION_JSON_VALUE)
  public AnalysisDtos.CallGraphAnalysis analyzeCallGraph(@RequestBody AnalyzeRequest req) {
    AnalysisDtos.CallGraphAnalysis extracted = service.analyzeCallGraph(req.source());
    String createdBy = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
    Long runId = callGraphPersistence.save(createdBy, extracted.edges());
    return new AnalysisDtos.CallGraphAnalysis(runId, extracted.edges());
  }

  @GetMapping(value = "/runs/{runId}/edges", produces = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.CallEdgeView> edgesByRun(@PathVariable Long runId) {
    return callGraphPersistence.findByRun(runId);
  }

  @GetMapping(value = "/callers/{calleeFqId}", produces = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.CallEdgeView> callersOf(@PathVariable String calleeFqId) {
    return callGraphPersistence.findCallers(calleeFqId);
  }

  @GetMapping(value = "/callees/{callerFqId}", produces = MediaType.APPLICATION_JSON_VALUE)
  public List<AnalysisDtos.CallEdgeView> calleesOf(@PathVariable String callerFqId) {
    return callGraphPersistence.findCallees(callerFqId);
  }

  public record AnalyzeRequest(String source) {}

  public record MyBatisRequest(String xmlSource, String javaSource) {}

  public record MyBatisBundleRequest(List<String> xmlSources, String javaSource) {}
}
