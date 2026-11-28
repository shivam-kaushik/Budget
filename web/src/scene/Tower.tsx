import { Html } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useRef } from "react";
import type { MeshStandardMaterial } from "three";
import { elevation, motion, radius, scene, space, themes, type, type ThemeName } from "../design/tokens";
import { SPENDING_EXCLUDED } from "../api/types";
import type { TowerSpec } from "./layout";


// Linear step toward target, at most `step` per call.
const approach = (v: number, target: number, step: number) =>
  v < target ? Math.min(target, v + step) : Math.max(target, v - step);

export function Tower({
  spec,
  selected,
  hovered,
  theme,
  reducedMotion,
}: {
  spec: TowerSpec;
  selected: boolean;
  hovered: boolean;
  theme: ThemeName;
  reducedMotion: boolean;
}) {
  const mat = useRef<MeshStandardMaterial>(null);
  const t = themes[theme];
  const ghost = SPENDING_EXCLUDED.includes(spec.category); // shown for context as "ghost" towers
  const lit = hovered || selected;

  useFrame((_, delta) => {
    const m = mat.current as MeshStandardMaterial;
    const goal = lit ? motion.hoverEmissiveIntensity : 0;
    const step = reducedMotion
      ? Infinity
      : ((delta * 1000) / motion.hoverMs) * motion.hoverEmissiveIntensity;
    m.emissiveIntensity = approach(m.emissiveIntensity, goal, step);
  });

  return (
    <group position={[spec.x, 0, spec.z]}>
      <mesh
        name="foundation"
        position-y={scene.foundationHeight / 2}
        scale={[scene.footprint, scene.foundationHeight, scene.footprint]}
        receiveShadow
      >
        <boxGeometry />
        <meshStandardMaterial
          color={spec.colour}
          roughness={scene.roughness}
          metalness={scene.metalness}
        />
      </mesh>
      <mesh
        name="tower-body"
        position-y={scene.foundationHeight + spec.height / 2}
        scale={[scene.footprint, spec.height, scene.footprint]}
        castShadow
      >
        <boxGeometry />
        <meshStandardMaterial
          ref={mat}
          color={spec.colour}
          emissive={spec.colour}
          emissiveIntensity={0}
          roughness={scene.roughness}
          metalness={scene.metalness}
          transparent={ghost}
          opacity={ghost ? scene.excludedOpacity : 1}
          depthWrite={!ghost}
        />
      </mesh>
      {selected && (
        <mesh name="selected-ring" rotation-x={-Math.PI / 2} position-y={scene.decalY}>
          <ringGeometry args={[scene.footprint * scene.selectedRing.inner, scene.footprint * scene.selectedRing.outer, 64]} />
          <meshBasicMaterial color={t.focus} />
        </mesh>
      )}
      {/* DOM label: bundled fonts only (drei Text would fetch a remote font). */}
      <Html position={[0, 0, scene.footprint]} center style={{ pointerEvents: "none" }}>
        <div
          style={{
            fontFamily: type.sans,
            fontSize: type.sizePx.xs,
            lineHeight: type.lineHeight.tight,
            color: t.textMuted,
            whiteSpace: "nowrap",
            textAlign: "center",
          }}
        >
          {spec.category}
          {lit && (
            <div
              style={{
                marginTop: space[1],
                padding: `${String(space[1])}px ${String(space[2])}px`,
                borderRadius: radius.sm,
                background: t.raised,
                boxShadow: elevation[theme][2],
                color: t.text,
                fontVariantNumeric: "tabular-nums",
              }}
            >
              {spec.label}
            </div>
          )}
        </div>
      </Html>
    </group>
  );
}
