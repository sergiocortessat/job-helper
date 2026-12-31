"use client";

import { useTranslations } from "next-intl";
import { PageFrame } from "@/components/layout/page-frame";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { retry: () => void }) {
  const t = useTranslations("ErrorPage");

  return (
    <PageFrame title={t("title")}>
      <Button onClick={() => retry()}>{t("retry")}</Button>
    </PageFrame>
  );
}
