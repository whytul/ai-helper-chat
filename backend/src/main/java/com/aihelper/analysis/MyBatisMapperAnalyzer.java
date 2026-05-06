package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.JavaMethodMatch;
import com.aihelper.analysis.AnalysisDtos.JavaSourceAnalysis;
import com.aihelper.analysis.AnalysisDtos.MapperStatement;
import com.aihelper.analysis.AnalysisDtos.MethodAnalysis;
import com.aihelper.analysis.AnalysisDtos.MyBatisMapperAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

/**
 * Parses a MyBatis mapper XML and (optionally) matches statements to a Java {@code @Mapper}
 * interface analysis. Match key is {@code namespace + "." + statement-id} ↔ Java method fqId.
 */
public class MyBatisMapperAnalyzer {

  private static final List<String> STATEMENT_TAGS =
      List.of("select", "insert", "update", "delete");

  private final SqlAnalyzer sqlAnalyzer = new SqlAnalyzer();

  public MyBatisMapperAnalysis analyze(String xmlSource, JavaSourceAnalysis javaAnalysis) {
    Document doc = parse(xmlSource);
    Element root = doc.getDocumentElement();
    if (root == null || !"mapper".equals(root.getTagName())) {
      throw new AnalysisException("XML root must be <mapper>, found: " + tagOrNull(root));
    }
    String namespace = root.getAttribute("namespace");
    if (namespace == null || namespace.isBlank()) {
      throw new AnalysisException("<mapper> must have a non-empty namespace attribute");
    }

    Map<String, MethodAnalysis> javaMethods = indexJavaMethods(javaAnalysis, namespace);
    String javaFqn = findMatchingTypeFqn(javaAnalysis, namespace);

    Map<String, Element> fragments = MyBatisDynamicSqlFlattener.collectSqlFragments(root);
    MyBatisDynamicSqlFlattener flattener = new MyBatisDynamicSqlFlattener(fragments);

    List<MapperStatement> statements = new ArrayList<>();
    NodeList children = root.getChildNodes();
    for (int i = 0; i < children.getLength(); i++) {
      Node n = children.item(i);
      if (n.getNodeType() != Node.ELEMENT_NODE) continue;
      Element el = (Element) n;
      String tag = el.getTagName().toLowerCase();
      if (!STATEMENT_TAGS.contains(tag)) continue;

      String id = el.getAttribute("id");
      if (id == null || id.isBlank()) continue;
      String fqId = namespace + "." + id;
      String sql = flattener.flatten(el);

      MethodAnalysis match = javaMethods.get(id);
      JavaMethodMatch javaMatch =
          match == null ? null : new JavaMethodMatch(match.returnType(), match.parameters());

      statements.add(
          new MapperStatement(
              id,
              fqId,
              tag.toUpperCase(),
              sql,
              nullIfBlank(el.getAttribute("parameterType")),
              nullIfBlank(el.getAttribute("resultType")),
              nullIfBlank(el.getAttribute("resultMap")),
              javaMatch,
              sqlAnalyzer.analyzeOrNull(sql)));
    }
    return new MyBatisMapperAnalysis(namespace, javaFqn, statements);
  }

  private Document parse(String xmlSource) {
    try {
      DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
      factory.setNamespaceAware(false);
      // MyBatis DTD reference would otherwise trigger network fetch — disable.
      factory.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
      factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
      factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
      DocumentBuilder builder = factory.newDocumentBuilder();
      return builder.parse(
          new InputSource(new ByteArrayInputStream(xmlSource.getBytes(StandardCharsets.UTF_8))));
    } catch (Exception e) {
      throw new AnalysisException("invalid mapper XML: " + e.getMessage(), e);
    }
  }

  private static Map<String, MethodAnalysis> indexJavaMethods(
      JavaSourceAnalysis java, String namespace) {
    Map<String, MethodAnalysis> map = new HashMap<>();
    if (java == null) return map;
    for (TypeAnalysis t : java.types()) {
      if (t.fullyQualifiedName().equals(namespace)) {
        for (MethodAnalysis m : t.methods()) {
          map.put(m.name(), m);
        }
      }
    }
    return map;
  }

  private static String findMatchingTypeFqn(JavaSourceAnalysis java, String namespace) {
    if (java == null) return null;
    return java.types().stream()
        .filter(t -> t.fullyQualifiedName().equals(namespace))
        .findFirst()
        .map(TypeAnalysis::fullyQualifiedName)
        .orElse(null);
  }

  private static String tagOrNull(Element el) {
    return el == null ? "(null)" : el.getTagName();
  }

  private static String nullIfBlank(String s) {
    return (s == null || s.isBlank()) ? null : s;
  }
}
