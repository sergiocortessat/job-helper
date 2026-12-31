"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { retry: () => void }) {
  const t = useTranslations("ErrorPage");

  return (
    <main className="flex flex-col items-start gap-4 p-4">
      <h1 className="font-semibold text-2xl">{t("title")}</h1>
      <Button onClick={() => retry()}>{t("retry")}</Button>
    </main>
  );
}
