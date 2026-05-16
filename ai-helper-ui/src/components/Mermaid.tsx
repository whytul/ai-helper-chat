import { useEffect, useRef, useState } from "react";
import mermaid from "mermaid";

mermaid.initialize({
  startOnLoad: false,
  theme: "default",
  securityLevel: "strict",
});

interface MermaidProps {
  source: string;
}

/**
 * Mermaid 코드 블록 → SVG 렌더. parse 실패 시 raw source 보존 + 에러 메시지 표시.
 */
export function Mermaid({ source }: MermaidProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [svg, setSvg] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    const id = `mermaid-${Math.random().toString(36).slice(2, 11)}`;
    mermaid
      .render(id, source)
      .then(({ svg }) => {
        if (!cancelled) {
          setSvg(svg);
          setError(null);
        }
      })
      .catch((e) => {
        if (!cancelled) {
          setError(String(e.message ?? e));
          setSvg("");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [source]);

  if (error) {
    return (
      <div className="border border-red-300 bg-red-50 p-3 rounded text-sm">
        <div className="text-red-700 font-semibold mb-2">
          Mermaid render error
        </div>
        <pre className="text-xs text-red-900 whitespace-pre-wrap">{error}</pre>
        <details className="mt-2">
          <summary className="text-xs cursor-pointer">source</summary>
          <pre className="text-xs bg-white p-2 mt-1 overflow-auto">{source}</pre>
        </details>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="mermaid-container my-4 flex justify-center"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}
