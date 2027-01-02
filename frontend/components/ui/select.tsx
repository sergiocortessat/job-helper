import { Select as SelectPrimitive } from "@base-ui/react/select";
import { Check, ChevronDown, X } from "lucide-react";
import { useLocale } from "next-intl";
import { useRef, useState } from "react";
import { matchNames } from "@/lib/match-names";
import { cn } from "@/lib/utils";
import { Field } from "./field";
import { controlClasses } from "./input";
import {
  itemClasses,
  listClasses,
  noResultsClasses,
  popupClasses,
  positionerClasses,
} from "./popup";
import { chipRemoveClasses } from "./value-box";

type Option = { value: string; label: string };

type Props = {
  label: string;
  hint?: string;
  error?: string;
  id?: string;
  /** An empty text when nothing is chosen. */
  value: string;
  onValueChange: (value: string) => void;
  options: readonly Option[];
  placeholder: string;
  readOnly?: boolean;
  /**
   * "header": the label is only read aloud, the border is the header's and a long name is cut
   * with an ellipsis. "inline": on desktop the label is beside the box.
   */
  variant?: "header" | "inline";
  /** For a filter: nothing chosen is a value too, such as "All", and is drawn like one. */
  placeholderIsValue?: boolean;
  /** With it, the chosen value has a button to remove it, and this gives the button's name. */
  removeLabel?: (name: string) => string;
} & (
  | { searchable?: false }
  /** With a box to type in, that finds an option by any part of its name. */
  | { searchable: true; noResults: string }
);

/** One option chosen from a list. */
export function Select(props: Props) {
  const { label, hint, error, id, value, onValueChange, options, placeholder, readOnly } = props;

  const inHeader = props.variant === "header";

  const locale = useLocale();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const chosen = options.find((option) => option.value === value);
  const removable = Boolean(props.removeLabel && value && !readOnly);
  // Filtered here, and not by Base UI, so the names that start with the text come first.
  const [query, setQuery] = useState("");
  const shown = props.searchable ? matchNames(options, query, locale) : options;

  const items = shown.map((option) => (
    <SelectPrimitive.Item key={option.value} value={option.value} className={itemClasses}>
      <SelectPrimitive.ItemText>{option.label}</SelectPrimitive.ItemText>
      <SelectPrimitive.ItemIndicator>
        <Check aria-hidden="true" className="size-5" />
      </SelectPrimitive.ItemIndicator>
    </SelectPrimitive.Item>
  ));

  const select = (
    <SelectPrimitive.Root
      items={options}
      value={value || null}
      onValueChange={(next) => onValueChange(next ?? "")}
      readOnly={readOnly}
    >
      <div className={cn("relative", props.variant === "inline" && "lg:w-60")}>
        <SelectPrimitive.Trigger
          ref={triggerRef}
          id={id}
          aria-invalid={Boolean(error) || undefined}
          className={cn(
            controlClasses,
            "flex cursor-default items-center justify-between gap-3 py-2 text-left",
            inHeader && "border-header-border",
          )}
        >
          <SelectPrimitive.Value
            placeholder={placeholder}
            className={cn(
              "min-w-0",
              !props.placeholderIsValue && "data-placeholder:text-muted-foreground",
              inHeader ? "truncate" : "wrap-anywhere",
              // Leaves room for the remove button, which is on top of the box.
              removable && "mr-11",
            )}
          />
          <ChevronDown aria-hidden="true" className="size-5 shrink-0" />
        </SelectPrimitive.Trigger>
        {removable && (
          <button
            type="button"
            aria-label={props.removeLabel?.(chosen?.label ?? value)}
            className={cn(chipRemoveClasses, "absolute top-1/2 right-10 size-11 -translate-y-1/2")}
            onClick={() => {
              // First, because the button goes away with the value.
              triggerRef.current?.focus();
              onValueChange("");
            }}
          >
            <X aria-hidden="true" className="size-4" />
          </button>
        )}
      </div>
      <SelectPrimitive.Portal>
        <SelectPrimitive.Positioner
          side="bottom"
          sideOffset={8}
          alignItemWithTrigger={false}
          className={positionerClasses}
        >
          <SelectPrimitive.Popup className={popupClasses}>
            {props.searchable && (
              <>
                <SelectPrimitive.Input
                  aria-label={label}
                  autoComplete="off"
                  className={cn(controlClasses, "mb-1.5 shrink-0")}
                />
                <SelectPrimitive.Empty className={noResultsClasses}>
                  {props.noResults}
                </SelectPrimitive.Empty>
              </>
            )}
            <SelectPrimitive.List className={listClasses}>{items}</SelectPrimitive.List>
          </SelectPrimitive.Popup>
        </SelectPrimitive.Positioner>
      </SelectPrimitive.Portal>
    </SelectPrimitive.Root>
  );

  return (
    <Field
      label={label}
      hideLabel={inHeader}
      hint={hint}
      error={error}
      className={cn(props.variant === "inline" && "lg:flex-row lg:items-center lg:gap-3")}
    >
      {props.searchable ? (
        <SelectPrimitive.FilterProvider
          autoHighlight
          filter={null}
          value={query}
          onValueChange={setQuery}
        >
          {select}
        </SelectPrimitive.FilterProvider>
      ) : (
        select
      )}
    </Field>
  );
}
