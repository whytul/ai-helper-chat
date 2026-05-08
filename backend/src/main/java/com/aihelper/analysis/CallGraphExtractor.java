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
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.TypeDeclaration;
import com.github.javaparser.ast.expr.MethodCallExpr;
import com.github.javaparser.ast.expr.ObjectCreationExpr;
import com.github.javaparser.ast.stmt.ExplicitConstructorInvocationStmt;
import com.github.javaparser.resolution.declarations.ResolvedConstructorDeclaration;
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
 * pkg.Type.method} convention as {@link AnalysisDtos.MethodAnalysis#fqId()}; constructor callers
 * use {@code pkg.Type.<init>} (matches {@link JavaSourceAnalyzer}'s constructor fqId).
 *
 * <p>Edge kinds: {@code "method"} for {@link MethodCallExpr}, {@code "constructor"} for {@link
 * ObjectCreationExpr} and {@link ExplicitConstructorInvocationStmt} ({@code this()}/{@code
 * super()}).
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
    for (CallableDeclaration<?> caller : cu.findAll(CallableDeclaration.class)) {
      if (!(caller instanceof MethodDeclaration) && !(caller instanceof ConstructorDeclaration)) {
        continue;
      }
      String callerFqId = callerFqId(caller);
      for (MethodCallExpr mc : caller.findAll(MethodCallExpr.class)) {
        edges.add(toMethodEdge(callerFqId, mc));
      }
      for (ObjectCreationExpr oc : caller.findAll(ObjectCreationExpr.class)) {
        edges.add(toConstructorEdge(callerFqId, oc));
      }
      for (ExplicitConstructorInvocationStmt eci :
          caller.findAll(ExplicitConstructorInvocationStmt.class)) {
        edges.add(toExplicitConstructorEdge(callerFqId, eci));
      }
    }
    return new CallGraphAnalysis(null, edges);
  }

  private static CallEdge toMethodEdge(String callerFqId, MethodCallExpr mc) {
    try {
      ResolvedMethodDeclaration rmd = mc.resolve();
      String declaringType = rmd.declaringType().getQualifiedName();
      String calleeFqId = declaringType + "." + rmd.getName();
      return new CallEdge(callerFqId, calleeFqId, "method", true);
    } catch (RuntimeException e) {
      return new CallEdge(callerFqId, "?." + mc.getNameAsString(), "method", false);
    }
  }

  private static CallEdge toConstructorEdge(String callerFqId, ObjectCreationExpr oc) {
    try {
      ResolvedConstructorDeclaration rcd = oc.resolve();
      String declaringType = rcd.declaringType().getQualifiedName();
      return new CallEdge(callerFqId, declaringType + ".<init>", "constructor", true);
    } catch (RuntimeException e) {
      // We still know the textual type name from the source — use it as the hint.
      return new CallEdge(
          callerFqId, "?." + oc.getType().getNameAsString() + ".<init>", "constructor", false);
    }
  }

  private static CallEdge toExplicitConstructorEdge(
      String callerFqId, ExplicitConstructorInvocationStmt eci) {
    try {
      ResolvedConstructorDeclaration rcd = eci.resolve();
      String declaringType = rcd.declaringType().getQualifiedName();
      return new CallEdge(callerFqId, declaringType + ".<init>", "constructor", true);
    } catch (RuntimeException e) {
      String hint = eci.isThis() ? "this" : "super";
      return new CallEdge(callerFqId, "?." + hint + ".<init>", "constructor", false);
    }
  }

  private static String callerFqId(CallableDeclaration<?> caller) {
    String packageName =
        caller
            .findCompilationUnit()
            .flatMap(cu -> cu.getPackageDeclaration())
            .map(p -> p.getNameAsString())
            .orElse("");
    Deque<String> typeChain = new ArrayDeque<>();
    Node n = caller.getParentNode().orElse(null);
    while (n != null) {
      if (n instanceof TypeDeclaration<?> td) {
        typeChain.push(td.getNameAsString());
      }
      n = n.getParentNode().orElse(null);
    }
    String typePath = String.join(".", typeChain);
    String typeFqn = packageName.isEmpty() ? typePath : packageName + "." + typePath;
    String name = caller instanceof ConstructorDeclaration ? "<init>" : caller.getNameAsString();
    return typeFqn + "." + name;
  }
}
