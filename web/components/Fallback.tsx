import Link from "next/link";
import { Logo } from "./Logo";

/**
 * Shared frame for the 404 and error pages, in the home page's language: a mono label, a large
 * heading whose last words are gold, one sentence, and the ways back in as pills.
 */
export default function Fallback({ label, heading, gold, body, children }: {
  label: string; heading: string; gold: string; body: string; children?: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="mx-auto flex h-[88px] w-full max-w-[1920px] items-center px-4 sm:px-8 lg:h-[144px] lg:px-16">
        <Link href="/" className="flex items-center gap-2.5 rounded-full px-1 py-1" aria-label="ActPath, start a new check">
          <Logo size={34} />
          <span className="display text-[30px] leading-none tracking-[-0.03em] text-ink lg:text-[34px]">ActPath</span>
        </Link>
      </header>
      <main id="main" className="mx-auto flex w-full max-w-[1100px] flex-1 flex-col items-center px-4 pt-10 text-center sm:px-8 lg:pt-20">
        <p className="label text-[14px] tracking-[0.3em] sm:text-[18px]">{label}</p>
        <h1 className="display mt-5 text-[48px] font-extrabold leading-[0.98] tracking-[-0.045em] text-ink sm:text-[88px] xl:text-[112px]">
          {heading} <span className="text-gold">{gold}</span>
        </h1>
        <p className="mt-8 max-w-[46ch] text-[17px] leading-relaxed text-ink-2 sm:text-[20px]">{body}</p>
        <div className="mt-10 flex flex-wrap items-center justify-center gap-3.5">
          <Link href="/" className="inline-flex min-h-12 items-center rounded-full bg-gold px-7 text-[17px] font-semibold text-[#120d00] transition-colors duration-300 hover:bg-[#ffc93a]">Check an AI</Link>
          {children}
          <Link href="/?view=explore" className="pill min-h-12 px-7 text-[17px] font-semibold">Explore the Act</Link>
        </div>
      </main>
      <footer className="mx-auto w-full max-w-[1920px] px-4 pb-8 pt-24 sm:px-8 lg:px-16">
        <p className="text-[14px] font-medium text-ink-2">Legal-information screening, not legal advice.</p>
      </footer>
    </div>
  );
}
