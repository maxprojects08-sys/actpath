import { ImageResponse } from "next/og";

export const alt = "ActPath: Is your AI legal in the EU? Every answer is a graph path you can check.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpengraphImage() {
  const dots: [number, number][] = [[760, 150], [880, 250], [1000, 190], [940, 380], [1080, 430], [820, 470]];
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#f6f7f9", position: "relative", fontFamily: "sans-serif" }}>
        <svg width="1200" height="630" style={{ position: "absolute", left: 0, top: 0 }}>
          <path d="M760 150 L880 250 L1000 190 L940 380 L1080 430" stroke="#e0a100" strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M880 250 L820 470 L940 380" stroke="#14234b" strokeOpacity="0.15" strokeWidth="3" fill="none" />
          {dots.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={i === 4 ? 16 : 11} fill={i === 4 ? "#e0a100" : "#14234b"} />)}
        </svg>
        <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", padding: "0 80px", width: 720 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14, fontSize: 30, color: "#66718c", marginBottom: 18 }}>
            <svg width="40" height="40" viewBox="0 0 32 32">
              <path d="M4.5 28.5 L16 3.5 L27.5 28.5" fill="none" stroke="#14234b" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M5 28 L9.1 18.5 H23.5" fill="none" stroke="#e0a100" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="27" cy="18.5" r="4" fill="#e0a100" />
              <circle cx="4.8" cy="27.8" r="3.4" fill="#14234b" />
            </svg>
            ActPath
          </div>
          <div style={{ fontSize: 76, fontWeight: 700, color: "#14234b", lineHeight: 1.02, letterSpacing: -2 }}>Is your AI legal in the EU?</div>
          <div style={{ fontSize: 30, color: "#3a4664", marginTop: 28, lineHeight: 1.35 }}>Every answer is a graph path you can check, from one embedded Relate file.</div>
        </div>
      </div>
    ),
    size,
  );
}
