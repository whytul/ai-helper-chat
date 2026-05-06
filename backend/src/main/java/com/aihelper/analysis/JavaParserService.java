package com.aihelper.analysis;

import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseProblemException;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import org.springframework.stereotype.Service;

@Service
public class JavaParserService {

  private final JavaParser parser;
  private final JavaSourceAnalyzer analyzer = new JavaSourceAnalyzer();

  public JavaParserService() {
    this.parser = new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21));
  }

  public AnalysisDtos.JavaSourceAnalysis analyze(String source) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    return analyzer.analyze(result.getResult().get());
  }
}
