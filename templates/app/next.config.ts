import type { NextConfig } from "next";

// Static export: the QA gate serves out/ exactly as a static host would.
const config: NextConfig = {
  output: "export",
  images: { unoptimized: true }, // export can't use the image optimiser; sizes/srcset come from the files
  trailingSlash: true,
  reactStrictMode: true,
  poweredByHeader: false,
};

export default config;
