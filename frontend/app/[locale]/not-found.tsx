import { useTranslations } from "next-intl";
import { PageFrame } from "@/components/layout/page-frame";
import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/lib/i18n/navigation";

export default function NotFoundPage() {
  const t = useTranslations("NotFoundPage");

  return (
    <PageFrame title={t("title")}>
      <Link href="/" className={buttonVariants()}>
        {t("home")}
      </Link>
    </PageFrame>
  );
}
