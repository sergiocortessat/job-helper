import { useTranslations } from "next-intl";
import { LoadError } from "@/components/shared/load-error";
import type { ApiErrorKind } from "@/lib/api/errors";

/** Why a page could not load its CVs. */
export function CvsLoadError({ error }: { error: ApiErrorKind }) {
  const t = useTranslations("CvsPage.errors");
  return <LoadError title={t(`${error}.title`)} text={t(`${error}.text`)} />;
}
