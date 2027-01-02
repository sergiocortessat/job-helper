"use client";

import { useTranslations } from "next-intl";
import { useMemo } from "react";
import { Button } from "@/components/ui/button";
import type { ProfileOffersResponse } from "@/lib/api/generated/types.gen";
import type { Row, Status } from "../types/offers";
import type { JobsView } from "../utils/address";
import { namedCountries } from "../utils/filters";
import { holdsOffer } from "../utils/rows";
import { EmptyState } from "./empty-state";
import { JobFilters } from "./job-filters";
import { JobList } from "./job-list";
import { JobRow } from "./job-row";

type Props = {
  data: ProfileOffersResponse;
  view: JobsView;
  /** The rows of the tab, before the filters. */
  ofTab: Row[];
  /** The rows that the filters leave. */
  rows: Row[];
  /** The offer on screen. */
  openId: string | null;
  countryName: (code: string) => string;
  rowHref: (id: string) => string;
  onOpen: (id: string) => void;
  onFilter: (changes: { status?: Status | null; country?: string | null }) => void;
};

/** The filters and the rows of the tab on screen, or what there is instead. */
export function OfferList(props: Props) {
  const { data, view, ofTab, rows, openId, countryName, rowHref, onOpen, onFilter } = props;
  const t = useTranslations("JobsPage");
  const countries = useMemo(() => namedCountries(data.offers), [data.offers]);

  if (data.offers.length === 0) {
    return <EmptyState heading={t("noOffers.heading")} text={t("noOffers.text")} />;
  }
  if (ofTab.length === 0) {
    return <EmptyState heading={t("emptyTab.heading")} text={t("emptyTab.text")} />;
  }

  return (
    <>
      <JobFilters
        tab={view.tab}
        status={view.status}
        country={view.country}
        countries={countries}
        onStatusChange={(status) => onFilter({ status })}
        onCountryChange={(country) => onFilter({ country })}
      />
      {/* Always on the page, so screen readers announce each change of its text. */}
      <p role="status" className="text-muted-foreground text-sm not-empty:mb-3">
        {view.country &&
          rows.length > 0 &&
          t("countryLine", {
            shown: rows.length,
            total: ofTab.length,
            country: countryName(view.country),
          })}
      </p>
      {rows.length === 0 ? (
        <EmptyState heading={t("noResults.heading")} text={t("noResults.text")}>
          <Button variant="secondary" onClick={() => onFilter({ status: null, country: null })}>
            {t("noResults.clear")}
          </Button>
        </EmptyState>
      ) : (
        <JobList
          // Another view of the list starts from its first 25 rows.
          key={`${view.profile} ${view.tab} ${view.status} ${view.country}`}
          rows={rows}
          renderRow={(row) => (
            <JobRow
              key={row.id}
              row={row}
              tab={view.tab}
              workCountry={data.work_country}
              countryName={countryName}
              href={rowHref(row.id)}
              selected={openId !== null && holdsOffer(row, openId)}
              onNavigate={(navigation) => {
                navigation.preventDefault();
                onOpen(row.id);
              }}
            />
          )}
        />
      )}
    </>
  );
}
