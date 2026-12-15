import { useRef, useState } from "react";
import { Alert, Button, Segmented, Space, Spin } from "antd";
import { useQuery } from "@tanstack/react-query";
import { customerQcResultsKey, getCustomerQcResults } from "@shared/api/lots";
import { formatApiError } from "@shared/api/errors";
import { INSPECTION_LEVEL } from "@shared/components/InspectionLevelTag";
import { ERROR_TYPE_LABEL, SEVERITIES, SEVERITY } from "@shared/components/DefectClasses";
import { ClassTable } from "@shared/components/LotInspectionReport";
import { formatValueReadable } from "@shared/reviewFields";
import type { CustomerQcEdit, CustomerQcResults, ErrorType } from "@shared/types";

/** The customer's decided QC results for a lot (backend customer_qc_report),
 * for the digitizing supervisor and — as the QC inspection report — the
 * customer QC supervisor: the round's plan and result, defects per field,
 * the records sent back with the defects that count, and the fields the QC
 * reviewers corrected. Plain tables with inline styles, like
 * LotInspectionReport, so "Print / Save as PDF" prints what's on screen. */

export type ReportAudience = "digitizing" | "customer";

const table: React.CSSProperties = { width: "100%", borderCollapse: "collapse", fontSize: 13, marginBottom: 16 };
const th: React.CSSProperties = {
  textAlign: "left", padding: "6px 8px", borderBottom: "2px solid #CBD5E1", background: "#F1F5F9",
};
const td: React.CSSProperties = {
  padding: "6px 8px", borderBottom: "1px solid #E2E8F0", verticalAlign: "top", overflowWrap: "break-word",
};
// In the fixed-layout tables of records and corrections: a long unbroken
// value (a file identifier, a reference) wraps anywhere rather than running
// off the dialog or the printed page.
const wrapTd: React.CSSProperties = { ...td, overflowWrap: "anywhere" };
// A field's value: line breaks kept, one list entry per line.
const valueTd: React.CSSProperties = { ...wrapTd, whiteSpace: "pre-wrap" };
const h3: React.CSSProperties = { fontSize: 15, margin: "20px 0 8px" };
const muted: React.CSSProperties = { color: "#64748B" };

function fmt(dt: string | null) {
  return dt ? new Date(dt).toLocaleString() : "—";
}

function pct(v: number | null) {
  return v === null ? "—" : `${(v * 100).toFixed(1)}%`;
}

function ResultBadge({ report }: { report: CustomerQcResults }) {
  const label = report.passed ? "Accepted" : report.in_remediation ? "Rejected — in remediation" : "Rejected";
  return (
    <span
      style={{
        display: "inline-block", padding: "2px 10px", borderRadius: 4, fontWeight: 600, fontSize: 13,
        color: "#FFFFFF", background: report.passed ? "#15803D" : "#B91C1C",
      }}
    >
      {label}
    </span>
  );
}

function EditRuling({ edit }: { edit: CustomerQcEdit }) {
  if (edit.result === "defective") {
    return (
      <span style={{ color: "#B91C1C", fontWeight: 600 }}>
        Non-conforming
        {edit.severity ? ` (${SEVERITY[edit.severity].label.toLowerCase()})` : ""}
        {edit.failed_by_customer_supervisor && <span style={{ ...muted, fontWeight: 400 }}> · ruled by the QC supervisor</span>}
      </span>
    );
  }
  if (edit.result === "accepted") return <span style={{ color: "#15803D" }}>Accepted as corrected</span>;
  return <span style={muted}>—</span>;
}

function Report({ report, audience }: { report: CustomerQcResults; audience: ReportAudience }) {
  const customer = audience === "customer";
  const sampled = report.records.length;
  const rejected = report.records.filter((r) => r.result === "rejected");
  const unknown = report.records.some((r) => r.result === null);
  const withDefects = report.fields.filter((f) => f.defective_count > 0);
  return (
    <>
      <h2 style={{ fontSize: 18, margin: "0 0 4px" }}>{customer ? "QC Inspection Report" : "Customer QC Results"}</h2>
      <p style={{ fontSize: 13, ...muted, margin: "0 0 16px" }}>
        QC round {report.qc_round} · as decided by {customer ? "the QC supervisor" : "the customer's QC supervisor"}
      </p>
      <table style={table}>
        <tbody>
          <tr>
            <td style={td}><strong>Lot</strong></td><td style={td}>{report.lot_name} (#{report.lot_id})</td>
            <td style={td}><strong>Result</strong></td><td style={td}><ResultBadge report={report} /></td>
          </tr>
          <tr>
            <td style={td}><strong>Records in lot</strong></td><td style={td}>{report.lot_size ?? "—"}</td>
            <td style={td}><strong>Sample</strong></td>
            <td style={td}>
              {report.sample_size ?? sampled} records
              {report.iso ? " (ISO 2859‑1)" : report.sample_rate ? ` (${Math.round(report.sample_rate * 100)}%)` : ""}
            </td>
          </tr>
          <tr>
            <td style={td}><strong>Inspection level</strong></td>
            <td style={td}>{report.inspection_level ? INSPECTION_LEVEL[report.inspection_level].label : "—"}</td>
            <td style={td}><strong>Accuracy</strong></td>
            <td style={td}>
              {pct(report.accuracy_rate)}
              {!report.iso && <span style={muted}> (passes at 90%)</span>}
            </td>
          </tr>
          <tr>
            <td style={td}><strong>Released to customer</strong></td><td style={td}>{fmt(report.released_at)}</td>
            <td style={td}><strong>Decided</strong></td><td style={td}>{fmt(report.decided_at)}</td>
          </tr>
          <tr>
            <td style={td}><strong>Fields corrected by QC reviewers</strong></td>
            <td style={td} colSpan={3} data-report-edited-total={report.edited_field_count ?? 0}>
              {(report.edited_field_count ?? 0) === 0
                ? "None"
                : `${report.edited_field_count} field${report.edited_field_count === 1 ? "" : "s"} in ${report.edited_record_count} record${report.edited_record_count === 1 ? "" : "s"}` +
                  (report.iso ? ` · ${report.edited_failed_count} still ruled non-conforming` : "")}
            </td>
          </tr>
        </tbody>
      </table>

      {report.classes ? (
        <>
          <h3 style={h3}>Non-conformities by class</h3>
          <ClassTable classes={report.classes} done />
        </>
      ) : report.iso ? (
        <p style={{ fontSize: 13 }}>
          {report.any_critical_defect
            ? "A critical-field defect was found."
            : `${report.non_critical_defect_total} non-critical defect(s) against an acceptance number of ${report.acceptance_number ?? "—"}.`}
        </p>
      ) : null}

      {report.iso && (
        <>
          <h3 style={h3}>Defects by field</h3>
          {withDefects.length === 0 ? (
            <p style={{ fontSize: 13, ...muted }}>No field was found defective.</p>
          ) : (
            <table style={table}>
              <thead>
                <tr>
                  <th style={th}>Field</th>
                  <th style={th}>Identifier</th>
                  <th style={th}>Defective</th>
                  <th style={th}>By class</th>
                  <th style={th}>What was wrong</th>
                  <th style={th}>Accepted</th>
                </tr>
              </thead>
              <tbody>
                {withDefects.map((f) => (
                  <tr key={f.field_key}>
                    <td style={td}>{f.title}</td>
                    <td style={td}>{f.is_critical ? "Yes" : "—"}</td>
                    <td style={td}>{f.defective_count}</td>
                    <td style={td}>
                      {SEVERITIES.filter((s) => (f.by_class?.[s] ?? 0) > 0)
                        .map((s) => `${f.by_class![s]} ${SEVERITY[s].label.toLowerCase()}`)
                        .join(", ") || "—"}
                    </td>
                    <td style={td}>
                      {Object.entries(f.by_error_type ?? {})
                        .map(([t, n]) => `${n} ${ERROR_TYPE_LABEL[t as ErrorType].toLowerCase()}`)
                        .join(", ") || "—"}
                    </td>
                    <td style={td}>{f.accepted_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}

      <h3 style={h3}>Records sent back for rework</h3>
      <p style={{ fontSize: 13, margin: "0 0 8px" }}>
        {unknown
          ? `${sampled} sampled records. This round was decided before DocMate recorded which records went back.`
          : `${rejected.length} of ${sampled} sampled records were rejected and sent back; ${sampled - rejected.length} passed.`}
      </p>
      {rejected.length > 0 && (
        <table style={{ ...table, tableLayout: "fixed" }}>
          <colgroup>
            <col style={{ width: "10%" }} />
            <col style={{ width: "26%" }} />
            <col />
          </colgroup>
          <thead>
            <tr>
              <th style={th}>Record</th>
              <th style={th}>Identifier / file</th>
              <th style={th}>Defects</th>
            </tr>
          </thead>
          <tbody>
            {rejected.map((r) => (
              <tr key={r.record_id} style={{ breakInside: "avoid" }}>
                <td style={td}>#{r.record_id}</td>
                <td style={wrapTd}>{r.source_identifier ?? r.original_filename ?? "—"}</td>
                <td style={wrapTd}>
                  {r.defects.length === 0 ? (
                    <span style={muted}>Rejected as a whole record</span>
                  ) : (
                    r.defects.map((d) => (
                      <div key={d.field_key} style={{ marginBottom: 4 }}>
                        <strong>{d.label}</strong>
                        {d.error_label ? ` — ${d.error_label}` : ""}
                        {d.severity ? ` (${SEVERITY[d.severity].label.toLowerCase()})` : ""}
                        {d.note && <span style={muted}> “{d.note}”</span>}
                        {d.changed_by_customer_supervisor && (
                          <span style={muted}> · set by {customer ? "the" : "the customer's"} QC supervisor</span>
                        )}
                      </div>
                    ))
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h3 style={h3}>Fields corrected by QC reviewers</h3>
      {(report.edits ?? []).length === 0 ? (
        <p style={{ fontSize: 13, ...muted }}>No field was corrected during the QC review.</p>
      ) : (
        <>
          <p style={{ fontSize: 13, margin: "0 0 8px" }}>
            {report.edited_field_count} field{report.edited_field_count === 1 ? "" : "s"} corrected in{" "}
            {report.edited_record_count} record{report.edited_record_count === 1 ? "" : "s"}. The corrections stay in the
            delivered data{report.iso ? "; the ruling is the mark that counts on the field" : ""}.
          </p>
          {/* Fixed layout: the columns keep their share of the page however
              long a value is; Before and After split what's left. */}
          <table style={{ ...table, tableLayout: "fixed" }} data-report-edits>
            <colgroup>
              <col style={{ width: "17%" }} />
              <col style={{ width: "14%" }} />
              <col />
              <col />
              {customer && <col style={{ width: "11%" }} />}
              {report.iso && <col style={{ width: "14%" }} />}
            </colgroup>
            <thead>
              <tr>
                <th style={th}>Record</th>
                <th style={th}>Field</th>
                <th style={th}>Before</th>
                <th style={th}>After</th>
                {customer && <th style={th}>Corrected by</th>}
                {report.iso && <th style={th}>Ruling</th>}
              </tr>
            </thead>
            <tbody>
              {report.edits.map((e) => (
                <tr key={`${e.record_id}-${e.field_key}`} style={{ breakInside: "avoid" }}>
                  <td style={wrapTd}>
                    #{e.record_id}
                    {e.source_identifier && <div style={muted}>{e.source_identifier}</div>}
                  </td>
                  <td style={wrapTd}>{e.label}</td>
                  <td style={{ ...valueTd, ...muted }}>{formatValueReadable(e.value_before)}</td>
                  <td style={valueTd}>{formatValueReadable(e.value_after)}</td>
                  {customer && <td style={td}>{e.edited_by ?? "—"}</td>}
                  {report.iso && <td style={td}><EditRuling edit={e} /></td>}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </>
  );
}

export default function CustomerQcResultsReport({
  lotId,
  audience = "digitizing",
}: {
  lotId: number;
  audience?: ReportAudience;
}) {
  const printRef = useRef<HTMLDivElement>(null);
  const [round, setRound] = useState<number | undefined>(undefined);
  const { data: report, isLoading, error } = useQuery({
    queryKey: customerQcResultsKey(lotId, round),
    queryFn: () => getCustomerQcResults(lotId, round),
  });

  const handlePrint = () => {
    if (!printRef.current || !report) return;
    const win = window.open("", "_blank");
    if (!win) return;
    // innerHTML is React-rendered (already escaped); the lot name goes in
    // via document.title rather than string-built markup.
    win.document.write(
      `<!doctype html><html><head><meta charset="utf-8"><title></title>` +
        `<style>body{font-family:system-ui,sans-serif;color:#0F172A;margin:24px}@page{margin:16mm}` +
        `@media print{body{margin:0}}</style>` +
        `</head><body>${printRef.current.innerHTML}</body></html>`,
    );
    win.document.close();
    win.document.title = `${audience === "customer" ? "QC inspection report" : "Customer QC results"} — ${report.lot_name} round ${report.qc_round}`;
    win.focus();
    win.print();
  };

  if (isLoading) return <Spin />;
  if (error) return <Alert type="info" message={formatApiError(error, "Could not load the customer's QC results")} />;
  if (!report) return null;

  return (
    <div>
      <Space style={{ display: "flex", justifyContent: "space-between", marginBottom: 12 }}>
        {report.rounds.length > 1 ? (
          <Segmented
            value={report.qc_round}
            onChange={(v) => setRound(Number(v))}
            options={report.rounds.map((n) => ({ label: `Round ${n}`, value: n }))}
          />
        ) : (
          <span />
        )}
        <Button onClick={handlePrint}>Print / Save as PDF</Button>
      </Space>
      <div ref={printRef}>
        <Report report={report} audience={audience} />
      </div>
    </div>
  );
}
