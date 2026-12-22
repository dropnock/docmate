# DocMate release notes

The features in each tagged release, newest first, in plain language. Each
release lists what was **new**, then the **fixes** worth knowing about.

`CHANGELOG.md` holds the technical detail of every release (endpoints,
migrations, security advisories); this file is the short version. It was
compiled on 2026-12-15 by checking every commit between consecutive tags
against the changelog. Where the changelog left features out (v0.1.0, v0.2.0
and v0.4.1), they are listed here from the commits.

DE = the Digitizing Entity portal; Customer = the customer portal.

| Release | Date | Theme |
|---|---|---|
| [0.9.12](#0912--2026-12-22) | 2026-12-22 | Record history from Cabinets, version numbers fixed |
| [0.9.11](#0911--2026-12-21) | 2026-12-21 | Failed lots can be requeued for a full re-check |
| [0.9.10](#0910--2026-12-15) | 2026-12-15 | Supervisor corrections, long-list table, bulk requeue |
| [0.9.9](#099--2026-12-12) | 2026-12-12 | QC reviewers correct data, cancel lot, JSON ingest from files |
| [0.9.8](#098--2026-12-04) | 2026-12-04 | Resubmit failed lot, QA flags, DE Help |
| [0.9.7](#097--2026-11-30) | 2026-11-30 | Send batch back to QA, customer QC results for DE |
| [0.9.6](#096--2026-11-28) | 2026-11-28 | In-app Help and manuals, DocMate branding |
| [0.9.5](#095--2026-11-28) | 2026-11-28 | QC supervisor review, reviewers submit batches |
| [0.9.4](#094--2026-11-27) | 2026-11-27 | Who's Online |
| [0.9.3](#093--2026-11-26) | 2026-11-26 | Time per record, flag search |
| [0.9.2](#092--2026-11-26) | 2026-11-26 | Critical / major / minor defect classes |
| [0.9.1](#091--2026-11-26) | 2026-11-26 | Customer QC batches, training scripts |
| [0.9.0](#090--2026-11-20) | 2026-11-20 | Inspection levels, recall/resubmit, holds, flag sharing |
| [0.8.0](#080--2026-11-09) | 2026-11-09 | Outgoing lot inspection |
| [0.7.1](#071--2026-11-04) | 2026-11-04 | Security patches |
| [0.7.0](#070--2026-11-04) | 2026-11-04 | Indexer flags, previous record |
| [0.6.0](#060--2026-08-13) | 2026-08-13 | Per-field QC marking, customer QC dashboard |
| [0.5.1](#051--2026-08-04) | 2026-08-04 | Review & Requeue |
| [0.5.0](#050--2026-07-30) | 2026-07-30 | Error rates, records CSV export |
| [0.4.1](#041--2026-07-25) | 2026-07-25 | Records Management, security hardening |
| [0.4.0](#040--2026-07-21) | 2026-07-21 | Observability stack |
| [0.3.1 – 0.3.6](#031--036--2026-07-20) | 2026-07-20 | Upload and batch fixes, more skip reasons |
| [0.3.0](#030--2026-07-20) | 2026-07-20 | Complete Batch, TIFF to PDF |
| [0.2.0](#020--2026-07-17) | 2026-07-17 | Configurable deployment, viewer and indexing upgrades |
| [0.1.0](#010--2026-07-07) | 2026-07-07 | First release |

---

## 0.9.12 — 2026-12-22

**New**
- **Record history from the cabinet** (DE, Cabinets). Each record has a
  **History** button showing its audit timeline and saved versions. Supervisors
  can now open Cabinets too, to look only: importing data, uploading images and
  editing document types stay with administrators.
- **Cabinet volume/folio SQL script** (`backend/scripts/cabinet_volume_folio.sql`):
  lists every record in a cabinet with its volume and folio, for reports run
  directly against the database.

**Fixed**
- **Version numbers match the record's history.** The Cabinets Version column,
  the record viewer, the customer QC screen and the lot inspection showed a
  record one version ahead (v2 when its history lists one version). They now
  show the latest saved version, or — before the record is first indexed.

## 0.9.11 — 2026-12-21

**Fixed**
- **A failed lot's records can be requeued again** (DE, Review & Requeue). The
  records the customer didn't sample, and those they passed, were refused with
  "its rework is already back through QA", so a failed lot couldn't be sent
  back to QA for a full re-check. Resubmit still waits until every record is
  back through QA; lots with the customer are still refused.

## 0.9.10 — 2026-12-15

**New**
- **QC supervisor corrects non-conforming fields** (Customer, Review & decide). On
  projects that let QC correct data, **Correct value** on a defective field puts
  the right value in the record. The field still counts against the lot; the
  correction is versioned, audited and listed on the QC report.
- **Long lists reviewed as one table** (customer QC and outgoing inspection). Lists
  with more than 10 entries show as a table; click a value to mark it. A document
  type can force table or line-by-line review per list (**List review**).
- **Bulk requeue to QA asks how many batches** (DE, Review & Requeue); records are
  shared out evenly instead of one batch per record.
- **Review & Requeue by lot**: a Lot filter and column, and **Select all … in
  *lot*** across every page.
- **Mark QA passed** (DE, Review & Requeue): pass `qa pending` / `qa failed`
  records without a QA review, with a required reason.
- **Filter batches** in Cabinet Assignment by ID, name or status.
- Manuals and workbooks updated for all of the above.

**Fixed**
- Long corrected values on the QC report wrap instead of running off the page or
  printout.

## 0.9.9 — 2026-12-12

**New**
- **Customer QC reviewers can correct record data**, when the project allows it
  (off by default); corrections are versioned, shown to the QC supervisor and
  listed on the QC report.
- **Cancel a lot** (DE): a draft lot, or a released one the customer hasn't
  sampled; its records are freed for another lot.
- **General inspection level in project settings** (DE sets I / II / III; the
  customer sees it and is notified). The customer can override a lot's level
  when sampling.
- **Ingest JSON from files**: one or more `.json` files instead of pasted text;
  the identifier can be picked from nested fields, suggested from the document
  type, or built from a formula. A JSON Schema file is refused.
- **Reclassify a lot's QC marks** against a document type's current identifier
  fields; warnings when a document type has no identifier fields.
- **Where is a lot's rework?** The DE lot view shows where each sent-back record
  is.
- **Unassigned QA warning** in Cabinet Assignment.

**Fixed**
- Requeueing can't strand the finished records of a failed or released lot.
- QC Rework batches appear in Cabinet Assignment (they had no cabinet).
- react-router security update.

## 0.9.8 — 2026-12-04

**New**
- **Resubmit a failed lot** (DE) straight away, without waiting for the customer
  to send it for remediation.
- **Help in the DE portal**: supervisor, indexer and QA manuals, with PDF
  download.
- **QA reviewers can flag records** for a supervisor; a flagged record can't be
  submitted.

**Fixed**
- **Save review & next** in the outgoing inspection moves on to the next sampled
  record.
- Training copies are batched under a document type.

## 0.9.7 — 2026-11-30

**New**
- **Send a complete batch back to QA** for a second round (DE, Cabinet
  Assignment).
- **Customer QC results** report for the DE supervisor.
- **Flagged records filters**: "Customer commented" and "Awaiting our reply".

**Fixed**
- Long values in read-only record forms can be read in full.

## 0.9.6 — 2026-11-28

**New**
- **Help in the customer portal**: supervisor and reviewer manuals and training
  workbooks, with a PDF stamped for your organisation.
- Manual sources live in the repo and are built into the backend image, so Help
  always matches the running version.
- **DocMate branding**: logo in the header, favicon and manuals; branded sign-in
  pages; the app uses the logo's colours.

## 0.9.5 — 2026-11-28

**New**
- **QC supervisor reviews defects before a lot is decided** (Customer, Review &
  decide): uphold, dismiss or change a reviewer's mark with a reason, then
  confirm the result.
- **QC reviewers submit their QC batch**, and can go back to any record until
  they do.
- **Each list entry's fields are reviewed separately** ("Encumbrances 2 ›
  Reference").
- **Reworked records show what they were sent back for**, to indexers and QA.

**Changed**
- A reviewer's rejection no longer sends a record back by itself; it goes back
  when the QC supervisor confirms the lot.

**Fixed**
- A schema's `$schema` URL no longer blocks Submit.

## 0.9.4 — 2026-11-27

**New**
- **Who's Online** (DE, Admin): everyone seen recently in either portal — working, online or idle — with the record they have open.

## 0.9.3 — 2026-11-26

**New**
- **Time per record** in the productivity reports, in both portals.
- **Search flagged records** in both portals.

**Changed**
- Time on a record adds up across sessions and counts only active work.

## 0.9.2 — 2026-11-26

**New**
- **Critical / major / minor defect classes**, each with its own AQL, for both
  the outgoing inspection and customer QC, with a classification agreement and
  identifier fields.
- **AQLs on project create and edit**, with project history.
- **Records Management dashboard**: batches in indexing, batches blocked by
  flags, flagged records, and lot counts.
- QC Batches page: filter by assignee and progress.

**Fixed**
- Analytics endpoints check project access.

## 0.9.1 — 2026-11-26

**New**
- **QC supervisors control customer QC batches**: choose how many, take, track
  and reassign them.
- **Records in lot** spinner on Create Lot.
- Training scripts: refresh a training project, reset its customer QC, mark a
  draft lot inspected.

**Fixed**
- Required fields must have a value, checked on every save path.
- Enter in a field no longer submits the record.
- Table page-size selectors work.

## 0.9.0 — 2026-11-20

**New**
- **Inspection level per lot**: normal / tightened / reduced, with ISO 2859-1
  switching rules suggesting the level.
- **General inspection level per project**: I / II / III.
- **Lot recall and resubmission**: recall a released lot the customer hasn't
  sampled; resubmit a remediated lot for a new QC round.
- **Record holds**: supervisors hold unassigned records back from assignment.
- **Flag sharing**: share flagged records with the customer, discuss them, with
  notifications; export flagged records as CSV.
- `x-multiline` schema keyword for multi-line text; helper notes behind info
  icons.

**Changed**
- The AQL engine uses ISO 2859-1's real tightened and reduced tables.

**Fixed**
- New customer users must change their temporary password.
- The rework banner shows only on records actually sent back.
- A record can belong to only one lot; customers see only their own
  organisation's lots.
- JSON cabinet import links every record to its image.

## 0.8.0 — 2026-11-09

**New**
- **Outgoing lot inspection** (DE): before release the supervisor inspects a
  reproducible ISO 2859-1 random sample field by field; a failed lot's defective
  records go back to indexing and the lot is re-inspected. The inspection report
  is visible to the customer after release.

**Changed**
- A lot can't be released without a passed inspection.

## 0.7.1 — 2026-11-04

**Security**
- Patched the Dependabot / `npm audit` vulnerabilities (0 remaining).

## 0.7.0 — 2026-11-04

**New**
- **Indexer flags**: an indexer flags a record with a note; supervisors resolve
  it on **Flagged Records**. A batch with an open flag can't go to QA.
- **Previous record** in the indexing workspace.
- **Customer QC staff productivity** dashboard.
- Export scripts: project records as JSON, one JSON file per caveat record,
  QA-passed report; a project-separation check.

**Fixed**
- Projects sharing a bucket are kept apart.
- QA assignment actually moves pending QA tasks to the chosen agent.
- My Tasks lists scroll.

## 0.6.0 — 2026-08-13

**New**
- **Per-field QC defect marking** (ISO 2859-1) for customer QC, with critical
  fields and a defect tabulation.
- **Lot Settings / Assign to QC** split in the customer portal; per-project
  sampling mode (ISO or manual rate).
- **Customer supervisor QC dashboard** (Project KPIs).
- Review & Requeue: search by filename.
- Scripts: migrate records to training, caveat/volume/folio CSV, QC training
  data, lot rollback, bulk QA requeue.

**Fixed**
- QC agents can't reach Lots, KPIs or Record History by URL.
- The ISO 2859-1 code-letter table, AQL config lookup and lot pass/fail rule
  were corrected.

## 0.5.1 — 2026-08-04

**New**
- **Review & Requeue** (DE, Records Management): find records, see who indexed
  and QA'd them, requeue to indexing or QA, export as ZIP.
- Per-user error-rate CSV export; database backup script.

**Fixed**
- Records requeued for indexing return to the unassigned pool.
- Container dashboard panels no longer blank.

**Security**
- Moved to `react-router` v7 (3 advisories).

## 0.5.0 — 2026-07-30

**New**
- **Records CSV export** of every record's status, location and lock holder.
- **Project error rate** on Project KPIs.

**Fixed**
- Per-agent error rate was always 0 %.

**Security**
- Pinned `fast-uri` and `postcss` for two high-severity advisories.

## 0.4.1 — 2026-07-25

**New**
- **Records Management** (DE) replaces Record History: a Dashboard tab
  (batches indexed/QA'd, withdrawn/illegible records) and a History tab
  (batches, reassignment, drill-down to audit trail, versions and
  force-unlock).
- Grafana served through nginx over TLS.

**Removed**
- Stale-task auto-flagging.

**Fixed**
- Dashboard date filters include batches still in progress.
- Loki ingestion limits and cAdvisor compatibility.

**Security**
- Closed cross-tenant authorization gaps on record, task, batch and AQL
  endpoints; portal check fails closed; TLS verification on the Keycloak key
  fetch; upload filenames sanitized.

## 0.4.0 — 2026-07-21

**New**
- **Observability**: structured JSON logs with request IDs, client error
  reporting, Prometheus metrics, health check, and a Prometheus / Loki /
  Grafana / cAdvisor stack.
- Grafana dashboards: **Digitization Team Productivity** and **Container
  Infrastructure**.

**Fixed**
- The stale-task checker could not write its audit events.

## 0.3.1 – 0.3.6 — 2026-07-20

Six small releases on the same day.

- **0.3.1** — Bulk upload script uses the current upload endpoint.
- **0.3.2** — New `wipe_project_data.py` admin script (dry run by default).
- **0.3.3** — Large scans no longer fail with 413 on upload.
- **0.3.4** — A record already in a batch can't be put in a second batch.
- **0.3.5** — New skip reasons: **Lapsed** and **Illegible**.
- **0.3.6** — Empty indexing or QC batches are refused; QC batch records are
  checked.

## 0.3.0 — 2026-07-20

**New**
- **Complete Batch**: indexed records stay in My Tasks until the indexer
  completes the batch; My Tasks groups work by batch.

**Changed**
- TIFF scans are converted to PDF once at upload, making images load faster.
- Image uploads go through the backend.

**Fixed**
- Multi-file upload no longer hangs.
- Customer supervisors see only their own organisation's QC agents.
- Customer QC shows list and object fields properly.

## 0.2.0 — 2026-07-17

**New**
- **Application versioning**: `VERSION` file, changelog, release process, and the
  version shown in both portals' header.
- **Configurable deployment**: database, Keycloak, S3/MinIO, hostnames and seed
  passwords come from the environment; MinIO served through nginx; a local CA for
  the dev certificate.
- **Secure bulk-upload CLI** for customer cabinets.
- **Image viewer**: page navigation for multi-page TIFFs, a rotate button, and
  the record's filename above the image.
- **Schema fields** can be mandatory, hidden or disabled.
- **Locking tools**: find and force-unlock locked records by batch.
- **Skip** replaces Disqualify, with **Withdrawn** or **Ineligible**.
- **Enter moves to the next field**; Skip and Submit move on to the next record.
- The Batches table shows the assigned indexer.

**Fixed**
- Images no longer disappear after loading; TIFFs display (converted
  server-side) and are served with the right content type, through the backend.
- Active users are no longer signed out by the SSO idle timeout.
- No false "locked by another user" banner.

## 0.1.0 — 2026-07-07

The first tagged release: the platform's foundation.

- **Two portals** from one React codebase: the Digitizing Entity portal and the
  customer portal (on its own subdomain), each with its own Keycloak realm and
  firewall rules.
- **Multi-tenant** data model; every query filtered by tenant; customer
  organisations kept apart.
- **Keycloak sign-in**, with admin / supervisor role separation.
- **Organisations, projects, users** and **shift-based staff roles** (indexer /
  QA), with admin pages for each.
- **Cabinets and lots workflow**: images uploaded or JSON ingested into a cabinet
  (S3 bucket per organisation), allocated to indexers in batches, checked by QA,
  grouped into lots and released to the customer.
- **Agent workspace**: deep-zoom image or PDF viewer beside a form generated from
  the document type's JSON schema (parcel lists with folio ranges, country
  autocomplete, dates), with save progress.
- **QA review** with versioned corrections; **customer QC workspace** with
  pass / reject and batch-size auto-distribution of QC work.
- **Record locking**, **record versioning** and a central **audit trail**.
- **AQL engine** (ISO 2859-1 Inspection Level II).
- **Analytics**: staff productivity, project KPIs and a burn-up chart.
- Docker Compose deployment with nginx portal routing and TLS.
