import { Field as FieldPrimitive } from "@base-ui/react/field";
import { X } from "lucide-react";
import { type ClipboardEvent, type KeyboardEvent, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { addValues, splitValues } from "@/lib/tag-values";
import { cn } from "@/lib/utils";
import { Field } from "./field";
import { boxClasses, boxInputClasses, chipClasses, chipRemoveClasses } from "./value-box";

/** The values of the box, and what is typed and not added yet. */
type Box = { values: string[]; draft: string };

type Props = {
  label: string;
  hint?: string;
  error?: string;
  id?: string;
  value: Box;
  onChange: (value: Box) => void;
  placeholder: string;
  /** False where a comma is part of a value, and only line breaks separate. */
  commaSeparates?: boolean;
  /** The name of the button that removes a value. */
  removeLabel: (value: string) => string;
  /** What the box says after each change. */
  messages: {
    added: (value: string) => string;
    removed: (value: string) => string;
    repeated: (value: string) => string;
  };
  readOnly?: boolean;
};

/** A box of free values: each one typed becomes a chip. */
export function TagInput(props: Props) {
  const { label, hint, error, id, value, onChange, readOnly } = props;
  const { commaSeparates = true, messages } = props;
  const boxRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [said, setSaid] = useState({ text: "", visible: false });

  /** Adds `texts` to the values and leaves `draft` in the input. */
  function add(texts: string[], draft = "") {
    const { values, added, repeated } = addValues(value.values, texts);
    const said = [
      added.length > 0 && messages.added(added.join(", ")),
      repeated.length > 0 && messages.repeated(repeated.join(", ")),
    ].filter(Boolean);
    // A value that was already there is also said on screen: nothing else shows it.
    setSaid({ text: said.join(" "), visible: repeated.length > 0 });
    onChange({ values, draft });
  }

  function remove(index: number) {
    setSaid({ text: messages.removed(value.values[index]), visible: false });
    onChange({ ...value, values: value.values.filter((_, i) => i !== index) });
  }

  function removeByButton(index: number) {
    // The chips have to be drawn again before looking for the next one.
    flushSync(() => remove(index));
    const buttons = boxRef.current?.querySelectorAll("button") ?? [];
    (buttons[index] ?? buttons[buttons.length - 1] ?? inputRef.current)?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    // While an input method is composing, its keys are not ours. 229 is what Safari sends.
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
    if (event.key === "Enter") {
      // Never sends the form.
      event.preventDefault();
      if (!readOnly && value.draft) add(splitValues(value.draft, commaSeparates));
    } else if (event.key === "Backspace" && !readOnly && !value.draft && value.values.length > 0) {
      event.preventDefault();
      remove(value.values.length - 1);
    }
  }

  function onType(text: string, composing: boolean) {
    const parts = splitValues(text, commaSeparates);
    if (composing || parts.length === 1) {
      setSaid({ text: "", visible: false });
      onChange({ ...value, draft: text });
      return;
    }
    const rest = parts.pop() ?? "";
    add(parts, rest.trimStart());
  }

  // Taken here because an input drops the line breaks of what is pasted.
  function onPaste(event: ClipboardEvent<HTMLInputElement>) {
    const pasted = event.clipboardData.getData("text");
    if (readOnly || splitValues(pasted, commaSeparates).length === 1) return;
    event.preventDefault();
    const { selectionStart, selectionEnd } = event.currentTarget;
    const before = value.draft.slice(0, selectionStart ?? value.draft.length);
    const after = value.draft.slice(selectionEnd ?? value.draft.length);
    add(splitValues(`${before}${pasted}${after}`, commaSeparates));
  }

  return (
    <Field label={label} hint={hint} error={error}>
      {/* A press on the empty room of the box goes to the input. */}
      {/* biome-ignore lint/a11y/noStaticElementInteractions: the keyboard reaches the input itself */}
      <div
        ref={boxRef}
        className={cn(boxClasses, error && "border-2 border-destructive")}
        onMouseDown={(event) => {
          if (event.target !== event.currentTarget) return;
          event.preventDefault();
          inputRef.current?.focus();
        }}
      >
        {value.values.map((item, index) => (
          <span key={item} className={chipClasses}>
            <span className="min-w-0">{item}</span>
            <button
              type="button"
              aria-label={props.removeLabel(item)}
              disabled={readOnly}
              className={chipRemoveClasses}
              onClick={() => removeByButton(index)}
            >
              <X aria-hidden="true" className="size-4" />
            </button>
          </span>
        ))}
        <FieldPrimitive.Control
          id={id}
          value={value.draft}
          render={
            <input
              ref={inputRef}
              autoComplete="off"
              aria-invalid={Boolean(error) || undefined}
              readOnly={readOnly}
              placeholder={props.placeholder}
              className={boxInputClasses}
              onKeyDown={onKeyDown}
              onPaste={onPaste}
              onChange={(event) =>
                onType(event.target.value, (event.nativeEvent as InputEvent).isComposing)
              }
              // Leaving the box adds what was typed. Its own remove buttons are still the box.
              onBlur={(event) => {
                if (readOnly || !value.draft) return;
                if (boxRef.current?.contains(event.relatedTarget)) return;
                add(splitValues(value.draft, commaSeparates));
              }}
            />
          }
        />
      </div>
      {/* Always on the page, so screen readers announce its text when it arrives. */}
      <div role="status" className={said.visible ? "text-muted-foreground text-sm" : "sr-only"}>
        {said.text}
      </div>
    </Field>
  );
}
