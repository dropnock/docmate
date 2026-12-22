# Changelog

All notable changes to DocMate are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/); versions follow [SemVer](https://semver.org/).

See `RELEASING.md` for how to cut a release.

## [Unreleased]

## [0.9.12] - 2026-12-22

### Added
- **Record history from the cabinet.** Each record on Cabinets → Records has a
  **History** button that opens its audit timeline and saved versions. DE
  supervisors can now open Cabinets too (read-only: no JSON ingest, image
  upload or document-type edits, which stay admin-only).
- **`scripts/cabinet_volume_folio.sql`**: every record in a cabinet with the
  volume/folio pairs tied to it, one row per pair (records with none still
  appear). Run with `psql -v cabinet_id=<id> -f …` (add `--csv` for a file).

### Fixed
- **Version numbers match Record History.** The Cabinets *Version* column, the
  record viewer, the customer QC badge and banner, and the lot inspection's
  "reworked since" note showed a record one version ahead (v2 for a record
  whose history lists one version), because `current_version` is the number
  the *next* save gets. They now show the latest saved version (— before the
  first save). Indexing and rework screens are unchanged: they show the
  version being written. `scripts/cabinet_volume_folio.sql` reports
  `latest_version` the same way.

## [0.9.11] - 2026-12-21

### Fixed
- **A failed lot's records can be requeued again.** Review & Requeue refused
  every record of a failed lot that was `qa_passed` or `qc_passed`, which
  includes all the records the customer didn't sample, with a message saying
  their "rework is already back through QA". A supervisor could therefore not
  send a failed lot back to QA for a full re-check. Those records can now be
  requeued to QA or indexing; resubmitting the lot still waits until every
  record is back through QA. Records of a lot that is with the customer
  (released, in QC, awaiting decision or passed) are still refused.

## [0.9.10] - 2026-12-15

### Added
- **QC supervisor can correct non-conforming fields.** On projects that let
  customer QC correct data, the QC supervisor reviewing a lot gets a
  **Correct value** button on every field marked non-conforming. The
  corrected value goes into the delivered data, is logged on the record and
  listed on the QC report with the value before; the field stays
  non-conforming unless she also dismisses the defect.
- **Bulk requeue to QA asks how many batches.** Sending several records back
  for QA from Review & Requeue now asks how many QA batches to make; the
  records are shared out evenly (records of different cabinets or document
  types always get separate batches). Before, each record got a batch of its
  own, so requeuing a lot filled Cabinet Assignment with one-record batches.
- **Review & Requeue by lot.** Records Management → Review & Requeue has a
  **Lot** filter and a Lot column. With a lot chosen, **Select all … in
  <lot>** selects every record of the lot (or every one matching the status
  and filename filters too), across all pages, ready to requeue, mark QA
  passed or export.
- **Long lists reviewed as one table.** In customer QC and the outgoing
  inspection, a list such as Encumbrances or Caveators with more than 10
  entries is shown as a single compact table, a row per entry. The document
  type editor's new List review setting (`x-review-table` in the schema)
  makes a list always or never a table instead. Everything starts accepted; the reviewer
  clicks a wrong value to mark it defective (error type and note), and the
  defects are listed under the table. Each defective value still counts as
  one defect, so lot scoring is unchanged.
- **Supervisor can mark records QA passed.** Records Management → Review &
  Requeue → **Mark QA passed** passes records waiting for QA, or sent back
  by QA, without a QA review. A reason is required and logged on each
  record; the open QA task closes in the supervisor's name.
- **Filter batches in Cabinet Assignment.** The Batches table can be
  filtered by batch ID or name and by one or more statuses.

- **Manuals updated.** Reviewer and supervisor manuals and workbooks cover the
  long-list table and the QC supervisor's **Correct value**; the DE
  supervisor manual covers the batch filter, Review & Requeue by lot, the QA
  batch count, **Mark QA passed** and the list table in the outgoing
  inspection.

### Fixed
- **QC report: corrected values no longer run off the page.** In the QC
  report's "Fields corrected by QC reviewers" table, long values (file
  identifiers, references) wrap inside their column on screen and when
  printed, a corrected list shows one entry per line instead of raw JSON,
  and line breaks in text are kept. The QC supervisor's review shows
  corrections the same way.

## [0.9.9] - 2026-12-12

### Added
- **Customer QC reviewers can correct record data**, when the digitizing
  entity turns on the project setting "Customer QC reviewers may correct
  data" (off by default; the customer sees it read-only). Each correction is
  recorded per field with before and after values, and the customer QC
  supervisor sees them in the lot review.
- **Cancel a lot.** The digitizing supervisor can cancel a draft lot, or a
  released lot the customer hasn't sampled, with a reason. Its records are
  freed to go into another lot; the lot stays, as cancelled, for its history.
- **General inspection level in project settings.** The ISO 2859-1 level
  (I/II/III) is set on the digitizing project form; the customer sees it
  read-only and is notified of changes. The customer supervisor can override
  a lot's normal/tightened/reduced level when sampling it.
- **Ingest JSON from files.** Ingest JSON takes one or more `.json` files
  instead of pasted text, refuses a JSON Schema file, and builds the record
  identifier from a formula (e.g. `volume + "_" + folio`). Nested fields can
  be ticked as identifier fields in the document type editor.
- **Reclassify a lot's QC marks.** If a document type's identifier fields
  are changed while a lot awaits the customer's decision, the review shows
  which defects now have an out-of-date class, and **Reclassify** recomputes
  critical / major / minor against the current identifier fields.
- **Warnings when a document type has no identifier fields**, in the
  document type editor, above Start inspection, at the customer's sampling
  step and in the QC review: without them no defect can be critical.
- **Where is a lot's rework?** The digitizing lot view shows, for each record
  still in rework, the batch and task it's in and who has it, and the
  Resubmit button says which records it's waiting for.
- **QA nobody has been assigned.** Cabinet Assignment warns about records
  waiting in QA with no QA agent and tags those batches.

### Fixed
- Requeueing records of a lot that's with the customer, or of a failed lot
  whose rework is already back through QA, is refused: it stranded the
  records so the lot couldn't be resubmitted.
- QC Rework batches had no cabinet, so they never appeared in Cabinet
  Assignment and their QA couldn't be assigned there. New ones take the
  record's cabinet, and migration `d4a8b2c6e0f1` fills in existing ones.
- react-router bumped to 7.18.7 (Dependabot advisories; neither affected the
  portals).

### Upgrade notes
- Migrations `b8e2d4f6a0c3`, `c9d1e3f5a7b2`, `c3f9a1d5e7b2` and
  `d4a8b2c6e0f1` run on deploy.

## [0.9.8] - 2026-12-04

### Added
- **Resubmit a failed lot without waiting for the customer.** The digitizing
  supervisor's **Resubmit** now works on a lot the customer failed as well as
  one they've sent for remediation, once its rejected records are back
  through QA. The lot then goes back to draft for a fresh inspection and
  release, as before.
- **Help in the digitizing portal.** **Help** in the menu opens three new
  manuals, each downloadable as a PDF stamped with your organisation: the
  **Supervisor User Manual** for digitization supervisors, and the **Indexer**
  and **Quality Assurance (QA)** User Manuals for the team, each with a
  chapter on the role, why accuracy matters and how to get it right first
  time. Each portal only ever lists its own manuals.
- **QA reviewers can flag records.** The QA workspace has the same **Flag**
  button as indexing: the reviewer describes the issue, the supervisor
  answers it in **Flagged Records**, and the reviewer sees the answer on the
  record. A record flagged in QA can't be submitted until its flag is
  resolved or removed, so its QA batch waits too. Flagged Records has a new
  **Stage** column (Indexing / QA, also in the CSV), and **Batches Blocked by
  Flags** now counts QA batches held up by a flag.

### Fixed
- **Save review & next in the outgoing inspection moves on.** After saving a
  sampled record's review, the inspection stayed on the same record instead
  of opening the next one to review.

## [0.9.7] - 2026-11-30

### Added
- **Send a complete batch back to QA.** On Cabinet Assignment, a complete
  batch has a **Send back to QA** button: with a note saying why, every
  QA-passed record returns to QA in the same batch, which goes back to QA
  review for the usual Assign QA Agent. The QA agent sees the note on each
  record, and the batch completes again when every record passes. Records
  in a lot that has gone to the customer can't be sent back; a draft lot's
  passed inspection no longer counts, so it is inspected again before
  release.
- **Find the flags the customer has written on.** The digitizing portal's
  Flagged Records page has two new filters beside the search:
  **Customer commented** (a customer supervisor has written in the flag's
  discussion) and **Awaiting our reply** (the customer wrote the latest
  message). Rows carry matching tags, and Export CSV follows the filter.
- **Customer QC results for the digitizing supervisor.** On the digitizing
  portal's Lots page, **Customer QC results** opens the customer's decided QC
  round of a lot: its plan and result (accepted or rejected, per class), the
  defects per field, and every record sent back for rework with the defects
  that count, as the customer's QC supervisor left them. Earlier rounds of a
  resubmitted lot can be chosen too. It has **Print / Save as PDF**. Nothing
  is shown until the customer has confirmed the lot, and the customer's
  reviewers aren't named.

### Fixed
- **Long values in read-only record forms can be read in full.** In the
  customer QC review, the QC supervisor's Review & decide page and the
  digitizing supervisor's lot inspection, text, number, date and country
  fields were disabled inputs: a value longer than the box was cut off and
  couldn't be scrolled or selected. They now wrap onto as many lines as they
  need and can be selected and copied, still without being editable.

## [0.9.6] - 2026-11-28

### Added
- **Help in the customer portal.** The supervisor and reviewer manuals and training
  workbooks open inside the app (Help in the menu), each user seeing the ones for
  their role. **Download PDF** produces a copy prepared for the user's organisation:
  its name is on the cover and in every page footer, and each download is recorded
  in the audit log.
- The manuals' sources now live in the repo (`manuals/`). One brand file
  (`manuals/brand/brand.yaml`) and one template set the look of the HTML pages, the
  PDFs and the Word copies.
- **The DocMate logo** in both portals' header and as the browser-tab icon, and on the
  manuals' pages, PDF covers and Word copies.
- **Branded sign-in pages**: the Keycloak sign-in, password-change and error pages
  for staff and every customer show the DocMate logo and colours, with the
  organisation's name under the logo. Existing realms switch over at startup.

### Changed
- **The app uses the logo's colours**: navy for buttons, selected menu items and
  other primary accents, teal for links and hover highlights. The manuals follow.
- **The manuals and workbooks cover the 0.9.5 QC changes**: the supervisor's
  Review & decide step (lots awaiting a decision, correcting a reviewer's mark
  with a reason, confirming the result), reviewers' QC batches (Done, the next
  record opening by itself, going back, Submit batch), submitting a batch for a
  reviewer on QC Batches, and lists checked entry by entry. Every screenshot is
  retaken at 0.9.6.

### Fixed
- The Word copies of the manuals showed "v0.9.0" in their footer whatever the
  release; they now show the version they were built for.

## [0.9.5] - 2026-11-28

### Added
- **Reworked records show what they were sent back for.** The indexer and
  the QA agent fixing a record now see, above the form, the defects it came
  back with: from the outgoing inspection or the customer's confirmed QC,
  each field with its error type, class and note ("Caveators 2 › Address —
  Typographic error"), and the same note under each of those fields in the
  form; from a QA rejection or a supervisor's requeue, their note. It shows
  until the reworked record passes QA. Before, the banner only said the
  record had been sent back.
- **Each list entry's fields are reviewed separately.** Customer QC, the
  supervisor's review and the outgoing inspection used to offer one mark per
  top-level field, so a list such as a caveat's registered owners or
  caveators (each with a name and an address) was a single mark and the
  addresses could not be marked at all. The fields to mark now follow the
  document type's schema and the record's data: one per plain field and one
  per part of each list entry ("Caveators 2 › Address"). Each defective entry
  counts as its own defect. Tables of defects per field count the same part
  across entries together ("Caveators › Address").
- **QC supervisor reviews defects before a lot is decided** (customer
  portal, Lots → Review & decide). Once every sampled record has been
  reviewed, the lot waits in a new **Awaiting your decision** status
  instead of passing or failing on its own. The customer QC supervisor
  goes through the records with defects, with the image beside the data:
  - For each field they can uphold the reviewer's mark, dismiss it, give
    it a different error type (its class follows the project's agreement;
    identifier fields stay critical) or mark an accepted field defective.
    A reason is required for every change. The reviewer's own mark is
    kept, and every change is in the record's history.
  - The defect counts and the ISO 2859-1 verdict are calculated from the
    marks after the supervisor's changes, and update as they work.
  - **Confirm decision** applies the verdict, counts it toward the
    project's normal/tightened/reduced switching and sends the records
    still rejected back to the digitizing team for rework.
  - Lots sampled at a manual rate get the same step, with a pass/reject
    ruling on whole records.
  Needs migration `a7c9e1f3b5d2`.
- **QC reviewers submit their QC batch** (customer portal, QC Workspace).
  Like indexers' Complete Batch, a reviewed record no longer leaves the
  queue: the QC Workspace groups records by QC batch, shows how each was
  reviewed, and lets the reviewer go back to any of them (**Previous
  record**, or **Review again** from the batch's list) to change their
  marks. After each record the next one opens. **Submit batch**, once every
  record is reviewed, hands the batch on; a lot goes to its supervisor
  only when all its QC batches are submitted. The QC Batches table shows
  batches reviewed but not submitted, and the supervisor can submit one for
  the reviewer. Migration `c3e5a7b9d1f4` closes QC batches finished before
  this change.

### Fixed
- A document type whose schema declares `"$schema": "https://json-schema.org/draft-07/schema#"`
  (https, or any URL the form's validator doesn't know) no longer stops the
  indexing form from submitting.

### Changed
- A reviewer's rejection no longer sends the record back for rework
  straight away: rework waits for the supervisor's decision, so only
  confirmed defects are reworked.

## [0.9.4] - 2026-11-27

### Added
- **Who's Online** (Admin → Who's Online, digitizing portal, admins only).
  Lists everyone in either portal seen in the last 15 minutes, hour or 8
  hours: Working (typed or clicked in a record in the last 90 seconds),
  Online (DocMate open) or Idle, with the record they have open, when they
  were last seen and how long they've been on. Refreshes every 30 seconds.
  Needs migration `e7a3c5b1d9f2` (users.last_seen_at, session_started_at).

## [0.9.3] - 2026-11-26

### Added
- **Search flagged records** in both portals. Flagged Records has a
  search box that finds flags by record name, identifier or ID, batch, the
  issue, the resolution, or anything said in the discussion. It searches
  the selected tab (Open, Resolved, Withdrawn) as you type. The list
  endpoint takes the search as `q` (`GET /projects/{id}/flags?q=`).
- **Productivity reports: time per record.** Click an agent's name or Avg
  Time in Staff Productivity (indexing, QA) or QC Staff Productivity to see
  each record they worked on, with when it was started and finished, the
  time spent, how many sessions it took, and the outcome. The view has a
  summary (total, average, median, fastest, slowest, reopened), a date
  range (starting on the report's day, or all time), sorting by time or
  finish, and a CSV download.

### Changed
- **Time on a record adds up across sessions.** The workspaces send a
  heartbeat every 30 seconds while the agent is working (tab visible, some
  input in the last 5 minutes). Leaving a record and coming back adds only
  the time spent in it; idle time and time away aren't counted. Before,
  only the last session was counted (from the last open to the finish).
  Records finished before this change keep that older measure. A
  reassigned task starts from zero for its new agent. Migration
  `d4f2a8c1e6b9` adds `tasks.active_seconds`, `sessions` and
  `last_active_at`.

## [0.9.2] - 2026-11-26

### Added
- **Records Management dashboard: lots.** A Lots row shows draft lots
  being prepared, under inspection and ready to release; lots released to
  the customer, in customer QC, passed and rejected (including
  remediation); and QA-passed records not yet in a lot. These are live
  counts, and each tile opens Lots.
- **Records Management dashboard: indexing and flags.** A new "Indexing
  now" row shows how many batches are being indexed and how many of them
  are blocked by flagged records (they can't go on to QA until each flag is
  resolved or withdrawn). The Records row adds a Flagged Records count.
  These are live counts, not filtered by the date range, and the flag tiles
  open Flagged Records.
- **AQLs on the project create and edit screens.** Admins and digitizing
  supervisors set the critical / major / minor AQLs when creating a project
  and can change them later. Inspections and customer samples already
  started keep the AQLs they began with. Every change to a project's details
  or AQLs is recorded in its audit trail, shown under the project's new
  **History** button. Migration `c7d1e9f3a2b4`.
- **Critical / major / minor defect classes, each with its own AQL**, for
  the digitizing supervisor's inspection and the customer's QC. Errors in
  identifier fields are critical; other errors are classed by the project's
  agreement with the customer (missing data major, typographic and
  interpretation errors minor by default). Reviewers say what is wrong with
  each defective field (Missing / Typo / Interpretation). One sample is
  drawn at the size the three AQLs need; the lot is accepted only when every
  class is within its acceptance number. Lot Settings sets the three AQLs
  (critical can be zero tolerance) and the agreement; the document-type
  editor ticks identifier fields. Reports, the tabulation, QC rounds and
  KPIs show per-class results. AQLs 4.0 and 6.5 added. Lots and inspections
  started earlier keep the old rule. Migration `b5e8c3a1d7f2`.
- QC Batches page: filter by assignee and by progress.

### Fixed
- **Analytics access check.** The dashboard and KPI endpoints now return
  404 for a project outside the caller's tenant or, for a customer user,
  outside their organisation. Before, any supervisor could read any
  project's figures by its id.

## [0.9.1] - 2026-11-26

### Added
- **QC supervisors control customer QC batches.** The supervisor chooses how
  many batches to hand out and how many records go in each; the rest of the
  sample stays unassigned for later. Batches can go to QC agents, other
  supervisors or the supervisor themselves. A new **QC Batches** page (and a
  table in the Assign to QC drawer) shows every QC batch, who holds it and
  its progress, with **Reassign** to move a batch's open records to another
  agent or supervisor.
- **Records in lot spinner** on Create Lot: enter how many QA-passed records
  the lot should hold and that many are selected from the top of the list
  (up to the number available); it stays in step with the checkboxes.
- Scripts: `refresh_training_project` (copy `qa_passed` or indexed records
  into a training project), `reset_training_qc` (undo a training project's
  customer QC so lots can be reassigned), `mark_lot_inspected` (give a draft
  lot a passed outgoing inspection so it can be released).

### Fixed
- Required fields must have a value, and are checked on every save path;
  list-field errors show once.
- Pressing Enter in a field no longer submits the record.
- Table page-size selectors now change the number of rows shown (they were
  stuck at the default, e.g. 20 on Create Lot).

## [0.9.0] - 2026-11-20

### Added
- **Inspection level per lot (normal / tightened / reduced).** The
  digitizing supervisor sets each lot's level when starting its outgoing
  inspection, choosing from the plan (n, Ac/Re) each level would give; the
  ISO 2859-1 switching rules only suggest a level, and overriding the
  suggestion shows a warning. The customer's ISO sample uses the lot's
  level. Lots, the inspection report, Lot Settings and the KPI dashboards
  show the level; customers see the level, never the AQL number. New
  columns `lots.inspection_level`, `lot_inspections.inspection_level`
  (migration `7c1e9a4d2b6f`).
- **General inspection level I / II / III per project.** The customer
  supervisor sets it in Lot Settings next to the AQL (default II, as
  before); it picks the ISO 2859-1 Table 1 code letter for every lot
  inspection, customer sample and preview. Each inspection keeps the level
  it was drawn at, and the report names it. New columns
  `aql_configs.general_level`, `lot_inspections.general_level` (migration
  `9d4f2a7e1c3b`).
- **Lot recall and resubmission.** A released lot the customer hasn't
  sampled can be recalled to draft (reason required); a remediated lot can
  be resubmitted for a new customer QC round, with earlier rounds kept.
- **Record holds and flag sharing.** Supervisors can hold unassigned
  records back from assignment, export flagged records as CSV, and share
  flagged records with the customer to discuss them, with notifications.
- `x-multiline` schema keyword for multi-line text fields; helper notes
  moved behind hover info icons.
- Script reporting `qa_passed` records with null array fields.

### Changed
- **The AQL engine uses ISO 2859-1's real tightened and reduced tables**
  (2-B, 2-C) instead of swapping AQL columns, so the sample size changes
  with the level as the standard intends; several normal-table cells were
  also corrected. The project has a single AQL (`normal_aql`, one of 0.65 /
  1.0 / 1.5 / 2.5); `tightened_aql` / `reduced_aql` are no longer read.
- Switching between normal, tightened and reduced is driven by each lot's
  first-round customer QC verdict.

### Fixed
- New customer users are now made to change their temporary password
  (customer Keycloak realms register `UPDATE_PASSWORD`; existing realms are
  fixed on backend startup).
- The "previously rejected / rework" banner shows only on records actually
  sent back, not on every record.
- A record can belong to only one lot; lot creation checks the project.
- Customer access to lots is limited to the customer's own organisation.
- Lot and cabinet audit events are filed under their own entity types.
- JSON cabinet import links every record to its image; the caveat export
  refuses a folder holding an earlier export; the database backup script
  is hardened.

## [0.8.0] - 2026-11-09

### Added
- **Outgoing lot inspection by the digitizing supervisor** (ISO 2859-1,
  Inspection Level II single sampling). Before a draft lot is released the
  supervisor picks an AQL; the system draws a reproducible random sample
  (seed stored) and the supervisor marks every field of each sampled record.
  Any critical-field defect, or non-critical defects above Ac, fails the lot;
  every defective record goes back to indexing either way, and a failed lot
  is re-inspected with a fresh sample once its rework is back. The
  inspection report (plan, verdict, per-field tally, per-record findings,
  every attempt) is shown to the customer supervisor once the lot is
  released, with print / save as PDF. New tables `lot_inspections`,
  `lot_inspection_items`, `lot_inspection_field_results` (migration
  `c6d7e8f9a0b1`) and audit entity type `lot`.

### Changed
- **Releasing a lot now requires a passed outgoing inspection.**
  `POST /lots/{id}/release` returns 409 until the latest non-cancelled
  inspection has passed and every record in the lot is `qa_passed` again.
  This applies to draft lots that already exist when you upgrade.

## [0.7.1] - 2026-11-04

### Security
- Patched the Dependabot / `npm audit` vulnerabilities: axios ^1.20.0,
  vite ^6.4.5, python-dotenv 1.2.2, and pinned patched versions of
  transitive frontend dependencies (baseline-browser-mapping, browserslist,
  fast-uri, follow-redirects, nanoid, postcss, source-map-js) via
  `overrides`. `npm audit` reports 0 vulnerabilities.

## [0.7.0] - 2026-11-04

### Added
- **Indexer flags** — an indexer can flag a record for a supervisor with a
  note describing the issue, and edit or remove the flag. Flagged records are
  tagged in My Tasks and the batch record list, with a banner on the record.
  Supervisors get **Operations → Flagged Records** (open / resolved / removed
  by indexer) to review each record and resolve it with a note, which removes
  the flag and is shown to the indexer. The record stays in its batch either
  way; a batch can't be completed for QA while any of its records has an open
  flag. Every flag event is on the record's Audit Timeline. New
  `record_flags` table (migration `8ecac36541a6`).
- **Previous record** in the indexing workspace — reopens the record just
  finished (or the one before it in the batch) to correct a premature Done,
  while the batch is still in indexing.
- **Customer QC staff productivity dashboard**, mirroring the digitizing
  portal's staff productivity view for customer QC agents.
- `scripts/export_project_records_json.py` — N records from a project as JSON.
- `scripts/export_caveat_record_files.py` — one JSON file per record, named
  `<caveat>_<volume>_<folio>.json`, holding only the schema-shaped indexed data.
- `scripts/export_qa_passed_report.py` — CSV of every `qa_passed` record in a
  project: record name, image filename, who indexed and who QA'd it.
- `scripts/check_project_separation.py` — read-only report of records, images
  or batches that cross project boundaries.

### Fixed
- My Tasks lists now scroll when they are longer than the screen.
- Reopening a finished indexing task is refused once its batch has moved on
  from indexing.
- Projects sharing an organisation's bucket are kept apart: new uploads are
  stored under `projects/<project_id>/…`, and image, preview and OCR endpoints
  refuse an image key that belongs to another cabinet/project. Creating an
  indexing batch checks the cabinet and document type belong to the project.
- QA assignment now actually moves pending QA tasks to the chosen agent
  (previously a silent no-op for already-assigned batches); the Cabinet
  Assignment page shows the current QA agent.

## [0.6.0] - 2026-08-13

### Added
- **Customer portal: Lot Settings / Assign to QC split** — replaces the
  single "Manage" lot screen with dedicated Settings (ISO 2859-1 sampling
  configuration, editable AQL config, computed sample size, which records
  were chosen) and Assign to QC screens. Lot sampling now has a per-project
  `sampling_mode`: ISO-computed (default) or manual rate.
- **Per-field QC defect marking** (ISO 2859-1) — customer QC agents on
  ISO-sampling projects can mark individual record fields accepted/defective
  instead of only passing/rejecting the whole record. Fields can be flagged
  critical (`"x-critical": true` in a document type's schema); a critical
  defect fails the lot outright, other defects are tabulated against the
  lot's ISO 2859-1 acceptance number. New supervisor-facing defect
  tabulation view on the lot's Settings screen.
- **Customer Supervisor QC reporting dashboard** — dedicated Project KPIs
  page: lots quality-checked, lots rejected, records passed, QC team daily
  throughput, and a Lots Processed table (release date, AQL inspection
  level at time of sampling, QC completion date, pass/fail, critical/minor
  defect counts).
- Records: search by filename on the Review & Requeue tab.
- `scripts/migrate_records_to_training.py` — copies a sample of records
  from one environment into a cabinet in another (e.g. a training
  environment).
- `scripts/export_caveat_volume_folio.py` — CSV export of caveat/volume/
  folio for `qa_passed` records, including each record's image filename.
- `scripts/generate_qc_training_data.py` — bulk-advances `qa_pending`
  records to `qa_passed` through the real QA-completion path, to generate
  customer QC training data without fabricating audit history.
- `scripts/rollback_lot.py` — rolls back a draft/released lot's creation.
- `scripts/requeue_qa_passed_records.py` — bulk-sends `qa_passed` records
  back through QA.

### Fixed
- Customer QC agents could reach Lots, Project KPIs, and Record History by
  direct URL despite the tabs being hidden — now role-gated on the
  underlying `GET /lots/...` and `GET /records/{id}/history` endpoints too,
  not just in the UI.
- `AQLConfig` was looked up by primary key instead of its `project_id`
  column, silently returning the wrong config (or none) outside of
  coincidentally-aligned seed data — affected the AQL escalation logic
  already live in production.
- The ISO 2859-1 code-letter table's bucket boundaries were shifted one row
  off from the real standard, producing the wrong sample size/acceptance
  number for every AQL evaluation.
- Lot pass/fail (`calculate_accuracy`) ignored `Lot.acceptance_number` and
  always applied a flat 90%-pass-rate rule, even for ISO-sampled lots where
  a real acceptance number had already been computed.

## [0.5.1] - 2026-08-04

### Added
- **Supervisor record review & requeue** (Records Management → "Review &
  Requeue" tab, `de_supervisor`/`admin`) — project-wide, status-filterable
  record list; view a record's image via the existing backend proxy; see
  who most recently indexed and QA'd each record; send selected records
  back for re-indexing or a fresh internal QA pass; export selected
  records' current data as a ZIP of one JSON file per record.
- CSV export of raw per-user error rates (`scripts/export_user_error_rates.py`).
- `scripts/backup_database.sh`.

### Fixed
- Container Infrastructure Grafana dashboard: `cadvisor` now runs
  privileged with a `/dev/kmsg` mount, fixing CPU Usage, Memory Usage,
  Container Uptime, and Network Usage — All Containers, which were coming
  back blank.
- Records sent back for re-indexing now reset to `status=pending`,
  detached from any batch, instead of `qa_failed` inside a dedicated
  one-off rework batch — the old state had no assignment UI anywhere.
  `scripts/backfill_supervisor_requeue_status.py` corrects any records
  already stuck in the old state.

### Security
- Migrated `react-router-dom` v6 to `react-router` v7, closing 3
  Dependabot alerts (GHSA-wrjc-x8rr-h8h6, GHSA-jjmj-jmhj-qwj2,
  GHSA-337j-9hxr-rhxg) — the `react-router-dom` 6.x line had no patch
  available for one of them; the fix only ever landed in the unified
  `react-router` package.

## [0.5.0] - 2026-07-30

### Added
- **Records CSV export** (`scripts/export_records_report.py`) — one-off
  report of every record's current status, resolved project/cabinet/batch,
  and lock holder. Streams results in pages by record id rather than
  loading the whole table; filterable by `--tenant-id`, `--project-id`,
  `--status`.

### Fixed
- Per-agent error rate (`GET /analytics/staff-productivity`) was always 0%
  — `task_service.fail_task()` was writing `TaskStatus.completed` instead
  of `TaskStatus.failed` on QA/QC rejection, even though its own audit log
  call already recorded the correct outcome. `scripts/
  backfill_task_failed_status.py` retroactively corrects historical tasks
  from the audit trail.
- Project-level error rate wasn't tracked at all. `GET /analytics/
  project-kpis/{id}` now reports `error_rate`/`defects_found`/
  `records_inspected`, aggregated from AQL `BatchQCResult`s, and shown on
  the Project KPIs dashboard.

### Security
- Pinned `fast-uri` to 3.1.4, fixing GHSA-v2hh-gcrm-f6hx (host confusion
  via backslash authority delimiter, CVSS 7.5) — transitive via
  `@rjsf/utils`/`ajv`.
- Pinned `postcss` to 8.5.23, fixing GHSA-r28c-9q8g-f849 (path traversal
  disclosing arbitrary `.map` files, CVSS 7.5) — transitive via `vite`.

## [0.4.1] - 2026-07-25

### Removed
- Stale-task auto-flagging, end to end: the 15-minute APScheduler background
  job, `TaskStatus.stale`, `AuditAction.stale_flagged`/`lock_expired`,
  `Task.due_at`, `Project.stale_threshold_hours`, the "Stale Tasks"
  supervisor page, `GET /tasks/stale`, and the per-agent `stale_task_count`
  productivity metric. It wasn't having its intended effect; overdue tasks
  now simply stay `pending`/`in_progress` until a supervisor manually
  reassigns them (unchanged: `PATCH /tasks/{id}/reassign`,
  `POST /tasks/bulk-reassign`). A hand-written migration narrows the
  `taskstatus`/`auditaction` Postgres enums and drops the two columns.

### Added
- **Records Management** (digitizing portal, supervisors/admins) — replaces
  the old "Record History" page. A Dashboard tab shows batches
  indexed/QA'd, total/withdrawn/illegible records, optionally filtered by
  date range. A History tab lists batches with status/date-range filtering,
  totals, per-batch reassignment of indexing/QA work to a different agent,
  and a drill-down into a batch's records (audit trail, versions, and
  force-unlock for a locked record).

### Fixed
- Records dashboard date-range filters (`GET /analytics/records-dashboard`)
  now accept full timestamps instead of plain dates, matching
  `list_batches`' own param type — the previous truncation silently
  excluded any batch still in progress from a date-filtered dashboard.
  Failed dashboard/history fetches now also surface as a toast instead of
  silently rendering empty-state zeros.

### Security
- Fixed several endpoints that resolved a record/batch/task/AQL-config
  purely by its integer ID with no tenant or project ownership check,
  letting any authenticated user (any tenant, any role) read or, in some
  cases, write another tenant's data: `GET /records/{id}`,
  `PATCH /records/{id}/draft`, `GET /records/{id}/versions`,
  `POST /records/{id}/unlock`, `GET /projects/{id}/aql`, and the
  task-assignment endpoints (`POST /tasks/assign`,
  `PATCH /tasks/{id}/reassign`, `POST /tasks/bulk-reassign`,
  `PATCH /batches/{id}/assign-qa`). All now enforce `check_project_access`,
  the same tenant/portal boundary already used elsewhere in the API.
- Portal enforcement (`X-Portal` header vs. JWT `portal` claim) now fails
  closed — a missing header is rejected rather than skipped — and the
  backend's Docker port is bound to loopback only, closing a path that let
  a client bypass nginx (the only party meant to set `X-Portal`) entirely.
- Removed `verify=False` from the Keycloak JWKS fetch, which disabled TLS
  certificate validation on the call that retrieves JWT signing keys.
- Cabinet image uploads now sanitize the client-supplied filename before
  it's used to build the S3 object key, closing a path-traversal risk in
  the shared per-org bucket.

## [0.4.0] - 2026-07-21

### Added
- Structured JSON logging with a per-request `X-Request-ID`, propagated
  through validation-error and unhandled-exception handlers so a
  client-visible error can be traced straight to its server-side log line.
  Frontend `WorkspaceErrorBoundary` now reports caught render errors to a
  new `POST /api/client-errors` endpoint instead of only being visible in
  whoever's browser hit the crash.
- Prometheus `/metrics` endpoint (prometheus-fastapi-instrumentator) plus
  custom counters for record-lock conflicts and stale-task processing, and
  a DB-aware `/health` check.
- Full observability stack in `docker-compose.yml`: Prometheus, Loki,
  Promtail, Grafana, cAdvisor (per-container CPU/memory/network/uptime),
  and a small custom volume-exporter sidecar (cAdvisor can't see data
  inside a mounted named volume, only each container's own writable
  layer). Grafana also gets a read-only Postgres datasource, reusing the
  backend's own DB credentials, for dashboards that need direct access to
  app data rather than request/latency metrics.
- Grafana dashboard: **Digitization Team Productivity** — per-project
  ($project variable) records indexed/QA'ed/released, lots released,
  quality rate, completion %, current/required daily throughput,
  projected vs. proposed completion dates with an on-track status tile,
  a 30-day actual-vs-projected completion trend, and per-user
  productivity (Indexing in blue, Quality/QA in green). Mirrors
  `analytics_service.py`'s existing `project_kpis()`/`burnup_chart_data()`
  formulas so it can't silently disagree with what the app reports.
- Grafana dashboard: **Container Infrastructure** — CPU, memory, and
  uptime per container; real per-volume disk usage; network usage per
  container plus a dedicated external-traffic panel for nginx, the sole
  external-facing ingress/egress in this architecture.

### Fixed
- `stale_checker.py`'s `_tenant_id_for_task` was a hardcoded placeholder
  returning 0, violating `audit_logs.tenant_id`'s FK constraint and
  aborting the whole stale-check run's transaction — no tasks got flagged
  or unlocked. `tenant_id` is now resolved once per task via
  batch→project, before either write, same as the run's other audit event
  already did.

## [0.3.6] - 2026-07-20

### Fixed
- Batches could be created with zero records. `create_indexing_batch`'s
  eligibility check only validated *requested* record ids that turned out
  ineligible — an empty `record_ids` list vacuously passed, so a `Batch`
  row was created with no `Task`/`Record` rows attached. Now rejects an
  empty `record_ids` list outright (backend guard + schema `min_length=1`).
- `create_qc_batches` had no eligibility validation at all — same
  empty-list gap, plus no check that a record belongs to the lot, is
  `qc_pending`, or isn't already claimed by another active QC task. Now
  enforces the same eligibility check `create_indexing_batch` already had,
  and rejects duplicate record ids across assignments in one request.

## [0.3.5] - 2026-07-20

### Added
- Two more indexer skip reasons, `Lapsed` and `Illegible`, alongside the
  existing `Withdrawn`/`Ineligible`/`Excluded` — same terminal-status
  treatment throughout (never blocks batch completion, no data submitted).

## [0.3.4] - 2026-07-20

### Fixed
- Batch assignment no longer reassigns records that are already sitting in
  another batch. `create_indexing_batch` accepted client-supplied record
  ids with no eligibility check beyond cabinet membership; since a record's
  status stays `pending` until its indexer actually starts the task, a
  record already parented to an unstarted batch was still selectable and
  got silently re-parented to a second batch with a competing task,
  orphaning the original assignment. Only records with `status == pending`
  and no existing `batch_id` are now eligible, and the batch-assignment
  picker (`GET /cabinets/{id}/records?status=pending`) excludes
  already-batched records too.

## [0.3.3] - 2026-07-20

### Fixed
- Cabinet image uploads no longer fail with 413 Request Entity Too Large.
  The digitizing portal's nginx server blocks were missing the
  `client_max_body_size` override that lets large scans through the backend
  upload proxy (`POST /cabinets/{id}/upload`) — they fell back to nginx's
  1MB default, well under typical scan sizes.

## [0.3.2] - 2026-07-20

### Added
- `scripts/wipe_project_data.py`: a reviewable, dry-run-by-default admin CLI
  for permanently deleting all records (versions, tasks, lot_records, lots,
  batches, batch_qc_results, matching audit_logs) and S3 images for a single
  project, while leaving the project and its cabinet(s) in place. Requires
  `--confirm` to execute and, without `--yes`, prompts to re-type the
  project name as a final check; always writes a JSON report of every ID
  touched on a real run.

## [0.3.1] - 2026-07-20

### Fixed
- `scripts/bulk_upload.py` now uses the single-endpoint upload flow
  (`POST /cabinets/{id}/upload`) instead of the removed `upload-url`/
  `confirm-upload` pair — the script was broken for every file, not just
  TIFFs. TIFF-to-PDF conversion needs no client-side handling; it already
  happens server-side inside that same endpoint.

## [0.3.0] - 2026-07-20

### Added
- Indexing workspace: an explicit "Complete Batch" action — indexed records stay
  visible and reopenable in My Tasks until the indexer completes the batch
  themselves, replacing the old implicit auto-advance to QA the moment every
  record was indexed/skipped. My Tasks now groups open-batch work into batch
  cards with a per-record detail view instead of a flat list.

### Changed
- TIFF scans are now converted to PDF once, at upload time, instead of being
  re-decoded and re-encoded to PNG at full resolution on every single view —
  the root cause of reported image-loading slowness.
- Cabinet image uploads now stream through the backend instead of going
  browser-direct to MinIO via a presigned URL.

### Fixed
- Cabinet image uploads no longer fail outright in environments where the
  presigned URL's host isn't browser-resolvable; multi-file drag-upload no
  longer hangs on "Uploading X of Y…" forever.
- Customer supervisors assigning QC work no longer see QC agents belonging to
  other customer organizations in the same tenant (also closed a 404-leak
  letting an unrelated org query any project's QC agent list).
- The customer QC screen now renders array/object indexed-data fields (e.g.
  parcel volume/folio pairs) correctly instead of showing "[object Object]" —
  it reuses the same schema-driven form the DE QA screen uses, in a new
  read-only mode.
- My Tasks list views (batch cards, flat list, batch detail) now have proper
  top/right padding instead of running text edge-to-edge under the header.

## [0.2.0] - 2026-07-17

### Added
- Application versioning: a root `VERSION` file, this changelog, `RELEASING.md`
  documenting the release process, `GET /version`, and the running version/commit
  shown in both portals' header.
- Indexing workspace: pressing Enter in a form field now moves focus to the next
  field, in the order fields appear on the form.
- Indexing workspace: Skip and Submit & Complete now auto-advance to the next task
  in the same batch (indexing and QA) instead of returning to the task list, until
  the batch is done.

### Changed
- The indexer's "Disqualify" action is now "Skip", presenting a direct choice of
  **Withdrawn** or **Ineligible** instead of a free-text reason; either becomes the
  record's new status immediately.

### Fixed
- Record images no longer disappear after loading successfully (a stale, revoked
  blob URL could be served back from cache on remount).
- Users are no longer logged out while actively working (the SSO session now stays
  alive during genuine activity instead of idling out silently in the background).

## [0.1.0] - 2026-07-07

Baseline release — the `v0.1.0` git tag was already in place before this changelog
was introduced, so this entry marks the starting point rather than listing granular
history. Future releases should list actual changes under `[Unreleased]` as they
land, moved here at release time.
