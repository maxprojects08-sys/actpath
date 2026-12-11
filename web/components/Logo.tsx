/**
 * ActPath mark: an "A" whose stroke is a route through the law. The path starts at a node
 * (your AI's use) at the left foot, climbs the leg, turns along the crossbar (its risk
 * class) and leaves the letter at a gold node (the duty). Drawn on a 32-unit grid with
 * heavy strokes so it still reads as an A at 16px.
 */
const INK = "#16213b";
const GOLD = "#d99a06";

function LogoPaths({ fg }: { fg: string }) {
  return (
    <>
      <path d="M4.5 28.5 L16 3.5 L27.5 28.5" fill="none" stroke={fg} strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M5 28 L9.1 18.5 H23.5" fill="none" stroke={GOLD} strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="27" cy="18.5" r="4" fill={GOLD} />
      <circle cx="4.8" cy="27.8" r="3.4" fill={fg} />
    </>
  );
}

/** The mark alone. `light` draws it for a dark background (white strokes). */
export function Logo({ light = false, size = 28 }: { light?: boolean; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false" className="shrink-0">
      <LogoPaths fg={light ? "#ffffff" : INK} />
    </svg>
  );
}

/** Mark plus the "ActPath" name. `light` is for a dark background. */
export function Wordmark({ light = false }: { light?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${light ? "text-white" : "text-ink"}`}>
      <Logo light={light} />
      <span className="display text-[21px] font-semibold leading-none">ActPath</span>
    </span>
  );
}
