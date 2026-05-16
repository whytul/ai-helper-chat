import { useRef, useState } from "react";
import { AlertCircle, Info, Loader2, Network, Play } from "lucide-react";
import { generateErd } from "../lib/api";
import type { SpecErdResponse } from "../lib/types";
import { Markdown } from "./Markdown";

const SAMPLE = `package com.example.user;

import jakarta.persistence.*;

@Entity
@Table(name = "users")
public class User {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 200)
    private String email;
}
`;

export function ErdPanel() {
  const [source, setSource] = useState(SAMPLE);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<SpecErdResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState<number | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (running) return;
    setRunning(true);
    setResult(null);
    setError(null);

    const start = performance.now();
    const ac = new AbortController();
    abortRef.current = ac;

    try {
      const sources = source
        .split(/\n---\n/g)
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await generateErd({ java_sources: sources }, ac.signal);
      setElapsed(performance.now() - start);
      setResult(res);
    } catch (err) {
      setElapsed(performance.now() - start);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-gradient-to-br from-slate-50 to-zinc-50">
      <div className="max-w-5xl mx-auto px-8 py-8">
        {/* Header */}
        <div className="mb-6">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-900">
            ERD
          </h2>
          <p className="text-sm text-zinc-500 mt-1">
            JPA Entity → Mermaid erDiagram · Crow's foot · bidirectional dedup
          </p>
        </div>

        {/* MVP scope 안내 — 사용자 가치 검증 단계 헷갈림 방지. MyBatis ERD 는 Phase 2 별 매듭(DDL/resultMap/JOIN). */}
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          <Info size={14} className="mt-0.5 shrink-0" />
          <div>
            <strong className="font-semibold">MVP 안내</strong> — 현재 ERD 는{" "}
            <code className="font-mono text-[11px] bg-white/60 px-1 rounded">@Entity</code>{" "}
            (JPA) 만 지원합니다. MyBatis (DDL/resultMap/JOIN 기반) ERD 는 Phase 2 매듭에서 추가 예정.
          </div>
        </div>

        {/* Form */}
        <form
          onSubmit={handleSubmit}
          className="mb-6 bg-white rounded-xl border border-zinc-200/70 shadow-card p-5"
        >
          <label className="block text-xs font-medium text-zinc-700 mb-1.5">
            Java sources
            <span className="ml-2 font-normal text-zinc-400">
              multi-file 시{" "}
              <code className="text-[10px] bg-zinc-100 text-brand-700 px-1 py-0.5 rounded">
                ---
              </code>{" "}
              로 구분
            </span>
          </label>
          <textarea
            value={source}
            onChange={(e) => setSource(e.target.value)}
            rows={14}
            className="w-full px-3 py-2.5 text-xs font-mono bg-zinc-50 border border-zinc-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition resize-none"
            disabled={running}
          />
          <div className="flex items-center justify-between mt-4">
            <div className="text-xs text-zinc-500">
              {elapsed !== null && (
                <span className="inline-flex items-center gap-1.5 px-2 py-1 bg-zinc-100 rounded-full font-mono">
                  elapsed {(elapsed / 1000).toFixed(2)}s
                </span>
              )}
            </div>
            <button
              type="submit"
              disabled={running}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-white bg-brand-600 hover:bg-brand-700 disabled:bg-zinc-300 disabled:cursor-not-allowed rounded-lg shadow-sm transition"
            >
              {running ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  Generating
                </>
              ) : (
                <>
                  <Play size={16} />
                  Generate ERD
                </>
              )}
            </button>
          </div>
        </form>

        {/* Error */}
        {error && (
          <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 animate-fade-in">
            <div className="flex items-start gap-2.5">
              <AlertCircle size={18} className="text-rose-600 mt-0.5" />
              <div className="flex-1">
                <div className="text-sm font-semibold text-rose-900">Error</div>
                <pre className="text-xs text-rose-800 mt-1 whitespace-pre-wrap font-mono">
                  {error}
                </pre>
              </div>
            </div>
          </div>
        )}

        {/* Result */}
        {result && (
          <>
            {/* Meta chips */}
            <div className="mb-4 flex flex-wrap gap-2 text-[11px] animate-fade-in">
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white border border-zinc-200 text-zinc-600">
                <span className="font-mono text-zinc-500">llm_calls</span>
                <span className="font-mono font-medium">
                  {result.generation_metadata.llm_calls}
                </span>
              </span>
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white border border-zinc-200 text-zinc-600">
                <span className="font-mono text-zinc-500">backend_calls</span>
                <span className="font-mono font-medium">
                  {result.generation_metadata.backend_calls}
                </span>
              </span>
              {result.generation_metadata.llm_fallback_used && (
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-700">
                  <AlertCircle size={11} />
                  llm_fallback_used
                </span>
              )}
            </div>

            {/* Markdown + Mermaid */}
            <div className="bg-white rounded-xl border border-zinc-200/70 shadow-card overflow-hidden animate-fade-in">
              <div className="px-5 py-3 border-b border-zinc-100 flex items-center gap-2">
                <Network size={14} className="text-brand-600" />
                <span className="text-sm font-semibold text-zinc-800">
                  Generated ERD
                </span>
              </div>
              <div className="px-5 py-4">
                <Markdown source={result.markdown} />
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
