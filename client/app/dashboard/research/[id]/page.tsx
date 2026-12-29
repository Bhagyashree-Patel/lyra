"use client";

import { use, useEffect, useRef, useState, KeyboardEvent } from "react";
import ResearchSwitch, { useToolMode, type ToolMode } from "@/components/ResearchSwitch";
import Link from "next/link";

import { useRouter } from "next/navigation";
import api, { researchApi } from "@/lib/api";
import { Orbit, RotateCw, Check, Square, ArrowUp, ChevronDown, ExternalLink, Loader2, BookOpen, MessagesSquare } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import "highlight.js/styles/github-dark.css";

interface Session {
  id: string;
  mode: "chat" | "research";
  depth: "quick" | "deep";
  title?: string;
  original_query: string;
  status: string;
  error?: string;
}

interface Source {
  id: string;
  url: string;
  title?: string;
  content?: string;
  excerpt?: string;
  domain?: string;
}

interface DebateMessage {
  id: string;
  agent: string;
  round: number;
  message: string;
}

interface Answer { answer: string }

function activityLabel(update: {node: string; pages?: number; sources?: number}) {
  return {
    planning: "Planning the search",
    expand_query: "Searching the web",
    search: update.pages ? `Reading ${update.pages} web ${update.pages === 1 ? "page" : "pages"}` : "Looking for other sources",
    news: "Checking recent news coverage",
    fallback: "Trying a narrower search and alternate sources",
    extract: "Selecting relevant passages",
    deduplicate: `Comparing evidence from ${update.sources} ${update.sources === 1 ? "source" : "sources"}`,
    researcher: "Reviewing claims",
    critic: "Preparing the answer",
    refine: "Searching for missing evidence",
    synthesize: "Saving the report",
  }[update.node];
}

function Markdown({ text }: { text: string }) {
  return <div className="prose prose-slate max-w-none break-words [overflow-wrap:anywhere] leading-7 prose-headings:font-heading prose-headings:tracking-tight prose-headings:text-foreground prose-a:text-primary prose-a:underline-offset-4 prose-pre:overflow-auto [&_table]:block [&_table]:overflow-auto">
    <ReactMarkdown skipHtml components={{
      img: () => null,
      a: ({href, children}) => <a href={href} target="_blank" rel="noreferrer">{children}</a>
    }} remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{text}</ReactMarkdown>
  </div>;
}

function FollowUpBar({ initial = "", onSubmit, loading, research, toggle }: { initial?: string; onSubmit: (q: string) => void; loading: boolean; research: ToolMode; toggle: (v: ToolMode) => void }) {
  const [value, setValue] = useState(initial);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const ta = textareaRef.current;
    if (!ta) return;
    function resize() {
      if (!ta) return;
      ta.style.height = "auto";
      ta.style.height = Math.min(ta.scrollHeight, 140) + "px";
    }
    resize();
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, [value]);

  const submit = () => {
    if (value.trim() && !loading) { onSubmit(value.trim()); if (!initial) setValue(""); }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); }
  };

  return (
    <div className="print:hidden shrink-0 px-4 pb-5 pt-2">
      <div className="max-w-[728px] mx-auto rounded-3xl border border-[#d2ddd7] bg-white shadow-[0_4px_24px_#173a2910] px-4 pt-4 pb-2 focus-within:border-primary/50">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={e => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={loading}
            aria-label="Follow-up question" maxLength={initial ? 4000 : 1000} placeholder={initial ? "Edit your question…" : "Ask a follow-up…"}
            className="block w-full resize-none bg-transparent text-base outline-none placeholder:text-slate-500 leading-relaxed py-0.5 max-h-36 disabled:opacity-50"
          />
        <div className="flex items-center justify-between gap-3 mt-2">
          <ResearchSwitch mode={research} onChange={toggle} disabled={loading}/>
          <span className="text-xs text-slate-500 mr-auto">{research === "auto" ? "May search the web" : research === "research" ? "Search the web" : "No web search"}</span>
          <button
            aria-label={initial ? "Send question" : "Send follow-up"} onClick={submit}
            disabled={!value.trim() || loading}
            className="h-8 w-8 rounded-full bg-primary text-white flex items-center justify-center shrink-0 disabled:opacity-20 disabled:cursor-not-allowed hover:opacity-80 active:scale-95 transition-all"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ArrowUp className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────
export default function ResearchSessionPage(props: { params: Promise<{ id: string }> }) {
  const params = use(props.params);
  const router = useRouter();
  const [research, setResearch] = useToolMode();
  const followController = useRef<AbortController | null>(null);
  const [step, setStep] = useState("");
  const [draft, setDraft] = useState(false);
  const [partial, setPartial] = useState("");
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [failedTurn, setFailedTurn] = useState<{q:string; mode: ToolMode} | null>(null);
  const [notice, setNotice] = useState("");
  const sessionId = params.id;


  const [session, setSession] = useState<Session | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [debate, setDebate] = useState<DebateMessage[]>([]);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [chatMessages, setChatMessages] = useState<{ role: string; content: string; evidence?: Source[] }[]>([]);
  const [status, setStatus] = useState<string>("loading");
  const [activity, setActivity] = useState<string[]>(["Planning the search"]);
  const [error, setError] = useState<string | null>(null);
  const [followUpLoading, setFollowUpLoading] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer: ReturnType<typeof setTimeout>;

    async function stream() {
      const token = await researchApi.getAuthToken();
      const response = await fetch(researchApi.getStreamUrl(sessionId), {
        signal, headers: token ? { Authorization: "Bearer " + token } : {},
      });
      if (!response.ok || !response.body) return;
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      try {
        while (!signal.aborted) {
          const { done, value } = await reader.read();
          if (done) return;
          const events = (buffer + value).split("\n\n");
          buffer = events.pop() ?? "";
          for (const event of events) {
            if (!event.startsWith("data: ")) continue;
            const update = JSON.parse(event.slice(6));
            if (update.type === "node_update") {
              const label = activityLabel(update);
              if (label) setActivity(prev => [...prev, label]);
            }
            else if (update.type === "token" || update.type === "draft") setPreview(prev => prev + update.text);
            else if (update.type === "finished") return;
          }
        }
      } finally {
        await reader.cancel();
      }
    }

    async function load(connect: boolean) {
      try {
        const data = await researchApi.getSession(sessionId) as Session;
        if (signal.aborted) return;
        setSession(data);
        setError(data.error ?? null);
        if (data.status === "pending") {
          setStatus("pending");
          if (connect) await stream().catch(() => undefined);
          if (!signal.aborted) timer = setTimeout(() => load(false), connect ? 100 : 3000);
          return;
        }
        if (data.status === "completed") {
          const res = await researchApi.getResults(sessionId);
          if (signal.aborted) return;
          setSources(res.sources as Source[]);
          setDebate(res.debate as DebateMessage[]);
          setAnswer(res.answer as Answer | null);
          setChatMessages(res.chat ?? []);
        }
        setStatus(data.status);

      } catch {
        if (signal.aborted) return;
        setError("Unable to load this report. Reload the page to retry.");
        setStatus("error");
      }
    }

    load(true);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [sessionId]);

  const latest = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  useEffect(() => {
    if (following.current && (chatMessages.length || preview)) latest.current?.scrollIntoView({block: "end"});
  }, [chatMessages, partial, preview, followUpLoading]);

  const handleFollowUp = async (q: string, mode: ToolMode = research) => {
    if (!q.trim() || followUpLoading) return;
    if (status !== "completed") return action(research, q);
    const controller = new AbortController();
    followController.current = controller;
    setFailedTurn(null);
    setStep("");
    setDraft(false);
    following.current = true;
    setNotice("");
    try {
      setFollowUpLoading(true);
      setChatMessages(prev => [...prev, {role: "user", content: q}]);

      const token = await researchApi.getAuthToken();
      const res = await fetch(researchApi.getChatUrl(sessionId), {
        method: "POST", signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ message: q, stream: true, mode })
      });

      if (!res.ok || !res.body) throw new Error();
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      while (true) {
        const {value, done} = await reader.read();
        if (done) throw new Error();
        const lines = (buffer + value).split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          const event = JSON.parse(line);
          if (event.type === "node_update") {
            setStep(activityLabel(event) || "Searching the web");
            continue;
          }
          if (event.type === "error") {
            setFailedTurn({q, mode});
            setNotice(event.text);
            setChatMessages(prev => prev.slice(0,-1));
            return;
          }
          if (event.type === "draft") setDraft(true);
          if (event.type === "final") {
            setChatMessages(prev => [...prev, {role: "assistant", content: event.text, evidence: event.evidence}]);
            reader.releaseLock();
            return;
          }
          setPartial(prev => prev + event.text);
        }
      }
    } catch {
      setChatMessages(prev => prev.slice(0,-1));
      setFailedTurn({q, mode});
      setNotice(controller.signal.aborted ? "Stopped." : "Reply interrupted. Check Ollama and try again.");
    } finally {
      followController.current = null;
      setPartial("");
      setFollowUpLoading(false);
    }
  };

  if (status === "loading") return <div className="grid h-full place-items-center"><Loader2 aria-label="Opening report" className="animate-spin text-primary"/></div>;

  const chat = session?.mode === "chat";
  async function action(kind: "cancel" | "retry" | ToolMode, question?: string) {
    if (!session || busy) return;
    setBusy(true);
    setNotice("");
    try {
      if (kind === "cancel") await api.post("/research/" + sessionId + "/cancel");
      else {
        const next = await researchApi.startSession(question || session.original_query, kind === "retry" ? session.mode : kind, session.depth);
        router.push("/dashboard/research/" + next.session_id);
      }
    } catch {
      setNotice("Couldn’t complete that action. Check Lyra and try again.");
    } finally { setBusy(false); }
  }

  const documentText = [
    "# " + session?.original_query, answer?.answer,
    ...sources.map((source, i) => (i+1) + ". " + source.url + "\n\n" + (source.excerpt || "")),
    ...chatMessages.map(msg => ["**" + msg.role + "**", msg.content, ...(msg.evidence ?? []).map(source => source.url)].join("\n\n"))
  ].join("\n\n");

  function download() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([documentText], {type: "text/markdown"}));
    link.download = "lyra-" + sessionId + ".md";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  const noEvidence = error?.includes("No readable sources");
  const stopped = status === "cancelled";
  const recovering = status === "failed" || stopped;

  return <div className="flex h-full flex-col">
    <div className="flex-1 overflow-y-auto" onScroll={({currentTarget: el}) => {
      following.current = el.scrollHeight - el.scrollTop - el.clientHeight < 90;
    }}>
      <article className="mx-auto max-w-3xl px-5 py-8 sm:py-10">
        <h1 className="ml-auto mb-8 w-fit max-w-[90%] whitespace-pre-wrap rounded-[22px] rounded-br-md bg-[#e5efe9] px-5 py-3 font-sans text-base font-normal leading-relaxed [overflow-wrap:anywhere]">{session?.original_query || "Conversation unavailable"}</h1>
        <div className="flex items-center gap-2 mb-4 text-sm">
          <Orbit className="text-primary" size={20}/><strong>Lyra</strong>
          <span className="text-slate-500">{session && (chat ? "Local chat" : session.depth === "deep" ? "Deep research" : "Quick research")}</span>
        </div>
        {status !== "completed" && notice && <p role="status" className="mb-3 text-sm">{notice}</p>}
        {status === "pending" ? <section>
          <div className="flex items-start justify-between gap-2">
            <div className="space-y-2 py-1 text-sm">
              {!chat && activity.slice(0,-1).slice(-2).map((step,i) =>
                <div key={i} className="flex items-center gap-3 text-slate-500"><Check size={15}/>{step}</div>)}
              <p role="status" className="flex items-center gap-3 text-primary font-medium">
                <Loader2 size={15} className="motion-safe:animate-spin"/>
                {chat ? "Answering locally" : preview ? "Writing a draft" : activity.at(-1)}
              </p>
            </div>
            <button disabled={busy} onClick={() => action("cancel")} className="inline-flex items-center gap-2 rounded-full border bg-white px-3 py-2 text-sm hover:border-primary"><Square size={10} fill="currentColor"/>Stop</button>
          </div>
          {preview && <div className="mt-5 whitespace-pre-wrap break-words">{!chat && <span className="block mb-2 text-xs text-slate-500">Citations pending review</span>}{preview}</div>}
        </section> : status !== "completed" ? <section>
          <div role="alert">
            <h2 className="font-sans text-lg font-semibold">{stopped ? "Stopped" : noEvidence ? "I couldn’t verify an answer from the web" : "I couldn’t finish this answer"}</h2>
            <p className="mt-2 max-w-xl leading-6 text-slate-600">{noEvidence ? "No readable sources matched your question. Try again or narrow the topic in the box below." : stopped ? "You can edit your question below and send it again." : error}</p>
          </div>
          <div className="mt-5 flex flex-wrap items-center gap-3 text-sm font-medium">
            {session ? <>
              <button disabled={busy} onClick={() => action("retry")} className="inline-flex items-center gap-2 rounded-full bg-primary px-4 py-2 text-white hover:opacity-90"><RotateCw size={14}/>{chat ? "Try again" : "Retry search"}</button>
              {!chat && <button disabled={busy} onClick={() => action("chat")} className="rounded-full border bg-white px-4 py-2 hover:border-primary">Ask without web</button>}
            </> : <Link href="/dashboard">New question</Link>}
          </div>
          {!chat && session && <p className="mt-3 text-xs text-slate-500">Local answers may miss recent developments.</p>}
        </section> : <>
          <Markdown text={answer?.answer || "No answer was saved."}/>
          <ol className="hidden print:block break-all">{sources.map((s,i) => <li key={s.id}>{i+1}. {s.url}</li>)}</ol>
          <div className="my-8 bg-white rounded-2xl border divide-y empty:hidden print:hidden">
            {sources.length > 0 && <details className="group">
              <summary className="flex cursor-pointer items-center gap-3 p-4 text-sm font-medium">
                <BookOpen size={17} className="text-primary"/>Sources ({sources.length})<ChevronDown size={16} className="ml-auto group-open:rotate-180"/>
              </summary>
              <ol className="px-4 pb-3">
                {sources.map((source,index) => <li key={source.id}>
                  <a target="_blank" rel="noreferrer" href={source.url} className="flex gap-3 py-3 items-start text-primary hover:underline text-sm">
                    <span>{index + 1}.</span><span className="break-all">{source.title || source.url}</span><ExternalLink className="ml-auto shrink-0" size={15}/>
                  </a>
                  <p className="mb-3 text-sm text-slate-600 break-words">{source.excerpt}</p>
                </li>)}
              </ol>
            </details>}
            {debate.length > 0 && <details className="group">
              <summary className="flex cursor-pointer items-center gap-3 p-4 text-sm font-medium">
                <MessagesSquare size={17} className="text-primary"/>Evidence review<ChevronDown size={16} className="ml-auto group-open:rotate-180"/>
              </summary>
              {debate.map(msg => <section key={msg.id} className="p-5 border-t">
                <h2 className="font-sans font-semibold capitalize mb-3 text-primary">{msg.agent} · Round {msg.round}</h2>
                <Markdown text={msg.message}/>
              </section>)}
            </details>}
          </div>
          <div className="space-y-6" aria-live="polite">
            {chatMessages.map((msg,i) => <div key={i}>
              {msg.role === "user" ? <p className="w-fit max-w-[90%] ml-auto rounded-2xl bg-[#e3efe8] px-5 py-3 whitespace-pre-wrap break-words">{msg.content}</p> : <>
                {!!msg.evidence?.length && <div className="flex gap-2 items-center mb-3 text-sm text-primary"><Orbit size={17}/>Lyra · Web research</div>}
                <Markdown text={msg.content}/>
                {!!msg.evidence?.length && <details className="mt-4 rounded-2xl bg-white border p-4 text-sm">
                  <summary className="cursor-pointer text-primary">Sources ({msg.evidence.length})</summary>
                  {msg.evidence.map((item,index) => <div key={item.url} className="mt-4">
                    <a className="text-primary underline" href={item.url} target="_blank" rel="noreferrer">{index+1}. {item.title || item.url}</a>
                    <p className="mt-1 text-slate-600">{item.excerpt}</p>
                  </div>)}
                </details>}
              </>}
            </div>)}
          </div>
        {followUpLoading ? <div className="mt-6 whitespace-pre-wrap break-words">
          <div className="flex items-center justify-between gap-3 mb-3 text-primary text-sm">
            <span role="status">{draft ? "Draft · checking citations" : step || "Answering locally…"}</span>
            <button className="border rounded-full px-3 py-2" onClick={() => followController.current?.abort()}>Stop</button>
          </div>
          {partial}
        </div> : <>
          <div className="my-6 flex flex-wrap gap-5 text-sm text-primary print:hidden">
            <button onClick={async () => {
              try { await navigator.clipboard.writeText(documentText); setNotice("Copied to clipboard."); }
              catch { setNotice("Clipboard unavailable. Download Markdown instead."); }
            }}>Copy</button>
            <button onClick={download}>Download Markdown</button>
            <button onClick={() => window.print()}>Print / PDF</button>
            {(chat || chatMessages.length > 0) && !chatMessages.at(-1)?.evidence?.length && <button disabled={busy} onClick={() => handleFollowUp(chatMessages.findLast(m => m.role === "user")?.content || session?.original_query || "", "research")}>Research this online</button>}
          </div>
          {failedTurn && <p className="mb-3 rounded-2xl bg-[#e3efe8] px-5 py-3 break-words">{failedTurn.q}</p>}
          {notice && <p role="status" className="text-sm">{notice}</p>}
          {failedTurn && <div className="mt-3 flex gap-4 text-sm font-medium text-primary">
            <button onClick={() => handleFollowUp(failedTurn.q, failedTurn.mode)}>Retry</button>
            {failedTurn.mode !== "chat" && <button onClick={() => handleFollowUp(failedTurn.q, "chat")}>Ask without web</button>}
          </div>}
        </>}
        </>}
        <div ref={latest}/>
      </article>
    </div>
    {(status === "completed" || recovering) && <>
      <FollowUpBar initial={recovering ? session?.original_query : ""} onSubmit={handleFollowUp} loading={followUpLoading || busy} research={research} toggle={setResearch}/>
    </>}
  </div>;
}
