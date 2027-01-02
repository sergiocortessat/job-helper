import type { Tab } from "../constants/views";
import type { Row, Status } from "../types/offers";

/** The rows of a tab. "all" has every row, or those of one status. */
export function rowsOfTab(rows: Row[], tab: Tab, status: Status | null): Row[] {
  const wanted = tab === "all" ? status : tab;
  return wanted ? rows.filter((row) => row.status === wanted) : rows;
}

/** A row counts when it, or an ad of its group, is open to the country or to anywhere. */
export function rowsOfCountry(rows: Row[], country: string | null): Row[] {
  if (!country) return rows;
  return rows.filter((row) =>
    (row.group?.ads ?? [row]).some((ad) => ad.worldwide || ad.open_countries.includes(country)),
  );
}

/** The countries that some offer names. */
export function namedCountries(rows: Row[]): string[] {
  const codes = rows.flatMap((row) => (row.group?.ads ?? [row]).flatMap((ad) => ad.countries));
  return [...new Set(codes)];
}
