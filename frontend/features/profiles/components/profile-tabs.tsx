"use client";

import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import { TabNav } from "@/components/ui/tab-nav";
import type { SearchProfileSummaryResponse } from "@/lib/api/generated/types.gen";
import { Link } from "@/lib/i18n/navigation";

type Props = {
  profiles: SearchProfileSummaryResponse[];
  /** The profile on screen. */
  currentId?: string;
  /** On the page of a new profile, which has its own tab instead of the button. */
  isNew?: boolean;
};

/** One tab for each profile, and the way to a new one, in the header. */
export function ProfileTabs({ profiles, currentId, isNew }: Props) {
  const t = useTranslations("ProfilesPage");
  const tabs = profiles.map(({ id, name }) => ({
    href: `/profiles/${id}`,
    label: name,
    current: id === currentId,
  }));
  if (isNew) tabs.push({ href: "/profiles/new", label: t("newProfile"), current: true });

  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      {tabs.length > 0 && <TabNav label={t("tabsLabel")} tabs={tabs} />}
      {!isNew && (
        <Link href="/profiles/new" className={buttonVariants({ variant: "header-secondary" })}>
          <Plus aria-hidden="true" className="size-5" />
          {t("newProfile")}
        </Link>
      )}
    </div>
  );
}
