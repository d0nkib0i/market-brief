import type { NextConfig } from "next";

// GitHub Pages serves a project site from /<repository>, so the workflow sets
// BASE_PATH. Locally, and on hosts that serve from the root, it stays empty.
const basePath = process.env.BASE_PATH ?? "";

const config: NextConfig = {
  output: "export",
  trailingSlash: true,
  basePath,
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
};

export default config;
