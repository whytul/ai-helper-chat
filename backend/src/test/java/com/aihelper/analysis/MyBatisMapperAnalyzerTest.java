package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class MyBatisMapperAnalyzerTest {

  private final JavaParserService service = new JavaParserService();

  private static final String XML =
      """
      <?xml version="1.0" encoding="UTF-8" ?>
      <mapper namespace="com.foo.UserMapper">
        <select id="findById" parameterType="long" resultType="com.foo.User">
          SELECT * FROM users WHERE id = #{id}
        </select>
        <select id="findByDept" resultMap="UserMap">
          SELECT * FROM users WHERE dept_code = #{deptCode}
        </select>
        <update id="updateName">
          UPDATE users SET name = #{name} WHERE id = #{id}
        </update>
        <insert id="create">
          INSERT INTO users (name, dept_code) VALUES (#{name}, #{deptCode})
        </insert>
      </mapper>
      """;

  private static final String JAVA =
      """
      package com.foo;
      import org.apache.ibatis.annotations.Mapper;
      import org.apache.ibatis.annotations.Param;

      @Mapper
      public interface UserMapper {
          User findById(Long id);
          java.util.List<User> findByDept(@Param("deptCode") String deptCode);
          int updateName(@Param("id") Long id, @Param("name") String name);
          void create(User user);
      }
      """;

  @Test
  void parsesXmlOnly_noJavaMatch() {
    var result = service.analyzeMyBatisMapper(XML, null);
    assertThat(result.namespace()).isEqualTo("com.foo.UserMapper");
    assertThat(result.javaSourceFqn()).isNull();
    assertThat(result.statements()).hasSize(4);

    var first = result.statements().get(0);
    assertThat(first.id()).isEqualTo("findById");
    assertThat(first.fqId()).isEqualTo("com.foo.UserMapper.findById");
    assertThat(first.sqlType()).isEqualTo("SELECT");
    assertThat(first.parameterType()).isEqualTo("long");
    assertThat(first.resultType()).isEqualTo("com.foo.User");
    assertThat(first.sql()).contains("SELECT * FROM users WHERE id = #{id}");
    assertThat(first.javaMethod()).isNull();
  }

  @Test
  void matchesJavaMethodsByName() {
    var result = service.analyzeMyBatisMapper(XML, JAVA);
    assertThat(result.javaSourceFqn()).isEqualTo("com.foo.UserMapper");

    var findById =
        result.statements().stream().filter(s -> s.id().equals("findById")).findFirst().get();
    assertThat(findById.javaMethod()).isNotNull();
    assertThat(findById.javaMethod().returnType()).isEqualTo("User");
    assertThat(findById.javaMethod().parameters()).hasSize(1);
    assertThat(findById.javaMethod().parameters().get(0).name()).isEqualTo("id");

    var update =
        result.statements().stream().filter(s -> s.id().equals("updateName")).findFirst().get();
    assertThat(update.sqlType()).isEqualTo("UPDATE");
    assertThat(update.javaMethod().returnType()).isEqualTo("int");
    assertThat(update.javaMethod().parameters())
        .extracting(AnalysisDtos.ParameterAnalysis::name)
        .containsExactly("id", "name");
  }

  @Test
  void rejectsXmlWithoutMapperRoot() {
    assertThatThrownBy(() -> service.analyzeMyBatisMapper("<root/>", null))
        .isInstanceOf(AnalysisException.class);
  }

  @Test
  void rejectsXmlWithoutNamespace() {
    String bad = "<?xml version=\"1.0\"?><mapper><select id=\"x\">SELECT 1</select></mapper>";
    assertThatThrownBy(() -> service.analyzeMyBatisMapper(bad, null))
        .isInstanceOf(AnalysisException.class);
  }

  @Test
  void rejectsMalformedXml() {
    assertThatThrownBy(() -> service.analyzeMyBatisMapper("<not closed", null))
        .isInstanceOf(AnalysisException.class);
  }

  // ── Dynamic SQL integration: sqlAnalysis must be populated after flattening ──

  @Test
  void dynamicSqlWithWhereAndIfFlattensAndParses() {
    String xml =
        """
        <?xml version="1.0"?>
        <mapper namespace="com.foo.UserMapper">
          <select id="search" resultType="User">
            SELECT * FROM users
            <where>
              <if test="name != null">AND name = #{name}</if>
              <if test="dept != null">AND dept_code = #{dept}</if>
            </where>
          </select>
        </mapper>
        """;
    var stmt = service.analyzeMyBatisMapper(xml, null).statements().get(0);
    assertThat(stmt.sql()).contains("WHERE");
    assertThat(stmt.sqlAnalysis()).isNotNull();
    assertThat(stmt.sqlAnalysis().tables()).containsExactly("users");
    assertThat(stmt.sqlAnalysis().statementType()).isEqualTo("SELECT");
  }

  @Test
  void dynamicSqlWithSetUpdateFlattensAndParses() {
    String xml =
        """
        <?xml version="1.0"?>
        <mapper namespace="com.foo.UserMapper">
          <update id="update">
            UPDATE users
            <set>
              <if test="name != null">name = #{name},</if>
              <if test="email != null">email = #{email},</if>
            </set>
            WHERE id = #{id}
          </update>
        </mapper>
        """;
    var stmt = service.analyzeMyBatisMapper(xml, null).statements().get(0);
    assertThat(stmt.sqlAnalysis()).isNotNull();
    assertThat(stmt.sqlAnalysis().statementType()).isEqualTo("UPDATE");
    assertThat(stmt.sqlAnalysis().tables()).containsExactly("users");
  }

  @Test
  void includeAndForeachAreInlinedAndParsed() {
    String xml =
        """
        <?xml version="1.0"?>
        <mapper namespace="com.foo.UserMapper">
          <sql id="cols">id, name, email</sql>
          <select id="byIds" resultType="User">
            SELECT <include refid="cols"/> FROM users WHERE id IN
            <foreach collection="ids" item="i" separator="," open="(" close=")">#{i}</foreach>
          </select>
        </mapper>
        """;
    var stmt = service.analyzeMyBatisMapper(xml, null).statements().get(0);
    assertThat(stmt.sql()).contains("id, name, email");
    assertThat(stmt.sql()).contains("( ? )");
    assertThat(stmt.sqlAnalysis()).isNotNull();
    assertThat(stmt.sqlAnalysis().tables()).containsExactly("users");
  }

  @Test
  void chooseAllBranchesParseable() {
    String xml =
        """
        <?xml version="1.0"?>
        <mapper namespace="com.foo.OrderMapper">
          <select id="search" resultType="Order">
            SELECT * FROM orders WHERE 1=1
            <choose>
              <when test="byUser">AND user_id = #{u}</when>
              <when test="byDate">AND created_at &gt; #{d}</when>
              <otherwise>AND status = 'OPEN'</otherwise>
            </choose>
          </select>
        </mapper>
        """;
    var stmt = service.analyzeMyBatisMapper(xml, null).statements().get(0);
    assertThat(stmt.sqlAnalysis()).isNotNull();
    assertThat(stmt.sqlAnalysis().tables()).containsExactly("orders");
  }

  @Test
  void joinAcrossDynamicTagsExtractsBothTables() {
    String xml =
        """
        <?xml version="1.0"?>
        <mapper namespace="com.foo.UserMapper">
          <select id="findWithDept" resultType="User">
            SELECT u.* FROM users u
            JOIN departments d ON u.dept_id = d.id
            <where>
              <if test="active">AND u.active = true</if>
            </where>
          </select>
        </mapper>
        """;
    var stmt = service.analyzeMyBatisMapper(xml, null).statements().get(0);
    assertThat(stmt.sqlAnalysis()).isNotNull();
    assertThat(stmt.sqlAnalysis().tables()).containsExactlyInAnyOrder("users", "departments");
  }
}
