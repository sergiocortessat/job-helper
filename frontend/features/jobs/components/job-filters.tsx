"use client";

import { useTranslations } from "next-intl";
import { useMemo } from "react";
import { Select } from "@/components/ui/select";
import { useNames } from "@/hooks/use-names";
import { STATUSES, type Tab } from "../constants/views";
import type { Status } from "../types/offers";

type Props = {
  tab: Tab;
  status: Status | null;
  country: string | null;
  /** The countries to offer. */
  countries: string[];
  onStatusChange: (status: Status | null) => void;
  onCountryChange: (country: string | null) => void;
};

/** "Status", only in "All", and "Country". */
export function JobFilters(props: Props) {
  const { tab, status, country, countries, onStatusChange, onCountryChange } = props;
  const t = useTranslations("JobsPage");

  // A country of the address that no offer names is still shown as the chosen one.
  const codes = useMemo(
    () => (country && !countries.includes(country) ? [...countries, country] : countries),
    [countries, country],
  );
  const { options } = useNames("region", codes);
  const inAll = tab === "all";
  const remove = (name: string) => t("filters.remove", { name });

  return (
    // Side by side, and one under the other when a chosen name does not fit.
    <div className="mb-3 flex flex-wrap gap-3.5">
      {inAll && (
        <div className="min-w-40 flex-auto">
          <Select
            label={t("filters.status")}
            value={status ?? ""}
            onValueChange={(next) => onStatusChange(STATUSES.find((code) => code === next) ?? null)}
            options={STATUSES.map((code) => ({ value: code, label: t(`statuses.${code}`) }))}
            placeholder={t("filters.all")}
            placeholderIsValue
            removeLabel={remove}
          />
        </div>
      )}
      <div className="min-w-40 flex-auto">
        <Select
          label={t("filters.country")}
          value={country ?? ""}
          onValueChange={(next) => onCountryChange(next || null)}
          options={options}
          placeholder={inAll ? t("filters.all") : t("filters.allCountries")}
          placeholderIsValue
          removeLabel={remove}
          searchable
          noResults={t("filters.noResults")}
        />
      </div>
    </div>
  );
}
