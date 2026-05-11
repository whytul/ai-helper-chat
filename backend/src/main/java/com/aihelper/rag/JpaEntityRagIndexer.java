package com.aihelper.rag;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/** JPA Entity 청크 인덱싱 — best-effort, 분석 흐름 보호. */
@Component
public class JpaEntityRagIndexer {

  private static final Logger log = LoggerFactory.getLogger(JpaEntityRagIndexer.class);

  private final JpaEntityChunkExtractor extractor = new JpaEntityChunkExtractor();
  private final RagPublisher publisher;

  public JpaEntityRagIndexer(RagPublisher publisher) {
    this.publisher = publisher;
  }

  public void index(String source, String filePath) {
    try {
      publisher.publish(extractor.extract(source, filePath));
    } catch (Exception e) {
      log.warn("rag jpa entity index failed (continuing): {}", e.getMessage());
    }
  }
}
