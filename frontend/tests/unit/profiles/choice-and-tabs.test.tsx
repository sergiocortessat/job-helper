// @vitest-environment jsdom
import { fireEvent, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChoiceGroup } from "@/components/ui/choice-group";
import { TabNav } from "@/components/ui/tab-nav";
import { cleanup, renderWithProviders } from "../helpers/render";

vi.mock("@/lib/i18n/navigation", () => import("../helpers/navigation-mock"));

const OPTIONS = [
  { value: "europe", label: "Europe" },
  { value: "asia", label: "Asia" },
  { value: "oceania", label: "Oceania" },
];

/** A group that keeps its values, as the form does. */
function Group({
  start = [],
  error,
  onChange,
}: {
  start?: string[];
  error?: string;
  onChange?: (v: string[]) => void;
}) {
  const [values, setValues] = useState(start);
  return (
    <ChoiceGroup
      id="regions-field"
      label="Regions"
      hint="Pick any number."
      error={error}
      options={OPTIONS}
      values={values}
      onValuesChange={(next) => {
        setValues(next);
        onChange?.(next);
      }}
    />
  );
}

afterEach(() => cleanup());

describe("a group of choices", () => {
  it("is named by its label, with each choice a checkbox named by its text", () => {
    renderWithProviders(<Group />);
    expect(screen.getByRole("group", { name: "Regions" })).toBeTruthy();
    expect(screen.getByRole("checkbox", { name: "Asia" })).toBeTruthy();
  });

  it("ties the hint to the group", () => {
    renderWithProviders(<Group />);
    const group = screen.getByRole("group", { name: "Regions" });
    const described = group.getAttribute("aria-describedby")?.split(" ") ?? [];
    expect(described.map((id) => document.getElementById(id)?.textContent)).toContain(
      "Pick any number.",
    );
  });

  it("shows the error and marks the group as wrong", () => {
    renderWithProviders(<Group error="Choose a region" />);
    expect(screen.getByText("Choose a region")).toBeTruthy();
    const group = screen.getByRole("group", { name: "Regions" });
    const described = group.getAttribute("aria-describedby")?.split(" ") ?? [];
    expect(described.map((id) => document.getElementById(id)?.textContent)).toContain(
      "Choose a region",
    );
  });

  it("gives the chosen values in the order of the options", () => {
    const onChange = vi.fn();
    renderWithProviders(<Group start={["oceania"]} onChange={onChange} />);
    fireEvent.click(screen.getByRole("checkbox", { name: "Europe" }));
    expect(onChange).toHaveBeenLastCalledWith(["europe", "oceania"]);
  });

  it("unticks a choice that was ticked", () => {
    const onChange = vi.fn();
    renderWithProviders(<Group start={["asia", "europe"]} onChange={onChange} />);
    fireEvent.click(screen.getByRole("checkbox", { name: "Asia" }));
    expect(onChange).toHaveBeenLastCalledWith(["europe"]);
  });

  it("shows each tick as checked", () => {
    renderWithProviders(<Group start={["asia"]} />);
    expect(screen.getByRole("checkbox", { name: "Asia" }).getAttribute("aria-checked")).toBe(
      "true",
    );
    expect(screen.getByRole("checkbox", { name: "Europe" }).getAttribute("aria-checked")).toBe(
      "false",
    );
  });
});

describe("the links between pages", () => {
  it("is a named navigation, with the current page marked", () => {
    renderWithProviders(
      <TabNav
        label="Your profiles"
        tabs={[
          { href: "/profiles/a", label: "First", current: false },
          { href: "/profiles/b", label: "Second", current: true },
        ]}
      />,
    );
    const nav = screen.getByRole("navigation", { name: "Your profiles" });
    expect(nav).toBeTruthy();
    expect(screen.getByRole("link", { name: "Second" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("link", { name: "First" }).getAttribute("aria-current")).toBeNull();
  });

  it("keeps the order it is given, and uses real links", () => {
    renderWithProviders(
      <TabNav
        label="Your profiles"
        tabs={[
          { href: "/profiles/b", label: "B", current: false },
          { href: "/profiles/a", label: "A", current: false },
        ]}
      />,
    );
    const links = screen.getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual(["B", "A"]);
    expect(links[0].getAttribute("href")).toBe("/profiles/b");
  });
});
