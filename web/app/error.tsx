"use client";

import { useEffect } from "react";
import Fallback from "@/components/Fallback";

export default function Error({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => { console.error(error); }, [error]);
  return (
    <Fallback heading="This page stopped working" body="Something went wrong while showing it. Try again, or start a new check.">
      <button onClick={reset} className="inline-flex min-h-11 items-center rounded-full border border-white/20 px-6 text-[16px] font-semibold text-ink hover:bg-white/10">Try again</button>
    </Fallback>
  );
}
