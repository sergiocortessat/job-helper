"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import type { OfferResponse, ProfileOffersResponse } from "@/lib/api/generated/types.gen";
import { type MarkMessage, useMessageText } from "../components/mark-notice";
import type { Row, Status } from "../types/offers";
import { applyMark, type Mark } from "../utils/marks";
import { holdsOffer } from "../utils/rows";
import { shortTitle } from "../utils/short-title";
import type { FocusTarget } from "./use-mark-focus";
import { useMarks } from "./use-marks";

type Options = {
  profileId: string | null;
  /** The profile, tab and filters. Another view has no message of this one. */
  viewKey: string;
  isDesktop: boolean;
  focus: (target: FocusTarget) => void;
};

/** The marks on the page: what they change at once, what they say and where they lead. */
export function useOfferMarks({ profileId, viewKey, isDesktop, focus }: Options) {
  const t = useTranslations("JobsPage");
  const textOf = useMessageText();
  const [message, setMessage] = useState<(MarkMessage & { viewKey: string }) | null>(null);
  /** For screen readers. The number makes the same words count as new ones. */
  const [announcement, setAnnouncement] = useState({ text: "", number: 0 });
  /** The last mark asked for: the answer of an older one says nothing. */
  const latest = useRef<Mark | null>(null);
  const currentView = useRef(viewKey);
  currentView.current = viewKey;

  useEffect(() => {
    setMessage((shown) => (shown && shown.viewKey !== viewKey ? null : shown));
  }, [viewKey]);

  const announce = (text: string) =>
    setAnnouncement((before) => ({ text, number: before.number + 1 }));

  function show(next: MarkMessage) {
    setMessage({ ...next, viewKey: currentView.current });
    announce(textOf(next));
  }

  const { send, pending } = useMarks({
    onSaved: (mark, answer) => {
      if (latest.current !== mark || answer.saved.length === 0) return;
      show({ kind: "movedToSaved", mark, count: answer.saved.length });
      focus({ kind: "notice" });
    },
    onFailed: (mark) => {
      show({ kind: "failed", mark });
      focus({ kind: "notice" });
    },
  });

  function start(mark: Mark) {
    latest.current = mark;
    setMessage(null);
    send(mark);
  }

  /** The list with the marks that are on their way. */
  const withPending = (data: ProfileOffersResponse) => pending.reduce(applyMark, data);

  type Request = {
    /** The list on screen, and the rows that the tab and the filters show of it. */
    data: ProfileOffersResponse;
    rows: Row[];
    rowsAfter: (data: ProfileOffersResponse) => Row[];
    offerId: string;
    row: Row | undefined;
    offer: OfferResponse | undefined;
    status: Status;
    /** Shows an offer on desktop, or the list on the phone. */
    leaveFor: (id: string | null) => void;
  };

  function mark(request: Request) {
    const { data, rows, rowsAfter, offerId, row, offer, status, leaveFor } = request;
    if (!profileId) return;
    // "Not for me" on a new group is for every ad that the person sees in it.
    const group = status === "dismissed" ? row?.group : undefined;
    const ids = group ? group.ads.map((ad) => ad.id) : [offerId];
    const title = row?.group?.title ?? row?.title ?? offer?.title ?? "";
    const next: Mark = {
      ids,
      status,
      profileId,
      title,
      several: Boolean(group),
      at: new Date().toISOString(),
    };
    const previous = row?.group ? "new" : (row?.status ?? offer?.status ?? "new");
    const place = rows.findIndex((one) => holdsOffer(one, offerId));
    const after = rowsAfter(applyMark(data, next));
    const stays = after.some((one) => holdsOffer(one, offerId));
    start(next);

    if (status === "dismissed") {
      const index = row ? data.offers.indexOf(row) : -1;
      show({
        kind: "dismissed",
        mark: next,
        previous,
        rows: row ? [{ row, index }] : [],
        count: group?.ad_count,
        inCities: group?.place_has_city,
      });
    } else {
      const words = { title: shortTitle(next.title), status: t(`statuses.${status}`) };
      announce(t("messages.marked", words));
    }

    if (stays && status !== "dismissed") {
      focus({ kind: "title" });
      return;
    }
    // The row that takes its place, or the one before it. In "All" the dismissed one stays.
    const others = after.filter((one) => !holdsOffer(one, offerId));
    const target = place < 0 ? undefined : (others[place] ?? others[place - 1]);
    if (status === "dismissed") focus({ kind: "undo" });
    else focus(target ? { kind: "row", id: target.id } : { kind: "page" });
    leaveFor(isDesktop ? (target?.id ?? null) : null);
  }

  function undo(open: (id: string) => void) {
    if (message?.kind !== "dismissed") return;
    const { previous, rows, count } = message;
    const dismissal = message.mark;
    const next: Mark = {
      ...dismissal,
      status: previous,
      several: previous === "new",
      at: new Date().toISOString(),
      restore: rows.length > 0 ? rows : undefined,
      undoOf: dismissal,
      changed: undefined,
      failed: undefined,
    };
    start(next);
    announce(
      t("messages.restored", {
        title: shortTitle(next.title),
        status: t(`statuses.${previous}`),
        count: count ?? 1,
      }),
    );
    const restored = rows[0]?.row;
    if (!restored) return;
    focus({ kind: "row", id: restored.id });
    if (isDesktop) open(restored.id);
  }

  return {
    mark,
    undo,
    withPending,
    /** Whether a mark of the offer is on its way. */
    isBusy: (id: string) => pending.some((one) => one.ids.includes(id)),
    pendingStatus: (id: string) => pending.findLast((one) => one.ids.includes(id))?.status,
    message: message?.viewKey === viewKey ? message : null,
    announcement,
  };
}
