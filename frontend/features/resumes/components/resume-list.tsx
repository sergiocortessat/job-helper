import { useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import type { ResumeSummaryResponse } from "@/lib/api/generated/types.gen";
import { Link } from "@/lib/i18n/navigation";
import { askForItem } from "@/lib/saved-item";
import { resumeQuery } from "../hooks/use-resume";

export function ResumeList({ resumes }: { resumes: ResumeSummaryResponse[] }) {
  const t = useTranslations("CvsPage");
  const format = useFormatter();
  const queryClient = useQueryClient();
  // The list is only drawn in the browser, so this is the time zone of the person.
  const { timeZone } = Intl.DateTimeFormat().resolvedOptions();

  function updatedText(updatedAt: string) {
    const date = new Date(updatedAt);
    // One part at a time, so the text in locales/ decides their order.
    return t("updated", {
      day: format.dateTime(date, { day: "numeric", timeZone }),
      month: format.dateTime(date, { month: "long", timeZone }),
      year: format.dateTime(date, { year: "numeric", timeZone }),
    });
  }

  return (
    <ul className="divide-y">
      {resumes.map((resume) => (
        <li key={resume.id}>
          <Link
            href={`/cvs/${resume.id}`}
            onNavigate={() => askForItem(queryClient, resumeQuery(resume.id))}
            className="-mx-3 flex flex-col gap-1 rounded-row px-3 py-4 hover:bg-accent lg:flex-row lg:items-baseline lg:justify-between lg:gap-4"
          >
            <span className="wrap-anywhere min-w-0 font-semibold">{resume.name}</span>
            <span className="shrink-0 text-muted-foreground text-sm">
              {updatedText(resume.updated_at)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
