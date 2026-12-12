import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import {
  Alert, Button, Card, Col, Descriptions, Drawer, Form, InputNumber, Row,
  Segmented, Select, Slider, Space, Spin, Table, Tag, Typography, message,
} from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formatApiError } from "@shared/api/errors";
import { aqlConfigKey, getAqlConfig, getClassPlanPreview, updateAqlConfig } from "@shared/api/aql";
import { applySample, getQcFieldResults, lotDetailKey, getLot, sendForRemediation } from "@shared/api/lots";
import IdentifierWarning from "@shared/components/IdentifierWarning";
import LotHistory from "@shared/components/LotHistory";
import LotQcRounds from "@shared/components/LotQcRounds";
import StatusDot from "@shared/components/StatusDot";
import InspectionLevelTag from "@shared/components/InspectionLevelTag";
import type { AQLConfig, ErrorType, FieldResultSummary, InspectionLevel } from "@shared/types";
import {
  AQL_OPTIONS, CRITICAL_AQL_OPTIONS as CRITICAL_OPTIONS, ClassResultsTable, DEFAULT_ERROR_CLASSES, ERROR_TYPES,
  ERROR_TYPE_LABEL, GENERAL_LEVEL_OPTIONS, SEVERITIES, SEVERITY, ZERO_TOLERANCE as ZERO,
} from "@shared/components/DefectClasses";

type ConfigForm = Omit<AQLConfig, "critical_aql"> & { critical_aql: number | typeof ZERO };

const toForm = (c: AQLConfig): ConfigForm => ({ ...c, critical_aql: c.critical_aql ?? ZERO });
const fromForm = (v: Partial<ConfigForm>): Partial<AQLConfig> => {
  // general_level is the digitizing entity's to set; the API refuses it here.
  // So is qc_agents_can_edit.
  const { critical_aql, normal_aql: _legacy, general_level: _level, qc_agents_can_edit: _edit, ...rest } = v;
  void _legacy;
  void _level;
  void _edit;
  return { ...rest, ...(critical_aql === undefined ? {} : { critical_aql: critical_aql === ZERO ? null : critical_aql }) };
};

interface Props {
  lotId: number | undefined;
  projectId: number;
  isSupervisor: boolean;
  onClose: () => void;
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

export default function LotSettingsDrawer({ lotId, projectId, isSupervisor, onClose }: Props) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [configForm] = Form.useForm<ConfigForm>();
  const [manualRate, setManualRate] = useState<number>(10);
  // The customer supervisor's choice of inspection level for this lot's
  // sample; null keeps the level the digitizing supervisor set.
  const [sampleLevel, setSampleLevel] = useState<InspectionLevel | null>(null);
  useEffect(() => setSampleLevel(null), [lotId]);

  const { data: lotDetail } = useQuery({
    queryKey: lotDetailKey(lotId),
    queryFn: () => getLot(lotId as number),
    enabled: !!lotId,
    refetchInterval: 10_000,
  });

  const { data: aqlConfig } = useQuery({
    queryKey: aqlConfigKey(projectId),
    queryFn: () => getAqlConfig(projectId),
    enabled: !!lotId,
  });

  useEffect(() => {
    if (aqlConfig) configForm.setFieldsValue(toForm({ ...aqlConfig, error_classes: { ...DEFAULT_ERROR_CLASSES, ...aqlConfig.error_classes } }));
  }, [aqlConfig, configForm]);

  const totalRecords = lotDetail?.records.length ?? 0;
  const isIso = aqlConfig?.sampling_mode === "iso";
  const notYetSampled = lotDetail?.status === "released";

  // The level the digitizing supervisor set for this lot; lots inspected
  // before levels were set per lot fall back to the project's suggestion.
  const lotLevel = lotDetail?.inspection_level ?? aqlConfig?.current_status ?? "normal";
  const chosenLevel: InspectionLevel = sampleLevel ?? lotLevel;
  const overridden = chosenLevel !== lotLevel;

  const classAqls = aqlConfig
    ? { critical: aqlConfig.critical_aql, major: aqlConfig.major_aql, minor: aqlConfig.minor_aql }
    : undefined;
  const { data: preview } = useQuery({
    queryKey: ["class-plan-preview", totalRecords, classAqls, chosenLevel, aqlConfig?.general_level],
    queryFn: () => getClassPlanPreview(totalRecords, classAqls!, chosenLevel, aqlConfig!.general_level),
    enabled: !!lotDetail && notYetSampled && isIso && totalRecords > 0 && !!classAqls,
  });

  const { data: fieldResults } = useQuery({
    queryKey: ["qc-field-results", lotId],
    queryFn: () => getQcFieldResults(lotId as number),
    enabled: !!lotId && isIso && !notYetSampled,
    refetchInterval: 10_000,
  });

  const saveConfigMutation = useMutation({
    mutationFn: (values: Partial<AQLConfig>) => updateAqlConfig(projectId, values),
    onSuccess: () => {
      message.success("AQL configuration saved");
      qc.invalidateQueries({ queryKey: aqlConfigKey(projectId) });
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Failed to save AQL configuration")),
  });

  const applySampleMutation = useMutation({
    mutationFn: ({ rate, level }: { rate?: number; level?: InspectionLevel }) =>
      applySample(lotId as number, rate, level),
    onSuccess: () => {
      message.success("Sample applied — records selected for QC");
      qc.invalidateQueries({ queryKey: lotDetailKey(lotId) });
      qc.invalidateQueries({ queryKey: ["customer-lots", projectId] });
    },
    onError: (e: unknown) => message.error(formatApiError(e, "Failed to apply sample")),
  });

  const remediationMutation = useMutation({
    mutationFn: () => sendForRemediation(lotId as number),
    onSuccess: () => {
      message.success("Lot sent for remediation");
      qc.invalidateQueries({ queryKey: lotDetailKey(lotId) });
      qc.invalidateQueries({ queryKey: ["customer-lots", projectId] });
    },
    onError: () => message.error("Failed to send for remediation"),
  });

  const sampledRecordIds = new Set((lotDetail?.records ?? []).filter((r) => r.is_sampled).map((r) => r.record_id));

  return (
    <Drawer
      title={lotDetail ? `Lot Settings: ${lotDetail.name}` : "Lot Settings"}
      open={!!lotId}
      onClose={onClose}
      width={680}
    >
      {!lotDetail ? (
        <Spin />
      ) : (
        <>
          <Row gutter={8} align="middle" style={{ marginBottom: 16 }}>
            <Col>
              <StatusDot
                filled={LOT_STATUS_FILLED.has(lotDetail.status)}
                label={LOT_STATUS_LABEL[lotDetail.status] ?? lotDetail.status.replace(/_/g, " ")}
              />
            </Col>
            {lotDetail.accuracy_rate !== null && (
              <Col>
                <Typography.Text strong>
                  Accuracy: {(lotDetail.accuracy_rate * 100).toFixed(1)}%
                </Typography.Text>
              </Col>
            )}
          </Row>

          {lotDetail.status === "awaiting_decision" && (
            <Alert
              type="info"
              style={{ marginBottom: 16 }}
              message="Every sampled record has been reviewed. Check the defects and confirm the lot's result."
              action={
                isSupervisor && (
                  <Button type="primary" size="small" onClick={() => navigate(`/lots/${lotDetail.id}/review`)}>
                    Review &amp; decide
                  </Button>
                )
              }
            />
          )}

          {lotDetail.status === "failed" && (
            <Alert
              type="error"
              style={{ marginBottom: 16 }}
              message={
                isIso && fieldResults?.classes
                  ? `Lot failed QC — ${SEVERITIES.filter((s) => fieldResults.classes![s].accepted === false)
                      .map((s) => SEVERITY[s].label.toLowerCase())
                      .join(" and ")} non-conformities reached the rejection number.`
                  : isIso && fieldResults
                  ? fieldResults.any_critical_defect
                    ? "Lot failed QC — a critical field defect was found."
                    : `Lot failed QC — ${fieldResults.non_critical_defect_total} defect(s) found, exceeding the acceptance number (${fieldResults.acceptance_number}).`
                  : lotDetail.accuracy_rate !== null
                    ? `Lot failed QC (${(lotDetail.accuracy_rate * 100).toFixed(1)}% accuracy — threshold 90%)`
                    : "Lot failed QC."
              }
              action={
                <Button
                  danger
                  size="small"
                  loading={remediationMutation.isPending}
                  onClick={() => remediationMutation.mutate()}
                >
                  Send for Remediation
                </Button>
              }
            />
          )}

          <Card title="AQL Configuration (ISO 2859-1)" style={{ marginBottom: 16 }}>
            {!aqlConfig ? (
              <Spin size="small" />
            ) : (
              <>
                <Descriptions size="small" column={2} bordered style={{ marginBottom: 16 }}>
                  <Descriptions.Item label="Suggested level for next lot" span={2}>
                    <InspectionLevelTag level={aqlConfig.current_status} />
                  </Descriptions.Item>
                  <Descriptions.Item label="Consecutive Passes">{aqlConfig.consecutive_passes}</Descriptions.Item>
                  <Descriptions.Item label="Consecutive Failures">{aqlConfig.consecutive_failures}</Descriptions.Item>
                </Descriptions>

                <Form
                  form={configForm}
                  layout="vertical"
                  disabled={!isSupervisor}
                  onFinish={(values) => saveConfigMutation.mutate(fromForm(values))}
                >
                  <Form.Item name="sampling_mode" label="Sampling Method">
                    <Segmented
                      options={[
                        { label: "ISO 2859-1 (computed)", value: "iso" },
                        { label: "Manual rate", value: "manual" },
                      ]}
                    />
                  </Form.Item>
                  <Typography.Text strong>Quality requirement per class (AQL %)</Typography.Text>
                  <Typography.Paragraph type="secondary" style={{ marginBottom: 8 }}>
                    Each defective field is one non-conformity of a class. One sample is drawn per lot, at the size
                    the strictest class needs; the lot is accepted only when every class stays within its
                    acceptance number. Used for the digitizing supervisor's inspection and for your QC.
                  </Typography.Paragraph>
                  <Row gutter={12}>
                    <Col span={8}>
                      <Form.Item
                        name="critical_aql"
                        label={<span><Tag color={SEVERITY.critical.color}>Critical</Tag></span>}
                        tooltip="Errors in identifier fields. Zero tolerance rejects the lot on any one. A very small AQL can make the sample much larger."
                      >
                        <Select options={CRITICAL_OPTIONS} />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item name="major_aql" label={<Tag color={SEVERITY.major.color}>Major</Tag>}>
                        <Select options={AQL_OPTIONS} />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item name="minor_aql" label={<Tag color={SEVERITY.minor.color}>Minor</Tag>}>
                        <Select options={AQL_OPTIONS} />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item
                    label="Classification agreement"
                    tooltip="How each kind of error on an ordinary field is classed. Any error on an identifier field is critical."
                  >
                    <Space direction="vertical" size={6}>
                      {ERROR_TYPES.map((t) => (
                        <Space key={t.value}>
                          <Typography.Text style={{ display: "inline-block", width: 150 }}>
                            {ERROR_TYPE_LABEL[t.value]}
                          </Typography.Text>
                          <Form.Item name={["error_classes", t.value]} noStyle>
                            <Segmented
                              size="small"
                              options={[
                                { label: "Major", value: "major" },
                                { label: "Minor", value: "minor" },
                              ]}
                            />
                          </Form.Item>
                        </Space>
                      ))}
                      <Typography.Text type="secondary">Identifier fields: any error is critical.</Typography.Text>
                    </Space>
                  </Form.Item>
                  <Form.Item
                    label="General inspection level"
                    tooltip="ISO 2859-1 Table 1 column that turns a lot's size into its sample size code letter. II is the standard's default; III draws larger samples (e.g. a 1,000-record lot is code K instead of J), I smaller ones. Set by the digitization team in the project's settings; you're notified when it changes."
                  >
                    <Typography.Text data-general-level={aqlConfig.general_level}>
                      <strong>
                        {GENERAL_LEVEL_OPTIONS.find((o) => o.value === aqlConfig.general_level)?.label
                          ?? aqlConfig.general_level}
                      </strong>
                      <Typography.Text type="secondary"> · set by the digitization team</Typography.Text>
                    </Typography.Text>
                  </Form.Item>
                  <Form.Item
                    label="QC reviewers may correct data"
                    tooltip="When on, your QC reviewers can correct a record's data while reviewing it. Each correction is recorded under the reviewer's name, shown to you when you review the lot (you may still rule the field non-conforming), and listed in the QC report. Set by the digitization team in the project's settings; you're notified when it changes."
                  >
                    <Typography.Text data-qc-agents-can-edit={String(!!aqlConfig.qc_agents_can_edit)}>
                      <strong>{aqlConfig.qc_agents_can_edit ? "Yes" : "No"}</strong>
                      <Typography.Text type="secondary"> · set by the digitization team</Typography.Text>
                    </Typography.Text>
                  </Form.Item>
                  <Row gutter={12}>
                    <Col span={12}>
                      <Form.Item name="passes_to_reduce" label="Passes to Reduce" tooltip="Consecutive accepted lots after which the suggested level moves from tightened back to normal, and from normal to reduced. Only a lot's first QC round counts. The digitizing supervisor sets each lot's level.">
                        <InputNumber min={1} style={{ width: "100%" }} />
                      </Form.Item>
                    </Col>
                    <Col span={12}>
                      <Form.Item name="failures_to_tighten" label="Failures to Tighten" tooltip="Consecutive rejected lots after which the suggested level moves from normal to tightened. Under reduced inspection, any rejected lot suggests normal again.">
                        <InputNumber min={1} style={{ width: "100%" }} />
                      </Form.Item>
                    </Col>
                  </Row>
                  {isSupervisor && (
                    <Button type="primary" htmlType="submit" loading={saveConfigMutation.isPending}>
                      Save Configuration
                    </Button>
                  )}
                </Form>
              </>
            )}
          </Card>

          <Card title="Sample" style={{ marginBottom: 16 }}>
            <Typography.Text>
              Total records in lot: <strong>{totalRecords}</strong>
            </Typography.Text>

            {notYetSampled && (
              <div style={{ marginTop: 12 }}>
                <IdentifierWarning types={lotDetail.document_types_without_identifiers} />
              </div>
            )}
            {notYetSampled ? (
              isIso ? (
                <div style={{ marginTop: 12 }}>
                  {preview ? (
                    <Descriptions size="small" column={2} bordered>
                      <Descriptions.Item label="Inspection level" span={2}>
                        {isSupervisor ? (
                          <Space direction="vertical" size={4}>
                            <Segmented
                              size="small"
                              value={chosenLevel}
                              onChange={(v) => setSampleLevel(v as InspectionLevel)}
                              options={[
                                { label: "Normal", value: "normal" },
                                { label: "Tightened", value: "tightened" },
                                { label: "Reduced", value: "reduced" },
                              ]}
                              data-sample-level
                            />
                            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                              Set by the digitization team: <InspectionLevelTag level={lotLevel} />
                              {overridden && " · your choice overrides it for this lot, and the team is notified"}
                            </Typography.Text>
                          </Space>
                        ) : (
                          <InspectionLevelTag level={lotLevel} />
                        )}
                      </Descriptions.Item>
                      <Descriptions.Item label="ISO Sample Size" span={2}>{preview.sample_size}</Descriptions.Item>
                    </Descriptions>
                  ) : (
                    <Spin size="small" />
                  )}
                  {preview && (
                    <div style={{ marginTop: 12 }}>
                      <ClassResultsTable classes={preview.classes} />
                    </div>
                  )}
                  <div style={{ marginTop: 12 }}>
                    <Button
                      type="primary"
                      loading={applySampleMutation.isPending}
                      onClick={() => applySampleMutation.mutate({ level: overridden ? chosenLevel : undefined })}
                    >
                      Apply ISO Sample
                    </Button>
                  </div>
                </div>
              ) : (
                <div style={{ marginTop: 12 }}>
                  <Row align="middle" gutter={16}>
                    <Col flex="auto">
                      <Slider
                        min={1}
                        max={100}
                        value={manualRate}
                        onChange={setManualRate}
                        marks={{ 5: "5%", 10: "10%", 20: "20%", 50: "50%", 100: "100%" }}
                      />
                    </Col>
                    <Col>
                      <InputNumber
                        min={1}
                        max={100}
                        value={manualRate}
                        onChange={(v) => setManualRate(v ?? 10)}
                        formatter={(v) => `${v}%`}
                        parser={(v) => Number(v?.replace("%", "")) as 1}
                        style={{ width: 80 }}
                      />
                    </Col>
                  </Row>
                  <Typography.Text type="secondary">
                    Will select ~{Math.ceil((manualRate / 100) * totalRecords)} records
                  </Typography.Text>
                  <div style={{ marginTop: 12 }}>
                    <Button
                      type="primary"
                      loading={applySampleMutation.isPending}
                      onClick={() => applySampleMutation.mutate({ rate: manualRate / 100 })}
                    >
                      Apply Sample
                    </Button>
                  </div>
                </div>
              )
            ) : (
              <Descriptions size="small" column={2} bordered style={{ marginTop: 12 }}>
                {lotDetail.aql_status_snapshot && (
                  <Descriptions.Item label="Inspection level" span={2}>
                    <InspectionLevelTag level={lotDetail.aql_status_snapshot} />
                    {lotDetail.inspection_level && lotDetail.inspection_level !== lotDetail.aql_status_snapshot && (
                      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                        {" "}overridden; the digitization team set <InspectionLevelTag level={lotDetail.inspection_level} />
                      </Typography.Text>
                    )}
                  </Descriptions.Item>
                )}
                <Descriptions.Item label="Sample Rate">
                  {lotDetail.sample_rate !== null ? `${(lotDetail.sample_rate * 100).toFixed(1)}%` : "—"}
                </Descriptions.Item>
                <Descriptions.Item label="Sample Size">{lotDetail.sample_size ?? "—"}</Descriptions.Item>
                {lotDetail.acceptance_number !== null && !lotDetail.class_plan && (
                  <Descriptions.Item label="Acceptance Number" span={2}>
                    {lotDetail.acceptance_number}
                  </Descriptions.Item>
                )}
              </Descriptions>
            )}
            {!notYetSampled && lotDetail.class_plan && (
              <div style={{ marginTop: 12 }}>
                <ClassResultsTable classes={lotDetail.class_plan} />
              </div>
            )}
          </Card>

          {isIso && !notYetSampled && (
            <Card title="QC Field Defect Tabulation" style={{ marginBottom: 16 }}>
              {!fieldResults ? (
                <Spin size="small" />
              ) : fieldResults.fields.length === 0 ? (
                <Typography.Text type="secondary">No field marks recorded yet.</Typography.Text>
              ) : (
                <>
                  {fieldResults.classes ? (
                    <ClassResultsTable classes={fieldResults.classes} />
                  ) : (
                    <>
                      {fieldResults.any_critical_defect && (
                        <Alert
                          type="error"
                          style={{ marginBottom: 12 }}
                          message="A critical field was marked defective — this fails the lot outright, regardless of the acceptance number."
                        />
                      )}
                      <Typography.Text type="secondary">
                        Non-critical defects: {fieldResults.non_critical_defect_total} / acceptance number{" "}
                        {fieldResults.acceptance_number ?? "—"}
                      </Typography.Text>
                    </>
                  )}
                  <Table
                    style={{ marginTop: 12 }}
                    rowKey="field_key"
                    size="small"
                    dataSource={fieldResults.fields}
                    pagination={false}
                    columns={[
                      { title: "Field", dataIndex: "title" },
                      {
                        title: fieldResults.classes ? "Identifier" : "Critical",
                        dataIndex: "is_critical",
                        render: (v: boolean) =>
                          v ? <Tag color="red">{fieldResults.classes ? "Identifier" : "Critical"}</Tag> : "—",
                      },
                      { title: "Defective", dataIndex: "defective_count" },
                      ...(fieldResults.classes
                        ? [
                            {
                              title: "By class",
                              key: "by_class",
                              render: (_: unknown, f: FieldResultSummary) =>
                                SEVERITIES.filter((s) => (f.by_class?.[s] ?? 0) > 0).map((s) => (
                                  <Tag key={s} color={SEVERITY[s].color}>
                                    {f.by_class![s]} {SEVERITY[s].label.toLowerCase()}
                                  </Tag>
                                )),
                            },
                            {
                              title: "What was wrong",
                              key: "by_error_type",
                              render: (_: unknown, f: FieldResultSummary) =>
                                Object.entries(f.by_error_type ?? {})
                                  .map(([t, n]) => `${n} ${ERROR_TYPE_LABEL[t as ErrorType].toLowerCase()}`)
                                  .join(", ") || "—",
                            },
                          ]
                        : []),
                      { title: "Accepted", dataIndex: "accepted_count" },
                      {
                        title: "QC Agents",
                        dataIndex: "contributing_agents",
                        render: (agents: { id: number; full_name: string }[]) =>
                          agents.map((a) => a.full_name).join(", ") || "—",
                      },
                    ]}
                  />
                </>
              )}
            </Card>
          )}

          {lotDetail.qc_rounds?.length > 0 && (
            <Card title="Earlier QC rounds" style={{ marginBottom: 16 }}>
              <LotQcRounds rounds={lotDetail.qc_rounds} currentRound={lotDetail.qc_round} />
            </Card>
          )}

          <Card title="Records — which were chosen">
            <Table
              rowKey="record_id"
              size="small"
              dataSource={lotDetail.records}
              pagination={{ defaultPageSize: 20 }}
              rowClassName={(r) => (sampledRecordIds.has(r.record_id) ? "docmate-sampled-row" : "")}
              columns={[
                { title: "Record ID", dataIndex: "record_id", width: 90 },
                { title: "Identifier", dataIndex: "source_identifier", render: (v) => v ?? "—" },
                {
                  title: "Status",
                  dataIndex: "status",
                  render: (s: string) => <Tag>{s.replace(/_/g, " ")}</Tag>,
                },
                {
                  title: "QC Sample",
                  dataIndex: "is_sampled",
                  render: (v: boolean) => (v ? <StatusDot filled label="Sampled" /> : "—"),
                },
              ]}
            />
          </Card>
          <LotHistory lotId={lotDetail.id} />
        </>
      )}
    </Drawer>
  );
}
