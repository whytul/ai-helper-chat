package com.aihelper.rag;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.aiservice.AiServiceDtos;
import java.util.List;
import org.springframework.stereotype.Component;

/**
 * RAG 청크 → ai-service /api/index 호출 공통 경로. 모듈별 indexer 가 추출한 청크 list 를 같은 collection 으로 보냄.
 *
 * <p>예외는 호출 측(모듈별 indexer)이 try/log 로 흡수 — 분석 흐름 보호.
 */
@Component
public class RagPublisher {

  // W6-1B 의 ai-service config.py 의 COLLECTIONS 와 일치. 운영 properties 이전은 W6-1D.
  static final String COLLECTION = "code_chunks";

  private final AiServiceClient client;

  public RagPublisher(AiServiceClient client) {
    this.client = client;
  }

  /** chunks 가 비면 no-op. ai-service 호출 실패는 그대로 전파(호출 측 책임). */
  public AiServiceDtos.IndexResult publish(List<Chunk> chunks) {
    if (chunks.isEmpty()) return new AiServiceDtos.IndexResult(0, List.of());
    List<AiServiceDtos.IndexItem> items =
        chunks.stream()
            .map(c -> new AiServiceDtos.IndexItem(c.id(), c.text(), c.payload()))
            .toList();
    return client.index(new AiServiceDtos.IndexRequest(COLLECTION, items));
  }
}
