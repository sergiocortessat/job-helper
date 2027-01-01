import { Combobox } from "@base-ui/react/combobox";
import { X } from "lucide-react";
import { useLocale } from "next-intl";
import { useRef } from "react";
import { matchNames } from "@/lib/match-names";
import { cn } from "@/lib/utils";
import { Field } from "./field";
import {
  itemClasses,
  listClasses,
  noResultsClasses,
  popupClasses,
  positionerClasses,
} from "./popup";
import { boxClasses, boxInputClasses, chipClasses, chipRemoveClasses } from "./value-box";

type Option = { value: string; label: string };

type Props = {
  label: string;
  hint?: string;
  error?: string;
  id?: string;
  values: string[];
  onValuesChange: (values: string[]) => void;
  /** What is typed and not chosen. It stays until the caller changes it. */
  text: string;
  onTextChange: (text: string) => void;
  options: readonly Option[];
  placeholder: string;
  /** The name of the button that removes a chosen option. */
  removeLabel: (name: string) => string;
  noResults: string;
  readOnly?: boolean;
  /** When the focus leaves the input. */
  onBlur?: () => void;
};

/** Several options chosen from a list, found by typing. Each one chosen is a chip in the box. */
export function MultiCombobox(props: Props) {
  const { label, hint, error, id, values, text, options, readOnly } = props;
  const boxRef = useRef<HTMLDivElement>(null);
  const labels = new Map(options.map((option) => [option.value, option.label]));
  const nameOf = (value: string) => labels.get(value) ?? value;
  const locale = useLocale();
  // A chosen option is not offered again.
  const offered = options.filter((option) => !values.includes(option.value));
  // Filtered here, and not by Base UI, so the names that start with the text come first.
  const matching = matchNames(offered, text, locale).map((option) => option.value);

  return (
    <Field label={label} hint={hint} error={error}>
      <Combobox.Root
        multiple
        autoHighlight
        readOnly={readOnly}
        items={offered.map((option) => option.value)}
        filteredItems={matching}
        itemToStringLabel={nameOf}
        value={values}
        onValueChange={(next, details) => {
          // Base UI empties the whole box on Escape with the list closed.
          if (details.reason === "escape-key") details.cancel();
          else props.onValuesChange(next);
        }}
        inputValue={text}
        onInputValueChange={(next, details) => {
          // Base UI clears the text when the list closes. Only choosing an option may do that.
          const automatic = details.reason === "input-clear" && !details.isItemPress;
          if (automatic || details.reason === "escape-key") details.cancel();
          else props.onTextChange(next);
        }}
      >
        <Combobox.Chips
          ref={boxRef}
          className={cn(boxClasses, error && "border-2 border-destructive")}
        >
          {values.map((value) => (
            <Combobox.Chip key={value} className={chipClasses}>
              <span className="min-w-0">{nameOf(value)}</span>
              <Combobox.ChipRemove
                aria-label={props.removeLabel(nameOf(value))}
                className={chipRemoveClasses}
              >
                <X aria-hidden="true" className="size-4" />
              </Combobox.ChipRemove>
            </Combobox.Chip>
          ))}
          <Combobox.Input
            id={id}
            autoComplete="off"
            aria-invalid={Boolean(error) || undefined}
            placeholder={props.placeholder}
            onBlur={props.onBlur}
            // Enter chooses from the list and never sends the form.
            onKeyDown={(event) => {
              if (event.key === "Enter") event.preventDefault();
            }}
            className={boxInputClasses}
          />
        </Combobox.Chips>
        <Combobox.Portal>
          <Combobox.Positioner anchor={boxRef} sideOffset={8} className={positionerClasses}>
            <Combobox.Popup className={popupClasses}>
              <Combobox.Empty className={noResultsClasses}>{props.noResults}</Combobox.Empty>
              <Combobox.List className={listClasses}>
                {(value: string) => (
                  <Combobox.Item key={value} value={value} className={itemClasses}>
                    {nameOf(value)}
                  </Combobox.Item>
                )}
              </Combobox.List>
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>
    </Field>
  );
}
