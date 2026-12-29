import Link from "next/link";
import { ArrowUpRight, Orbit } from "lucide-react";

export const repository = "https://github.com/iamdainwi/lyra";

export function Masthead() {
  return (
    <header className="mx-auto flex max-w-6xl items-center justify-between gap-4 border-b border-[#173e3226] px-5 py-5 md:px-8">
      <Link href="/" className="flex items-center gap-2 font-heading text-3xl font-bold tracking-tight">
        <Orbit size={29} strokeWidth={1.5} className="text-primary" />Lyra
      </Link>
      <nav className="flex items-center gap-4 text-sm font-medium sm:gap-7">
        <Link className="hidden hover:underline sm:block" href="/#method">How it works</Link>
        {process.env.LYRA_WORKSPACE === "1" && <Link href="/dashboard">Workspace</Link>}
        <a href={repository} className="inline-flex items-center gap-1 rounded-full border border-foreground/30 px-4 py-2 hover:bg-white">
          GitHub <ArrowUpRight size={15}/>
        </a>
      </nav>
    </header>
  );
}
