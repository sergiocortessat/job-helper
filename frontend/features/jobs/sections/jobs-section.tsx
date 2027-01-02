"use client";

import { useTranslations } from "next-intl";
import { useEffect, useEffectEvent, useState } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { ItemStates } from "@/components/shared/item-states";
import { LoadError } from "@/components/shared/load-error";
import { RetryNotice } from "@/components/shared/retry-notice";
import { buttonVariants } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { TabNav } from "@/components/ui/tab-nav";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import { useNames } from "@/hooks/use-names";
import { useRetryFocus } from "@/hooks/use-retry-focus";
import type { ProfileOffersResponse } from "@/lib/api/generated/types.gen";
import { COUNTRIES } from "@/lib/countries";
import { Link } from "@/lib/i18n/navigation";
import { EmptyState } from "../components/empty-state";
import { JobsLayout } from "../components/jobs-layout";
import { MarkNotice } from "../components/mark-notice";
import { OfferList } from "../components/offer-list";
import { OfferView } from "../components/offer-view";
import { TABS } from "../constants/views";
import { useJobLists } from "../hooks/use-job-lists";
import { useJobsAddress } from "../hooks/use-jobs-address";
import { useListPlace } from "../hooks/use-list-place";
import { useMarkFocus } from "../hooks/use-mark-focus";
import { useOffer } from "../hooks/use-offer";
import { useOfferMarks } from "../hooks/use-offer-marks";
import { rowsOfCountry, rowsOfTab } from "../utils/filters";
import { holdsOffer } from "../utils/rows";

/** The offers of a search profile, by status. */
export function JobsSection() {
  const t = useTranslations("JobsPage");
  const address = useJobsAddress();
  const { view, hrefTo, go, closeOffer } = address;
  const isDesktop = useIsDesktop();
  const { nameOf } = useNames("region", COUNTRIES);
  const { profileId, state, profiles, offers, retry } = useJobLists(view.profile);
  const { titleRef, tryAgain } = useRetryFocus(state.kind, retry);

  // The address always says which profile is on screen, so that it can be shared.
  const writeProfile = useEffectEvent((id: string) => {
    if (!view.profile) go({ profile: id }, "replace");
  });
  useEffect(() => {
    if (profileId) writeProfile(profileId);
  }, [profileId]);

  const viewKey = `${profileId} ${view.tab} ${view.status} ${view.country}`;
  // On the phone the offer is a view of its own, in place of the list.
  const focus = useMarkFocus(Boolean(view.offer) && !isDesktop, viewKey);
  const marks = useOfferMarks({ profileId, viewKey, isDesktop, focus });

  const read = state.kind === "ready" ? offers.data : undefined;
  // What was read, with the marks that are on their way.
  const data = read && marks.withPending(read);
  const counts = data && {
    ...data.counts,
    all: Object.values(data.counts).reduce((sum, count) => sum + count, 0),
  };

  let title = t("pendingTitle");
  if (counts) title = t(`titles.${view.tab}`, { count: counts[view.tab] });
  else if (state.kind === "notFound") title = t("notFoundTitle");
  else if (state.kind === "noProfile") title = t("noProfileTitle");

  const names = profiles.data ?? [];

  const rowsOf = (list: ProfileOffersResponse) =>
    rowsOfCountry(rowsOfTab(list.offers, view.tab, view.status), view.country);
  const ofTab = data ? rowsOfTab(data.offers, view.tab, null) : [];
  const rows = data ? rowsOf(data) : [];

  // With no offer in the address, desktop shows the last one opened in this list, or the first.
  const [lastOpened] = useState(() => new Map<string, string>());
  useEffect(() => {
    if (view.offer) lastOpened.set(viewKey, view.offer);
  }, [view.offer, viewKey, lastOpened]);
  const last = lastOpened.get(viewKey);
  const fallback = last && rows.some((row) => holdsOffer(row, last)) ? last : rows[0]?.id;
  const openId = view.offer ?? (isDesktop ? (fallback ?? null) : null);
  const openRow = openId ? data?.offers.find((row) => holdsOffer(row, openId)) : undefined;
  const offer = useOffer(openId, profileId);

  const place = useListPlace(view.offer, viewKey, isDesktop);
  const openRowId = view.offer ? (openRow?.id ?? view.offer) : null;
  const rememberRow = useEffectEvent((id: string) => place.remember(id));
  useEffect(() => {
    if (openRowId) rememberRow(openRowId);
  }, [openRowId]);
  const offerOnPhone = Boolean(data && view.offer) && !isDesktop;

  /** Leaves the offer on screen: for another one on desktop, for the list on the phone. */
  function leaveFor(id: string | null) {
    if (isDesktop) go({ offer: id }, "replace");
    else if (view.offer) closeOffer();
  }
  const { message } = marks;
  // Messages are above the list. On desktop a failure is above the offer, where it was asked,
  // and on the phone an offer on screen takes the place of the list.
  const overOffer = isDesktop ? message?.kind === "failed" && Boolean(openId) : offerOnPhone;
  const notice = message && (
    <MarkNotice
      message={message}
      overOffer={overOffer}
      onUndo={() => marks.undo((id) => go({ offer: id }, "replace"))}
    />
  );

  return (
    <PageFrame
      title={title}
      titleRef={titleRef}
      stickyTabs
      menuOnlyOnPhone={Boolean(data && view.offer)}
      action={
        names.length > 0 && (
          <div className="w-full lg:w-72">
            <Select
              variant="header"
              label={t("profile")}
              value={names.some(({ id }) => id === profileId) ? (profileId as string) : ""}
              onValueChange={(profile) => go({ profile, offer: null }, "replace")}
              options={names.map(({ id, name }) => ({ value: id, label: name }))}
              placeholder={t("chooseProfile")}
            />
          </div>
        )
      }
      tabs={
        counts && (
          <TabNav
            label={t("tabsLabel")}
            tabs={TABS.map((tab) => ({
              href: hrefTo({ tab, status: null, offer: null }),
              label: t(`tabs.${tab}`, { count: counts[tab] }),
              current: tab === view.tab,
              prefetch: false,
              onOpen: (navigation) => {
                navigation.preventDefault();
                if (tab === view.tab) return;
                go({ tab, status: null, offer: null }, "push");
                // The copy is drawn at once, and the API is asked behind it.
                offers.refetch();
              },
            }))}
          />
        )
      }
    >
      {/* Always on the page, so that every mark is announced. */}
      <p role="status" className="sr-only">
        <span key={marks.announcement.number}>{marks.announcement.text}</span>
      </p>
      <RetryNotice
        failed={Boolean(data) && offers.isError}
        text={t("checkFailed")}
        retryText={t("tryAgain")}
        retrying={offers.isFetching}
        onRetry={() => offers.refetch()}
      />
      <RetryNotice
        failed={Boolean(data) && profiles.isError}
        text={t("profilesFailed")}
        retryText={t("tryAgain")}
        retrying={profiles.isFetching}
        onRetry={() => profiles.refetch()}
      />

      {(state.kind === "loading" || state.kind === "retrying" || state.kind === "error") && (
        <ItemStates
          kind={state.kind}
          loadingText={t("loading")}
          error={
            state.kind === "error" && (
              <LoadError
                title={t(`errors.${state.error}.title`)}
                text={t(`errors.${state.error}.text`)}
              />
            )
          }
          retryText={t("tryAgain")}
          onRetry={tryAgain}
        />
      )}
      {state.kind === "notFound" && (
        <ItemStates
          kind="notFound"
          loadingText={t("loading")}
          error={null}
          notFound={{ text: t("notFoundText"), backHref: "/jobs", backText: t("goToJobs") }}
          retryText={t("tryAgain")}
          onRetry={tryAgain}
        />
      )}
      {state.kind === "noProfile" && (
        <EmptyState heading={t("noProfile.heading")} text={t("noProfile.text")}>
          <Link href="/profiles/new" className={buttonVariants()}>
            {t("noProfile.create")}
          </Link>
        </EmptyState>
      )}
      {data && (
        <JobsLayout
          tab={view.tab}
          offerOnPhone={Boolean(view.offer)}
          offerNotice={overOffer && notice}
          wide={ofTab.length === 0}
          backHref={hrefTo({ offer: null })}
          onBack={closeOffer}
          list={
            <>
              {!overOffer && notice}
              <OfferList
                data={data}
                view={view}
                ofTab={ofTab}
                rows={rows}
                openId={openId}
                countryName={nameOf}
                rowHref={(id) => hrefTo({ offer: id })}
                onOpen={(id) => {
                  // A tap or a key opens it, so on the phone its title takes the focus.
                  if (!isDesktop) {
                    place.leave(id);
                    focus({ kind: "title" });
                  }
                  go({ offer: id }, isDesktop ? "replace" : "push");
                }}
                // A filter changes what is in the list, so the open offer is left.
                onFilter={(changes) => {
                  go({ ...changes, offer: null }, "replace");
                  offers.refetch();
                }}
              />
            </>
          }
          offer={
            openId && (
              <OfferView
                offerId={openId}
                row={openRow}
                query={offer}
                workCountry={data.work_country}
                countryName={nameOf}
                listHref={hrefTo({ offer: null })}
                adHref={(id) => hrefTo({ offer: id })}
                onPickAd={(id) => go({ offer: id }, "replace")}
                pendingStatus={marks.pendingStatus(openId)}
                busy={marks.isBusy(openId)}
                onMark={(status) =>
                  marks.mark({
                    data,
                    rows,
                    rowsAfter: rowsOf,
                    offerId: openId,
                    row: openRow,
                    offer: offer.data,
                    status,
                    leaveFor,
                  })
                }
              />
            )
          }
        />
      )}
    </PageFrame>
  );
}
