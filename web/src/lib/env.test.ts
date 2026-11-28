import { hasWebGL, prefersDark, prefersReducedMotion } from "./env";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("hasWebGL", () => {
  it("is false when no context", () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    expect(hasWebGL()).toBe(false);
  });
  it("is true with webgl2", () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as never);
    expect(hasWebGL()).toBe(true);
  });
  it("falls back to webgl", () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(((id: string) =>
      id === "webgl" ? {} : null) as never);
    expect(hasWebGL()).toBe(true);
  });
  it("is false when getContext throws", () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(() => {
      throw new Error("boom");
    });
    expect(hasWebGL()).toBe(false);
  });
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
