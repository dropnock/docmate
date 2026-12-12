import {
  Alert, Button, Card, Col, Empty, Input, InputNumber, Modal, Row, Select, Spin,
  Table, Tag, Typography, message,
} from "antd";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ColumnType } from "antd/es/table";
import api from "@shared/api/client";
import { formatApiError } from "@shared/api/errors";
import { useCabinets } from "@shared/hooks/useCabinets";
import { useDocumentTypes } from "@shared/hooks/useDocumentTypes";
import { useAvailableStaff } from "@shared/hooks/useAvailableStaff";
import type { Batch, CabinetRecord, Shift } from "@shared/types";
import UnassignedRecordsCard from "../components/UnassignedRecordsCard";

interface Props {
  projectId: number;
}

const BATCH_STATUS_COLOR: Record<string, string> = {
  indexing: "processing",
  qa_review: "warning",
  complete: "success",
  draft: "default",
};

export default function CabinetAssignment({ projectId }: Props) {
  const qc = useQueryClient();
  const [selectedShift, setSelectedShift] = useState<number | undefined>();
  const [selectedDocType, setSelectedDocType] = useState<number | undefined>();
  const [agentAllocations, setAgentAllocations] = useState<Record<number, number>>({});
  const [qaAssign, setQaAssign] = useState<Record<number, number>>({});
  // The complete batch whose Send back to QA dialog is open, and its note.
  const [sendBack, setSendBack] = useState<Batch | null>(null);
  const [sendBackNote, setSendBackNote] = useState("");
  // Batches table filters: id or name text, and statuses.
  const [batchSearch, setBatchSearch] = useState("");
  const [batchStatuses, setBatchStatuses] = useState<string[]>([]);

  // One cabinet per project — auto-load
  const { data: cabinets = [], isLoading: cabLoading } = useCabinets(projectId);
  const cabinet = cabinets[0];

  const { data: shifts = [] } = useQuery<Shift[]>({
    queryKey: ["project-shifts", projectId],
    queryFn: () => api.get(`/projects/${projectId}/shifts`).then((r) => r.data),
  });

  const { data: docTypes = [] } = useDocumentTypes(projectId);

  const { data: records = [], isLoading: recLoading } = useQuery<CabinetRecord[]>({
    // Held records are left out — they mustn't be allocated (see UnassignedRecordsCard).
    queryKey: ["cabinet-records", cabinet?.id, "pending", "not-held"],
    queryFn: () =>
      api
        .get(`/cabinets/${cabinet!.id}/records`, { params: { status: "pending", exclude_held: true } })
        .then((r) => r.data),
    enabled: !!cabinet,
  });

  const { data: staff = [] } = useAvailableStaff(projectId, selectedShift);

  const indexerStaff = staff.filter((s) => s.shift_role === "indexer");
  const qaStaff = staff.filter((s) => s.shift_role === "qa");

  const { data: allBatches = [], isLoading: batchLoading } = useQuery<Batch[]>({
    queryKey: ["project-batches", projectId],
    queryFn: () => api.get(`/projects/${projectId}/batches`).then((r) => r.data),
    enabled: !!cabinet,
    refetchInterval: 15_000,
  });

  // Only show batches that belong to this project's cabinet
  const batches = allBatches.filter((b) => b.cabinet_id === cabinet?.id);
  // QA work nobody has been given never moves on its own, and a lot waiting
  // on these records can't be released or resubmitted until it does.
  const awaitingQaAssignment = batches.filter((b) => (b.unassigned_qa_count ?? 0) > 0);
  const awaitingQaRecords = awaitingQaAssignment.reduce((n, b) => n + (b.unassigned_qa_count ?? 0), 0);

  const batchStatusOptions = [...new Set(batches.map((b) => b.status))].sort().map((st) => ({
    label: st.replace(/_/g, " "),
    value: st,
  }));
  // "32" or "#32" matches batch 32 by id, and any name containing "32".
  const search = batchSearch.trim().toLowerCase();
  const searchId = /^#?\d+$/.test(search) ? Number(search.replace("#", "")) : null;
  const filteredBatches = batches.filter(
    (b) =>
      (batchStatuses.length === 0 || batchStatuses.includes(b.status))
      && (!search || b.id === searchId || b.name.toLowerCase().includes(search)),
  );

  const createBatchesMutation = useMutation({
    mutationFn: async () => {
      if (!cabinet || !selectedDocType) throw new Error("Select a document type");
      const pendingRecords = records.filter((r) => r.status === "pending");
      if (!pendingRecords.length) throw new Error("No pending records");

      const staffWithAlloc = indexerStaff.filter((s) => (agentAllocations[s.id] ?? 0) > 0);
      if (!staffWithAlloc.length) throw new Error("Set allocation counts for at least one agent");

      // Slicing is sequential/stateful (each agent's chunk continues where the
      // last left off), so build the {agent, slice} pairs synchronously first —
      // then fire all batch-creation requests in parallel instead of awaiting
      // them one at a time.
      let offset = 0;
      const pairs: { agent: typeof staffWithAlloc[number]; slice: typeof pendingRecords }[] = [];
      for (const agent of staffWithAlloc) {
        const count = agentAllocations[agent.id] ?? 0;
        const slice = pendingRecords.slice(offset, offset + count);
        if (slice.length) pairs.push({ agent, slice });
        offset += count;
      }

      const results = await Promise.allSettled(
        pairs.map(({ agent, slice }) =>
          api.post(`/cabinets/${cabinet.id}/batches`, {
            project_id: projectId,
            document_type_id: selectedDocType,
            record_ids: slice.map((r) => r.id),
            agent_id: agent.id,
          })
        )
      );
      const succeeded = results.filter((r) => r.status === "fulfilled").length;
      const failed = results.length - succeeded;
      return { succeeded, failed };
    },
    onSuccess: ({ succeeded, failed }) => {
      if (succeeded > 0) {
        message.success(`${succeeded} batch${succeeded > 1 ? "es" : ""} created`);
        qc.invalidateQueries({ queryKey: ["cabinet-records", cabinet?.id] });
        qc.invalidateQueries({ queryKey: ["project-batches", projectId] });
        setAgentAllocations({});
      }
      if (failed > 0) {
        message.error(`${failed} batch${failed > 1 ? "es" : ""} failed to create`);
      }
    },
    onError: (e: Error) => message.error(e.message || "Failed to create batches"),
  });

  const assignQaMutation = useMutation({
    mutationFn: ({ batchId, agentId }: { batchId: number; agentId: number }) =>
      api
        .patch<{ assigned_count: number }>(`/cabinets/batches/${batchId}/assign-qa`, { agent_id: agentId })
        .then((r) => r.data),
    onSuccess: (data, { batchId }) => {
      message.success(`${data.assigned_count} QA task${data.assigned_count === 1 ? "" : "s"} assigned`);
      setQaAssign(({ [batchId]: _, ...rest }) => rest);
      qc.invalidateQueries({ queryKey: ["project-batches", projectId] });
    },
    onError: (e) => message.error(formatApiError(e, "Failed to assign QA agent")),
  });

  const sendBackMutation = useMutation({
    mutationFn: ({ batchId, note }: { batchId: number; note: string }) =>
      api
        .post<{ sent_back_count: number }>(`/cabinets/batches/${batchId}/send-back-to-qa`, { note })
        .then((r) => r.data),
    onSuccess: (data) => {
      message.success(
        `${data.sent_back_count} record${data.sent_back_count === 1 ? "" : "s"} sent back to QA — assign a QA agent to start the round`,
      );
      setSendBack(null);
      setSendBackNote("");
      qc.invalidateQueries({ queryKey: ["project-batches", projectId] });
    },
    onError: (e) => message.error(formatApiError(e, "Couldn't send the batch back to QA")),
  });

  const pendingCount = records.filter((r) => r.status === "pending").length;
  const totalAllocated = Object.values(agentAllocations).reduce((s, n) => s + n, 0);

  if (cabLoading) return <Spin />;

  if (!cabinet) {
    return <Empty description="No cabinet found for this project." />;
  }

  const batchColumns: ColumnType<Batch>[] = [
    { title: "ID", dataIndex: "id", width: 70 },
    { title: "Name", dataIndex: "name" },
    { title: "Type", dataIndex: "batch_type", render: (v) => <Tag>{v ?? "indexing"}</Tag> },
    {
      title: "Indexer",
      dataIndex: "indexer_name",
      render: (v: string | null) => v ?? <Typography.Text type="secondary">Unassigned</Typography.Text>,
    },
    {
      title: "QA Agent",
      dataIndex: "qa_agent_name",
      render: (v: string | null, batch: Batch) => (
        <>
          {v ?? (batch.status === "qa_review" && !batch.unassigned_qa_count
            ? <Typography.Text type="secondary">Unassigned</Typography.Text>
            : null)}
          {(batch.unassigned_qa_count ?? 0) > 0 && (
            <Tag color="warning" style={{ marginLeft: v ? 8 : 0 }} data-awaiting-qa>
              {batch.unassigned_qa_count} awaiting QA assignment
            </Tag>
          )}
        </>
      ),
    },
    {
      title: "Status",
      dataIndex: "status",
      render: (s: string) => (
        <Tag color={BATCH_STATUS_COLOR[s] ?? "default"}>{s.replace(/_/g, " ")}</Tag>
      ),
    },
    {
      title: "QA",
      key: "qa",
      render: (_: unknown, batch: Batch) =>
        batch.status === "qa_review" ? (
          <Row gutter={8}>
            <Col>
              <Select
                size="small"
                placeholder="QA agent"
                style={{ width: 160 }}
                options={qaStaff.map((s) => ({ label: s.full_name, value: s.id }))}
                value={qaAssign[batch.id]}
                onChange={(v) => setQaAssign((prev) => ({ ...prev, [batch.id]: v }))}
              />
            </Col>
            <Col>
              <Button
                size="small"
                type="primary"
                disabled={!qaAssign[batch.id]}
                loading={assignQaMutation.isPending}
                onClick={() =>
                  assignQaMutation.mutate({ batchId: batch.id, agentId: qaAssign[batch.id] })
                }
              >
                {batch.qa_agent_name ? "Reassign" : "Assign"}
              </Button>
            </Col>
          </Row>
        ) : batch.status === "complete" && (batch.batch_type ?? "indexing") === "indexing" ? (
          <Button
            size="small"
            onClick={() => {
              setSendBack(batch);
              setSendBackNote("");
            }}
            data-send-back-to-qa={batch.id}
          >
            Send back to QA
          </Button>
        ) : null,
    },
  ];

  return (
    <div>
      <Row justify="space-between" align="middle" style={{ marginBottom: 16 }}>
        <Col>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Cabinet Assignment — {cabinet.name}
          </Typography.Title>
        </Col>
      </Row>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col>
          <Select
            placeholder="Select shift"
            style={{ width: 200 }}
            options={shifts.map((s) => ({ label: s.name, value: s.id }))}
            onChange={setSelectedShift}
            value={selectedShift}
          />
        </Col>
        <Col>
          <Select
            placeholder="Document type"
            style={{ width: 220 }}
            options={docTypes.map((d) => ({ label: d.name, value: d.id }))}
            onChange={setSelectedDocType}
            value={selectedDocType}
          />
        </Col>
      </Row>

      <UnassignedRecordsCard
        projectId={projectId}
        cabinetId={cabinet.id}
        available={records.filter((r) => r.status === "pending")}
        loading={recLoading}
      />

      {recLoading ? (
        <Spin />
      ) : (
        <>
          {pendingCount > 0 && indexerStaff.length > 0 && (
            <Card
              title={`Allocate ${pendingCount} pending records to indexers`}
              style={{ marginBottom: 16 }}
              extra={
                <Button
                  type="primary"
                  loading={createBatchesMutation.isPending}
                  disabled={!selectedDocType || totalAllocated === 0}
                  onClick={() => createBatchesMutation.mutate()}
                >
                  Create Batches ({totalAllocated} / {pendingCount} allocated)
                </Button>
              }
            >
              <Row gutter={16}>
                {indexerStaff.map((agent) => (
                  <Col key={agent.id} xs={12} sm={8} md={6} style={{ marginBottom: 8 }}>
                    <Typography.Text>{agent.full_name}</Typography.Text>
                    <InputNumber
                      min={0}
                      max={pendingCount}
                      value={agentAllocations[agent.id] ?? 0}
                      onChange={(v) =>
                        setAgentAllocations((prev) => ({ ...prev, [agent.id]: v ?? 0 }))
                      }
                      style={{ width: "100%", marginTop: 4 }}
                    />
                  </Col>
                ))}
              </Row>
            </Card>
          )}

          {pendingCount > 0 && !!selectedShift && indexerStaff.length === 0 && (
            <Empty description="No staff currently bucketed as Indexer for this shift" style={{ marginBottom: 16 }} />
          )}

          {pendingCount === 0 && staff.length === 0 && !selectedShift && (
            <Empty description="Select a shift to see available agents" />
          )}

          <Modal
            open={!!sendBack}
            title={sendBack ? `Send "${sendBack.name}" back to QA?` : undefined}
            okText="Send back to QA"
            okButtonProps={{ disabled: !sendBackNote.trim(), loading: sendBackMutation.isPending }}
            onOk={() => sendBack && sendBackMutation.mutate({ batchId: sendBack.id, note: sendBackNote.trim() })}
            onCancel={() => setSendBack(null)}
            destroyOnHidden
          >
            <Typography.Paragraph>
              Every QA-passed record in this batch goes back to QA for another review. The batch returns to
              QA review, and you assign a QA agent as usual. It completes again when they pass every record.
            </Typography.Paragraph>
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 12 }}
              message="If any of these records are in a draft lot, its passed inspection no longer counts — inspect the lot again once QA is done. Records in a lot that has gone to the customer can't be sent back."
            />
            <Input.TextArea
              rows={3}
              maxLength={2000}
              showCount
              autoFocus
              placeholder="Why does it need another look? The QA agent sees this on each record."
              value={sendBackNote}
              onChange={(e) => setSendBackNote(e.target.value)}
              data-send-back-note
            />
          </Modal>

          <Card
            title="Batches"
            extra={batches.length > 0 && (
              <div style={{ display: "flex", gap: 8 }}>
                <Input
                  allowClear
                  data-batch-search
                  placeholder="ID or name"
                  style={{ width: 200 }}
                  value={batchSearch}
                  onChange={(e) => setBatchSearch(e.target.value)}
                />
                <Select
                  mode="multiple"
                  allowClear
                  data-batch-status-filter
                  placeholder="Status"
                  style={{ minWidth: 180 }}
                  maxTagCount="responsive"
                  options={batchStatusOptions}
                  value={batchStatuses}
                  onChange={setBatchStatuses}
                />
              </div>
            )}
          >
            {batchLoading ? (
              <Spin />
            ) : batches.length === 0 ? (
              <Empty description="No batches yet for this cabinet" />
            ) : (
              <>
              {awaitingQaAssignment.length > 0 && (
                <Alert
                  type="warning"
                  showIcon
                  style={{ marginBottom: 12 }}
                  data-awaiting-qa-alert
                  message={`${awaitingQaRecords} record(s) are waiting for a QA agent`}
                  description={
                    <>
                      Nothing moves these records until you assign a QA agent in the QA column. A lot that holds them
                      can't be released or resubmitted until they pass QA.
                      {" "}Batches: {awaitingQaAssignment.slice(0, 8).map((b) => `${b.name} (${b.unassigned_qa_count})`).join(", ")}
                      {awaitingQaAssignment.length > 8 && `, and ${awaitingQaAssignment.length - 8} more`}.
                    </>
                  }
                />
              )}
              <Table
                rowKey="id"
                size="small"
                dataSource={filteredBatches}
                pagination={false}
                locale={{ emptyText: <Empty description="No batches match the filter" /> }}
                columns={batchColumns}
                scroll={{ x: "max-content" }}
              />
              </>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
