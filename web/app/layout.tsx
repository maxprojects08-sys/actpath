import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://actpath-eu.vercel.app"),
  title: "Is your AI legal in the EU? ActPath",
  description:
    "Screen an AI system against the EU AI Act. Every answer is a checkable path in one embedded Relate graph file. No API key, no login.",
  openGraph: {
    title: "Is your AI legal in the EU? ActPath",
    description: "Every answer is a graph path you can check: risk verdict, duties, deadlines and the exact paragraph that creates each duty.",
  },
};

export const viewport: Viewport = { themeColor: "#f4f6f9" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
