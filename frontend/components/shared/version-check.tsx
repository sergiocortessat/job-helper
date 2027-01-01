"use client";

import { useTranslations } from "next-intl";
import { type RefObject, useCallback, useEffect, useState } from "react";
import type { ItemCheck } from "@/hooks/use-saved-item";
import { RetryNotice } from "./retry-notice";

/** A check that answers sooner than this says nothing. */
const SHOW_CHECKING_AFTER_MS = 500;

type Props = {
  state: ItemCheck<unknown>["state"];
  onRetry: () => void;
  /** The form took a later version by itself. */
  updated: boolean;
  /** The heading of a notice that the check put on the page, which takes no focus. */
  noticeHeading?: string;
  /** Takes the focus when "Try again" goes away while it has it. */
  titleRef: RefObject<HTMLHeadingElement | null>;
};

/** What the check for changes of a saved item says, above its form. */
export function VersionCheck({ state, onRetry, updated, noticeHeading, titleRef }: Props) {
  const t = useTranslations("VersionCheck");
  const slow = useSlow(state === "checking", SHOW_CHECKING_AFTER_MS);

  // React calls this cleanup just before the button leaves the page.
  const buttonRef = useCallback(
    (button: HTMLButtonElement | null) => () => {
      if (button && document.activeElement === button) titleRef.current?.focus();
    },
    [titleRef],
  );

  return (
    <div className="relative">
      {/* In the room above the form, outside the flow, so nothing on the page moves. */}
      {slow && <p className="absolute -top-5.5 text-muted-foreground text-sm">{t("checking")}</p>}
      <RetryNotice
        failed={state === "failed" || state === "retrying"}
        text={t("failed")}
        retryText={t("tryAgain")}
        retrying={state === "retrying"}
        onRetry={onRetry}
        buttonRef={buttonRef}
        announcement={noticeHeading ?? (updated ? t("updated") : undefined)}
      />
    </div>
  );
}

/** True once `running` has been true for `delay` milliseconds, until it ends. */
function useSlow(running: boolean, delay: number): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => setSlow(true), delay);
    return () => {
      clearTimeout(timer);
      setSlow(false);
    };
  }, [running, delay]);

  return running && slow;
}
