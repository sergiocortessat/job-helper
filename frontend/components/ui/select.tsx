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
      <div className="relative">
        <SelectPrimitive.Trigger
          ref={triggerRef}
          id={id}
          aria-invalid={Boolean(error) || undefined}
          className={cn(
            controlClasses,
            "flex cursor-default items-center justify-between gap-3 py-2 text-left",
          )}
        >
          <SelectPrimitive.Value
            placeholder={placeholder}
            className={cn(
              "wrap-anywhere min-w-0 data-placeholder:text-muted-foreground",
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
    <Field label={label} hint={hint} error={error}>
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
