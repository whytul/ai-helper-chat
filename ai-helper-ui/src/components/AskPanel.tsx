import { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  CircleStop,
  Loader2,
  Play,
  Quote,
} from "lucide-react";
import { askStream } from "../lib/api";
import type {
  Citation,
  DoneEvent,
  ErrorEvent,
  MetadataEvent,
} from "../lib/types";

// payload type → 사람 친화 라벨/배지 색. 청크 종류 별로 헤더 한 줄 다르게.
// (참고: chunk 타입은 ai-service indexer 측에서 정의 — controller_mapping/java_method/java_class/jpa_entity/sql_statement)
type CitationView = {
  badge: string;
  badgeColor: string;
  title: string;
  // jpa_entity 등에서 메타 chip 으로 보강 (선택).
  extras?: { label: string; value: string | number }[];
};

function shortFq(fq: string | undefined): string {
  if (!fq) return "";
  const parts = fq.split(".");
  return parts.length <= 2 ? fq : `…${parts.slice(-2).join(".")}`;
}

function citationView(payload: Record<string, unknown>): CitationView {
  const type = String(payload.type ?? "");
  const classFq = payload.class_fq as string | undefined;
  const method = payload.method as string | undefined;

  switch (type) {
    case "controller_mapping":
      return {
        badge: "API",
        badgeColor: "bg-emerald-50 text-emerald-700 border-emerald-200",
        title: `${payload.http_method ?? "?"} ${payload.path ?? ""}`,
      };
    case "java_method":
      return {
        badge: "method",
        badgeColor: "bg-sky-50 text-sky-700 border-sky-200",
        title: `${shortFq(classFq)}.${method ?? "?"}()`,
      };
    case "java_class":
      return {
        badge: "class",
        badgeColor: "bg-indigo-50 text-indigo-700 border-indigo-200",
        title: `class ${shortFq(classFq)}`,
      };
    case "jpa_entity":
      return {
        badge: "entity",
        badgeColor: "bg-amber-50 text-amber-700 border-amber-200",
        title: `@Entity ${shortFq(classFq)}`,
        extras: [
          { label: "table", value: String(payload.table_name ?? "—") },
          { label: "cols", value: Number(payload.column_count ?? 0) },
          { label: "rels", value: Number(payload.relation_count ?? 0) },
        ],
      };
    case "sql_statement":
      return {
        badge: "sql",
        badgeColor: "bg-rose-50 text-rose-700 border-rose-200",
        title: `${payload.namespace ?? "?"}.${payload.statement_id ?? "?"}`,
      };
    default:
      return {
        badge: type || "chunk",
        badgeColor: "bg-zinc-100 text-zinc-700 border-zinc-200",
        title: shortFq(classFq) || "—",
      };
  }
}

// 답변 본문 `[N]` 토큰을 클릭 가능한 segment 로 분리. citations-first 보장 (D102) → [N] 등장 시 매핑 항상 있음.
function splitAnswerByCites(text: string): Array<
  | { kind: "text"; value: string }
  | { kind: "cite"; n: number }
> {
  const re = /\[(\d+)\]/g;
  const out: Array<{ kind: "text"; value: string } | { kind: "cite"; n: number }> = [];
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push({ kind: "text", value: text.slice(last, m.index) });
    out.push({ kind: "cite", n: Number(m[1]) });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", value: text.slice(last) });
  return out;
}

export function AskPanel() {
  const [collection, setCollection] = useState("code_chunks");
  const [query, setQuery] = useState("");
  const [running, setRunning] = useState(false);

  const [metadata, setMetadata] = useState<MetadataEvent | null>(null);
  const [citations, setCitations] = useState<Citation[]>([]);
  const [chunksInContext, setChunksInContext] = useState<string[]>([]);
  const [answer, setAnswer] = useState("");
  const [done, setDone] = useState<DoneEvent | null>(null);
  const [error, setError] = useState<ErrorEvent | null>(null);

  const startRef = useRef<number>(0);
  const [ttfb, setTtfb] = useState<number | null>(null);
  const [ttfc, setTtfc] = useState<number | null>(null);
  const [ttft, setTtft] = useState<number | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  // citation 카드 DOM ref — 답변의 [N] 클릭 시 scrollIntoView 대상.
  const citeRefs = useRef<Map<string, HTMLLIElement | null>>(new Map());
  // 클릭한 [N] 에 1.5초간 brand ring 하이라이트 (flash) — UX cue.
  const [flashId, setFlashId] = useState<string | null>(null);

  const handleCiteClick = (id: string) => {
    const el = citeRefs.current.get(id);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    setFlashId(id);
    window.setTimeout(() => setFlashId((cur) => (cur === id ? null : cur)), 1500);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (running || !query.trim()) return;

    setMetadata(null);
    setCitations([]);
    setChunksInContext([]);
    setAnswer("");
    setDone(null);
    setError(null);
    setTtfb(null);
    setTtfc(null);
    setTtft(null);

    setRunning(true);
    startRef.current = performance.now();
    const ac = new AbortController();
    abortRef.current = ac;

    try {
      await askStream(
        { collection, query, top_k: 5 },
        {
          onMetadata: (d) => {
            setMetadata(d);
            setTtfb((t) => t ?? performance.now() - startRef.current);
          },
          onCitations: (d) => {
            setCitations(d.citations);
            setChunksInContext(d.chunks_in_context);
            setTtfc((t) => t ?? performance.now() - startRef.current);
          },
          onToken: (d) => {
            setAnswer((prev) => prev + d.text);
            setTtft((t) => t ?? performance.now() - startRef.current);
          },
          onDone: (d) => setDone(d),
          onError: (d) => setError(d),
        },
        ac.signal,
      );
    } catch (err) {
      console.warn("askStream failed:", err);
    } finally {
      setRunning(false);
    }
  };

  const handleAbort = () => {
    abortRef.current?.abort();
    setRunning(false);
  };

  const fmtMs = (n: number | null) => (n === null ? "—" : `${n.toFixed(0)}ms`);

  return (
    <div className="h-full overflow-y-auto bg-gradient-to-br from-slate-50 to-zinc-50">
      <div className="max-w-4xl mx-auto px-8 py-8">
        {/* Header */}
        <div className="mb-6">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-900">
            Ask
          </h2>
          <p className="text-sm text-zinc-500 mt-1">
            단순 RAG · SSE 스트리밍 · citations-first event
          </p>
        </div>

        {/* Form */}
        <form
          onSubmit={handleSubmit}
          className="mb-6 bg-white rounded-xl border border-zinc-200/70 shadow-card p-5 space-y-4"
        >
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="md:col-span-1">
              <label className="block text-xs font-medium text-zinc-700 mb-1.5">
                Collection
              </label>
              <input
                type="text"
                value={collection}
                onChange={(e) => setCollection(e.target.value)}
                className="w-full px-3 py-2 text-sm bg-zinc-50 border border-zinc-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition"
                disabled={running}
              />
            </div>
            <div className="md:col-span-3">
              <label className="block text-xs font-medium text-zinc-700 mb-1.5">
                Query
              </label>
              <textarea
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                rows={3}
                className="w-full px-3 py-2 text-sm bg-zinc-50 border border-zinc-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition resize-none"
                placeholder="사용자 생성 메서드는 어디에 있나요?"
                disabled={running}
              />
            </div>
          </div>
          <div className="flex gap-2 items-center justify-end">
            {running && (
              <button
                type="button"
                onClick={handleAbort}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-rose-700 hover:bg-rose-50 rounded-lg transition"
              >
                <CircleStop size={16} />
                Abort
              </button>
            )}
            <button
              type="submit"
              disabled={running || !query.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-white bg-brand-600 hover:bg-brand-700 disabled:bg-zinc-300 disabled:cursor-not-allowed rounded-lg shadow-sm transition"
            >
              {running ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  Streaming
                </>
              ) : (
                <>
                  <Play size={16} />
                  Submit
                </>
              )}
            </button>
          </div>
        </form>

        {/* Timing strip */}
        {metadata && (
          <div className="mb-6 flex flex-wrap gap-2 text-[11px] animate-fade-in">
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white border border-zinc-200 text-zinc-600">
              <span className="font-mono text-brand-700">model</span>
              <span className="font-mono">{metadata.model}</span>
            </span>
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white border border-zinc-200 text-zinc-600">
              <span className="font-mono text-zinc-500">TTFB</span>
              <span className="font-mono font-medium">{fmtMs(ttfb)}</span>
            </span>
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white border border-zinc-200 text-zinc-600">
              <span className="font-mono text-zinc-500">TTFC</span>
              <span className="font-mono font-medium">{fmtMs(ttfc)}</span>
            </span>
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white border border-zinc-200 text-zinc-600">
              <span className="font-mono text-zinc-500">TTFT</span>
              <span className="font-mono font-medium">{fmtMs(ttft)}</span>
            </span>
          </div>
        )}

        {/* Citations */}
        {citations.length > 0 && (
          <div className="mb-6 animate-fade-in">
            <div className="flex items-center gap-2 mb-2.5">
              <Quote size={14} className="text-brand-600" />
              <h3 className="text-sm font-semibold text-zinc-800">
                Citations
              </h3>
              <span className="text-xs text-zinc-500">
                {citations.length} retrieved · {chunksInContext.length} in context
              </span>
            </div>
            <ol className="space-y-2">
              {citations.map((c) => {
                // [N] 번호 = chunks_in_context 기준 (out-of-context 는 dash) — schemas/ask.py 주석 명시.
                const ctxIdx = chunksInContext.indexOf(c.id);
                const inCtx = ctxIdx >= 0;
                const view = citationView(c.payload);
                const filePath = c.payload.file_path as string | undefined;
                const ls = c.payload.line_start as number | undefined;
                const le = c.payload.line_end as number | undefined;
                const lineRange =
                  ls !== undefined && le !== undefined ? `:${ls}-${le}` : "";
                const flashing = flashId === c.id;
                return (
                  <li
                    key={c.id}
                    ref={(el) => {
                      citeRefs.current.set(c.id, el);
                    }}
                    className={`scroll-mt-4 px-4 py-3 rounded-lg border text-xs transition ${
                      inCtx
                        ? "bg-white border-brand-200 shadow-card"
                        : "bg-zinc-50 border-zinc-200 text-zinc-400"
                    } ${flashing ? "ring-2 ring-brand-500 ring-offset-1" : ""}`}
                  >
                    {/* row 1: [N] · type badge · title · score */}
                    <div className="flex items-center gap-2 mb-1">
                      <span
                        className={`font-mono font-semibold w-6 shrink-0 ${
                          inCtx ? "text-brand-700" : "text-zinc-300"
                        }`}
                      >
                        {inCtx ? `[${ctxIdx + 1}]` : "—"}
                      </span>
                      <span
                        className={`px-1.5 py-0.5 rounded border text-[10px] font-medium shrink-0 ${
                          inCtx ? view.badgeColor : "bg-zinc-100 text-zinc-400 border-zinc-200"
                        }`}
                      >
                        {view.badge}
                      </span>
                      <span
                        className={`font-mono truncate flex-1 ${
                          inCtx ? "text-zinc-800" : "text-zinc-400"
                        }`}
                        title={view.title}
                      >
                        {view.title}
                      </span>
                      <span className="font-mono text-[10px] text-zinc-400 shrink-0">
                        score {c.score.toFixed(3)}
                      </span>
                    </div>

                    {/* row 2: file path:line — IDE-style locator */}
                    {filePath && (
                      <div
                        className="font-mono text-[10px] text-zinc-500 truncate mb-1.5"
                        title={`${filePath}${lineRange}`}
                      >
                        {filePath}
                        {lineRange}
                      </div>
                    )}

                    {/* extras (jpa_entity 등에서 메타 chip) */}
                    {view.extras && (
                      <div className="flex flex-wrap gap-1 mb-1.5">
                        {view.extras.map((e) => (
                          <span
                            key={e.label}
                            className="font-mono text-[10px] bg-zinc-100 text-zinc-600 px-1.5 py-0.5 rounded"
                          >
                            {e.label}: {e.value}
                          </span>
                        ))}
                      </div>
                    )}

                    {/* row 3: code preview */}
                    <div className={`line-clamp-2 font-mono text-[11px] ${inCtx ? "text-zinc-700" : "text-zinc-400 line-through"}`}>
                      {c.text}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        )}

        {/* Answer */}
        {answer && (
          <div className="mb-6 animate-fade-in">
            <div className="flex items-center gap-2 mb-2.5">
              <CheckCircle2
                size={14}
                className={running ? "text-zinc-400" : "text-emerald-600"}
              />
              <h3 className="text-sm font-semibold text-zinc-800">Answer</h3>
            </div>
            <div className="bg-white rounded-xl border border-zinc-200/70 shadow-card p-5">
              <div className="text-sm leading-relaxed whitespace-pre-wrap text-zinc-800">
                {splitAnswerByCites(answer).map((seg, idx) => {
                  if (seg.kind === "text") return <span key={idx}>{seg.value}</span>;
                  // [N] → chunks_in_context[N-1] id 로 역매핑 → 카드 scroll + flash
                  const id = chunksInContext[seg.n - 1];
                  const valid = !!id;
                  return (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => valid && handleCiteClick(id)}
                      disabled={!valid}
                      className={`mx-0.5 px-1 rounded font-mono text-[11px] font-semibold align-baseline transition ${
                        valid
                          ? "text-brand-700 bg-brand-50 hover:bg-brand-100 cursor-pointer"
                          : "text-zinc-400 bg-zinc-100 cursor-not-allowed"
                      }`}
                      title={valid ? id : "out of context"}
                    >
                      [{seg.n}]
                    </button>
                  );
                })}
                {running && (
                  <span className="inline-block w-1.5 h-4 align-middle ml-0.5 bg-brand-500 animate-pulse-soft" />
                )}
              </div>
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 animate-fade-in">
            <div className="flex items-start gap-2.5">
              <AlertCircle size={18} className="text-rose-600 mt-0.5" />
              <div className="flex-1">
                <div className="text-sm font-semibold text-rose-900">
                  {error.code}
                </div>
                <div className="text-sm text-rose-800 mt-0.5">
                  {error.message}
                </div>
                {error.partial_response && (
                  <details className="mt-2">
                    <summary className="text-xs cursor-pointer text-rose-700 hover:text-rose-900">
                      Partial response
                    </summary>
                    <pre className="text-xs bg-white p-2 mt-2 rounded border border-rose-200 whitespace-pre-wrap">
                      {error.partial_response}
                    </pre>
                  </details>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Done metadata */}
        {done && !error && (
          <div className="rounded-xl border border-zinc-200 bg-white p-4 animate-fade-in">
            <div className="text-xs font-semibold text-zinc-700 mb-2">
              Generation Metadata
            </div>
            <pre className="text-[11px] font-mono bg-zinc-50 p-3 rounded-lg overflow-auto text-zinc-700">
              {JSON.stringify(done.generation_metadata, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
