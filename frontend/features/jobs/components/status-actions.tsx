"use client";

import { useTranslations } from "next-intl";
import type { KeyboardEvent, MouseEvent } from "react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { QUICK_STATUSES, STATUSES } from "../constants/views";
import type { Status } from "../types/offers";

// One press is one mark. The buttons change with the mark, and could be another offer's by the
// time of a second one.

/** The click handler that does nothing with the second click of a double click. */
export const firstClick = (press: () => void) => (event: MouseEvent) => {
  if (event.detail <= 1) press();
};

/** A key that is held down presses once. */
export function onlyFirstKey(event: KeyboardEvent) {
  if (event.repeat) event.preventDefault();
}

type Props = {
  status: Status;
  /** While a mark of this offer is on its way. */
  busy: boolean;
  onMark: (status: Status) => void;
};

type ButtonsProps = Props & {
  /** For the ads of a group, which "Not for me" dismisses together. */
  groupSize?: number;
  /** In the bar of the phone, where they share its width. */
  shared?: boolean;
};

/** The usual next steps of a status. */
export function StatusButtons({ status, busy, onMark, groupSize, shared }: ButtonsProps) {
  const t = useTranslations("JobsPage");

  function label(next: Status) {
    if (next === "dismissed" && groupSize) return t("actions.dismissedAll", { count: groupSize });
    return t(`actions.${next}`);
  }

  return QUICK_STATUSES[status].map((next, position) => (
    // A box of its own, so that the bar can give each button the same width.
    <div key={next} className="flex">
      <Button
        variant={position === 0 ? "primary" : "secondary"}
        wrap={shared}
        disabled={busy}
        focusableWhenDisabled
        onClick={firstClick(() => onMark(next))}
        onKeyDown={onlyFirstKey}
      >
        {label(next)}
      </Button>
    </div>
  ));
}

/** "Status", with every one of them. A new offer has no list. */
export function StatusList({ status, busy, onMark }: Props) {
  const t = useTranslations("JobsPage");
  if (status === "new") return null;

  return (
    <Select
      variant="inline"
      label={t("filters.status")}
      value={status}
      readOnly={busy}
      onValueChange={(value) => {
        const next = STATUSES.find((code) => code === value);
        if (next && next !== status) onMark(next);
      }}
      options={STATUSES.map((code) => ({ value: code, label: t(`statuses.${code}`) }))}
      placeholder={t("filters.status")}
    />
  );
}
