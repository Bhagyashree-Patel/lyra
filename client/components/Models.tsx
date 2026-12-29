"use client";

import { useEffect, useState } from "react";
import api from "@/lib/api";

type Models = {
  installed: string[];
  catalog: string[];
  selected: string;
  progress: {active: boolean; model?: string; status: string; percent: number | null};
};

export default function ModelPicker({ refresh }: {refresh: () => void}) {
  const [models, setModels] = useState<Models>();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  useEffect(() => {
    let live = true;
    const load = async () => {
      try {
        const {data} = await api.get<Models>("/local/models");
        if (live) setModels(data);
      } catch { if (live) setError("Cannot reach Ollama. Is Docker running?"); }
    };
    load();
    const timer = setInterval(load, 2500);
    return () => {live = false; clearInterval(timer);};
  }, []);

  async function change(model: string, installed: boolean) {
    setPending(true);
    setError("");
    try {
      await api.post("/local/models/" + (installed ? "select" : "install"), {model});
      setModels((await api.get("/local/models")).data);
      refresh();
    } catch { setError("Could not update the model. Check Ollama and try again."); }
    finally { setPending(false); }
  }

  const progress = models?.progress;
  return <section className="mt-4 rounded-2xl border bg-white px-5 py-4 text-sm">
    <h2 className="font-sans font-semibold">Local models</h2>
    <p className="text-xs text-slate-600 my-2">Smaller models need less memory. Installing downloads weights to this computer.</p>
    {error && <p role="alert">{error}</p>}
    {progress?.status && <p role="status" className="text-primary py-2">{progress.model} · {progress.status} {progress.percent != null && progress.percent + "%"}</p>}
    {models && Array.from(new Set([...models.installed, ...models.catalog])).map(name => {
      const installed = models.installed.includes(name);
      const current = installed && models.selected === name;
      return <div key={name} className="flex justify-between items-center py-2 border-t">
        <span className="font-mono text-xs break-all">{name}</span>
        <button disabled={pending || current || progress?.active} className="rounded-full bg-[#ecf4ef] px-4 py-2 text-primary disabled:opacity-60"
          onClick={() => change(name, installed)}>{current ? "In use" : installed ? "Use" : "Install"}</button>
      </div>;
    })}
  </section>;
}
