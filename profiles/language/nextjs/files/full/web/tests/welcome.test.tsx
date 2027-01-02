// A part of a screen, tested the way a person meets it: by what it shows.
import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { Welcome } from "../src/features/welcome";

test("the welcome shows the project's name as its heading", () => {
  render(<Welcome name="Lead Notes" />);
  expect(
    screen.getByRole("heading", { level: 1, name: "Lead Notes" }),
  ).toBeDefined();
});
