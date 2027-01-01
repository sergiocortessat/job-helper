import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { use } from "react";
import { ResumeImportSection } from "@/features/resumes";

export async function generateMetadata({
  params,
}: PageProps<"/[locale]/cvs/import">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "ImportPage" });

  return { title: t("tabTitle") };
}

export default function ImportPage({ params }: PageProps<"/[locale]/cvs/import">) {
  const { locale } = use(params);
  setRequestLocale(locale);

  return <ResumeImportSection />;
}
