import { useState } from "react";
import { AskPanel } from "./components/AskPanel";
import { ErdPanel } from "./components/ErdPanel";
import { Sidebar, type Panel } from "./components/Sidebar";

function App() {
  const [panel, setPanel] = useState<Panel>("ask");

  return (
    <div className="flex h-full bg-gray-50">
      <Sidebar active={panel} onSelect={setPanel} />
      <main className="flex-1 overflow-hidden">
        {panel === "ask" && <AskPanel />}
        {panel === "erd" && <ErdPanel />}
      </main>
    </div>
  );
}

export default App;
