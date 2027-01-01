import { type ChangeEvent, type ComponentProps, useRef } from "react";
import { Button } from "./button";

type Props = Omit<ComponentProps<typeof Button>, "onClick"> & {
  /** The kinds of file to offer, such as ".md". */
  accept?: string;
  onFile: (file: File) => void;
};

/** A button that asks for one file. */
export function FileButton({ accept, onFile, ...props }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    // Cleared, so choosing the same file again is also a change.
    event.target.value = "";
    if (file) {
      onFile(file);
    }
  }

  return (
    <>
      <Button {...props} onClick={() => inputRef.current?.click()} />
      <input ref={inputRef} type="file" accept={accept} className="hidden" onChange={chooseFile} />
    </>
  );
}
