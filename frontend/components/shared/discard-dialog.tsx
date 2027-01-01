import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";

type Props = {
  open: boolean;
  title: string;
  /** What will be lost. */
  text: string;
  onKeep: () => void;
  onDiscard: () => void;
  /** Where the focus goes when it closes. Without it, back to where it was. */
  finalFocus?: ComponentProps<typeof Dialog>["finalFocus"];
};

/** Asks before the changes to a form are lost. */
export function DiscardDialog({ open, title, text, onKeep, onDiscard, finalFocus }: Props) {
  const t = useTranslations("DiscardDialog");

  return (
    <Dialog
      open={open}
      // The Escape key keeps editing.
      onOpenChange={(next) => !next && onKeep()}
      title={title}
      description={text}
      finalFocus={finalFocus}
    >
      <Button variant="secondary" onClick={onKeep}>
        {t("keep")}
      </Button>
      <Button variant="danger" onClick={onDiscard}>
        {t("discard")}
      </Button>
    </Dialog>
  );
}
