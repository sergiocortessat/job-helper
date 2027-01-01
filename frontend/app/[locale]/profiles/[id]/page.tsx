import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { use } from "react";
import { ProfileSection } from "@/features/profiles";

// A fixed title: nothing of the profile goes to the browser tab.
export async function generateMetadata({
  params,
}: PageProps<"/[locale]/profiles/[id]">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "ProfilesPage" });

  return { title: t("profileTabTitle") };
}

export default function ProfilePage({ params }: PageProps<"/[locale]/profiles/[id]">) {
  const { locale, id } = use(params);
  setRequestLocale(locale);

  // Another id is another form.
  return <ProfileSection key={id} id={id} />;
}
