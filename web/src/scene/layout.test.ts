import fc from "fast-check";
import * as THREE from "three";
import type { CategoryDelta, Subscription } from "../api/types";
import { fmtCents } from "../lib/money";
import { CATEGORIES, scene } from "../design/tokens";
import {
  cameraFor,
  interpolateTowers,
  layoutRings,
  layoutTowers,
  type TowerSpec,
} from "./layout";
import { palette } from "./palette";

const row = (
  category: CategoryDelta["category"],
  current_cents: number,
): CategoryDelta => ({
  category,
  current_cents,
  baseline_cents: 0,
  delta_pct: null,
});
const arbRows = fc
  .shuffledSubarray([...CATEGORIES], { minLength: 0, maxLength: 13 })
  .chain((cats) =>
    fc
      .array(fc.integer({ min: 0, max: 1e9 }), {
        minLength: cats.length,
        maxLength: cats.length,
      })
      .map((cents) => cats.map((c, i) => row(c, cents[i] as number))),
  );
const arbTheme = fc.constantFrom("light" as const, "dark" as const);

describe("layoutTowers", () => {
  test("empty input gives []", () => {
    expect(layoutTowers([], "light")).toEqual([]);
  });

  test("one category sits at the origin at maxHeight", () => {
    const [t, ...rest] = layoutTowers([row("Dining", 1234)], "dark");
    expect(rest).toEqual([]);
    expect(t).toEqual({
      category: "Dining",
      x: 0,
      z: 0,
      height: 10,
      colour: palette.Dining.dark,
      cents: 1234,
      label: "$12.34",
    });
  });

  test("custom maxHeight and spacing are honoured", () => {
    const ts = layoutTowers([row("Dining", 100), row("Bills", 50)], "light", {
      maxHeight: 4,
      spacing: 2,
    });
    expect(ts.map((t) => t.height)).toEqual([4, 2]);
    expect(Math.abs((ts[0] as TowerSpec).x - (ts[1] as TowerSpec).x)).toBe(2);
  });

  test("zero, negative and all-zero spend give height 0, labelled", () => {
    const ts = layoutTowers(
      [row("Dining", 500), row("Bills", 0), row("Travel", -250)],
      "light",
    );
    expect(ts.map((t) => t.height)).toEqual([10, 0, 0]);
    expect(ts[2]?.label).toBe("-$2.50");
    expect(
      layoutTowers([row("Bills", 0), row("Travel", -5)], "light").map(
        (t) => t.height,
      ),
    ).toEqual([0, 0]);
  });

  test("tiny non-zero spend is floored at 0.05", () => {
    const ts = layoutTowers([row("Dining", 1e9), row("Bills", 1)], "light");
    expect(ts[1]?.height).toBe(scene.minHeight);
  });

  test("partial last row is centred on the centroid of occupied cells", () => {
    const ts = layoutTowers(
      [row("Dining", 5), row("Bills", 4), row("Travel", 3)],
      "light",
    );
    // 2 columns; cells (0,0) (1,0) (0,1): centroid col 1/3, row 1/3
    expect(ts.map((t) => [t.x, t.z])).toEqual([
      [(0 - 1 / 3) * 1.6, (0 - 1 / 3) * 1.6],
      [(1 - 1 / 3) * 1.6, (0 - 1 / 3) * 1.6],
      [(0 - 1 / 3) * 1.6, (1 - 1 / 3) * 1.6],
    ]);
  });

  test("properties", () => {
    fc.assert(
      fc.property(arbRows, arbTheme, (rows, theme) => {
        const ts = layoutTowers(rows, theme);
        expect(ts).toHaveLength(rows.length);
        if (ts.length === 0) return;
        const maxCents = Math.max(...rows.map((r) => r.current_cents));
        const cx = ts.reduce((a, t) => a + t.x, 0) / ts.length;
        const cz = ts.reduce((a, t) => a + t.z, 0) / ts.length;
        expect(Math.abs(cx)).toBeLessThan(1e-9);
        expect(Math.abs(cz)).toBeLessThan(1e-9);
        expect(new Set(ts.map((t) => String([t.x, t.z]))).size).toBe(ts.length);
        for (let i = 0; i < ts.length; i++) {
          const t = ts[i] as TowerSpec;
          expect(t.height).toBeGreaterThanOrEqual(0);
          expect(t.height).toBeLessThanOrEqual(10);
          if (t.cents > 0) expect(t.height).toBeGreaterThanOrEqual(0.05);
          else expect(t.height).toBe(0);
          expect(t.label).toBe(fmtCents(t.cents));
          expect(t.colour).toBe(palette[t.category][theme]);
          if (i > 0)
            expect(t.cents).toBeLessThanOrEqual((ts[i - 1] as TowerSpec).cents);
        }
        if (maxCents > 0) expect(Math.max(...ts.map((t) => t.height))).toBe(10);
      }),
    );
  });
});

describe("interpolateTowers", () => {
  const a = layoutTowers(
    [row("Dining", 100), row("Bills", 50), row("Travel", 10)],
    "light",
  );
  const b = layoutTowers(
    [row("Dining", 20), row("Bills", 90), row("Health", 70)],
    "dark",
  );

  test("added and removed categories animate to/from 0, order is to then removed", () => {
    const mid = interpolateTowers(a, b, 0.5);
    expect(mid.map((t) => t.category)).toEqual([
      "Bills",
      "Health",
      "Dining",
      "Travel",
    ]);
    const start = interpolateTowers(a, b, 0);
    expect(start.find((t) => t.category === "Health")?.height).toBe(0);
    const end = interpolateTowers(a, b, 1);
    expect(end.find((t) => t.category === "Travel")?.height).toBe(0);
    expect(end.find((t) => t.category === "Travel")?.cents).toBe(0);
    expect(end.slice(0, 3)).toEqual(b);
  });

  test("t is clamped and colour switches halfway", () => {
    expect(interpolateTowers(a, b, -3)).toEqual(interpolateTowers(a, b, 0));
    expect(interpolateTowers(a, b, 9)).toEqual(interpolateTowers(a, b, 1));
    const bills = (t: number) =>
      interpolateTowers(a, b, t).find((x) => x.category === "Bills");
    expect(bills(0.25)?.colour).toBe(palette.Bills.light);
    expect(bills(0.75)?.colour).toBe(palette.Bills.dark);
  });

  test("properties", () => {
    fc.assert(
      fc.property(
        arbRows,
        arbRows,
        fc.double({ min: 0, max: 1, noNaN: true }),
        (r1, r2, t) => {
          const from = layoutTowers(r1, "light");
          const to = layoutTowers(r2, "light");
          const start = interpolateTowers(from, to, 0);
          for (const f of from)
            expect(start.find((x) => x.category === f.category)).toEqual(f);
          expect(interpolateTowers(from, to, 1).slice(0, to.length)).toEqual(
            to,
          );
          const t2 = Math.min(1, t + 0.1);
          const m1 = interpolateTowers(from, to, t);
          const m2 = interpolateTowers(from, to, t2);
          for (const x of m1) {
            const y = m2.find((q) => q.category === x.category) as TowerSpec;
            const target =
              to.find((q) => q.category === x.category)?.height ?? 0;
            const start =
              from.find((q) => q.category === x.category)?.height ?? 0;
            if (target >= start)
              expect(y.height).toBeGreaterThanOrEqual(x.height - 1e-9);
            else expect(y.height).toBeLessThanOrEqual(x.height + 1e-9);
            expect(x.label).toBe(fmtCents(x.cents));
          }
        },
      ),
    );
  });
});

const sub = (merchant: string): Subscription => ({
  merchant,
  typical_cents: 100,
  cadence: "monthly",
  last_date: "2026-01-01",
});

describe("layoutRings", () => {
  test("no subs gives no rings", () => {
    expect(layoutRings([], [])).toEqual([]);
  });

  test("one ring per sub, outside the grid, spread by 0.4", () => {
    fc.assert(
      fc.property(arbRows, fc.integer({ min: 0, max: 8 }), (rows, n) => {
        const towers = layoutTowers(rows, "light");
        const rings = layoutRings(
          Array.from({ length: n }, (_, i) => sub("m" + String(i))),
          towers,
        );
        expect(rings).toHaveLength(n);
        const corner = Math.max(
          0,
          ...towers.map((t) =>
            Math.hypot(Math.abs(t.x) + 0.5, Math.abs(t.z) + 0.5),
          ),
        );
        rings.forEach((r, i) => {
          expect(r.merchant).toBe("m" + String(i));
          expect(r.radius).toBeGreaterThan(corner);
          expect(r.radius).toBeCloseTo(
            (rings[0] as { radius: number }).radius + i * 0.4,
            9,
          );
          expect(r.y).toBeGreaterThanOrEqual(0);
        });
      }),
    );
  });
});

describe("cameraFor", () => {
  const corners = (ts: TowerSpec[]): THREE.Vector3[] => {
    const h = scene.footprint / 2;
    return ts.flatMap((t) =>
      [-h, h].flatMap((dx) =>
        [0, t.height].flatMap((y) =>
          [-h, h].map((dz) => new THREE.Vector3(t.x + dx, y, t.z + dz)),
        ),
      ),
    );
  };
  const inView = (ts: TowerSpec[], aspect: number): boolean => {
    const { position, target } = cameraFor(ts);
    const cam = new THREE.PerspectiveCamera(scene.fovDeg, aspect, 0.1, 1000);
    cam.position.set(...position);
    cam.lookAt(...target);
    cam.updateMatrixWorld();
    cam.updateProjectionMatrix();
    const f = new THREE.Frustum().setFromProjectionMatrix(
      new THREE.Matrix4().multiplyMatrices(
        cam.projectionMatrix,
        cam.matrixWorldInverse,
      ),
    );
    return corners(ts).every((p) => f.containsPoint(p));
  };

  test("empty towers frame a unit grid", () => {
    const { position, target } = cameraFor([]);
    expect(position.every(Number.isFinite)).toBe(true);
    expect(target).toEqual([0, scene.maxHeight / 2, 0]);
  });

  test("camera sits at the token elevation and azimuth", () => {
    const { position, target } = cameraFor(
      layoutTowers([row("Dining", 5)], "light"),
    );
    const d = new THREE.Vector3(...position).sub(new THREE.Vector3(...target));
    expect(THREE.MathUtils.radToDeg(Math.asin(d.y / d.length()))).toBeCloseTo(
      scene.cameraElevationDeg,
      6,
    );
    expect(THREE.MathUtils.radToDeg(Math.atan2(d.x, d.z))).toBeCloseTo(
      scene.cameraAzimuthDeg,
      6,
    );
  });

  test("every tower box is inside the frustum at 16:9 and 1:1", () => {
    fc.assert(
      fc.property(arbRows, arbTheme, (rows, theme) => {
        const ts = layoutTowers(rows, theme);
        expect(inView(ts, 16 / 9)).toBe(true);
        expect(inView(ts, 1)).toBe(true);
      }),
    );
  });
});
