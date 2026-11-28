export function hasWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return (canvas.getContext("webgl2") ?? canvas.getContext("webgl")) !== null;
  } catch {
    return false;
  }
}

// matchMedia is absent in some test/SSR environments.
const matches = (query: string): boolean =>
  typeof window.matchMedia === "function" && window.matchMedia(query).matches;

export const prefersReducedMotion = (): boolean => matches("(prefers-reduced-motion: reduce)");
export const prefersDark = (): boolean => matches("(prefers-color-scheme: dark)");
