import { palette } from "./palette";
import type { layoutRings } from "./layout";
import type { ThemeName } from "../design/tokens";

const RING_WIDTH = 0.06;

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
      <ringGeometry args={[ring.radius - RING_WIDTH, ring.radius, 128]} />
      <meshBasicMaterial color={palette.Subscriptions[theme]} />
    </mesh>
  );
}
