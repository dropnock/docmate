// The fields a reviewer marks on a record (customer QC, the customer QC
// supervisor's review, the digitizing supervisor's outgoing inspection), read
// from the document type's JSON Schema and the record's indexed data. Mirrors
// backend/app/services/review_fields.py — both follow
// backend/tests/fixtures/review_fields_cases.json, so keep them in step.
//
// - A plain top-level property is one field, keyed by its name.
// - A top-level list of objects gives one field per part of each entry the
//   record has ("caveators/1/address" → "Caveators 2 › Address"); a part that
//   is itself a group (an address, a nested list) is one field. A list with
//   no entries is one field for the whole list.
// - A top-level object gives one field per part ("owner/name").
// - Any other list is one field.
// Key segments are escaped as in a JSON Pointer (~ → ~0, / → ~1). A field is
// critical when its top-level property or its own part is x-critical.

type Node = Record<string, unknown>;

export interface ReviewField {
  key: string;
  label: string;
  is_critical: boolean;
  empty: boolean;
}

function isNode(v: unknown): v is Node {
  return !!v && typeof v === "object" && !Array.isArray(v);
}

function defsOf(schema: Node): Node {
  return {
    ...(isNode(schema.definitions) ? schema.definitions : {}),
    ...(isNode(schema.$defs) ? schema.$defs : {}),
  };
}

function resolve(node: unknown, defs: Node): unknown {
  if (!isNode(node) || typeof node.$ref !== "string") return node;
  for (const prefix of ["#/definitions/", "#/$defs/"]) {
    if (node.$ref.startsWith(prefix)) {
      const target = defs[node.$ref.slice(prefix.length)];
      if (isNode(target)) {
        const { $ref: _ref, ...siblings } = node;
        return { ...target, ...siblings };
      }
    }
  }
  return node;
}

function props(node: unknown): Node {
  return isNode(node) && isNode(node.properties) ? node.properties : {};
}

function titleOf(node: unknown, key: string): string {
  if (isNode(node) && typeof node.title === "string" && node.title.trim()) return node.title;
  // Python's str.title(), as the backend uses: each run of letters capitalised.
  return key.replace(/_/g, " ").replace(/[A-Za-z]+/g, (w) => w[0].toUpperCase() + w.slice(1).toLowerCase());
}

function critical(node: unknown): boolean {
  return isNode(node) && !!node["x-critical"];
}

// Same as the backend's has_value (required_fields.py).
export function hasValue(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === "string") return value.trim() !== "";
  if (Array.isArray(value)) return value.some(hasValue);
  if (isNode(value)) return Object.values(value).some(hasValue);
  return true;
}

const escape = (seg: string | number) => String(seg).replace(/~/g, "~0").replace(/\//g, "~1");
const unescape = (seg: string) => seg.replace(/~1/g, "/").replace(/~0/g, "~");

export function makeKey(path: (string | number)[]): string {
  return path.map(escape).join("/");
}

function listItems(node: Node, defs: Node): Node | null {
  if (node.type !== "array") return null;
  const items = resolve(node.items, defs);
  return isNode(items) && Object.keys(props(items)).length ? items : null;
}

export function reviewFields(schema: unknown, data: unknown): ReviewField[] {
  if (!isNode(schema)) return [];
  const defs = defsOf(schema);
  const record = isNode(data) ? data : {};
  const out: ReviewField[] = [];
  const add = (path: (string | number)[], label: string, isCritical: boolean, value: unknown) =>
    out.push({ key: makeKey(path), label, is_critical: isCritical, empty: !hasValue(value) });

  for (const [key, raw] of Object.entries(props(schema))) {
    const resolved = resolve(raw, defs);
    const node = isNode(resolved) ? resolved : {};
    const title = titleOf(node, key);
    const crit = critical(node);
    const value = record[key];
    const items = listItems(node, defs);
    if (items) {
      const entries = Array.isArray(value) ? value : [];
      if (entries.length === 0) add([key], title, crit, value);
      entries.forEach((entry, i) => {
        const obj = isNode(entry) ? entry : {};
        for (const [part, praw] of Object.entries(props(items))) {
          const pnode = resolve(praw, defs);
          add([key, i, part], `${title} ${i + 1} › ${titleOf(pnode, part)}`, crit || critical(pnode), obj[part]);
        }
      });
    } else if (node.type === "object" && Object.keys(props(node)).length) {
      const obj = isNode(value) ? value : {};
      for (const [part, praw] of Object.entries(props(node))) {
        const pnode = resolve(praw, defs);
        add([key, part], `${title} › ${titleOf(pnode, part)}`, crit || critical(pnode), obj[part]);
      }
    } else {
      add([key], title, crit, value);
    }
  }
  return out;
}

/** Lists longer than this are reviewed as one table unless the schema says
 * otherwise. */
export const REVIEW_TABLE_MIN_ENTRIES = 11;

/** How a top-level list is reviewed, from its "x-review-table": true (always a
 * table), false (never: a control per entry part) or absent (a table once the
 * record has more than 10 entries). */
export function reviewAsTable(schema: unknown, listKey: string, entries: number): boolean {
  const node = isNode(schema) ? resolve(props(schema)[unescape(listKey)], defsOf(schema)) : null;
  const flag = isNode(node) ? node["x-review-table"] : undefined;
  if (typeof flag === "boolean") return flag;
  return entries >= REVIEW_TABLE_MIN_ENTRIES;
}

/** The schema of the value a review field key points at ("encumbrances/2/kind"
 * → the kind part of an encumbrance), $refs resolved; null when the schema
 * has no such field. Root definitions are kept so nested $refs still resolve. */
export function schemaAt(schema: unknown, key: string): Node | null {
  if (!isNode(schema)) return null;
  const defs = defsOf(schema);
  let node: unknown = schema;
  for (const raw of key.split("/")) {
    const seg = unescape(raw);
    const n = resolve(node, defs);
    if (!isNode(n)) return null;
    node = /^\d+$/.test(seg) && n.type === "array" ? n.items : props(n)[seg];
    if (node === undefined) return null;
  }
  const out = resolve(node, defs);
  return isNode(out) ? out : null;
}

// Label for a stored field key from the schema alone, so a mark keeps its
// label after the record's data changes (and for marks made before fields
// were split per list entry, e.g. a whole "caveators" list).
export function labelFor(schema: unknown, key: string): string {
  if (!isNode(schema)) return key;
  const defs = defsOf(schema);
  const segs = key.split("/").map(unescape);
  let node: unknown = schema;
  const labels: string[] = [];
  segs.forEach((seg, i) => {
    node = resolve(node, defs);
    if (segs.length === 3 && i === 1 && /^\d+$/.test(seg)) {
      labels[labels.length - 1] = `${labels[labels.length - 1]} ${Number(seg) + 1}`;
      node = isNode(node) ? node.items : undefined;
      return;
    }
    const child = resolve(props(node)[seg], defs);
    labels.push(titleOf(child, seg));
    node = child;
  });
  return labels.join(" › ") || key;
}

function parseKey(key: string): (string | number)[] {
  const segs: (string | number)[] = key.split("/").map(unescape);
  if (segs.length === 3 && /^\d+$/.test(String(segs[1]))) segs[1] = Number(segs[1]);
  return segs;
}

/** The value a review field key points at in the record's data. */
export function valueAt(data: unknown, key: string): unknown {
  let node: unknown = data;
  for (const seg of parseKey(key)) {
    if (typeof seg === "number") {
      if (!Array.isArray(node) || seg >= node.length) return undefined;
      node = node[seg];
    } else {
      if (!isNode(node)) return undefined;
      node = node[seg];
    }
  }
  return node;
}

/** Both empty, or equal (as JSON). */
export function sameValue(a: unknown, b: unknown): boolean {
  if (!hasValue(a) && !hasValue(b)) return true;
  return JSON.stringify(a) === JSON.stringify(b);
}

/** The review field keys whose value differs between two versions of a
 * record's data — what a QC reviewer has corrected. Mirrors the backend's
 * qc_edit_service.changed_fields: a whole-list key is left out when the
 * other version has entries under it. */
export function changedFieldKeys(schema: unknown, before: unknown, after: unknown): string[] {
  const keys: string[] = [];
  for (const f of [...reviewFields(schema, after), ...reviewFields(schema, before)]) {
    if (!keys.includes(f.key)) keys.push(f.key);
  }
  return keys
    .filter((k) => !keys.some((other) => other.startsWith(`${k}/`)))
    .filter((k) => !sameValue(valueAt(before, k), valueAt(after, k)));
}

/** A field value as short text, for "before → after" displays. */
/** A value for people to read in reports: text as it is (line breaks kept),
 * an object as "Part: value · Part: value", a list one entry per line
 * ("1. Type: Mortgage · Reference: MTG-1"). formatFieldValue's JSON is for a
 * single short cell; this is for values that may be long. */
export function formatValueReadable(value: unknown): string {
  if (!hasValue(value)) return "(empty)";
  const partName = (k: string) => {
    const words = k.replace(/[_-]+/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2").trim().toLowerCase();
    return words.charAt(0).toUpperCase() + words.slice(1);
  };
  const inline = (v: unknown): string => {
    if (!hasValue(v)) return "—";
    if (typeof v === "string") return v;
    if (typeof v === "number" || typeof v === "boolean") return String(v);
    if (Array.isArray(v)) return v.filter(hasValue).map(inline).join("; ");
    if (isNode(v)) {
      return Object.entries(v).filter(([, x]) => hasValue(x)).map(([k, x]) => `${partName(k)}: ${inline(x)}`).join(" · ");
    }
    return String(v);
  };
  if (Array.isArray(value)) {
    const items = value.filter(hasValue);
    return items.length === 1 ? inline(items[0]) : items.map((v, i) => `${i + 1}. ${inline(v)}`).join("\n");
  }
  return inline(value);
}

export function formatFieldValue(value: unknown): string {
  if (!hasValue(value)) return "(empty)";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}
