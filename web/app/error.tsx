"use client";

import { useEffect } from "react";
import Fallback from "@/components/Fallback";

export default function Error({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => { console.error(error); }, [error]);
  return (
    <Fallback label="Something went wrong" heading="This page stopped" gold="working." body="Something went wrong while showing it. Try again, or start a new check.">
      <button onClick={reset} className="pill min-h-12 px-7 text-[17px] font-semibold">Try again</button>
    </Fallback>
  );
}
