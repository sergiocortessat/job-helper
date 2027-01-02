"use client";

import { useTranslations } from "next-intl";
import { Chip } from "@/components/ui/chip";
import { ListRow } from "@/components/ui/list-rows";
import { Notice } from "@/components/ui/notice";
import { PLACE_NOTICES, type Tab } from "../constants/views";
import { usePlacesText } from "../hooks/use-places-text";
import type { Row } from "../types/offers";
import { daysAgo } from "../utils/age";

type Props = {
  row: Row;
  tab: Tab;
  workCountry: string | null;
  countryName: (code: string) => string;
  href: string;
  selected: boolean;
  onNavigate: (navigation: { preventDefault: () => void }) => void;
};

/** One offer, or the group of ads of one job. */
export function JobRow(props: Props) {
  const { row, tab, workCountry, countryName, href, selected, onNavigate } = props;
  const t = useTranslations("JobsPage");
  const placesText = usePlacesText(countryName);

  const { group } = row;
  const workplace = row.workplace ? t(`workplaces.${row.workplace as "remote"}`) : null;
  const places = group
    ? t(group.place_has_city ? "places.moreCities" : "places.morePlaces", {
        place: group.place,
        count: group.more_ads,
      })
    : placesText(row);
  const where = [workplace, places].filter(Boolean).join(" · ");
  const notice = PLACE_NOTICES.find((code) => (group ?? row).notices.includes(code));

  function age() {
    const now = new Date();
    if (tab === "applied") return t("appliedAge", { days: daysAgo(row.status_changed_at, now) });
    return t("age", { days: daysAgo(row.posted_on ?? row.added_at, now) });
  }

  function noticeText(code: (typeof PLACE_NOTICES)[number]) {
    if (code === "location_unknown") return t("notices.location_unknown");
    if (!workCountry) return t(`notices.withoutCountry.${code}`);
    return t(`notices.${code}`, { country: countryName(workCountry) });
  }

  return (
    <ListRow id={row.id} href={href} selected={selected} onNavigate={onNavigate}>
      <span className="font-heading font-semibold text-offer-heading">
        {group?.title ?? row.title}
      </span>
      {row.company && <span>{row.company}</span>}
      {where && <span className="text-muted-foreground text-sm">{where}</span>}
      <span className="text-muted-foreground text-sm">{age()}</span>
      {notice && <Notice>{noticeText(notice)}</Notice>}
      {(tab === "all" || row.closed) && (
        <span className="mt-1 flex flex-wrap gap-2">
          {tab === "all" && <Chip>{t(`statuses.${row.status}`)}</Chip>}
          {row.closed && <Chip>{t("closed")}</Chip>}
        </span>
      )}
    </ListRow>
  );
}
