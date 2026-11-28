import ReactThreeTestRenderer from "@react-three/test-renderer";
import type { Mesh, MeshStandardMaterial } from "three";
import { motion, scene, themes } from "../design/tokens";
import type { TowerSpec } from "./layout";
import { Tower } from "./Tower";

const spec: TowerSpec = {
  category: "Groceries",
  x: 1.6,
  z: -1.6,
  height: 4.2,
  colour: themes.light.category.Groceries,
  cents: 24000,
  label: "$240.00",
};

type Renderer = Awaited<ReturnType<typeof ReactThreeTestRenderer.create>>;
const mesh = (r: Renderer, name: string) =>
  r.scene.findByProps({ name }).instance as unknown as Mesh;
const body = (r: Renderer) => mesh(r, "tower-body");
const mat = (r: Renderer) => body(r).material as MeshStandardMaterial;

const render = (props: Partial<Parameters<typeof Tower>[0]> = {}) => (
  <Tower spec={spec} selected={false} hovered={false} theme="light" reducedMotion={false} {...props} />
);

describe("Tower", () => {
  it("scales the body to spec.height and sits it on the foundation slab", async () => {
    const r = await ReactThreeTestRenderer.create(render());
    expect(body(r).scale.y).toBe(spec.height);
    expect(body(r).position.y).toBeCloseTo(scene.foundationHeight + spec.height / 2);
    expect(mesh(r, "foundation").scale.y).toBe(scene.foundationHeight);
  });

  it("paints the body in spec.colour with the DESIGN.md material", async () => {
    const r = await ReactThreeTestRenderer.create(render());
    expect(`#${mat(r).color.getHexString()}`).toBe(spec.colour);
    expect(mat(r).roughness).toBe(scene.roughness);
    expect(mat(r).metalness).toBe(scene.metalness);
    expect(mat(r).transparent).toBe(false);
  });

  it("renders excluded categories as ghost towers", async () => {
    const r = await ReactThreeTestRenderer.create(
      render({ spec: { ...spec, category: "Transfers" } }),
    );
    expect(mat(r).transparent).toBe(true);
    expect(mat(r).opacity).toBe(scene.excludedOpacity);
    expect(mat(r).depthWrite).toBe(false);
  });

  it("eases the hover emissive in over hoverMs", async () => {
    const r = await ReactThreeTestRenderer.create(render());
    expect(mat(r).emissiveIntensity).toBe(0);
    await r.update(render({ hovered: true }));
    await r.advanceFrames(1, motion.hoverMs / 2 / 1000);
    expect(`#${mat(r).emissive.getHexString()}`).toBe(spec.colour);
    expect(mat(r).emissiveIntensity).toBeGreaterThan(0);
    expect(mat(r).emissiveIntensity).toBeLessThan(motion.hoverEmissiveIntensity);
    await r.advanceFrames(1, motion.hoverMs / 1000);
    expect(mat(r).emissiveIntensity).toBe(motion.hoverEmissiveIntensity);
    await r.update(render({ hovered: false }));
    await r.advanceFrames(1, motion.hoverMs / 1000);
    expect(mat(r).emissiveIntensity).toBe(0);
  });

  it("switches the emissive instantly under reduced motion", async () => {
    const r = await ReactThreeTestRenderer.create(render({ reducedMotion: true }));
    await r.update(render({ reducedMotion: true, selected: true }));
    await r.advanceFrames(1, 0.001);
    expect(mat(r).emissiveIntensity).toBe(motion.hoverEmissiveIntensity);
  });

  it("draws a focus-colour ring only when selected", async () => {
    const r = await ReactThreeTestRenderer.create(render());
    expect(r.scene.findAll((n) => n.props.name === "selected-ring")).toHaveLength(0);
    await r.update(render({ selected: true, theme: "dark" }));
    const ring = mesh(r, "selected-ring").material as MeshStandardMaterial;
    expect(`#${ring.color.getHexString()}`).toBe(themes.dark.focus);
  });
});
