import {
  Alert, AutoComplete, Button, Card, Col, Empty, Form, Input, Modal, Progress, Row, Segmented, Select, Space, Spin,
  Table, Tabs, Tag, Tree, Typography, Upload, message,
} from "antd";
import { UploadCloud, Plus, Pencil, Eye, History, Image as ImageIcon } from "lucide-react";
import { useState, useMemo, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ColumnType } from "antd/es/table";
import api from "@shared/api/client";
import { useCabinets } from "@shared/hooks/useCabinets";
import { useDocumentTypes } from "@shared/hooks/useDocumentTypes";
import {
  criticalKeys, identifierTree, reviewTableLists, scalarPaths, withCriticalKeys, withReviewTable, type ReviewTableMode,
} from "@shared/schemaIdentifiers";
import { evaluateIdFormula, lastTermStart, parseIdFormula } from "@shared/idFormula";
import StatusDot from "@shared/components/StatusDot";
import { RecordHistoryDrawer } from "@shared/components/RecordHistoryTabs";
import HelpTip, { helpTooltip } from "@shared/components/HelpTip";
import type { CabinetRecord, DocumentType } from "@shared/types";
import { savedVersionLabel } from "@shared/recordVersion";

interface Props {
  projectId: number;
  /** Admins import data, upload images and edit document types; supervisors
   * only look (records, their history, images). */
  canManage?: boolean;
}

const RECORD_STATUS_LABEL: Record<string, string> = {
  pending: "Pending",
  indexing: "Indexing",
  indexed: "Indexed",
  qa_pending: "QA Pending",
  qa_passed: "QA Passed",
  qa_failed: "QA Failed",
  qc_pending: "QC Pending",
  qc_passed: "QC Passed",
  qc_failed: "QC Failed",
  disqualified: "Disqualified",
  withdrawn: "Withdrawn",
  ineligible: "Ineligible",
  excluded: "Excluded",
  lapsed: "Lapsed",
  illegible: "Illegible",
};

const RECORD_STATUS_FILLED = new Set(["indexed", "qa_passed", "qc_passed"]);

interface JsonIngestFile {
  uid: string;
  name: string;
  records?: unknown[];
  error?: string;
}

export default function CabinetManager({ projectId, canManage = true }: Props) {
  const qc = useQueryClient();
  const [historyRecord, setHistoryRecord] = useState<CabinetRecord | null>(null);
  const [ingestJsonOpen, setIngestJsonOpen] = useState(false);
  // JSON files picked for ingest, parsed as they are added so the modal can
  // show each file's record count (and any parse error) before importing.
  const [jsonFiles, setJsonFiles] = useState<JsonIngestFile[]>([]);
  const [idField, setIdField] = useState("id");
  const [recordSearch, setRecordSearch] = useState("");

  // Images tab state
  const [imageSearch, setImageSearch] = useState("");
  const [imageFilter, setImageFilter] = useState("all");
  const [loadingViewId, setLoadingViewId] = useState<number | null>(null);

  // Document type state
  const [dtModalOpen, setDtModalOpen] = useState(false);
  const [editingDt, setEditingDt] = useState<DocumentType | null>(null);
  const [dtName, setDtName] = useState("");
  const [dtSchemaText, setDtSchemaText] = useState("");

  const { data: cabinets = [], isLoading: cabLoading } = useCabinets(projectId);

  // One cabinet per project — always use the first
  const cabinet = cabinets[0];

  const { data: records = [], isLoading: recLoading } = useQuery<CabinetRecord[]>({
    queryKey: ["cabinet-records", cabinet?.id],
    queryFn: () => api.get(`/cabinets/${cabinet!.id}/records`).then((r) => r.data),
    enabled: !!cabinet,
    refetchInterval: 10_000,
  });

  const ingestJsonMutation = useMutation({
    mutationFn: async ({ records, idField }: { records: unknown[]; idField: string }) => {
      const { data } = await api.post<{ created: number; linked: number }>(
        `/cabinets/${cabinet!.id}/ingest-json`,
        { id_field: idField, records }
      );
      return data;
    },
    onSuccess: ({ created, linked }) => {
      message.success(
        linked
          ? `${created} record(s) created; data added to ${linked} record(s) whose image was already uploaded`
          : `${created} record(s) created from JSON`
      );
      qc.invalidateQueries({ queryKey: ["cabinet-records", cabinet?.id] });
      setIngestJsonOpen(false);
      setJsonFiles([]);
    },
    onError: (e: unknown) => {
      const err = e as { response?: { data?: { detail?: string } } };
      message.error(err.response?.data?.detail ?? "Ingest failed");
    },
  });

  // Batch upload progress — one summary message at the end instead of a
  // toast per file.
  const [uploadStats, setUploadStats] = useState<{ total: number; done: number; failed: number } | null>(null);

  const uploadImageMutation = useMutation({
    mutationFn: async ({ file }: { file: File }) => {
      const formData = new FormData();
      formData.append("file", file);
      await api.post(`/cabinets/${cabinet!.id}/upload`, formData);
    },
  });

  useEffect(() => {
    if (!uploadStats || uploadStats.total === 0) return;
    if (uploadStats.done + uploadStats.failed !== uploadStats.total) return;
    qc.invalidateQueries({ queryKey: ["cabinet-records", cabinet?.id] });
    const { total, done, failed } = uploadStats;
    if (failed === 0) {
      message.success(`${done} of ${total} image${total > 1 ? "s" : ""} uploaded successfully`);
    } else {
      message.warning(`${done} of ${total} image${total > 1 ? "s" : ""} uploaded — ${failed} failed`);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [uploadStats]);

  const { data: documentTypes = [], isLoading: dtLoading } = useDocumentTypes(projectId);

  // Identifier suggestions for the JSON ingest: every plain field of the
  // project's document types, identifier (x-critical) fields first.
  const ingestFieldPaths = useMemo(() => {
    const byPath = new Map<string, boolean>();
    for (const dt of documentTypes) {
      for (const { path, critical } of scalarPaths(dt.json_schema)) {
        byPath.set(path, (byPath.get(path) ?? false) || critical);
      }
    }
    return [...byPath].map(([path, critical]) => ({ path, critical }));
  }, [documentTypes]);
  // Suggestions complete the field being typed — the part after the last
  // "+" of a formula — keeping what comes before it.
  const idFieldOptions = useMemo(() => {
    const start = lastTermStart(idField);
    if (start === null) return [];
    const prefix = start > 0 ? `${idField.slice(0, start).trimEnd()} ` : "";
    const typed = idField.slice(start).trim().toLowerCase();
    const opts = (critical: boolean) => ingestFieldPaths
      .filter((f) => f.critical === critical && f.path.toLowerCase().includes(typed) && f.path.toLowerCase() !== typed)
      .map((f) => ({ value: prefix + f.path, label: f.path }));
    const critical = opts(true);
    const other = opts(false);
    return [
      ...(critical.length ? [{ label: "Identifier fields", options: critical }] : []),
      ...(other.length ? [{ label: "Other fields", options: other }] : []),
    ];
  }, [ingestFieldPaths, idField]);
  // What the identifier formula gives for the first record of the chosen files.
  const idPreview = useMemo(() => {
    if (!idField.trim()) return null;
    const parsed = parseIdFormula(idField);
    if ("error" in parsed) return { error: `Can't read this identifier: ${parsed.error}.` };
    const first = jsonFiles.find((f) => f.records?.length)?.records?.[0];
    if (first === undefined) return null;
    const res = evaluateIdFormula(first, parsed.terms);
    return "id" in res
      ? { ok: `First record's identifier: ${res.id}` }
      : { error: `The first record has no value for ${res.missing.join(", ") || "any part"}.` };
  }, [idField, jsonFiles]);
  // With exactly one identifier field across the document types, start from it.
  const openIngestJson = () => {
    const critical = ingestFieldPaths.filter((f) => f.critical);
    if (critical.length === 1 && (idField === "id" || !idField.trim())) setIdField(critical[0].path);
    setIngestJsonOpen(true);
  };

  const saveDtMutation = useMutation({
    mutationFn: async () => {
      let schema: unknown;
      try { schema = JSON.parse(dtSchemaText); } catch {
        throw new Error("Invalid JSON schema");
      }
      if (editingDt) {
        await api.patch(`/document-types/${editingDt.id}`, { name: dtName, json_schema: schema });
      } else {
        await api.post("/document-types", { name: dtName, json_schema: schema }, { params: { project_id: projectId } });
      }
    },
    onSuccess: () => {
      message.success(editingDt ? "Document type updated" : "Document type created");
      qc.invalidateQueries({ queryKey: ["document-types", projectId] });
      closeDtModal();
    },
    onError: (e: unknown) => {
      const err = e as { message?: string; response?: { data?: { detail?: string } } };
      message.error(err.response?.data?.detail ?? err.message ?? "Save failed");
    },
  });

  const openCreateDt = () => {
    setEditingDt(null);
    setDtName("");
    setDtSchemaText("");
    setDtModalOpen(true);
  };

  const openEditDt = (dt: DocumentType) => {
    setEditingDt(dt);
    setDtName(dt.name);
    setDtSchemaText(JSON.stringify(dt.json_schema, null, 2));
    setDtModalOpen(true);
  };

  const closeDtModal = () => {
    setDtModalOpen(false);
    setEditingDt(null);
    setDtName("");
    setDtSchemaText("");
  };

  const imageRecords = useMemo(() => records.filter((r) => r.has_image), [records]);

  const filteredImages = useMemo(() => {
    const q = imageSearch.toLowerCase();
    return imageRecords.filter((r) => {
      const matchesSearch =
        !q ||
        (r.original_filename ?? "").toLowerCase().includes(q) ||
        (r.source_identifier ?? "").toLowerCase().includes(q);
      const matchesFilter =
        imageFilter === "all" ||
        (imageFilter === "linked" && r.has_data) ||
        (imageFilter === "unlinked" && !r.has_data);
      return matchesSearch && matchesFilter;
    });
  }, [imageRecords, imageSearch, imageFilter]);

  const handleViewImage = async (recordId: number) => {
    if (!cabinet) return;
    setLoadingViewId(recordId);
    try {
      const { data } = await api.get(`/cabinets/${cabinet.id}/records/${recordId}/view-url`);
      window.open(data.url, "_blank", "noopener,noreferrer");
    } catch {
      message.error("Could not generate view URL");
    } finally {
      setLoadingViewId(null);
    }
  };

  const addJsonFile = async (file: File & { uid: string }) => {
    let entry: JsonIngestFile;
    try {
      const val = JSON.parse(await file.text());
      // A JSON Schema (the document type's definition) is easily picked by
      // mistake; imported, it would be one record with no identifier.
      const isSchema = !Array.isArray(val) && typeof val === "object" && val !== null
        && ("$schema" in val || (val.type === "object" && typeof val.properties === "object"));
      entry = isSchema
        ? { uid: file.uid, name: file.name, error: "This is a JSON Schema, not records" }
        : { uid: file.uid, name: file.name, records: Array.isArray(val) ? val : [val] };
    } catch {
      entry = { uid: file.uid, name: file.name, error: "Not valid JSON" };
    }
    setJsonFiles((prev) => [...prev.filter((f) => f.uid !== entry.uid), entry]);
  };

  // All files go up in one request, so the import stays all-or-nothing and
  // identifiers duplicated across files are caught like any other duplicate.
  const handleIngestJson = () => {
    if (!jsonFiles.length) {
      message.error("Choose at least one JSON file");
      return;
    }
    const bad = jsonFiles.filter((f) => f.error);
    if (bad.length) {
      message.error(`Can't import ${bad.map((f) => f.name).join(", ")} — remove or fix before importing`);
      return;
    }
    ingestJsonMutation.mutate({ records: jsonFiles.flatMap((f) => f.records ?? []), idField });
  };

  // Record numbers in the server's error messages count across all files in
  // order, so show each file's range.
  const jsonFileRanges = (() => {
    let next = 1;
    return jsonFiles.map((f) => {
      const n = f.records?.length ?? 0;
      const range = n ? (n === 1 ? `record ${next}` : `records ${next}–${next + n - 1}`) : "";
      next += n;
      return range;
    });
  })();
  const jsonRecordTotal = jsonFiles.reduce((sum, f) => sum + (f.records?.length ?? 0), 0);

  const filteredRecords = records.filter((r) => {
    const q = recordSearch.toLowerCase();
    return (
      (r.source_identifier ?? "").toLowerCase().includes(q) ||
      (r.original_filename ?? "").toLowerCase().includes(q) ||
      r.status.toLowerCase().includes(q) ||
      String(r.id).includes(q)
    );
  });

  const recordColumns: ColumnType<CabinetRecord>[] = [
    { title: "ID", dataIndex: "id", width: 70 },
    { title: "Identifier", dataIndex: "source_identifier", render: (v) => v ?? <Tag>—</Tag> },
    {
      title: "Filename",
      dataIndex: "original_filename",
      render: (v) => v ? (
        <Typography.Text ellipsis style={{ maxWidth: 200 }}>{v}</Typography.Text>
      ) : <Tag color="default">—</Tag>,
    },
    {
      title: "Status",
      dataIndex: "status",
      render: (s: string) => (
        <StatusDot filled={RECORD_STATUS_FILLED.has(s)} label={RECORD_STATUS_LABEL[s] ?? s.replace(/_/g, " ")} />
      ),
    },
    {
      title: "Image",
      dataIndex: "has_image",
      render: (v: boolean) => <StatusDot filled={v} label={v ? "Yes" : "No"} />,
    },
    {
      title: "Data",
      dataIndex: "has_data",
      render: (v: boolean) => <StatusDot filled={v} label={v ? "Yes" : "No"} />,
    },
    { title: "Version", dataIndex: "current_version", render: (v: number) => savedVersionLabel(v) },
    {
      title: "",
      key: "history",
      width: 100,
      render: (_: unknown, r: CabinetRecord) => (
        <Button
          size="small"
          icon={<History size={14} />}
          onClick={() => setHistoryRecord(r)}
          data-record-history={r.id}
        >
          History
        </Button>
      ),
    },
  ];

  if (cabLoading) return <Spin />;

  if (!cabinet) {
    return (
      <Empty description="No cabinet found for this project. The cabinet is created automatically when a project is set up." />
    );
  }

  return (
    <div>
      <Row justify="space-between" align="middle" style={{ marginBottom: 16 }}>
        <Col>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Cabinet: {cabinet.name}
          </Typography.Title>
          <Typography.Text type="secondary">{records.length} records total</Typography.Text>
        </Col>
      </Row>

      {recLoading ? (
        <Spin />
      ) : (
        <Card>
          <Tabs
            items={[
              {
                key: "records",
                label: `Records (${records.length})`,
                children: (
                  <>
                    <Row gutter={8} style={{ marginBottom: 12 }}>
                      <Col>
                        <Input.Search
                          placeholder="Search by identifier, filename, status…"
                          allowClear
                          onChange={(e) => setRecordSearch(e.target.value)}
                          style={{ width: 320 }}
                        />
                      </Col>
                      {canManage && (
                        <Col>
                          <Button onClick={openIngestJson}>
                            Ingest JSON
                          </Button>
                        </Col>
                      )}
                    </Row>
                    <Table
                      rowKey="id"
                      columns={recordColumns}
                      dataSource={filteredRecords}
                      size="small"
                      pagination={{ defaultPageSize: 50 }}
                    />
                  </>
                ),
              },
              {
                key: "images",
                label: (
                  <span>
                    <ImageIcon size={14} style={{ marginRight: 6, verticalAlign: -2 }} />
                    Images ({imageRecords.length})
                  </span>
                ),
                children: (
                  <>
                    {canManage && (
                    <>
                    <Upload.Dragger
                      multiple
                      accept=".tif,.tiff,.jpg,.jpeg,.png,.pdf"
                      showUploadList={false}
                      beforeUpload={(file, fileList) => {
                        if (file === fileList[0]) {
                          setUploadStats({ total: fileList.length, done: 0, failed: 0 });
                        }
                        return true;
                      }}
                      customRequest={({ file, onSuccess, onError }) => {
                        // mutateAsync, not mutate — CabinetManager fires one
                        // customRequest per file in rapid succession for a
                        // multi-file drop, and uploadImageMutation is a single
                        // shared useMutation() instance. mutate()'s per-call
                        // {onSuccess, onError} are dispatched through the
                        // mutation's shared observer, which each subsequent
                        // mutate() call re-targets at its own mutation —
                        // silently dropping the callback for every upload
                        // that was still in flight when the next one started.
                        // mutateAsync's returned promise is tied to that
                        // call's own mutation execution, so it resolves
                        // correctly regardless of later concurrent calls.
                        uploadImageMutation.mutateAsync({ file: file as File }).then(
                          () => {
                            onSuccess?.("ok");
                            setUploadStats((prev) => prev && { ...prev, done: prev.done + 1 });
                          },
                          (e) => {
                            onError?.(e as Error);
                            setUploadStats((prev) => prev && { ...prev, failed: prev.failed + 1 });
                          }
                        );
                      }}
                      style={{ padding: 16, marginBottom: 12 }}
                    >
                      <p className="ant-upload-drag-icon" style={{ margin: "4px 0" }}>
                        <UploadCloud size={28} color="#092B59" />
                      </p>
                      <p className="ant-upload-text">Drag images here or click to upload</p>
                      <p className="ant-upload-hint">
                        TIFF, JPG, PNG or PDF
                        <HelpTip>
                          The original filename is kept and used to link each image to its JSON-ingested record by identifier.
                        </HelpTip>
                      </p>
                    </Upload.Dragger>

                    {uploadStats && uploadStats.done + uploadStats.failed < uploadStats.total && (
                      <div style={{ marginBottom: 12 }}>
                        <Typography.Text type="secondary">
                          Uploading {uploadStats.done + uploadStats.failed} of {uploadStats.total}…
                        </Typography.Text>
                        <Progress
                          percent={Math.round(((uploadStats.done + uploadStats.failed) / uploadStats.total) * 100)}
                          size="small"
                          status={uploadStats.failed > 0 ? "exception" : "active"}
                        />
                      </div>
                    )}

                    </>
                    )}

                    <Row gutter={8} style={{ marginBottom: 12 }} align="middle">
                      <Col>
                        <Input.Search
                          placeholder="Search by filename or identifier…"
                          allowClear
                          value={imageSearch}
                          onChange={(e) => setImageSearch(e.target.value)}
                          style={{ width: 300 }}
                        />
                      </Col>
                      <Col>
                        <Segmented
                          options={[
                            { label: "All", value: "all" },
                            { label: "Linked to record", value: "linked" },
                            { label: "Unlinked", value: "unlinked" },
                          ]}
                          value={imageFilter}
                          onChange={(v) => setImageFilter(v as string)}
                        />
                      </Col>
                    </Row>
                    {imageRecords.length === 0 ? (
                      <Empty description={canManage ? "No images in this cabinet yet. Drag files above to upload." : "No images in this cabinet yet."} />
                    ) : (
                      <Table
                        rowKey="id"
                        size="small"
                        dataSource={filteredImages}
                        pagination={{ pageSize: 50, showSizeChanger: false }}
                        locale={{ emptyText: "No images match your filters." }}
                        columns={[
                          {
                            title: "Filename",
                            dataIndex: "original_filename",
                            render: (v: string | null) => (
                              <Typography.Text ellipsis style={{ maxWidth: 260 }}>
                                {v ?? <Tag>—</Tag>}
                              </Typography.Text>
                            ),
                          },
                          {
                            title: "Linked Record",
                            dataIndex: "source_identifier",
                            render: (v: string | null, r: CabinetRecord) =>
                              v ? (
                                <StatusDot filled={r.has_data} label={r.has_data ? v : `${v} (no data)`} />
                              ) : (
                                <span style={{ color: "#64748B" }}>—</span>
                              ),
                          },
                          {
                            title: "Status",
                            dataIndex: "status",
                            render: (s: string) => (
                              <StatusDot filled={RECORD_STATUS_FILLED.has(s)} label={RECORD_STATUS_LABEL[s] ?? s.replace(/_/g, " ")} />
                            ),
                          },
                          {
                            title: "",
                            key: "view",
                            width: 80,
                            render: (_: unknown, r: CabinetRecord) => (
                              <Button
                                size="small"
                                icon={<Eye size={14} />}
                                loading={loadingViewId === r.id}
                                onClick={() => handleViewImage(r.id)}
                              >
                                View
                              </Button>
                            ),
                          },
                        ]}
                      />
                    )}
                  </>
                ),
              },
              {
                key: "document-types",
                label: `Document Types (${documentTypes.length})`,
                children: (
                  <>
                    {canManage && (
                      <Row justify="end" style={{ marginBottom: 12 }}>
                        <Button type="primary" icon={<Plus size={16} />} onClick={openCreateDt}>
                          New Document Type
                        </Button>
                      </Row>
                    )}
                    {dtLoading ? (
                      <Spin />
                    ) : documentTypes.length === 0 ? (
                      <Empty description="No document types yet. Create one to define the indexing form for agents." />
                    ) : (
                      <Table
                        rowKey="id"
                        size="small"
                        dataSource={documentTypes}
                        pagination={false}
                        columns={[
                          { title: "ID", dataIndex: "id", width: 60 },
                          { title: "Name", dataIndex: "name" },
                          {
                            title: "Fields",
                            render: (_: unknown, dt: DocumentType) => {
                              const props = (dt.json_schema as { properties?: Record<string, unknown> })?.properties;
                              return props ? Object.keys(props).length : "—";
                            },
                          },
                          ...(canManage ? [{
                            title: "Actions",
                            key: "actions",
                            render: (_: unknown, dt: DocumentType) => (
                              <Button
                                size="small"
                                icon={<Pencil size={14} />}
                                onClick={() => openEditDt(dt)}
                              >
                                Edit
                              </Button>
                            ),
                          }] : []),
                        ]}
                      />
                    )}
                  </>
                ),
              },
            ]}
          />
        </Card>
      )}

      <RecordHistoryDrawer
        recordId={historyRecord?.id ?? null}
        title={historyRecord ? `Record #${historyRecord.id} — ${historyRecord.source_identifier ?? historyRecord.original_filename ?? "history"}` : undefined}
        onClose={() => setHistoryRecord(null)}
      />

      {/* Document Type Modal */}
      <Modal
        title={editingDt ? `Edit: ${editingDt.name}` : "New Document Type"}
        open={dtModalOpen}
        onCancel={closeDtModal}
        onOk={() => saveDtMutation.mutate()}
        confirmLoading={saveDtMutation.isPending}
        okText="Save"
        width={680}
      >
        <Form layout="vertical">
          <Form.Item label="Name" required>
            <Input
              value={dtName}
              onChange={(e) => setDtName(e.target.value)}
              placeholder='e.g. "Birth Certificate"'
            />
          </Form.Item>
          <Form.Item
            label="JSON Schema"
            tooltip={helpTooltip(
              <>
                Standard JSON Schema object. Use properties to define the fields agents will fill in.
                Add a <code>"required": [...]</code> array to mark fields mandatory — at the top level,
                or inside an object or a list&apos;s <code>items</code>. A required field must have a
                value: text can&apos;t be blank, and a required list needs at least one entry (fields
                required inside a list&apos;s items are checked on every entry). Enforced on Submit
                &amp; Complete and by the server; Save Progress still saves partial work but warns
                which required fields are empty. Set <code>"x-hidden": true</code> on a
                property to remove it from the form entirely, or <code>"x-disabled": true</code> to show
                it read-only. Set <code>"x-multiline": true</code> on a string property for a multi-line
                textbox (or a number, e.g. <code>"x-multiline": 6</code>, for that many rows), or{" "}
                <code>"x-multiline": false</code> to keep a field like <code>land_description</code>{" "}
                single-line. On a list of entries, <code>"x-review-table": true</code> or <code>false</code>{" "}
                always or never reviews it as one table in QC (set it under List review below; by default a
                list is a table once a record has more than 10 entries). <code>"x-critical": true</code> marks an identifier field (tick it under
                Identifier fields below): any error in it is a critical non-conformity in the supervisor&apos;s
                inspection and the customer&apos;s QC. Errors in other fields are classed by the project&apos;s
                agreement (missing data major; typographic and interpretation errors minor by default).
              </>
            )}
            required
          >
            <Input.TextArea
              rows={16}
              value={dtSchemaText}
              onChange={(e) => setDtSchemaText(e.target.value)}
              placeholder={'{\n  "type": "object",\n  "properties": {\n    "surname": { "type": "string", "title": "Surname" },\n    "internal_code": { "type": "string", "x-hidden": true }\n  },\n  "required": ["surname"]\n}'}
              style={{ fontFamily: "monospace", fontSize: 13 }}
            />
          </Form.Item>
          <Form.Item
            label="Identifier fields"
            tooltip="Any error in an identifier field is a critical non-conformity, whatever kind of error it is. Sets x-critical in the schema above."
          >
            {(() => {
              let schema: unknown = null;
              try { schema = JSON.parse(dtSchemaText); } catch { schema = null; }
              const tree = identifierTree(schema);
              if (!tree.length) {
                return <Typography.Text type="secondary">Add properties to the schema (as valid JSON) to choose identifier fields.</Typography.Text>;
              }
              const checked = criticalKeys(schema);
              // Open the groups that hold a ticked part, so nested identifiers show.
              const openKeys = tree
                .filter((n) => n.children?.some((c) => checked.includes(c.key)))
                .map((n) => n.key);
              return (
                <>
                {checked.length === 0 && (
                  <Alert
                    type="warning"
                    showIcon
                    style={{ marginBottom: 8 }}
                    data-no-identifiers
                    message="No identifier fields ticked"
                    description="Every error on this document type will be classed major or minor, never critical, so the critical AQL can't catch anything. Tick the fields your agreement with the customer treats as identifiers."
                  />
                )}
                <div style={{ maxHeight: 320, overflow: "auto", border: "1px solid #f0f0f0", borderRadius: 6, padding: 4 }}>
                  <Tree
                    checkable
                    checkStrictly
                    selectable={false}
                    treeData={tree}
                    defaultExpandedKeys={openKeys}
                    checkedKeys={checked}
                    onCheck={(keys) => {
                      const list = (Array.isArray(keys) ? keys : keys.checked).map(String);
                      // Rewrite only the flags; JSON.stringify keeps key order, so the form's field order is unchanged.
                      setDtSchemaText(JSON.stringify(withCriticalKeys(schema, list), null, 2));
                    }}
                  />
                </div>
                </>
              );
            })()}
          </Form.Item>
          {(() => {
            let schema: unknown = null;
            try { schema = JSON.parse(dtSchemaText); } catch { schema = null; }
            const lists = reviewTableLists(schema);
            if (!lists.length) return null;
            return (
              <Form.Item
                label="List review"
                tooltip="How a list's entries are reviewed in customer QC and the outgoing inspection: one compact table (a row per entry, the reviewer clicks wrong values), or an Accepted / Defective control for each part of each entry. Automatic uses a table once a record has more than 10 entries. Sets x-review-table in the schema above."
              >
                <Space direction="vertical" style={{ width: "100%" }} data-review-table-lists>
                  {lists.map((l) => (
                    <Space key={l.key} style={{ justifyContent: "space-between", width: "100%" }}>
                      <Typography.Text>{l.title}</Typography.Text>
                      <Select
                        size="small"
                        style={{ width: 260 }}
                        value={l.mode}
                        data-review-table={l.key}
                        onChange={(mode: ReviewTableMode) =>
                          setDtSchemaText(JSON.stringify(withReviewTable(schema, l.key, mode), null, 2))
                        }
                        options={[
                          { value: "auto", label: "Automatic (table above 10 entries)" },
                          { value: "table", label: "Always a table" },
                          { value: "entries", label: "Never a table" },
                        ]}
                      />
                    </Space>
                  ))}
                </Space>
              </Form.Item>
            );
          })()}
        </Form>
      </Modal>

      {/* Ingest JSON Modal */}
      <Modal
        title="Ingest JSON Records"
        open={ingestJsonOpen}
        onCancel={() => setIngestJsonOpen(false)}
        onOk={handleIngestJson}
        okText="Import"
        okButtonProps={{ disabled: !jsonFiles.length }}
        confirmLoading={ingestJsonMutation.isPending}
        width={640}
      >
        <Form layout="vertical">
          <Form.Item
            label="Identifier"
            tooltip={helpTooltip('The field that holds each record\'s unique identifier, or a formula that builds it. It must match the record\'s image filename without its extension (e.g. 1200_340 for 1200_340.pdf), so the image and data become one record. Use a dotted path for a nested field, e.g. md.title_name. To combine fields, join them and quoted text with +, e.g. volume + "_" + folio. Every record must have every field used, or nothing is imported.')}
            validateStatus={idPreview && "error" in idPreview ? "warning" : undefined}
            help={idPreview ? ("error" in idPreview ? idPreview.error : idPreview.ok) : undefined}
          >
            <AutoComplete
              value={idField}
              onChange={setIdField}
              options={idFieldOptions}
              filterOption={false}
              placeholder='e.g. md.title_name, or volume + "_" + folio'
            />
          </Form.Item>
          <Form.Item
            label="JSON files"
            tooltip={helpTooltip("One or more .json files, each holding a JSON array or a single object. Each item becomes one record. All files are imported together: if any record has a problem, nothing is imported.")}
          >
            <Upload.Dragger
              multiple
              accept=".json,application/json"
              showUploadList={false}
              beforeUpload={(file) => {
                void addJsonFile(file);
                return false;
              }}
              style={{ padding: 8 }}
            >
              <p className="ant-upload-drag-icon" style={{ margin: "4px 0" }}>
                <UploadCloud size={24} color="#1E40AF" />
              </p>
              <p className="ant-upload-text">Drag JSON files here or click to choose</p>
            </Upload.Dragger>
            {jsonFiles.length > 0 && (
              <Table
                size="small"
                rowKey="uid"
                pagination={false}
                style={{ marginTop: 12 }}
                dataSource={jsonFiles}
                scroll={{ y: 240 }}
                columns={[
                  { title: "File", dataIndex: "name", ellipsis: true },
                  {
                    title: "Records",
                    width: 200,
                    render: (_: unknown, f: JsonIngestFile, i: number) =>
                      f.error ? (
                        <Tag color="error">{f.error}</Tag>
                      ) : (
                        <Typography.Text type="secondary">
                          {f.records!.length}{jsonFileRanges[i] && ` (${jsonFileRanges[i]})`}
                        </Typography.Text>
                      ),
                  },
                  {
                    width: 80,
                    render: (_: unknown, f: JsonIngestFile) => (
                      <Button
                        type="link"
                        size="small"
                        onClick={() => setJsonFiles((prev) => prev.filter((x) => x.uid !== f.uid))}
                      >
                        Remove
                      </Button>
                    ),
                  },
                ]}
                footer={() => (
                  <Typography.Text strong>
                    {jsonFiles.length} file(s), {jsonRecordTotal} record(s)
                  </Typography.Text>
                )}
              />
            )}
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
