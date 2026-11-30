// matchMedia is absent in some test/SSR environments.
const matches = (query: string): boolean =>
  typeof window.matchMedia === "function" && window.matchMedia(query).matches;

export const prefersReducedMotion = (): boolean => matches("(prefers-reduced-motion: reduce)");
export const prefersDark = (): boolean => matches("(prefers-color-scheme: dark)");
