"use client";

import { useEffect, useState } from "react";

/** The entrance animation plays once per page load, not on every remount of the header. */
let introPlayed = false;

/**
 * ActPath wordmark: "ActPath" in Bricolage Grotesque Bold, the "A" filled with a gold vertical gradient,
 * "ctPath" in white. Drawn for the dark header (no light-background variant: the gold "A" has too
 * little contrast on white). Styles in globals.css (.logo, .logo-a, .logo-intro).
 * `compact` shows the "A" alone below 420px, where the full name does not fit beside the nav.
 */
export function Logo({ compact = false, intro = false }: { compact?: boolean; intro?: boolean }) {
  // The first render matches the server HTML (class present), so the letters never flash before fading in.
  const [animate] = useState(() => intro && !introPlayed);
  useEffect(() => {
    if (intro) introPlayed = true;
  }, [intro]);
  const cls = `logo${animate ? " logo-intro" : ""}`;
  if (!compact) {
    return <span className={cls} aria-hidden="true"><span className="logo-a">A</span>ctPath</span>;
  }
  return (
    <>
      <span className={`${cls} hidden min-[420px]:inline`} aria-hidden="true"><span className="logo-a">A</span>ctPath</span>
      <span className="logo min-[420px]:hidden" aria-hidden="true"><span className="logo-a">A</span></span>
    </>
  );
}
