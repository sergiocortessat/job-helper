import { describe, expect, it } from "vitest";
import { salaryAmounts } from "../../../features/jobs/utils/salary";

const salary = (
  salary_min: number | null,
  salary_max: number | null,
  salary_currency: string | null = "EUR",
) => ({ salary_min, salary_max, salary_currency });

describe("salary amounts", () => {
  it("has no amount without a minimum or a maximum", () => {
    expect(salaryAmounts(salary(null, null), "en-GB")).toBeNull();
  });

  it("reads a range as an exact amount from the minimum to the maximum", () => {
    const result = salaryAmounts(salary(40000, 50000), "en-GB");
    expect(result?.kind).toBe("exact");
    expect(result?.amount).toContain("40,000");
    expect(result?.amount).toContain("50,000");
  });

  it("shows one amount when the minimum and the maximum are the same", () => {
    const result = salaryAmounts(salary(40000, 40000), "en-GB");
    expect(result?.kind).toBe("exact");
    expect(result?.amount).not.toContain("–");
  });

  it("reads a minimum alone as from, and a maximum alone as up to", () => {
    expect(salaryAmounts(salary(40000, null), "en-GB")?.kind).toBe("from");
    expect(salaryAmounts(salary(null, 65000), "en-GB")?.kind).toBe("upTo");
  });

  it("never breaks a line inside an amount: its spaces are no-break spaces", () => {
    const result = salaryAmounts(salary(40000, 50000), "en-GB");
    expect(result?.amount).not.toMatch(/ /);
    expect(result?.amount).toContain("\u00a0");
  });

  it("writes the amount as a number when there is no currency", () => {
    const result = salaryAmounts(salary(40000, null, null), "en-GB");
    expect(result?.amount).toContain("40,000");
    expect(result?.amount).not.toMatch(/€/);
  });
});
