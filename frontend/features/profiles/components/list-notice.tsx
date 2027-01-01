"use client";

import { useTranslations } from "next-intl";
import { RetryNotice } from "@/components/shared/retry-notice";
import type { LoadState } from "@/lib/load-state";

type Props = { kind: LoadState["kind"] | "ready"; onRetry: () => void };

/** Says that the tabs are missing because the list of profiles could not be loaded. */
export function ListNotice({ kind, onRetry }: Props) {
  const t = useTranslations("ProfilesPage");

  return (
    <RetryNotice
      failed={kind === "error" || kind === "retrying"}
      text={t("listFailed")}
      retryText={t("tryAgain")}
      retrying={kind === "retrying"}
      onRetry={onRetry}
    />
  );
}
