// Accept a single unambiguous number with an explicit kg unit. A bare number
// cannot safely be treated as kilograms; g and lb require manual confirmation.
export function parseScale(text: string, confirmedKg = false): string | null {
  const normalized = text.trim().replace(/\s+/g, " ");
  const match = normalized.match(confirmedKg
    ? /^(\d{1,2}(?:\.\d{1,3})?)\s*(?:kg)?$/i
    : /^(\d{1,2}(?:\.\d{1,3})?)\s*kg$/i);
  if (!match) return null;
  const weight = Number(match[1]);
  return Number.isFinite(weight) && weight > 0 && weight <= 50
    ? weight.toFixed(3)
    : null;
}
