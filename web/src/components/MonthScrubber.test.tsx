import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MonthScrubber } from "./MonthScrubber";

// API order: newest first.
const months = ["2026-08", "2026-07", "2026-06", "2026-05"];

const setup = (value = "2026-07") => {
  const onChange = vi.fn();
  render(<MonthScrubber months={months} value={value} onChange={onChange} />);
  return { onChange, slider: screen.getByRole("slider", { name: "Month" }) };
};

describe("MonthScrubber", () => {
  it("exposes slider semantics, oldest to newest", () => {
    const { slider } = setup();
    expect(slider).toHaveAttribute("aria-valuemin", "0");
    expect(slider).toHaveAttribute("aria-valuemax", "3");
    expect(slider).toHaveAttribute("aria-valuenow", "2");
    expect(slider).toHaveAttribute("aria-valuetext", "2026-07");
    expect(slider).toHaveAttribute("tabindex", "0");
    expect(screen.getAllByText(/^2026-0\d$/).map((e) => e.textContent)).toEqual([
      "2026-05",
      "2026-06",
      "2026-07",
      "2026-08",
    ]);
  });

  it.each([
    ["{ArrowLeft}", "2026-06"],
    ["{ArrowDown}", "2026-06"],
    ["{ArrowRight}", "2026-08"],
    ["{ArrowUp}", "2026-08"],
    ["{Home}", "2026-05"],
    ["{End}", "2026-08"],
  ])("%s selects %s", async (key, month) => {
    const { onChange, slider } = setup();
    slider.focus();
    await userEvent.keyboard(key);
    expect(onChange).toHaveBeenCalledWith(month);
  });

  it("clamps at both ends and ignores other keys", async () => {
    const { onChange, slider } = setup("2026-08");
    slider.focus();
    await userEvent.keyboard("{ArrowRight}{a}");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("does not report the oldest month again at the start", async () => {
    const { onChange, slider } = setup("2026-05");
    slider.focus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("selects a month by clicking its tick", async () => {
    const { onChange } = setup();
    await userEvent.click(screen.getByText("2026-05"));
    expect(onChange).toHaveBeenCalledWith("2026-05");
  });

  it("ignores clicks that miss a tick", () => {
    const { onChange, slider } = setup();
    fireEvent.click(slider);
    expect(onChange).not.toHaveBeenCalled();
  });

  it("handles a single month", () => {
    render(<MonthScrubber months={["2026-08"]} value="2026-08" onChange={vi.fn()} />);
    expect(screen.getByRole("slider")).toHaveAttribute("aria-valuemax", "0");
  });
});
