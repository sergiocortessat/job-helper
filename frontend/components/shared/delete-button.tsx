"use client";

import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import type { Asked } from "@/hooks/use-delete-saved";

type Props = {
  /** The texts of this kind of item. */
  texts: "ResumeDelete" | "ProfileDelete";
  /** The saved item in the form. */
  item: Asked;
  /** The form has changes that are not saved. */
  unsaved: boolean;
  disabled: boolean;
  /** The person confirmed. Receives what the item was when they were asked. */
  onConfirm: (asked: Asked) => void;
};

/** Below the form of a saved item: asks before deleting it. */
export function DeleteButton({ texts, item, unsaved, disabled, onConfirm }: Props) {
  const t = useTranslations("Delete");
  const kind = useTranslations(texts);
  const [open, setOpen] = useState(false);
  // Kept from the moment of the question: the form may take a later version behind the dialog.
  const [asked, setAsked] = useState<Asked>(item);
  const buttonRef = useRef<HTMLButtonElement>(null);

  function ask() {
    setAsked({ version: item.version, name: item.name });
    setOpen(true);
  }

  let description = t("text", { name: asked.name });
  if (unsaved) description = `${description} ${t("lost")}`;

  return (
    <>
      <Button
        ref={buttonRef}
        variant="secondary"
        className="mt-6"
        disabled={disabled}
        focusableWhenDisabled
        onClick={ask}
      >
        {kind("button")}
      </Button>
      <Dialog
        open={open}
        // The Escape key deletes nothing.
        onOpenChange={setOpen}
        title={kind("title")}
        description={description}
        finalFocus={buttonRef}
      >
        <Button variant="secondary" onClick={() => setOpen(false)}>
          {t("cancel")}
        </Button>
        <Button
          variant="danger"
          onClick={() => {
            setOpen(false);
            onConfirm(asked);
          }}
        >
          {kind("button")}
        </Button>
      </Dialog>
    </>
  );
}
