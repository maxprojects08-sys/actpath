"use client";

import { useEffect, useState } from "react";

/** The entrance animation plays once per page load, not on every remount of the header. */
let introPlayed = false;

/**
 * ActPath wordmark: "ActPath" in Bricolage Grotesque Bold, the "A" filled with a gold vertical gradient,
 * "ctPath" in white. Drawn for the dark header (no light-background variant: the gold "A" has too
 * little contrast on white). Styles in globals.css (.logo, .logo-a, .logo-intro).
 * `compact` draws the full name smaller below 480px, so it fits beside the centred nav on a phone.
 */
export function Logo({ compact = false, intro = false }: { compact?: boolean; intro?: boolean }) {
  // The first render matches the server HTML (class present), so the letters never flash before fading in.
  const [animate] = useState(() => intro && !introPlayed);
  useEffect(() => {
    if (intro) introPlayed = true;
  }, [intro]);
  const cls = `logo${compact ? " logo-compact" : ""}${animate ? " logo-intro" : ""}`;
  return <span className={cls} aria-hidden="true"><span className="logo-a">A</span>ctPath</span>;
}
