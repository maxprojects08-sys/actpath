/**
 * ActPath mark: three nodes on a gold path. Your AI (bottom left) climbs to the rule that classifies it
 * (top) and lands on the duty (gold, right). Drawn on a 32-unit grid so it reads at 16px.
 */
const INK = "#ffffff";
const GOLD = "#f5b915";

function LogoPaths({ fg }: { fg: string }) {
  return (
    <>
      <path d="M5.5 24.5 L14.5 9 L26.5 17.5" fill="none" stroke={GOLD} strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="5.5" cy="24.5" r="3.6" fill={fg} />
      <circle cx="14.5" cy="9" r="3.6" fill={fg} />
      <circle cx="26.5" cy="17.5" r="4" fill={GOLD} />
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
      <span className="display text-[24px] leading-none tracking-[-0.03em]">ActPath</span>
    </span>
  );
}
