import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense, use } from "react";
import { JobsSection } from "@/features/jobs";

export async function generateMetadata({ params }: PageProps<"/[locale]/jobs">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "JobsPage" });

  // Fixed: the tab of the browser never holds data of the person.
  return { title: t("tabTitle") };
}

export default function JobsPage({ params }: PageProps<"/[locale]/jobs">) {
  const { locale } = use(params);
  setRequestLocale(locale);

  // The section reads the query of the address, which is not known when the page is built.
  return (
    <Suspense>
      <JobsSection />
    </Suspense>
  );
}
