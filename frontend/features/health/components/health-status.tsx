import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import type { HealthStatus } from "../hooks/use-health";

type Props = {
  status: HealthStatus;
  isFetching: boolean;
  onCheckAgain: () => void;
};

export function HealthStatusPanel({ status, isFetching, onCheckAgain }: Props) {
  const t = useTranslations("Health");

  return (
    <section aria-labelledby="health-title" className="flex flex-col items-start gap-3">
      <h2 id="health-title" className="font-semibold text-lg">
        {t("title")}
      </h2>
      {/* Always on the page, so screen readers announce each change of its text. */}
      <p role="status">{t(status)}</p>
      {/* Stays on the page while it checks, so the keyboard focus is not lost. */}
      <Button
        size="lg"
        className="data-disabled:opacity-50"
        disabled={isFetching}
        focusableWhenDisabled
        onClick={onCheckAgain}
      >
        {t("checkAgain")}
      </Button>
    </section>
  );
}
