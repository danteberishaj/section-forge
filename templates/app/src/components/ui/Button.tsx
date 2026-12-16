import type { ReactNode } from "react";

type Variant = "primary" | "outline" | "link" | "inverse";
const base = "inline-flex min-h-11 items-center justify-center gap-2 rounded-button px-5 text-[0.9375rem] font-semibold transition-[background-color,border-color,color,transform] duration-[var(--duration-fast)] ease-[var(--ease-out)]";
const styles: Record<Variant, string> = {
  primary: `${base} bg-accent-button text-on-accent hover:bg-accent-strong active:translate-y-px`,
  outline: `${base} border border-text/20 text-text hover:border-text/50 active:translate-y-px`,
  inverse: `${base} bg-inverse-text text-inverse-bg hover:bg-white active:translate-y-px`,
  link: "inline-flex min-h-11 items-center gap-1 font-semibold text-accent-text underline decoration-1 underline-offset-4 hover:decoration-2",
};

export function Button({ href, children, variant = "primary", className = "" }:
  { href: string; children: ReactNode; variant?: Variant; className?: string }) {
  return <a href={href} className={`${styles[variant]} ${className}`}>{children}</a>;
}
