import type { ReactNode } from "react";

/** The page's one content width and side padding (tokens: --container, --gutter). */
export function Container({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`mx-auto w-full max-w-[var(--container)] px-[var(--gutter)] ${className}`}>{children}</div>;
}
