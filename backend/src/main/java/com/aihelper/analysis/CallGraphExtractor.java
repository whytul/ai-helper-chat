package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.CallEdge;
import com.aihelper.analysis.AnalysisDtos.CallGraphAnalysis;
import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseProblemException;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.TypeDeclaration;
import com.github.javaparser.ast.expr.MethodCallExpr;
import com.github.javaparser.resolution.declarations.ResolvedMethodDeclaration;
import com.github.javaparser.symbolsolver.JavaSymbolSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.CombinedTypeSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.ReflectionTypeSolver;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

/**
 * Extracts caller→callee edges from a single Java source unit. Uses JavaSymbol-solver with a {@link
 * ReflectionTypeSolver} so JDK types and same-file references resolve; references to external
 * dependencies (no classpath available in single-file mode) are emitted as {@code resolved=false}
 * with a best-effort textual hint as {@code calleeFqId}. Caller fqId follows the same {@code
 * pkg.Type.method} convention as {@link AnalysisDtos.MethodAnalysis#fqId()}.
 *
 * <p>Constructor invocations are intentionally excluded — see W3/W4 boundary.
 */
public class CallGraphExtractor {

  private final JavaParser parser;

  public CallGraphExtractor() {
    CombinedTypeSolver typeSolver = new CombinedTypeSolver(new ReflectionTypeSolver());
    JavaSymbolSolver symbolSolver = new JavaSymbolSolver(typeSolver);
    ParserConfiguration cfg =
        new ParserConfiguration()
            .setLanguageLevel(LanguageLevel.JAVA_21)
            .setSymbolResolver(symbolSolver);
    this.parser = new JavaParser(cfg);
  }

  public CallGraphAnalysis extract(String source) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    CompilationUnit cu = result.getResult().get();
    List<CallEdge> edges = new ArrayList<>();
    for (MethodDeclaration md : cu.findAll(MethodDeclaration.class)) {
      String callerFqId = callerFqId(md);
      for (MethodCallExpr mc : md.findAll(MethodCallExpr.class)) {
        edges.add(toEdge(callerFqId, mc));
      }
    }
    return new CallGraphAnalysis(edges);
  }

  private static CallEdge toEdge(String callerFqId, MethodCallExpr mc) {
    try {
      ResolvedMethodDeclaration rmd = mc.resolve();
      String declaringType = rmd.declaringType().getQualifiedName();
      String calleeFqId = declaringType + "." + rmd.getName();
      return new CallEdge(callerFqId, calleeFqId, "method", true);
    } catch (RuntimeException e) {
      // UnsolvedSymbolException / UnsupportedOperationException / etc. when symbol-solver
      // can't resolve (external dep, missing classpath). Fall back to textual hint.
      return new CallEdge(callerFqId, "?." + mc.getNameAsString(), "method", false);
    }
  }

  private static String callerFqId(MethodDeclaration md) {
    String packageName =
        md.findCompilationUnit()
            .flatMap(cu -> cu.getPackageDeclaration())
            .map(p -> p.getNameAsString())
            .orElse("");
    Deque<String> typeChain = new ArrayDeque<>();
    Node n = md.getParentNode().orElse(null);
    while (n != null) {
      if (n instanceof TypeDeclaration<?> td) {
        typeChain.push(td.getNameAsString());
      }
      n = n.getParentNode().orElse(null);
    }
    String typePath = String.join(".", typeChain);
    String typeFqn = packageName.isEmpty() ? typePath : packageName + "." + typePath;
    return typeFqn + "." + md.getNameAsString();
  }
}
