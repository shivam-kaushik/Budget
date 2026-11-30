import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { ImportPanel } from "./ImportPanel";

const server = setupServer();
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

const result = {
  source: "pdf", parsed: 3, added: 2, duplicates: 0, pending_skipped: 0,
  overlap: false, uncategorized: 1, removed: {},
}; // prettier-ignore
const file = (name: string, body = "%PDF-1.4") => new File([body], name, { type: "application/pdf" });
const input = () => screen.getByLabelText("Choose statement files");
const rowOf = (name: string) => screen.getByText(name).closest("li") as HTMLElement;
const ok = (body: object = result) => http.post("*/api/import", () => HttpResponse.json(body));

describe("ImportPanel", () => {
  it("accepts several PDF, CSV or OFX files and states the privacy promise", () => {
    render(<ImportPanel onImported={vi.fn()} />);
    expect(input()).toHaveAttribute("multiple");
    expect(input()).toHaveAttribute("accept", ".pdf,.csv,.ofx,.qfx");
    expect(screen.getByText(/never kept/)).toBeInTheDocument();
    expect(screen.getByText("Drop statements here or click to browse")).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });

  it("uploads each file raw, in order, and refetches once at the end", async () => {
    const seen: string[] = [];
    server.use(
      http.post("*/api/import", async ({ request }) => {
        seen.push(`${request.headers.get("content-type") ?? ""}:${String((await request.arrayBuffer()).byteLength)}`);
        return HttpResponse.json(result);
      }),
    );
    const onImported = vi.fn();
    render(<ImportPanel onImported={onImported} />);
    await userEvent.upload(input(), [file("a.pdf"), file("b.pdf", "%PDF-1.4 more")]);
    await waitFor(() => {
      expect(within(rowOf("b.pdf")).getByText("2 added")).toBeInTheDocument();
    });
    expect(within(rowOf("a.pdf")).getByText("2 added")).toBeInTheDocument();
    expect(seen).toEqual(["application/octet-stream:8", "application/octet-stream:13"]);
    expect(onImported).toHaveBeenCalledTimes(1);
  });

  it("keeps earlier results and offers more after an import", async () => {
    server.use(ok());
    render(<ImportPanel onImported={vi.fn()} />);
    await userEvent.upload(input(), file("first.pdf"));
    await screen.findByText("2 added");
    expect(screen.getByText("Add more statements")).toBeInTheDocument();
    expect(input()).not.toBeDisabled();
    await userEvent.upload(input(), file("second.pdf"));
    await waitFor(() => {
      expect(within(rowOf("second.pdf")).getByText("2 added")).toBeInTheDocument();
    });
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
  });

  it("disables the picker while importing, and a failed file does not stop the rest", async () => {
    let release = () => {};
    const gate = new Promise<void>((r) => (release = r));
    server.use(
      http.post("*/api/import", async ({ request }) => {
        const size = (await request.arrayBuffer()).byteLength;
        if (size === 3) {
          await gate;
          return HttpResponse.json({ detail: "no transactions found in PDF" }, { status: 422 });
        }
        return HttpResponse.json({ ...result, added: 1, duplicates: 4, overlap: true, removed: { card: 2 } });
      }),
    );
    const onImported = vi.fn();
    render(<ImportPanel onImported={onImported} />);
    await userEvent.upload(input(), [file("bad.pdf", "abc"), file("good.pdf")]);
    expect(input()).toBeDisabled();
    expect(within(rowOf("bad.pdf")).getByText("Importing…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Clear list" })).toBeDisabled();
    release();
    await waitFor(() => {
      expect(within(rowOf("good.pdf")).getByText(/1 added/)).toBeInTheDocument();
    });
    expect(within(rowOf("bad.pdf")).getByText("no transactions found in PDF")).toBeInTheDocument();
    expect(rowOf("good.pdf")).toHaveTextContent("1 added · 4 already imported · removed: card ×2 · overlaps dates already imported");
    expect(rowOf("bad.pdf")).toHaveClass("file-failed");
    expect(onImported).toHaveBeenCalledTimes(1);
    expect(input()).not.toBeDisabled();
  });

  it("shows only a status for other failures and does not refetch when all fail", async () => {
    server.use(http.post("*/api/import", () => new HttpResponse("db exploded", { status: 500 })));
    const onImported = vi.fn();
    render(<ImportPanel onImported={onImported} />);
    await userEvent.upload(input(), file("x.pdf"));
    expect(await screen.findByText("failed (500)")).toBeInTheDocument();
    expect(screen.queryByText(/exploded/)).not.toBeInTheDocument();
    expect(onImported).not.toHaveBeenCalled();
  });

  it("shows a plain failure when the request itself fails", async () => {
    server.use(http.post("*/api/import", () => HttpResponse.error()));
    render(<ImportPanel onImported={vi.fn()} />);
    await userEvent.upload(input(), file("x.pdf"));
    expect(await screen.findByText("failed")).toBeInTheDocument();
  });

  it("imports files dropped on the zone and highlights it while dragging", async () => {
    server.use(ok());
    const onImported = vi.fn();
    render(<ImportPanel onImported={onImported} />);
    const zone = screen.getByText("Drop statements here or click to browse").closest("label") as HTMLElement;
    fireEvent.dragOver(zone);
    expect(zone).toHaveClass("drop-over");
    fireEvent.dragLeave(zone);
    expect(zone).not.toHaveClass("drop-over");
    fireEvent.dragOver(zone);
    fireEvent.drop(zone, { dataTransfer: { files: [file("dropped.pdf")] } });
    expect(zone).not.toHaveClass("drop-over");
    expect(await screen.findByText("dropped.pdf")).toBeInTheDocument();
    await waitFor(() => {
      expect(onImported).toHaveBeenCalledTimes(1);
    });
  });

  it("ignores a cancelled dialog and an empty drop", () => {
    render(<ImportPanel onImported={vi.fn()} />);
    fireEvent.change(input(), { target: { files: [] } });
    fireEvent.drop(screen.getByText("Drop statements here or click to browse").closest("label") as HTMLElement, {
      dataTransfer: { files: [] },
    });
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });

  it("clears the list", async () => {
    server.use(ok());
    render(<ImportPanel onImported={vi.fn()} />);
    await userEvent.upload(input(), file("a.pdf"));
    await screen.findByText("2 added");
    await userEvent.click(screen.getByRole("button", { name: "Clear list" }));
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
    expect(screen.getByText("Drop statements here or click to browse")).toBeInTheDocument();
  });
});
