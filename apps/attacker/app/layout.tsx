import type { Metadata } from "next";
import "@fontsource/ibm-plex-sans";
import "@fontsource/ibm-plex-mono";
import "./globals.css";

export const metadata: Metadata = {
  title: "Traffic Console",
  description: "Send demo traffic at the ShadowTwin gateway.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
