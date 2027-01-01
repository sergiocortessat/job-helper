import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { use } from "react";
import { ResumeSection } from "@/features/resumes";

// A fixed title: nothing of the CV goes to the browser tab.
export async function generateMetadata({
  params,
}: PageProps<"/[locale]/cvs/[id]">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "ResumePage" });

  return { title: t("tabTitle") };
}

export default function ResumePage({ params }: PageProps<"/[locale]/cvs/[id]">) {
  const { locale, id } = use(params);
  setRequestLocale(locale);

  // Another id is another form.
  return <ResumeSection key={id} id={id} />;
}
