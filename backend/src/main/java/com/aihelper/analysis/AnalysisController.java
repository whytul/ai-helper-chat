package com.aihelper.analysis;

import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/analyze")
public class AnalysisController {

  private final JavaParserService service;

  public AnalysisController(JavaParserService service) {
    this.service = service;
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
    return service.analyzeCallGraph(req.source());
  }

  public record AnalyzeRequest(String source) {}

  public record MyBatisRequest(String xmlSource, String javaSource) {}

  public record MyBatisBundleRequest(List<String> xmlSources, String javaSource) {}
}
