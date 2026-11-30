import { render, screen, within } from "@testing-library/react";
import { Sidebar } from "./Sidebar";

const links = () => within(screen.getByRole("navigation", { name: "Sections" })).getAllByRole("link");

test("lists every section as an in-page link", () => {
  render(<Sidebar hasData reviewCount={0} />);
  expect(links().map((l) => [l.textContent, l.getAttribute("href")])).toEqual([
    ["Overview", "#overview"],
    ["Spending", "#spending"],
    ["Trends", "#trends"],
    ["Recurring", "#recurring"],
    ["Review", "#review"],
    ["Import", "#import"],
  ]);
  expect(screen.queryByLabelText(/to review/)).not.toBeInTheDocument();
});

test("with no data only Import is offered", () => {
  render(<Sidebar hasData={false} reviewCount={0} />);
  expect(links().map((l) => l.textContent)).toEqual(["Import"]);
});

test("badges the number waiting for review", () => {
  render(<Sidebar hasData reviewCount={3} />);
  expect(screen.getByLabelText("3 to review")).toHaveTextContent("3");
});

test("states the privacy promise", () => {
  render(<Sidebar hasData reviewCount={0} />);
  expect(screen.getByText(/Nothing is uploaded anywhere/)).toBeInTheDocument();
});
