import { Card, Empty, Select, Space, Spin, Typography } from "antd";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import api from "@shared/api/client";
import RecordHistoryTabs from "@shared/components/RecordHistoryTabs";
import type { Batch, DocRecord } from "@shared/types";

interface Props {
  projectId: number;
}

const RECORD_STATUS_COLOR: Record<string, string> = {
  pending: "Pending",
  indexing: "Indexing",
  indexed: "Indexed",
  qa_pending: "QA pending",
  qa_passed: "QA passed",
  qa_failed: "QA failed",
  qc_pending: "QC pending",
  qc_passed: "QC passed",
  qc_failed: "QC failed",
  disqualified: "Disqualified",
  withdrawn: "Withdrawn",
  ineligible: "Ineligible",
  excluded: "Excluded",
  lapsed: "Lapsed",
  illegible: "Illegible",
};

function recordLabel(record: DocRecord) {
  const fileName = record.file_reference?.split("/").pop();
  const status = RECORD_STATUS_COLOR[record.status] ?? record.status.replace(/_/g, " ");
  return fileName ? `#${record.id} - ${status} - ${fileName}` : `#${record.id} - ${status}`;
}

export default function RecordHistory({ projectId }: Props) {
  const [batchId, setBatchId] = useState<number | null>(null);
  const [recordId, setRecordId] = useState<number | null>(null);

  const { data: batches = [], isLoading: batchesLoading } = useQuery<Batch[]>({
    queryKey: ["batches", projectId],
    queryFn: () => api.get(`/projects/${projectId}/batches`).then((r) => r.data),
  });

  const { data: records = [], isLoading: recordsLoading } = useQuery<DocRecord[]>({
    queryKey: ["records", batchId],
    queryFn: () => api.get(`/batches/${batchId}/records`).then((r) => r.data),
    enabled: !!batchId,
  });



  return (
    <div>
      <Typography.Title level={4}>Record History</Typography.Title>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          placeholder="Select batch"
          style={{ width: 260 }}
          loading={batchesLoading}
          value={batchId}
          options={batches.map((b) => ({
            value: b.id,
            label: `${b.name} (${b.status.replace(/_/g, " ")})`,
          }))}
          onChange={(nextBatchId) => {
            setBatchId(nextBatchId);
            setRecordId(null);
          }}
        />
        <Select
          showSearch
          placeholder="Select record"
          style={{ width: 360 }}
          loading={recordsLoading}
          value={recordId}
          disabled={!batchId}
          optionFilterProp="label"
          options={records.map((record) => ({
            value: record.id,
            label: recordLabel(record),
          }))}
          onChange={setRecordId}
        />
      </Space>

      {!batchId ? (
        <Empty description="Select a batch to choose a record" />
      ) : recordsLoading ? (
        <Spin />
      ) : !recordId ? (
        <Empty description="Select a record to view its audit trail and versions" />
      ) : (
        <Card>
          <Typography.Title level={5}>Record #{recordId}</Typography.Title>
          <RecordHistoryTabs recordId={recordId} />
        </Card>
      )}
    </div>
  );
}
