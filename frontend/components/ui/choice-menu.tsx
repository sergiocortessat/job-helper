import { Menu } from "@base-ui/react/menu";
import { Check, type LucideIcon } from "lucide-react";
import { Button } from "./button";

type Option<Value extends string> = { value: Value; label: string; Icon: LucideIcon };

type Props<Value extends string> = {
  /** The accessible name of the button, which shows only an icon. */
  label: string;
  value: Value;
  onChange: (value: Value) => void;
  options: readonly Option<Value>[];
};

/** An icon button for the header, with a menu where one option is chosen. */
export function ChoiceMenu<Value extends string>({
  label,
  value,
  onChange,
  options,
}: Props<Value>) {
  const chosen = options.find((option) => option.value === value);

  return (
    <Menu.Root>
      <Menu.Trigger aria-label={label} render={<Button variant="header-icon" />}>
        {chosen && <chosen.Icon aria-hidden="true" className="size-5" />}
      </Menu.Trigger>
      <Menu.Portal>
        {/* Above the bottom menu of the phone. */}
        <Menu.Positioner side="bottom" align="end" sideOffset={8} className="z-30">
          {/* The padding leaves room for the focus outline of a row. */}
          <Menu.Popup className="w-44 rounded-control border border-input bg-card p-1.5 text-card-foreground">
            <Menu.RadioGroup value={value} onValueChange={onChange}>
              {options.map((option) => (
                <Menu.RadioItem
                  key={option.value}
                  value={option.value}
                  closeOnClick
                  className="flex min-h-11 cursor-default select-none items-center gap-3 rounded-chip px-3 data-checked:bg-accent data-highlighted:bg-accent data-checked:font-semibold"
                >
                  <option.Icon aria-hidden="true" className="size-5" />
                  {option.label}
                  <Menu.RadioItemIndicator className="ml-auto">
                    <Check aria-hidden="true" className="size-5" />
                  </Menu.RadioItemIndicator>
                </Menu.RadioItem>
              ))}
            </Menu.RadioGroup>
          </Menu.Popup>
        </Menu.Positioner>
      </Menu.Portal>
    </Menu.Root>
  );
}
