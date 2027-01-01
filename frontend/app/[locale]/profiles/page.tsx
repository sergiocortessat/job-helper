import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { use } from "react";
import { ProfilesSection } from "@/features/profiles";

export async function generateMetadata({
  params,
}: PageProps<"/[locale]/profiles">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "ProfilesPage" });

  return { title: t("tabTitle") };
}

export default function ProfilesPage({ params }: PageProps<"/[locale]/profiles">) {
  const { locale } = use(params);
  setRequestLocale(locale);

  return <ProfilesSection />;
}
