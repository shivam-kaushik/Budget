import { motion as m } from "motion/react";
import type { KeyboardEvent, MouseEvent } from "react";
import { motion } from "../design/tokens";

const STEP: Record<string, (i: number, last: number) => number> = {
  ArrowLeft: (i) => i - 1,
  ArrowDown: (i) => i - 1,
  ArrowRight: (i) => i + 1,
  ArrowUp: (i) => i + 1,
  Home: () => 0,
  End: (_, last) => last,
};

// Months arrive newest-first from the API; the scrubber reads oldest to newest, left to right.
export function MonthScrubber({
  months,
  value,
  onChange,
}: {
  months: string[];
  value: string;
  onChange: (month: string) => void;
}) {
  const ordered = [...months].reverse();
  const last = ordered.length - 1;
  const index = ordered.indexOf(value);
  const pick = (i: number) => {
    const next = Math.min(last, Math.max(0, i));
    if (next !== index) onChange(ordered[next] as string);
  };
  const onKeyDown = (e: KeyboardEvent) => {
    const step = STEP[e.key];
    if (!step) return;
    e.preventDefault();
    pick(step(index, last));
  };
  const onClick = (e: MouseEvent) => {
    const tick = (e.target as HTMLElement).dataset.index;
    if (tick !== undefined) pick(Number(tick));
  };
  const pct = last > 0 ? (index / last) * 100 : 0;
  const transition = { duration: motion.scrubberMs / 1000, ease: motion.scrubberEasing };

  return (
    <div
      className="scrubber"
      role="slider"
      tabIndex={0}
      aria-label="Month"
      aria-valuemin={0}
      aria-valuemax={last}
      aria-valuenow={index}
      aria-valuetext={value}
      onKeyDown={onKeyDown}
      onClick={onClick}
    >
      <div className="scrubber-track" aria-hidden="true">
        <m.div
          className="scrubber-fill"
          initial={false}
          animate={{ scaleX: pct / 100 }}
          transition={transition}
        />
        <m.div
          className="scrubber-thumb-rail"
          initial={false}
          animate={{ x: `${String(pct)}%` }}
          transition={transition}
        >
          <span className="scrubber-thumb" />
        </m.div>
      </div>
      <div className="scrubber-ticks" aria-hidden="true">
        {ordered.map((mo, i) => (
          <span key={mo} data-index={i} className={i === index ? "tick tick-current" : "tick"}>
            {mo}
          </span>
        ))}
      </div>
    </div>
  );
}
