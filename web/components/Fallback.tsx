import Link from "next/link";
import { Wordmark } from "./Logo";

/** Shared frame for the 404 and error pages: wordmark, one heading, one sentence, the ways back in. */
export default function Fallback({ heading, body, children }: { heading: string; body: string; children?: React.ReactNode }) {
  return (
    <div className="min-h-screen">
      <header className="border-b border-line">
        <div className="mx-auto flex h-16 max-w-6xl items-center px-5 sm:px-8">
          <Link href="/" className="rounded-tag" aria-label="ActPath, start a new check"><Wordmark /></Link>
        </div>
      </header>
      <main id="main" className="mx-auto grid max-w-6xl grid-cols-1 gap-x-12 px-5 pt-16 sm:px-8 sm:pt-24 lg:grid-cols-12">
        <h1 className="display text-[40px] font-semibold leading-[1.04] tracking-[-0.015em] sm:text-[60px] lg:col-span-6">{heading}</h1>
        <div className="mt-6 lg:col-span-6 lg:mt-3">
          <p className="max-w-[46ch] text-[17px] leading-relaxed text-ink-2">{body}</p>
          <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3 border-t border-line pt-6">
            {children}
            <Link href="/" className="inline-flex min-h-11 items-center rounded-full bg-gold px-6 text-[16px] font-semibold text-[#120d00] hover:bg-[#ffc93a]">Check an AI</Link>
            <Link href="/?view=explore" className="rounded-tag text-[15.5px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink-3">Explore the Act</Link>
          </div>
        </div>
      </main>
      <footer className="mx-auto max-w-6xl px-5 pb-10 pt-24 text-[14px] text-ink-3 sm:px-8">
        <p className="border-t border-line pt-5"><span className="font-medium text-ink-2">Legal information, not legal advice.</span> Every answer links to the official text on EUR-Lex.</p>
      </footer>
    </div>
  );
}
