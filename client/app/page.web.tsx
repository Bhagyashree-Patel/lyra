import { redirect } from "next/navigation";
import { ArrowDown, BookOpen, MessagesSquare, Search } from "lucide-react";
import { Install } from "./install";
import { Masthead, repository } from "./publication";

const stages = [
  { Icon: Search, title: "Find sources", copy: "Lyra expands your question, searches the web and removes duplicate pages." },
  { Icon: MessagesSquare, title: "Check the claims", copy: "Your local model drafts findings, then takes a second pass as a critic using the same excerpts." },
  { Icon: BookOpen, title: "Read and follow up", copy: "Open the original sources, inspect the critique and ask follow-up questions. Reports stay in your local history." },
];

export default function LandingPage() {
  if (process.env.NEXT_PUBLIC_LYRA_LOCAL === "1") redirect("/dashboard");
  return (
    <div className="min-h-dvh bg-[radial-gradient(ellipse_at_top_right,#deeee4,transparent_48%)]">
      <Masthead/>
      <main className="mx-auto max-w-6xl px-5 md:px-8">
        <section className="grid items-center gap-10 py-12 md:py-20 lg:grid-cols-[1.16fr_1fr] lg:gap-16">
          <div>
            <p className="text-primary text-xs tracking-[.19em] uppercase font-semibold">Open-source research engine</p>
            <h1 className="mt-6 font-heading text-[clamp(2.65rem,5.2vw,4.25rem)] leading-[1.02] tracking-[-.054em]">Web research<br/><em className="text-primary">on your computer.</em></h1>
            <p className="mt-6 max-w-md text-lg leading-relaxed text-slate-600">Ask a question in your browser. Lyra gathers evidence and uses Ollama on your computer to write a report with sources.</p>
            <p className="mt-4 text-sm text-primary">No sign-up or API keys. Your history stays on your device.</p>
            <a href="#install" className="mt-6 inline-flex gap-2 text-sm items-center font-semibold lg:hidden">Get started <ArrowDown size={15}/></a>
          </div>
          <Install/>
        </section>
        <section id="method" className="scroll-mt-6 border-t border-foreground/15 py-12">
          <h2 className="font-heading text-4xl tracking-tight">From question to report</h2>
          <div className="grid gap-7 md:grid-cols-3 mt-8">
            {stages.map(({Icon,title,copy}) => <div key={title}><Icon className="text-primary mb-3" size={22}/><strong>{title}</strong><p className="text-sm text-slate-600 mt-2 leading-6">{copy}</p></div>)}
          </div>
        </section>
        <section className="border-t border-foreground/15 py-10 space-y-4">
          <h2 className="text-3xl font-heading tracking-tight">Common questions</h2>
          {[
            ["What leaves my computer?", "Auto may search for current facts or evidence. Choose Local only to keep prompts off the web. In research mode Lyra sends search phrases to a search provider and retrieves public web pages. Ollama runs locally. Your reports, model responses and follow-ups are stored on your computer."],
            ["Can I use another model?", "Select the model name below the question box to install or switch local models."],
            ["How do I stop and restart?", "Press Ctrl+C in the terminal to stop. Run docker compose up in the same folder to restart. Docker volumes keep your model and history between runs."],
          ].map(([question, answer]) => <details key={question} className="border-b pb-4"><summary className="cursor-pointer font-medium">{question}</summary><p className="mt-3 text-slate-600 leading-7">{answer}</p></details>)}
        </section>
      </main>
      <footer className="mx-auto max-w-6xl flex justify-between px-6 py-8 border-t text-sm text-primary"><a href={repository}>Lyra on GitHub</a><a href="/LICENSE.txt">MIT license</a></footer>
    </div>
  );
}
