type Salary = {
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
};

/** A line never breaks inside what it returns. */
const inOnePiece = (text: string) => text.replaceAll(" ", "\u00a0");

/** The amounts, such as "CA$50,000 – CA$65,000" or "from €40,000". `null` without one. */
export function salaryAmounts(salary: Salary, locale: string) {
  const { salary_min: min, salary_max: max, salary_currency: currency } = salary;
  const format = new Intl.NumberFormat(locale, {
    ...(currency ? { style: "currency", currency } : {}),
    maximumFractionDigits: 2,
    minimumFractionDigits: 0,
  });
  if (min !== null && max !== null) {
    const amount =
      min === max ? format.format(min) : `${format.format(min)} – ${format.format(max)}`;
    return { kind: "exact" as const, amount: inOnePiece(amount) };
  }
  if (min !== null) return { kind: "from" as const, amount: inOnePiece(format.format(min)) };
  if (max !== null) return { kind: "upTo" as const, amount: inOnePiece(format.format(max)) };
  return null;
}
