import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { use } from "react";
import { NewProfileSection } from "@/features/profiles";

export async function generateMetadata({
  params,
}: PageProps<"/[locale]/profiles/new">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "ProfilesPage" });

  return { title: t("newTabTitle") };
}

export default function NewProfilePage({ params }: PageProps<"/[locale]/profiles/new">) {
  const { locale } = use(params);
  setRequestLocale(locale);

  return <NewProfileSection />;
}
