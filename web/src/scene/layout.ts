import * as THREE from "three";
import type { Overview, Subscription } from "../api/types";
import { fmtCents } from "../lib/money";
import { scene, type Category, type ThemeName } from "../design/tokens";
import { palette } from "./palette";

export type TowerSpec = {
  category: Category;
  x: number;
  z: number;
  height: number;
  colour: string;
  cents: number;
  label: string;
};

const RING_GAP = 1.5;
const RING_STEP = 0.4;
const RING_Y = 0.02;
const FIT_MARGIN = 1.1;

export function layoutTowers(
  rows: Overview["by_category"],
  theme: ThemeName,
  opts: { maxHeight?: number; spacing?: number } = {},
): TowerSpec[] {
  const { maxHeight = scene.maxHeight, spacing = scene.spacing } = opts;
  const sorted = [...rows].sort((a, b) => b.current_cents - a.current_cents);
  const n = sorted.length;
  const cols = Math.ceil(Math.sqrt(n));
  const maxCents = Math.max(0, ...sorted.map((r) => r.current_cents));
  // Centre on the centroid of the occupied cells, so a partial last row stays balanced.
  const cells = sorted.map((_, i) => ({
    c: i % cols,
    r: Math.floor(i / cols),
  }));
  const mc = cells.reduce((s, p) => s + p.c, 0) / n;
  const mr = cells.reduce((s, p) => s + p.r, 0) / n;
  return sorted.map((r, i) => {
    const cents = r.current_cents;
    const { c, r: rw } = cells[i] as { c: number; r: number };
    return {
      category: r.category,
      x: (c - mc) * spacing,
      z: (rw - mr) * spacing,
      height:
        cents > 0
          ? Math.max(scene.minHeight, (maxHeight * cents) / maxCents)
          : 0,
      colour: palette[r.category][theme],
      cents,
      label: fmtCents(cents),
    };
  });
}

export function layoutRings(
  subs: Subscription[],
  towers: TowerSpec[],
): { merchant: string; radius: number; y: number }[] {
  const h = scene.footprint / 2;
  const halfDiag = Math.max(
    0,
    ...towers.map((t) => Math.hypot(Math.abs(t.x) + h, Math.abs(t.z) + h)),
  );
  return subs.map((s, i) => ({
    merchant: s.merchant,
    radius: halfDiag + RING_GAP + i * RING_STEP,
    y: RING_Y,
  }));
}

// Monotone in t, and exact at both ends.
const lerp = (a: number, b: number, t: number): number =>
  t >= 1 ? b : a + (b - a) * t;

export function interpolateTowers(
  from: TowerSpec[],
  to: TowerSpec[],
  t: number,
): TowerSpec[] {
  const k = Math.min(1, Math.max(0, t));
  const fromBy = new Map(from.map((f) => [f.category, f]));
  const toCats = new Set(to.map((x) => x.category));
  const blend = (a: TowerSpec, b: TowerSpec): TowerSpec => {
    const cents = Math.round(lerp(a.cents, b.cents, k));
    return {
      category: b.category,
      x: lerp(a.x, b.x, k),
      z: lerp(a.z, b.z, k),
      height: lerp(a.height, b.height, k),
      colour: k < 0.5 ? a.colour : b.colour,
      cents,
      label: fmtCents(cents),
    };
  };
  const gone = (s: TowerSpec): TowerSpec => ({
    ...s,
    height: 0,
    cents: 0,
    label: fmtCents(0),
  });
  return [
    ...to.map((b) => blend(fromBy.get(b.category) ?? gone(b), b)),
    ...from
      .filter((f) => !toCats.has(f.category))
      .map((a) => blend(a, gone(a))),
  ];
}

export function cameraFor(towers: TowerSpec[]): {
  position: [number, number, number];
  target: [number, number, number];
} {
  const h = scene.footprint / 2;
  const boxes = towers.length
    ? towers
    : [{ x: 0, z: 0, height: scene.maxHeight }]; // empty: frame a unit grid
  const box = new THREE.Box3();
  for (const t of boxes) {
    box.expandByPoint(new THREE.Vector3(t.x - h, 0, t.z - h));
    box.expandByPoint(new THREE.Vector3(t.x + h, t.height, t.z + h));
  }
  const target = box.getCenter(new THREE.Vector3());
  const el = THREE.MathUtils.degToRad(scene.cameraElevationDeg);
  const az = THREE.MathUtils.degToRad(scene.cameraAzimuthDeg);
  const back = new THREE.Vector3(
    Math.sin(az) * Math.cos(el),
    Math.sin(el),
    Math.cos(az) * Math.cos(el),
  );
  const right = new THREE.Vector3(0, 1, 0).cross(back).normalize();
  const up = back.clone().cross(right);
  const tanV = Math.tan(THREE.MathUtils.degToRad(scene.fovDeg) / 2);
  // 1:1 is the narrowest aspect we support, so it sets the distance (16:9 then fits too).
  const tanH = tanV;
  const corners = [box.min.x, box.max.x].flatMap((x) =>
    [box.min.y, box.max.y].flatMap((y) =>
      [box.min.z, box.max.z].map((z) => new THREE.Vector3(x, y, z)),
    ),
  );
  let dist = 0;
  for (const p of corners) {
    const r = p.sub(target);
    dist = Math.max(
      dist,
      r.dot(back) + Math.abs(r.dot(right)) / tanH,
      r.dot(back) + Math.abs(r.dot(up)) / tanV,
    );
  }
  const pos = target.clone().addScaledVector(back, dist * FIT_MARGIN);
  return {
    position: [pos.x, pos.y, pos.z],
    target: [target.x, target.y, target.z],
  };
}
