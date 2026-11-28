import type { Insight } from "../api/types";
import { Panel } from "./Panel";

export function Insights({ items, swapKey = "" }: { items: Insight[]; swapKey?: string }) {
  return (
    <Panel title="Insights" swapKey={swapKey}>
      {items.length > 0 ? (
        <ul className="insights">
          {items.map((i, n) => (
            <li key={`${String(n)}-${i.kind}`}>{i.text}</li>
          ))}
        </ul>
      ) : (
        <p className="notice">Nothing stands out this month.</p>
      )}
    </Panel>
  );
}
