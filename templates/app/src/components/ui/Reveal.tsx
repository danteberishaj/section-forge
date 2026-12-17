import type { CSSProperties, ReactNode } from "react";

/**
 * Rises into place as it scrolls into view (§7), on a CSS view timeline: no JS, nothing hidden before it runs
 * (transform only), off under reduced motion and in browsers without scroll timelines (it just sits there).
 * `delay` staggers siblings (each 0.06 s steps the range by one `--i`); `y` sets the rise in px.
 */
export function Reveal({ children, delay = 0, y, className = "", as: Tag = "div" }:
  { children: ReactNode; delay?: number; y?: number; className?: string; as?: "div" | "li" | "article" | "section" }) {
  const style = { "--i": Math.round(delay / 0.06), ...(y ? { "--rise": `${y}px` } : {}) } as CSSProperties;
  return <Tag className={`sv-rise ${className}`} style={style}>{children}</Tag>;
}
