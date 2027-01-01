"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";
import { buttonVariants } from "@/components/ui/button";
import { TabNav } from "@/components/ui/tab-nav";
import type { SearchProfileSummaryResponse } from "@/lib/api/generated/types.gen";
import { Link } from "@/lib/i18n/navigation";
import { askForItem } from "@/lib/saved-item";
import { profileQuery } from "../hooks/use-profile";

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
  const queryClient = useQueryClient();
  const tabs: ComponentProps<typeof TabNav>["tabs"][number][] = profiles.map(({ id, name }) => ({
    href: `/profiles/${id}`,
    label: name,
    current: id === currentId,
    onOpen: id === currentId ? undefined : () => askForItem(queryClient, profileQuery(id)),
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
