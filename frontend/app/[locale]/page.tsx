import { useTranslations } from "next-intl";
import { setRequestLocale } from "next-intl/server";
import { use } from "react";
import { HealthSection } from "@/features/health";

export default function HomePage({ params }: PageProps<"/[locale]">) {
  const { locale } = use(params);
  setRequestLocale(locale);
  const t = useTranslations("HomePage");

  return (
    <main className="flex flex-col gap-6 p-4">
      <h1 className="font-semibold text-2xl">{t("title")}</h1>
      <HealthSection />
    </main>
  );
}
