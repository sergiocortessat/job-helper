"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import type { LoadState } from "@/lib/load-state";

type Props = { kind: LoadState["kind"] | "ready"; onRetry: () => void };

/** Says that the tabs are missing because the list of profiles could not be loaded. */
export function ListNotice({ kind, onRetry }: Props) {
  const t = useTranslations("ProfilesPage");
  const failed = kind === "error" || kind === "retrying";

  return (
    <div
      className={
        failed
          ? "mb-4 flex flex-col items-start gap-3 rounded-surface bg-card p-4 text-card-foreground lg:px-6"
          : undefined
      }
    >
      {/* Always on the page, so screen readers announce its text when it arrives. */}
      <p role="status">{failed && t("listFailed")}</p>
      {failed && (
        <Button
          variant="secondary"
          disabled={kind === "retrying"}
          focusableWhenDisabled
          onClick={onRetry}
        >
          {t("tryAgain")}
        </Button>
      )}
    </div>
  );
}
