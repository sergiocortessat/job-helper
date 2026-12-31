import { useTranslations } from "next-intl";
import type { ResumesView } from "../hooks/use-resumes";

/** The text of each state. It goes inside the live region, so screen readers announce it. */
export function ResumesStatus({ view }: { view: ResumesView }) {
  const t = useTranslations("CvsPage");

  switch (view.kind) {
    case "loading":
    case "retrying":
      return (
        <div className="flex flex-col gap-3 py-4">
          <p className="text-muted-foreground">{t("loading")}</p>
          <div aria-hidden="true" className="h-4 w-2/3 rounded-chip bg-muted" />
          <div aria-hidden="true" className="h-4 w-1/2 rounded-chip bg-muted" />
        </div>
      );
    case "empty":
      return (
        <div className="flex flex-col gap-2 py-4">
          <h2 className="font-semibold text-form-heading">{t("emptyTitle")}</h2>
          <p className="text-muted-foreground">{t("emptyText")}</p>
        </div>
      );
    case "error":
      return (
        <div className="flex flex-col gap-2 py-4">
          <h2 className="font-semibold text-destructive text-form-heading">
            {t(`errors.${view.error}.title`)}
          </h2>
          <p className="text-muted-foreground">{t(`errors.${view.error}.text`)}</p>
        </div>
      );
    case "ready":
      // The list is on screen; a screen reader only needs to hear how many there are.
      return <p className="sr-only">{t("title", { count: view.resumes.length })}</p>;
  }
}
