// The Field Review list a reviewer marks (customer QC, the digitizing
// supervisor's outgoing inspection). Plain fields get one Accepted /
// Defective control each. A long list of entries (caveators, owners, … with
// more than 10 entries, or any list whose schema sets "x-review-table": true;
// never one set to false) is one compact table instead: a row per entry, a column per part, every cell
// accepted until the reviewer clicks it and marks it defective. Each
// defective cell is still its own mark (key list/entry/part), so defect
// counts and identifier classes are exactly those of separate controls.
import { useMemo, useState, type ReactNode } from "react";
import { Button, Popover, Space, Table, Tag, Tooltip, Typography } from "antd";
import type { ErrorClasses } from "@shared/types";
import {
  ERROR_TYPE_LABEL, FieldMarkControl, SeverityTag, classifyMark, type FieldMark,
} from "@shared/components/DefectClasses";
import { formatFieldValue, reviewAsTable, valueAt, type ReviewField } from "@shared/reviewFields";

type Item =
  | { kind: "field"; field: ReviewField }
  | {
      kind: "list";
      listKey: string;
      title: string;
      parts: { part: string; label: string; isCritical: boolean }[];
      entries: number;
      fields: ReviewField[];
    };

const LIST_CELL = /^([^/]+)\/(\d+)\/([^/]+)$/;

/** Fields in schema order, the entry-part fields of each list reviewed as a
 * table (reviewAsTable) gathered into one item where the list's first entry
 * is. */
export function groupReviewFields(fields: ReviewField[], schema?: unknown): Item[] {
  const out: Item[] = [];
  const lists = new Map<string, Extract<Item, { kind: "list" }>>();
  for (const field of fields) {
    const m = LIST_CELL.exec(field.key);
    if (!m) {
      out.push({ kind: "field", field });
      continue;
    }
    const [, listKey, entry, part] = m;
    const [head, ...rest] = field.label.split(" › ");
    let list = lists.get(listKey);
    if (!list) {
      const n = Number(entry) + 1;
      list = {
        kind: "list", listKey, title: head.endsWith(` ${n}`) ? head.slice(0, -` ${n}`.length) : head,
        parts: [], entries: 0, fields: [],
      };
      lists.set(listKey, list);
      out.push(list);
    }
    list.fields.push(field);
    list.entries = Math.max(list.entries, Number(entry) + 1);
    const p = list.parts.find((x) => x.part === part);
    if (!p) list.parts.push({ part, label: rest.join(" › ") || part, isCritical: field.is_critical });
    else p.isCritical ||= field.is_critical;
  }
  // Lists not reviewed as a table go back to a control per field, in place.
  return out.flatMap((item) =>
    item.kind === "list" && !reviewAsTable(schema, item.listKey, item.entries)
      ? item.fields.map((field) => ({ kind: "field" as const, field }))
      : [item],
  );
}

interface Props {
  fields: ReviewField[];
  /** The document type's JSON Schema, for each list's "x-review-table". */
  schema?: unknown;
  marks: Record<string, FieldMark>;
  onChange: (key: string, mark: FieldMark) => void;
  /** The record's data, for the values shown in list tables. */
  data: unknown;
  errorClasses?: ErrorClasses;
  disabled?: boolean;
  notePlaceholder?: string;
  /** Shown with a field's control, e.g. "Corrected by you". */
  extra?: (field: ReviewField) => ReactNode;
  /** Keys to highlight in list tables (e.g. corrected values). */
  highlighted?: string[];
}

export default function ReviewFieldMarks(props: Props) {
  const items = useMemo(() => groupReviewFields(props.fields, props.schema), [props.fields, props.schema]);
  return (
    <Space direction="vertical" style={{ width: "100%" }} size={16}>
      {items.map((item) =>
        item.kind === "field" ? (
          <FieldMarkControl
            key={item.field.key}
            extra={props.extra?.(item.field)}
            title={item.field.label}
            isIdentifier={item.field.is_critical}
            mark={props.marks[item.field.key] ?? { status: "accepted" }}
            onChange={(m) => props.onChange(item.field.key, m)}
            disabled={props.disabled}
            valueEmpty={item.field.empty}
            errorClasses={props.errorClasses}
            notePlaceholder={props.notePlaceholder}
          />
        ) : (
          <ListReview key={item.listKey} list={item} {...props} />
        ),
      )}
    </Space>
  );
}

function ListReview({
  list, marks, onChange, data, errorClasses, disabled, notePlaceholder, extra, highlighted,
}: Props & { list: Extract<Item, { kind: "list" }> }) {
  const [open, setOpen] = useState<string | null>(null);
  const byKey = useMemo(() => new Map(list.fields.map((f) => [f.key, f])), [list.fields]);
  const defects = list.fields.filter((f) => marks[f.key]?.status === "defective");
  const rows = Array.from({ length: list.entries }, (_, i) => ({ i }));

  const cell = (i: number, part: string) => {
    const key = `${list.listKey}/${i}/${part}`;
    const field = byKey.get(key);
    if (!field) return null;
    const mark = marks[key] ?? { status: "accepted" as const };
    const defective = mark.status === "defective";
    const severity = defective ? classifyMark(field.is_critical, mark.error_type, errorClasses) : undefined;
    const value = formatFieldValue(valueAt(data, key));
    return (
      <Popover
        trigger="click"
        open={open === key}
        onOpenChange={(o) => setOpen(o ? key : null)}
        destroyOnHidden
        content={
          <div style={{ width: 340 }} data-list-cell-editor={key}>
            <FieldMarkControl
              title={field.label}
              extra={extra?.(field)}
              isIdentifier={field.is_critical}
              mark={mark}
              onChange={(m) => onChange(key, m)}
              disabled={disabled}
              valueEmpty={field.empty}
              errorClasses={errorClasses}
              notePlaceholder={notePlaceholder}
            />
            <div style={{ textAlign: "right", marginTop: 8 }}>
              <Button size="small" onClick={() => setOpen(null)}>Done</Button>
            </div>
          </div>
        }
      >
        <div
          role="button"
          tabIndex={0}
          data-list-cell={key}
          data-defective={defective || undefined}
          onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setOpen(key); } }}
          style={{
            cursor: "pointer", padding: "2px 6px", borderRadius: 4, minHeight: 22,
            background: defective ? "#fff1f0" : highlighted?.includes(key) ? "#e6f4ff" : undefined,
            outline: defective ? "1px solid #ffa39e" : undefined,
            color: field.empty ? "#94a3b8" : undefined,
          }}
        >
          {value}
          {defective && (
            <div style={{ marginTop: 2 }}>
              {severity ? <SeverityTag severity={severity} /> : <Tag color="warning">Choose what is wrong</Tag>}
            </div>
          )}
        </div>
      </Popover>
    );
  };

  return (
    <div data-list-review={list.listKey}>
      <Space align="center" style={{ marginBottom: 6 }} wrap>
        <Typography.Text strong>{list.title}</Typography.Text>
        <Typography.Text type="secondary">
          {list.entries} {list.entries === 1 ? "entry" : "entries"} ·{" "}
        </Typography.Text>
        {defects.length === 0 ? (
          <Tag color="success" data-list-summary>All accepted</Tag>
        ) : (
          <Tag color="error" data-list-summary>{defects.length} defective</Tag>
        )}
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {disabled ? "Click a value to see its mark." : "Click a wrong value to mark it defective."}
        </Typography.Text>
      </Space>
      <Table
        size="small"
        rowKey="i"
        bordered
        pagination={false}
        dataSource={rows}
        scroll={{ x: "max-content", y: list.entries > 12 ? 420 : undefined }}
        columns={[
          { title: "#", key: "n", width: 44, fixed: "left", render: (_: unknown, r: { i: number }) => r.i + 1 },
          ...list.parts.map((p) => ({
            key: p.part,
            title: (
              <Space size={4}>
                {p.label}
                {p.isCritical && (
                  <Tooltip title="Identifier field: any error here is critical">
                    <Tag color="red" style={{ marginInlineEnd: 0 }}>ID</Tag>
                  </Tooltip>
                )}
              </Space>
            ),
            render: (_: unknown, r: { i: number }) => cell(r.i, p.part),
          })),
        ]}
      />
      {defects.length > 0 && (
        <ul style={{ margin: "8px 0 0", paddingLeft: 18 }} data-list-defects>
          {defects.map((f) => {
            const m = marks[f.key];
            const sev = classifyMark(f.is_critical, m.error_type, errorClasses);
            return (
              <li key={f.key}>
                <a onClick={() => setOpen(f.key)}>{f.label}</a>
                {": "}
                {m.error_type ? ERROR_TYPE_LABEL[m.error_type] : <Typography.Text type="warning">choose what is wrong</Typography.Text>}
                {sev && <> <SeverityTag severity={sev} /></>}
                {m.note ? ` — ${m.note}` : ""}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
