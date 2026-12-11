import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque } from "next/font/google";
import localFont from "next/font/local";
import "./globals.css";

// Self-hosted with next/font: preloaded, font-display swap, metric-matched fallbacks (no layout shift).
// Only the latin subset and the weights the design uses.
const bricolage = localFont({
  src: "../node_modules/@fontsource-variable/bricolage-grotesque/files/bricolage-grotesque-latin-wght-normal.woff2",
  variable: "--font-bricolage", weight: "200 800", display: "swap",
});
// The ActPath wordmark: Bricolage Grotesque Bold, loaded and self-hosted by next/font/google at build time.
const logoFont = Bricolage_Grotesque({ subsets: ["latin"], weight: "700", variable: "--font-logo", display: "swap" });
const plexSans = localFont({
  src: [
    { path: "../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-400-normal.woff2", weight: "400" },
    { path: "../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-500-normal.woff2", weight: "500" },
    { path: "../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-600-normal.woff2", weight: "600" },
  ],
  variable: "--font-plex-sans", display: "swap",
});
const plexMono = localFont({
  src: [
    { path: "../node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff2", weight: "400" },
    { path: "../node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-500-normal.woff2", weight: "500" },
  ],
  variable: "--font-plex-mono", display: "swap", preload: false,
});

export const metadata: Metadata = {
  metadataBase: new URL("https://actpath-eu.vercel.app"),
  title: "Is your AI legal in the EU? ActPath",
  description:
    "Check an AI system against the EU AI Act. Every answer is a checkable path in one embedded Relate graph file. No API key, no login.",
  openGraph: {
    title: "Is your AI legal in the EU? ActPath",
    description: "Every answer is a graph path you can check: risk verdict, duties, deadlines and the exact paragraph that creates each duty.",
  },
};

export const viewport: Viewport = { themeColor: "#05070d" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${bricolage.variable} ${logoFont.variable} ${plexSans.variable} ${plexMono.variable}`}>
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
