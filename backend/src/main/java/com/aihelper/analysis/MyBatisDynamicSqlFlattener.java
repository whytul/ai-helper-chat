package com.aihelper.analysis;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

/**
 * Walks a MyBatis statement element and produces a single SQL string suitable for {@link
 * SqlAnalyzer}. Dynamic tags ({@code <where>}, {@code <set>}, {@code <trim>}, {@code <if>}, {@code
 * <choose>}, {@code <foreach>}, {@code <include>}) are converted to plain SQL keywords or inlined.
 *
 * <p>Limitations (intentional for W5):
 *
 * <ul>
 *   <li>OGNL test expressions are ignored — every {@code <if>} body is included (union).
 *   <li>{@code <include refid>} resolves same-mapper fragments by raw id; cross-mapper references
 *       (refid in {@code namespace.id} form) are resolved against an externally supplied map.
 *   <li>{@code <foreach>} body is inlined once and the iterator placeholder is replaced with {@code
 *       ?} — actual collection size is unknown at static analysis time.
 * </ul>
 */
public class MyBatisDynamicSqlFlattener {

  private final Map<String, Element> sqlFragments;
  private final Map<String, Element> externalFragments;

  public MyBatisDynamicSqlFlattener(Map<String, Element> sqlFragments) {
    this(sqlFragments, Map.of());
  }

  public MyBatisDynamicSqlFlattener(
      Map<String, Element> sqlFragments, Map<String, Element> externalFragments) {
    this.sqlFragments = sqlFragments == null ? Map.of() : sqlFragments;
    this.externalFragments = externalFragments == null ? Map.of() : externalFragments;
  }

  public static Map<String, Element> collectSqlFragments(Element mapperRoot) {
    Map<String, Element> out = new HashMap<>();
    NodeList children = mapperRoot.getChildNodes();
    for (int i = 0; i < children.getLength(); i++) {
      Node n = children.item(i);
      if (n.getNodeType() != Node.ELEMENT_NODE) continue;
      Element el = (Element) n;
      if ("sql".equalsIgnoreCase(el.getTagName())) {
        String id = el.getAttribute("id");
        if (id != null && !id.isBlank()) {
          out.put(id, el);
        }
      }
    }
    return out;
  }

  /**
   * Collects {@code <sql>} fragments keyed by {@code namespace + "." + id}, suitable for the
   * external fragment map of another mapper's flattener.
   */
  public static Map<String, Element> collectFqSqlFragments(String namespace, Element mapperRoot) {
    Map<String, Element> out = new HashMap<>();
    NodeList children = mapperRoot.getChildNodes();
    for (int i = 0; i < children.getLength(); i++) {
      Node n = children.item(i);
      if (n.getNodeType() != Node.ELEMENT_NODE) continue;
      Element el = (Element) n;
      if ("sql".equalsIgnoreCase(el.getTagName())) {
        String id = el.getAttribute("id");
        if (id != null && !id.isBlank()) {
          out.put(namespace + "." + id, el);
        }
      }
    }
    return out;
  }

  public String flatten(Element statement) {
    StringBuilder sb = new StringBuilder();
    flattenChildren(statement, sb);
    return collapseWhitespace(sb.toString());
  }

  private void flattenNode(Node node, StringBuilder out) {
    if (node.getNodeType() == Node.TEXT_NODE || node.getNodeType() == Node.CDATA_SECTION_NODE) {
      out.append(node.getTextContent());
      return;
    }
    if (node.getNodeType() != Node.ELEMENT_NODE) return;

    Element el = (Element) node;
    String tag = el.getTagName().toLowerCase();
    switch (tag) {
      case "where" -> handleWhere(el, out);
      case "set" -> handleSet(el, out);
      case "trim" -> handleTrim(el, out);
      case "if", "choose", "when", "otherwise" -> {
        out.append(' ');
        flattenChildren(el, out);
        out.append(' ');
      }
      case "foreach" -> handleForeach(el, out);
      case "include" -> handleInclude(el, out);
      case "bind", "selectkey" -> {
        /* ignored — no SQL contribution */
      }
      default -> flattenChildren(el, out);
    }
  }

  private void handleWhere(Element el, StringBuilder out) {
    String inner = flattenChildrenToString(el).trim();
    if (inner.isEmpty()) return;
    inner = stripLeadingConjunction(inner);
    out.append(' ').append("WHERE").append(' ').append(inner).append(' ');
  }

  private void handleSet(Element el, StringBuilder out) {
    String inner = flattenChildrenToString(el).trim();
    if (inner.isEmpty()) return;
    inner = inner.replaceAll(",\\s*$", "");
    out.append(' ').append("SET").append(' ').append(inner).append(' ');
  }

  private void handleTrim(Element el, StringBuilder out) {
    String prefix = el.getAttribute("prefix");
    String suffix = el.getAttribute("suffix");
    String prefixOverrides = el.getAttribute("prefixOverrides");
    String suffixOverrides = el.getAttribute("suffixOverrides");

    String inner = flattenChildrenToString(el).trim();
    if (inner.isEmpty()) return;

    if (prefixOverrides != null && !prefixOverrides.isBlank()) {
      String pat =
          "^(?i)\\s*("
              + Arrays.stream(prefixOverrides.split("\\|"))
                  .map(String::trim)
                  .filter(s -> !s.isEmpty())
                  .map(Pattern::quote)
                  .collect(Collectors.joining("|"))
              + ")\\s+";
      inner = inner.replaceAll(pat, "");
    }
    if (suffixOverrides != null && !suffixOverrides.isBlank()) {
      String pat =
          "(?i)\\s*("
              + Arrays.stream(suffixOverrides.split("\\|"))
                  .map(String::trim)
                  .filter(s -> !s.isEmpty())
                  .map(Pattern::quote)
                  .collect(Collectors.joining("|"))
              + ")\\s*$";
      inner = inner.replaceAll(pat, "");
    }

    out.append(' ');
    if (prefix != null && !prefix.isBlank()) out.append(prefix).append(' ');
    out.append(inner);
    if (suffix != null && !suffix.isBlank()) out.append(' ').append(suffix);
    out.append(' ');
  }

  private void handleForeach(Element el, StringBuilder out) {
    String open = el.getAttribute("open");
    String close = el.getAttribute("close");
    if (open == null || open.isBlank()) open = "(";
    if (close == null || close.isBlank()) close = ")";
    // Collapse loop body to a single placeholder — preserves syntactic shape for parsers.
    out.append(' ').append(open).append(" ? ").append(close).append(' ');
  }

  private void handleInclude(Element el, StringBuilder out) {
    String refid = el.getAttribute("refid");
    if (refid == null || refid.isBlank()) return;
    Element fragment = sqlFragments.get(refid);
    if (fragment == null) {
      fragment = externalFragments.get(refid);
    }
    if (fragment != null) {
      flattenChildren(fragment, out);
    }
  }

  private void flattenChildren(Element el, StringBuilder out) {
    NodeList children = el.getChildNodes();
    for (int i = 0; i < children.getLength(); i++) {
      flattenNode(children.item(i), out);
    }
  }

  private String flattenChildrenToString(Element el) {
    StringBuilder sb = new StringBuilder();
    flattenChildren(el, sb);
    return sb.toString();
  }

  private static String stripLeadingConjunction(String sql) {
    return sql.replaceAll("^(?i)\\s*(and|or)\\s+", "");
  }

  private static String collapseWhitespace(String s) {
    if (s == null) return "";
    return s.replaceAll("\\s+", " ").trim();
  }
}
