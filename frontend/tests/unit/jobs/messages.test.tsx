// @vitest-environment jsdom
import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  type MarkMessage,
  MarkNotice,
  useMessageText,
} from "../../../features/jobs/components/mark-notice";
import type { Mark } from "../../../features/jobs/utils/marks";
import { cleanup, renderWithProviders } from "../helpers/render";

afterEach(cleanup);

function markOf(title: string, ids = ["a"]): Mark {
  return {
    ids,
    status: "dismissed",
    profileId: "p",
    several: ids.length > 1,
    title,
    at: "2027-01-02T09:00:00Z",
  };
}

const dismissed = (
  title: string,
  extra: Partial<MarkMessage & { kind: "dismissed" }> = {},
): MarkMessage =>
  ({
    kind: "dismissed",
    mark: markOf(title),
    previous: "new",
    rows: [],
    ...extra,
  }) as MarkMessage;

function Announcer({ message }: { message: MarkMessage }) {
  const textOf = useMessageText();
  return <p data-testid="announced">{textOf(message)}</p>;
}

function renderMessage(message: MarkMessage, onUndo = vi.fn()) {
  renderWithProviders(<MarkNotice message={message} onUndo={onUndo} overOffer={false} />);
  return onUndo;
}

const LONG =
  "Senior backend engineer for the payments platform and the reconciliation team in Europe";

describe("the message of a mark", () => {
  it("names the offer and offers Undo after Not for me", () => {
    renderMessage(dismissed("Backend engineer"));

    expect(screen.getByText("“Backend engineer” is not for you.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Undo" })).toBeTruthy();
  });

  it("calls undo once when the button is pressed", () => {
    const onUndo = renderMessage(dismissed("Backend engineer"));

    fireEvent.click(screen.getByRole("button", { name: "Undo" }));

    expect(onUndo).toHaveBeenCalledTimes(1);
  });

  it("says how many cities or places a group dismissal took out", () => {
    renderMessage(dismissed("Backend engineer", { count: 3, inCities: true }));
    expect(screen.getByText("“Backend engineer” is not for you, in its 3 cities.")).toBeTruthy();
  });

  it("says places when the group is not in cities", () => {
    renderMessage(dismissed("Backend engineer", { count: 2, inCities: false }));

    expect(screen.getByText("“Backend engineer” is not for you, in its 2 places.")).toBeTruthy();
  });

  it("says that one offer went to Saved, and how many when several did", () => {
    const { unmount } = renderWithProviders(
      <MarkNotice
        message={{ kind: "movedToSaved", mark: markOf("Backend engineer"), count: 1 }}
        onUndo={vi.fn()}
        overOffer={false}
      />,
    );
    expect(
      screen.getByText("“Backend engineer” went to Saved: this profile does not list it as new."),
    ).toBeTruthy();
    unmount();

    renderWithProviders(
      <MarkNotice
        message={{ kind: "movedToSaved", mark: markOf("Backend engineer", ["a", "b"]), count: 2 }}
        onUndo={vi.fn()}
        overOffer={false}
      />,
    );
    expect(
      screen.getByText(
        "2 offers of “Backend engineer” went to Saved: this profile does not list them as new.",
      ),
    ).toBeTruthy();
  });

  it("says that the mark could not be saved, with no Undo and an error tone", () => {
    renderWithProviders(
      <MarkNotice
        message={{ kind: "failed", mark: markOf("Backend engineer") }}
        onUndo={vi.fn()}
        overOffer={false}
      />,
    );

    expect(
      screen.getByText("The mark of “Backend engineer” could not be saved. Nothing changed."),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  });

  it("cuts a title of more than 60 characters at a word in the message", () => {
    renderMessage(dismissed(LONG));

    const text = screen.getByText(/is not for you\.$/).textContent ?? "";
    const cut = text.slice(1, text.indexOf("…") + 1);
    expect(cut.endsWith("…")).toBe(true);
    expect(LONG.startsWith(cut.slice(0, -1))).toBe(true);
    expect(text).not.toContain(LONG);
  });
});

describe("the words that the live region announces", () => {
  it("are the same words as the visible message", () => {
    const message = dismissed(LONG, { count: 2, inCities: true });
    renderWithProviders(
      <>
        <Announcer message={message} />
        <MarkNotice message={message} onUndo={vi.fn()} overOffer={false} />
      </>,
    );

    const announced = screen.getByTestId("announced").textContent ?? "";
    const visible = document.querySelector("[data-notice-area]")?.textContent ?? "";
    expect(announced).toContain("…");
    expect(visible).toContain(announced);
  });
});
