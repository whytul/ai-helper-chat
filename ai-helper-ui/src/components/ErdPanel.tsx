import { useRef, useState } from "react";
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
    <div className="p-6 h-full overflow-y-auto">
      <h2 className="text-xl font-semibold mb-4">ERD — JPA → Mermaid</h2>

      <form onSubmit={handleSubmit} className="mb-6 space-y-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Java sources (구분자{" "}
            <code className="text-xs bg-gray-100 px-1">---</code>{" "}
            로 multi-file)
          </label>
          <textarea
            value={source}
            onChange={(e) => setSource(e.target.value)}
            rows={14}
            className="mt-1 w-full px-3 py-2 border border-gray-300 rounded font-mono text-xs"
            disabled={running}
          />
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={running}
            className="px-4 py-2 bg-blue-600 text-white rounded disabled:bg-gray-300"
          >
            {running ? "Generating..." : "Generate ERD"}
          </button>
          {elapsed !== null && (
            <span className="self-center text-xs text-gray-500">
              elapsed {(elapsed / 1000).toFixed(2)}s
            </span>
          )}
        </div>
      </form>

      {error && (
        <div className="mb-4 border border-red-300 bg-red-50 p-3 rounded text-sm">
          <div className="text-red-700 font-semibold">Error</div>
          <pre className="text-xs text-red-900 mt-1 whitespace-pre-wrap">
            {error}
          </pre>
        </div>
      )}

      {result && (
        <>
          <div className="mb-4 text-xs text-gray-500 flex gap-4">
            <span>llm_calls: {result.generation_metadata.llm_calls}</span>
            <span>backend_calls: {result.generation_metadata.backend_calls}</span>
            {result.generation_metadata.llm_fallback_used && (
              <span className="text-amber-600">⚠ llm_fallback_used</span>
            )}
          </div>
          <div className="border border-gray-200 rounded p-4 bg-white">
            <Markdown source={result.markdown} />
          </div>
        </>
      )}
    </div>
  );
}
