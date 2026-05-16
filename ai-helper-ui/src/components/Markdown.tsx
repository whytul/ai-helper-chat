import ReactMarkdown from "react-markdown";
import { Mermaid } from "./Mermaid";

interface MarkdownProps {
  source: string;
}

/**
 * markdown render — `mermaid` 코드 블록은 Mermaid.tsx 가 SVG 로 렌더.
 * `.markdown-body` 스타일은 index.css 에서 정의 (모던 typography + 코드 highlight).
 */
export function Markdown({ source }: MarkdownProps) {
  return (
    <div className="markdown-body">
      <ReactMarkdown
        components={{
          code({ className, children, ...props }) {
            const match = /language-(\w+)/.exec(className ?? "");
            const lang = match?.[1];
            const content = String(children).replace(/\n$/, "");

            if (lang === "mermaid") {
              return <Mermaid source={content} />;
            }

            return (
              <code className={className} {...props}>
                {children}
              </code>
            );
          },
        }}
      >
        {source}
      </ReactMarkdown>
    </div>
  );
}
