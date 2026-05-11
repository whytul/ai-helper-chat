package com.aihelper.rag;

import com.aihelper.analysis.JavaParserService;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/** MyBatis 청크 인덱싱 — single + bundle. best-effort, 분석 흐름 보호. */
@Component
public class MyBatisRagIndexer {

  private static final Logger log = LoggerFactory.getLogger(MyBatisRagIndexer.class);

  private final MyBatisChunkExtractor extractor;
  private final RagPublisher publisher;

  public MyBatisRagIndexer(JavaParserService javaParser, RagPublisher publisher) {
    this.extractor = new MyBatisChunkExtractor(javaParser);
    this.publisher = publisher;
  }

  public void index(String xmlSource, String javaSource, String filePath) {
    try {
      publisher.publish(extractor.extract(xmlSource, javaSource, filePath));
    } catch (Exception e) {
      log.warn("rag mybatis index failed (continuing): {}", e.getMessage());
    }
  }

  public void indexBundle(List<String> xmlSources, String javaSource) {
    try {
      publisher.publish(extractor.extractBundle(xmlSources, javaSource));
    } catch (Exception e) {
      log.warn("rag mybatis bundle index failed (continuing): {}", e.getMessage());
    }
  }
}
