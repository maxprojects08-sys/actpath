"use client";

import { ChevronDown } from "lucide-react";
import dynamic from "next/dynamic";
import { useId, useState } from "react";
import { Skeleton, cx } from "../ui";

// Nothing of the in-browser engine (this component's code, the worker, the WebAssembly module, the
// prepared queries, the decision layer) is requested until the section is opened.
const RelateConsole = dynamic(() => import("../RelateConsole"), { ssr: false, loading: () => <Skeleton className="h-40" /> });

/**
 * A closed-by-default section. Opening it mounts the console, which starts its Web Worker; closing it
 * unmounts the console, which terminates the worker.
 */
export default function RelateInBrowser({ judge = false, className }: { judge?: boolean; className?: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <section className={cx("glass rounded-[24px]", className)}>
      <h2>
        <button type="button" aria-expanded={open} aria-controls={`${id}-panel`} aria-labelledby={`${id}-title`} aria-describedby={`${id}-hint`}
          onClick={() => setOpen((now) => !now)}
          className="flex min-h-14 w-full items-center gap-4 rounded-[24px] px-5 py-3.5 text-left hover:bg-white/[0.03] sm:px-7">
          <span className="min-w-0 flex-1">
            <span id={`${id}-title`} className="block text-[17px] font-semibold leading-snug text-ink sm:text-[18px]">Relate in your browser</span>
            <span id={`${id}-hint`} className="mt-0.5 block text-[14px] font-normal leading-snug text-ink-3">
              Prepared Cypher queries, run by the WebAssembly engine in a Web Worker. Nothing is sent to a server.
            </span>
          </span>
          <ChevronDown aria-hidden className={cx("size-5 shrink-0 text-ink-3 transition-transform duration-300", open && "rotate-180")} />
        </button>
      </h2>
      {open && (
        <div id={`${id}-panel`} className="min-w-0 border-t border-line px-5 pb-6 pt-5 sm:px-7 sm:pb-8">
          <RelateConsole judge={judge} />
        </div>
      )}
    </section>
  );
}
