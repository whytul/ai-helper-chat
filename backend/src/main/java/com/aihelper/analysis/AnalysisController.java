package com.aihelper.analysis;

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

  public record AnalyzeRequest(String source) {}
}
