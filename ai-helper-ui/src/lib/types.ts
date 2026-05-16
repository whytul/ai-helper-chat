/**
 * ai-service endpoint schema — 최소 set (MVP scope: ask + erd).
 * 전체 endpoint 는 W16 UI 2차에서 cover.
 */

// ===== /api/ask =====

export interface AskRequest {
  collection: string;
  query: string;
  top_k?: number;
  rerank?: boolean;
}

export interface Citation {
  id: string;
  text: string;
  score: number;
  retrieval_score: number | null;
  payload: Record<string, unknown>;
}

// SSE event payloads (D102)
export interface MetadataEvent {
  endpoint: string;
  model: string;
  collection: string;
}

export interface CitationsEvent {
  citations: Citation[];
  chunks_in_context: string[];
  context_token_count?: number;
  truncated?: boolean;
}

export interface TokenEvent {
  text: string;
}

export interface DoneEvent {
  generation_metadata: {
    llm_calls: number;
    no_chunks?: boolean;
    hallucinated_citations?: number[];
    context_token_count?: number;
    truncated?: boolean;
  };
}

export interface ErrorEvent {
  code: string;
  message: string;
  partial_response?: string;
}

// ===== /api/spec/erd =====

export interface SpecErdRequest {
  java_sources: string[];
}

export interface SpecErdResponse {
  entities: unknown[];
  markdown: string;
  generation_metadata: {
    llm_calls: number;
    backend_calls: number;
    entity_count?: number;
    relationship_count?: number;
    llm_fallback_used: boolean;
    [key: string]: unknown;
  };
}
