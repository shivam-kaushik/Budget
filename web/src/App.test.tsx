import { render, screen, within } from "@testing-library/react";
import App from "./App";

test('renders main landmark with heading "Budget"', () => {
  render(<App />);
  const main = screen.getByRole("main");
  expect(within(main).getByRole("heading", { level: 1, name: "Budget" })).toBeInTheDocument();
});
