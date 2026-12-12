import { useState } from "react";
import { useNavigate } from "react-router";
import { Button, Empty, Modal, Spin, Table, Tooltip } from "antd";
import { useQuery } from "@tanstack/react-query";
import type { ColumnType } from "antd/es/table";
import api from "@shared/api/client";
import LotInspectionReport from "@shared/components/LotInspectionReport";
import CustomerQcResultsReport from "@shared/components/CustomerQcResultsReport";
import PageHeader from "@shared/components/PageHeader";
import StatusDot from "@shared/components/StatusDot";
import InspectionLevelTag from "@shared/components/InspectionLevelTag";
import LotSettingsDrawer from "../components/LotSettingsDrawer";
import LotAssignQcDrawer from "../components/LotAssignQcDrawer";
import type { Lot } from "@shared/types";

interface Props {
  projectId: number;
  role: string;
}

const LOT_STATUS_LABEL: Record<string, string> = {
  draft: "Draft",
  released: "Released",
  qc_in_progress: "QC In Progress",
  awaiting_decision: "Awaiting your decision",
  passed: "Passed",
  failed: "Failed",
  remediation: "Remediation",
};

const LOT_STATUS_FILLED = new Set(["passed"]);

export default function CustomerLotManager({ projectId, role }: Props) {
  const isSupervisor = role === "customer_supervisor";
  const navigate = useNavigate();
  const [settingsLotId, setSettingsLotId] = useState<number | undefined>();
  const [assignLotId, setAssignLotId] = useState<number | undefined>();
  const [reportLotId, setReportLotId] = useState<number | undefined>();
  const [qcReportLotId, setQcReportLotId] = useState<number | undefined>();

  const { data: lots = [], isLoading: lotLoading } = useQuery<Lot[]>({
    queryKey: ["customer-lots", projectId],
    queryFn: () => api.get(`/lots/project/${projectId}`).then((r) => r.data),
    refetchInterval: 15_000,
  });

  const visibleLots = lots.filter((l) =>
    ["released", "qc_in_progress", "awaiting_decision", "passed", "failed", "remediation"].includes(l.status)
  );

  const columns: ColumnType<Lot>[] = [
    { title: "ID", dataIndex: "id", width: 60 },
    { title: "Name", dataIndex: "name" },
    {
      title: "Status",
      dataIndex: "status",
      render: (s: string) => (
        <StatusDot filled={LOT_STATUS_FILLED.has(s)} label={LOT_STATUS_LABEL[s] ?? s.replace(/_/g, " ")} />
      ),
    },
    {
      title: "Inspection level",
      key: "inspection_level",
      // Once sampled, the level that sample was drawn under; before, the
      // level the digitizing supervisor set for the lot.
      render: (_: unknown, row: Lot) => <InspectionLevelTag level={row.aql_status_snapshot ?? row.inspection_level} />,
    },
    {
      title: "Sample",
      dataIndex: "sample_rate",
      render: (v: number | null, row: Lot) =>
        v !== null
          ? `${(v * 100).toFixed(0)}% (${row.sample_size} records)`
          : "—",
    },
    {
      title: "Accuracy",
      dataIndex: "accuracy_rate",
      render: (v: number | null) =>
        v !== null ? (
          <StatusDot filled={v >= 0.9} label={`${(v * 100).toFixed(1)}%`} />
        ) : "—",
    },
    ...(isSupervisor
      ? [{
          title: "",
          key: "action",
          render: (_: unknown, lot: Lot) => (
            <>
              {lot.status === "awaiting_decision" ? (
                <Button
                  size="small"
                  type="primary"
                  onClick={() => navigate(`/lots/${lot.id}/review`)}
                  style={{ marginRight: 8 }}
                >
                  Review &amp; decide
                </Button>
              ) : ["passed", "failed", "remediation"].includes(lot.status) && lot.sample_size !== null ? (
                <Button size="small" onClick={() => navigate(`/lots/${lot.id}/review`)} style={{ marginRight: 8 }}>
                  QC results
                </Button>
              ) : null}
              {/* Once a QC round is decided (this one, or an earlier round of
                  a resubmitted lot): the report of the customer's QC. */}
              {(["passed", "failed", "remediation"].includes(lot.status) || (lot.qc_round ?? 1) > 1) && (
                <Button
                  size="small"
                  onClick={() => setQcReportLotId(lot.id)}
                  style={{ marginRight: 8 }}
                  data-qc-report-lot={lot.id}
                >
                  QC report
                </Button>
              )}
              <Button size="small" onClick={() => setReportLotId(lot.id)} style={{ marginRight: 8 }}>
                Inspection report
              </Button>
              <Button size="small" onClick={() => setSettingsLotId(lot.id)} style={{ marginRight: 8 }}>
                Settings
              </Button>
              <Tooltip title={lot.status === "released" ? "Apply a sample first" : undefined}>
                <Button
                  size="small"
                  disabled={lot.status === "released"}
                  onClick={() => setAssignLotId(lot.id)}
                >
                  Assign to QC
                </Button>
              </Tooltip>
            </>
          ),
        }]
      : []),
  ];

  return (
    <div>
      <PageHeader title="Lots" />

      {lotLoading ? (
        <Spin />
      ) : visibleLots.length === 0 ? (
        <Empty description="No lots released to your organisation yet" />
      ) : (
        <Table
          rowKey="id"
          columns={columns}
          dataSource={visibleLots}
          size="middle"
          pagination={{ defaultPageSize: 20 }}
        />
      )}

      <LotSettingsDrawer
        lotId={settingsLotId}
        projectId={projectId}
        isSupervisor={isSupervisor}
        onClose={() => setSettingsLotId(undefined)}
      />
      {/* The digitizing supervisor's outgoing ISO 2859-1 inspection, handed
          over with the lot — see LotInspectionReport. */}
      <Modal
        title="Outgoing Inspection Report"
        open={reportLotId !== undefined}
        onCancel={() => setReportLotId(undefined)}
        footer={null}
        width={960}
        destroyOnClose
      >
        {reportLotId !== undefined && <LotInspectionReport lotId={reportLotId} />}
      </Modal>
      {/* The report of the customer's own QC of the lot — see
          CustomerQcResultsReport. */}
      <Modal
        title="QC Inspection Report"
        open={qcReportLotId !== undefined}
        onCancel={() => setQcReportLotId(undefined)}
        footer={null}
        width={960}
        destroyOnClose
      >
        {qcReportLotId !== undefined && <CustomerQcResultsReport lotId={qcReportLotId} audience="customer" />}
      </Modal>
      <LotAssignQcDrawer
        lotId={assignLotId}
        projectId={projectId}
        onClose={() => setAssignLotId(undefined)}
      />
    </div>
  );
}
