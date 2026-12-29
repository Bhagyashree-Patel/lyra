"use client";
import ResearchSwitch, { useToolMode } from "@/components/ResearchSwitch";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowUp, Loader2, ArrowUpRight, ChevronDown } from "lucide-react";
import { local } from "@/lib/supabase";
import api, { researchApi } from "@/lib/api";
import { isAxiosError } from "axios";

import ModelPicker from "@/components/Models";

type Device = { progress?: {active:boolean; status:string; percent:number|null}; online: boolean; companion?: boolean; model: string | null };
const ideas = [
  "Explain why cities stay warm at night.",
  "Compare sodium-ion and lithium-ion batteries with sources.",
  "What evidence supports a four-day workweek?",
];

export default function Dashboard() {
  const router = useRouter();
  const input = useRef<HTMLTextAreaElement>(null);
  const [device, setDevice] = useState<Device>();
  const [mode, setMode] = useToolMode();
  const [depth, setDepth] = useState("quick");
  const [showModels, setShowModels] = useState(false);
  const [revision, setRevision] = useState(0);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const companion = await api.get<Device>(local ? "/local/status" : "/companion/");
        if (!active) return;
        setDevice(companion.data);
        setOffline(false);
      } catch { if (active) setOffline(true); }
    }
    refresh();
    const timer = setInterval(refresh, 3000);
    return () => { active = false; clearInterval(timer); };
  }, [revision]);

  const ready = device?.online && !busy && !offline && query.trim().length > 0;
  async function start() {
    if (!ready) return;
    setBusy(true);
    setError("");
    try {
      const session = await researchApi.startSession(query.trim(), mode, mode === "research" ? depth : "quick");
      router.push("/dashboard/research/" + session.session_id);
    } catch (e) {
      setError(isAxiosError(e) && typeof e.response?.data?.detail === "string" ? e.response.data.detail : "Could not start research. Please try again.");
      setBusy(false);
    }
  }

  return <div className="mx-auto max-w-[46rem] px-5 pt-[clamp(3rem,15dvh,10rem)] pb-10">
    <h1 className="font-heading text-center text-[clamp(2.25rem,5vw,3.5rem)] tracking-[-.045em] leading-[1.1] text-balance">What’s on your mind?</h1>
    <p className="mt-4 mb-8 text-center text-slate-600 text-sm sm:text-base text-balance">Chat with a local model or research a question on the web.</p>
    <div className="rounded-3xl border border-[#ccdbd1] bg-white p-4 sm:p-5 shadow-[0_12px_38px_-20px_#20564350] focus-within:ring-2 ring-primary/25">
      <textarea ref={input} aria-label="Question" rows={3} maxLength={4000} value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => {
        if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); start(); }
      }} placeholder="Type your question…" className="w-full resize-none outline-none text-lg placeholder:text-slate-400"/>
      <div className="flex flex-wrap justify-between items-center gap-2">
        <div className="flex gap-2 items-center">
          <ResearchSwitch mode={mode} onChange={setMode}/>
          {mode === "research" && <select aria-label="Research depth" className="bg-transparent text-sm py-2" value={depth} onChange={e => setDepth(e.target.value)}>
            <option value="quick">Quick</option><option value="deep">Deep</option>
          </select>}
        </div>
        <button onClick={start} disabled={!ready} className="flex gap-2 items-center rounded-full bg-primary hover:enabled:bg-foreground text-white text-sm font-medium px-5 py-3 disabled:opacity-50">Ask {busy ? <Loader2 size={16} className="animate-spin"/> : <ArrowUp size={16}/>}</button>
      </div>
    </div>
    <p className="mt-3 text-xs text-center text-slate-600 leading-5">
      {mode === "auto" ? "Lyra searches the web when needed. Choose Local only for private questions." : mode === "chat" ? "Local chat only. No web searches." : depth === "deep" ? "Web research with a second search when evidence is missing." : "Search the web and check the answer against retrieved sources."}
    </p>
    {(offline || error) && <p role="alert" className="text-destructive text-sm mt-4">{offline ? "Unable to reach Lyra. Reconnecting…" : error}</p>}
    {!offline && <p role="status" title={device?.model ?? undefined} className="mt-4 flex items-center justify-center gap-2 text-xs leading-5 text-slate-600">
      <span className={`size-2 shrink-0 rounded-full ${device?.online ? "bg-emerald-600" : "bg-amber-500 animate-pulse"}`}/>
      {!device ? "Checking the model…" : device.online
        ? device.companion || !local ? "Mac companion · " + device.model : "Ollama ready · History saved on this device"
        : local ? device.progress?.active ? "Downloading model " + (device.progress.percent != null ? device.progress.percent + "%" : "…") : device.progress?.status || "Waiting for Ollama…" : "Open Lyra Companion and connect your model."}
      {local && !device?.companion && <button className="inline-flex items-center text-primary font-medium shrink-0" aria-expanded={showModels} onClick={() => setShowModels(!showModels)}>{device?.model || "Models"}<ChevronDown size={14}/></button>}
    </p>}
    {showModels && !device?.companion && <ModelPicker refresh={() => setRevision(n => n + 1)}/>}
    {!query && !showModels && <div className="mt-10 sm:mx-4">
      <h2 className="text-sm font-sans font-medium text-slate-600 mb-2">Try a question</h2>
      {ideas.map(idea => <button key={idea} onClick={() => {setQuery(idea); input.current?.focus();}} className="w-full flex justify-between items-center gap-3 py-3 text-sm sm:text-base text-left border-b border-foreground/10 last:border-0 hover:text-primary">
        {idea}<ArrowUpRight className="shrink-0 text-primary" size={16}/>
      </button>)}
    </div>}
    {!local && <p className="mt-8 text-center text-xs text-slate-600">This hosted workspace saves messages online.</p>}
  </div>;
}
