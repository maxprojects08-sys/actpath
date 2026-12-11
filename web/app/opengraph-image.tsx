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
          <path d="M760 150 L880 250 L1000 190 L940 380 L1080 430" stroke="#d99a06" strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M880 250 L820 470 L940 380" stroke="#16213b" strokeOpacity="0.15" strokeWidth="3" fill="none" />
          {dots.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={i === 4 ? 16 : 11} fill={i === 4 ? "#d99a06" : "#16213b"} />)}
        </svg>
        <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", padding: "0 80px", width: 720 }}>
          <div style={{ fontSize: 30, color: "#66718c", marginBottom: 18 }}>ActPath</div>
          <div style={{ fontSize: 76, fontWeight: 700, color: "#16213b", lineHeight: 1.02, letterSpacing: -2 }}>Is your AI legal in the EU?</div>
          <div style={{ fontSize: 30, color: "#3a4664", marginTop: 28, lineHeight: 1.35 }}>Every answer is a graph path you can check, from one embedded Relate file.</div>
        </div>
      </div>
    ),
    size,
  );
}
