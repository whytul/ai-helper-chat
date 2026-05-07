package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import javax.xml.parsers.DocumentBuilderFactory;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

class MyBatisDynamicSqlFlattenerTest {

  // ── helpers ─────────────────────────────────────────────────────────────────

  private static Document parse(String xml) throws Exception {
    var factory = DocumentBuilderFactory.newInstance();
    factory.setNamespaceAware(false);
    factory.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
    return factory
        .newDocumentBuilder()
        .parse(new InputSource(new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8))));
  }

  /** Wraps a statement body inside a <mapper> for parsing convenience. */
  private static String flatten(String statementBody) throws Exception {
    String wrapped =
        "<mapper namespace=\"x\"><select id=\"x\">" + statementBody + "</select></mapper>";
    var doc = parse(wrapped);
    var root = doc.getDocumentElement();
    var fragments = MyBatisDynamicSqlFlattener.collectSqlFragments(root);
    var flattener = new MyBatisDynamicSqlFlattener(fragments);
    Element select = (Element) root.getElementsByTagName("select").item(0);
    return flattener.flatten(select);
  }

  /**
   * Flattens a full mapper (with possible {@code <sql>} fragments) and returns the SQL of the
   * statement at index 0 among select/insert/update/delete elements.
   */
  private static String flattenFullMapper(String mapperBodyInsideMapperTag) throws Exception {
    String wrapped = "<mapper namespace=\"x\">" + mapperBodyInsideMapperTag + "</mapper>";
    var doc = parse(wrapped);
    var root = doc.getDocumentElement();
    var fragments = MyBatisDynamicSqlFlattener.collectSqlFragments(root);
    var flattener = new MyBatisDynamicSqlFlattener(fragments);
    NodeList children = root.getChildNodes();
    for (int i = 0; i < children.getLength(); i++) {
      var n = children.item(i);
      if (n.getNodeType() != org.w3c.dom.Node.ELEMENT_NODE) continue;
      Element e = (Element) n;
      String tag = e.getTagName().toLowerCase();
      if (tag.equals("select")
          || tag.equals("insert")
          || tag.equals("update")
          || tag.equals("delete")) {
        return flattener.flatten(e);
      }
    }
    throw new IllegalStateException("no statement element found");
  }

  // ── <where> ─────────────────────────────────────────────────────────────────

  @Test
  void whereInjectsKeyword() throws Exception {
    String sql = flatten("SELECT * FROM users <where> name = #{name} </where>");
    assertThat(sql).isEqualTo("SELECT * FROM users WHERE name = #{name}");
  }

  @Test
  void whereStripsLeadingAnd() throws Exception {
    String sql = flatten("SELECT * FROM users <where> AND name = #{name} </where>");
    assertThat(sql).isEqualTo("SELECT * FROM users WHERE name = #{name}");
  }

  @Test
  void whereStripsLeadingOr() throws Exception {
    String sql = flatten("SELECT * FROM u <where> OR x = 1 </where>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE x = 1");
  }

  @Test
  void whereWithEmptyBodyOmitted() throws Exception {
    String sql = flatten("SELECT * FROM users <where></where>");
    assertThat(sql).isEqualTo("SELECT * FROM users");
  }

  // ── <set> ───────────────────────────────────────────────────────────────────

  @Test
  void setInjectsKeywordAndStripsTrailingComma() throws Exception {
    String sql =
        flatten("UPDATE users <set> name = #{name}, email = #{email}, </set> WHERE id = #{id}");
    assertThat(sql).isEqualTo("UPDATE users SET name = #{name}, email = #{email} WHERE id = #{id}");
  }

  // ── <trim> ──────────────────────────────────────────────────────────────────

  @Test
  void trimAppliesPrefixAndSuffix() throws Exception {
    String sql = flatten("SELECT * FROM u <trim prefix=\"WHERE\" suffix=\")\">name = #{n}</trim>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE name = #{n} )");
  }

  @Test
  void trimRemovesPrefixOverrides() throws Exception {
    String sql =
        flatten(
            "SELECT * FROM u <trim prefix=\"WHERE\" prefixOverrides=\"AND |OR \">"
                + "AND name = #{n}</trim>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE name = #{n}");
  }

  @Test
  void trimRemovesSuffixOverrides() throws Exception {
    String sql =
        flatten(
            "UPDATE u <trim prefix=\"SET\" suffixOverrides=\",\">"
                + "name = #{n}, email = #{e},</trim> WHERE id = 1");
    assertThat(sql).isEqualTo("UPDATE u SET name = #{n}, email = #{e} WHERE id = 1");
  }

  // ── <if>, <choose>, <when>, <otherwise> ─────────────────────────────────────

  @Test
  void ifBodyAlwaysIncluded() throws Exception {
    String sql =
        flatten(
            "SELECT * FROM u WHERE 1=1"
                + " <if test=\"name != null\">AND name = #{name}</if>"
                + " <if test=\"dept != null\">AND dept = #{dept}</if>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE 1=1 AND name = #{name} AND dept = #{dept}");
  }

  @Test
  void chooseUnionAllBranches() throws Exception {
    String sql =
        flatten(
            "SELECT * FROM u WHERE 1=1 <choose>"
                + "<when test=\"a\">AND x=1</when>"
                + "<when test=\"b\">AND y=2</when>"
                + "<otherwise>AND z=3</otherwise>"
                + "</choose>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE 1=1 AND x=1 AND y=2 AND z=3");
  }

  // ── <foreach> ───────────────────────────────────────────────────────────────

  @Test
  void foreachCollapsesToPlaceholderWithDefaultParens() throws Exception {
    String sql =
        flatten(
            "SELECT * FROM u WHERE id IN <foreach collection=\"ids\" item=\"id\" "
                + "separator=\",\">#{id}</foreach>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE id IN ( ? )");
  }

  @Test
  void foreachUsesOpenAndCloseAttrs() throws Exception {
    String sql =
        flatten(
            "SELECT * FROM u WHERE id IN <foreach collection=\"ids\" item=\"id\" open=\"[\" "
                + "close=\"]\" separator=\",\">#{id}</foreach>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE id IN [ ? ]");
  }

  // ── <include> + <sql> ───────────────────────────────────────────────────────

  @Test
  void includeInlinesSqlFragmentFromSameMapper() throws Exception {
    String mapperBody =
        "<sql id=\"userColumns\">id, name, email</sql>"
            + "<select id=\"findAll\">SELECT <include refid=\"userColumns\"/> FROM users</select>";
    String sql = flattenFullMapper(mapperBody);
    assertThat(sql).isEqualTo("SELECT id, name, email FROM users");
  }

  @Test
  void includeWithMissingRefidIsSilentlyDropped() throws Exception {
    String mapperBody =
        "<select id=\"findAll\">SELECT <include refid=\"missing\"/> FROM users</select>";
    String sql = flattenFullMapper(mapperBody);
    assertThat(sql).isEqualTo("SELECT FROM users");
  }

  // ── <include> from external mapper (FQ refid) ──────────────────────────────

  @Test
  void includeInlinesFragmentFromExternalMapperByFqRefid() throws Exception {
    var externalMapper =
        parse(
                "<mapper namespace=\"common\"><sql id=\"audit\">created_at, updated_at</sql></mapper>")
            .getDocumentElement();
    var external = MyBatisDynamicSqlFlattener.collectFqSqlFragments("common", externalMapper);

    String localMapper =
        "<mapper namespace=\"x\">"
            + "<select id=\"findAll\">SELECT id, <include refid=\"common.audit\"/> FROM users</select>"
            + "</mapper>";
    var doc = parse(localMapper);
    var root = doc.getDocumentElement();
    var local = MyBatisDynamicSqlFlattener.collectSqlFragments(root);
    var flattener = new MyBatisDynamicSqlFlattener(local, external);
    Element select = (Element) root.getElementsByTagName("select").item(0);

    assertThat(flattener.flatten(select)).isEqualTo("SELECT id, created_at, updated_at FROM users");
  }

  @Test
  void localFragmentTakesPrecedenceWhenRefidIsRawId() throws Exception {
    // local has "audit", external has "x.audit" (different content). refid="audit" → local wins.
    var externalMapper =
        parse("<mapper namespace=\"x\"><sql id=\"audit\">EXTERNAL_COL</sql></mapper>")
            .getDocumentElement();
    var external = MyBatisDynamicSqlFlattener.collectFqSqlFragments("x", externalMapper);

    String localMapper =
        "<mapper namespace=\"y\">"
            + "<sql id=\"audit\">LOCAL_COL</sql>"
            + "<select id=\"f\">SELECT <include refid=\"audit\"/> FROM t</select>"
            + "</mapper>";
    var doc = parse(localMapper);
    var root = doc.getDocumentElement();
    var local = MyBatisDynamicSqlFlattener.collectSqlFragments(root);
    var flattener = new MyBatisDynamicSqlFlattener(local, external);
    Element select = (Element) root.getElementsByTagName("select").item(0);

    assertThat(flattener.flatten(select)).isEqualTo("SELECT LOCAL_COL FROM t");
  }

  @Test
  void externalFragmentMissingFallsBackGracefully() throws Exception {
    String localMapper =
        "<mapper namespace=\"y\">"
            + "<select id=\"f\">SELECT <include refid=\"ghost.frag\"/> FROM t</select>"
            + "</mapper>";
    var doc = parse(localMapper);
    var root = doc.getDocumentElement();
    var flattener =
        new MyBatisDynamicSqlFlattener(
            MyBatisDynamicSqlFlattener.collectSqlFragments(root), java.util.Map.of());
    Element select = (Element) root.getElementsByTagName("select").item(0);

    assertThat(flattener.flatten(select)).isEqualTo("SELECT FROM t");
  }

  @Test
  void collectFqSqlFragmentsKeysByNamespaceDotId() throws Exception {
    var mapper =
        parse(
                "<mapper namespace=\"a\">"
                    + "<sql id=\"one\">x</sql>"
                    + "<sql id=\"two\">y</sql>"
                    + "</mapper>")
            .getDocumentElement();
    var fq = MyBatisDynamicSqlFlattener.collectFqSqlFragments("a", mapper);
    assertThat(fq).containsOnlyKeys("a.one", "a.two");
  }

  // ── <bind>, unknown tags ────────────────────────────────────────────────────

  @Test
  void bindIsIgnored() throws Exception {
    String sql =
        flatten(
            "<bind name=\"pat\" value=\"'%' + name + '%'\"/>"
                + " SELECT * FROM u WHERE name LIKE #{pat}");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE name LIKE #{pat}");
  }

  @Test
  void unknownTagFlattensChildrenAsFallback() throws Exception {
    String sql = flatten("SELECT * FROM u <weirdtag>WHERE x = 1</weirdtag>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE x = 1");
  }

  // ── nested + integration ────────────────────────────────────────────────────

  @Test
  void nestedDynamicSqlIsRealisticallyHandled() throws Exception {
    String body =
        """
        SELECT * FROM users
        <where>
          <if test="name != null">AND name = #{name}</if>
          <if test="dept != null">AND dept_code = #{dept}</if>
        </where>
        ORDER BY id
        """;
    String sql = flatten(body);
    assertThat(sql)
        .isEqualTo(
            "SELECT * FROM users WHERE AND name = #{name} AND dept_code = #{dept} ORDER BY id"
                .replace("WHERE AND ", "WHERE "));
  }

  @Test
  void cdataPreservesContent() throws Exception {
    String sql = flatten("SELECT * FROM u WHERE x <![CDATA[ < 10 AND y > 0 ]]>");
    assertThat(sql).isEqualTo("SELECT * FROM u WHERE x < 10 AND y > 0");
  }
}
