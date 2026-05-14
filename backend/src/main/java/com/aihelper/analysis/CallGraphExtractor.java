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
import com.github.javaparser.symbolsolver.resolution.typesolvers.JavaParserTypeSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.ReflectionTypeSolver;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.List;
import java.util.stream.Stream;

/**
 * Extracts caller→callee edges from a set of Java source units. Multi-file resolve: each source 의
 * primary type name 으로 임시 디렉토리에 package 경로 + {@code Type.java} 로 write 후 {@link
 * JavaParserTypeSolver} 를 typeSolver 에 합쳐 cross-file symbol resolve 가능.
 *
 * <p>Caller fqId 는 {@code pkg.Type.method} (생성자: {@code pkg.Type.<init>}). 외부 dependency (Spring
 * Data 등) 는 resolve 실패 → {@code resolved=false} + 텍스트 hint ({@code ?.name}).
 *
 * <p>Edge kinds: {@code "method"} (메서드 호출), {@code "constructor"} ({@code new} / {@code this()} /
 * {@code super()}).
 *
 * <p>임시 디렉토리는 분석 종료 시 (성공/실패 무관) 재귀 삭제. parser/typeSolver instance 는 request-scoped — 매 호출마다 새로 만들어
 * 동시 호출 안전.
 */
public class CallGraphExtractor {

  /**
   * 단일 source 호환 — 내부적으로 size 1 list 로 위임. test/단순 입력 편의용. multi-file resolve 가 필요하면 {@link
   * #extract(List)} 직접 호출.
   */
  public CallGraphAnalysis extract(String source) {
    return extract(List.of(source));
  }

  public CallGraphAnalysis extract(List<String> sources) {
    if (sources == null || sources.isEmpty()) {
      return new CallGraphAnalysis(null, List.of());
    }
    Path tempDir;
    try {
      tempDir = Files.createTempDirectory("callgraph-");
    } catch (IOException e) {
      throw new UncheckedIOException(e);
    }
    try {
      writeSourcesToTempDir(sources, tempDir);
      JavaParser parser = newParserWithSourceSet(tempDir);
      List<CallEdge> edges = new ArrayList<>();
      for (String source : sources) {
        CompilationUnit cu = parseOrThrow(parser, source);
        collectEdges(cu, edges);
      }
      return new CallGraphAnalysis(null, edges);
    } finally {
      deleteRecursively(tempDir);
    }
  }

  /**
   * 각 source 의 primary type name 으로 임시 디렉토리에 package 경로 + {@code Type.java} 로 write. {@link
   * JavaParserTypeSolver} 가 디렉토리 기반 lookup 이므로 파일명 = 클래스명 일관성 필수. primary type 추출은 {@link
   * CompilationUnit#getPrimaryType()} 사용 — regex 회피.
   */
  private static void writeSourcesToTempDir(List<String> sources, Path tempDir) {
    JavaParser bootstrap =
        new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21));
    for (String source : sources) {
      CompilationUnit cu = parseOrThrow(bootstrap, source);
      String pkg = cu.getPackageDeclaration().map(p -> p.getNameAsString()).orElse("");
      // primary type (public top-level) 우선, 없으면 첫 top-level type fallback —
      // JavaParserTypeSolver 가 lookup 하는 파일명 결정용. 같은 CU 안의 secondary types 는
      // symbol-solver 가 CU 자체에서 resolve 하므로 별 파일로 쪼갤 필요 없음.
      String typeName =
          cu.getPrimaryType()
              .map(TypeDeclaration::getNameAsString)
              .orElseGet(
                  () -> {
                    if (cu.getTypes().isEmpty()) {
                      throw new IllegalArgumentException(
                          "Source missing top-level type declaration");
                    }
                    return cu.getTypes().get(0).getNameAsString();
                  });
      Path pkgDir = pkg.isEmpty() ? tempDir : tempDir.resolve(pkg.replace('.', '/'));
      try {
        Files.createDirectories(pkgDir);
        Path javaFile = pkgDir.resolve(typeName + ".java");
        if (Files.exists(javaFile)) {
          throw new IllegalArgumentException("Duplicate type in sources: " + pkg + "." + typeName);
        }
        Files.writeString(javaFile, source);
      } catch (IOException e) {
        throw new UncheckedIOException(e);
      }
    }
  }

  private static JavaParser newParserWithSourceSet(Path sourceRoot) {
    CombinedTypeSolver typeSolver =
        new CombinedTypeSolver(
            new ReflectionTypeSolver(), new JavaParserTypeSolver(sourceRoot.toFile()));
    JavaSymbolSolver symbolSolver = new JavaSymbolSolver(typeSolver);
    ParserConfiguration cfg =
        new ParserConfiguration()
            .setLanguageLevel(LanguageLevel.JAVA_21)
            .setSymbolResolver(symbolSolver);
    return new JavaParser(cfg);
  }

  private static CompilationUnit parseOrThrow(JavaParser parser, String source) {
    ParseResult<CompilationUnit> result = parser.parse(source);
    if (!result.isSuccessful() || result.getResult().isEmpty()) {
      throw new ParseProblemException(result.getProblems());
    }
    return result.getResult().get();
  }

  private static void collectEdges(CompilationUnit cu, List<CallEdge> out) {
    for (CallableDeclaration<?> caller : cu.findAll(CallableDeclaration.class)) {
      if (!(caller instanceof MethodDeclaration) && !(caller instanceof ConstructorDeclaration)) {
        continue;
      }
      String callerFqId = callerFqId(caller);
      for (MethodCallExpr mc : caller.findAll(MethodCallExpr.class)) {
        out.add(toMethodEdge(callerFqId, mc));
      }
      for (ObjectCreationExpr oc : caller.findAll(ObjectCreationExpr.class)) {
        out.add(toConstructorEdge(callerFqId, oc));
      }
      for (ExplicitConstructorInvocationStmt eci :
          caller.findAll(ExplicitConstructorInvocationStmt.class)) {
        out.add(toExplicitConstructorEdge(callerFqId, eci));
      }
    }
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

  /**
   * {@link Files#walk(Path, java.nio.file.LinkOption...)} 의 stream 을 reverseOrder 로 정렬해 leaf 부터 삭제.
   */
  private static void deleteRecursively(Path dir) {
    if (!Files.exists(dir)) {
      return;
    }
    try (Stream<Path> walk = Files.walk(dir)) {
      walk.sorted(Comparator.reverseOrder())
          .forEach(
              p -> {
                try {
                  Files.delete(p);
                } catch (IOException ignored) {
                  // best-effort cleanup
                }
              });
    } catch (IOException ignored) {
      // best-effort cleanup
    }
  }
}
