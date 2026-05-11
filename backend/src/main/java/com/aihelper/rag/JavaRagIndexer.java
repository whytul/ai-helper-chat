package com.aihelper.rag;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/**
 * Java 소스 → class/method 청크 추출 → ai-service /api/index 호출 (W6-1C-1).
 *
 * <p>인덱싱 실패는 호출 측(분석 흐름)을 막지 않음 — log + 계속. 분석은 동기, 인덱싱은 부수효과로 격리.
 */
@Component
public class JavaRagIndexer {

  private static final Logger log = LoggerFactory.getLogger(JavaRagIndexer.class);

  private final JavaSourceChunkExtractor extractor = new JavaSourceChunkExtractor();
  private final RagPublisher publisher;

  public JavaRagIndexer(RagPublisher publisher) {
    this.publisher = publisher;
  }

  /** 분석 본 흐름 옆에서 best-effort 인덱싱. 예외는 흡수하고 log 만. */
  public void index(String source, String filePath) {
    try {
      publisher.publish(extractor.extract(source, filePath));
    } catch (Exception e) {
      log.warn("rag index failed (continuing): {}", e.getMessage());
    }
  }
}
