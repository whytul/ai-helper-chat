import { Sparkles } from "lucide-react";
import { AskPanel } from "./components/AskPanel";

function App() {
  return (
    <div className="flex flex-col h-full bg-gray-50">
      {/* Header */}
      <header className="shrink-0 bg-zinc-950 text-zinc-100 px-6 py-3.5 flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-500 to-brand-700 flex items-center justify-center shadow-lg shadow-brand-900/40">
          <Sparkles className="text-white" size={16} />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-tight leading-tight">
            ai-helper
          </h1>
          <p className="text-[11px] text-zinc-500 leading-tight">
            사내 문서 RAG 챗봇
          </p>
        </div>
      </header>

      <main className="flex-1 overflow-hidden">
        <AskPanel />
      </main>
    </div>
  );
}

export default App;
