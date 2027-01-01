import { Checkbox } from "@base-ui/react/checkbox";
import { CheckboxGroup } from "@base-ui/react/checkbox-group";
import { Field as FieldPrimitive } from "@base-ui/react/field";
import { Fieldset } from "@base-ui/react/fieldset";
import { Check } from "lucide-react";
import { FieldMessages } from "./field";

type Option = { value: string; label: string };

type Props = {
  label: string;
  hint?: string;
  error?: string;
  /** On the group, which takes the focus from an error link. */
  id?: string;
  options: readonly Option[];
  values: string[];
  /** Receives the chosen values in the order of the options. */
  onValuesChange: (values: string[]) => void;
  readOnly?: boolean;
};

/** A named group of choices, each one a box that can be ticked. */
export function ChoiceGroup(props: Props) {
  const { label, hint, error, id, options, values, onValuesChange, readOnly } = props;

  return (
    <FieldPrimitive.Root invalid={Boolean(error)} className="wrap-anywhere flex flex-col gap-1.5">
      <Fieldset.Root
        id={id}
        tabIndex={-1}
        className="flex min-w-0 flex-col gap-1.5 rounded-control"
        render={
          <CheckboxGroup
            value={values}
            onValueChange={(next) =>
              onValuesChange(
                options.map((option) => option.value).filter((value) => next.includes(value)),
              )
            }
          />
        }
      >
        <Fieldset.Legend className="font-medium">{label}</Fieldset.Legend>
        <div className="flex flex-wrap gap-2">
          {options.map((option) => (
            <FieldPrimitive.Item key={option.value}>
              <FieldPrimitive.Label className="flex min-h-11 cursor-default select-none items-center gap-2 rounded-control border border-input bg-card px-3.5 font-medium text-card-foreground has-focus-visible:outline-3 has-focus-visible:outline-foreground has-focus-visible:outline-offset-3 has-data-checked:border-primary has-data-checked:bg-primary has-data-checked:text-primary-foreground">
                <Checkbox.Root
                  value={option.value}
                  readOnly={readOnly}
                  className="grid size-4.5 shrink-0 place-items-center rounded-sm border-[1.5px] border-input focus-visible:outline-none data-checked:border-primary-foreground"
                >
                  <Checkbox.Indicator>
                    <Check aria-hidden="true" className="size-3.5" />
                  </Checkbox.Indicator>
                </Checkbox.Root>
                {option.label}
              </FieldPrimitive.Label>
            </FieldPrimitive.Item>
          ))}
        </div>
      </Fieldset.Root>
      <FieldMessages hint={hint} error={error} />
    </FieldPrimitive.Root>
  );
}
