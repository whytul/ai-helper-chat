type Panel = "ask" | "erd";

interface SidebarProps {
  active: Panel;
  onSelect: (panel: Panel) => void;
}

interface MenuItem {
  id: Panel;
  label: string;
  description: string;
}

const MENU: MenuItem[] = [
  { id: "ask", label: "Ask (RAG)", description: "단순 RAG — SSE 스트리밍" },
  { id: "erd", label: "ERD", description: "JPA → Mermaid erDiagram" },
];

export function Sidebar({ active, onSelect }: SidebarProps) {
  return (
    <aside className="w-64 bg-gray-900 text-gray-100 flex flex-col h-full">
      <div className="px-4 py-5 border-b border-gray-800">
        <h1 className="text-lg font-semibold">ai-helper</h1>
        <p className="text-xs text-gray-400 mt-1">SI LLM Platform · W16 UI MVP</p>
      </div>
      <nav className="flex-1 overflow-y-auto py-2">
        {MENU.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelect(item.id)}
            className={`w-full text-left px-4 py-3 transition ${
              active === item.id
                ? "bg-blue-600 text-white"
                : "hover:bg-gray-800 text-gray-200"
            }`}
          >
            <div className="font-medium">{item.label}</div>
            <div
              className={`text-xs mt-0.5 ${
                active === item.id ? "text-blue-100" : "text-gray-400"
              }`}
            >
              {item.description}
            </div>
          </button>
        ))}
      </nav>
      <div className="px-4 py-3 border-t border-gray-800 text-xs text-gray-500">
        <div>D11 SSE · W9 Mermaid</div>
        <div className="mt-1">Phase 2: 13 endpoint 확장</div>
      </div>
    </aside>
  );
}

export type { Panel };
