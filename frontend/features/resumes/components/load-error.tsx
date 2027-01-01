import { useTranslations } from "next-intl";
import type { ApiErrorKind } from "@/lib/api/errors";

/** Why a page could not load its CVs. */
export function LoadError({ error }: { error: ApiErrorKind }) {
  const t = useTranslations("CvsPage.errors");

  return (
    <div className="flex flex-col gap-2 py-4">
      <h2 className="font-semibold text-destructive text-form-heading">{t(`${error}.title`)}</h2>
      <p className="text-muted-foreground">{t(`${error}.text`)}</p>
    </div>
  );
}
