// The rule of docs/DESIGN.md: buttons, fields and dialogs are drawn only in components/ui/,
// and the rest of the web app places them without changing their look.
//
// It reads one file at a time, so it does not see: a safe object that is changed after it is
// written, `createElement("button")`, `contentEditable`, a spread on a plain element,
// classes put together from pieces, styles in a .css file, or utilities such as `divide-y`
// that style the children.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, posix, relative } from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";

const root = join(import.meta.dirname, "../..");
const FOLDERS = ["app", "features", "components/layout", "components/shared", "providers"];
const OWN_ELEMENTS = ["button", "input", "textarea", "select", "dialog"];

// Classes that say where something goes, not how it looks.
const PLACEMENT =
  /^(lg:)?(-?m[trblxyse]?-(\d+(\.5)?|auto|px)|w-full|self-(auto|start|end|center|stretch|baseline)|flex-1|col-span-(\d+|full)|order-(\d+|first|last|none)|hidden|block)$/;

// A class that styles other elements: `*:`, `**:`, or `[&...]:` with `_`, `>`, `+` or `~`.
const REACHES = /(^|:)\*\*?:|\[[^\]]*&[^\]]*[_>+~]/;
// The one kind that is allowed: a line and some room between the items of a list.
const SEPARATES = /^\[&>\*\+\*\]:(border-t|pt-\d+)$/;

const CONTROL_ROLES = ["button", "textbox", "dialog", "alertdialog"];

type Report = (problem: string) => void;
type Element = ts.JsxOpeningElement | ts.JsxSelfClosingElement;

function sourceFiles(folder: string): string[] {
  if (!existsSync(join(root, folder))) return [];
  return readdirSync(join(root, folder), { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile() && /\.tsx?$/.test(entry.name))
    .map((entry) => relative(root, join(entry.parentPath, entry.name)));
}

function nodesOf(node: ts.Node): ts.Node[] {
  const found = [node];
  ts.forEachChild(node, (child) => {
    found.push(...nodesOf(child));
  });
  return found;
}

function isUiModule(file: string, from: string): boolean {
  const path = from.startsWith(".") ? posix.join(posix.dirname(file), from) : from;
  return /^(@\/)?components\/ui\//.test(path);
}

/** The names that a file imports from components/ui/, each with its name over there. */
function uiImports(file: string, nodes: ts.Node[]): Map<string, string> {
  const names = new Map<string, string>();
  for (const node of nodes) {
    if (!ts.isImportDeclaration(node) || !ts.isStringLiteral(node.moduleSpecifier)) continue;
    if (!isUiModule(file, node.moduleSpecifier.text)) continue;
    const clause = node.importClause;
    if (clause?.name) names.set(clause.name.text, "default");
    const bindings = clause?.namedBindings;
    if (bindings && ts.isNamespaceImport(bindings)) names.set(bindings.name.text, "*");
    if (bindings && ts.isNamedImports(bindings)) {
      for (const element of bindings.elements) {
        names.set(element.name.text, (element.propertyName ?? element.name).text);
      }
    }
  }
  return names;
}

function isCallTo(node: ts.Node, name: string): node is ts.CallExpression {
  return ts.isCallExpression(node) && node.expression.getText() === name;
}

/** True for classes written out in the file, all of them only about placement. */
function onlyPlaces(value: ts.Node | undefined): boolean {
  if (!value) return false;
  if (ts.isJsxExpression(value)) return onlyPlaces(value.expression);
  if (ts.isStringLiteralLike(value)) {
    return value.text
      .split(/\s+/)
      .filter(Boolean)
      .every((name) => PLACEMENT.test(name));
  }
  return isCallTo(value, "cn") && value.arguments.every(onlyPlaces);
}

/** Base UI is for components/ui/, and those are reached only by a plain import. */
function checkModule(file: string, node: ts.Node, report: Report) {
  if (!ts.isStringLiteral(node)) return;
  if (node.text.startsWith("@base-ui/react")) report("imports Base UI");
  if (isUiModule(file, node.text) && !ts.isImportDeclaration(node.parent)) {
    report("passes on a shared component");
  }
}

/** True for a name written as a JSX tag, also as the `ui` of `<ui.Button>`. */
function isTag(node: ts.Node): boolean {
  const parent = node.parent;
  if (ts.isPropertyAccessExpression(parent) && parent.expression === node) return isTag(parent);
  if (ts.isJsxClosingElement(parent)) return true;
  return (
    (ts.isJsxOpeningElement(parent) || ts.isJsxSelfClosingElement(parent)) &&
    parent.tagName === node
  );
}

/**
 * A shared component is only written as a tag, and buttonVariants is only called. Under another
 * name, such as `const B = Button`, the other rules would not see it.
 */
function checkUse(node: ts.Node, imported: Map<string, string>, report: Report) {
  if (!ts.isIdentifier(node) || !imported.has(node.text)) return;
  const parent = node.parent;
  // The import itself, a type such as `typeof Dialog`, and a property with the same name.
  if (ts.isImportSpecifier(parent) || ts.isImportClause(parent)) return;
  if (ts.isNamespaceImport(parent) || ts.isTypeQueryNode(parent)) return;
  if (
    (ts.isPropertyAccessExpression(parent) ||
      ts.isPropertyAssignment(parent) ||
      ts.isPropertySignature(parent) ||
      ts.isJsxAttribute(parent)) &&
    parent.name === node
  ) {
    return;
  }
  const allowed =
    imported.get(node.text) === "buttonVariants"
      ? ts.isCallExpression(parent) && parent.expression === node
      : isTag(node);
  if (!allowed) report(`uses ${node.text} under another name`);
}

/** True for an object written out in the file, with no `className` or `style`. */
function isPlainObject(value: ts.Node): boolean {
  return (
    ts.isObjectLiteralExpression(value) &&
    value.properties.every(
      (property) =>
        (ts.isPropertyAssignment(property) || ts.isShorthandPropertyAssignment(property)) &&
        !ts.isComputedPropertyName(property.name) &&
        !["className", "style", "render"].includes(property.name.getText().replace(/["']/g, "")),
    )
  );
}

/**
 * True when what a spread carries can be read in the file and has no look: an object written
 * there, or the only declaration of that name, holding one.
 */
function isSafeSpread(value: ts.Expression, nodes: ts.Node[]): boolean {
  if (!ts.isIdentifier(value)) return isPlainObject(value);
  const declarations = nodes.filter(
    (node) =>
      (ts.isVariableDeclaration(node) || ts.isParameter(node) || ts.isBindingElement(node)) &&
      node.name.getText() === value.text,
  ) as ts.VariableDeclaration[];
  const [only, ...others] = declarations;
  return others.length === 0 && Boolean(only?.initializer && isPlainObject(only.initializer));
}

/** A shared component, and an element styled as a button, are only placed. */
function checkLook(
  element: Element,
  shared: boolean,
  isVariants: (node: ts.Node) => boolean,
  nodes: ts.Node[],
  report: Report,
) {
  const tag = element.tagName.getText();
  const properties = element.attributes.properties;
  const styledAsButton = properties.some((property) => nodesOf(property).some(isVariants));
  if (!shared && !styledAsButton) return;

  for (const property of properties) {
    if (ts.isJsxSpreadAttribute(property)) {
      if (!isSafeSpread(property.expression, nodes)) report(`may change <${tag}> with a spread`);
      continue;
    }
    const name = property.name.getText();
    if (name === "style") report(`gives <${tag}> a style`);
    // Base UI would draw that element in place of ours.
    if (name === "render" && shared) report(`replaces what <${tag}> draws`);
    if (name === "className" && shared && !onlyPlaces(property.initializer)) {
      report(`changes the look of <${tag}>`);
    }
  }
}

/** buttonVariants() is used as it is, or inside cn() next to classes that place it. */
function checkVariantsCall(
  call: ts.CallExpression,
  isVariants: (node: ts.Node) => boolean,
  report: Report,
) {
  const allowedArgument = (argument: ts.Expression) =>
    ts.isObjectLiteralExpression(argument) &&
    argument.properties.every(
      (property) =>
        ts.isPropertyAssignment(property) &&
        (property.name.getText() === "variant" || onlyPlaces(property.initializer)),
    );
  const parent = call.parent;
  const inCn =
    isCallTo(parent, "cn") &&
    parent.arguments.every((argument) => isVariants(argument) || onlyPlaces(argument));

  if (!call.arguments.every(allowedArgument) || !(ts.isJsxExpression(parent) || inCn)) {
    report("changes the look of buttonVariants");
  }
}

/** No classes that reach inside another element, wherever they are written. */
function checkClasses(node: ts.Node, report: Report) {
  if (!ts.isStringLiteralLike(node) && !ts.isTemplateLiteralToken(node)) return;
  for (const name of node.text.split(/\s+/)) {
    if (REACHES.test(name) && !SEPARATES.test(name)) report(`reaches inside with ${name}`);
  }
}

/** Another element does not say that it is a button, a box to write in or a dialog. */
function checkRole(node: ts.Node, report: Report) {
  if (!ts.isJsxAttribute(node) || node.name.getText() !== "role") return;
  for (const part of nodesOf(node)) {
    if (ts.isStringLiteralLike(part) && CONTROL_ROLES.includes(part.text)) {
      report(`gives an element role="${part.text}"`);
    }
  }
}

/** What a file does against the rule, as a list of texts. Empty when it follows it. */
function problems(file: string, text: string): string[] {
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const nodes = nodesOf(source);
  const imported = uiImports(file, nodes);
  const variantNames = [...imported.keys()].filter(
    (name) => imported.get(name) === "buttonVariants",
  );
  const isVariants = (node: ts.Node) => variantNames.some((name) => isCallTo(node, name));
  const found: string[] = [];
  const report = (problem: string) => found.push(`${file}: ${problem}`);

  for (const node of nodes) {
    checkModule(file, node, report);
    checkUse(node, imported, report);
    checkClasses(node, report);
    checkRole(node, report);
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      const tag = node.tagName.getText();
      if (OWN_ELEMENTS.includes(tag)) report(`draws its own <${tag}>`);
      checkLook(node, imported.has(tag.split(".")[0]), isVariants, nodes, report);
    }
    if (ts.isCallExpression(node) && isVariants(node)) {
      checkVariantsCall(node, isVariants, report);
    }
  }
  return found;
}

const IMPORTS = 'import { Button, buttonVariants } from "@/components/ui/button";\n';

describe("shared components", () => {
  it("are the only buttons, fields and dialogs of the web app", () => {
    const files = FOLDERS.flatMap(sourceFiles);

    expect(files.length).toBeGreaterThan(0);
    expect(files.flatMap((file) => problems(file, readFileSync(join(root, file), "utf8")))).toEqual(
      [],
    );
  });

  it.each([
    '<Button variant="secondary" className="mt-4 w-full lg:ml-auto lg:hidden" />',
    '<Button className={cn("mb-4", "flex-1")} />',
    "<Link className={buttonVariants()} />",
    '<Link className={buttonVariants({ variant: "header", className: "mt-2" })} />',
    '<Link className={cn(buttonVariants(), "self-start")} />',
    '<div className="bg-card p-4" style={{ width: 1 }} />',
    '<Button {...{ variant: "danger", "aria-label": "x" }} />',
    '<div className="[&:hover]:underline" />',
    '<div className="[&>*+*]:border-t [&>*+*]:pt-5" />',
    '<div role="status" />',
    "<div {...props} />",
  ])("may be placed: %s", (element) => {
    const text = `${IMPORTS}export const sample = ${element};`;

    expect(problems("features/a/sample.tsx", text)).toEqual([]);
  });

  it.each([
    "<button />",
    '<input type="file" />',
    "<textarea />",
    "<select />",
    "<dialog />",
    '<Button className="px-8" />',
    '<Button className="mt-4 bg-card" />',
    '<Button className="lg:text-sm" />',
    "<Button className={styles} />",
    '<Button className={cn("mt-4", extra)} />',
    "<Button style={{ height: 60 }} />",
    '<Link className={buttonVariants({ className: "h-20" })} />',
    "<Link className={buttonVariants(options)} />",
    '<Link className={cn(buttonVariants(), "rounded-full")} />',
    // biome-ignore lint/suspicious/noTemplateCurlyInString: the sample is source code.
    "<Link className={`${buttonVariants()} p-0`} />",
    "<Link className={buttonVariants()} style={{ padding: 0 }} />",
    '<Button render={<a className="h-20" />} />',
    // Spreads.
    '<Button {...{ className: "h-20" }} />',
    "<Button {...{ style }} />",
    "<Button {...props} />",
    "<Button {...register()} />",
    "<Button {...{ ...props }} />",
    "<Link className={buttonVariants()} {...props} />",
    // Other names.
    "Button; const B = Button; export const other = <B />",
    'Button; const B = big ? Button : Other; export const other = <B className="h-20" />',
    'createElement(Button, { className: "h-20" })',
    "<Card as={Button} />",
    "buttonVariants; const look = buttonVariants",
    // Classes that reach inside.
    '<div className="[&_button]:h-20" />',
    '<div className="lg:[&>input]:p-0" />',
    '<div className="*:h-20" />',
    '<div className={cn("**:text-sm")} />',
    '<div className="[&>*+*]:h-20" />',
    // Roles.
    '<div role="button" />',
    '<div role="textbox" />',
    '<div role={modal ? "dialog" : undefined} />',
  ])("fails on %s", (element) => {
    const text = `${IMPORTS}export const sample = ${element};`;

    expect(problems("features/a/sample.tsx", text)).not.toEqual([]);
  });

  it.each([
    'import { Dialog } from "@base-ui/react/dialog";',
    'export { Field } from "@base-ui/react/field";',
    'export { Button } from "@/components/ui/button";',
    'import { Button } from "@/components/ui/button";\nexport { Button as Big };',
    'const lazy = import("@/components/ui/button");',
    'import { Button as Other } from "../../ui/button";\nexport const a = <Other className="p-0" />;',
  ])("fails on %s", (text) => {
    expect(problems("components/layout/a/sample.tsx", text)).not.toEqual([]);
  });
});
