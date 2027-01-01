// @vitest-environment jsdom
import { fireEvent, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TagInput } from "@/components/ui/tag-input";
import en from "../../../locales/en.json" with { type: "json" };
import { cleanup, renderWithProviders } from "../helpers/render";

type Box = { values: string[]; draft: string };

const messages = {
  added: (value: string) => en.ProfileForm.values.added.replace("{value}", value),
  removed: (value: string) => en.ProfileForm.values.removed.replace("{value}", value),
  repeated: (value: string) => en.ProfileForm.values.repeated.replace("{value}", value),
};
const removeLabel = (value: string) => en.ProfileForm.values.remove.replace("{value}", value);

/** A box with a form around it, as in the profile, to see whether Enter sends the form. */
function Harness({
  start = { values: [], draft: "" },
  commaSeparates,
  readOnly,
  onSubmit,
}: {
  start?: Box;
  commaSeparates?: boolean;
  readOnly?: boolean;
  onSubmit?: () => void;
}) {
  const [value, setValue] = useState<Box>(start);
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit?.();
      }}
    >
      <TagInput
        label="Also search for"
        hint="Each one is searched too."
        error={undefined}
        value={value}
        onChange={setValue}
        placeholder="Add a synonym"
        commaSeparates={commaSeparates}
        removeLabel={removeLabel}
        messages={messages}
        readOnly={readOnly}
      />
    </form>
  );
}

const input = () => screen.getByLabelText("Also search for") as HTMLInputElement;
const chips = () => screen.queryAllByRole("button", { name: /^Remove / });
const announced = () => screen.getByRole("status").textContent;

afterEach(() => cleanup());

describe("a box of free values: names and texts", () => {
  it("names the input with its label and ties the hint to it", () => {
    renderWithProviders(<Harness />);
    expect(screen.getByRole("textbox", { name: "Also search for" })).toBe(input());
    const described = input().getAttribute("aria-describedby")?.split(" ") ?? [];
    const hint = described.map((id) => document.getElementById(id)?.textContent);
    expect(hint).toContain("Each one is searched too.");
  });

  it("names each remove button after its value", () => {
    renderWithProviders(<Harness start={{ values: ["sql"], draft: "" }} />);
    expect(screen.getByRole("button", { name: "Remove sql" })).toBeTruthy();
  });
});

describe("adding values", () => {
  it("adds the typed text on Enter, and never sends the form", () => {
    const onSubmit = vi.fn();
    renderWithProviders(<Harness onSubmit={onSubmit} />);
    fireEvent.change(input(), { target: { value: "sql" } });
    // fireEvent returns false when the key press was cancelled: the browser does not send the form then.
    const notCancelled = fireEvent.keyDown(input(), { key: "Enter" });
    expect(notCancelled).toBe(false);
    expect(screen.getByRole("button", { name: "Remove sql" })).toBeTruthy();
    expect(input().value).toBe("");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("adds the text before a comma, and keeps the text after it", () => {
    renderWithProviders(<Harness />);
    fireEvent.change(input(), { target: { value: "sql," } });
    expect(chips()).toHaveLength(1);
    expect(input().value).toBe("");
  });

  it("adds every value of a paste, split on commas and line breaks", () => {
    renderWithProviders(<Harness />);
    fireEvent.paste(input(), { clipboardData: { getData: () => "sql, react\nvue" } });
    expect(chips().map((chip) => chip.getAttribute("aria-label"))).toEqual([
      "Remove sql",
      "Remove react",
      "Remove vue",
    ]);
  });

  it("keeps a company with a comma as one value, split only on line breaks", () => {
    renderWithProviders(<Harness commaSeparates={false} />);
    fireEvent.change(input(), { target: { value: "Acme, Inc." } });
    expect(chips()).toHaveLength(0);
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(screen.getByRole("button", { name: "Remove Acme, Inc." })).toBeTruthy();
  });

  it("adds the typed text when the focus leaves the box", () => {
    renderWithProviders(<Harness />);
    fireEvent.change(input(), { target: { value: "remote work" } });
    fireEvent.blur(input());
    expect(screen.getByRole("button", { name: "Remove remote work" })).toBeTruthy();
  });

  it("adds nothing for blank text", () => {
    renderWithProviders(<Harness />);
    fireEvent.change(input(), { target: { value: "   " } });
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(chips()).toHaveLength(0);
  });

  it("does not add a value already there, ignoring case, and says so", () => {
    renderWithProviders(<Harness start={{ values: ["Python"], draft: "" }} />);
    fireEvent.change(input(), { target: { value: " python " } });
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(chips()).toHaveLength(1);
    expect(announced()).toBe("python already there");
  });

  it("says each value that was added", () => {
    renderWithProviders(<Harness />);
    fireEvent.change(input(), { target: { value: "sql" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(announced()).toBe("sql added");
  });

  it("does not add a value while an input method is composing", () => {
    renderWithProviders(<Harness />);
    fireEvent.change(input(), { target: { value: "sq" } });
    fireEvent.keyDown(input(), { key: "Enter", isComposing: true });
    expect(chips()).toHaveLength(0);
    expect(input().value).toBe("sq");
  });
});

describe("removing values", () => {
  it("removes the last value on Backspace in an empty box", () => {
    renderWithProviders(<Harness start={{ values: ["sql", "react"], draft: "" }} />);
    fireEvent.keyDown(input(), { key: "Backspace" });
    expect(chips().map((chip) => chip.getAttribute("aria-label"))).toEqual(["Remove sql"]);
    expect(announced()).toBe("react removed");
  });

  it("keeps the values on Backspace while text is typed", () => {
    renderWithProviders(<Harness start={{ values: ["sql"], draft: "x" }} />);
    fireEvent.keyDown(input(), { key: "Backspace" });
    expect(chips()).toHaveLength(1);
  });

  it("moves the focus to the next value after removing one with its button", () => {
    renderWithProviders(<Harness start={{ values: ["a", "b", "c"], draft: "" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove b" }));
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Remove c" }));
  });

  it("moves the focus to the previous value when the last one is removed", () => {
    renderWithProviders(<Harness start={{ values: ["a", "b"], draft: "" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove b" }));
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Remove a" }));
  });

  it("moves the focus to the input when the only value is removed", () => {
    renderWithProviders(<Harness start={{ values: ["a"], draft: "" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove a" }));
    expect(document.activeElement).toBe(input());
  });

  it("disables the remove buttons and adds nothing in a read-only box", () => {
    renderWithProviders(<Harness start={{ values: ["a"], draft: "" }} readOnly />);
    expect((screen.getByRole("button", { name: "Remove a" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
    fireEvent.change(input(), { target: { value: "b" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(chips()).toHaveLength(1);
  });
});
