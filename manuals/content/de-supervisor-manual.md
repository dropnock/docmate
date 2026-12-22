# DocMate Digitizing Portal — Supervisor User Manual

**For:** Digitization supervisors (and administrators)

This manual explains how to run a digitization project in the DocMate Digitizing Portal: organising your staff, handing out work, following progress, answering your team's questions, and preparing lots, inspecting them and releasing them to the customer.

The examples use a fictitious project, **Acme Land Titles**, for the customer **Acme Archive Corp**. The supervisor is **Sam Okafor**, the indexer is **Tom Reyes** and the QA reviewer is **Alice Grant**. Acme's QC supervisor is **Dana Whitfield**. Your own projects and colleagues will appear in their place.

> **How to read the pictures.** A **red outline** marks the button or area to click in that step.

---

## Contents

1. [Your role and the workflow](#1-your-role-and-the-workflow)
2. [Signing in](#2-signing-in)
3. [Finding your way around](#3-finding-your-way-around)
4. [Staff Assignment: who indexes and who checks](#4-staff-assignment-who-indexes-and-who-checks)
5. [Cabinet Assignment: handing out work](#5-cabinet-assignment-handing-out-work)
6. [Following the work](#6-following-the-work)
7. [Records Management](#7-records-management)
8. [Flagged records](#8-flagged-records)
9. [Lots: preparing a hand-over](#9-lots-preparing-a-hand-over)
10. [The outgoing inspection](#10-the-outgoing-inspection)
11. [Releasing, recalling and the customer's QC](#11-releasing-recalling-and-the-customers-qc)
12. [When the customer rejects a lot](#12-when-the-customer-rejects-a-lot)
13. [Good practice](#13-good-practice)
14. [Signing out](#14-signing-out)
15. [Troubleshooting](#15-troubleshooting)
16. [Glossary](#16-glossary)

---

## 1. Your role and the workflow

You run the digitization team's side of a project. Every record (the scan of one card or page) goes through these stages:

1. **Unassigned.** Scanned records arrive in the project's **cabinet**, waiting to be handed out.
2. **Indexing.** You allocate records to **indexers** in **batches**. They type each record's data from its image, and complete the batch.
3. **QA.** You assign the completed batch to a **QA reviewer**, who checks every record against its image and corrects it.
4. **Lot.** You group QA-passed records into a **lot**: the unit you hand over to the customer.
5. **Outgoing inspection.** You inspect a random sample of the lot, following the **ISO 2859‑1** sampling standard. A lot that passes can be released.
6. **Customer QC.** The customer's reviewers check their own random sample. The customer's QC supervisor decides the lot: **passed**, or **failed** and sent back for correction.

Along the way you answer your indexers' and QA reviewers' questions (**flags**), sometimes with the customer's help, and watch the team's progress and accuracy.

**Why the inspection matters.** Under ISO 2859‑1, the sample decides the whole lot. An error in an **identifier** field (one the customer finds records by, such as a title number) is **critical**, and one critical error rejects the lot; only a few **major** or **minor** errors are allowed. Your outgoing inspection is your chance to catch a lot that would fail before the customer does.

---

## 2. Signing in

Your DocMate administrator gives you the Digitizing Portal address (for this manual's examples `https://www.docmate.local`), your username (your email address) and a password.

**Step 1.** Open the portal address in a web browser. The sign-in page appears with the DocMate logo and your organisation's name.

![The Digitizing Portal sign-in page](images/de-supervisor/01_sign_in_page.png)

**Step 2.** Enter your email address and password, then click **Sign In**. The first time, you're asked to choose your own password: type it twice and click **Submit**.

![Sign-in details entered](images/de-supervisor/02_sign_in_filled.png)

**Step 3.** The portal opens on **Staff Productivity**.

**Staying signed in.** DocMate keeps you signed in while you're working. After about half an hour without any activity, you'll be asked to sign in again.

---

## 3. Finding your way around

![The portal on first sign-in](images/de-supervisor/03_home.png)

- **The menu (left)** lists the pages, under **Operations**: **Cabinet Assignment**, **Lots**, **Staff Assignment**, **Staff Productivity**, **Project KPIs**, **Records Management**, **Flagged Records** and **Cabinets**. **Help** is at the bottom. Administrators also see an **Admin** group (projects, cabinets, organisations, shifts, users and who's online); for them **Cabinets** is in that group.
- **The header (top)** shows the DocMate logo and version, the notifications bell ([Section 8](#8-flagged-records)), your name and **Sign Out**.

![The menu](images/de-supervisor/04_navigation.png)

### Choosing a project

Every page works on one project. Choose it in the **Project** box at the top; the choice stays as you move between pages.

![Choosing a project](images/de-supervisor/05_project_dropdown.png)

### Getting help in the portal

**Help** in the menu opens the DocMate manuals inside the portal: this manual, and the *Indexer* and *Quality Assurance (QA)* manuals your team uses.

![Help: a manual open in the portal](images/de-supervisor/50_help.png)

- **Choose a manual** in the box at the top. The contents list on the left jumps to any section.
- **Open in new tab** shows the manual in its own browser tab.
- **Download PDF** saves a copy to print or read offline, with your organisation's name on the cover and at the foot of every page.

---

## 4. Staff Assignment: who indexes and who checks

Your administrator creates staff accounts and shifts. On **Staff Assignment** you decide which of them work on the project, on which shift, and in which role.

**Step 1.** Choose the shift in **Select shift to manage staff roles**. The shift's staff appear in three columns: **Unassigned**, **Indexer** and **Quality Assurance**.

![Staff Assignment for the day shift](images/de-supervisor/17_staff_assignment.png)

**Step 2.** To change someone's role, click **→ Indexer**, **→ QA** or **→ Unassigned** in their row. The buttons are greyed out while the person is in the middle of a task: they finish it, or you reassign it, first.

**Step 3.** To bring someone onto the project, click **Add Staff**, choose the shift, tick the people and add them.

![Adding staff to the project](images/de-supervisor/18_add_staff.png)

Only people in the **Indexer** column of a shift can be allocated indexing work for it, and only people in **Quality Assurance** can be given QA work.

---

## 5. Cabinet Assignment: handing out work

**Cabinet Assignment** is where records become batches: you allocate unassigned records to indexers, assign completed batches to QA, and send batches back to QA when needed.

![Cabinet Assignment](images/de-supervisor/08_cabinet_assignment.png)

### Unassigned records and holds

**Unassigned records** lists the cabinet's records waiting to be indexed. Records come back here too when your outgoing inspection finds an error in them ([Section 10](#10-the-outgoing-inspection)).

To keep records out of the work you hand out (for example, damaged cards waiting for replacements), put them **on hold**:

**Step 1.** Tick the records and click **Hold selected**.

![Selecting records to hold](images/de-supervisor/09_hold_selected.png)

**Step 2.** Say why, and click **Hold**.

![The reason for the hold](images/de-supervisor/10_hold_reason.png)

Held records move to the **On hold** tab, with the reason, who held them and when. To release them, select them there and cancel the hold; they become available again.

![Records on hold](images/de-supervisor/11_on_hold.png)

### Allocating records to indexers

**Step 1.** Choose the **shift** and the **document type** at the top of the page.

**Step 2.** The **Allocate … pending records to indexers** card lists the shift's indexers. Enter how many records each should get.

**Step 3.** Click **Create Batches**. Each indexer gets one batch, which appears straight away in their **My Tasks**.

![Allocating records to an indexer](images/de-supervisor/12_allocate.png)

Records on hold are never allocated.

### The batches table

**Batches** at the foot of the page lists the cabinet's batches: who indexed each, who checked it and its status.

![The batches table](images/de-supervisor/13_batches.png)

To find a batch in a long table, type part of its ID or name in the search box at the top of the table (for example *Recheck* or *QC Rework*), or choose one or more statuses beside it. The table and the counts follow the filter; clear the box to see every batch again.

- **indexing:** the indexer is working on it. It moves on when they click **Complete Batch**; until then they can correct any record in it.
- **qa review:** waiting for QA, or being checked. Assign it in the **QA** column (below).
- **complete:** every record has passed QA. Its records can go into a lot.

Batches named **QC Rework** hold a single record the customer rejected ([Section 12](#12-when-the-customer-rejects-a-lot)); assign them to QA like any other batch.

### Assigning a batch to QA

**Step 1.** In the batch's row, choose a QA reviewer in **QA agent**. Only staff in the shift's **Quality Assurance** column are listed, so choose the shift at the top first.

**Step 2.** Click **Assign** (**Reassign** to move the batch's waiting records to someone else). The records appear in the reviewer's **My Tasks**.

![Assigning QA](images/de-supervisor/16_assign_qa.png)

### Sending a complete batch back to QA

If a complete batch needs another look (the customer reported errors in that range, or you're not satisfied with the first check), send it back for a second QA round.

**Step 1.** Click **Send back to QA** in the batch's row.

![Send back to QA](images/de-supervisor/14_send_back_button.png)

**Step 2.** Say why. The QA reviewer sees this note on every record. Click **Send back to QA**.

![The reason for the second check](images/de-supervisor/15_send_back_dialog.png)

**Step 3.** The batch returns to **qa review** with its records waiting for QA. Assign a reviewer as above. When every record passes again, the batch is **complete** again.

- **Records in a lot that has gone to the customer can't be sent back.** Recall the lot first ([Section 11](#11-releasing-recalling-and-the-customers-qc)).
- **Records in a draft lot can be,** but the lot's passed inspection no longer counts: inspect the lot again once QA is done.

---

## 6. Following the work

### Staff Productivity

**Staff Productivity** shows each person's work for a day: records done today and in total, their average time per record, their error rate and what they have in progress. Switch between **Indexing** and **QA**, filter by shift and pick the date.

![Staff Productivity](images/de-supervisor/06_staff_productivity.png)

Time is counted only while someone is actively working on a record, so the averages reflect real working time.

### Project KPIs

**Project KPIs** shows how the project is doing overall:

![Project KPIs](images/de-supervisor/07_project_kpis.png)

- **Completion**, **Records Remaining**, **Days to Deadline** and **On Track** compare progress with the project's proposed end date.
- **Daily Throughput** and **Projected End** show the pace and when, at that pace, the work will be done.
- **Suggested Inspection Level** is the ISO 2859‑1 level the customer's recent lot results call for ([Section 10](#10-the-outgoing-inspection)).
- **Error Rate** is the share of records the customer's QC has rejected.
- **Path to Completion** charts the work done so far and the projection.

---

## 7. Records Management

**Records Management** has three tabs.

### Dashboard

Tiles show where the project's work stands: what's being indexed now, batches indexed and QA'd, records indexed, remaining and skipped, and lots at each stage. An orange tile needs your attention: **Batches Blocked by Flags**, for example, counts batches indexers or QA reviewers can't complete until you answer a flag. Click it to go to the flags.

![The Records Management dashboard](images/de-supervisor/37_rm_dashboard.png)

The batch tiles follow the date range at the top; the others are current totals.

### History

**History** lists every batch, with its status, record count, completion date and indexer. Filter by status or date.

![Batch history](images/de-supervisor/38_rm_history.png)

- **Reassign** moves a batch's waiting indexing or QA work to another person: choose the task type, shift and person.

![Reassigning a batch](images/de-supervisor/40_rm_reassign.png)

- **View Details** lists the batch's records with their status and who has each one locked. **View** opens a record's audit timeline (everything that happened to it) and every version of its data. **Force Unlock** frees a record someone left open, for example after their computer crashed.

![A batch's records](images/de-supervisor/39_rm_batch_detail.png)

To look up one record's history without knowing its batch, open **Cabinets**, search the **Records** tab by identifier, filename or record number, and click **History** on its row. The same audit timeline and versions open beside the list. Supervisors can look at the cabinet's records, images and document types there; importing data, uploading images and editing document types are for administrators.

### Review & Requeue

**Review & Requeue** finds individual records by file name, lot and status, shows which lot each is in and who indexed and QA'd it, and lets you act on them:

![Review & Requeue, filtered to one lot](images/de-supervisor/41_rm_review_requeue.png)

- **Lot** limits the list to one lot's records. **Select all … in** *lot* then selects every record that matches, not just the page you see; the number of records selected shows above the table, with **Clear selection** to start again.
- **Requeue → Indexing** returns the selected records to the unassigned pool, to be allocated and indexed again.
- **Requeue → QA** sends the selected records for a fresh QA check. With more than one record, choose how many **QA batches to create**: the records are shared evenly between them, so you can give each batch to a different QA reviewer in Cabinet Assignment. Records from different cabinets or document types always go in separate batches, so you may get more than you ask for. A single record keeps a batch of its own.

![Requeue → QA: how many batches](images/de-supervisor/41b_requeue_batches.png)

- **Mark QA passed** passes records that are waiting for QA (**qa pending**) or failed it (**qa failed**) without a QA review, for example when you've checked them against the cards yourself. Their data stays as it is, their open QA task is closed in your name, and the batch completes if they were the last records waiting. A reason is required and is logged on each record. Records in any other status are refused.

![Mark QA passed, with the reason](images/de-supervisor/41c_mark_qa_passed.png)

- Add a note saying why you requeue: it appears on the record for whoever picks it up.
- A lot that's with the customer (released, in QC or passed) can't have its records requeued: recall it first if the customer hasn't sampled it. A lot the customer **failed** can: to re-check the whole lot, filter by the lot, **Select all** and **Requeue → QA**. You can resubmit the lot once every record is back through QA.
- **Export ZIP** downloads the selected records' data as JSON files.

To send a whole batch back to QA, use **Send back to QA** on Cabinet Assignment instead ([Section 5](#5-cabinet-assignment-handing-out-work)).

---

## 8. Flagged records

Indexers flag a record when they're unsure what to enter, and QA reviewers when they can't settle what a record should say. **Flagged Records** lists them, and the **Stage** column shows which: **Indexing** or **QA**. Until you resolve a flag (or whoever raised it removes it), an indexing batch can't be completed, and a flagged record in QA can't be submitted, so its QA batch can't complete.

![Flagged Records](images/de-supervisor/42_flagged_records.png)

- The tabs show **Open** flags, **Resolved** ones and those **Removed by staff**.
- **Search** looks in the record name, batch, issue, resolution and discussion.
- **All flags / Customer commented / Awaiting our reply** narrows the list to flags the customer has written on, or where the customer wrote the latest message and is waiting for you.

![Flags awaiting the team's reply](images/de-supervisor/43_awaiting_reply.png)

- **Export CSV** downloads the list, with each flag's discussion.

### Answering a flag

**Step 1.** Click **Review**. The record opens with the indexer's question, the image and the record's data.

![Reviewing a flag](images/de-supervisor/44_flag_review.png)

**Step 2.** Write what was decided or done (the indexer sees it on the record) and click **Resolve and remove flag**.

![Resolving a flag](images/de-supervisor/47_resolve.png)

### Asking the customer

Some questions only the customer can answer. Share the flag with them:
- In the list, tick the flags and click **Share with customer**; or, on an open flag, click **Share with customer**.

![Sharing flags with the customer](images/de-supervisor/46_share.png)

The customer's supervisors can then see the record and the question in their portal, and a **Discussion with the customer** opens under the flag. Write in **Reply to the customer** and click **Post**. **Stop sharing** takes the flag back out of the customer's view.

![Replying to the customer](images/de-supervisor/45_flag_reply.png)

### Notifications

The **bell** in the header counts new notifications: flags shared with you, messages in a flag's discussion, flags resolved, a change to the project's general inspection level, and a lot the customer sampled at another inspection level than yours. Click a notification to open the flag, or the Lots page for an inspection-level notice.

![Notifications](images/de-supervisor/48_notifications.png)

---

## 9. Lots: preparing a hand-over

**Lots** lists the project's lots with their status, inspection level and accuracy.

![The Lots page](images/de-supervisor/19_lots_list.png)

| Status | Meaning |
|---|---|
| **Draft** | Being prepared: not yet visible to the customer |
| **Released** | Handed over; the customer hasn't sampled it yet |
| **QC In Progress** | The customer's reviewers are checking their sample |
| **Awaiting customer decision** | The reviewers are done; the customer's QC supervisor is deciding |
| **Passed** | The customer accepted the lot |
| **Failed** | The customer rejected the lot |
| **Remediation** | The customer has sent the lot back for correction |

### Creating a lot

**Step 1.** Click **Create Lot**.

**Step 2.** Enter a **Lot Name** and, if you like, a **Description**.

**Step 3.** Choose the records. Only QA-passed records that aren't in another lot are listed. Tick them, or type a number in **Records in lot** to take that many from the top of the list.

**Step 4.** Click **Create**.

![Creating a lot of 20 records](images/de-supervisor/20_create_lot.png)

The lot is a **draft**. You can still remove records from it: tick them in the lot's **Records** list and click **Remove … from lot**. They stay QA-passed and can go into another lot.

---

## 10. The outgoing inspection

Before a lot can be released, it must pass your outgoing inspection: a review of every field of a random sample of its records.

**Step 1.** Click **Inspect & Release** on the lot.

![Inspect & Release](images/de-supervisor/21_inspect_button.png)

**Step 2.** Choose the **inspection level**: **Normal**, **Tightened** or **Reduced**. Each shows its sample size (*n*) and how many errors of each class it accepts (*Ac*). DocMate marks the **Suggested** level, which follows the ISO 2859‑1 switching rules from the customer's recent lot results; the same level applies to the customer's own sampling of the lot, unless their supervisor overrides it for their sample (you're notified, and the Lots page shows both levels, yours → theirs). If you choose another, the choice is recorded on the lot's history.

The sample sizes also depend on the project's **general inspection level** (I, II or III), which your administrator sets with the AQLs in the project's settings (**Projects**, **Edit**). II is the standard; III draws larger samples (a 3,000-record lot: 200 instead of 125), I smaller ones. The level in force is shown above the levels. The customer's supervisors see it but can't change it, and both sides' supervisors are notified when it changes.

The same settings hold **Customer QC reviewers may correct data** (off by default). When it's on, the customer's QC reviewers can correct a record's data while reviewing it: each correction is saved as a new version of the record, recorded in its history under the reviewer's name, shown to the customer's QC supervisor, and listed in the customer QC results. Both sides' supervisors are notified when it changes.

**Step 3.** Click **Start inspection**. DocMate draws the random sample.

![A draft lot ready to inspect](images/de-supervisor/22_lot_draft.png)

**Step 4.** The inspection opens. The sampled records are listed on the left; each shows its image and data, with **Field Review** below.

![The inspection](images/de-supervisor/23_inspection_workspace.png)

The bar at the top shows the plan (level, code letter, sample size *n* of lot size *N*), a running count of errors in each class against what the plan allows, and how many records you've reviewed.

**Step 5.** For each field, compare the data with the image. Every field starts as **Accepted**. When one is wrong, click **Defective**, choose what's wrong (**Missing**, **Typo** or **Interpretation**) and describe the error; your note appears on the inspection report and on the record when it goes back for correction. The class (critical, major or minor) follows from the field and the error type, as agreed with the customer.

![Marking a field defective](images/de-supervisor/24_mark_defective.png)

A list with more than 10 entries is reviewed as one table, one row per entry. Click a wrong value's cell, mark it **Defective** in the box that opens and click **Done**; the cell turns red and the defect is listed under the table. Each defective part of an entry is a defect of its own. Your administrator can set a list to show as a table whatever its length, or always line by line, with **List review** in the document type's settings; the customer's reviewers see the list the same way.

![A long list reviewed as a table](images/de-supervisor/24b_list_table.png)

**Step 6.** Click **Save review & next**. The next record of the sample opens. You can go back to any record from the list and change your marks with **Update review**.

**Step 7.** When every record is reviewed, click **Complete inspection**.

![Every sampled record reviewed](images/de-supervisor/25_all_reviewed.png)

**Step 8.** DocMate shows the result in advance: how many errors of each class you found against the plan, and whether the lot will be **accepted** or **rejected**. Add a summary note for the report if you like, and click **Complete — accept lot** (or **Complete — reject lot**).

![Completing the inspection](images/de-supervisor/26_complete_inspection.png)

**Cancel inspection** abandons an attempt: it stays on the report as cancelled, and a fresh sample is drawn next time.

### After the inspection

- **Every record with an error goes back for correction**, whatever the result. It returns to the unassigned records on Cabinet Assignment: allocate it again (ideally to the indexer who did it), and it comes back through QA. The indexer sees your marks on the record.
- **If the lot passed,** you can release it once any corrected records are back through QA.
- **If the lot failed,** inspect it again once its records are back: **Re-inspect (new random sample)** draws a fresh sample.

![An inspection that passed with one minor error: release waits for the corrected record](images/de-supervisor/30_failed_inspection.png)

**View inspection report** shows every attempt: the plan, the errors found and the notes. The customer's supervisor sees the report once the lot is released.

![The inspection report](images/de-supervisor/28_inspection_report.png)

---

## 11. Releasing, recalling and the customer's QC

### Releasing a lot

Once the lot's latest inspection has passed and all its records are QA-passed, **Release to Customer** is available in the lot's details.

![Release to Customer](images/de-supervisor/27_inspection_passed.png)

Click it. The lot becomes **Released** and appears in the customer's portal.

![The lot is released](images/de-supervisor/29_lot_released.png)

### Recalling a lot

If you need a released lot back (wrong records went in, say), you can **recall** it as long as the customer hasn't sampled it yet.

**Step 1.** Open the lot with **View** and click **Recall**.

![Recall](images/de-supervisor/31_recall_button.png)

**Step 2.** Give the reason and click **Recall lot**.

![The reason for the recall](images/de-supervisor/32_recall_modal.png)

The lot goes back to draft and disappears from the customer's portal. Its passed inspection no longer counts, so it must be inspected again before it's released. The reason is kept on the lot's history, which the customer sees once the lot is released again.

### Cancelling a lot

If a lot shouldn't go to the customer at all (it was made by mistake, or its records belong in another lot), you can **cancel** it. You can cancel a draft lot, or a released lot the customer hasn't sampled yet. Once the customer has sampled a lot, it can't be cancelled.

**Step 1.** Open the lot with **View** and click **Cancel lot**.

**Step 2.** Give the reason and click **Cancel lot**.

The lot's status becomes **Cancelled** and its records leave it, so you can put them into another lot. An inspection in progress is cancelled. Records the inspection sent back for correction carry on through rework as usual. If the lot had been released, it disappears from the customer's portal and their supervisors are notified. The lot stays in the list; its history shows the reason and which records it held. Cancelling can't be undone.

### Following the customer's QC

The lot's status tells you where the customer's check stands (**QC In Progress**, **Awaiting customer decision**, then **Passed** or **Failed**). Open a lot with **View** to see its records (and which were sampled), its inspections, earlier QC rounds and its **Lot history**: every event on the lot, from creation to the customer's decision.

![A lot's history](images/de-supervisor/36_lot_history.png)

### The customer's QC results

When the customer has decided a lot, **Customer QC results** on the lot shows their verdict.

![Customer QC results](images/de-supervisor/33_customer_qc_button.png)

The report shows the plan and the result (accepted or rejected, by class), the errors per field, and every record sent back with what was wrong, as the customer's QC supervisor left them. If the customer's reviewers may correct data, it also gives the number of **fields corrected by QC reviewers** and lists each correction (record, field, value before and after, and whether the customer's supervisor still ruled the field non-conforming). Corrections stay in the record's data and are in its history. Earlier rounds of a resubmitted lot can be chosen at the top. **Print / Save as PDF** prints it.

![The customer's QC results for a failed lot](images/de-supervisor/34_customer_qc_results.png)

---

## 12. When the customer rejects a lot

When the customer's QC supervisor confirms a lot's result, every record they rejected comes back to your team in a **QC Rework** batch of its own, with the customer's marks on it.

1. **Assign the QC Rework batches to QA** on Cabinet Assignment. The reviewer sees each defect the customer found, and corrects the record.
2. **Resubmit the lot.** The lot is **Failed** (or **Remediation**, if the customer has sent it for remediation; you don't need to wait for them to). Once every rejected record is back through QA, open the lot and click **Resubmit**. The failed QC round is kept on the lot's history, and the lot goes back to draft.
3. **Inspect it again and release it** ([Sections 10](#10-the-outgoing-inspection) and [11](#11-releasing-recalling-and-the-customers-qc)). The customer samples it again in a new QC round.

![A resubmitted lot on its second QC round, with the first round kept](images/de-supervisor/35_lot_qc_rounds.png)

> **Use the customer's results.** The report shows which fields and which kinds of error the customer found. Share the patterns with your indexers and QA reviewers. If one field keeps failing, a clearer instruction may be needed; consider sending batches of the same range back to QA.

---

## 13. Good practice

- **Answer flags quickly.** An open flag stops the indexer from completing their batch, or the QA reviewer from passing the record. Watch the **Batches Blocked by Flags** tile.
- **Inspect as the customer would.** Check every field of every sampled record against the image, and mark what you find. A lot you pass with hidden errors will fail at the customer, at greater cost.
- **Send corrected records back to the person who made the mistake** where you can, so they see what was wrong.
- **Keep the suggested inspection level** unless you have a good reason; it reflects the customer's recent results.
- **Release lots only when you'd be happy for the customer to sample any record.**
- **Watch the trends** on Staff Productivity and Project KPIs: a rising error rate is a sign to coach, clarify instructions or slow down.

---

## 14. Signing out

When you finish work, click **Sign Out** at the top right.

![Sign Out](images/de-supervisor/49_sign_out.png)

You're returned to the sign-in page.

![Signed out](images/de-supervisor/50_signed_out.png)

---

## 15. Troubleshooting

| What you see | What it means / what to do |
|---|---|
| **"Select a project above to continue."** | Choose a project in the **Project** box at the top. |
| **No indexers appear to allocate to** | Choose the shift first; then check on **Staff Assignment** that the shift has people in the **Indexer** column. |
| **No QA reviewers in the QA agent list** | Choose the shift at the top of Cabinet Assignment, and check the shift's **Quality Assurance** column. |
| **An indexer can't complete their batch** | A record still needs indexing, or has an open flag. Check **Flagged Records**. |
| **A QA batch won't complete** | A record still needs checking, or is flagged in QA. Check **Flagged Records**. |
| **Release to Customer is greyed out** | The lot's latest inspection hasn't passed, or records are still in rework. Hover over it to see which. |
| **Recall isn't offered** | The customer has already sampled the lot. |
| **Send back to QA is refused** | The batch's records are in a lot that has gone to the customer, a draft lot is being inspected, or nothing in the batch is QA-passed. |
| **A record is locked by someone who has gone home** | Records Management → History → **View Details** → **Force Unlock**. |
| **Resubmit is greyed out** | Rejected records are still with QA. |

---

## 16. Glossary

| Term | Meaning |
|---|---|
| **Cabinet** | The project's store of scanned records |
| **Record** | The scan of one card or page, with the data typed from it |
| **Batch** | A group of records given to one indexer, then checked by QA |
| **Hold** | Keeping records out of allocation, with a reason |
| **QA** | Quality assurance: the team's check and correction of every record after indexing |
| **Lot** | A group of QA-passed records handed over to the customer together |
| **Outgoing inspection** | Your check of a random sample of a lot before release |
| **Customer QC** | The customer's own check of a random sample of each lot |
| **ISO 2859‑1** | The international sampling standard both inspections follow |
| **Inspection level** | Normal, tightened or reduced: how large the sample is and how many errors it allows |
| **n / Ac / Re** | Sample size; the most errors a class may have and still pass (acceptance number); the number that fails it (rejection number) |
| **Identifier field** | A field the customer finds records by; an error in one is **critical** |
| **Critical / major / minor** | How serious an error is |
| **Flag** | An indexer's question about a record |
| **Recall** | Taking a released lot back before the customer samples it |
| **Remediation** | Correcting the records the customer rejected |
| **Resubmit** | Sending a lot the customer failed back to draft, once its rejected records are corrected, for a new inspection and QC round |
