import { AlertDialog } from "@base-ui/react/alert-dialog";
import { type ComponentProps, type ReactNode, useRef } from "react";

type Props = Omit<
  ComponentProps<typeof AlertDialog.Popup>,
  "title" | "className" | "initialFocus" | "children"
> & {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  /** The buttons. The focus starts on the first one, so it is the one that loses nothing. */
  children: ReactNode;
};

/** A question that has to be answered before going on. The Escape key closes it. */
export function Dialog({ open, onOpenChange, title, description, children, ...props }: Props) {
  const buttonsRef = useRef<HTMLDivElement>(null);
  // Base UI would focus the whole dialog after a touch, so the button is named here.
  const firstButton = () => buttonsRef.current?.querySelector("button") ?? true;

  return (
    <AlertDialog.Root open={open} onOpenChange={onOpenChange}>
      <AlertDialog.Portal>
        <AlertDialog.Backdrop className="fixed inset-0 z-40 bg-backdrop" />
        <AlertDialog.Popup
          initialFocus={firstButton}
          className="wrap-anywhere -translate-x-1/2 -translate-y-1/2 fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-md flex-col gap-2 overflow-y-auto rounded-surface border border-input bg-card p-6 text-card-foreground"
          {...props}
        >
          <AlertDialog.Title className="font-semibold text-form-heading">{title}</AlertDialog.Title>
          <AlertDialog.Description>{description}</AlertDialog.Description>
          <div ref={buttonsRef} className="mt-3 flex flex-wrap gap-3">
            {children}
          </div>
        </AlertDialog.Popup>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
