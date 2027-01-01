"use client";

import { useTranslations } from "next-intl";
import type { useDiscardQuestion } from "@/hooks/use-discard-question";
import type { useLeaveGuard } from "@/hooks/use-leave-guard";
import { DiscardDialog } from "./discard-dialog";

type Props = {
  question: ReturnType<typeof useDiscardQuestion>;
  leaving: ReturnType<typeof useLeaveGuard>;
  /** A save has been sent and has no answer yet. */
  sending: boolean;
  /** What will be lost. */
  text: string;
  /** What to say instead when leaving while a save is running. */
  savingText: string;
  onDiscard: () => void;
};

/** The two questions of a form: after "Discard", and when leaving the page. */
export function UnsavedDialogs(props: Props) {
  const { question, leaving, sending, text, savingText, onDiscard } = props;
  const t = useTranslations("DiscardDialog");

  return (
    <>
      <DiscardDialog
        open={question.asking && !leaving.asking}
        title={t("discardTitle")}
        text={text}
        onKeep={question.keep}
        onDiscard={onDiscard}
        finalFocus={question.focusOnClose}
      />
      <DiscardDialog
        open={leaving.asking}
        title={t("leaveTitle")}
        text={sending ? savingText : text}
        onKeep={leaving.stay}
        onDiscard={leaving.leave}
        // Back to where it was, unless the page is being left.
        finalFocus={() => !leaving.hasLeft()}
      />
    </>
  );
}
