"use client";

import { useLocale, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Notice } from "@/components/ui/notice";
import type { OfferResponse } from "@/lib/api/generated/types.gen";
import type { Status } from "../types/offers";
import { fullDate } from "../utils/dates";
import { salaryAmounts } from "../utils/salary";

type Level = "h2" | "h3";

type ToCheckProps = {
  level: Level;
  notices: string[];
  workCountry: string | null;
  countryName: (code: string) => string;
};

/** What the person should check. The salary has its own line in "In short". */
export function ToCheck({ level: Heading, notices, workCountry, countryName }: ToCheckProps) {
  const t = useTranslations("JobsPage");
  const codes = notices.filter((code) => code !== "salary_not_stated");
  if (codes.length === 0) return null;

  function textOf(code: string) {
    const key = code as "location_check_hiring" | "location_text_restricts";
    if (key === "location_check_hiring" || key === "location_text_restricts") {
      if (!workCountry) return t(`notices.withoutCountry.${key}`);
      return t(`notices.${key}`, { country: countryName(workCountry) });
    }
    return t(`notices.${code as "location_unknown"}`);
  }

  return (
    <section className="flex flex-col gap-2">
      <Heading className="font-semibold text-offer-heading">{t("toCheck")}</Heading>
      <ul className="flex flex-col gap-1">
        {codes.map((code) => (
          <li key={code}>
            <Notice>{textOf(code)}</Notice>
          </li>
        ))}
      </ul>
    </section>
  );
}

type InShortProps = { level: Level; offer: OfferResponse; status: Status };

/** Level, contract, salary and dates. Only the ones that the offer has, and always the salary. */
export function InShort({ level: Heading, offer, status }: InShortProps) {
  const t = useTranslations("JobsPage");
  const locale = useLocale();

  function salary() {
    const amounts = salaryAmounts(offer, locale);
    if (!amounts) return t("inShort.notStated");
    const text = t(`salary.${amounts.kind}`, { amount: amounts.amount });
    return offer.salary_period ? `${text} ${t(`salary.periods.${offer.salary_period}`)}` : text;
  }

  const lines: [string, ReactNode][] = [
    [t("inShort.applied"), status === "applied" && fullDate(offer.status_changed_at, locale)],
    [t("inShort.level"), offer.seniority],
    [t("inShort.contract"), offer.contract_type],
    [t("inShort.salary"), salary()],
    [t("inShort.closes"), offer.closes_on && fullDate(offer.closes_on, locale)],
  ];

  return (
    <section className="flex flex-col gap-2">
      <Heading className="font-semibold text-offer-heading">{t("inShort.heading")}</Heading>
      <dl className="flex flex-col gap-3">
        {lines.map(
          ([name, value]) =>
            value && (
              <div key={name}>
                <dt className="text-muted-foreground text-sm">{name}</dt>
                <dd className="wrap-anywhere">{value}</dd>
              </div>
            ),
        )}
      </dl>
    </section>
  );
}
