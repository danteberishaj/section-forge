"use client";
import { useAnimate, useInView, useReducedMotion } from "motion/react";
import { useEffect, useLayoutEffect, useRef, type ReactNode } from "react";

/**
 * Fade + small rise the first time an element scrolls into view (§7: entrance 300–600 ms, ease-out).
 * The server renders content visible. Only elements that start below the fold are hidden after hydration,
 * so nothing is ever invisible without JS, nothing above the fold flashes, and reduced motion gets no movement.
 */
export function Reveal({ children, delay = 0, y = 16, className, as: Tag = "div" }:
  { children: ReactNode; delay?: number; y?: number; className?: string; as?: "div" | "li" | "article" }) {
  const [scope, animate] = useAnimate<HTMLElement>();
  const reduce = useReducedMotion();
  const inView = useInView(scope, { once: true, margin: "0px 0px -8% 0px" });
  const armed = useRef(false);

  useLayoutEffect(() => {
    if (reduce || !scope.current) return;
    if (scope.current.getBoundingClientRect().top > window.innerHeight) {
      armed.current = true;
      animate(scope.current, { opacity: 0, y }, { duration: 0 });
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (inView && armed.current && scope.current)
      animate(scope.current, { opacity: 1, y: 0 }, { duration: 0.5, delay, ease: [0.16, 1, 0.3, 1] });
  }, [inView]); // eslint-disable-line react-hooks/exhaustive-deps

  return <Tag ref={scope as never} className={className}>{children}</Tag>;
}
