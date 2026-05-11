package com.aihelper.rag;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/** Spring controller endpoint 청크 인덱싱 — best-effort, 분석 흐름 보호. */
@Component
public class ControllerRagIndexer {

  private static final Logger log = LoggerFactory.getLogger(ControllerRagIndexer.class);

  private final ControllerChunkExtractor extractor = new ControllerChunkExtractor();
  private final RagPublisher publisher;

  public ControllerRagIndexer(RagPublisher publisher) {
    this.publisher = publisher;
  }

  public void index(String source, String filePath) {
    try {
      publisher.publish(extractor.extract(source, filePath));
    } catch (Exception e) {
      log.warn("rag controller index failed (continuing): {}", e.getMessage());
    }
  }
}
