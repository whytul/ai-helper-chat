import { useRef, useState } from "react";
import { askStream } from "../lib/api";
import type {
  Citation,
  DoneEvent,
  ErrorEvent,
  MetadataEvent,
} from "../lib/types";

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

  // first-byte timestamp
  const startRef = useRef<number>(0);
  const [ttfb, setTtfb] = useState<number | null>(null);
  const [ttfc, setTtfc] = useState<number | null>(null);
  const [ttft, setTtft] = useState<number | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (running || !query.trim()) return;

    // reset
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
      // already pushed to onerror — 추가 표시 안 함
      console.warn("askStream failed:", err);
    } finally {
      setRunning(false);
    }
  };

  const handleAbort = () => {
    abortRef.current?.abort();
    setRunning(false);
  };

  return (
    <div className="p-6 h-full overflow-y-auto">
      <h2 className="text-xl font-semibold mb-4">Ask (RAG) — SSE</h2>

      {/* Form */}
      <form onSubmit={handleSubmit} className="mb-6 space-y-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Collection
          </label>
          <input
            type="text"
            value={collection}
            onChange={(e) => setCollection(e.target.value)}
            className="mt-1 w-full px-3 py-2 border border-gray-300 rounded focus:ring focus:ring-blue-200"
            disabled={running}
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Query
          </label>
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            rows={3}
            className="mt-1 w-full px-3 py-2 border border-gray-300 rounded focus:ring focus:ring-blue-200"
            placeholder="사용자 생성 메서드는 어디에 있나요?"
            disabled={running}
          />
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={running || !query.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded disabled:bg-gray-300"
          >
            {running ? "Streaming..." : "Submit"}
          </button>
          {running && (
            <button
              type="button"
              onClick={handleAbort}
              className="px-4 py-2 bg-red-600 text-white rounded"
            >
              Abort
            </button>
          )}
        </div>
      </form>

      {/* Metadata */}
      {metadata && (
        <div className="mb-4 text-xs text-gray-500 flex gap-4">
          <span>
            model: <code className="bg-gray-100 px-1">{metadata.model}</code>
          </span>
          <span>
            collection:{" "}
            <code className="bg-gray-100 px-1">{metadata.collection}</code>
          </span>
          {ttfb !== null && <span>TTFB {ttfb.toFixed(0)}ms</span>}
          {ttfc !== null && <span>TTFC {ttfc.toFixed(0)}ms</span>}
          {ttft !== null && <span>TTFT {ttft.toFixed(0)}ms</span>}
        </div>
      )}

      {/* Citations */}
      {citations.length > 0 && (
        <div className="mb-4 border border-gray-200 rounded p-3 bg-gray-50">
          <div className="text-sm font-semibold mb-2">
            Citations ({citations.length}{" "}
            <span className="font-normal text-gray-500">
              · in-context: {chunksInContext.length}
            </span>
            )
          </div>
          <ol className="text-xs space-y-2">
            {citations.map((c, i) => {
              const inCtx = chunksInContext.includes(c.id);
              return (
                <li
                  key={c.id}
                  className={`p-2 rounded ${
                    inCtx
                      ? "bg-white border border-blue-200"
                      : "bg-gray-100 text-gray-400 line-through"
                  }`}
                >
                  <div className="flex gap-2">
                    <span className="font-mono text-blue-600">[{i + 1}]</span>
                    <span className="font-mono text-gray-500">
                      {c.id} · score={c.score.toFixed(3)}
                    </span>
                  </div>
                  <div className="mt-1 line-clamp-2">{c.text}</div>
                </li>
              );
            })}
          </ol>
        </div>
      )}

      {/* Answer */}
      {answer && (
        <div className="mb-4 border border-gray-200 rounded p-4 bg-white">
          <div className="text-sm font-semibold mb-2">Answer</div>
          <div className="text-sm whitespace-pre-wrap leading-relaxed">
            {answer}
            {running && (
              <span className="inline-block w-2 h-4 bg-blue-500 ml-1 animate-pulse" />
            )}
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="mb-4 border border-red-300 bg-red-50 p-3 rounded text-sm">
          <div className="text-red-700 font-semibold">
            Error: {error.code}
          </div>
          <div className="text-red-900 mt-1">{error.message}</div>
          {error.partial_response && (
            <details className="mt-2">
              <summary className="text-xs cursor-pointer text-red-700">
                Partial response
              </summary>
              <pre className="text-xs bg-white p-2 mt-1 whitespace-pre-wrap">
                {error.partial_response}
              </pre>
            </details>
          )}
        </div>
      )}

      {/* Done metadata */}
      {done && (
        <div className="mt-4 text-xs text-gray-500 border-t pt-3">
          <div className="font-semibold mb-1">Done</div>
          <pre className="bg-gray-50 p-2 rounded overflow-auto">
            {JSON.stringify(done.generation_metadata, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
