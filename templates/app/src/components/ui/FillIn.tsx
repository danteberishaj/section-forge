"use client";
import { stagger, useAnimate, useInView, useReducedMotion } from "motion/react";
import { useEffect, useLayoutEffect, useRef, type ReactNode } from "react";

/** Children marked data-fill appear one after another when the block scrolls into view (decorative; static
 *  without JS, above the fold or under reduced motion). Stagger 40–80 ms, total ≤ 800 ms (§7). */
export function FillIn({ children, className, step = 0.05 }: { children: ReactNode; className?: string; step?: number }) {
  const [scope, animate] = useAnimate<HTMLDivElement>();
  const reduce = useReducedMotion();
  const inView = useInView(scope, { once: true, amount: 0.4 });
  const armed = useRef(false);

  useLayoutEffect(() => {
    if (reduce || !scope.current) return;
    if (scope.current.getBoundingClientRect().top > window.innerHeight && scope.current.querySelector("[data-fill]")) {
      armed.current = true;
      animate("[data-fill]", { opacity: 0, scale: 0.92 }, { duration: 0 });
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!inView || !armed.current) return;
    const n = scope.current?.querySelectorAll("[data-fill]").length ?? 1;
    animate("[data-fill]", { opacity: 1, scale: 1 },
      { duration: 0.35, delay: stagger(Math.min(step, 0.45 / n)), ease: [0.16, 1, 0.3, 1] });
  }, [inView]); // eslint-disable-line react-hooks/exhaustive-deps

  return <div ref={scope} className={className}>{children}</div>;
}
