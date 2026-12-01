import { MotionConfig } from "motion/react";
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { getMerchants, getMonths, getOverview, getReview, getSubscriptions, getTransactions, getTrends } from "./api/client";
import type { Category as Cat, MerchantRow, Overview as OverviewData, ReviewItem, Subscription, Transaction, Trends as TrendsData } from "./api/types";
import { CategoryBreakdown } from "./components/CategoryBreakdown";
import { ImportPanel } from "./components/ImportPanel";
import { Icon } from "./components/Icon";
import { Insights } from "./components/Insights";
import { Merchants } from "./components/Merchants";
import { MonthScrubber } from "./components/MonthScrubber";
import { Overview } from "./components/Overview";
import { Panel } from "./components/Panel";
import { ReviewQueue } from "./components/ReviewQueue";
import { MonthSummary } from "./components/MonthSummary";
import { Sidebar, type Tab } from "./components/Sidebar";
import { Subscriptions } from "./components/Subscriptions";
import { Transactions } from "./components/Transactions";
import { Trends } from "./components/Trends";
import { elevation, motion, radius, space, themes, type, type Category, type ThemeName } from "./design/tokens";
import { monthLabel } from "./lib/format";
import { prefersDark, prefersReducedMotion } from "./lib/env";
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

const TAB_TITLE: Record<Tab, string> = {
  overview: "Where this month's money went",
  trends: "Spending over time",
  transactions: "Every transaction, with its category",
  recurring: "Recurring charges",
  review: "Merchants waiting for a category",
  import: "Add statements",
};

const PanelNotice = ({ title, text }: { title: string; text: string }) => (
  <Panel title={title}>
    <p className="notice">{text}</p>
  </Panel>
);

export default function App() {
  const [reduced] = useState(prefersReducedMotion);
  const [theme] = useState<ThemeName>(() => (prefersDark() ? "dark" : "light"));
  const [months, setMonths] = useState<string[]>();
  // Panel data is the value, or "error" for a per-panel notice: one failed panel never blanks the app.
  const [subs, setSubs] = useState<Subscription[] | "error">();
  const [month, setMonth] = useState("");
  const [overview, setOverview] = useState<OverviewData | null>();
  const [trends, setTrends] = useState<TrendsData | "error">();
  const [review, setReview] = useState<ReviewItem[] | "error">();
  // Keyed by month/category, so rows from a previous selection are never shown under the new caption.
  const [merchants, setMerchants] = useState<{ key: string; rows: MerchantRow[] } | "error">();
  const [txns, setTxns] = useState<{ month: string; rows: Transaction[] } | "error">();
  // Bumped after a review is applied: refetches everything a recategorisation changes (incl. subscriptions).
  const [version, setVersion] = useState(0);
  // Bumped after an import: the month list itself changes, so it is refetched too.
  const [imports, setImports] = useState(0);
  const [tab, setTab] = useState<Tab>("overview");
  const [failed, setFailed] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<Category | null>(null);
  const fail = () => {
    setFailed(true);
  };

  useEffect(() => {
    const t = track();
    getMonths().then(
      t.guard((m: string[]) => {
        setMonths(m);
        // An import refetches the list: keep the month being viewed instead of jumping to the newest.
        setMonth((cur) => (m.includes(cur) ? cur : (m[0] ?? "")));
      }),
      t.guard(fail),
    );
    return t.stop;
  }, [imports]);

  useEffect(() => {
    const t = track();
    getTrends().then(
      t.guard(setTrends),
      t.guard(() => {
        setTrends("error");
      }),
    );
    getSubscriptions().then(
      t.guard(setSubs),
      t.guard(() => {
        setSubs("error");
      }),
    );
    getReview().then(
      t.guard(setReview),
      t.guard(() => {
        setReview("error");
      }),
    );
    return t.stop;
  }, [version]);

  const merchantsKey = `${month}/${selectedCategory ?? ""}`;
  useEffect(() => {
    if (!month) return;
    const t = track();
    getMerchants(month, selectedCategory ?? undefined).then(
      t.guard((rows: MerchantRow[]) => {
        setMerchants({ key: merchantsKey, rows });
      }),
      t.guard(() => {
        setMerchants("error");
      }),
    );
    return t.stop;
  }, [month, selectedCategory, merchantsKey, version]);

  useEffect(() => {
    if (!month) return;
    const t = track();
    getTransactions(month).then(
      t.guard((rows: Transaction[]) => {
        setTxns({ month, rows });
      }),
      t.guard(() => {
        setTxns("error");
      }),
    );
    return t.stop;
  }, [month, version]);

  useEffect(() => {
    if (!month) return;
    const t = track();
    getOverview(month).then(
      t.guard((o: OverviewData | null) => {
        setOverview(o);
        // A selection the new month doesn't have is dropped, not kept for later.
        if (o) setSelectedCategory((c) => (o.by_category.some((r) => r.category === c) ? c : null));
      }),
      t.guard(fail),
    );
    return t.stop;
  }, [month, version]);


  const hasData = !failed && months !== undefined && months.length > 0 && overview !== null;
  const reviewCount = Array.isArray(review) ? review.length : 0;

  const importCell = (
    <div key="import" id="import" className="cell c-12">
      <ImportPanel
        onImported={() => {
          // Stay where the results are shown, also when the first import swaps the empty state for data.
          setTab("import");
          setImports((n) => n + 1);
          setVersion((v) => v + 1);
        }}
      />
    </div>
  );

  const t = themes[theme];
  const vars = {
    "--bg": t.bg,
    "--surface": t.surface,
    "--raised": t.raised,
    "--border": t.border,
    "--text": t.text,
    "--muted": t.textMuted,
    "--focus": t.focus,
    "--sidebar": t.sidebar,
    "--accent": t.accent,
    "--accent-ink": t.accentInk,
    "--over": t.over,
    "--under": t.under,
    "--sans": type.sans,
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
    "--s6": `${String(space[6])}px`,
    "--s7": `${String(space[7])}px`,
    "--r-sm": `${String(radius.sm)}px`,
    "--r-md": `${String(radius.md)}px`,
    "--r-lg": `${String(radius.lg)}px`,
    "--r-pill": `${String(radius.pill)}px`,
    "--elev-1": elevation[theme][1],
    "--elev-2": elevation[theme][2],
    colorScheme: theme,
  } as CSSProperties;

  const cells: ReactNode[] = [];
  let notice: ReactNode = null;
  let timeline: ReactNode = null;
  if (failed) notice = <p className="notice">Couldn&apos;t load data.</p>;
  else if (!months) notice = <p className="notice">Loading…</p>;
  else if (months.length === 0 || overview === null) {
    notice = <p className="notice">No transactions yet. Import a statement below.</p>;
    cells.push(importCell);
  } else if (overview === undefined) {
    // Keep the import cell mounted so its results survive the first import's refetch.
    notice = <p className="notice">Loading…</p>;
    cells.push(importCell);
  } else {
    timeline = (
      <div className="timeline">
        <MonthScrubber months={months} value={month} onChange={setMonth} />
      </div>
    );
    const panels: Record<Tab, ReactNode[]> = {
      overview: [
        <div key="hero" id="overview" className="cell c-8">
          <Overview data={overview} theme={theme} />
        </div>,
        <div key="insights" className="cell c-4">
          <Insights items={overview.insights} swapKey={overview.month} />
        </div>,
        <div key="spending" id="spending" className="cell c-7">
          <Panel title="Where the money went" swapKey={overview.month}>
            <MonthSummary rows={overview.by_category} month={overview.month} />
            <p className="panel-sub">The tick on each bar is your 3-month average. Pick a category to see its merchants.</p>
            <CategoryBreakdown
              rows={overview.by_category}
              caption={`Spending by category, ${monthLabel(overview.month)}`}
              onSelect={setSelectedCategory}
              theme={theme}
              selected={selectedCategory}
            />
          </Panel>
        </div>,
        <div key="merchants" className="cell c-5">
          {merchants === "error" ? (
            <PanelNotice title="Merchants" text="Couldn't load merchants." />
          ) : merchants?.key === merchantsKey ? (
            <Merchants
              rows={merchants.rows}
              month={month}
              category={selectedCategory}
              onShowAll={() => {
                setSelectedCategory(null);
              }}
            />
          ) : (
            <PanelNotice title="Merchants" text="Loading merchants…" />
          )}
        </div>,
      ],
      trends: [
        <div key="trends" id="trends" className="cell c-12">
          {trends === "error" ? (
            <PanelNotice title="Trends" text="Couldn't load trends." />
          ) : (
            trends && <Trends data={trends} theme={theme} />
          )}
        </div>,
      ],
      transactions: [
        <div key="transactions" id="transactions" className="cell c-12">
          {txns === "error" ? (
            <PanelNotice title="Transactions" text="Couldn't load transactions." />
          ) : txns?.month === month ? (
            <Transactions
              rows={txns.rows}
              month={month}
              onChanged={(id: string, category: Cat) => {
                setTxns({
                  month,
                  rows: txns.rows.map((r) => (r.id === id ? { ...r, category } : r)),
                });
                setVersion((v) => v + 1);
              }}
            />
          ) : (
            <PanelNotice title="Transactions" text="Loading transactions…" />
          )}
        </div>,
      ],
      recurring: [
        <div key="recurring" id="recurring" className="cell c-12">
          {subs === "error" ? (
            <PanelNotice title="Subscriptions" text="Couldn't load subscriptions." />
          ) : (
            subs && <Subscriptions rows={subs} />
          )}
        </div>,
      ],
      review: [
        <div key="review" id="review" className="cell c-12">
          {review === "error" ? (
            <PanelNotice title="Review" text="Couldn't load the review queue." />
          ) : (
            review && (
              <ReviewQueue
                items={review}
                onApplied={() => {
                  setVersion((v) => v + 1);
                }}
              />
            )
          )}
        </div>,
      ],
      import: [importCell],
    };
    cells.push(...panels[tab]);
  }

  return (
    <MotionConfig
      reducedMotion={reduced ? "always" : "never"}
      // Default for 2D panel enters (DESIGN §6); components with their own timing pass it explicitly.
      transition={{
        duration: (reduced ? motion.reducedMs : motion.panelMs) / 1000,
        ease: motion.panelEasing,
      }}
    >
      <div className="shell" style={vars}>
        <Sidebar hasData={hasData} reviewCount={reviewCount} tab={hasData ? tab : "import"} onTab={setTab} />
        <main className="main">
          <header className="topbar">
            <div>
              <h1>{hasData ? monthLabel(month) : "Budget"}</h1>
              <p className="sub">{hasData ? TAB_TITLE[tab] : "Private, local spending tracker"}</p>
            </div>
            {hasData && (
              <div className="actions">
                <label className="select">
                  <span className="visually-hidden">Select month</span>
                  <select
                    value={month}
                    onChange={(e) => {
                      setMonth(e.target.value);
                    }}
                  >
                    {months.map((m) => (
                      <option key={m} value={m}>
                        {monthLabel(m)}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    setTab("import");
                  }}
                >
                  <Icon name="import" size={16} />
                  Import statements
                </button>
              </div>
            )}
          </header>
          {timeline}
          {notice}
          <div className="grid">{cells}</div>
        </main>
      </div>
    </MotionConfig>
  );
}
