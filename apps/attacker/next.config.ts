import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  // The three websites share one node_modules at the project root.
  turbopack: { root: path.join(__dirname, "../..") },
  poweredByHeader: false,
};

export default config;
