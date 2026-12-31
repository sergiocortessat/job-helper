import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { use } from "react";
import { ResumesSection } from "@/features/resumes";

export async function generateMetadata({ params }: PageProps<"/[locale]/cvs">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "CvsPage" });

  return { title: t("tabTitle") };
}

export default function CvsPage({ params }: PageProps<"/[locale]/cvs">) {
  const { locale } = use(params);
  setRequestLocale(locale);

  return <ResumesSection />;
}
