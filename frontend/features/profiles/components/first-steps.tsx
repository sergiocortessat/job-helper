"use client";

import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/lib/i18n/navigation";

/** What to do while there is no profile: save a CV first, or create the first profile. */
export function FirstSteps({ hasCv }: { hasCv: boolean }) {
  const t = useTranslations("ProfilesPage");
  const step = hasCv ? "noProfile" : "noCv";

  return (
    <div className="flex flex-col items-start gap-4 rounded-surface bg-card px-4 py-6 text-card-foreground lg:px-6">
      <div>
        <h2 className="font-semibold text-form-heading">{t(`${step}.heading`)}</h2>
        <p className="text-muted-foreground">{t(`${step}.text`)}</p>
      </div>
      <Link href={hasCv ? "/profiles/new" : "/cvs/import"} className={buttonVariants()}>
        {hasCv ? t("newProfile") : t("noCv.importCv")}
      </Link>
    </div>
  );
}
