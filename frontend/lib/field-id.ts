/** The id of the box of a field, such as `field-roles-0-title`. It holds nothing that was typed. */
export function fieldId(path: string): string {
  return `field-${path.replaceAll(".", "-")}`;
}
