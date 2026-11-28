import { palette } from "./palette";
import type { layoutRings } from "./layout";
import { scene, type ThemeName } from "../design/tokens";

// One flat ring on the ground per recurring charge, in the Subscriptions colour.
export function RecurringRing({
  ring,
  theme,
}: {
  ring: ReturnType<typeof layoutRings>[number];
  theme: ThemeName;
}) {
  return (
    <mesh name={`ring:${ring.merchant}`} rotation-x={-Math.PI / 2} position-y={ring.y}>
      <ringGeometry args={[ring.radius - scene.recurringRingWidth, ring.radius, 128]} />
      <meshBasicMaterial color={palette.Subscriptions[theme]} />
    </mesh>
  );
}
