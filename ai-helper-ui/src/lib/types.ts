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
// 갈래1(ask)은 collection, 갈래2(fulltext-ask)는 doc_id 를 동반 — 둘 다 optional 로 수용.
export interface MetadataEvent {
  endpoint: string;
  model: string;
  collection?: string;
  doc_id?: string;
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

// ===== /api/documents (갈래2 문서 선택) =====

export interface DocumentInfo {
  doc_id: string;
  title: string;
  format: string;
  char_count: number;
  token_count: number;
}

export interface DocumentListResponse {
  documents: DocumentInfo[];
}

// ===== /api/fulltext-ask (갈래2 전문읽기) =====

export interface FulltextAskRequest {
  doc_id: string;
  query: string;
}

// 갈래2 citations event — 청크 배열이 아니라 문서 1개 메타.
// fits=false 면 전문이 컨텍스트를 넘어 LLM 호출 없이 거부됨.
export interface FulltextCitationsEvent {
  doc_id: string;
  title: string;
  context_token_count: number;
  context_budget: number;
  fits: boolean;
}

// 갈래2 done — fits/rejected 동반.
export interface FulltextDoneEvent {
  generation_metadata: {
    llm_calls: number;
    fits?: boolean;
    rejected?: boolean;
    context_token_count?: number;
    hallucinated_citations?: number[];
  };
}

// ===== /api/chat (LLM 직접 대화 — RAG 우회) =====

export interface ChatMessage {
  role: string;
  content: string;
}

export interface ChatStreamRequest {
  messages: ChatMessage[];
  temperature?: number;
}

// 출처/citation 없음 — 순수 LLM.
export interface ChatDoneEvent {
  generation_metadata: { llm_calls: number };
}
