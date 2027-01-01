// The home page, tested the way a person meets it: by what it shows.
import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import HomePage from "../src/app/page";

test("the home page has one main heading", () => {
  render(<HomePage />);
  expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
});
