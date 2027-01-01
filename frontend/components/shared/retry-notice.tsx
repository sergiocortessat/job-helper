import type { Ref } from "react";
import { Button } from "@/components/ui/button";

type Props = {
  /** Without it, only the announcement is on the page. */
  failed: boolean;
  text: string;
  retryText: string;
  retrying: boolean;
  onRetry: () => void;
  buttonRef?: Ref<HTMLButtonElement>;
  /** For screen readers only, while nothing failed. */
  announcement?: string;
};

/** Says that something could not be loaded, and offers to try again. The page stays usable. */
export function RetryNotice(props: Props) {
  const { failed, text, retryText, retrying, onRetry, buttonRef, announcement } = props;

  return (
    <div
      className={
        failed
          ? "mb-4 flex flex-col items-start gap-3 rounded-surface bg-card p-4 text-card-foreground lg:px-6"
          : undefined
      }
    >
      {/* Always on the page, so screen readers announce its text when it arrives. */}
      <p role="status">
        {failed ? text : announcement && <span className="sr-only">{announcement}</span>}
      </p>
      {failed && (
        <Button
          ref={buttonRef}
          variant="secondary"
          disabled={retrying}
          focusableWhenDisabled
          onClick={onRetry}
        >
          {retryText}
        </Button>
      )}
    </div>
  );
}
