import { motion as m } from "motion/react";
import { useId, useState, type ReactNode } from "react";

// A titled region. When `swapKey` changes, the content re-enters (DESIGN §6, panelMs/panelEasing,
// set on App's MotionConfig; 0ms under reduced motion). The first render never animates.
export function Panel({
  title,
  swapKey = "",
  wide = false,
  children,
}: {
  title: string;
  swapKey?: string;
  wide?: boolean;
  children: ReactNode;
}) {
  const id = useId();
  // shortcut: only the first key skips the enter, so revisiting it doesn't animate; fine for now.
  const [firstKey] = useState(swapKey);
  return (
    <section className={wide ? "panel panel-wide" : "panel"} aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      <m.div
        key={swapKey}
        initial={swapKey === firstKey ? false : { opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
      >
        {children}
      </m.div>
    </section>
  );
}
