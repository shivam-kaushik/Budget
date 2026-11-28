import { Canvas } from "@react-three/fiber";
import { MotionConfig } from "motion/react";
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { getMonths, getOverview, getSubscriptions } from "./api/client";
import type { Overview, Subscription } from "./api/types";
import { DataTable } from "./components/DataTable";
import { MonthScrubber } from "./components/MonthScrubber";
import { elevation, motion, radius, scene, space, themes, type, type Category, type ThemeName } from "./design/tokens";
import { hasWebGL, prefersDark, prefersReducedMotion } from "./lib/env";
import { fmtCents } from "./lib/money";
import { layoutRings, layoutTowers } from "./scene/layout";
import { SpendingCity } from "./scene/SpendingCity";
import "./App.css";

// Drops results that land after the effect was cleaned up (unmount or a newer month).
function track() {
  let live = true;
  return {
    stop: () => {
      live = false;
    },
    guard:
      <A extends unknown[]>(f: (...a: A) => void) =>
      (...a: A) => {
        if (live) f(...a);
      },
  };
}

export default function App() {
  const [webgl] = useState(hasWebGL);
  const [reduced] = useState(prefersReducedMotion);
  const [theme] = useState<ThemeName>(() => (prefersDark() ? "dark" : "light"));
  const [months, setMonths] = useState<string[]>();
  const [subs, setSubs] = useState<Subscription[]>([]);
  const [month, setMonth] = useState("");
  const [overview, setOverview] = useState<Overview | null>();
  const [failed, setFailed] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<Category | null>(null);
  // Pointer hover (kept for Task 19's panels) and table keyboard focus are separate, so a
  // pointer leaving a tower never clears the tower lit by keyboard focus.
  const [, setHoveredCategory] = useState<Category | null>(null);
  const [focusedCategory, setFocusedCategory] = useState<Category | null>(null);
  const [resetKey, setResetKey] = useState(0);
  const fail = () => {
    setFailed(true);
  };

  useEffect(() => {
    const t = track();
    Promise.all([getMonths(), getSubscriptions()]).then(
      t.guard(([m, s]: [string[], Subscription[]]) => {
        setMonths(m);
        setSubs(s);
        setMonth(m[0] ?? "");
      }),
      t.guard(fail),
    );
    return t.stop;
  }, []);

  useEffect(() => {
    if (!month) return;
    const t = track();
    getOverview(month).then(
      t.guard((o: Overview | null) => {
        setOverview(o);
        // A selection the new month doesn't have is dropped, not kept for later.
        if (o) setSelectedCategory((c) => (o.by_category.some((r) => r.category === c) ? c : null));
      }),
      t.guard(fail),
    );
    return t.stop;
  }, [month]);

  const towers = useMemo(
    () => (overview ? layoutTowers(overview.by_category, theme) : []),
    [overview, theme],
  );
  const rings = useMemo(() => layoutRings(subs, towers), [subs, towers]);

  const t = themes[theme];
  const vars = {
    "--bg": t.bg,
    "--surface": t.surface,
    "--raised": t.raised,
    "--border": t.border,
    "--text": t.text,
    "--muted": t.textMuted,
    "--focus": t.focus,
    "--over": t.over,
    "--under": t.under,
    "--sans": type.sans,
    "--mono": type.mono,
    "--xs": `${String(type.sizePx.xs)}px`,
    "--sm": `${String(type.sizePx.sm)}px`,
    "--md": `${String(type.sizePx.md)}px`,
    "--lg": `${String(type.sizePx.lg)}px`,
    "--xl": `${String(type.sizePx.xl)}px`,
    "--xxl": `${String(type.sizePx.xxl)}px`,
    "--lh-tight": type.lineHeight.tight,
    "--lh-body": type.lineHeight.body,
    "--hover-ms": `${String(reduced ? motion.reducedMs : motion.hoverMs)}ms`,
    "--hover-ease": `cubic-bezier(${motion.hoverEasing.join(", ")})`,
    "--w-regular": type.weight.regular,
    "--w-medium": type.weight.medium,
    "--w-strong": type.weight.strong,
    "--s1": `${String(space[1])}px`,
    "--s2": `${String(space[2])}px`,
    "--s3": `${String(space[3])}px`,
    "--s4": `${String(space[4])}px`,
    "--s5": `${String(space[5])}px`,
    "--r-sm": `${String(radius.sm)}px`,
    "--r-md": `${String(radius.md)}px`,
    "--r-lg": `${String(radius.lg)}px`,
    "--r-pill": `${String(radius.pill)}px`,
    "--elev-1": elevation[theme][1],
    "--elev-2": elevation[theme][2],
    colorScheme: theme,
  } as CSSProperties;

  let body;
  if (failed) body = <p className="notice">Couldn&apos;t load data.</p>;
  else if (months?.length === 0 || overview === null)
    body = <p className="notice">No transactions yet. Run: budget import FILE</p>;
  else if (months && overview)
    body = (
      <>
        <p className="hero">
          <span className="hero-label">Spent in {overview.month}</span>
          <span className="hero-value">{fmtCents(overview.total_cents)}</span>
        </p>
        {webgl && (
          <section className="city" aria-label="Spending city (3D view; the table below has the same data)">
            <Canvas shadows="soft" camera={{ fov: scene.fovDeg }} aria-hidden="true">
              <SpendingCity
                towers={towers}
                rings={rings}
                reducedMotion={reduced}
                onSelect={setSelectedCategory}
                onHover={setHoveredCategory}
                theme={theme}
                selected={selectedCategory}
                focused={focusedCategory}
                resetKey={resetKey}
              />
            </Canvas>
            <button
              type="button"
              className="reset"
              onClick={() => {
                setResetKey((k) => k + 1);
              }}
            >
              Reset view
            </button>
          </section>
        )}
        <MonthScrubber months={months} value={month} onChange={setMonth} />
        <DataTable
          rows={overview.by_category}
          caption={`Spending by category, ${overview.month}`}
          onSelect={setSelectedCategory}
          onFocusRow={setFocusedCategory}
          theme={theme}
          visuallyHidden={webgl}
          selected={selectedCategory}
        />
      </>
    );

  else body = <p className="notice">Loading…</p>;

  return (
    <MotionConfig reducedMotion={reduced ? "always" : "never"}>
      <main className="app" style={vars}>
        <h1>Budget</h1>
        {body}
      </main>
    </MotionConfig>
  );
}
