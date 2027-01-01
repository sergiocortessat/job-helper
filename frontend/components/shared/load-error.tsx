/** Why a page could not load what it shows. */
export function LoadError({ title, text }: { title: string; text: string }) {
  return (
    <div className="flex flex-col gap-2 py-4">
      <h2 className="font-semibold text-destructive text-form-heading">{title}</h2>
      <p className="text-muted-foreground">{text}</p>
    </div>
  );
}
