"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Link } from "@/lib/i18n/navigation";
import type { DeleteProblem, SaveProblem } from "@/lib/save-problem";
import { ErrorNotice } from "./error-notice";

type Props = {
  /** The texts of this kind of item. */
  texts: "ResumeDelete" | "ProfileDelete";
  problem: Extract<SaveProblem, { kind: "deletion" }>;
  /** The saved version is being loaded. */
  loading: boolean;
  onLoadSaved: () => void;
};

/** Above the form after the API did not delete its item. It takes the focus. */
export function DeleteNotice({ texts, problem, loading, onLoadSaved }: Props) {
  const t = useTranslations("Delete");
  const kind = useTranslations(texts);
  const { reason } = problem;

  let heading: string;
  let text: string;
  switch (reason.kind) {
    case "changed":
    case "gone":
      heading = kind(`${reason.kind}.heading`);
      text = kind(`${reason.kind}.text`);
      break;
    case "noAnswer":
    case "unknown":
      heading = t(`${reason.kind}Heading`);
      text = kind(`${reason.kind}Text`);
      break;
    case "databaseDown":
      heading = t("databaseDown.heading");
      text = t("databaseDown.text");
      break;
    case "inUse":
      heading = t("inUse.heading");
      text = inUseText(reason);
      break;
  }

  function inUseText({ profiles }: Extract<DeleteProblem, { kind: "inUse" }>) {
    if (!profiles) return t("inUse.namesFailed");
    if (profiles.length === 0) return t("inUse.noneNow");
    return t("inUse.text", { count: profiles.length });
  }

  return (
    // Each refusal gives a new `problem`.
    <ErrorNotice focusKey={problem} heading={heading} text={text}>
      {reason.kind === "changed" && (
        <Button variant="secondary" disabled={loading} focusableWhenDisabled onClick={onLoadSaved}>
          {t("load")}
        </Button>
      )}
      {reason.kind === "inUse" && reason.profiles && reason.profiles.length > 0 && (
        <ul className="flex flex-wrap gap-x-5 gap-y-1">
          {reason.profiles.map(({ id, name }) => (
            <li key={id}>
              <Link href={`/profiles/${id}`} className="inline-flex min-h-6 items-center underline">
                {name}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </ErrorNotice>
  );
}
