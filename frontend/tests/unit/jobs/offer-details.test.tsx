// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { OfferResponse } from "@/lib/api/generated/types.gen";
import { InShort, ToCheck } from "../../../features/jobs/components/offer-details";
import en from "../../../locales/en.json" with { type: "json" };
import { cleanup, renderWithProviders } from "../helpers/render";

afterEach(cleanup);

const countryName = (code: string) => (code === "PL" ? "Poland" : code);

function offerOf(overrides: Record<string, unknown> = {}): OfferResponse {
  return {
    id: "a",
    title: "Backend engineer",
    company: null,
    worldwide: false,
    regions: [],
    countries: [],
    workplace: null,
    status: "new",
    posted_on: null,
    added_at: "2026-12-30T10:00:00Z",
    status_changed_at: "2027-01-01T10:00:00Z",
    notices: [],
    closed: false,
    open_countries: [],
    group: null,
    description: null,
    seniority: null,
    contract_type: null,
    salary_min: null,
    salary_max: null,
    salary_currency: null,
    salary_period: null,
    closes_on: null,
    sources: [],
    ...overrides,
  } as unknown as OfferResponse;
}

describe("what the person should check", () => {
  it("is absent when the offer has no notice to check", () => {
    const { container } = renderWithProviders(
      <ToCheck level="h2" notices={[]} workCountry="PL" countryName={countryName} />,
    );

    expect(container.textContent).toBe("");
  });

  it("is absent when its only notice is the salary, which has its own line", () => {
    const { container } = renderWithProviders(
      <ToCheck
        level="h2"
        notices={["salary_not_stated"]}
        workCountry="PL"
        countryName={countryName}
      />,
    );

    expect(container.textContent).toBe("");
  });

  it("lists each notice, with the country in the place notices, under a heading", () => {
    renderWithProviders(
      <ToCheck
        level="h2"
        notices={["location_check_hiring", "company_unknown"]}
        workCountry="PL"
        countryName={countryName}
      />,
    );

    expect(screen.getByRole("heading", { level: 2, name: "To check" })).toBeTruthy();
    expect(screen.getByText("Check if they hire from Poland")).toBeTruthy();
    expect(screen.getByText("The company is not named")).toBeTruthy();
  });

  it("uses the heading level it is given", () => {
    renderWithProviders(
      <ToCheck
        level="h3"
        notices={["company_unknown"]}
        workCountry="PL"
        countryName={countryName}
      />,
    );

    expect(screen.getByRole("heading", { level: 3, name: "To check" })).toBeTruthy();
  });

  it("says the place notice without a country when the profile has no work country", () => {
    renderWithProviders(
      <ToCheck
        level="h2"
        notices={["location_text_restricts"]}
        workCountry={null}
        countryName={countryName}
      />,
    );

    expect(
      screen.getByText(en.JobsPage.notices.withoutCountry.location_text_restricts),
    ).toBeTruthy();
  });
});

describe("the short facts of an offer", () => {
  it("shows only the salary, as Not stated, for an offer with everything missing", () => {
    renderWithProviders(<InShort level="h2" offer={offerOf()} status="new" />);

    expect(screen.getByText("In short")).toBeTruthy();
    expect(screen.getByText("Salary")).toBeTruthy();
    expect(screen.getByText("Not stated")).toBeTruthy();
    expect(screen.queryByText("Level")).toBeNull();
    expect(screen.queryByText("Contract")).toBeNull();
    expect(screen.queryByText("Closes")).toBeNull();
    expect(screen.queryByText("Applied")).toBeNull();
  });

  it("shows the date the person applied only while the status is Applied", () => {
    const { unmount } = renderWithProviders(
      <InShort
        level="h2"
        offer={offerOf({ status: "applied", status_changed_at: "2027-01-02T12:00:00Z" })}
        status="applied"
      />,
    );
    expect(screen.getByText("Applied")).toBeTruthy();
    expect(screen.getByText("2 January 2027")).toBeTruthy();
    unmount();

    renderWithProviders(
      <InShort
        level="h2"
        offer={offerOf({ status: "saved", status_changed_at: "2027-01-02T12:00:00Z" })}
        status="saved"
      />,
    );
    expect(screen.queryByText("Applied")).toBeNull();
  });

  it("shows the level, the contract and the closing day, with the day kept for a date only", () => {
    renderWithProviders(
      <InShort
        level="h2"
        offer={offerOf({
          seniority: "Senior",
          contract_type: "Full-time",
          closes_on: "2027-01-30",
        })}
        status="new"
      />,
    );

    expect(screen.getByText("Senior")).toBeTruthy();
    expect(screen.getByText("Full-time")).toBeTruthy();
    expect(screen.getByText("30 January 2027")).toBeTruthy();
  });

  it("shows a salary from its minimum, with its period, and keeps the amount in one piece", () => {
    renderWithProviders(
      <InShort
        level="h2"
        offer={offerOf({ salary_min: 40000, salary_currency: "EUR", salary_period: "annual" })}
        status="new"
      />,
    );

    const salary = screen.getByText(/From €40,000/);
    expect(salary.textContent).toContain("a year");
    expect(salary.className).toContain("wrap-anywhere");
  });
});
