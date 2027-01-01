// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MultiCombobox } from "@/components/ui/multi-combobox";
import { cleanup, renderWithProviders } from "../helpers/render";

const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "es", label: "Spanish" },
  { value: "fr", label: "French" },
];

/** A box in a form, as the profile has it: Enter must not send the form. */
function Harness({
  start = [],
  onSubmit,
  onValues,
}: {
  start?: string[];
  onSubmit?: () => void;
  onValues?: (values: string[]) => void;
}) {
  const [values, setValues] = useState(start);
  const [text, setText] = useState("");
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit?.();
      }}
    >
      <MultiCombobox
        id="accepted-languages"
        label="Languages you accept"
        hint="Pick any number."
        placeholder="Type a language"
        options={LANGUAGES}
        values={values}
        onValuesChange={(next) => {
          setValues(next);
          onValues?.(next);
        }}
        text={text}
        onTextChange={setText}
        removeLabel={(name) => `Remove ${name}`}
        noResults="No results"
      />
    </form>
  );
}

const box = () =>
  screen.getByRole("combobox", { name: "Languages you accept" }) as HTMLInputElement;
// Base UI hides the chips from the accessibility tree while the input has the focus: the
// buttons stay in the page, so they are asked for with hidden elements too.
const chipButtons = () => screen.queryAllByRole("button", { name: /^Remove /, hidden: true });
const chip = (name: string) =>
  screen.queryByRole("button", { name: `Remove ${name}`, hidden: true });

async function setup(props: Parameters<typeof Harness>[0] = {}) {
  const { default: userEvent } = await import("@testing-library/user-event");
  const user = userEvent.setup();
  renderWithProviders(<Harness {...props} />);
  return user;
}

afterEach(() => cleanup());

describe("a box of options chosen from a list", () => {
  it("Enter chooses the highlighted option and never sends the form", async () => {
    const onSubmit = vi.fn();
    const user = await setup({ onSubmit });
    await user.click(box());
    await user.type(box(), "Spa");
    await screen.findByRole("option", { name: "Spanish" });
    await user.keyboard("{Enter}");

    expect(chip("Spanish")).not.toBeNull();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("Backspace in an empty input removes the last chosen option", async () => {
    const user = await setup({ start: ["en", "es"] });
    await user.click(box());
    expect(box().value).toBe("");
    await user.keyboard("{Backspace}");

    expect(chip("Spanish")).toBeNull();
    expect(chip("English")).not.toBeNull();
  });

  it("the remove button removes its own option and keeps the focus near the box", async () => {
    const user = await setup({ start: ["en", "es", "fr"] });
    await user.click(screen.getByRole("button", { name: "Remove Spanish" }));

    expect(chip("Spanish")).toBeNull();
    expect(chipButtons().map((chip) => chip.getAttribute("aria-label"))).toEqual([
      "Remove English",
      "Remove French",
    ]);
    // The focus stays in the box, or on a chip that is still there: not lost to the page.
    const active = document.activeElement as HTMLElement;
    const stays = active === box() || chipButtons().includes(active);
    expect(stays).toBe(true);
  });

  it("keeps the typed text when the list closes", async () => {
    const user = await setup();
    await user.click(box());
    await user.type(box(), "Fre");
    await screen.findByRole("option", { name: "French" });
    await user.keyboard("{Escape}");

    await waitFor(() => expect(screen.queryByRole("listbox")).toBeNull());
    expect(box().value).toBe("Fre");
  });

  it("Escape does not empty the box of text", async () => {
    const user = await setup();
    await user.click(box());
    await user.type(box(), "Eng");
    await screen.findByRole("option", { name: "English" });
    await user.keyboard("{Escape}");
    await user.keyboard("{Escape}");

    expect(box().value).toBe("Eng");
  });

  it("does not offer again a name already chosen", async () => {
    const user = await setup({ start: ["en"] });
    await user.click(box());
    await user.type(box(), "Eng");
    expect(screen.queryByRole("option", { name: "English" })).toBeNull();
    expect(await screen.findByText("No results")).toBeTruthy();
  });
});
