package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.CallGraphAnalysis;
import com.aihelper.analysis.AnalysisDtos.ControllerApiAnalysis;
import com.aihelper.analysis.AnalysisDtos.EntityAnalysis;
import com.aihelper.analysis.AnalysisDtos.JavaSourceAnalysis;
import com.aihelper.analysis.AnalysisDtos.MyBatisMapperAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseProblemException;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import java.util.ArrayList;
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

@Service
public class JavaParserService {

  private final JavaParser parser;
  private final JavaSourceAnalyzer analyzer = new JavaSourceAnalyzer();
  private final ControllerApiAnalyzer controllerAnalyzer = new ControllerApiAnalyzer();
  private final MyBatisMapperAnalyzer mybatisAnalyzer;
  private final JpaEntityAnalyzer entityAnalyzer = new JpaEntityAnalyzer();
  private final CallGraphExtractor callGraphExtractor = new CallGraphExtractor();

  /** Convenience constructor for tests — wires a coordinator with no LLM fallback (static-only). */
  public JavaParserService() {
    this(new SqlAnalysisCoordinator(new SqlAnalyzer(), ctx -> null));
  }

  @Autowired
  public JavaParserService(SqlAnalysisCoordinator sqlCoordinator) {
    this.parser = new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21));
    this.mybatisAnalyzer = new MyBatisMapperAnalyzer(sqlCoordinator);
  }

  public JavaSourceAnalysis analyze(String source) {
    return analyzer.analyze(compilationUnit(source));
  }

  public List<ControllerApiAnalysis> analyzeControllers(String source) {
    JavaSourceAnalysis sourceAnalysis = analyze(source);
    List<ControllerApiAnalysis> result = new ArrayList<>();
    collectControllers(sourceAnalysis.types(), result);
    return result;
  }

  public MyBatisMapperAnalysis analyzeMyBatisMapper(String xmlSource, String javaSource) {
    JavaSourceAnalysis java =
        (javaSource == null || javaSource.isBlank()) ? null : analyze(javaSource);
    return mybatisAnalyzer.analyze(xmlSource, java);
  }

  public List<MyBatisMapperAnalysis> analyzeMyBatisBundle(
      List<String> xmlSources, String javaSource) {
    JavaSourceAnalysis java =
        (javaSource == null || javaSource.isBlank()) ? null : analyze(javaSource);
    return mybatisAnalyzer.analyzeAll(xmlSources, java);
  }

  public CallGraphAnalysis analyzeCallGraph(List<String> sources) {
    return callGraphExtractor.extract(sources);
  }

  public List<EntityAnalysis> analyzeEntities(String source) {
    JavaSourceAnalysis sourceAnalysis = analyze(source);
    List<EntityAnalysis> result = new ArrayList<>();
    collectEntities(sourceAnalysis.types(), result);
    return result;
  }

  private void collectEntities(List<TypeAnalysis> types, List<EntityAnalysis> out) {
    for (TypeAnalysis t : types) {
      entityAnalyzer.analyze(t).ifPresent(out::add);
      collectEntities(t.nestedTypes(), out);
    }
  }

  private void collectControllers(List<TypeAnalysis> types, List<ControllerApiAnalysis> out) {
    for (TypeAnalysis t : types) {
      controllerAnalyzer.analyze(t).ifPresent(out::add);
      collectControllers(t.nestedTypes(), out);
    }
  }

  private CompilationUnit compilationUnit(String source) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    return result.getResult().get();
  }
}
