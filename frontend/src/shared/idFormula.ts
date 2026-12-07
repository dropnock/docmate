// The JSON ingest's identifier formula, read the way the backend reads it
// (cabinet_service.parse_id_expression / _identifier): one field, or fields
// and quoted text joined with "+" — volume + "_" + folio gives "1200_340".
// Used to preview a record's identifier before importing; the backend has
// the final say.

export type IdTerm = { kind: "field" | "text"; value: string };

export function parseIdFormula(expr: string): { terms: IdTerm[] } | { error: string } {
  const terms: IdTerm[] = [];
  const n = expr.length;
  let i = 0;
  const isSpace = (c: string) => /\s/.test(c);
  for (;;) {
    while (i < n && isSpace(expr[i])) i++;
    if (i >= n) return { error: terms.length ? 'a "+" has nothing after it' : "it is empty" };
    if (expr[i] === '"' || expr[i] === "'") {
      const end = expr.indexOf(expr[i], i + 1);
      if (end < 0) return { error: `the text starting ${expr.slice(i, i + 12)} has no closing quote` };
      terms.push({ kind: "text", value: expr.slice(i + 1, end) });
      i = end + 1;
    } else {
      const start = i;
      while (i < n && expr[i] !== "+" && expr[i] !== '"' && expr[i] !== "'") i++;
      const path = expr.slice(start, i).trim();
      if (!path) return { error: 'two "+" signs have nothing between them' };
      if (/\s/.test(path) || path.split(".").some((p) => !p)) {
        return { error: `"${path}" isn't a field name; join fields and text with "+"` };
      }
      terms.push({ kind: "field", value: path });
    }
    while (i < n && isSpace(expr[i])) i++;
    if (i >= n) break;
    if (expr[i] !== "+") return { error: `expected "+" before ${expr.slice(i, i + 12)}` };
    i++;
  }
  if (!terms.some((t) => t.kind === "field")) {
    return { error: "it has no field, so every record would get the same identifier" };
  }
  return { terms };
}

function fieldValue(item: unknown, path: string): string | null {
  let value: unknown = item;
  for (const part of path.split(".")) {
    if (typeof value !== "object" || value === null || Array.isArray(value) || !(part in value)) return null;
    value = (value as Record<string, unknown>)[part];
  }
  if (typeof value !== "string" && typeof value !== "number") return null;
  return String(value).trim() || null;
}

/** The record's identifier, or the formula's fields it lacks. */
export function evaluateIdFormula(item: unknown, terms: IdTerm[]): { id: string } | { missing: string[] } {
  const out: string[] = [];
  const missing: string[] = [];
  for (const t of terms) {
    if (t.kind === "text") out.push(t.value);
    else {
      const v = fieldValue(item, t.value);
      if (v === null) missing.push(t.value);
      else out.push(v);
    }
  }
  if (missing.length) return { missing };
  const id = out.join("").trim();
  return id ? { id } : { missing: [] };
}

/** Where the field being typed starts: after the last "+" outside quotes,
 * or null while inside quoted text (no field to suggest there). */
export function lastTermStart(expr: string): number | null {
  let quote: string | null = null;
  let start = 0;
  for (let i = 0; i < expr.length; i++) {
    const c = expr[i];
    if (quote) {
      if (c === quote) quote = null;
    } else if (c === '"' || c === "'") quote = c;
    else if (c === "+") start = i + 1;
  }
  if (quote) return null;
  const rest = expr.slice(start);
  if (/["']/.test(rest)) return null; // a quoted text is the current term
  return start;
}
