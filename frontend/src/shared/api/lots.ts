import api from "@shared/api/client";
import type {
  CustomerQcResults,
  AuditEvent, AvailableStaff, FieldResult, InspectionLevel, Lot, LotDetail, LotInspectionDetail,
  LotInspectionList, LotInspectionReport, QcBatchSummary, QcFieldResultsOut, QcReview, ErrorType, QcFieldStatus,
} from "@shared/types";

/** Shared across CustomerLotManager, LotSettingsDrawer, and LotAssignQcDrawer
 * — all three need the same lot-detail query, so the key must be the same
 * everywhere for cache/invalidation to actually line up. */
export const lotDetailKey = (lotId?: number) => ["lot-detail", lotId] as const;

export function getLot(lotId: number) {
  return api.get<LotDetail>(`/lots/${lotId}`).then((r) => r.data);
}

/** Everyone QC batches can go to: the customer's QC agents, then its
 * supervisors (role "customer_supervisor"), who can take batches too. */
export function getQcAgents(projectId: number) {
  return api.get<AvailableStaff[]>(`/projects/${projectId}/qc-agents`).then((r) => r.data);
}

export const qcBatchesKey = (projectId: number, lotId?: number) => ["qc-batches", projectId, lotId ?? null] as const;

export function listQcBatches(projectId: number, lotId?: number) {
  return api
    .get<QcBatchSummary[]>(`/lots/project/${projectId}/qc-batches`, { params: lotId ? { lot_id: lotId } : {} })
    .then((r) => r.data);
}

/** Moves every open (pending / in-progress) task of a QC batch to one
 * person; finished records stay with whoever reviewed them. */
export function reassignQcBatch(batchId: number, agentId: number) {
  return api.post(`/batches/${batchId}/reassign`, { task_type: "qc", agent_id: agentId }).then((r) => r.data);
}

/** sampleRate is only meaningful when the project's AQLConfig.sampling_mode
 * is "manual" — omit it entirely in "iso" mode, the backend computes the
 * size itself and 422s if a rate is supplied. */
/** inspectionLevel (ISO sampling only) overrides the level the digitizing
 * supervisor set for the lot. */
export function applySample(lotId: number, sampleRate?: number, inspectionLevel?: InspectionLevel) {
  return api.post<Lot>(`/lots/${lotId}/sample`, {
    sample_rate: sampleRate ?? null,
    ...(inspectionLevel ? { inspection_level: inspectionLevel } : {}),
  });
}

export function createQcBatches(
  lotId: number,
  body: { project_id: number; document_type_id: number; assignments: { agent_id: number; record_ids: number[] }[] }
) {
  return api.post(`/lots/${lotId}/qc-batches`, body);
}

export function sendForRemediation(lotId: number) {
  return api.post<Lot>(`/lots/${lotId}/send-for-remediation`);
}

export const customerQcResultsKey = (lotId: number, round?: number) => ["customer-qc-results", lotId, round] as const;

export function getCustomerQcResults(lotId: number, round?: number) {
  return api
    .get<CustomerQcResults>(`/lots/${lotId}/customer-qc-results`, { params: round ? { qc_round: round } : undefined })
    .then((r) => r.data);
}

export function getQcFieldResults(lotId: number) {
  return api.get<QcFieldResultsOut>(`/lots/${lotId}/qc-field-results`).then((r) => r.data);
}

// ── Outgoing inspection (digitizing supervisor) ─────────────────────────────

export const lotInspectionsKey = (lotId?: number) => ["lot-inspections", lotId] as const;
export const lotInspectionKey = (lotId?: number, inspectionId?: number) =>
  ["lot-inspection", lotId, inspectionId] as const;
export const lotInspectionReportKey = (lotId?: number) => ["lot-inspection-report", lotId] as const;

export function listInspections(lotId: number) {
  return api.get<LotInspectionList>(`/lots/${lotId}/inspections`).then((r) => r.data);
}

export function startInspection(lotId: number, inspectionLevel: InspectionLevel) {
  return api
    .post<LotInspectionDetail>(`/lots/${lotId}/inspections`, { inspection_level: inspectionLevel })
    .then((r) => r.data);
}

export function getInspection(lotId: number, inspectionId: number) {
  return api.get<LotInspectionDetail>(`/lots/${lotId}/inspections/${inspectionId}`).then((r) => r.data);
}

export function reviewInspectionItem(
  lotId: number, inspectionId: number, recordId: number, fieldResults: FieldResult[],
) {
  return api.put(`/lots/${lotId}/inspections/${inspectionId}/items/${recordId}`, {
    field_results: fieldResults,
  });
}

export function completeInspection(lotId: number, inspectionId: number, summaryNote?: string) {
  return api
    .post<LotInspectionDetail>(`/lots/${lotId}/inspections/${inspectionId}/complete`, {
      summary_note: summaryNote || null,
    })
    .then((r) => r.data);
}

export function cancelInspection(lotId: number, inspectionId: number) {
  return api.post(`/lots/${lotId}/inspections/${inspectionId}/cancel`);
}

export function getInspectionReport(lotId: number) {
  return api.get<LotInspectionReport>(`/lots/${lotId}/inspection-report`).then((r) => r.data);
}

export const lotHistoryKey = (lotId?: number) => ["lot-history", lotId] as const;

/** The lot's own audit trail. The customer portal only gets events from the
 * lot's first release onward (and 404s for a draft). */
export function getLotHistory(lotId: number) {
  return api.get<AuditEvent[]>(`/lots/${lotId}/history`).then((r) => r.data);
}

/** Digitizing supervisor takes back a released, not-yet-sampled lot. It
 * returns to draft and needs a fresh outgoing inspection. */
/** Calls off a lot that hasn't gone into the customer's QC; its records
 * are freed for other lots. */
export function cancelLot(lotId: number, reason: string) {
  return api.post<Lot>(`/lots/${lotId}/cancel`, { reason }).then((r) => r.data);
}

export function recallLot(lotId: number, reason: string) {
  return api.post<Lot>(`/lots/${lotId}/recall`, { reason }).then((r) => r.data);
}

export function removeLotRecords(lotId: number, recordIds: number[]) {
  return api.post<Lot>(`/lots/${lotId}/remove-records`, { record_ids: recordIds }).then((r) => r.data);
}

/** Digitizing supervisor puts a remediated lot back to draft for a fresh
 * outgoing inspection and a new customer QC round. */
export function resubmitLot(lotId: number) {
  return api.post<Lot>(`/lots/${lotId}/resubmit`).then((r) => r.data);
}

// ── Customer QC supervisor's review and decision ───────────────────────────

export const qcReviewKey = (lotId: number) => ["qc-review", lotId] as const;

export function getQcReview(lotId: number) {
  return api.get<QcReview>(`/lots/${lotId}/qc-review`).then((r) => r.data);
}

/** The supervisor's ruling on one field; a note is required when it differs
 * from the reviewer's mark. Ruling the same as the reviewer clears a change. */
export function overrideQcMark(
  lotId: number,
  recordId: number,
  fieldKey: string,
  body: { status: QcFieldStatus; error_type?: ErrorType | null; note?: string | null },
) {
  return api.put(`/lots/${lotId}/qc-review/${recordId}/fields/${encodeURIComponent(fieldKey)}`, body).then((r) => r.data);
}

/** The QC supervisor corrects a non-conforming field's value (projects
 * that let customer QC change data). */
export function correctQcField(lotId: number, recordId: number, fieldKey: string, value: unknown) {
  return api
    .put<{ changed: string[] }>(`/lots/${lotId}/qc-review/${recordId}/data/${encodeURIComponent(fieldKey)}`, { value })
    .then((r) => r.data);
}

/** Manual-rate lots: the supervisor's ruling on a whole record. */
export function overrideRecordOutcome(lotId: number, recordId: number, passed: boolean, note?: string | null) {
  return api.put(`/lots/${lotId}/qc-review/${recordId}/outcome`, { passed, note }).then((r) => r.data);
}

/** Bring the lot's marks in line with the document type's current
 * identifier fields (only while it awaits the decision). */
export function reclassifyQcMarks(lotId: number) {
  return api.post<{ marks_changed: number; defects_changed: number }>(`/lots/${lotId}/qc-review/reclassify`).then((r) => r.data);
}

export function decideLot(lotId: number) {
  return api.post<Lot>(`/lots/${lotId}/decide`).then((r) => r.data);
}
