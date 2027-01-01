// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Select } from "@/components/ui/select";
import { cleanup, renderWithProviders } from "../helpers/render";

const COUNTRIES = [
  { value: "DE", label: "Germany" },
  { value: "ES", label: "Spain" },
  { value: "PT", label: "Portugal" },
];

/** A searchable select that keeps its value, as the form does. */
function Harness({
  start = "",
  error,
  hint,
  searchable = true,
  removable = false,
  readOnly = false,
  onChange,
}: {
  start?: string;
  error?: string;
  hint?: string;
  searchable?: boolean;
  removable?: boolean;
  readOnly?: boolean;
  onChange?: (value: string) => void;
}) {
  const [value, setValue] = useState(start);
  const common = {
    id: "work-country",
    label: "You work from",
    hint,
    error,
    value,
    onValueChange: (next: string) => {
      setValue(next);
      onChange?.(next);
    },
    options: COUNTRIES,
    placeholder: "Choose a country",
    readOnly,
    removeLabel: removable ? (name: string) => `Remove ${name}` : undefined,
  };
  return searchable ? (
    <Select {...common} searchable noResults="No results" />
  ) : (
    <Select {...common} />
  );
}

afterEach(() => cleanup());

describe("a select with a search box", () => {
  it("finds an option by any part of its name", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();
    renderWithProviders(<Harness />);
    await user.click(screen.getByRole("combobox", { name: "You work from" }));
    const search = await screen.findByRole("searchbox", { name: "You work from" });

    await user.type(search, "ort");
    expect(screen.getByRole("option", { name: "Portugal" })).toBeTruthy();
    expect(screen.queryByRole("option", { name: "Germany" })).toBeNull();

    await user.clear(search);
    await user.type(search, "ERM");
    expect(screen.getByRole("option", { name: "Germany" })).toBeTruthy();
    expect(screen.queryByRole("option", { name: "Spain" })).toBeNull();
  });

  it("says No results when no name contains the text", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();
    renderWithProviders(<Harness />);
    await user.click(screen.getByRole("combobox", { name: "You work from" }));
    await user.type(await screen.findByRole("searchbox", { name: "You work from" }), "zzz");
    expect(await screen.findByText("No results")).toBeTruthy();
    expect(screen.queryAllByRole("option")).toHaveLength(0);
  });

  it("keeps the value when Escape closes the list", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();
    const onChange = vi.fn();
    renderWithProviders(<Harness start="ES" onChange={onChange} />);
    const trigger = screen.getByRole("combobox", { name: "You work from" });
    expect(trigger.textContent).toContain("Spain");

    await user.click(trigger);
    await screen.findByRole("searchbox", { name: "You work from" });
    await user.keyboard("{Escape}");

    await waitFor(() => expect(screen.queryByRole("searchbox")).toBeNull());
    expect(screen.getByRole("combobox", { name: "You work from" }).textContent).toContain("Spain");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("names the control with its label, and ties the hint and the error to it", () => {
    renderWithProviders(<Harness hint="Where you look from." error="Pick a country." />);
    const trigger = screen.getByRole("combobox", { name: "You work from" });
    expect(trigger.getAttribute("aria-invalid")).toBe("true");
    const described = (trigger.getAttribute("aria-describedby") ?? "")
      .split(" ")
      .map((id) => document.getElementById(id)?.textContent);
    expect(described).toEqual(expect.arrayContaining(["Where you look from.", "Pick a country."]));
  });
});

describe("a select that offers to remove its value", () => {
  const removeButton = (name: string) => screen.queryByRole("button", { name });

  it("has no remove button without removeLabel", () => {
    renderWithProviders(<Harness start="ES" />);

    expect(removeButton("Remove Spain")).toBeNull();
  });

  it("has no remove button when nothing is chosen", () => {
    renderWithProviders(<Harness start="" removable />);

    expect(screen.queryByRole("button", { name: /^Remove/ })).toBeNull();
  });

  it("has no remove button when it is read only", () => {
    renderWithProviders(<Harness start="ES" removable readOnly />);

    expect(screen.queryByRole("button", { name: /^Remove/ })).toBeNull();
  });

  it("removes the value with a click, and focuses the box without opening the list", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();
    const onChange = vi.fn();
    renderWithProviders(<Harness start="ES" removable onChange={onChange} />);

    await user.click(removeButton("Remove Spain") as HTMLElement);

    expect(onChange).toHaveBeenLastCalledWith("");
    expect(removeButton("Remove Spain")).toBeNull();
    const trigger = screen.getByRole("combobox", { name: "You work from" });
    expect(trigger.textContent).toContain("Choose a country");
    expect(document.activeElement).toBe(trigger);
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(screen.queryByRole("searchbox")).toBeNull();
  });

  it("removes the value with Enter, and focuses the box without opening the list", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();
    renderWithProviders(<Harness start="ES" removable />);
    removeButton("Remove Spain")?.focus();

    await user.keyboard("{Enter}");

    expect(removeButton("Remove Spain")).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("combobox", { name: "You work from" }));
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("removes the value with Space, and focuses the box without opening the list", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();
    renderWithProviders(<Harness start="ES" removable />);
    removeButton("Remove Spain")?.focus();

    await user.keyboard(" ");

    expect(removeButton("Remove Spain")).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("combobox", { name: "You work from" }));
    expect(screen.queryByRole("listbox")).toBeNull();
  });
});
