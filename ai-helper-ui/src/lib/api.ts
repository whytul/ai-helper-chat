import { fetchEventSource } from "@microsoft/fetch-event-source";
import type {
  AskRequest,
  CitationsEvent,
  DoneEvent,
  ErrorEvent,
  MetadataEvent,
  SpecErdRequest,
  SpecErdResponse,
  TokenEvent,
} from "./types";

/**
 * Dev: vite proxy `/api` → http://localhost:8000 (vite.config.ts).
 * 운영: nginx 가 동일 path → ai-service. base 는 그대로 `/api`.
 */
const API_BASE = "/api";

/**
 * D11 ask SSE — POST + EventSource 호환을 위해 @microsoft/fetch-event-source 사용.
 * W3C EventSource 는 GET only.
 *
 * callbacks 가 nullable 면 무시. error event 후 close. done event 후 close.
 */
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
  await fetchEventSource(`${API_BASE}/ask?stream=true`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
    signal,
    openWhenHidden: true, // tab background 시도 stream 유지

    async onopen(resp) {
      if (!resp.ok || !resp.headers.get("content-type")?.includes("text/event-stream")) {
        const body = await resp.text().catch(() => "");
        throw new Error(
          `Bad SSE response: HTTP ${resp.status} ${body.slice(0, 200)}`,
        );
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
        // ping 무시
      }
    },

    onclose() {
      handlers.onClose?.();
    },

    onerror(err) {
      // throw 시 retry — 우리는 한 번 실패 후 종료
      handlers.onError?.({
        code: "ConnectionError",
        message: String(err.message ?? err),
      });
      throw err; // 종료
    },
  });
}

// ===== /api/spec/erd (sync JSON) =====

export async function generateErd(
  req: SpecErdRequest,
  signal?: AbortSignal,
): Promise<SpecErdResponse> {
  const resp = await fetch(`${API_BASE}/spec/erd`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
    signal,
  });
  if (!resp.ok) {
    const detail = await resp.text().catch(() => "");
    throw new Error(`HTTP ${resp.status}: ${detail.slice(0, 300)}`);
  }
  return resp.json();
}
