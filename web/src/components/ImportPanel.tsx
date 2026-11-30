import { useRef, useState, type DragEvent } from "react";
import { ApiError, postImport } from "../api/client";
import type { ImportResult } from "../api/types";
import { Icon } from "./Icon";
import { Panel } from "./Panel";

interface Item {
  id: number;
  name: string;
  state: "working" | "done" | "failed";
  text: string;
}

function describe(r: ImportResult): string {
  const kinds = Object.entries(r.removed).map(([k, n]) => `${k} ×${String(n)}`);
  return [
    `${String(r.added)} added`,
    r.duplicates > 0 ? `${String(r.duplicates)} already imported` : "",
    kinds.length > 0 ? `removed: ${kinds.join(", ")}` : "",
    r.overlap && r.added > 0 ? "overlaps dates already imported" : "",
  ]
    .filter(Boolean)
    .join(" · ");
}

// Only the server's own 422/413 text is shown; it never carries statement text.
function failure(e: unknown): string {
  const detail = e instanceof ApiError ? e.detail : undefined;
  const status =
    e instanceof ApiError && e.status > 0 ? ` (${String(e.status)})` : "";
  return detail ?? `failed${status}`;
}

export function ImportPanel({ onImported }: { onImported: () => void }) {
  const [items, setItems] = useState<Item[]>([]);
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const next = useRef(0);

  const patch = (id: number, change: Partial<Item>) => {
    setItems((all) => all.map((i) => (i.id === id ? { ...i, ...change } : i)));
  };

  // One file at a time: the server writes one import at a time, and results stay in order.
  const run = async (files: File[]) => {
    if (busy || files.length === 0) return;
    setBusy(true);
    let any = false;
    for (const file of files) {
      const id = next.current++;
      setItems((all) => [
        ...all,
        { id, name: file.name, state: "working", text: "Importing…" },
      ]);
      try {
        patch(id, { state: "done", text: describe(await postImport(file)) });
        any = true;
      } catch (e) {
        patch(id, { state: "failed", text: failure(e) });
      }
    }
    setBusy(false);
    if (any) onImported();
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    void run(Array.from(e.dataTransfer.files));
  };

  return (
    <Panel title="Import statements">
      <div
        role="presentation"
        className="drop-zone"
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => {
          setOver(false);
        }}
        onDrop={onDrop}
      >
        <label className={over ? "drop drop-over" : "drop"}>
          <input
            type="file"
            multiple
            className="sr-only"
            aria-label="Choose statement files"
            accept=".pdf,.csv,.ofx,.qfx"
            disabled={busy}
            onChange={(e) => {
              const files = Array.from(e.target.files as FileList); // never null for type=file
              e.target.value = ""; // lets the same file be chosen again
              void run(files);
            }}
          />
          <Icon name="import" size={22} />
          <span className="drop-title">
            {items.length > 0
              ? "Add more statements"
              : "Drop statements here or click to browse"}
          </span>
          <span className="drop-sub">
            PDF, CSV or OFX. Select as many as you like.
          </span>
        </label>
      </div>
      {items.length > 0 && (
        <>
          <ul className="files" aria-live="polite">
            {items.map((i) => (
              <li key={i.id} className={`file file-${i.state}`}>
                <Icon
                  name={
                    i.state === "working"
                      ? "spinner"
                      : i.state === "done"
                        ? "check"
                        : "x"
                  }
                  size={16}
                />
                <span className="file-name">{i.name}</span>
                <span className="file-text">{i.text}</span>
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => {
              setItems([]);
            }}
          >
            Clear list
          </button>
        </>
      )}
      <p className="panel-sub">
        Read on this computer only. Names, card numbers and addresses are
        removed before anything is saved, and the file itself is never kept.
      </p>
    </Panel>
  );
}
