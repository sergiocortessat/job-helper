"use client";

import { ExternalLink } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useEffectEvent, useRef } from "react";
import { LoadError } from "@/components/shared/load-error";
import { RetryNotice } from "@/components/shared/retry-notice";
import { ActionBar } from "@/components/ui/action-bar";
import { Button, buttonVariants } from "@/components/ui/button";
import { Chip } from "@/components/ui/chip";
import { Note } from "@/components/ui/notice";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import { Link } from "@/lib/i18n/navigation";
import { loadState } from "@/lib/load-state";
import { QUICK_STATUSES } from "../constants/views";
import { isUnknownOffer, type useOffer } from "../hooks/use-offer";
import { usePlacesText } from "../hooks/use-places-text";
import type { Row, Status } from "../types/offers";
import { daysAgo } from "../utils/age";
import { fullDate } from "../utils/dates";
import { noticesOf } from "../utils/rows";
import { isWebLink } from "../utils/safe-link";
import { type Entry, LinkEntries } from "./link-entries";
import { InShort, ToCheck } from "./offer-details";
import { OfferText } from "./offer-text";
import { StatusButtons, StatusList } from "./status-actions";

/** From 1024 px, how many cities of a group show at first. */
const CITIES = 5;

type Props = {
  offerId: string;
  /** The row of the list that has the offer. Without it, only what the API says of it. */
  row: Row | undefined;
  query: ReturnType<typeof useOffer>;
  workCountry: string | null;
  countryName: (code: string) => string;
  /** The link of "no longer exists". */
  listHref: string;
  adHref: (id: string) => string;
  onPickAd: (id: string) => void;
  /** The status that a mark on its way sets. */
  pendingStatus: Status | undefined;
  /** While a mark of this offer is on its way. */
  busy: boolean;
  onMark: (status: Status) => void;
};

/** One offer. What the row of the list has is drawn at once, and the rest when it arrives. */
export function OfferView(props: Props) {
  const { offerId, row, query, workCountry, countryName, listHref, adHref, onPickAd } = props;
  const { pendingStatus, busy, onMark } = props;
  const t = useTranslations("JobsPage");
  const locale = useLocale();
  const placesText = usePlacesText(countryName);
  const isDesktop = useIsDesktop();
  const Title = isDesktop ? "h2" : "h1";
  const level = isDesktop ? "h3" : "h2";

  const offer = query.data;
  const gone = isUnknownOffer(query.error);
  const group = row?.group;
  const ad = group?.ads.find(({ id }) => id === offerId);
  const known = ad ?? row ?? offer;
  const title = gone ? t("offerGone") : (group?.title ?? known?.title);

  const cardRef = useRef<HTMLElement>(null);

  // On desktop, another offer is read from its start, also after the page was scrolled down.
  const rowId = row?.id ?? offerId;
  const showStart = useEffectEvent(() => {
    const card = cardRef.current;
    if (!isDesktop || !card) return;
    // The bar of tabs, when it is at the top, covers what is behind it.
    const bar = document.querySelector("[data-sticky-tabs]")?.getBoundingClientRect().bottom ?? 0;
    if (card.getBoundingClientRect().top < bar) card.scrollIntoView();
  });
  useEffect(() => {
    if (rowId) showStart();
  }, [rowId]);

  const heading = title && (
    <Title data-offer-title tabIndex={-1} className="wrap-anywhere font-semibold text-offer-title">
      {title}
    </Title>
  );
  const card = "flex min-w-0 flex-col rounded-surface bg-card p-4 text-card-foreground lg:p-8";

  if (gone) {
    return (
      <article ref={cardRef} className={`${card} items-start gap-4`}>
        {heading}
        <Link href={listHref} className={buttonVariants({ variant: "secondary" })}>
          {t("backToList")}
        </Link>
      </article>
    );
  }

  const state = offer ? null : (loadState(query) ?? { kind: "loading" as const });
  const workplace = known?.workplace ? t(`workplaces.${known.workplace as "remote"}`) : null;
  const meta = known && [known.company, workplace, place(), age()].filter(Boolean).join(" · ");
  // The links of an ad are known from the list; those of one offer come with it.
  const best = (offer?.sources ?? ad?.links)?.[0];
  const notices = row ? noticesOf(row, offerId) : [];
  const status = pendingStatus ?? known?.status;
  const changedAt = (ad ?? row ?? offer)?.status_changed_at;
  const groupSize = status === "new" ? group?.ad_count : undefined;
  const actions = { busy, onMark };

  /** The city of the ad, or the only country of an offer. */
  function place() {
    if (ad) return ad.place;
    if (!known || known.worldwide || known.regions.length > 0) return null;
    return known.countries.length === 1 ? countryName(known.countries[0]) : null;
  }

  function age() {
    if (!known) return null;
    return t("age", { days: daysAgo(known.posted_on ?? known.added_at, new Date()) });
  }

  function sourceName(source: string) {
    const key = `sources.${source as "jobicy"}` as const;
    return t.has(key) ? t(key) : source;
  }

  function entries() {
    if (group) {
      // The same word as the row of the group, which says "cities" or "places".
      const heading = group.place_has_city
        ? t("inCities", { count: group.ad_count })
        : t("inPlaces", { count: group.ad_count });
      const list: Entry[] = group.ads.map((one) => ({
        key: one.id,
        name: one.place,
        links: one.links,
        pick: { href: adHref(one.id), onPick: () => onPickAd(one.id) },
      }));
      return (
        <LinkEntries
          key={rowId}
          heading={heading}
          level={level}
          entries={list}
          currentKey={offerId}
          desktopLimit={CITIES}
        />
      );
    }
    if (!offer) return null;
    const list: Entry[] = offer.sources.map((source) => ({
      key: `${source.source} ${source.external_id}`,
      // A link whose places were never kept shows only its source.
      name:
        source.worldwide === null ? null : placesText({ ...source, worldwide: source.worldwide }),
      links: [source],
    }));
    return (
      <LinkEntries
        key={offerId}
        heading={t("links")}
        level={level}
        entries={list}
        currentKey={list[0]?.key ?? ""}
      />
    );
  }

  const buttons = status && (
    <StatusButtons status={status} groupSize={groupSize} shared={!isDesktop} {...actions} />
  );

  return (
    <article ref={cardRef} className={`${card} gap-4`}>
      {status === "dismissed" && changedAt && (
        <Note>{t("dismissedOn", { date: fullDate(changedAt, locale) })}</Note>
      )}
      <div className="flex flex-col gap-2">
        {heading}
        {meta && <p className="wrap-anywhere">{meta}</p>}
        {(offer?.closed ?? known?.closed) && (
          <p>
            <Chip>{t("closed")}</Chip>
          </p>
        )}
      </div>
      <div className="flex flex-col gap-3 border-b pb-4">
        <div className="flex min-h-11 flex-wrap gap-3">
          {/* On the phone they are in the bar above the menu. */}
          {isDesktop && buttons}
          {best && isWebLink(best.page_url) && (
            // As wide as the card on the phone: a column stretches what it holds.
            <div className="flex w-full flex-col lg:w-auto">
              <a
                href={best.page_url}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonVariants({ variant: "secondary-icon" })}
              >
                {t("openOn", { source: sourceName(best.source) })}
                <ExternalLink aria-hidden="true" className="size-5" />
              </a>
            </div>
          )}
        </div>
        {/* Under the buttons on desktop, and over the link on the phone. */}
        {status && status !== "new" && (
          <div className="max-lg:order-first">
            <StatusList status={status} {...actions} />
          </div>
        )}
      </div>
      {!isDesktop && status && QUICK_STATUSES[status].length > 0 && (
        <ActionBar>{buttons}</ActionBar>
      )}

      <RetryNotice
        failed={Boolean(offer) && query.isError}
        text={t("checkFailed")}
        retryText={t("tryAgain")}
        retrying={query.isFetching}
        onRetry={() => query.refetch()}
      />

      {/* On the phone the details come before the text; on desktop they are at its side. */}
      <div className="flex flex-col gap-6 lg:grid lg:grid-cols-[minmax(0,2fr)_minmax(11rem,1fr)]">
        <div className="flex min-w-0 flex-col gap-6 lg:order-last">
          <ToCheck
            level={level}
            notices={notices}
            workCountry={workCountry}
            countryName={countryName}
          />
          {entries()}
          {offer && <InShort level={level} offer={offer} status={status ?? offer.status} />}
        </div>
        <div className="min-w-0">
          {/* Always on the page, so screen readers announce its text. */}
          <p role="status" className="text-muted-foreground">
            {(state?.kind === "loading" || state?.kind === "retrying") && t("loadingOffer")}
          </p>
          {state?.kind === "error" && (
            <LoadError
              title={t(`errors.${state.error}.title`)}
              text={t(`errors.${state.error}.text`)}
            />
          )}
          {(state?.kind === "error" || state?.kind === "retrying") && (
            <Button
              disabled={state.kind === "retrying"}
              focusableWhenDisabled
              onClick={() => query.refetch()}
            >
              {t("tryAgain")}
            </Button>
          )}
          {offer &&
            (offer.description ? (
              <OfferText text={offer.description} />
            ) : (
              <p className="text-muted-foreground">{t("noText")}</p>
            ))}
        </div>
      </div>
    </article>
  );
}
