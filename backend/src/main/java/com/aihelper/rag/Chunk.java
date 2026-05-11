package com.aihelper.rag;

import java.util.Map;

/**
 * RAG 청크 — 자연 키 id + 임베딩 본문 + 메타 payload. 자연 키 → ai-service 에서 uuid5 변환되어 Qdrant point id 가 됨.
 * payload 의 메타는 검색 결과 filter / 표시용.
 */
public record Chunk(String id, String text, Map<String, Object> payload) {}
