import {
  Alert, Button, Card, Empty, Input, Modal, Segmented, Space, Spin, Tag, Tooltip, Typography, message,
} from "antd";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { RJSFSchema } from "@rjsf/utils";
import api from "@shared/api/client";
import { formatApiError } from "@shared/api/errors";
import {
  correctQcField, decideLot, getQcReview, lotDetailKey, overrideQcMark, overrideRecordOutcome, qcReviewKey, reclassifyQcMarks,
} from "@shared/api/lots";
import IdentifierWarning from "@shared/components/IdentifierWarning";
import { useRecordImage } from "@shared/hooks/useRecordImage";
import OpenSeadragonViewer from "@shared/components/ImageViewer/OpenSeadragonViewer";
import SchemaForm from "@shared/components/SchemaForm";
import SplitWorkspace from "@shared/components/SplitWorkspace";
import {
  ClassResultsTable, ClassTally, ERROR_TYPE_LABEL, FieldMarkControl, SeverityTag, type FieldMark,
} from "@shared/components/DefectClasses";
import { formatValueReadable, labelFor, reviewFields, schemaAt, valueAt } from "@shared/reviewFields";
import type {
  DocumentType, QcFieldEditInfo, QcReviewField, QcReviewMark, QcReviewRecord, Severity,
} from "@shared/types";

/** A field's ruling being edited: the mark plus the reason for changing it. */
interface Draft {
  mark: FieldMark;
  reason: string;
}

function sameMark(a: { status: string; error_type?: string | null }, b: { status: string; error_type?: string | null }) {
  return a.status === b.status && (a.status === "accepted" || (a.error_type ?? null) === (b.error_type ?? null));
}

function MarkSummary({ mark }: { mark: QcReviewMark }) {
  if (mark.status === "accepted") return <Tag color="green">Accepted</Tag>;
  return (
    <Space size={4} wrap>
      <Tag color="red">Defective</Tag>
      {mark.error_type && <Typography.Text>{ERROR_TYPE_LABEL[mark.error_type]}</Typography.Text>}
      {mark.severity && <SeverityTag severity={mark.severity as Severity} />}
    </Space>
  );
}

const EDIT_VALUE: React.CSSProperties = { marginTop: 2, whiteSpace: "pre-wrap", overflowWrap: "anywhere" };

/** A field the QC reviewer corrected: the value before and after, and who. */
function EditSummary({ edit }: { edit: QcFieldEditInfo }) {
  return (
    <div style={{ margin: "2px 0 6px", color: "#475569", minWidth: 0 }} data-review-edit={edit.field_key}>
      <Tag color="blue">Corrected by {edit.edited_by ?? "the reviewer"}</Tag>
      {/* Long or multi-line values wrap inside the card (a long reference,
          a list one entry per line) instead of running past it. */}
      <div style={EDIT_VALUE}>
        <Typography.Text delete type="secondary">{formatValueReadable(edit.value_before)}</Typography.Text>
      </div>
      <div style={EDIT_VALUE}>
        <span aria-hidden>→ </span>
        <Typography.Text strong>{formatValueReadable(edit.value_after)}</Typography.Text>
      </div>
    </div>
  );
}

/** The QC supervisor corrects a non-conforming field: the field's own form
 * control (text, choice, a group of parts, a list) from the document type. */
function CorrectFieldModal({
  label, schema, fieldKey, value, loading, onClose, onSave,
}: {
  label: string;
  schema: unknown;
  fieldKey: string;
  value: unknown;
  loading: boolean;
  onClose: () => void;
  onSave: (value: unknown) => void;
}) {
  const [draft, setDraft] = useState<unknown>(value);
  const sub = schemaAt(schema, fieldKey);
  const root = (schema && typeof schema === "object" ? schema : {}) as Record<string, unknown>;
  // One-field form: the field's schema under "value", with the document
  // type's definitions so its $refs resolve.
  const formSchema = {
    type: "object",
    properties: { value: { ...(sub ?? { type: "string" }), title: label } },
    ...(root.definitions ? { definitions: root.definitions } : {}),
    ...(root.$defs ? { $defs: root.$defs } : {}),
  } as RJSFSchema;
  const changed = JSON.stringify(draft ?? null) !== JSON.stringify(value ?? null);
  return (
    <Modal
      open
      title={`Correct ${label}`}
      onCancel={onClose}
      onOk={() => onSave(draft)}
      okText="Save correction"
      okButtonProps={{ loading, disabled: !changed }}
      width={640}
      destroyOnClose
    >
      <Typography.Paragraph type="secondary" style={{ marginTop: 0 }}>
        The corrected value goes into the delivered data and is listed on the QC report with the value before. The
        field stays non-conforming unless you also dismiss the defect.
      </Typography.Paragraph>
      <div style={{ marginBottom: 12, whiteSpace: "pre-wrap", overflowWrap: "anywhere", color: "#475569" }}>
        Now: {formatValueReadable(value)}
      </div>
      <div data-correct-form={fieldKey}>
        <SchemaForm
          schema={formSchema}
          initialValues={{ value }}
          onSubmit={(v) => onSave(v.value)}
          onChange={(v) => setDraft(v.value)}
          formId={`qc-correct-${fieldKey}`}
        />
      </div>
    </Modal>
  );
}

/** The customer QC supervisor's review of a lot whose sample has been fully
 * reviewed: every sampled record with the reviewer's marks, which they may
 * uphold, dismiss or change (with a reason). Fields the reviewer corrected
 * (on projects that allow it) are shown with the value before and after; the
 * supervisor may still mark such a field defective. On those projects she may
 * also correct a non-conforming field's value herself (Correct value). The counts and the ISO verdict
 * follow their changes; Confirm decision applies the verdict and sends the
 * records still rejected back for rework (lot_service.decide_lot). */
export default function LotQcReview() {
  const { lotId: lotIdParam } = useParams();
  const lotId = Number(lotIdParam);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<number | undefined>();
  const [showAll, setShowAll] = useState(false);
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [recordDraft, setRecordDraft] = useState<{ passed: boolean; reason: string } | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  // The non-conforming field being corrected (its key).
  const [correcting, setCorrecting] = useState<string | null>(null);

  const { data: review, isLoading, error } = useQuery({
    queryKey: qcReviewKey(lotId),
    queryFn: () => getQcReview(lotId),
    enabled: Number.isFinite(lotId),
  });
  const awaiting = review?.status === "awaiting_decision";

  const records = useMemo(() => {
    const all = review?.records ?? [];
    // Records with defects (or that the reviewer rejected or corrected) first.
    const flagged = (r: QcReviewRecord) =>
      r.defect_count > 0 || r.reviewer_passed === false || r.overridden || (r.edited_count ?? 0) > 0;
    const sorted = [...all].sort((a, b) => Number(flagged(b)) - Number(flagged(a)) || a.record_id - b.record_id);
    return showAll ? sorted : sorted.filter(flagged);
  }, [review, showAll]);

  useEffect(() => {
    if (!review || selectedId !== undefined) return;
    setSelectedId(records[0]?.record_id ?? review.records[0]?.record_id);
  }, [review, records, selectedId]);

  const record = review?.records.find((r) => r.record_id === selectedId);

  const { data: docType } = useQuery<DocumentType>({
    queryKey: ["doctype", record?.document_type_id],
    queryFn: () => api.get(`/document-types/${record!.document_type_id}`).then((r) => r.data),
    enabled: !!record?.document_type_id,
  });
  const {
    data: viewData, isLoading: viewLoading, page, setPage, pageCount,
  } = useRecordImage(selectedId, selectedId !== undefined);

  // The record's fields in form order (shared/reviewFields.ts): one per
  // plain field, one per part of each list entry.
  const derivedFields = useMemo(
    () => (docType && record ? reviewFields(docType.json_schema, record.indexed_data) : []),
    [docType, record],
  );

  // Start each record's drafts from the marks that count now.
  const resetDrafts = (r: QcReviewRecord | undefined) => {
    if (!r) return;
    const next: Record<string, Draft> = {};
    for (const f of r.fields) {
      next[f.field_key] = {
        mark: { status: f.effective.status, error_type: f.effective.error_type ?? undefined },
        reason: f.override?.note ?? "",
      };
    }
    setDrafts(next);
    setRecordDraft({ passed: r.status === "qc_passed", reason: "" });
  };
  useEffect(() => {
    resetDrafts(record);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [record?.record_id, review]);

  const changedFields = (record?.fields ?? []).filter((f) => {
    const d = drafts[f.field_key];
    if (!d) return false;
    return !sameMark(d.mark, f.effective) || (f.override !== null && d.reason.trim() !== (f.override.note ?? ""));
  });
  const recordChanged = !!record && !review?.iso && recordDraft !== null &&
    recordDraft.passed !== (record.status === "qc_passed");
  const dirty = changedFields.length > 0 || recordChanged;

  const needsReason = (f: QcReviewField) => {
    const d = drafts[f.field_key];
    return !!d && !sameMark(d.mark, f.reviewer) && !d.reason.trim();
  };
  const missingReason = changedFields.some(needsReason);
  const missingErrorType = !!review?.classes && changedFields.some(
    (f) => drafts[f.field_key].mark.status === "defective" && !drafts[f.field_key].mark.error_type,
  );
  const recordNeedsReason = recordChanged && record!.reviewer_passed !== recordDraft!.passed && !recordDraft!.reason.trim();

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: qcReviewKey(lotId) });
    qc.invalidateQueries({ queryKey: lotDetailKey(lotId) });
    qc.invalidateQueries({ queryKey: ["qc-field-results", lotId] });
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!record) return;
      if (review?.iso) {
        for (const f of changedFields) {
          const d = drafts[f.field_key];
          await overrideQcMark(lotId, record.record_id, f.field_key, {
            status: d.mark.status,
            error_type: d.mark.status === "defective" ? d.mark.error_type ?? null : null,
            note: d.reason.trim() || null,
          });
        }
      } else if (recordDraft) {
        await overrideRecordOutcome(lotId, record.record_id, recordDraft.passed, recordDraft.reason.trim() || null);
      }
    },
    onSuccess: () => {
      message.success("Changes saved");
      invalidate();
    },
    onError: (e: unknown) => {
      message.error(formatApiError(e, "Couldn't save the changes"));
      invalidate();
    },
  });

  const correctMutation = useMutation({
    mutationFn: ({ key, value }: { key: string; value: unknown }) =>
      correctQcField(lotId, record!.record_id, key, value),
    onSuccess: (r) => {
      setCorrecting(null);
      invalidate();
      message.success(
        r.changed.length === 0
          ? "No change to save"
          : "Value corrected. The field is still non-conforming unless you dismiss the defect.",
      );
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Couldn't save the correction")),
  });

  const reclassifyMutation = useMutation({
    mutationFn: () => reclassifyQcMarks(lotId),
    onSuccess: (r) => {
      invalidate();
      setDrafts({});
      message.success(
        r.defects_changed > 0
          ? `Reclassified: ${r.defects_changed} defect(s) changed class`
          : `Identifier flags updated on ${r.marks_changed} mark(s); no defect changed class`,
      );
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Couldn't reclassify the marks")),
  });

  const decideMutation = useMutation({
    mutationFn: () => decideLot(lotId),
    onSuccess: (lot) => {
      setConfirmOpen(false);
      invalidate();
      qc.invalidateQueries({ queryKey: ["customer-lots", lot.project_id] });
      if (lot.status === "passed") message.success("Lot accepted");
      else message.warning("Lot rejected — send it for remediation from the lot's settings");
      navigate(`/lots?project=${lot.project_id}`);
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Couldn't confirm the decision")),
  });

  const selectRecord = (id: number) => {
    if (id === selectedId) return;
    if (!dirty) {
      setSelectedId(id);
      return;
    }
    Modal.confirm({
      title: "Discard unsaved changes?",
      content: "Your changes to this record haven't been saved.",
      okText: "Discard",
      okButtonProps: { danger: true },
      onOk: () => setSelectedId(id),
    });
  };

  if (isLoading) return <Spin style={{ display: "block", margin: "80px auto" }} />;
  if (error || !review) {
    return (
      <div style={{ padding: 24 }}>
        <Alert type="error" showIcon message={formatApiError(error, "Couldn't load the lot's QC results")} />
      </div>
    );
  }

  const rejectedRecords = review.records.filter((r) => r.status === "qc_failed");
  const changedRecords = review.records.filter((r) => r.overridden).length;
  const counts = review.classes
    ? (Object.fromEntries(Object.entries(review.classes).map(([k, c]) => [k, c.found ?? 0])) as Record<Severity, number>)
    : null;
  const verdict = review.accepted ? "pass" : "fail";

  // Form order first; any mark on a field the record no longer has (its data
  // changed, or it was marked as a whole list before fields were split per
  // entry) follows.
  const markedKeys = new Set((record?.fields ?? []).map((f) => f.field_key));
  const derivedKeys = derivedFields.map((f) => f.key).filter((k) => markedKeys.has(k));
  const fieldOrder = [...derivedKeys, ...[...markedKeys].filter((k) => !derivedKeys.includes(k))];
  const emptyByKey = new Map(derivedFields.map((f) => [f.key, f.empty]));

  return (
    <div style={{ height: "calc(100vh - 64px)", display: "flex", flexDirection: "column" }}>
      <div
        style={{
          display: "flex", alignItems: "center", gap: 12, padding: "8px 16px",
          borderBottom: "1px solid #E2E8F0", background: "#FFFFFF", flexWrap: "wrap",
        }}
      >
        <Button size="small" onClick={() => navigate(`/lots?project=${review.project_id}`)}>← Back to lots</Button>
        <Typography.Text strong>QC review: {review.lot_name}</Typography.Text>
        {review.qc_round > 1 && <Tag>Round {review.qc_round}</Tag>}
        {review.classes && counts ? (
          <ClassTally classes={review.classes} counts={counts} />
        ) : review.iso ? (
          <Typography.Text type="secondary">
            {review.any_critical_defect ? "Critical defect found" : `${review.non_critical_defect_total ?? 0} defect(s)`} · Ac{" "}
            {review.acceptance_number}
          </Typography.Text>
        ) : (
          <Typography.Text type="secondary">
            Accuracy {((review.accuracy_rate ?? 0) * 100).toFixed(1)}% (pass at 90%)
          </Typography.Text>
        )}
        <Tag color={review.accepted ? "green" : "red"}>
          {awaiting ? `Lot will ${verdict}` : `Lot ${review.status}`}
        </Tag>
        <Typography.Text type="secondary">
          {rejectedRecords.length} of {review.records.length} records rejected
          {changedRecords > 0 && ` · ${changedRecords} changed by you`}
        </Typography.Text>
        {(review.edited_field_count ?? 0) > 0 && (
          <Tooltip title="Fields your QC reviewers corrected while reviewing. Each is shown on its record; you can still rule a corrected field non-conforming.">
            <Tag color="geekblue" data-review-edited-total={review.edited_field_count}>
              {review.edited_field_count} field{review.edited_field_count === 1 ? "" : "s"} corrected by reviewers
            </Tag>
          </Tooltip>
        )}
        <div style={{ flex: 1 }} />
        {awaiting && (
          <Tooltip title={dirty ? "Save or discard your changes to this record first" : undefined}>
            <Button type="primary" disabled={dirty} onClick={() => setConfirmOpen(true)}>
              Confirm decision
            </Button>
          </Tooltip>
        )}
      </div>

      {!awaiting && (
        <Alert
          type="info"
          banner
          message={
            review.status === "qc_in_progress"
              ? "The sample is still being reviewed. You can check the marks; changes open once every record is reviewed."
              : "This lot has been decided — the marks are read-only."
          }
        />
      )}

      <IdentifierWarning types={review.document_types_without_identifiers} banner />
      {review.stale_mark_count > 0 && (
        <Alert
          type="warning"
          banner
          data-stale-marks
          message={
            "The document type's identifier fields changed after this sample was reviewed: "
            + (review.stale_defect_count > 0
              ? `${review.stale_defect_count} defect(s) have an out-of-date class (critical, major or minor). `
              : "no defect's class is affected, ")
            + `${review.stale_mark_count} mark(s) carry the old identifier flags.`
          }
          action={awaiting ? (
            <Tooltip title={dirty ? "Save or discard your changes to this record first" : "Recompute their class; recorded in the lot's history"}>
              <Button
                size="small"
                disabled={dirty}
                loading={reclassifyMutation.isPending}
                onClick={() => Modal.confirm({
                  title: "Reclassify the marks?",
                  content: "Each out-of-date mark keeps its status and error type and takes the class the current identifier fields give it. The verdict may change.",
                  okText: "Reclassify",
                  onOk: () => reclassifyMutation.mutateAsync(),
                })}
              >
                Reclassify
              </Button>
            </Tooltip>
          ) : undefined}
        />
      )}

      <div style={{ flex: 1, display: "flex", overflow: "hidden" }}>
        <div style={{ width: 260, borderRight: "1px solid #E2E8F0", display: "flex", flexDirection: "column", background: "#F8FAFC" }}>
          <div style={{ padding: 8, borderBottom: "1px solid #E2E8F0" }}>
            <Segmented
              block
              size="small"
              value={showAll ? "all" : "defects"}
              onChange={(v) => setShowAll(v === "all")}
              options={[
                { label: "To review", value: "defects" },
                { label: `All (${review.records.length})`, value: "all" },
              ]}
            />
          </div>
          <div style={{ flex: 1, overflowY: "auto" }}>
            {records.length === 0 && (
              <Typography.Paragraph type="secondary" style={{ padding: 12 }}>
                No defects were found in the sample, and no data was corrected.
              </Typography.Paragraph>
            )}
            {records.map((r) => (
              <div
                key={r.record_id}
                data-review-record={r.record_id}
                onClick={() => selectRecord(r.record_id)}
                style={{
                  padding: "10px 12px", cursor: "pointer", borderBottom: "1px solid #E2E8F0",
                  background: r.record_id === selectedId ? "#E8EEF6" : undefined,
                }}
              >
                <div style={{ fontWeight: 500, overflowWrap: "anywhere" }}>#{r.record_id} {r.source_identifier ?? ""}</div>
                <Space size={4} style={{ marginTop: 4 }} wrap>
                  {r.status === "qc_failed" ? (
                    <Tag color="red">{review.iso ? `${r.defect_count} defect${r.defect_count === 1 ? "" : "s"}` : "Rejected"}</Tag>
                  ) : (
                    <Tag color="green">Passed</Tag>
                  )}
                  {r.overridden && <Tag color="blue">Changed</Tag>}
                  {(r.edited_count ?? 0) > 0 && (
                    <Tag color="geekblue">{r.edited_count} corrected</Tag>
                  )}
                </Space>
                {r.reviewer_name && (
                  <div style={{ color: "#64748B", fontSize: 12, marginTop: 2 }}>Reviewed by {r.reviewer_name}</div>
                )}
              </div>
            ))}
          </div>
        </div>

        <div style={{ flex: 1, overflow: "hidden" }}>
          {!record ? (
            <Empty style={{ marginTop: 48 }} description="Select a record" />
          ) : (
            <SplitWorkspace
              left={
                viewLoading ? (
                  <Spin style={{ padding: 24 }} />
                ) : viewData?.objectUrl ? (
                  viewData.contentType === "application/pdf" ? (
                    <iframe
                      src={viewData.objectUrl}
                      style={{ width: "100%", height: "100%", border: "none" }}
                      title={`Record ${record.record_id}`}
                    />
                  ) : (
                    <OpenSeadragonViewer imageUrl={viewData.objectUrl} page={page} pageCount={pageCount} onPageChange={setPage} />
                  )
                ) : (
                  <div style={{ padding: 24, color: "#64748B" }}>No image available for this record.</div>
                )
              }
              right={
                <div style={{ padding: 16, overflowY: "auto", height: "100%" }}>
                  <Typography.Title level={5}>Indexed Data</Typography.Title>
                  <Card size="small">
                    {!docType ? (
                      <Spin style={{ margin: 16 }} />
                    ) : (
                      <SchemaForm
                        // Re-rendered when a correction changes the data.
                        key={`${record.record_id}:${JSON.stringify(record.indexed_data)}`}
                        schema={docType.json_schema as RJSFSchema}
                        initialValues={record.indexed_data ?? {}}
                        onSubmit={() => {}}
                        formId={`qc-review-${record.record_id}`}
                        readOnly
                      />
                    )}
                  </Card>

                  {(() => {
                    // Corrections with no field mark to show them on: every
                    // correction on a manual-rate lot, or a field the data no
                    // longer has the same key for.
                    const marked = new Set(record.fields.map((f) => f.field_key));
                    const loose = (record.edits ?? []).filter((e) => !review.iso || !marked.has(e.field_key));
                    if (loose.length === 0) return null;
                    return (
                      <Card size="small" title="Corrected by the reviewer" style={{ marginTop: 16 }}>
                        {loose.map((e) => (
                          <div key={e.field_key}>
                            <Typography.Text strong>{e.label}</Typography.Text>
                            <EditSummary edit={e} />
                          </div>
                        ))}
                        {!review.iso && (
                          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                            Reject the record below if a correction hides a non-conformity.
                          </Typography.Text>
                        )}
                      </Card>
                    );
                  })()}

                  {review.iso ? (
                    <Card
                      size="small"
                      title={`Field review${record.reviewer_name ? ` · reviewed by ${record.reviewer_name}` : ""}`}
                      style={{ marginTop: 16 }}
                    >
                      <Space direction="vertical" style={{ width: "100%" }} size={12}>
                        {fieldOrder.map((key) => {
                          const f = record.fields.find((x) => x.field_key === key)!;
                          const d = drafts[key];
                          if (!d) return null;
                          const differs = !sameMark(d.mark, f.reviewer);
                          const defectFlag = f.reviewer.status === "defective" || d.mark.status === "defective" || !!f.override;
                          const flagged = defectFlag || !!f.edit;
                          return (
                            <div
                              key={key}
                              data-review-field={key}
                              style={{
                                padding: flagged ? "10px 12px" : "4px 12px",
                                borderRadius: 8,
                                background: defectFlag ? "#FEF2F2" : flagged ? "#EEF2FF" : undefined,
                                border: defectFlag ? "1px solid #FECACA" : flagged ? "1px solid #C7D2FE" : "1px solid transparent",
                              }}
                            >
                              <FieldMarkControl
                                extra={
                                  <>
                                    {f.edit && <EditSummary edit={f.edit} />}
                                    <div style={{ margin: "2px 0 6px", color: "#475569" }}>
                                      <Space size={6} wrap>
                                        <span>Reviewer:</span>
                                        <MarkSummary mark={f.reviewer} />
                                        {f.reviewer.note && <Typography.Text italic>“{f.reviewer.note}”</Typography.Text>}
                                      </Space>
                                    </div>
                                  </>
                                }
                                title={f.label || labelFor(docType?.json_schema, key)}
                                isIdentifier={f.is_critical}
                                mark={d.mark}
                                onChange={(m) => setDrafts((prev) => ({ ...prev, [key]: { ...prev[key], mark: m } }))}
                                disabled={!awaiting}
                                valueEmpty={emptyByKey.get(key) ?? true}
                                errorClasses={review.error_classes}
                                hideNote
                              />
                              {differs && (
                                <Input
                                  style={{ marginTop: 8 }}
                                  disabled={!awaiting}
                                  status={needsReason(f) ? "warning" : undefined}
                                  placeholder="Reason for changing the reviewer's mark (required)"
                                  value={d.reason}
                                  maxLength={1024}
                                  onChange={(e) => setDrafts((prev) => ({ ...prev, [key]: { ...prev[key], reason: e.target.value } }))}
                                />
                              )}
                              {awaiting && review.can_correct_data && f.effective.status === "defective" && (
                                <Tooltip title={dirty ? "Save or discard your changes to the marks first" : undefined}>
                                  <Button
                                    size="small"
                                    style={{ marginTop: 8 }}
                                    disabled={dirty}
                                    data-correct-field={key}
                                    onClick={() => setCorrecting(key)}
                                  >
                                    Correct value
                                  </Button>
                                </Tooltip>
                              )}
                              {f.override && f.overridden_by && (
                                <Typography.Text type="secondary" style={{ display: "block", marginTop: 4, fontSize: 12 }}>
                                  Changed by {f.overridden_by}
                                  {f.overridden_at ? ` on ${new Date(f.overridden_at).toLocaleString()}` : ""}
                                </Typography.Text>
                              )}
                            </div>
                          );
                        })}
                      </Space>
                    </Card>
                  ) : (
                    <Card size="small" title="Record result" style={{ marginTop: 16 }}>
                      <Space direction="vertical" style={{ width: "100%" }}>
                        <Space size={6}>
                          <span>Reviewer{record.reviewer_name ? ` (${record.reviewer_name})` : ""}:</span>
                          {record.reviewer_passed ? <Tag color="green">Passed</Tag> : <Tag color="red">Rejected</Tag>}
                        </Space>
                        <Segmented
                          disabled={!awaiting}
                          value={recordDraft?.passed ? "passed" : "rejected"}
                          onChange={(v) => setRecordDraft((prev) => ({ passed: v === "passed", reason: prev?.reason ?? "" }))}
                          options={[{ label: "Passed", value: "passed" }, { label: "Rejected", value: "rejected" }]}
                        />
                        {recordDraft && recordDraft.passed !== record.reviewer_passed && (
                          <Input
                            disabled={!awaiting}
                            placeholder="Reason for changing the reviewer's result (required)"
                            value={recordDraft.reason}
                            maxLength={1024}
                            onChange={(e) => setRecordDraft({ ...recordDraft, reason: e.target.value })}
                          />
                        )}
                      </Space>
                    </Card>
                  )}

                  {awaiting && (
                    <Space style={{ marginTop: 16 }}>
                      <Tooltip
                        title={
                          missingErrorType
                            ? "Choose what is wrong with each defective field"
                            : missingReason || recordNeedsReason
                              ? "Give a reason for each change"
                              : undefined
                        }
                      >
                        <Button
                          type="primary"
                          disabled={!dirty || missingReason || missingErrorType || recordNeedsReason}
                          loading={saveMutation.isPending}
                          onClick={() => saveMutation.mutate()}
                        >
                          Save changes
                        </Button>
                      </Tooltip>
                      <Button disabled={!dirty} onClick={() => resetDrafts(record)}>Discard</Button>
                    </Space>
                  )}
                </div>
              }
            />
          )}
        </div>
      </div>

      {correcting && record && docType && (
        <CorrectFieldModal
          key={`${record.record_id}-${correcting}`}
          label={record.fields.find((x) => x.field_key === correcting)?.label || labelFor(docType.json_schema, correcting)}
          schema={docType.json_schema}
          fieldKey={correcting}
          value={valueAt(record.indexed_data, correcting)}
          loading={correctMutation.isPending}
          onClose={() => setCorrecting(null)}
          onSave={(value) => correctMutation.mutate({ key: correcting, value })}
        />
      )}
      <Modal
        title={`Confirm the decision on ${review.lot_name}`}
        open={confirmOpen}
        onCancel={() => setConfirmOpen(false)}
        onOk={() => decideMutation.mutate()}
        confirmLoading={decideMutation.isPending}
        okText={review.accepted ? "Confirm — accept lot" : "Confirm — reject lot"}
        okButtonProps={{ danger: !review.accepted }}
      >
        {review.classes ? (
          <div style={{ marginBottom: 12 }}>
            <ClassResultsTable classes={review.classes} />
          </div>
        ) : review.iso ? (
          <Typography.Paragraph>
            {review.any_critical_defect ? "A critical-field defect was found." : `${review.non_critical_defect_total ?? 0} defect(s) against an acceptance number of ${review.acceptance_number}.`}
          </Typography.Paragraph>
        ) : (
          <Typography.Paragraph>
            Accuracy {((review.accuracy_rate ?? 0) * 100).toFixed(1)}% — the lot passes at 90%.
          </Typography.Paragraph>
        )}
        <Alert
          type={review.accepted ? "success" : "error"}
          message={review.accepted ? "The lot will be accepted." : "The lot will be rejected."}
          description={
            <>
              {rejectedRecords.length > 0
                ? `${rejectedRecords.length} rejected record(s) will be sent back to the digitizing team for rework.`
                : "No records will be sent for rework."}
              {changedRecords > 0 && ` You changed the reviewers' marks on ${changedRecords} record(s); the changes are recorded in each record's history.`}
              {(review.edited_field_count ?? 0) > 0 && ` Your reviewers corrected ${review.edited_field_count} field(s); the corrections stay in the data and are listed in the QC report.`}
            </>
          }
        />
      </Modal>
    </div>
  );
}
