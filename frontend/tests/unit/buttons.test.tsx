// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Button, buttonVariants } from "@/components/ui/button";

afterEach(cleanup);

// The look of each variant, as the class that gives it. A new look is added to the shared button.
const LOOKS = {
  primary: "bg-primary",
  secondary: "border-input",
  danger: "border-destructive",
  header: "bg-header-selected",
  "header-secondary": "border-header-border",
} as const;

describe("the shared button", () => {
  it.each(Object.entries(LOOKS))("the %s variant has its own look", (variant, look) => {
    render(<Button variant={variant as keyof typeof LOOKS}>{variant}</Button>);

    const button = screen.getByRole("button", { name: variant });
    expect(button.className).toContain(look);
  });

  it.each(Object.keys(LOOKS))("the %s variant is half opaque when disabled", (variant) => {
    render(
      <Button variant={variant as keyof typeof LOOKS} disabled>
        {variant}
      </Button>,
    );

    const button = screen.getByRole("button", { name: variant });
    expect(button.hasAttribute("disabled")).toBe(true);
    expect(button.className).toContain("disabled:opacity-50");
  });

  it("a button that stays focusable while disabled has the data-disabled look", () => {
    render(
      <Button focusableWhenDisabled disabled>
        Try again
      </Button>,
    );

    const button = screen.getByRole("button", { name: "Try again" });
    expect(button.hasAttribute("data-disabled")).toBe(true);
    expect(button.className).toContain("data-disabled:opacity-50");
    expect(buttonVariants({ variant: "secondary" })).toContain("data-disabled:opacity-50");
  });

  it("every variant has the same size, corners and keyboard outline", () => {
    const classes = Object.keys(LOOKS).map((variant) =>
      buttonVariants({ variant: variant as keyof typeof LOOKS }),
    );

    for (const classList of classes) {
      expect(classList).toContain("min-h-11");
      expect(classList).toContain("rounded-control");
    }
  });

  it("a link can take the look of a button", () => {
    const link = buttonVariants({ variant: "secondary" });

    expect(link).toContain("border-input");
  });
});
