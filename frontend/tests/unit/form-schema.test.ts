import { describe, expect, it } from "vitest";
import { formSchema } from "@/features/resumes/utils/form-schema";
import { emptyFormValues } from "@/features/resumes/utils/to-form-values";

// As in another language: in English each label is the same word as the name it stands for.
const spanishLabels = {
  title: "Título",
  email: "Correo",
  phone: "Teléfono",
  linkedin: "LinkedIn",
  portfolio: "Portafolio",
  github: "GitHub",
  location: "Ubicación",
};

/** The problems of a form with one added contact detail. */
function problemsOf(name: string) {
  const values = emptyFormValues();
  values.contact.push({ name, value: "x", added: true });
  const result = formSchema(spanishLabels).safeParse(values);
  return result.success ? [] : result.error.issues.map(({ path, message }) => ({ path, message }));
}

describe("the name of an added contact detail", () => {
  it.each(["Correo", " correo ", "EMAIL"])("cannot repeat a known detail: %s", (name) => {
    expect(problemsOf(name)).toEqual([{ path: ["contact", 7, "name"], message: "repeatedName" }]);
  });

  it("can be any other name", () => {
    expect(problemsOf("Telegram")).toEqual([]);
  });
});
