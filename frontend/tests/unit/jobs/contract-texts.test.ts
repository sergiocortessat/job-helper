import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import en from "../../../locales/en.json" with { type: "json" };

// The backend's contract: the codes it can send, read from its own source files.
const backend = join(import.meta.dirname, "../../../../backend/src/job_helper");
const read = (path: string) => readFileSync(join(backend, path), "utf8");

/** The quoted codes of a Python tuple or Literal body. */
const quoted = (body: string) => [...body.matchAll(/"([a-z_]+)"/g)].map((match) => match[1]);

function codesOf(): Record<
  "statuses" | "notices" | "workplaces" | "regions" | "sources",
  string[]
> {
  const offer = read("domain/offers/offer.py");
  const verdict = read("domain/search/verdict.py");
  const workplace = read("domain/workplace.py");
  const regions = read("domain/regions.py");
  const bootstrap = read("bootstrap.py");
  return {
    statuses: quoted(offer.match(/OfferStatus = Literal\[(.*?)\]/)?.[1] ?? ""),
    notices: quoted(verdict.match(/NoticeCode = Literal\[([\s\S]*?)\]/)?.[1] ?? ""),
    workplaces: quoted(
      workplace.match(/WORKPLACES: tuple\[str, \.\.\.\] = \(([\s\S]*?)\)/)?.[1] ?? "",
    ),
    regions: [...regions.matchAll(/^ {4}"([a-z_]+)": frozenset/gm)].map((match) => match[1]),
    sources: [
      ...(bootstrap.match(/return \{("jobicy"[^}]*)\}/)?.[1] ?? "").matchAll(/"([a-z]+)":/g),
    ].map((match) => match[1]),
  };
}

const texts = en.JobsPage;
const textOf = (value: unknown): value is string => typeof value === "string" && value.length > 0;

describe("the texts of the codes the backend sends", () => {
  const codes = codesOf();

  it("reads the contract from the backend, and finds every list", () => {
    expect(codes.statuses).toHaveLength(7);
    expect(codes.notices.length).toBeGreaterThan(5);
    expect(codes.workplaces).toEqual(["remote", "hybrid", "on_site"]);
    expect(codes.regions).toHaveLength(7);
    expect(codes.sources).toEqual(expect.arrayContaining(["jobicy", "himalayas"]));
  });

  it.each(["new", "saved", "applied", "interview", "offer", "rejected", "dismissed"])(
    "has the text of the status %s",
    (status) => {
      expect(textOf(texts.statuses[status as keyof typeof texts.statuses])).toBe(true);
      expect(textOf(texts.actions[status as keyof typeof texts.actions])).toBe(true);
    },
  );

  it("has the text of every status code of the contract", () => {
    for (const status of codes.statuses) {
      expect(textOf(texts.statuses[status as keyof typeof texts.statuses]), status).toBe(true);
    }
  });

  it("has the text of every notice code that the page shows", () => {
    // The salary notice has its own line in "In short" and is never listed as a notice.
    const shown = codes.notices.filter((code) => code !== "salary_not_stated");
    for (const code of shown) {
      if (code === "location_check_hiring" || code === "location_text_restricts") {
        expect(textOf(texts.notices[code]), code).toBe(true);
        expect(textOf(texts.notices.withoutCountry[code]), `withoutCountry.${code}`).toBe(true);
      } else {
        expect(textOf(texts.notices[code as "company_unknown"]), code).toBe(true);
      }
    }
  });

  it("has the text of every workplace, region and source code", () => {
    for (const code of codes.workplaces) {
      expect(textOf(texts.workplaces[code as "remote"]), `workplaces.${code}`).toBe(true);
    }
    for (const code of codes.regions) {
      expect(textOf(texts.regions[code as "europe"]), `regions.${code}`).toBe(true);
    }
    for (const code of codes.sources) {
      expect(textOf(texts.sources[code as "jobicy"]), `sources.${code}`).toBe(true);
    }
  });
});
