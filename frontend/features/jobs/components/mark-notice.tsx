"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ActionNotice } from "@/components/ui/notice";
import type { Mark, PlacedRow } from "../utils/marks";
import { shortTitle } from "../utils/short-title";
import { firstClick, onlyFirstKey } from "./status-actions";

/** What the page says after a mark, until the next one or until the list changes. */
export type MarkMessage =
  | {
      kind: "dismissed";
      mark: Mark;
      /** The status it had, and the rows as they were: for "Undo". */
      previous: Mark["status"];
      rows: PlacedRow[];
      /** For a group. */
      count?: number;
      inCities?: boolean;
    }
  | { kind: "movedToSaved"; mark: Mark; count: number }
  | { kind: "failed"; mark: Mark };

/** The words of a message, also for the announcement. */
export function useMessageText() {
  const t = useTranslations("JobsPage");

  return (message: MarkMessage): string => {
    const title = shortTitle(message.mark.title);
    if (message.kind === "failed") return t("messages.failed", { title });
    if (message.kind === "movedToSaved") {
      return t("messages.movedToSaved", { title, count: message.count });
    }
    if (!message.count) return t("messages.dismissed", { title });
    const key = message.inCities ? "messages.dismissedCities" : "messages.dismissedPlaces";
    return t(key, { title, count: message.count });
  };
}

type Props = {
  message: MarkMessage;
  onUndo: () => void;
  /** Above the offer, and not above the list. */
  overOffer: boolean;
};

export function MarkNotice({ message, onUndo, overOffer }: Props) {
  const t = useTranslations("JobsPage");
  const textOf = useMessageText();

  return (
    <div data-notice-area className="contents">
      <ActionNotice
        tone={message.kind === "failed" ? "error" : undefined}
        belowTabs={overOffer}
        action={
          message.kind === "dismissed" && (
            <Button
              variant="secondary"
              data-undo
              onClick={firstClick(onUndo)}
              onKeyDown={onlyFirstKey}
            >
              {t("messages.undo")}
            </Button>
          )
        }
      >
        {textOf(message)}
      </ActionNotice>
    </div>
  );
}
