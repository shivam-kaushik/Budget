import { motion as m } from "motion/react";
import { Icon, type IconName } from "./Icon";

export type Tab = "overview" | "trends" | "transactions" | "recurring" | "review" | "import";

const ITEMS: { id: Tab; label: string; icon: IconName; needsData: boolean }[] = [
  { id: "overview", label: "Overview", icon: "overview", needsData: true },
  { id: "trends", label: "Trends", icon: "trends", needsData: true },
  { id: "transactions", label: "Transactions", icon: "spending", needsData: true },
  { id: "recurring", label: "Recurring", icon: "recurring", needsData: true },
  { id: "review", label: "Review", icon: "review", needsData: true },
  { id: "import", label: "Import", icon: "import", needsData: false },
];

function Mark() {
  return (
    <svg className="brand-mark" width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
      <rect width="28" height="28" rx="8" fill="var(--accent)" />
      <path d="M8 20v-5M14 20V8M20 20v-8" stroke="var(--accent-ink)" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
}

export function Sidebar({
  hasData,
  reviewCount,
  tab,
  onTab,
}: {
  hasData: boolean;
  reviewCount: number;
  tab: Tab;
  onTab: (t: Tab) => void;
}) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <Mark />
        <span>Budget</span>
      </div>
      <nav aria-label="Sections">
        <ul>
          {ITEMS.filter((i) => hasData || !i.needsData).map((i) => (
            <li key={i.id}>
              <button
                type="button"
                aria-current={tab === i.id ? "page" : undefined}
                onClick={() => {
                  onTab(i.id);
                }}
              >
                {tab === i.id && (
                  <m.span
                    className="nav-pill"
                    layoutId="nav-pill"
                    transition={{ type: "spring", stiffness: 500, damping: 36 }}
                  />
                )}
                <Icon name={i.icon} />
                <span className="nav-label">{i.label}</span>
                {i.id === "review" && reviewCount > 0 && (
                  <span className="badge" aria-label={`${String(reviewCount)} to review`}>
                    {reviewCount}
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <p className="privacy">
        <Icon name="lock" size={16} />
        <span>Stays on this computer. Nothing is uploaded anywhere.</span>
      </p>
    </aside>
  );
}
