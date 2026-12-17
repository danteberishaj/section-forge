import type { ReactNode } from "react";

/** Children marked data-fill pop in one after another as the block scrolls into view (decorative). CSS view
 *  timeline, transform only: visible without JS, static under reduced motion. Stagger comes from nth-child. */
export function FillIn({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`sv-fill ${className}`}>{children}</div>;
}
