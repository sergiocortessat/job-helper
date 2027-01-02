import { setRequestLocale } from "next-intl/server";
import { use } from "react";
import { redirect } from "@/lib/i18n/navigation";

export default function HomePage({ params }: PageProps<"/[locale]">) {
  const { locale } = use(params);
  setRequestLocale(locale);
  redirect({ href: "/jobs", locale });
}
