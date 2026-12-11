import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

export const alt = "ActPath: Is your AI legal in the EU? Describe it and get the verdict, your duties and their dates, each traced to the Act.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const INK = "#14234b";
const GOLD = "#e0a100";

/** The share card mirrors the home page: the question set large, and a ruled line to answer on. */
const font = (pkg: string, file: string) => readFile(join(process.cwd(), "node_modules/@fontsource", pkg, "files", file));

export default async function OpengraphImage() {
  const [serif, sans] = await Promise.all([
    font("source-serif-4", "source-serif-4-latin-600-normal.woff"),
    font("schibsted-grotesk", "schibsted-grotesk-latin-400-normal.woff"),
  ]);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", background: "#f4f6f9", padding: "64px 80px", fontFamily: "Source Serif 4", color: INK }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14, fontSize: 30 }}>
          <svg width="40" height="40" viewBox="0 0 32 32">
            <path d="M4.5 28.5 L16 3.5 L27.5 28.5" fill="none" stroke={INK} strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M5 28 L9.1 18.5 H23.5" fill="none" stroke={GOLD} strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx="27" cy="18.5" r="4" fill={GOLD} />
            <circle cx="4.8" cy="27.8" r="3.4" fill={INK} />
          </svg>
          ActPath
        </div>
        <div style={{ display: "flex", fontSize: 112, fontWeight: 600, lineHeight: 0.98, letterSpacing: -3, maxWidth: 900 }}>Is your AI legal in the EU?</div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontSize: 30, color: "#5f6985", paddingBottom: 18, fontFamily: "Schibsted Grotesk" }}>Describe what it does. Get the verdict, your duties and their dates.</div>
          <div style={{ display: "flex", height: 2, background: "#d6dce6", position: "relative" }}>
            <div style={{ display: "flex", width: 420, height: 4, marginTop: -1, background: GOLD }} />
          </div>
        </div>
      </div>
    ),
    {
      ...size,
      fonts: [
        { name: "Source Serif 4", data: serif, weight: 600, style: "normal" },
        { name: "Schibsted Grotesk", data: sans, weight: 400, style: "normal" },
      ],
    },
  );
}
