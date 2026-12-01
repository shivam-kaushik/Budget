import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import merchants from "./__fixtures__/merchants.json";
import transactions from "./__fixtures__/transactions.json";
import months from "./__fixtures__/months.json";
import overview from "./__fixtures__/overview.json";
import review from "./__fixtures__/review.json";
import subscriptions from "./__fixtures__/subscriptions.json";
import trends from "./__fixtures__/trends.json";
import {
  ApiError,
  getMerchants,
  getMonths,
  getOverview,
  getReview,
  getSubscriptions,
  getTransactions,
  getTrends,
  postImport,
  postReview,
  postTransactionCategory,
} from "./client";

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

const url = (r: Request) => new URL(r.url);

describe("client", () => {
  it("getMonths", async () => {
    server.use(
      http.get("*/api/months", ({ request }) => {
        expect(request.headers.get("accept")).toBe("application/json");
        return HttpResponse.json(months);
      }),
    );
    expect(await getMonths()).toEqual(months);
  });

  it("getOverview sends month and returns data", async () => {
    server.use(
      http.get("*/api/overview", ({ request }) => {
        expect(url(request).searchParams.get("month")).toBe("2026-08");
        return HttpResponse.json(overview);
      }),
    );
    expect(await getOverview("2026-08")).toEqual(overview);
  });

  it("getOverview returns null on 404", async () => {
    server.use(http.get("*/api/overview", () => new HttpResponse("no data", { status: 404 })));
    expect(await getOverview("2026-08")).toBeNull();
  });

  it("getOverview throws on other errors", async () => {
    server.use(http.get("*/api/overview", () => new HttpResponse("x", { status: 422 })));
    await expect(getOverview("bad")).rejects.toMatchObject({ status: 422 });
  });

  it("getTrends, getSubscriptions, getReview", async () => {
    server.use(
      http.get("*/api/trends", () => HttpResponse.json(trends)),
      http.get("*/api/subscriptions", () => HttpResponse.json(subscriptions)),
      http.get("*/api/review", () => HttpResponse.json(review)),
    );
    expect(await getTrends()).toEqual(trends);
    expect(await getSubscriptions()).toEqual(subscriptions);
    expect(await getReview()).toEqual(review);
  });

  it("getMerchants omits category when undefined", async () => {
    server.use(
      http.get("*/api/merchants", ({ request }) => {
        const p = url(request).searchParams;
        expect(p.get("month")).toBe("2026-08");
        expect(p.has("category")).toBe(false);
        return HttpResponse.json(merchants);
      }),
    );
    expect(await getMerchants("2026-08")).toEqual(merchants);
  });

  it("getMerchants sends category encoded", async () => {
    server.use(
      http.get("*/api/merchants", ({ request }) => {
        expect(url(request).searchParams.get("category")).toBe("Car/Gas");
        expect(url(request).search).toContain("category=Car%2FGas");
        return HttpResponse.json(merchants);
      }),
    );
    await getMerchants("2026-08", "Car/Gas");
  });

  it("getTransactions sends the month", async () => {
    server.use(
      http.get("*/api/transactions", ({ request }) => {
        expect(url(request).searchParams.get("month")).toBe("2026-08");
        return HttpResponse.json(transactions);
      }),
    );
    expect(await getTransactions("2026-08")).toEqual(transactions);
  });

  it("postTransactionCategory posts id and category as JSON", async () => {
    server.use(
      http.post("*/api/transactions/category", async ({ request }) => {
        expect(await request.json()).toEqual({ id: "seed12", category: "Dining" });
        return HttpResponse.json({ updated: 1 });
      }),
    );
    expect(await postTransactionCategory("seed12", "Dining")).toEqual({ updated: 1 });
  });

  it("postTransactionCategory throws on 404", async () => {
    server.use(http.post("*/api/transactions/category", () => new HttpResponse(null, { status: 404 })));
    await expect(postTransactionCategory("x", "Dining")).rejects.toMatchObject({ status: 404 });
  });

  it("500 throws ApiError without the body", async () => {
    server.use(http.get("*/api/months", () => new HttpResponse("SECRET merchant", { status: 500 })));
    const err = await getMonths().catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toBeInstanceOf(Error);
    expect((err as ApiError).status).toBe(500);
    expect((err as ApiError).message).toBe("request failed (500)");
  });

  it("2xx with a bad body throws ApiError(0)", async () => {
    server.use(
      http.get("*/api/months", () => HttpResponse.json({ nope: 1 })),
      http.get("*/api/trends", () => HttpResponse.json({ nope: 1 })),
      http.get("*/api/merchants", () => HttpResponse.json({ nope: 1 })),
      http.get("*/api/subscriptions", () => HttpResponse.json({ nope: 1 })),
      http.get("*/api/review", () => HttpResponse.json({ nope: 1 })),
      http.get("*/api/overview", () => HttpResponse.json({ nope: 1 })),
      http.post("*/api/review", () => HttpResponse.json({ nope: 1 })),
    );
    const calls = [
      getMonths(),
      getTrends(),
      getMerchants("2026-08"),
      getSubscriptions(),
      getReview(),
      getOverview("2026-08"),
      postReview("A", "Dining"),
    ];
    for (const c of calls) {
      await expect(c).rejects.toMatchObject({ status: 0, message: "request failed (0)" });
    }
  });

  it("postReview sends JSON", async () => {
    server.use(
      http.post("*/api/review", async ({ request }) => {
        expect(request.headers.get("content-type")).toBe("application/json");
        expect(request.headers.get("accept")).toBe("application/json");
        expect(await request.json()).toEqual({ merchant: "ZZQX THING", category: "Dining" });
        return HttpResponse.json({ updated: 2 });
      }),
    );
    expect(await postReview("ZZQX THING", "Dining")).toEqual({ updated: 2 });
  });

  it("postReview rejects a non-integer updated", async () => {
    server.use(http.post("*/api/review", () => HttpResponse.json({ updated: 1.5 })));
    await expect(postReview("A", "Dining")).rejects.toMatchObject({ status: 0 });
  });

  it("postReview 422 throws ApiError", async () => {
    server.use(http.post("*/api/review", () => new HttpResponse("detail", { status: 422 })));
    await expect(postReview("A", "Uncategorized")).rejects.toMatchObject({ status: 422 });
  });
});

describe("postImport", () => {
  const file = () => new File(["x"], "s.pdf");
  const body = {
    source: "pdf", parsed: 1, added: 1, duplicates: 0, pending_skipped: 0,
    overlap: false, uncategorized: 0, removed: {},
  }; // prettier-ignore

  it("sends the raw file as octet-stream", async () => {
    server.use(
      http.post("*/api/import", ({ request }) => {
        expect(request.headers.get("content-type")).toBe("application/octet-stream");
        return HttpResponse.json(body);
      }),
    );
    expect(await postImport(file())).toEqual(body);
  });

  it("carries the server's text on 422 and 413", async () => {
    server.use(http.post("*/api/import", () => HttpResponse.json({ detail: "bad row 3" }, { status: 422 })));
    await expect(postImport(file())).rejects.toMatchObject({ status: 422, detail: "bad row 3" });
    server.use(http.post("*/api/import", () => HttpResponse.json({ detail: "file too large" }, { status: 413 })));
    await expect(postImport(file())).rejects.toMatchObject({ status: 413, detail: "file too large" });
  });

  it("has no detail when the 422 body is not text", async () => {
    server.use(http.post("*/api/import", () => new HttpResponse("nope", { status: 422 })));
    await expect(postImport(file())).rejects.toMatchObject({ status: 422, detail: undefined });
    server.use(http.post("*/api/import", () => HttpResponse.json({ detail: [1] }, { status: 422 })));
    await expect(postImport(file())).rejects.toMatchObject({ detail: undefined });
  });

  it("rejects a malformed success body and other statuses without detail", async () => {
    server.use(http.post("*/api/import", () => HttpResponse.json({ ...body, added: "1" })));
    await expect(postImport(file())).rejects.toMatchObject({ status: 0 });
    server.use(http.post("*/api/import", () => new HttpResponse("secret", { status: 500 })));
    await expect(postImport(file())).rejects.toMatchObject({ status: 500, detail: undefined });
  });
});
