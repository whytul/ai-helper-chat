package com.aihelper.rag;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.aiservice.AiServiceDtos;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/**
 * Java 소스 → 청크 → ai-service /api/index 호출 (W6-1C-1).
 *
 * <p>인덱싱 실패는 호출 측(분석 흐름)을 막지 않음 — log + 계속. 분석은 동기, 인덱싱은 부수효과로 격리.
 */
@Component
public class JavaRagIndexer {

  private static final Logger log = LoggerFactory.getLogger(JavaRagIndexer.class);

  // W6-1B 의 ai-service config.py 의 COLLECTIONS 와 일치해야 함. 운영 properties 이전은 W6-1D.
  static final String COLLECTION = "code_chunks";

  private final JavaSourceChunkExtractor extractor = new JavaSourceChunkExtractor();
  private final AiServiceClient aiServiceClient;

  public JavaRagIndexer(AiServiceClient aiServiceClient) {
    this.aiServiceClient = aiServiceClient;
  }

  /** 분석 본 흐름 옆에서 best-effort 인덱싱. 예외는 흡수하고 log 만. */
  public void index(String source, String filePath) {
    try {
      List<Chunk> chunks = extractor.extract(source, filePath);
      if (chunks.isEmpty()) return;
      List<AiServiceDtos.IndexItem> items =
          chunks.stream()
              .map(c -> new AiServiceDtos.IndexItem(c.id(), c.text(), c.payload()))
              .toList();
      aiServiceClient.index(new AiServiceDtos.IndexRequest(COLLECTION, items));
    } catch (Exception e) {
      log.warn("rag index failed (continuing): {}", e.getMessage());
    }
  }
}
