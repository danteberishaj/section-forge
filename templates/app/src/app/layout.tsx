import type { Metadata, Viewport } from "next";
import { MotionConfig } from "motion/react";
import site from "@/content/site.json";
import { fontVariables } from "./fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: site.meta.title,
  description: site.meta.description,
  openGraph: { title: site.meta.title, description: site.meta.description, type: "website" },
};

export const viewport: Viewport = { themeColor: site.meta.themeColor, colorScheme: "light" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang={site.meta.lang} className={fontVariables}>
      <body className="bg-bg font-body text-base text-text antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-2">
          Skip to content
        </a>
        {/* "user": every Motion animation follows prefers-reduced-motion */}
        <MotionConfig reducedMotion="user">{children}</MotionConfig>
      </body>
    </html>
  );
}
