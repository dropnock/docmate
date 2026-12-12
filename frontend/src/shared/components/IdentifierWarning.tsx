import { Alert } from "antd";
import type { DocumentTypeRef } from "@shared/types";

/**
 * Warns that a lot's document types have no identifier ("x-critical") field,
 * so none of their errors can be classed critical — a zero-tolerance
 * critical class then catches nothing. Shown where an outgoing inspection
 * or a customer sample is started, and on the customer's QC review.
 */
export default function IdentifierWarning({
  types,
  banner = false,
  digitizing = false,
}: {
  types: DocumentTypeRef[] | undefined;
  banner?: boolean;
  /** Digitizing portal: say where to set them. */
  digitizing?: boolean;
}) {
  if (!types || types.length === 0) return null;
  const names = types.map((t) => `"${t.name ?? `Document type ${t.id}`}"`).join(", ");
  return (
    <Alert
      type="warning"
      showIcon
      banner={banner}
      style={banner ? undefined : { marginBottom: 12 }}
      data-identifier-warning
      message={`No identifier fields on ${names}`}
      description={
        `An error on any field of ${types.length === 1 ? "this document type" : "these document types"} is classed major or minor, never critical. `
        + (digitizing
          ? "Tick its identifier fields under \"Identifier fields\" in the document type editor before inspecting."
          : "Ask the digitizing supervisor to set the identifier fields you agreed on before sampling.")
      }
    />
  );
}
