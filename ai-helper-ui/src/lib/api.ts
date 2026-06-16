import { fetchEventSource } from "@microsoft/fetch-event-source";
import type {
  AskRequest,
  ChatDoneEvent,
  ChatStreamRequest,
  CitationsEvent,
  DocumentInfo,
  DocumentListResponse,
  DoneEvent,
  ErrorEvent,
  FulltextAskRequest,
  FulltextCitationsEvent,
  FulltextDoneEvent,
  MetadataEvent,
  TokenEvent,
} from "./types";

/**
 * Dev: vite proxy `/api` → http://localhost:8000 (vite.config.ts).
 * 운영: nginx 가 동일 path → ai-service. base 는 그대로 `/api`.
 */
const API_BASE = "/api";

/**
 * POST + SSE 공통 전송 — 갈래1(ask)/갈래2(fulltext-ask)가 event 형식만 다르고
 * onopen/onerror/onclose 보일러플레이트는 동일하므로 추출.
 *
 * dispatch(event, data) 로 파싱된 event 를 호출자에게 raw 전달 — 경로별 switch 는 호출자가.
 * error event 후 throw 로 종료(retry 안 함).
 */
async function streamSSE(
  path: string,
  body: unknown,
  dispatch: (event: string, data: unknown) => void,
  onError: (e: ErrorEvent) => void,
  onClose: (() => void) | undefined,
  signal?: AbortSignal,
): Promise<void> {
  await fetchEventSource(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
    openWhenHidden: true, // tab background 시도 stream 유지

    async onopen(resp) {
      if (!resp.ok || !resp.headers.get("content-type")?.includes("text/event-stream")) {
        const errBody = await resp.text().catch(() => "");
        throw new Error(`Bad SSE response: HTTP ${resp.status} ${errBody.slice(0, 200)}`);
      }
    },

    onmessage(ev) {
      const event = ev.event || "message";
      let data: unknown;
      try {
        data = JSON.parse(ev.data);
      } catch {
        return;
      }
      dispatch(event, data);
      // ping 등 미정의 event 는 dispatch 내부 switch 가 무시.
    },

    onclose() {
      onClose?.();
    },

    onerror(err) {
      onError({ code: "ConnectionError", message: String(err.message ?? err) });
      throw err; // 종료(retry 안 함).
    },
  });
}

// ===== 갈래1 — /api/ask =====

export interface AskSSEHandlers {
  onMetadata?: (data: MetadataEvent) => void;
  onCitations?: (data: CitationsEvent) => void;
  onToken?: (data: TokenEvent) => void;
  onDone?: (data: DoneEvent) => void;
  onError?: (data: ErrorEvent) => void;
  onClose?: () => void;
}

export async function askStream(
  req: AskRequest,
  handlers: AskSSEHandlers,
  signal?: AbortSignal,
): Promise<void> {
  await streamSSE(
    "/ask?stream=true",
    req,
    (event, data) => {
      switch (event) {
        case "metadata":
          handlers.onMetadata?.(data as MetadataEvent);
          break;
        case "citations":
          handlers.onCitations?.(data as CitationsEvent);
          break;
        case "token":
          handlers.onToken?.(data as TokenEvent);
          break;
        case "done":
          handlers.onDone?.(data as DoneEvent);
          break;
        case "error":
          handlers.onError?.(data as ErrorEvent);
          break;
      }
    },
    (e) => handlers.onError?.(e),
    handlers.onClose,
    signal,
  );
}

// ===== 갈래2 — /api/documents + /api/fulltext-ask =====

/** 저장소의 문서 목록(전문읽기 대상 선택용). */
export async function listDocuments(signal?: AbortSignal): Promise<DocumentInfo[]> {
  const resp = await fetch(`${API_BASE}/documents`, { signal });
  if (!resp.ok) {
    throw new Error(`documents fetch failed: HTTP ${resp.status}`);
  }
  const data = (await resp.json()) as DocumentListResponse;
  return data.documents;
}

export interface FulltextSSEHandlers {
  onMetadata?: (data: MetadataEvent) => void;
  onCitations?: (data: FulltextCitationsEvent) => void;
  onToken?: (data: TokenEvent) => void;
  onDone?: (data: FulltextDoneEvent) => void;
  onError?: (data: ErrorEvent) => void;
  onClose?: () => void;
}

export async function fulltextAskStream(
  req: FulltextAskRequest,
  handlers: FulltextSSEHandlers,
  signal?: AbortSignal,
): Promise<void> {
  await streamSSE(
    "/fulltext-ask?stream=true",
    req,
    (event, data) => {
      switch (event) {
        case "metadata":
          handlers.onMetadata?.(data as MetadataEvent);
          break;
        case "citations":
          handlers.onCitations?.(data as FulltextCitationsEvent);
          break;
        case "token":
          handlers.onToken?.(data as TokenEvent);
          break;
        case "done":
          handlers.onDone?.(data as FulltextDoneEvent);
          break;
        case "error":
          handlers.onError?.(data as ErrorEvent);
          break;
      }
    },
    (e) => handlers.onError?.(e),
    handlers.onClose,
    signal,
  );
}

// ===== 직접 대화 — /api/chat (RAG 우회, 출처 없음) =====

export interface ChatSSEHandlers {
  onMetadata?: (data: MetadataEvent) => void;
  onToken?: (data: TokenEvent) => void;
  onDone?: (data: ChatDoneEvent) => void;
  onError?: (data: ErrorEvent) => void;
  onClose?: () => void;
}

export async function chatStream(
  req: ChatStreamRequest,
  handlers: ChatSSEHandlers,
  signal?: AbortSignal,
): Promise<void> {
  await streamSSE(
    "/chat?stream=true",
    req,
    (event, data) => {
      switch (event) {
        case "metadata":
          handlers.onMetadata?.(data as MetadataEvent);
          break;
        case "token":
          handlers.onToken?.(data as TokenEvent);
          break;
        case "done":
          handlers.onDone?.(data as ChatDoneEvent);
          break;
        case "error":
          handlers.onError?.(data as ErrorEvent);
          break;
      }
    },
    (e) => handlers.onError?.(e),
    handlers.onClose,
    signal,
  );
}
