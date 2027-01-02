// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { JobRow } from "../../../features/jobs/components/job-row";
import type { Row } from "../../../features/jobs/types/offers";
import en from "../../../locales/en.json" with { type: "json" };
import { cleanup, renderWithProviders } from "../helpers/render";

vi.mock("@/lib/i18n/navigation", () => import("../helpers/navigation-mock"));

afterEach(cleanup);

const texts = en.JobsPage;
const countryName = (code: string) => (code === "PL" ? "Poland" : code);

/** A calendar day `days` before today, as the API writes a publication date. */
function daysBefore(days: number): string {
  const day = new Date();
  day.setDate(day.getDate() - days);
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
}

function row(overrides: Record<string, unknown> = {}): Row {
  return {
    id: "a",
    title: "Backend engineer",
    company: "Example Labs",
    worldwide: false,
    regions: [],
    countries: ["PL"],
    open_countries: ["PL"],
    workplace: "remote",
    status: "new",
    posted_on: daysBefore(3),
    added_at: "2026-12-30T10:00:00Z",
    status_changed_at: "2027-01-01T10:00:00Z",
    notices: [],
    closed: false,
    group: null,
    ...overrides,
  } as unknown as Row;
}

function renderRow(
  item: Row,
  tab: "new" | "saved" | "applied" | "interview" | "all" = "new",
  workCountry: string | null = "PL",
) {
  return renderWithProviders(
    <JobRow
      row={item}
      tab={tab}
      workCountry={workCountry}
      countryName={countryName}
      href="/jobs?offer=a"
      selected={false}
      onNavigate={vi.fn()}
    />,
  );
}

describe("a row of the list", () => {
  it("shows the title, the company, the workplace with the places, and the age in days", () => {
    renderRow(row());

    expect(screen.getByText("Backend engineer")).toBeTruthy();
    expect(screen.getByText("Example Labs")).toBeTruthy();
    expect(screen.getByText("Remote · Poland")).toBeTruthy();
    expect(screen.getByText("3 days ago")).toBeTruthy();
  });

  it("shows the age of a saved offer from its publication date, and Today for the same day", () => {
    renderRow(row({ posted_on: daysBefore(0) }), "saved");

    expect(screen.getByText("Today")).toBeTruthy();
  });

  it("says when the person applied in the Applied tab", () => {
    renderRow(row({ status: "applied", status_changed_at: new Date().toISOString() }), "applied");

    expect(screen.getByText("Applied today")).toBeTruthy();
  });

  it("has no status chip in a tab that has one status, and a chip with the status in All", () => {
    const { unmount } = renderRow(row({ status: "offer" }), "interview");
    expect(screen.queryByText(texts.statuses.offer)).toBeNull();
    unmount();

    renderRow(row({ status: "offer" }), "all");
    expect(screen.getByText("I got an offer")).toBeTruthy();
  });

  it("has a Closed chip for a closed offer, in any tab", () => {
    renderRow(row({ closed: true }), "saved");

    expect(screen.getByText("Closed")).toBeTruthy();
  });

  it("shows the place notice of the row, in words that name the country", () => {
    renderRow(row({ notices: ["location_check_hiring", "company_unknown"] }));

    expect(screen.getByText("Check if they hire from Poland")).toBeTruthy();
    expect(screen.queryByText(texts.notices.company_unknown)).toBeNull();
  });

  it("uses the notice without the country when the profile has no work country", () => {
    renderRow(row({ notices: ["location_text_restricts"] }), "new", null);

    expect(screen.getByText(texts.notices.withoutCountry.location_text_restricts)).toBeTruthy();
  });
});

describe("a group of ads in the list", () => {
  const group = {
    title: "Software Engineer, AI Data",
    place: "Warsaw, Poland",
    place_has_city: true,
    ad_count: 53,
    more_ads: 52,
    notices: [],
    ads: [],
  };

  it("shows the title without the place and the place with how many more cities", () => {
    renderRow(row({ group }));

    expect(screen.getByText("Software Engineer, AI Data")).toBeTruthy();
    expect(screen.getByText("Remote · Warsaw, Poland, and 52 more cities")).toBeTruthy();
  });

  it("says places, not cities, when the place of the first ad is only a country", () => {
    renderRow(row({ group: { ...group, place: "Ireland", place_has_city: false, more_ads: 5 } }));

    expect(screen.getByText("Remote · Ireland, and 5 more places")).toBeTruthy();
  });
});

describe("an offer with no place", () => {
  it("shows no places in the workplace line", () => {
    renderRow(row({ countries: [], workplace: null }));

    expect(screen.queryByText(/Anywhere|more/)).toBeNull();
  });
});
