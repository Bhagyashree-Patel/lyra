"use client";

import { useState } from "react";
import { ArrowUpRight, Check, Copy, Download } from "lucide-react";

const command = "docker compose up --build";

export function Install() {
  const [label, setLabel] = useState("Copy");
  async function copy() {
    try {
      await navigator.clipboard.writeText(command);
      setLabel("Copied");
    } catch {
      setLabel("Select the command to copy it");
    }
    setTimeout(() => setLabel("Copy"), 3000);
  }
  return (
    <div id="install" className="scroll-mt-6 bg-white rounded-3xl border border-[#dbe4dc] p-6 sm:p-8 shadow-[0_24px_70px_-36px_#23544866]">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-heading text-3xl tracking-tight">Run locally</h2>
        <span className="text-xs rounded-full bg-[#eff5ef] text-primary px-3 py-1">MIT license</span>
      </div>
      <p className="mt-4 text-sm leading-6 text-slate-600">First, install and open <a className="inline-flex items-center text-primary underline underline-offset-4" href="https://www.docker.com/products/docker-desktop/">Docker Desktop<ArrowUpRight size={14}/></a>. Lyra sets up Ollama and the model for you.</p>
      <a href="/lyra-local.zip" download className="mt-6 flex justify-center items-center gap-2 rounded-xl bg-primary px-4 py-3.5 text-white font-medium hover:bg-foreground"><Download size={18}/>Download Lyra <span className="text-xs text-white/75">.zip</span></a>
      <p className="text-sm leading-6 text-slate-600 my-4">Unzip the download. Open a terminal in the folder containing <code>compose.yaml</code> and run</p>
      <div className="flex flex-wrap gap-2 bg-[#11372f] text-[#dcf6df] rounded-xl p-4 items-center justify-between">
        <code className="select-all text-[13px]">{command}</code>
        <button onClick={copy} className="inline-flex gap-1.5 items-center text-xs text-white/90 hover:text-white" aria-live="polite">{label === "Copied" ? <Check size={14}/> : <Copy size={14}/>}{label}</button>
      </div>
      <p className="mt-5 text-sm leading-6 text-slate-600">When the web service is ready, open <a className="text-primary font-semibold underline underline-offset-4" href="http://127.0.0.1:3000" target="_blank" rel="noreferrer">127.0.0.1:3000</a>. The first download may take several minutes.</p>
    </div>
  );
}
