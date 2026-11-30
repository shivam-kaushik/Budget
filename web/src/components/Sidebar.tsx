import { Icon, type IconName } from "./Icon";

const ITEMS: { id: string; label: string; icon: IconName; needsData: boolean }[] = [
  { id: "overview", label: "Overview", icon: "overview", needsData: true },
  { id: "spending", label: "Spending", icon: "spending", needsData: true },
  { id: "trends", label: "Trends", icon: "trends", needsData: true },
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

export function Sidebar({ hasData, reviewCount }: { hasData: boolean; reviewCount: number }) {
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
              <a href={`#${i.id}`}>
                <Icon name={i.icon} />
                <span>{i.label}</span>
                {i.id === "review" && reviewCount > 0 && (
                  <span className="badge" aria-label={`${String(reviewCount)} to review`}>
                    {reviewCount}
                  </span>
                )}
              </a>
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
