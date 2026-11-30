import { prefersDark, prefersReducedMotion } from "./env";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("prefersReducedMotion", () => {
  it("follows matchMedia", () => {
    const mm = vi.fn().mockReturnValue({ matches: true });
    vi.stubGlobal("matchMedia", mm);
    expect(prefersReducedMotion()).toBe(true);
    expect(mm).toHaveBeenCalledWith("(prefers-reduced-motion: reduce)");
    mm.mockReturnValue({ matches: false });
    expect(prefersReducedMotion()).toBe(false);
  });
  it("is false without matchMedia", () => {
    vi.stubGlobal("matchMedia", undefined);
    expect(prefersReducedMotion()).toBe(false);
  });
});

describe("prefersDark", () => {
  it("follows matchMedia", () => {
    const mm = vi.fn().mockReturnValue({ matches: true });
    vi.stubGlobal("matchMedia", mm);
    expect(prefersDark()).toBe(true);
    expect(mm).toHaveBeenCalledWith("(prefers-color-scheme: dark)");
  });
  it("is false (light) without matchMedia", () => {
    vi.stubGlobal("matchMedia", undefined);
    expect(prefersDark()).toBe(false);
  });
});
