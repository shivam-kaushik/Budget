import ReactThreeTestRenderer from "@react-three/test-renderer";
import { useThree } from "@react-three/fiber";
import { useEffect } from "react";
import * as THREE from "three";
import overview from "../api/__fixtures__/overview.json";
import type { Overview, Subscription } from "../api/types";
import { motion, scene } from "../design/tokens";
import { cameraFor, layoutRings, layoutTowers, type TowerSpec } from "./layout";
import { SpendingCity } from "./SpendingCity";

const rows = (overview as Overview).by_category;
const towersA = layoutTowers(rows, "light");
const towersB = layoutTowers(
  rows.map((r) => ({ ...r, current_cents: r.category === "Dining" ? 48000 : r.current_cents })),
  "light",
);
const subs: Subscription[] = [
  { merchant: "NETFLIX", typical_cents: 1599, cadence: "monthly", last_date: "2026-08-03" },
  { merchant: "SPOTIFY", typical_cents: 1099, cadence: "monthly", last_date: "2026-08-05" },
];

type Props = Parameters<typeof SpendingCity>[0];
const base = (over: Partial<Props> = {}): Props => ({
  towers: towersA,
  rings: layoutRings(subs, towersA),
  reducedMotion: false,
  onSelect: vi.fn(),
  onHover: vi.fn(),
  theme: "light",
  selected: null,
  focused: null,
  resetKey: 0,
  ...over,
});

// Filled from inside the canvas so tests can read the camera and the default controls.
const got: { cam?: THREE.Camera; controls?: unknown } = {};
function Grab() {
  const state = useThree();
  useEffect(() => {
    got.cam = state.camera;
    got.controls = state.controls;
  });
  return null;
}
const camPos = () => (got.cam as THREE.Camera).position;
const City = (p: Props) => (
  <>
    <SpendingCity {...p} />
    <Grab />
  </>
);
// advanceFrames is not wrapped in act, so state set inside useFrame would not flush.
const frames = (r: Renderer, n: number, delta: number) =>
  ReactThreeTestRenderer.act(() => r.advanceFrames(n, delta));
const round = (v: number[]) => v.map((x) => +x.toFixed(4));

type Renderer = Awaited<ReturnType<typeof ReactThreeTestRenderer.create>>;
const named = (r: Renderer, prefix: string) =>
  r.scene.findAll((n) => typeof n.props.name === "string" && n.props.name.startsWith(prefix));
const heightOf = (r: Renderer, c: string) =>
  (r.scene.findByProps({ name: `tower:${c}` }).findByProps({ name: "tower-body" })
    .instance as unknown as THREE.Mesh).scale.y;
const target = (ts: TowerSpec[], c: string) => (ts.find((t) => t.category === c) as TowerSpec).height;

describe("SpendingCity", () => {
  it("renders one tower per spec and one ring per subscription", async () => {
    const r = await ReactThreeTestRenderer.create(<SpendingCity {...base({ theme: "dark" })} />);
    expect(named(r, "tower:")).toHaveLength(towersA.length);
    expect(named(r, "ring:").map((n) => n.props.name as string)).toEqual(["ring:NETFLIX", "ring:SPOTIFY"]);
  });

  it("reports hover and selection", async () => {
    const p = base();
    const r = await ReactThreeTestRenderer.create(<SpendingCity {...p} />);
    const g = r.scene.findByProps({ name: "tower:Dining" });
    await r.fireEvent(g, "onPointerOver");
    expect(p.onHover).toHaveBeenLastCalledWith("Dining");
    expect(document.body.style.cursor).toBe("pointer");
    await r.fireEvent(g, "onPointerOut");
    expect(p.onHover).toHaveBeenLastCalledWith(null);
    await r.fireEvent(g, "onClick");
    expect(p.onSelect).toHaveBeenCalledWith("Dining");
  });

  it("highlights the tower whose table row has keyboard focus", async () => {
    const r = await ReactThreeTestRenderer.create(<City {...base({ focused: "Dining", reducedMotion: true })} />);
    await frames(r, 1, 0.016);
    const body = (c: string) =>
      (r.scene.findByProps({ name: `tower:${c}` }).findByProps({ name: "tower-body" })
        .instance as unknown as THREE.Mesh).material as THREE.MeshStandardMaterial;
    expect(body("Dining").emissiveIntensity).toBe(motion.hoverEmissiveIntensity);
    expect(body("Groceries").emissiveIntensity).toBe(0);
  });

  it("renders at final heights on first frame (no load animation)", async () => {
    const r = await ReactThreeTestRenderer.create(<SpendingCity {...base()} />);
    await frames(r, 1, 0.016);
    expect(heightOf(r, "Dining")).toBe(target(towersA, "Dining"));
  });

  it("skips tower animation under reduced motion", async () => {
    const r = await ReactThreeTestRenderer.create(<SpendingCity {...base({ reducedMotion: true })} />);
    await r.update(<SpendingCity {...base({ reducedMotion: true, towers: towersB })} />);
    await frames(r, 1, 0.001);
    for (const t of towersB) expect(heightOf(r, t.category)).toBe(t.height);
  });

  it("animates tower heights to the target within towerMs", async () => {
    const r = await ReactThreeTestRenderer.create(<SpendingCity {...base()} />);
    const from = heightOf(r, "Groceries");
    await r.update(<SpendingCity {...base({ towers: towersB })} />);
    await frames(r, 1, motion.towerMs / 4 / 1000);
    const mid = heightOf(r, "Groceries");
    expect(mid).not.toBe(from);
    expect(mid).not.toBe(target(towersB, "Groceries"));
    await frames(r, 3, motion.towerMs / 4 / 1000);
    for (const t of towersB) expect(heightOf(r, t.category)).toBe(t.height);
  });

  it("retargets mid-animation from the on-screen height (no jump)", async () => {
    const r = await ReactThreeTestRenderer.create(<City {...base()} />);
    await r.update(<City {...base({ towers: towersB })} />);
    await frames(r, 1, motion.towerMs / 4 / 1000);
    const onScreen = heightOf(r, "Groceries");
    await r.update(<City {...base({ towers: towersA })} />);
    await frames(r, 1, 0.0001);
    expect(heightOf(r, "Groceries")).toBeCloseTo(onScreen, 2);
    await frames(r, 1, motion.towerMs / 1000);
    expect(heightOf(r, "Groceries")).toBe(target(towersA, "Groceries"));
  });

  it("keeps the keyboard-focus highlight after a pointer leaves another tower", async () => {
    const r = await ReactThreeTestRenderer.create(<City {...base({ focused: "Dining", reducedMotion: true })} />);
    const g = r.scene.findByProps({ name: "tower:Groceries" });
    await r.fireEvent(g, "onPointerOver");
    await r.fireEvent(g, "onPointerOut");
    await frames(r, 1, 0.016);
    const mat = (r.scene.findByProps({ name: "tower:Dining" }).findByProps({ name: "tower-body" })
      .instance as unknown as THREE.Mesh).material as THREE.MeshStandardMaterial;
    expect(mat.emissiveIntensity).toBe(motion.hoverEmissiveIntensity);
  });

  it("drops towers whose category disappears once the animation ends", async () => {
    const r = await ReactThreeTestRenderer.create(<SpendingCity {...base()} />);
    const fewer = towersA.slice(0, 2);
    await r.update(<SpendingCity {...base({ towers: fewer })} />);
    await frames(r, 1, motion.towerMs / 2 / 1000);
    expect(named(r, "tower:")).toHaveLength(towersA.length);
    await frames(r, 1, motion.towerMs / 1000);
    expect(named(r, "tower:")).toHaveLength(2);
  });

  it("frames the city on mount and eases back to it on reset", async () => {
    const r = await ReactThreeTestRenderer.create(<City {...base()} />);
    await frames(r, 1, 0.016);
    const fit = cameraFor(towersA).position;
    expect(round(camPos().toArray())).toEqual(round(fit));
    camPos().set(0, 40, 0);
    await r.update(<City {...base({ resetKey: 1 })} />);
    await frames(r, 1, motion.cameraResetMs / 4 / 1000);
    expect(camPos().y).not.toBeCloseTo(40);
    expect(camPos().y).not.toBeCloseTo(fit[1]);
    await frames(r, 3, motion.cameraResetMs / 4 / 1000);
    expect(round(camPos().toArray())).toEqual(round(fit));
  });

  it("jumps the camera on reset under reduced motion", async () => {
    const r = await ReactThreeTestRenderer.create(<City {...base({ reducedMotion: true })} />);
    await frames(r, 1, 0.016);
    camPos().set(0, 40, 0);
    await r.update(<City {...base({ reducedMotion: true, resetKey: 1 })} />);
    await frames(r, 1, 0.001);
    expect(round(camPos().toArray())).toEqual(round(cameraFor(towersA).position));
  });

  it("clamps orbit controls to the token limits", async () => {
    await ReactThreeTestRenderer.create(<City {...base({ reducedMotion: true })} />);
    const c = got.controls as Record<string, number | boolean>;
    const d = (v: number) => THREE.MathUtils.degToRad(v);
    expect(c.minPolarAngle).toBeCloseTo(d(90 - scene.orbit.elevationDeg.max));
    expect(c.maxPolarAngle).toBeCloseTo(d(90 - scene.orbit.elevationDeg.min));
    expect(c.minAzimuthAngle).toBeCloseTo(d(scene.orbit.azimuthDeg.min));
    expect(c.maxAzimuthAngle).toBeCloseTo(d(scene.orbit.azimuthDeg.max));
    const { position, target } = cameraFor(towersA);
    const fitDist = new THREE.Vector3(...position).distanceTo(new THREE.Vector3(...target));
    expect(c.minDistance).toBeCloseTo(fitDist * scene.orbit.zoom.min);
    expect(c.maxDistance).toBeCloseTo(fitDist * scene.orbit.zoom.max);
    expect(c.enablePan).toBe(false);
    expect(c.enableDamping).toBe(false);
  });
});
