import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

export const alt = "ActPath: Is my AI legal? Describe it and get the EU AI Act verdict, your duties and their dates, each traced to the Act.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const GOLD = "#f5b915";
const PAGE = "#05070d";

/** Static font files (the OG renderer cannot read variable fonts or woff2). */
const font = (pkg: string, file: string) => readFile(join(process.cwd(), "node_modules/@fontsource", pkg, "files", file));

/** The share card is the home page in miniature: the question, the spectrum ask pill, the light floor. */
export default async function OpengraphImage() {
  const [display, wordmark, sans, mono] = await Promise.all([
    font("bricolage-grotesque", "bricolage-grotesque-latin-800-normal.woff"),
    font("bricolage-grotesque", "bricolage-grotesque-latin-700-normal.woff"),
    font("ibm-plex-sans", "ibm-plex-sans-latin-500-normal.woff"),
    font("ibm-plex-mono", "ibm-plex-mono-latin-500-normal.woff"),
  ]);
  return new ImageResponse(
    (
      <div style={{
        width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", position: "relative",
        background: PAGE, color: "#f4f6fb", fontFamily: "Plex",
      }}>
        {/* The light floor. */}
        <div style={{
          position: "absolute", left: 0, right: 0, bottom: 0, height: 300, display: "flex",
          backgroundImage: [
            "radial-gradient(circle at 8% 100%, rgba(245,185,21,0.55), transparent 45%)",
            "radial-gradient(circle at 36% 100%, rgba(255,138,61,0.42), transparent 42%)",
            "radial-gradient(circle at 62% 100%, rgba(255,79,109,0.4), transparent 42%)",
            "radial-gradient(circle at 88% 100%, rgba(124,108,255,0.45), transparent 45%)",
          ].join(", "),
        }} />
        <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 300, display: "flex", backgroundImage: "linear-gradient(180deg, #05070d 0%, rgba(5,7,13,0.6) 35%, rgba(5,7,13,0) 75%)" }} />
        {/* The ActPath wordmark: Bricolage Bold, a gold gradient "A", white "ctPath". */}
        <div style={{ display: "flex", alignSelf: "flex-start", margin: "40px 0 0 52px", fontFamily: "Bricolage", fontWeight: 700, fontSize: 36, lineHeight: 1, letterSpacing: -1.6, color: "#ffffff" }}>
          <span style={{ backgroundImage: "linear-gradient(180deg, #ffd65c 0%, #f0a800 100%)", backgroundClip: "text", color: "transparent" }}>A</span>
          <span>ctPath</span>
        </div>
        <div style={{ display: "flex", marginTop: 34, fontFamily: "Mono", fontSize: 20, letterSpacing: 6, color: "rgba(255,255,255,0.55)" }}>EU AI ACT SCREENING</div>
        <div style={{ display: "flex", marginTop: 14, fontFamily: "Bricolage", fontWeight: 800, fontSize: 124, lineHeight: 1, letterSpacing: -5 }}>
          Is my AI&nbsp;<span style={{ color: GOLD }}>legal?</span>
        </div>
        {/* The ask pill: a spectrum gradient ring around a dark fill. */}
        <div style={{
          display: "flex", marginTop: 48, width: 860, height: 104, padding: 3, borderRadius: 52,
          backgroundImage: "linear-gradient(90deg, #f5b915, #ff8a3d, #ff4f6d, #7c6cff, #19c3b0)",
          boxShadow: "0 0 50px rgba(245,185,21,0.25)",
        }}>
          <div style={{ display: "flex", flex: 1, alignItems: "center", justifyContent: "space-between", borderRadius: 50, background: "#0c1020", padding: "0 10px 0 40px" }}>
            <span style={{ fontSize: 34 }}>Our AI ranks job applicants</span>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "center", width: 80, height: 80, borderRadius: 40, background: GOLD }}>
              <svg width="38" height="16" viewBox="0 0 40 16"><path d="M2 8h35M30 2l7 6-7 6" fill="none" stroke="#120d00" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </div>
          </div>
        </div>
      </div>
    ),
    {
      ...size,
      fonts: [
        { name: "Bricolage", data: display, weight: 800, style: "normal" },
        { name: "Bricolage", data: wordmark, weight: 700, style: "normal" },
        { name: "Plex", data: sans, weight: 500, style: "normal" },
        { name: "Mono", data: mono, weight: 500, style: "normal" },
      ],
    },
  );
}
