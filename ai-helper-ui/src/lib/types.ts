/**
 * ai-service endpoint schema — docs 챗봇 ask 경로.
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
