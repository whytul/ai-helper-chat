import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  CircleStop,
  Copy,
  FileText,
  Layers,
  Loader2,
  MessageSquare,
  Play,
  Quote,
} from "lucide-react";
import { askStream, chatStream, fulltextAskStream, listDocuments } from "../lib/api";
import type {
  ChatDoneEvent,
  Citation,
  DocumentInfo,
  DoneEvent,
  ErrorEvent,
  FulltextCitationsEvent,
  FulltextDoneEvent,
  MetadataEvent,
} from "../lib/types";

// 동작 모드 — 청크 RAG(갈래1) / 전문읽기(갈래2) / LLM 직통 대화(RAG 우회).
// UX 분기는 명시적 토글로(설계 §9 리스크3).
type Mode = "chunk" | "fulltext" | "chat";

// citation payload (doc chunker) → 사람 친화 라벨/배지.
// payload 필드: doc_path / section_title / heading_level(1~3) / anchor / section_path.
type CitationView = {
  badge: string; // H1 / H2 / H3
  badgeColor: string;
  title: string; // section_title
  breadcrumb: string; // section_path (H1 > H2 > H3 위계)
  docPath: string; // doc_path
};

// heading 깊이별 배지 색 — 얕을수록 진한 톤.
const LEVEL_COLOR: Record<number, string> = {
  1: "bg-indigo-50 text-indigo-700 border-indigo-200",
  2: "bg-sky-50 text-sky-700 border-sky-200",
  3: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

function citationView(payload: Record<string, unknown>): CitationView {
  const level = Number(payload.heading_level ?? 0);
  const sectionTitle = String(payload.section_title ?? "");
  const sectionPath = String(payload.section_path ?? "");
  const docPath = String(payload.doc_path ?? "");
  return {
    badge: level >= 1 && level <= 3 ? `H${level}` : "doc",
    badgeColor:
      LEVEL_COLOR[level] ?? "bg-zinc-100 text-zinc-700 border-zinc-200",
    title: sectionTitle || docPath || "—",
    breadcrumb: sectionPath,
    docPath,
  };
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

// 단일 docs collection (ai-service config COLLECTIONS=["docs"]). multi-collection 노출 X.
const COLLECTION = "docs";

// 직접 대화 답변의 ``` 코드펜스 분리 — 짝수 청크=텍스트, 홀수=코드(첫 줄 lang 힌트).
// 스트리밍 중 아직 안 닫힌 펜스도 마지막 홀수 청크 = 코드로 자연스럽게 표시됨.
type ChatSegment =
  | { kind: "text"; value: string }
  | { kind: "code"; lang: string; value: string };

function splitChatSegments(text: string): ChatSegment[] {
  const chunks = text.split("```");
  const out: ChatSegment[] = [];
  chunks.forEach((chunk, i) => {
    if (i % 2 === 0) {
      if (chunk) out.push({ kind: "text", value: chunk });
    } else {
      const nl = chunk.indexOf("\n");
      const lang = nl >= 0 ? chunk.slice(0, nl).trim() : "";
      const code = nl >= 0 ? chunk.slice(nl + 1) : chunk;
      out.push({ kind: "code", lang, value: code });
    }
  });
  return out;
}

// 코드블록 — monospace + 복사 버튼. (마크다운 풀파싱은 안 함 — 코드펜스만 최소 처리.)
function CodeBlock({ lang, code }: { lang: string; code: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard 미지원/권한 거부 — 조용히 무시.
    }
  };
  return (
    <div className="my-2 rounded-lg border border-zinc-700/60 bg-zinc-900 overflow-hidden">
      <div className="flex items-center justify-between px-3 py-1.5 bg-zinc-800/80 border-b border-zinc-700/60">
        <span className="font-mono text-[10px] text-zinc-400">{lang || "code"}</span>
        <button
          type="button"
          onClick={copy}
          className="inline-flex items-center gap-1 text-[10px] text-zinc-400 hover:text-zinc-100 transition"
        >
          {copied ? <Check size={12} /> : <Copy size={12} />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="p-3 overflow-x-auto text-[12px] leading-relaxed">
        <code className="font-mono text-zinc-100">{code}</code>
      </pre>
    </div>
  );
}

export function AskPanel() {
  const [mode, setMode] = useState<Mode>("chunk");
  const [query, setQuery] = useState("");
  const [running, setRunning] = useState(false);

  // 갈래2 문서 선택.
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [docsLoading, setDocsLoading] = useState(false);
  const [docsError, setDocsError] = useState<string | null>(null);
  const [selectedDocId, setSelectedDocId] = useState("");

  const [metadata, setMetadata] = useState<MetadataEvent | null>(null);
  // 갈래1 출처(청크 N개) / 갈래2 출처(문서 1개) — 모드별로 한쪽만 채워짐.
  const [citations, setCitations] = useState<Citation[]>([]);
  const [fulltextMeta, setFulltextMeta] = useState<FulltextCitationsEvent | null>(null);
  // [N] → 출처 id 역매핑. 갈래1=청크 id들 / 갈래2=[doc_id] 단일.
  const [chunksInContext, setChunksInContext] = useState<string[]>([]);
  const [answer, setAnswer] = useState("");
  const [done, setDone] = useState<DoneEvent | FulltextDoneEvent | ChatDoneEvent | null>(null);
  const [error, setError] = useState<ErrorEvent | null>(null);

  const startRef = useRef<number>(0);
  const [ttfb, setTtfb] = useState<number | null>(null);
  const [ttfc, setTtfc] = useState<number | null>(null);
  const [ttft, setTtft] = useState<number | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  // 출처 카드 DOM ref — 답변의 [N] 클릭 시 scrollIntoView 대상. 키 = 출처 id(청크 id / doc_id).
  const citeRefs = useRef<Map<string, HTMLLIElement | null>>(new Map());
  const [flashId, setFlashId] = useState<string | null>(null);

  // 전문읽기 모드 첫 진입 시 문서 목록 lazy 로드.
  // 의존성은 mode 만 — documents.length/docsLoading 을 넣으면 setDocsLoading(true) 가
  // effect 를 재실행해 cleanup 이 진행 중인 fetch 를 abort 하는 race 가 생긴다.
  useEffect(() => {
    if (mode !== "fulltext" || documents.length > 0) return;
    const ac = new AbortController();
    setDocsLoading(true);
    setDocsError(null);
    listDocuments(ac.signal)
      .then((docs) => {
        setDocuments(docs);
        // 문서가 하나면 자동 선택(선택 마찰 제거).
        if (docs.length === 1) setSelectedDocId(docs[0].doc_id);
      })
      .catch((e) => {
        if (!ac.signal.aborted) setDocsError(String(e instanceof Error ? e.message : e));
      })
      .finally(() => setDocsLoading(false));
    return () => ac.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

  const resetResults = () => {
    setMetadata(null);
    setCitations([]);
    setFulltextMeta(null);
    setChunksInContext([]);
    setAnswer("");
    setDone(null);
    setError(null);
    setTtfb(null);
    setTtfc(null);
    setTtft(null);
  };

  const switchMode = (next: Mode) => {
    if (next === mode || running) return;
    setMode(next);
    resetResults();
  };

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
    if (mode === "fulltext" && !selectedDocId) return;

    resetResults();
    setRunning(true);
    startRef.current = performance.now();
    const ac = new AbortController();
    abortRef.current = ac;

    try {
      if (mode === "chunk") {
        await askStream(
          { collection: COLLECTION, query, top_k: 5 },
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
      } else if (mode === "fulltext") {
        await fulltextAskStream(
          { doc_id: selectedDocId, query },
          {
            onMetadata: (d) => {
              setMetadata(d);
              setTtfb((t) => t ?? performance.now() - startRef.current);
            },
            onCitations: (d) => {
              setFulltextMeta(d);
              // [1] → 문서 카드 역매핑용 단일 키.
              setChunksInContext([d.doc_id]);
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
      } else {
        // 직접 대화 — RAG/출처 없음, system 프롬프트 없이 순수 입력.
        await chatStream(
          { messages: [{ role: "user", content: query }] },
          {
            onMetadata: (d) => {
              setMetadata(d);
              setTtfb((t) => t ?? performance.now() - startRef.current);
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
      }
    } catch (err) {
      console.warn("stream failed:", err);
    } finally {
      setRunning(false);
    }
  };

  const handleAbort = () => {
    abortRef.current?.abort();
    setRunning(false);
  };

  const fmtMs = (n: number | null) => (n === null ? "—" : `${n.toFixed(0)}ms`);

  const submitDisabled =
    running || !query.trim() || (mode === "fulltext" && !selectedDocId);

  return (
    <div className="h-full overflow-y-auto bg-gradient-to-br from-slate-50 to-zinc-50">
      <div className="max-w-4xl mx-auto px-8 py-8">
        {/* Header */}
        <div className="mb-6">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-900">
            질문하기
          </h2>
          <p className="text-sm text-zinc-500 mt-1">
            {mode === "chunk"
              ? "사내 문서에서 근거 청크를 검색해 답변합니다 · 출처 표시"
              : mode === "fulltext"
                ? "선택한 문서의 전문을 읽어 답변합니다 · 누락 0(정확성 우선)"
                : "문서 없이 LLM 과 직접 대화합니다 · 개발·코드 생성용"}
          </p>
        </div>

        {/* Form */}
        <form
          onSubmit={handleSubmit}
          className="mb-6 bg-white rounded-xl border border-zinc-200/70 shadow-card p-5 space-y-4"
        >
          {/* Mode toggle */}
          <div className="inline-flex rounded-lg border border-zinc-200 bg-zinc-50 p-0.5">
            <button
              type="button"
              onClick={() => switchMode("chunk")}
              disabled={running}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition disabled:cursor-not-allowed ${
                mode === "chunk"
                  ? "bg-white text-brand-700 shadow-sm"
                  : "text-zinc-500 hover:text-zinc-700"
              }`}
            >
              <Layers size={14} />
              청크 검색
            </button>
            <button
              type="button"
              onClick={() => switchMode("fulltext")}
              disabled={running}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition disabled:cursor-not-allowed ${
                mode === "fulltext"
                  ? "bg-white text-brand-700 shadow-sm"
                  : "text-zinc-500 hover:text-zinc-700"
              }`}
            >
              <FileText size={14} />
              문서 전문읽기
            </button>
            <button
              type="button"
              onClick={() => switchMode("chat")}
              disabled={running}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition disabled:cursor-not-allowed ${
                mode === "chat"
                  ? "bg-white text-brand-700 shadow-sm"
                  : "text-zinc-500 hover:text-zinc-700"
              }`}
            >
              <MessageSquare size={14} />
              직접 대화
            </button>
          </div>

          {/* 갈래2 — 문서 선택 */}
          {mode === "fulltext" && (
            <div>
              <label className="block text-xs font-medium text-zinc-700 mb-1.5">
                문서
              </label>
              {docsLoading ? (
                <div className="flex items-center gap-2 text-xs text-zinc-500 px-3 py-2">
                  <Loader2 size={14} className="animate-spin" />
                  문서 목록 불러오는 중…
                </div>
              ) : docsError ? (
                <div className="text-xs text-rose-600 px-3 py-2">
                  목록 로드 실패: {docsError}
                </div>
              ) : documents.length === 0 ? (
                <div className="text-xs text-zinc-500 px-3 py-2">
                  저장소에 문서가 없습니다 (data/docs).
                </div>
              ) : (
                <select
                  value={selectedDocId}
                  onChange={(e) => setSelectedDocId(e.target.value)}
                  disabled={running}
                  className="w-full px-3 py-2 text-sm bg-zinc-50 border border-zinc-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition"
                >
                  <option value="" disabled>
                    문서를 선택하세요
                  </option>
                  {documents.map((d) => (
                    <option key={d.doc_id} value={d.doc_id}>
                      {d.title} ({d.token_count.toLocaleString()} tokens)
                    </option>
                  ))}
                </select>
              )}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-zinc-700 mb-1.5">
              질문
            </label>
            <textarea
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              rows={3}
              className="w-full px-3 py-2 text-sm bg-zinc-50 border border-zinc-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition resize-none"
              placeholder="휴가 신청은 어떻게 하나요?"
              disabled={running}
            />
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
              disabled={submitDisabled}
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

        {/* 갈래1 출처 — 청크 카드 N개 */}
        {mode === "chunk" && citations.length > 0 && (
          <div className="mb-6 animate-fade-in">
            <div className="flex items-center gap-2 mb-2.5">
              <Quote size={14} className="text-brand-600" />
              <h3 className="text-sm font-semibold text-zinc-800">출처</h3>
              <span className="text-xs text-zinc-500">
                {citations.length}건 검색 · {chunksInContext.length}건 참조
              </span>
            </div>
            <ol className="space-y-2">
              {citations.map((c) => {
                // [N] 번호 = chunks_in_context 기준 (out-of-context 는 dash) — schemas/ask.py 주석 명시.
                const ctxIdx = chunksInContext.indexOf(c.id);
                const inCtx = ctxIdx >= 0;
                const view = citationView(c.payload);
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
                    {/* row 1: [N] · heading 배지 · 섹션 제목 · score */}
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
                        className={`font-medium truncate flex-1 ${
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

                    {/* row 2: 섹션 위계 breadcrumb + 문서 경로 */}
                    {(view.breadcrumb || view.docPath) && (
                      <div className="text-[10px] text-zinc-500 truncate mb-1.5">
                        {view.docPath && (
                          <span className="font-mono">{view.docPath}</span>
                        )}
                        {view.breadcrumb && (
                          <span className="text-zinc-400">
                            {view.docPath ? " · " : ""}
                            {view.breadcrumb}
                          </span>
                        )}
                      </div>
                    )}

                    {/* row 3: 본문 미리보기 */}
                    <div className={`line-clamp-2 text-[11px] leading-relaxed ${inCtx ? "text-zinc-700" : "text-zinc-400"}`}>
                      {c.text}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        )}

        {/* 갈래2 출처 — 문서 1개 카드 (fits=false 면 거부 안내) */}
        {mode === "fulltext" && fulltextMeta && (
          <div className="mb-6 animate-fade-in">
            <div className="flex items-center gap-2 mb-2.5">
              <Quote size={14} className="text-brand-600" />
              <h3 className="text-sm font-semibold text-zinc-800">출처</h3>
              <span className="text-xs text-zinc-500">문서 전문</span>
            </div>
            <ol>
              <li
                ref={(el) => {
                  citeRefs.current.set(fulltextMeta.doc_id, el);
                }}
                className={`scroll-mt-4 px-4 py-3 rounded-lg border text-xs transition ${
                  fulltextMeta.fits
                    ? "bg-white border-brand-200 shadow-card"
                    : "bg-amber-50 border-amber-200"
                } ${flashId === fulltextMeta.doc_id ? "ring-2 ring-brand-500 ring-offset-1" : ""}`}
              >
                <div className="flex items-center gap-2 mb-1">
                  <span
                    className={`font-mono font-semibold w-6 shrink-0 ${
                      fulltextMeta.fits ? "text-brand-700" : "text-amber-600"
                    }`}
                  >
                    {fulltextMeta.fits ? "[1]" : "—"}
                  </span>
                  <span
                    className={`px-1.5 py-0.5 rounded border text-[10px] font-medium shrink-0 ${
                      fulltextMeta.fits
                        ? "bg-indigo-50 text-indigo-700 border-indigo-200"
                        : "bg-amber-100 text-amber-700 border-amber-300"
                    }`}
                  >
                    {fulltextMeta.fits ? "전문" : "초과"}
                  </span>
                  <span className="font-medium truncate flex-1 text-zinc-800" title={fulltextMeta.title}>
                    {fulltextMeta.title}
                  </span>
                  <span className="font-mono text-[10px] text-zinc-400 shrink-0">
                    {fulltextMeta.context_token_count.toLocaleString()} /{" "}
                    {fulltextMeta.context_budget.toLocaleString()} tok
                  </span>
                </div>
                <div className="text-[10px] text-zinc-500 truncate">
                  <span className="font-mono">{fulltextMeta.doc_id}</span>
                </div>
                {!fulltextMeta.fits && (
                  <div className="text-[11px] text-amber-700 mt-1.5">
                    전문이 컨텍스트 한도를 초과해 읽을 수 없습니다. 청크 검색(갈래1) 또는 더 큰 컨텍스트 모델을 사용하세요.
                  </div>
                )}
              </li>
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
              <h3 className="text-sm font-semibold text-zinc-800">답변</h3>
            </div>
            <div className="bg-white rounded-xl border border-zinc-200/70 shadow-card p-5">
              {mode === "chat" ? (
                // 직접 대화 — 코드펜스를 monospace 블록으로, 나머지는 plain 텍스트.
                <div className="text-sm leading-relaxed text-zinc-800">
                  {splitChatSegments(answer).map((seg, idx) =>
                    seg.kind === "text" ? (
                      <span key={idx} className="whitespace-pre-wrap">
                        {seg.value}
                      </span>
                    ) : (
                      <CodeBlock key={idx} lang={seg.lang} code={seg.value} />
                    ),
                  )}
                  {running && (
                    <span className="inline-block w-1.5 h-4 align-middle ml-0.5 bg-brand-500 animate-pulse-soft" />
                  )}
                </div>
              ) : (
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
              )}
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
