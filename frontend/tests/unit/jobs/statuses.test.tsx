// @vitest-environment jsdom
import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StatusButtons, StatusList } from "../../../features/jobs/components/status-actions";
import type { Status } from "../../../features/jobs/types/offers";
import { cleanup, renderWithProviders } from "../helpers/render";

afterEach(cleanup);

function buttonsOf(status: Status, extra: Partial<{ busy: boolean; groupSize: number }> = {}) {
  const onMark = vi.fn();
  renderWithProviders(
    <div>
      <StatusButtons
        status={status}
        busy={extra.busy ?? false}
        onMark={onMark}
        groupSize={extra.groupSize}
      />
    </div>,
  );
  return { onMark, labels: screen.queryAllByRole("button").map((button) => button.textContent) };
}

describe("the buttons of each status", () => {
  it("gives a new offer Save as the main button, then I applied and Not for me", () => {
    expect(buttonsOf("new").labels).toEqual(["Save", "I applied", "Not for me"]);
  });

  it("gives a saved offer I applied as the main button, then Not for me", () => {
    expect(buttonsOf("saved").labels).toEqual(["I applied", "Not for me"]);
  });

  it("gives an applied offer I have an interview, then They said no", () => {
    expect(buttonsOf("applied").labels).toEqual(["I have an interview", "They said no"]);
  });

  it("gives an interview I got an offer, then They said no", () => {
    expect(buttonsOf("interview").labels).toEqual(["I got an offer", "They said no"]);
  });

  it("gives an offer and a rejected offer no button", () => {
    expect(buttonsOf("offer").labels).toEqual([]);
    expect(buttonsOf("rejected").labels).toEqual([]);
  });

  it("gives a dismissed offer Move back to New", () => {
    expect(buttonsOf("dismissed").labels).toEqual(["Move back to New"]);
  });

  it("says how many ads Not for me dismisses in a group", () => {
    expect(buttonsOf("new", { groupSize: 4 }).labels).toContain("Not for me, all 4");
  });

  it("sends the status of the button pressed, once per press", () => {
    const { onMark } = buttonsOf("saved");

    fireEvent.click(screen.getByRole("button", { name: "I applied" }));

    expect(onMark).toHaveBeenCalledTimes(1);
    expect(onMark).toHaveBeenCalledWith("applied");
  });

  it("ignores the second click of a double click", () => {
    const { onMark } = buttonsOf("saved");

    fireEvent.click(screen.getByRole("button", { name: "I applied" }), { detail: 2 });

    expect(onMark).not.toHaveBeenCalled();
  });

  it("does not repeat a mark while a key is held down", () => {
    buttonsOf("saved");

    const held = fireEvent.keyDown(screen.getByRole("button", { name: "I applied" }), {
      repeat: true,
    });

    expect(held).toBe(false);
  });

  it("disables every button while a mark of the offer is on its way", () => {
    buttonsOf("new", { busy: true });

    for (const button of screen.getAllByRole("button")) {
      expect(
        button.hasAttribute("disabled") || button.getAttribute("aria-disabled") === "true",
      ).toBe(true);
    }
  });
});

describe("the Status list", () => {
  it("is absent for a new offer, which has no list", () => {
    renderWithProviders(<StatusList status="new" busy={false} onMark={vi.fn()} />);

    expect(screen.queryByText("Status")).toBeNull();
  });

  it("is shown for every other status, with its label", () => {
    renderWithProviders(<StatusList status="applied" busy={false} onMark={vi.fn()} />);

    expect(screen.getByText("Status")).toBeTruthy();
  });
});
