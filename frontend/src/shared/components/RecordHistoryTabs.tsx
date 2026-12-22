import { Card, Drawer, Empty, Spin, Tabs } from "antd";
import { useQuery } from "@tanstack/react-query";
import api from "@shared/api/client";
import RecordTimeline from "@shared/components/RecordTimeline";
import type { AuditEvent, RecordVersion } from "@shared/types";

/** A record's audit timeline and saved versions, as two tabs. */
export default function RecordHistoryTabs({ recordId }: { recordId: number }) {
  const { data: events, isLoading: eventsLoading } = useQuery<AuditEvent[]>({
    queryKey: ["record-history", recordId],
    queryFn: () => api.get(`/records/${recordId}/history`).then((r) => r.data),
  });

  const { data: versions } = useQuery<RecordVersion[]>({
    queryKey: ["record-versions", recordId],
    queryFn: () => api.get(`/records/${recordId}/versions`).then((r) => r.data),
  });

  return (
    <Tabs
      items={[
        {
          key: "timeline",
          label: "Audit Timeline",
          children: eventsLoading ? <Spin /> : <RecordTimeline events={events ?? []} />,
        },
        {
          key: "versions",
          label: `Versions (${versions?.length ?? 0})`,
          children: versions?.length ? (
            <div>
              {versions.map((v) => (
                <Card
                  key={v.id}
                  size="small"
                  title={`Version ${v.version_number} - ${v.reason}`}
                  style={{ marginBottom: 12 }}
                >
                  <pre style={{ fontSize: 12 }}>{JSON.stringify(v.indexed_data, null, 2)}</pre>
                </Card>
              ))}
            </div>
          ) : (
            <Empty description="No versions saved yet" />
          ),
        },
      ]}
    />
  );
}

/** Drawer showing one record's history; closed while recordId is null. */
export function RecordHistoryDrawer({
  recordId,
  title,
  onClose,
}: {
  recordId: number | null;
  title?: string;
  onClose: () => void;
}) {
  return (
    <Drawer
      title={title ?? `Record #${recordId} — history`}
      open={recordId != null}
      onClose={onClose}
      width={640}
      destroyOnHidden
    >
      {recordId != null && <RecordHistoryTabs recordId={recordId} />}
    </Drawer>
  );
}
