// The look of a box that holds chosen values, shared by the tag input and the multiple choice.

/** The box draws the keyboard outline of the input inside it. */
export const boxClasses =
  "flex min-h-11 w-full min-w-0 cursor-text flex-wrap items-center gap-1.5 rounded-control border border-input bg-card px-1.5 py-1.25 text-card-foreground has-[input:focus-visible]:outline-3 has-[input:focus-visible]:outline-foreground has-[input:focus-visible]:outline-offset-3";

export const boxInputClasses =
  "min-h-8 min-w-32 flex-1 bg-transparent px-2.5 text-base placeholder:text-muted-foreground focus-visible:outline-none";

export const chipClasses =
  "wrap-anywhere flex min-h-8 min-w-0 max-w-full cursor-default items-center gap-1 rounded-chip bg-muted py-1 pr-1 pl-2.5";

export const chipRemoveClasses =
  "grid size-6 shrink-0 place-items-center rounded-chip hover:bg-accent disabled:opacity-50 data-disabled:opacity-50";
