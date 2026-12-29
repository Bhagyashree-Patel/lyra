import { useState, useSyncExternalStore } from "react";
import { ChevronDown, Globe, Laptop, Sparkles } from "lucide-react";

export type ToolMode = "auto" | "chat" | "research";
const key = "lyra.localOnly";
function subscribe(update: () => void) {
  window.addEventListener("storage", update);
  return () => window.removeEventListener("storage", update);
}
function localOnly() {
  try { return localStorage.getItem(key) === "true"; }
  catch { return true; }
}

// Local only is a privacy preference. A forced web search applies to one question.
export function useToolMode() {
  const offline = useSyncExternalStore(subscribe, localOnly, () => true);
  const [force, setForce] = useState(false);
  const mode: ToolMode = force ? "research" : offline ? "chat" : "auto";
  function change(next: ToolMode) {
    if (next === "research") { setForce(true); return; }
    try { localStorage.setItem(key, String(next === "chat")); }
    catch { return; }
    window.dispatchEvent(new Event("storage"));
    setForce(false);
  }
  return [mode, change] as const;
}

export default function ResearchSwitch({mode, onChange, disabled}: {
  mode: ToolMode; onChange: (mode: ToolMode) => void; disabled?: boolean;
}) {
  const Icon = mode === "auto" ? Sparkles : mode === "chat" ? Laptop : Globe;
  return <label className="relative inline-flex items-center rounded-full bg-[#ecf4ef] text-sm font-medium text-primary">
    <Icon className="absolute left-3 pointer-events-none" size={15}/>
    <select aria-label="Tool mode" value={mode} disabled={disabled}
      className="appearance-none rounded-full bg-transparent py-2 pl-8 pr-7 cursor-pointer disabled:opacity-60"
      onChange={event => onChange(event.target.value as ToolMode)}>
      <option value="auto">Auto</option>
      <option value="chat">Local only</option>
      <option value="research">Research</option>
    </select>
    <ChevronDown size={14} className="absolute right-2 pointer-events-none"/>
  </label>;
}
