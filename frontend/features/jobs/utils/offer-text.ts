/** A part of the text of an offer. */
export type TextBlock =
  { kind: "paragraph"; text: string; heading: boolean } | { kind: "list"; items: string[] };

const ITEM = "- ";
const HEADING_LENGTH = 80;

/** Each line is a paragraph, and the lines that start with "- " together are a list. */
export function textBlocks(text: string): TextBlock[] {
  const blocks: TextBlock[] = [];
  /** For each block, whether blank lines, or an end of the text, are on both sides of it. */
  const alone: boolean[] = [];
  const lines = text.split("\n").map((line) => line.trim());

  for (const [index, line] of lines.entries()) {
    if (!line) continue;
    const last = blocks.at(-1);
    if (!line.startsWith(ITEM)) {
      blocks.push({ kind: "paragraph", text: line, heading: false });
      alone.push(!lines[index - 1] && !lines[index + 1]);
    } else if (last?.kind === "list") {
      last.items.push(line.slice(ITEM.length));
    } else {
      blocks.push({ kind: "list", items: [line.slice(ITEM.length)] });
      alone.push(false);
    }
  }

  return blocks.map((block, index) => {
    if (block.kind !== "paragraph" || !looksLikeHeading(block.text)) return block;
    const next = blocks[index + 1]?.kind;
    const betweenParagraphs = blocks[index - 1]?.kind === "paragraph" && next === "paragraph";
    const heading =
      next === "list" || (betweenParagraphs && alone[index] && block.text.endsWith(":"));
    return { ...block, heading };
  });
}

/** Short, one sentence and without a final full stop. */
function looksLikeHeading(line: string): boolean {
  return line.length <= HEADING_LENGTH && !line.endsWith(".") && !/[.!?]\s+\S/.test(line);
}
