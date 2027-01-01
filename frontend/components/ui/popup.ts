// The look of a list that opens under a box, shared by the select and the multiple choice.

/** Above the save bar and the bottom menu of the phone. */
export const positionerClasses = "z-30";

export const popupClasses =
  "flex max-h-(--available-height) w-(--anchor-width) flex-col rounded-control border border-input bg-card p-1.5 text-card-foreground";

export const listClasses = "max-h-80 min-h-0 overflow-y-auto empty:hidden";

export const itemClasses =
  "wrap-anywhere flex min-h-11 cursor-default select-none items-center justify-between gap-3 rounded-chip px-3 data-highlighted:bg-accent data-selected:font-semibold";

/** Stays in the page, so screen readers announce its text when nothing matches. */
export const noResultsClasses = "px-3 py-2 text-muted-foreground empty:p-0";
