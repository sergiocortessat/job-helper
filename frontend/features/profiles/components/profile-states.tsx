"use client";

import { useTranslations } from "next-intl";
import { ItemStates } from "@/components/shared/item-states";
import { LoadError } from "@/components/shared/load-error";
import type { LoadState } from "@/lib/load-state";

type Props = {
  state: LoadState | { kind: "notFound" };
  loadingText: string;
  onRetry: () => void;
};

/** What a page of profiles shows while it has nothing else: loading, an error or "not found". */
export function ProfileStates({ state, loadingText, onRetry }: Props) {
  const t = useTranslations("ProfilesPage");

  return (
    <ItemStates
      kind={state.kind}
      loadingText={loadingText}
      error={
        state.kind === "error" && (
          <LoadError
            title={t(`errors.${state.error}.title`)}
            text={t(`errors.${state.error}.text`)}
          />
        )
      }
      notFound={{ text: t("notFoundText"), backHref: "/profiles", backText: t("goToProfiles") }}
      retryText={t("tryAgain")}
      onRetry={onRetry}
    />
  );
}
