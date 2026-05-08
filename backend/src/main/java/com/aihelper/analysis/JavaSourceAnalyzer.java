package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.AnnotationAnalysis;
import com.aihelper.analysis.AnalysisDtos.FieldAnalysis;
import com.aihelper.analysis.AnalysisDtos.JavaSourceAnalysis;
import com.aihelper.analysis.AnalysisDtos.MethodAnalysis;
import com.aihelper.analysis.AnalysisDtos.ParameterAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.body.AnnotationDeclaration;
import com.github.javaparser.ast.body.BodyDeclaration;
import com.github.javaparser.ast.body.ClassOrInterfaceDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.EnumDeclaration;
import com.github.javaparser.ast.body.FieldDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.Parameter;
import com.github.javaparser.ast.body.RecordDeclaration;
import com.github.javaparser.ast.body.TypeDeclaration;
import com.github.javaparser.ast.body.VariableDeclarator;
import com.github.javaparser.ast.expr.AnnotationExpr;
import com.github.javaparser.ast.expr.Expression;
import com.github.javaparser.ast.expr.NormalAnnotationExpr;
import com.github.javaparser.ast.expr.SingleMemberAnnotationExpr;
import com.github.javaparser.ast.expr.StringLiteralExpr;
import com.github.javaparser.ast.nodeTypes.NodeWithAnnotations;
import com.github.javaparser.ast.nodeTypes.NodeWithModifiers;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Maps a parsed JavaParser CompilationUnit into our AnalysisDtos record tree. Constructors are
 * emitted as {@link AnalysisDtos.MethodAnalysis} entries with {@code name="<init>"} and {@code
 * returnType=} the declaring type's simple name (matches JVM convention; same fqId pattern as
 * instance methods so call-graph edges target {@code pkg.Type.<init>}).
 */
public class JavaSourceAnalyzer {

  public JavaSourceAnalysis analyze(CompilationUnit cu) {
    String packageName = cu.getPackageDeclaration().map(p -> p.getNameAsString()).orElse("");
    List<String> imports = cu.getImports().stream().map(i -> i.getNameAsString()).toList();
    List<TypeAnalysis> types = new ArrayList<>();
    for (TypeDeclaration<?> td : cu.getTypes()) {
      types.add(toTypeAnalysis(td, packageName));
    }
    return new JavaSourceAnalysis(packageName, imports, types);
  }

  private TypeAnalysis toTypeAnalysis(TypeDeclaration<?> td, String parentPath) {
    String name = td.getNameAsString();
    String fqn = parentPath.isEmpty() ? name : parentPath + "." + name;

    String kind = kindOf(td);
    List<String> modifiers = modifiersOf(td);
    List<AnnotationAnalysis> annotations = annotationsOf(td);

    List<FieldAnalysis> fields = new ArrayList<>();
    List<MethodAnalysis> methods = new ArrayList<>();
    List<TypeAnalysis> nested = new ArrayList<>();

    if (td instanceof RecordDeclaration rd) {
      for (Parameter p : rd.getParameters()) {
        fields.add(
            new FieldAnalysis(
                p.getNameAsString(), p.getTypeAsString(), List.of(), annotationsOf(p)));
      }
    }

    for (BodyDeclaration<?> member : td.getMembers()) {
      if (member instanceof FieldDeclaration fd) {
        for (VariableDeclarator v : fd.getVariables()) {
          fields.add(
              new FieldAnalysis(
                  v.getNameAsString(), v.getTypeAsString(), modifiersOf(fd), annotationsOf(fd)));
        }
      } else if (member instanceof ConstructorDeclaration cd) {
        methods.add(
            new MethodAnalysis(
                "<init>",
                name,
                cd.getParameters().stream()
                    .map(
                        p ->
                            new ParameterAnalysis(
                                p.getNameAsString(), p.getTypeAsString(), annotationsOf(p)))
                    .toList(),
                modifiersOf(cd),
                annotationsOf(cd),
                fqn + ".<init>"));
      } else if (member instanceof MethodDeclaration md) {
        methods.add(
            new MethodAnalysis(
                md.getNameAsString(),
                md.getTypeAsString(),
                md.getParameters().stream()
                    .map(
                        p ->
                            new ParameterAnalysis(
                                p.getNameAsString(), p.getTypeAsString(), annotationsOf(p)))
                    .toList(),
                modifiersOf(md),
                annotationsOf(md),
                fqn + "." + md.getNameAsString()));
      } else if (member instanceof TypeDeclaration<?> nestedTd) {
        nested.add(toTypeAnalysis(nestedTd, fqn));
      }
    }

    return new TypeAnalysis(name, fqn, kind, modifiers, annotations, fields, methods, nested);
  }

  private static String kindOf(TypeDeclaration<?> td) {
    if (td instanceof ClassOrInterfaceDeclaration coid) {
      return coid.isInterface() ? "INTERFACE" : "CLASS";
    }
    if (td instanceof EnumDeclaration) return "ENUM";
    if (td instanceof RecordDeclaration) return "RECORD";
    if (td instanceof AnnotationDeclaration) return "ANNOTATION";
    return "UNKNOWN";
  }

  private static List<String> modifiersOf(NodeWithModifiers<?> node) {
    return node.getModifiers().stream().map(m -> m.getKeyword().asString()).toList();
  }

  private static List<AnnotationAnalysis> annotationsOf(NodeWithAnnotations<?> node) {
    return node.getAnnotations().stream().map(JavaSourceAnalyzer::toAnnotation).toList();
  }

  private static AnnotationAnalysis toAnnotation(AnnotationExpr expr) {
    String name = expr.getNameAsString();
    Map<String, String> args = new LinkedHashMap<>();
    if (expr instanceof SingleMemberAnnotationExpr single) {
      args.put("value", exprToString(single.getMemberValue()));
    } else if (expr instanceof NormalAnnotationExpr normal) {
      normal.getPairs().forEach(p -> args.put(p.getNameAsString(), exprToString(p.getValue())));
    }
    return new AnnotationAnalysis(name, args);
  }

  private static String exprToString(Expression expr) {
    if (expr instanceof StringLiteralExpr s) return s.getValue();
    return expr.toString();
  }
}
