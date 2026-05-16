import { MessagesSquare, Network, Sparkles } from "lucide-react";

type Panel = "ask" | "erd";

interface SidebarProps {
  active: Panel;
  onSelect: (panel: Panel) => void;
}

interface MenuItem {
  id: Panel;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string; size?: number }>;
}

const MENU: MenuItem[] = [
  {
    id: "ask",
    label: "Ask",
    description: "단순 RAG · SSE 스트리밍",
    icon: MessagesSquare,
  },
  {
    id: "erd",
    label: "ERD",
    description: "JPA → Mermaid",
    icon: Network,
  },
];

export function Sidebar({ active, onSelect }: SidebarProps) {
  return (
    <aside className="w-72 bg-zinc-950 text-zinc-100 flex flex-col h-full">
      {/* Brand */}
      <div className="px-6 py-6 border-b border-zinc-900/80">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-brand-500 to-brand-700 flex items-center justify-center shadow-lg shadow-brand-900/40">
            <Sparkles className="text-white" size={18} />
          </div>
          <div>
            <h1 className="text-base font-semibold tracking-tight">ai-helper</h1>
            <p className="text-[11px] text-zinc-500 leading-tight">
              SI LLM platform
            </p>
          </div>
        </div>
      </div>

      {/* Menu */}
      <nav className="flex-1 overflow-y-auto py-4 px-3">
        <div className="text-[10px] uppercase tracking-wider text-zinc-500 px-3 mb-2 font-medium">
          Endpoints
        </div>
        {MENU.map((item) => {
          const Icon = item.icon;
          const isActive = active === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect(item.id)}
              className={`group w-full flex items-start gap-3 px-3 py-2.5 rounded-lg text-left transition-all duration-150 ${
                isActive
                  ? "bg-brand-600/20 text-white"
                  : "text-zinc-400 hover:bg-zinc-900/80 hover:text-zinc-100"
              }`}
            >
              <Icon
                size={18}
                className={`mt-0.5 transition-colors ${
                  isActive
                    ? "text-brand-400"
                    : "text-zinc-500 group-hover:text-zinc-300"
                }`}
              />
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium">{item.label}</div>
                <div
                  className={`text-[11px] mt-0.5 leading-tight ${
                    isActive ? "text-brand-200/80" : "text-zinc-500"
                  }`}
                >
                  {item.description}
                </div>
              </div>
              {isActive && (
                <div className="w-1 h-6 rounded-full bg-brand-400 mt-1" />
              )}
            </button>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="px-6 py-4 border-t border-zinc-900/80 text-[11px] text-zinc-500 space-y-1">
        <div className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>W16 UI MVP · D11 SSE</span>
        </div>
        <div className="text-zinc-600">
          Phase 2 · 13 endpoint 확장 예정
        </div>
      </div>
    </aside>
  );
}

export type { Panel };
