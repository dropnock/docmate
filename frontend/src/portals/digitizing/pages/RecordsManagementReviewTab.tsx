import { useState } from "react";
import { Alert, Button, Input, InputNumber, Modal, Select, Space, Table, Tag, Tooltip, Typography, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@shared/api/client";
import { formatApiError } from "@shared/api/errors";
import RecordViewerDrawer from "@shared/components/RecordViewerDrawer";
import type { DocRecord, Lot, RecordListResponse } from "@shared/types";

const RECORD_STATUS_OPTIONS = [
  "pending", "indexing", "indexed", "qa_pending", "qa_passed", "qa_failed",
  "qc_pending", "qc_passed", "qc_failed", "withdrawn", "ineligible",
  "excluded", "lapsed", "illegible",
];

const PAGE_SIZE = 50;

// Statuses a supervisor may mark QA passed: waiting for QA, or sent back by
// QA to an indexer (record_service.mark_qa_passed).
const MARKABLE_QA_PASSED = new Set(["qa_pending", "qa_failed"]);

function MarkQaPassedModal({
  count, onClose, onConfirm, loading,
}: {
  count: number;
  onClose: () => void;
  onConfirm: (reason: string) => void;
  loading: boolean;
}) {
  const [reason, setReason] = useState("");
  return (
    <Modal
      title={`Mark ${count} record${count === 1 ? "" : "s"} QA passed?`}
      open
      onCancel={onClose}
      onOk={() => onConfirm(reason.trim())}
      okButtonProps={{ loading, disabled: !reason.trim() }}
      okText="Mark QA passed"
    >
      <Alert
        type="warning"
        showIcon
        style={{ marginBottom: 12 }}
        message="These records skip QA review"
        description={
          "Their data is kept exactly as it is now. Their open QA task is closed in your name "
          + "(a re-index QA asked for is cancelled), and the batch completes if they were the last "
          + "records waiting. This is logged on each record with your reason."
        }
      />
      <Input.TextArea
        data-mark-qa-passed-reason
        placeholder="Reason (required) — e.g. checked by the supervisor"
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        rows={3}
      />
    </Modal>
  );
}

function RequeueConfirmModal({
  target, count, onClose, onConfirm, loading,
}: {
  target: "indexing" | "qa";
  count: number;
  onClose: () => void;
  onConfirm: (note: string, batchCount?: number) => void;
  loading: boolean;
}) {
  const [note, setNote] = useState("");
  const [batchCount, setBatchCount] = useState<number | null>(1);
  const label = target === "indexing" ? "re-indexing" : "a fresh QA pass";
  const asksBatches = target === "qa" && count > 1;
  const batches = Math.min(Math.max(batchCount ?? 1, 1), count);
  const per = Math.floor(count / batches);
  const spread = count % batches === 0
    ? `${per} record${per === 1 ? "" : "s"} each`
    : `${per}–${per + 1} records each`;

  return (
    <Modal
      title={`Send ${count} record${count === 1 ? "" : "s"} back for ${label}?`}
      open
      onCancel={onClose}
      onOk={() => onConfirm(note, target === "qa" ? batches : undefined)}
      okButtonProps={{ loading, disabled: asksBatches && !batchCount }}
      okText="Requeue"
    >
      <Typography.Paragraph type="secondary">
        Any active lock on these records will be released, and any in-progress task on
        them will be closed out. This action is logged.
      </Typography.Paragraph>
      {asksBatches && (
        <div style={{ marginBottom: 12 }} data-requeue-batches>
          <Space>
            <Typography.Text>QA batches to create</Typography.Text>
            <InputNumber
              data-requeue-batch-count
              min={1}
              max={count}
              precision={0}
              value={batchCount}
              onChange={(v) => setBatchCount(v)}
              style={{ width: 90 }}
            />
            <Typography.Text type="secondary" data-requeue-batch-spread>
              {batches === 1 ? `one batch of ${count} records` : `${batches} batches, ${spread}`}
            </Typography.Text>
          </Space>
          <Typography.Paragraph type="secondary" style={{ margin: "6px 0 0", fontSize: 12 }}>
            Each batch gets one QA agent in Cabinet Assignment. Records from different cabinets or
            document types always go in separate batches, so you may get more than you ask for.
          </Typography.Paragraph>
        </div>
      )}
      {target === "indexing" && count > 1 && (
        <Typography.Paragraph type="secondary" style={{ fontSize: 12 }}>
          The records go back to their cabinet&apos;s unallocated records; Cabinet Assignment
          batches them when you allocate them to indexers.
        </Typography.Paragraph>
      )}
      <Input.TextArea
        placeholder="Optional note (why this needs rework)"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        rows={2}
      />
    </Modal>
  );
}

export default function RecordsManagementReviewTab({ projectId }: { projectId: number }) {
  const qc = useQueryClient();
  const [status, setStatus] = useState<string[]>([]);
  const [filename, setFilename] = useState("");
  const [lotId, setLotId] = useState<number | undefined>(undefined);
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [viewerRecordId, setViewerRecordId] = useState<number | null>(null);
  const [requeueTarget, setRequeueTarget] = useState<"indexing" | "qa" | null>(null);
  const [markOpen, setMarkOpen] = useState(false);
  // Status of each selected record seen, so Mark QA passed can say why it's off.
  const [selectedStatus, setSelectedStatus] = useState<Record<number, string>>({});

  const listParams = { status, filename: filename || undefined, lot_id: lotId };
  const { data, isLoading } = useQuery<RecordListResponse>({
    queryKey: ["project-records", projectId, status, filename, lotId, page],
    queryFn: () =>
      api
        .get(`/projects/${projectId}/records`, {
          params: { ...listParams, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE },
          paramsSerializer: { indexes: null },
        })
        .then((r) => r.data),
  });

  const { data: lots = [] } = useQuery<Lot[]>({
    queryKey: ["lots", projectId],
    queryFn: () => api.get(`/lots/project/${projectId}`).then((r) => r.data),
  });

  // Every record the filters match, across all pages — the whole lot when
  // only a lot is chosen.
  const selectAllMutation = useMutation({
    mutationFn: async () => {
      const all: DocRecord[] = [];
      for (let offset = 0; ; offset += 500) {
        const { data: pageData } = await api.get<RecordListResponse>(`/projects/${projectId}/records`, {
          params: { ...listParams, limit: 500, offset },
          paramsSerializer: { indexes: null },
        });
        all.push(...pageData.items);
        if (pageData.items.length < 500 || all.length >= pageData.total) break;
      }
      return all;
    },
    onSuccess: (all) => {
      setSelectedIds(all.map((r) => r.id));
      setSelectedStatus(Object.fromEntries(all.map((r) => [r.id, r.status])));
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Couldn't select the records")),
  });
  const chosenLot = lots.find((l) => l.id === lotId);

  const invalidateList = () => qc.invalidateQueries({ queryKey: ["project-records", projectId] });

  const requeueMutation = useMutation({
    mutationFn: ({ target, note, batchCount }: { target: "indexing" | "qa"; note: string; batchCount?: number }) =>
      api.post<DocRecord[]>("/records/requeue", {
        record_ids: selectedIds,
        target,
        note: note || undefined,
        batch_count: batchCount,
      }),
    onSuccess: ({ data: records }, { target }) => {
      const batches = new Set(records.map((r) => r.batch_id)).size;
      message.success(
        target === "indexing"
          ? `Sent ${records.length} record(s) back for re-indexing`
          : `Sent ${records.length} record(s) back for QA in ${batches} batch${batches === 1 ? "" : "es"}`,
      );
      setSelectedIds([]);
      setSelectedStatus({});
      setRequeueTarget(null);
      invalidateList();
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Failed to requeue records")),
  });

  const markMutation = useMutation({
    mutationFn: (reason: string) =>
      api.post("/records/mark-qa-passed", { record_ids: selectedIds, reason }),
    onSuccess: () => {
      message.success(`Marked ${selectedIds.length} record(s) QA passed`);
      setSelectedIds([]);
      setSelectedStatus({});
      setMarkOpen(false);
      invalidateList();
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Failed to mark records QA passed")),
  });
  const notMarkable = selectedIds.filter((id) => selectedStatus[id] && !MARKABLE_QA_PASSED.has(selectedStatus[id]));

  const exportMutation = useMutation({
    mutationFn: () =>
      api.post("/records/export", { record_ids: selectedIds }, { responseType: "blob" }),
    onSuccess: (res) => {
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `records_export_${Date.now()}.zip`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Export failed")),
  });

  const columns: ColumnsType<DocRecord> = [
    { title: "ID", dataIndex: "id", width: 70 },
    {
      title: "Filename",
      dataIndex: "original_filename",
      render: (v: string | null, r) => v ?? r.source_identifier ?? `Record #${r.id}`,
    },
    { title: "Status", dataIndex: "status", render: (s: string) => <Tag>{s.replace(/_/g, " ")}</Tag> },
    { title: "Lot", dataIndex: "lot_name", render: (v: string | null | undefined) => v ?? "—" },
    { title: "Indexed By", dataIndex: "indexed_by_name", render: (v: string | null) => v ?? "—" },
    { title: "QA'd By", dataIndex: "qa_by_name", render: (v: string | null) => v ?? "—" },
    {
      title: "",
      key: "actions",
      render: (_: unknown, record: DocRecord) => (
        <Button size="small" onClick={() => setViewerRecordId(record.id)}>
          View
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          placeholder="Search by filename — no need to type the extension"
          allowClear
          style={{ width: 320 }}
          defaultValue={filename}
          onSearch={(v) => { setFilename(v.trim()); setPage(1); }}
          onChange={(e) => {
            // allowClear's (x) button doesn't always fire onSearch — reset
            // immediately once the box is empty rather than waiting on it.
            if (!e.target.value) { setFilename(""); setPage(1); }
          }}
        />
        <Select
          data-lot-filter
          showSearch
          allowClear
          placeholder="Filter by lot"
          style={{ minWidth: 240 }}
          optionFilterProp="label"
          value={lotId}
          onChange={(v: number | undefined) => { setLotId(v); setPage(1); }}
          options={lots
            .filter((l) => l.status !== "cancelled")
            .map((l) => ({ value: l.id, label: `${l.name} · ${l.status.replace(/_/g, " ")}` }))}
        />
        <Select
          mode="multiple"
          placeholder="Filter by status"
          allowClear
          style={{ minWidth: 260 }}
          options={RECORD_STATUS_OPTIONS.map((s) => ({ label: s.replace(/_/g, " "), value: s }))}
          value={status}
          onChange={(v) => { setStatus(v); setPage(1); }}
        />
        <Button
          disabled={selectedIds.length === 0}
          onClick={() => setRequeueTarget("indexing")}
        >
          Requeue → Indexing
        </Button>
        <Button
          disabled={selectedIds.length === 0}
          onClick={() => setRequeueTarget("qa")}
        >
          Requeue → QA
        </Button>
        <Tooltip
          title={notMarkable.length > 0
            ? `Only records waiting for QA (qa pending) or sent back by QA (qa failed) can be marked QA passed — `
              + `${notMarkable.length} selected aren't`
            : "Pass the selected records without a QA review"}
        >
          <Button
            data-mark-qa-passed
            disabled={selectedIds.length === 0 || notMarkable.length > 0}
            onClick={() => setMarkOpen(true)}
          >
            Mark QA passed
          </Button>
        </Tooltip>
        <Button
          disabled={selectedIds.length === 0}
          loading={exportMutation.isPending}
          onClick={() => exportMutation.mutate()}
        >
          Export ZIP
        </Button>
      </Space>

      {(selectedIds.length > 0 || (lotId !== undefined && (data?.total ?? 0) > 0)) && (
        <Space style={{ marginBottom: 8 }} wrap>
          {selectedIds.length > 0 && (
            <Typography.Text type="secondary" data-selected-count>
              {selectedIds.length} record{selectedIds.length === 1 ? "" : "s"} selected
            </Typography.Text>
          )}
          {lotId !== undefined && (data?.total ?? 0) > 0 && (
            <Button
              size="small"
              type="link"
              data-select-lot
              loading={selectAllMutation.isPending}
              onClick={() => selectAllMutation.mutate()}
            >
              Select all {data?.total} {status.length || filename ? "matching records" : "records"} in {chosenLot?.name ?? "this lot"}
            </Button>
          )}
          {selectedIds.length > 0 && (
            <Button size="small" type="link" onClick={() => { setSelectedIds([]); setSelectedStatus({}); }}>
              Clear selection
            </Button>
          )}
        </Space>
      )}

      <Table
        rowKey="id"
        size="small"
        loading={isLoading}
        columns={columns}
        dataSource={data?.items ?? []}
        rowSelection={{
          selectedRowKeys: selectedIds,
          preserveSelectedRowKeys: true,
          onChange: (keys, rows) => {
            setSelectedIds(keys as number[]);
            setSelectedStatus((prev) => {
              const next: Record<number, string> = {};
              for (const k of keys as number[]) if (prev[k]) next[k] = prev[k];
              for (const r of rows) if (r) next[r.id] = r.status;
              return next;
            });
          },
        }}
        pagination={{
          current: page,
          pageSize: PAGE_SIZE,
          total: data?.total ?? 0,
          onChange: setPage,
          showSizeChanger: false,
        }}
      />

      <RecordViewerDrawer recordId={viewerRecordId} onClose={() => setViewerRecordId(null)} />

      {markOpen && (
        <MarkQaPassedModal
          count={selectedIds.length}
          loading={markMutation.isPending}
          onClose={() => setMarkOpen(false)}
          onConfirm={(reason) => markMutation.mutate(reason)}
        />
      )}

      {requeueTarget && (
        <RequeueConfirmModal
          target={requeueTarget}
          count={selectedIds.length}
          loading={requeueMutation.isPending}
          onClose={() => setRequeueTarget(null)}
          onConfirm={(note, batchCount) => requeueMutation.mutate({ target: requeueTarget, note, batchCount })}
        />
      )}
    </div>
  );
}
