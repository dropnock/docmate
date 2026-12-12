// Identifier ("x-critical") fields of a document type's JSON Schema, for the
// schema editor's picker and the JSON ingest's identifier suggestions.
//
// The picker goes as deep as review fields do (reviewFields.ts): a top-level
// property, a part of a top-level object (md › titleName), or a part of each
// entry of a top-level list of objects (instruments › instrumentNo). A field
// is critical when its own node or its top-level property is x-critical.
// Parts behind a $ref aren't listed: flagging a shared definition would mark
// it everywhere it's used.

type Node = Record<string, unknown>;

const isNode = (v: unknown): v is Node => typeof v === "object" && v !== null && !Array.isArray(v);

const props = (node: unknown): Record<string, unknown> =>
  isNode(node) && isNode(node.properties) ? (node.properties as Record<string, unknown>) : {};

const title = (node: unknown, key: string) =>
  isNode(node) && typeof node.title === "string" && node.title.trim() ? node.title : key;

/** The inline parts a top-level property offers: an object's own properties,
 * or the properties of a list's object entries. */
function parts(node: unknown): Record<string, unknown> {
  if (!isNode(node) || node.$ref) return {};
  if (node.type === "array") {
    const items = node.items;
    return isNode(items) && !items.$ref ? props(items) : {};
  }
  return props(node);
}

export interface IdentifierTreeNode {
  key: string; // JSON-encoded path, e.g. '["md","titleName"]'
  title: string;
  children?: IdentifierTreeNode[];
}

const pathKey = (path: string[]) => JSON.stringify(path);

export function identifierTree(schema: unknown): IdentifierTreeNode[] {
  return Object.entries(props(schema)).map(([k, node]) => {
    const children = Object.entries(parts(node)).map(([p, pnode]) => ({
      key: pathKey([k, p]),
      title: title(pnode, p),
    }));
    return { key: pathKey([k]), title: title(node, k), ...(children.length ? { children } : {}) };
  });
}

function nodeAt(schema: unknown, path: string[]): Node | null {
  const top = props(schema)[path[0]];
  const node = path.length === 1 ? top : parts(top)[path[1]];
  return isNode(node) ? node : null;
}

function allKeys(schema: unknown): string[] {
  return identifierTree(schema).flatMap((n) => [n.key, ...(n.children ?? []).map((c) => c.key)]);
}

export function criticalKeys(schema: unknown): string[] {
  return allKeys(schema).filter((k) => nodeAt(schema, JSON.parse(k))?.["x-critical"]);
}

/** A copy of the schema with x-critical set on exactly the given keys' nodes.
 * Only the flags change; key order (and so the form's field order) is kept. */
export function withCriticalKeys<T>(schema: T, keys: string[]): T {
  const next = JSON.parse(JSON.stringify(schema)) as T;
  const wanted = new Set(keys);
  for (const k of allKeys(next)) {
    const node = nodeAt(next, JSON.parse(k));
    if (!node) continue;
    if (wanted.has(k)) node["x-critical"] = true;
    else delete node["x-critical"];
  }
  return next;
}

/** Dotted paths (md.titleName) to every plain value reachable through
 * objects alone — the fields a JSON ingest can take its identifier from. */
export function scalarPaths(schema: unknown): { path: string; critical: boolean }[] {
  const out: { path: string; critical: boolean }[] = [];
  const walk = (node: unknown, prefix: string[], critical: boolean) => {
    for (const [k, child] of Object.entries(props(node))) {
      if (!isNode(child)) continue;
      const crit = critical || !!child["x-critical"];
      const types = Array.isArray(child.type) ? child.type : [child.type];
      if (types.includes("object") || (!child.type && isNode(child.properties))) walk(child, [...prefix, k], crit);
      else if (types.some((t) => t === "string" || t === "integer" || t === "number")) {
        out.push({ path: [...prefix, k].join("."), critical: crit });
      }
    }
  };
  walk(schema, [], false);
  return out;
}

/** How a list is reviewed in QC and the outgoing inspection ("x-review-table"
 * on the list; see reviewFields.reviewAsTable). */
export type ReviewTableMode = "auto" | "table" | "entries";

/** The top-level lists of objects in a schema, with their review mode. */
export function reviewTableLists(schema: unknown): { key: string; title: string; mode: ReviewTableMode }[] {
  return Object.entries(props(schema))
    .filter(([, node]) => isNode(node) && node.type === "array" && Object.keys(parts(node)).length > 0)
    .map(([key, node]) => {
      const flag = (node as Node)["x-review-table"];
      return { key, title: title(node, key), mode: flag === true ? "table" : flag === false ? "entries" : "auto" };
    });
}

/** A copy of the schema with one list's "x-review-table" set for the mode
 * (removed for "auto"). Key order is kept. */
export function withReviewTable<T>(schema: T, key: string, mode: ReviewTableMode): T {
  const next = JSON.parse(JSON.stringify(schema)) as T;
  const node = props(next)[key];
  if (!isNode(node)) return next;
  if (mode === "auto") delete node["x-review-table"];
  else node["x-review-table"] = mode === "table";
  return next;
}
