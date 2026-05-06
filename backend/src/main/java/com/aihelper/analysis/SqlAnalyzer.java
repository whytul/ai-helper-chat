package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.SqlAnalysis;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;
import net.sf.jsqlparser.parser.CCJSqlParserUtil;
import net.sf.jsqlparser.statement.Statement;
import net.sf.jsqlparser.util.TablesNamesFinder;
import org.springframework.stereotype.Component;

/**
 * Best-effort SQL parser using JSqlParser. Returns {@code null} when parsing fails (e.g., MyBatis
 * dynamic SQL with {@code <if>} / {@code <foreach>} that leaks into the text). Callers must accept
 * a null result.
 */
@Component
public class SqlAnalyzer {

  private static final Pattern MYBATIS_PARAM = Pattern.compile("[#$]\\{[^}]+}");

  private static String normalizeType(String simpleName) {
    return switch (simpleName) {
      case "PlainSelect", "Select", "SetOperationList" -> "SELECT";
      case "Insert" -> "INSERT";
      case "Update" -> "UPDATE";
      case "Delete" -> "DELETE";
      case "Merge" -> "MERGE";
      default -> simpleName.toUpperCase();
    };
  }

  public SqlAnalysis analyzeOrNull(String sql) {
    if (sql == null || sql.isBlank()) return null;
    String preprocessed = MYBATIS_PARAM.matcher(sql).replaceAll("?");
    try {
      Statement stmt = CCJSqlParserUtil.parse(preprocessed);
      List<String> tables = new ArrayList<>(new TablesNamesFinder<>().getTables(stmt));
      return SqlAnalysis.high(normalizeType(stmt.getClass().getSimpleName()), tables);
    } catch (Exception e) {
      return null;
    }
  }
}
