package com.aihelper.aiservice;

import java.util.List;
import java.util.Map;

public final class AiServiceDtos {
  private AiServiceDtos() {}

  public record Message(String role, String content) {}

  public record ChatRequest(List<Message> messages, String model, Double temperature) {}

  public record ChatResponse(String content, String model) {}

  // ── RAG 인덱싱 (W6-1B 의 ai-service /api/index 와 schema 일치) ───────────────

  /** 인덱싱 아이템 — 자연 키 id + 본문 + payload(자유 메타). */
  public record IndexItem(String id, String text, Map<String, Object> payload) {}

  public record IndexRequest(String collection, List<IndexItem> items) {}

  /** ai-service 응답 — Qdrant 내부 op_id 등은 미노출(D5 fallback 가능성). */
  public record IndexResult(int indexed, List<String> ids) {}
}
