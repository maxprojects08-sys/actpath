"use client";

import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, CornerDownLeft } from "lucide-react";
import { useEffect, useRef, useState } from "react";

const EXAMPLES = [
  "It ranks job applicants and shortlists them for interviews.",
  "It scores loan applicants and suggests who gets credit.",
  "Our chatbot answers customer questions on our website.",
  "It flags students who look away during online exams.",
];

/** Types example descriptions into the placeholder, one after another, while the box is empty. */
function useTypedPlaceholder(active: boolean) {
  const reduce = useReducedMotion();
  const [text, setText] = useState(EXAMPLES[0]);
  useEffect(() => {
    if (!active || reduce) { setText(EXAMPLES[0]); return; }
    let example = 0, chars = 0, deleting = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = () => {
      const full = EXAMPLES[example];
      if (!deleting && chars < full.length) { chars += 1; timer = setTimeout(tick, 34); }
      else if (!deleting) { deleting = true; timer = setTimeout(tick, 2200); }
      else if (chars > 0) { chars -= 2; timer = setTimeout(tick, 14); }
      else { deleting = false; example = (example + 1) % EXAMPLES.length; chars = 0; timer = setTimeout(tick, 300); }
      setText(full.slice(0, Math.max(0, chars)));
    };
    timer = setTimeout(tick, 600);
    return () => clearTimeout(timer);
  }, [active, reduce]);
  return text;
}

/** The home page's one job: say what the AI does. A gold thread under the text grows as the description gets usable. */
export default function AskBox({ onAsk }: { onAsk: (text: string) => void }) {
  const [text, setText] = useState("");
  const [focused, setFocused] = useState(false);
  const ref = useRef<HTMLTextAreaElement>(null);
  const ready = text.trim().length >= 12;
  const placeholder = useTypedPlaceholder(text.length === 0);
  const progress = Math.min(1, text.trim().length / 40);
  const submit = () => { if (ready) onAsk(text.trim()); };

  return (
    <form onSubmit={(e) => { e.preventDefault(); submit(); }}
      className={"relative mx-auto w-full max-w-[720px] rounded-[26px] bg-white text-left shadow-[0_40px_90px_-30px_rgba(5,10,30,0.75)] ring-gold/70 transition-shadow " + (focused ? "ring-4" : "ring-0")}>
      <label htmlFor="ask" className="sr-only">What does your AI do?</label>
      <textarea id="ask" ref={ref} value={text} rows={3} autoFocus
        onChange={(e) => setText(e.target.value)}
        onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
        placeholder={placeholder}
        className="block w-full resize-none rounded-t-[26px] bg-transparent px-6 pb-2 pt-6 text-[19px] leading-relaxed text-ink placeholder:text-ink-3/70 focus-visible:outline-none sm:px-8 sm:pt-7 sm:text-[22px]" />
      <div className="mx-6 h-[3px] overflow-hidden rounded-full bg-line-2 sm:mx-8" aria-hidden>
        <motion.div className="h-full rounded-full bg-gold" animate={{ width: `${progress * 100}%` }} transition={{ type: "spring", damping: 30, stiffness: 220 }} />
      </div>
      <div className="flex items-center justify-between gap-3 px-4 py-4 sm:px-6">
        <span className="hidden items-center gap-1.5 pl-2 text-[13px] text-ink-3 sm:inline-flex">
          <CornerDownLeft className="size-3.5" aria-hidden /> Enter to check
        </span>
        <button type="submit" disabled={!ready}
          className="ml-auto inline-flex items-center gap-2 rounded-full bg-gold px-6 py-3 text-[16px] font-semibold text-ink shadow-[0_10px_24px_-10px_rgba(217,154,6,0.9)] transition-all hover:-translate-y-px hover:bg-[#e8a80c] disabled:translate-y-0 disabled:bg-line-2 disabled:text-ink-3 disabled:shadow-none">
          Check my AI <ArrowRight className="size-4" aria-hidden />
        </button>
      </div>
    </form>
  );
}
