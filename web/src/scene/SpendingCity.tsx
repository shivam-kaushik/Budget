import { OrbitControls, useCursor } from "@react-three/drei";
import { useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { cubicBezier } from "motion";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { motion, scene, themes, type Category, type ThemeName } from "../design/tokens";
import { cameraFor, interpolateTowers, layoutRings, type TowerSpec } from "./layout";
import { RecurringRing } from "./RecurringRing";
import { Tower } from "./Tower";

const ease = cubicBezier(...motion.towerEasing);
const deg = THREE.MathUtils.degToRad;

// 0..1 progress of an animation of `ms`; a zero duration finishes on the first frame.
const progress = (elapsedS: number, ms: number) => (ms > 0 ? Math.min(1, (elapsedS * 1000) / ms) : 1);

export function SpendingCity({
  towers,
  rings,
  reducedMotion,
  onSelect,
  onHover,
  theme,
  selected,
  focused,
  resetKey,
}: {
  towers: TowerSpec[];
  rings: ReturnType<typeof layoutRings>;
  reducedMotion: boolean;
  onSelect: (c: Category) => void;
  onHover: (c: Category | null) => void;
  theme: ThemeName;
  selected: Category | null;
  /** Category whose table row has keyboard focus; lit like a pointer hover. */
  focused: Category | null;
  resetKey: number;
}) {
  const t = themes[theme];
  const [shown, setShown] = useState(towers);
  const [hovered, setHovered] = useState<Category | null>(null);
  useCursor(hovered !== null);

  // Tower heights: from what is on screen now to the new specs.
  const shownRef = useRef(towers);
  const grow = useRef<{ from: TowerSpec[]; to: TowerSpec[]; s: number } | null>(null);
  useLayoutEffect(() => {
    grow.current = { from: shownRef.current, to: towers, s: 0 };
  }, [towers]);

  // Camera: framed instantly on mount; eased back only on an explicit reset (DESIGN §6).
  const camera = useThree((s) => s.camera);
  const controls = useThree((s) => s.controls) as { target: THREE.Vector3 } | null;
  const fit = useMemo(() => cameraFor(towers), [towers]);
  const fitDist = new THREE.Vector3(...fit.position).distanceTo(new THREE.Vector3(...fit.target));
  const mounted = useRef(false);
  const fly = useRef<{ pos: THREE.Vector3; target: THREE.Vector3; s: number; ms: number } | null>(
    null,
  );
  useEffect(() => {
    fly.current = {
      pos: camera.position.clone(),
      target: controls ? controls.target.clone() : new THREE.Vector3(),
      s: 0,
      ms: mounted.current && !reducedMotion ? motion.cameraResetMs : motion.reducedMs,
    };
    mounted.current = true;
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only an explicit reset moves the camera
  }, [resetKey]);

  useFrame((_, delta) => {
    const g = grow.current;
    if (g) {
      g.s += delta;
      const k = progress(g.s, reducedMotion ? motion.reducedMs : motion.towerMs);
      const next = k >= 1 ? g.to : interpolateTowers(g.from, g.to, ease(k));
      shownRef.current = next;
      setShown(next);
      if (k >= 1) grow.current = null;
    }
    const f = fly.current;
    if (f) {
      f.s += delta;
      const k = progress(f.s, f.ms);
      const e = ease(k);
      const target = f.target.clone().lerp(new THREE.Vector3(...fit.target), e);
      camera.position.lerpVectors(f.pos, new THREE.Vector3(...fit.position), e);
      camera.lookAt(target);
      controls?.target.copy(target);
      if (k >= 1) fly.current = null;
    }
  });

  const over = (c: Category) => (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    setHovered(c);
    onHover(c);
  };
  const out = () => {
    setHovered(null);
    onHover(null);
  };
  const click = (c: Category) => (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    onSelect(c);
  };

  const el = deg(scene.keyLight.elevationDeg);
  const az = deg(scene.keyLight.azimuthDeg);
  const groundSize = 2 * Math.max(fitDist, ...rings.map((r) => r.radius));
  const half = groundSize / 2;

  return (
    <>
      <color attach="background" args={[t.bg]} />
      <hemisphereLight args={[t.bg, t.ground, scene.hemiIntensity[theme]]} />
      <directionalLight
        position={[
          Math.sin(az) * Math.cos(el) * scene.keyLight.distance,
          Math.sin(el) * scene.keyLight.distance,
          Math.cos(az) * Math.cos(el) * scene.keyLight.distance,
        ]}
        intensity={scene.keyLight.intensity}
        castShadow
        shadow-mapSize={[scene.shadowMapSize, scene.shadowMapSize]}
        shadow-camera-left={-half}
        shadow-camera-right={half}
        shadow-camera-top={half}
        shadow-camera-bottom={-half}
      />
      <mesh name="ground" rotation-x={-Math.PI / 2}>
        <planeGeometry args={[groundSize, groundSize]} />
        <meshStandardMaterial color={t.ground} roughness={scene.groundRoughness} />
      </mesh>
      <mesh name="ground-shadow" rotation-x={-Math.PI / 2} position-y={scene.decalY / 2} receiveShadow>
        <planeGeometry args={[groundSize, groundSize]} />
        <shadowMaterial opacity={scene.shadowOpacity[theme]} />
      </mesh>
      {shown.map((s) => (
        <group
          key={s.category}
          name={`tower:${s.category}`}
          onPointerOver={over(s.category)}
          onPointerOut={out}
          onClick={click(s.category)}
        >
          <Tower
            spec={s}
            selected={selected === s.category}
            hovered={(hovered ?? focused) === s.category}
            theme={theme}
            reducedMotion={reducedMotion}
          />
        </group>
      ))}
      {rings.map((r) => (
        <RecurringRing key={r.merchant} ring={r} theme={theme} />
      ))}
      <OrbitControls
        makeDefault
        enablePan={false}
        enableDamping={!reducedMotion}
        minPolarAngle={deg(90 - scene.orbit.elevationDeg.max)}
        maxPolarAngle={deg(90 - scene.orbit.elevationDeg.min)}
        minAzimuthAngle={deg(scene.orbit.azimuthDeg.min)}
        maxAzimuthAngle={deg(scene.orbit.azimuthDeg.max)}
        minDistance={fitDist * scene.orbit.zoom.min}
        maxDistance={fitDist * scene.orbit.zoom.max}
      />
    </>
  );
}
