"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import { History, LogOut, Orbit, Plus, Search, User, X, MoreHorizontal, Pin } from "lucide-react";
import { local, supabase } from "@/lib/supabase";
import api from "@/lib/api";

interface Report {
  id: string;
  original_query: string;
  pinned: boolean;
  title?: string;
  mode: string;
  status: string;
  created_at: string;
}

function HistoryPanel() {
  const router = useRouter();
  const path = usePathname();
  const [editing, edit] = useState<Report>();
  const [action, setAction] = useState<"clear" | "delete" | "rename" | null>(null);
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const [reports, setReports] = useState<Report[]>([]);
  const [filter, setFilter] = useState("");
  const [notice, setNotice] = useState("");

  async function open() {
    edit(undefined); setAction(null); setProblem("");
    setFilter("");
    setNotice("Loading history…");
    dialog.current?.showModal();
    try {
      const { data } = await api.get<Report[]>("/research/history");
      setReports(data);
      setNotice(data.length ? "" : "Your research will appear here.");
    } catch {
      setNotice("Couldn’t load history. Close this panel and try again.");
    }
  }

  async function save(op: "pin"|"rename"|"delete"|"clear") {
    setSaving(true);
    setProblem("");
    try {
      const url = "/research/" + editing?.id;
      if (op === "clear") await api.delete("/research/history");
      else if (op === "delete") await api.delete(url);
      else await api.patch(url, op === "pin" ? {pinned: !editing?.pinned} : {title: title.trim()});
      const {data} = await api.get<Report[]>("/research/history");
      setReports(data);
      setNotice(data.length ? "" : "Your history is empty.");
      if (path.startsWith("/dashboard/research/") && !data.some(row => path.endsWith(row.id))) {
        dialog.current?.close();
        router.replace("/dashboard");
      }
      setAction(null);
      edit(undefined);
    } catch { setProblem("Could not update history. Please retry."); }
    finally { setSaving(false); }
  }

  const matches = reports.filter(report => [report.title, report.original_query].join(" ").toLowerCase().includes(filter.trim().toLowerCase()));
  return <>
    <button onClick={open} className="flex items-center gap-2 py-3 hover:text-primary">
      <History size={17}/>History
    </button>
    <dialog ref={dialog} aria-labelledby="history-heading" onClick={event => {
      if (event.target === event.currentTarget) dialog.current?.close();
    }} className="m-auto w-[min(34rem,92vw)] rounded-3xl bg-background text-foreground shadow-xl backdrop:bg-[#112c27]/30 backdrop:backdrop-blur-sm">
      <div className="p-5 sm:p-7">
        <div className="mb-5 flex justify-between items-center">
          <h2 id="history-heading" className="text-2xl tracking-tight">History</h2>
          <button aria-label="Close history" className="p-2 rounded-full hover:bg-muted" onClick={() => dialog.current?.close()}><X size={18}/></button>
        </div>
        <label className="flex gap-2 items-center border bg-white rounded-xl px-3 focus-within:ring-2 ring-primary/30">
          <Search size={16}/><input type="search" aria-label="Search history" placeholder="Find a question" className="flex-1 min-w-0 outline-none py-3" value={filter} onChange={e => setFilter(e.target.value)}/>
        </label>
        <div className="mt-3 max-h-[50dvh] overflow-y-auto divide-y">
          {notice || !matches.length ? <p role="status" className="py-6 text-center text-slate-600">{notice || "No matching questions."}</p> :
            matches.map(report => <div className="flex items-center gap-2" key={report.id}>
              <Link href={`/dashboard/research/${report.id}`} onClick={() => dialog.current?.close()} className="flex-1 min-w-0 rounded-lg p-3 hover:bg-[#e7f1eb]">
                <span className="line-clamp-2 [overflow-wrap:anywhere]">{report.pinned && <Pin className="inline mr-1" size={13}/>}{report.title || report.original_query}</span>
                <span className="text-xs text-slate-600 capitalize">{report.mode} · {new Date(report.created_at.endsWith("Z") ? report.created_at : report.created_at + "Z").toLocaleDateString()}{report.status !== "completed" && " · " + report.status}</span>
              </Link>
              <button className="rounded-full hover:bg-muted p-2" aria-label={"Manage " + (report.title || report.original_query)} onClick={() => {
                edit(report); setAction(null); setProblem(""); setTitle((report.title || report.original_query).slice(0,150));
              }}><MoreHorizontal size={17}/></button>
            </div>)}
        </div>
        {problem && <p role="alert" className="text-destructive">{problem}</p>}
        <fieldset disabled={saving} className="mt-3 text-sm">
          {action === "clear" || action === "delete" ? <>
            <p className="mb-3">{action === "clear" ? "Delete all unpinned conversations except those still running?" : "Permanently delete this conversation and its sources?"}</p>
            <button className="text-destructive mr-6" onClick={() => save(action)}>Confirm deletion</button>
            <button onClick={() => setAction(null)}>Cancel</button>
          </> : editing ? <>
            {action === "rename" ? <form onSubmit={e => { e.preventDefault(); if (title.trim()) save("rename"); }} className="flex gap-3">
              <input className="border rounded-lg p-2 flex-1 min-w-0" aria-label="New title" value={title} onChange={e => setTitle(e.target.value)} maxLength={150}/>
              <button disabled={!title.trim()}>Save</button><button type="button" onClick={() => setAction(null)}>Cancel</button>
            </form> : <><p className="truncate mb-2 text-slate-600">{editing.title || editing.original_query}</p>
              <div className="flex flex-wrap gap-4">
                <button onClick={() => save("pin")}>{editing.pinned ? "Unpin" : "Pin"}</button>
                <button onClick={() => setAction("rename")}>Rename</button>
                {editing.status !== "pending" && <button className="text-destructive" onClick={() => setAction("delete")}>Delete</button>}
                <button onClick={() => edit(undefined)}>Close</button>
              </div></>}
          </> : reports.some(r => !r.pinned && r.status !== "pending") && <button className="text-slate-600 py-2" onClick={() => setAction("clear")}>Clear unpinned history</button>}
        </fieldset>
      </div>
    </dialog>
  </>;
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(local);

  useEffect(() => {
    if (local) return;
    const { data: { subscription } } = supabase.auth.onAuthStateChange((event, session) => {
      if (session) setReady(true);
      else if (event === "SIGNED_OUT" || event === "INITIAL_SESSION") router.replace("/login");
    });
    return () => subscription.unsubscribe();
  }, [router]);

  if (!ready) return <p className="m-auto text-sm">Opening Lyra…</p>;
  return <div className="flex flex-col h-dvh bg-[radial-gradient(ellipse_at_top,#eaf4ec,transparent_55%)]">
    <header className="shrink-0 flex items-center justify-between gap-2 px-4 sm:px-9 py-3 border-b border-foreground/10 bg-background/80">
      <Link href="/dashboard" className="font-heading font-bold text-2xl tracking-tight inline-flex gap-2 items-center">
        <Orbit className="text-primary" size={25}/>Lyra
      </Link>
      <nav className="flex gap-3 sm:gap-6 text-sm font-medium items-center">
        <HistoryPanel/>
        {!local && <>
          <Link href="/dashboard/profile" aria-label="Profile"><User size={17}/></Link>
          <button aria-label="Sign out" onClick={() => supabase.auth.signOut()}><LogOut size={17}/></button>
        </>}
        {pathname !== "/dashboard" && <Link href="/dashboard" className="inline-flex gap-1.5 items-center bg-primary text-white rounded-full px-3 sm:px-4 py-2 hover:bg-foreground">
          <Plus size={16}/>New<span className="hidden sm:inline">question</span>
        </Link>}
      </nav>
    </header>
    <main className="min-h-0 flex-1 overflow-auto" key={pathname}>{children}</main>
  </div>;
}
