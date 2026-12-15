# DocMate Customer Portal — Supervisor User Manual

**For:** Customer supervisors

This manual takes a customer supervisor through everything they do in the DocMate Customer Portal, in the order they normally do it: signing in, receiving lots from the digitization team, sampling them, handing the sample to reviewers, acting on the result, answering the team's questions, following the project's progress, and signing out.

The examples use a fictitious customer, **Acme Archive Corp**, and its supervisor **Dana Whitfield**. Acme's reviewers are **Priya Raman**, **Marcus Bell** and **Lena Ortiz**. The digitization team's supervisor is **Sam Okafor**. Your own organisation's name, projects and people will appear in their place.

> **How to read the pictures.** A **red outline** marks the button or area to click in that step.

Reviewers have their own manual, the *Customer Portal — Reviewer User Manual*. It covers the QC Workspace in more depth than [Section 12](#12-the-qc-workspace) here.

> **What's new in version 0.9.10**
> - **You can correct a value yourself.** On projects where QC may correct data, **Correct value** on a field you rule non-conforming puts the right value into the record. The field still counts against the lot ([Section 10](#correcting-a-value-yourself)).
> - **Long lists are reviewed as one table.** A list with more than 10 entries is shown as a table, one row per entry; you click a value to change its mark. Defects still count per part of each entry.
> - **The corrections on the QC report are easier to read.** Long and multi-line values wrap inside the table, on screen and in print, and a list shows one entry per line ([Section 10](#the-qc-inspection-report)).

> **What's new since version 0.9.4**
> - **You confirm each lot's result.** When every sampled record has been reviewed, the lot waits for you as **Awaiting your decision** instead of passing or failing on its own. **Review & decide** shows the records with defects beside their images. You can uphold a reviewer's mark, dismiss it, or change what was wrong, giving a reason for each change, and the lot's result follows your corrected marks. Rejected records go back to the digitization team only when you confirm ([Section 10](#reviewing-the-defects-and-confirming-the-result)).
> - **Reviewers submit their batches.** A reviewer can go back to any record in a batch and change their verdict until they submit the batch. The lot waits until every batch is submitted. On the **QC Batches** page you can see which batches are waiting to be submitted, and submit a fully reviewed batch for a reviewer ([Section 9](#the-qc-batches-page)).
> - **Each entry in a list is checked separately.** A list such as *Encumbrances* is reviewed one part of one entry at a time ("Encumbrances 2 › Reference"), and each defective part is a defect of its own. The defect tabulation adds up the same part across entries ("Encumbrances › Reference") ([Section 10](#the-qc-field-defect-tabulation-iso-projects)).
> - **Help in the portal.** This manual and the training workbooks open from **Help** in the menu, and you can download a PDF copy prepared for your organisation ([Section 4](#getting-help-in-the-portal)).
> - **A new look.** The portal and its sign-in page carry the DocMate logo and colours.

---

## Contents

1. [Your role](#1-your-role)
2. [How a lot moves through customer QC](#2-how-a-lot-moves-through-customer-qc)
3. [Signing in](#3-signing-in)
4. [Finding your way around](#4-finding-your-way-around)
5. [Lots: the list and what each status means](#5-lots-the-list-and-what-each-status-means)
6. [Reading the outgoing inspection report](#6-reading-the-outgoing-inspection-report)
7. [Lot settings and the AQL configuration](#7-lot-settings-and-the-aql-configuration)
8. [Applying the sample](#8-applying-the-sample)
9. [Assigning the sample to reviewers](#9-assigning-the-sample-to-reviewers)
10. [Following QC and reading the result](#10-following-qc-and-reading-the-result)
11. [When a lot fails: sending it for remediation](#11-when-a-lot-fails-sending-it-for-remediation)
12. [The QC Workspace](#12-the-qc-workspace)
13. [Flagged records: guiding the digitization team](#13-flagged-records-guiding-the-digitization-team)
14. [Notifications](#14-notifications)
15. [Project KPIs](#15-project-kpis)
16. [Staff Productivity](#16-staff-productivity)
17. [Record History](#17-record-history)
18. [Signing out](#18-signing-out)
19. [Troubleshooting](#19-troubleshooting)
20. [Glossary](#20-glossary)

---

## 1. Your role

A digitization team indexes your records: they type up the information on each card or page so it can be searched. Before handing the work over, the team checks it twice:
- Their QA staff review each record.
- Their supervisor inspects a sample of every **lot** (a group of records handed over together).

Customer QC is your organisation's own independent check of that work, and you run it.

| You (Customer Supervisor) | Your reviewers (Customer QC agents) |
|---|---|
| See every lot the team releases to you | See only the records assigned to them |
| Choose how lots are sampled (the AQL configuration) | Compare each sampled record with its image |
| Draw the sample and assign it to reviewers | Accept the record, mark defects, or reject it |
| Check the defects reviewers found and confirm each lot's result | Submit each batch once it's reviewed |
| Decide what happens when a lot fails | |
| Answer the team's questions on flagged records | |
| Follow the project's progress, quality and history | |

Only supervisors see the **Lots**, **QC Batches**, **Project KPIs**, **Staff Productivity**, **Record History** and **Flagged Records** pages. The server enforces this, so a reviewer can't open them even by typing the address.

---

## 2. How a lot moves through customer QC

```
 Digitization team                       You and your reviewers
 ─────────────────                       ──────────────────────
 Index → QA → outgoing inspection
            │
            ▼  releases the lot
        ┌──────────┐  Apply   ┌────────────────┐  every batch  ┌────────────────────────┐  Confirm   ┌────────┐
        │ Released │ ───────▶ │ QC In Progress │ ────────────▶ │ Awaiting your decision │ ─────────▶ │ Passed │
        └──────────┘  sample  └────────────────┘   submitted   └────────────────────────┘  decision  └────────┘
              ▲                                                            │
              │                                                            ▼
              │                                        ┌────────┐  Send for     ┌─────────────┐
              │                                        │ Failed │ ────────────▶ │ Remediation │
              │                                        └────────┘  Remediation  └─────────────┘
              │                                                                       │
              └──────────────── team fixes the rejected records and resubmits ────────┘
                                (the lot comes back for QC round 2, 3, …)
```

1. The digitization team **releases** a lot to you after it passes their own outgoing inspection.
2. You **apply a sample**. DocMate picks which records will be checked, and the lot moves to **QC In Progress**.
3. You **assign** the sampled records to reviewers in batches. They review them and **submit** each batch.
4. When every batch has been submitted, the lot is **Awaiting your decision**. You check the defects the reviewers found, correct any marks you disagree with, and **confirm** the result. It follows from the marks as you leave them: **Passed** or **Failed**.
5. If the lot failed, you **send it for remediation**. The team corrects the rejected records and resubmits the lot, and it comes back to you as a new **QC round**.

---

## 3. Signing in

Your DocMate administrator gives you two things:
- **Your organisation's portal address.** For Acme it is `https://acme-archive.docmate.local`. The first part of the address identifies your organisation, so there's no company selector on the sign-in page.
- **Your username and password.** Your username is your email address.

**Step 1.** Open your portal address in a web browser. Chrome, Edge, Firefox and Safari all work. The page shows **"Connecting…"** for a moment, then your organisation's sign-in page appears: the DocMate logo, with your organisation's name under it.

![The Acme Archive Corp sign-in page](images/supervisor/01_sign_in_page.png)

**Step 2.** Enter your email address and password, then click **Sign In**.

![Sign-in details entered](images/supervisor/02_sign_in_filled.png)

**Step 3 (first sign-in only).** The password your administrator gave you is temporary, so you're asked to choose your own. The page says *"You need to change your password to activate your account."*

![Choose a new password](images/supervisor/03_update_password.png)

Type a new password in **New Password** and again in **Confirm password**, then click **Submit**. Leave **Sign out from other devices** ticked unless you have a reason not to.

![New password entered](images/supervisor/04_update_password_filled.png)

**Step 4.** The portal opens on the **QC Workspace**, which is everyone's home page. Supervisors' review queues are usually empty; see [Section 12](#12-the-qc-workspace).

![Home page after signing in](images/supervisor/05_home_qc_workspace.png)

From now on, sign in with your email address and your new password. If you forget it, ask your administrator to reset it; you'll be asked to choose a new one again.

**Staying signed in.** DocMate keeps you signed in while you're working: clicking, typing or scrolling all count. After about half an hour without any activity, you'll be asked to sign in again. Anything you'd already saved is kept.

---

## 4. Finding your way around

![The menu on the left](images/supervisor/06_navigation.png)

**The menu (left).** It has eight pages:

| Menu item | What it is for |
|---|---|
| **QC Workspace** | Reviewing records assigned to you ([Section 12](#12-the-qc-workspace)) |
| **Lots** | Lots released to you: sampling, assigning and results ([Sections 5–11](#5-lots-the-list-and-what-each-status-means)) |
| **QC Batches** | Every batch of review work you've handed out, with Reassign ([Section 9](#the-qc-batches-page)) |
| **Project KPIs** | Progress, deadline and quality figures for a project ([Section 15](#15-project-kpis)) |
| **Staff Productivity** | What each reviewer has done ([Section 16](#16-staff-productivity)) |
| **Record History** | The full audit trail of any record ([Section 17](#17-record-history)) |
| **Flagged Records** | Questions the digitization team has asked you ([Section 13](#13-flagged-records-guiding-the-digitization-team)) |
| **Help** | This manual, the reviewer manual and the training workbooks ([below](#getting-help-in-the-portal)) |

The arrow at the bottom of the menu collapses it to icons. On a phone or narrow window, the menu is behind the **☰** button at the top left.

![The header: notifications bell and Sign Out](images/supervisor/07_header.png)

**The header (top).** From left to right:
- The DocMate logo, the portal's name and the DocMate version.
- The **notifications bell**. The red number is your unread notifications.
- Your name.
- **Sign Out**.

### Getting help in the portal

**Help** in the menu opens the DocMate manuals inside the portal. You see the ones for your role: as a supervisor, this manual, the *Reviewer User Manual* and both training workbooks.

![Help: a manual open in the portal](images/supervisor/07b_help.png)

- **Choose a manual** in the box at the top. The contents list on the left jumps to any section.
- **Open in new tab** shows the manual in its own browser tab, which is handy beside the screen you're working on.
- **Download PDF** saves a copy to print or read offline. The PDF is prepared for your organisation: its name is on the cover and at the foot of every page. Keep these copies within your organisation.

The manuals always match the version of DocMate you're using.

### Choosing a project

Lots, QC Batches, Project KPIs, Staff Productivity, Record History and Flagged Records all show one project at a time. When you first open one of these pages, it asks you to choose a project.

**Step 1.** Click the **Project** box.

![Choose a project to continue](images/supervisor/08_select_project_prompt.png)

**Step 2.** Pick the project from the list.

![The project list](images/supervisor/09_project_dropdown.png)

The project you choose is remembered as you move between pages. It's also part of the page address, so a bookmarked or shared link opens on the same project.

---

## 5. Lots: the list and what each status means

Click **Lots** in the menu and choose a project.

![The Lots page](images/supervisor/10_lots_list.png)

Each row is a lot the digitization team has released to you. Lots the team is still preparing don't appear here.

| Column | Meaning |
|---|---|
| **ID / Name** | The lot's number and the name the team gave it |
| **Status** | Where the lot is (see below) |
| **Inspection level** | **Normal**, **Tightened** or **Reduced**: the ISO 2859‑1 level the lot is sampled at ([Section 7](#7-lot-settings-and-the-aql-configuration)). Once sampled, it's the level the sample was drawn at. |
| **Sample** | The sample taken, as a percentage and a number of records. "—" until you apply a sample. |
| **Accuracy** | The share of sampled records that passed. Shown once every sampled record has been reviewed, and updated as you correct marks. |

| Status | What it means | What you do next |
|---|---|---|
| **Released** | Handed over and waiting for you | [Apply a sample](#8-applying-the-sample) |
| **QC In Progress** | Sampled, and reviewers are working on it | [Assign](#9-assigning-the-sample-to-reviewers) any sampled records not yet assigned, then [follow progress](#10-following-qc-and-reading-the-result) |
| **Awaiting your decision** | Every batch has been reviewed and submitted | [Review the defects and confirm the result](#reviewing-the-defects-and-confirming-the-result) |
| **Passed** | QC is finished and the lot met your quality standard | Nothing. The lot is accepted. |
| **Failed** | QC is finished and the lot did not meet your standard | [Send it for remediation](#11-when-a-lot-fails-sending-it-for-remediation) |
| **Remediation** | Sent back to the team to correct the rejected records | Wait for the team to resubmit it |

Each row has these buttons:
- **Review & decide**, on a lot awaiting your decision, opens the QC review where you confirm the result ([Section 10](#reviewing-the-defects-and-confirming-the-result)). On a decided lot the same page opens as **QC results**, read-only.
- **Inspection report** shows the digitization team's own check of the lot.
- **Settings** opens the lot's details, the project's AQL configuration, the sample and the history.
- **Assign to QC** hands sampled records to reviewers in batches. It's greyed out until a sample has been applied.

The list refreshes itself every few seconds.

---

## 6. Reading the outgoing inspection report

Before releasing a lot, the digitization team's supervisor inspects a random sample under ISO 2859‑1. The lot is released only if that inspection passes. The report tells you what they checked and what they found.

**Step 1.** Click **Inspection report** on the lot's row.

![Opening the inspection report](images/supervisor/11_lots_inspection_report_button.png)

**Step 2.** Read the report.

![The outgoing inspection report](images/supervisor/12_inspection_report.png)

The report shows:
- The lot's **inspection level** (Normal, Tightened or Reduced) and, for each attempt, the **general inspection level** (I, II or III).
- **Lot size (N)**, the **sample size code letter** and the **sample size (n)** of the plan the inspector used.
- **Non-conformities** found in each class (critical, major and minor), and how many sampled records had any.
- A table with one row per class: its **acceptance (Ac)** and **rejection (Re)** numbers, how many were **found**, and whether that class was **within limit**. **Decision** explains the result in one line, for example *"Accepted — every class is within its acceptance number."*
- **Random selection seed.** This makes the sample reproducible: anyone can confirm which records the random draw chose.
- **Sampled records**, showing each record, its version and the inspector's finding.
- **The inspector's note.**

If the lot was inspected more than once, every attempt is listed, for example a failed inspection followed by a passed re-inspection.

Click **Print / Save as PDF** to keep a copy. Close the report with the **×**.

> The team's inspection doesn't replace your QC. It's evidence of how they checked the work before handing it over.

---

## 7. Lot settings and the AQL configuration

Click **Settings** on a lot's row to open its details on the right.

![Opening a lot's settings](images/supervisor/13_lots_settings_button.png)

![Lot Settings: the AQL configuration and the sample](images/supervisor/14_lot_settings_aql.png)

From top to bottom, the panel shows:
- The lot's **status** and, once known, its **accuracy**.
- The **AQL configuration** (below).
- The **sample**, with the acceptance and rejection numbers for each defect class.
- The **QC field defect tabulation**, once reviewers have started.
- **Earlier QC rounds**, if the lot has been resubmitted.
- **Records, showing which were chosen.** Sampled rows are highlighted.
- **Lot history**.

### Inspection levels

Every lot is sampled at one of three ISO 2859‑1 **inspection levels**:

| Level | What it means |
|---|---|
| **Normal** | The standard sample size and acceptance number. Projects start here. |
| **Tightened** | Stricter: larger samples and/or fewer defects allowed. Used after rejected lots. |
| **Reduced** | Smaller samples. Used after a run of accepted lots. |

DocMate works out a **suggested level** for the next lot from your recent QC results (*switching*, see the settings below). The digitization team's supervisor **sets each lot's level** when they inspect it before release, and normally follows the suggestion. Your sample for that lot is drawn at the same level unless you **override** it when you apply the sample ([Section 8](#8-applying-the-sample)). You can see each lot's level in the **Inspection level** column of the Lots page and in its **Sample** card.

In the example, LT‑2026‑01 was sampled at **Normal** (13 of its 40 records). LT‑2026‑02 then failed its first QC round, so the suggested level became **Tightened**, and the lots released after it were inspected and sampled at Tightened (20 of 40 records).

### Defect classes

Each defective field your reviewers find is one **non-conformity**, and each non-conformity belongs to one of three classes:

| Class | Which errors | Typical AQL |
|---|---|---|
| **Critical** | Any error in an **identifier field**: a field that identifies the record, such as the title number or the registered owner. The digitization team marks these fields in the document type, and reviewers see them tagged **Identifier**. | **Zero tolerance**: one critical defect rejects the lot |
| **Major** | Errors of a type your agreement classes as major. By default, **missing data** (a value on the image that wasn't entered). | 1.5 % |
| **Minor** | Errors of a type your agreement classes as minor. By default, **typographic errors** (wrong, extra or swapped characters) and **interpretation errors** (the source was read or understood wrongly). | 4.0 % |

When reviewers mark a field defective, they say what was wrong: **Missing**, **Typo** or **Interpretation**. DocMate works out the class from that and from whether the field is an identifier.

Each class has its own AQL, and so its own **acceptance number (Ac)** and **rejection number (Re)**. One sample is drawn per lot, at the size the strictest class needs. The lot is **accepted only when every class is within its acceptance number**.

### The AQL configuration

These settings belong to the **project**, not to one lot. A change applies to every lot you sample from then on, and doesn't change lots already sampled.

| Setting | Meaning |
|---|---|
| **Suggested level for next lot** | **Normal**, **Tightened** or **Reduced**: the level the switching rules suggest for the next lot (see above) |
| **Consecutive passes / failures** | The run of passed or failed lots that drives switching |
| **Sampling method** | **ISO 2859‑1 (computed):** DocMate works out the sample size and the acceptance numbers from the lot size, the AQLs and the lot's inspection level. **Manual rate:** you choose a percentage of the lot. |
| **Quality requirement per class (AQL %)** | One AQL for each class: **Critical**, **Major** and **Minor**. Choose from 0.65 %, 1.0 %, 1.5 %, 2.5 %, 4.0 % and 6.5 %; critical can also be **Zero tolerance**. A lower AQL is stricter. The same AQLs apply at every inspection level; the level changes the sample size and acceptance numbers. |
| **Classification agreement** | For each kind of error (**Missing data**, **Typographic error**, **Interpretation error**), whether it counts as **Major** or **Minor**. Errors in identifier fields are always critical. |
| **QC reviewers may correct data** | **Yes** when your reviewers may correct a record's data while reviewing it (see [Corrections made by reviewers](#corrections-made-by-reviewers)). **Shown here only:** the digitization team sets it in the project's settings, and you're notified when it changes. |
| **General inspection level** | Which column of ISO 2859‑1's table turns a lot's size into a sample size. **II (standard)** is the default. **III** draws larger samples (for example, a 1,000-record lot gets code letter K instead of J), **I** smaller ones. Applies to lots inspected from now on. **Shown here only:** the digitization team sets it in the project's settings, and you're notified when it changes ([Section 14](#14-notifications)). |
| **Passes to reduce** | The number of accepted lots in a row after which the suggested level moves from tightened back to normal, or from normal to reduced |
| **Failures to tighten** | The number of rejected lots in a row after which the suggested level moves from normal to tightened. Under reduced inspection, a single rejected lot suggests normal again. |

**Switching** uses each lot's **first** QC round only. A resubmitted lot's later rounds never change the suggested level.

Hover over the **?** beside a setting for a short explanation. To change the settings, edit the values and click **Save Configuration**. The digitization team's supervisor uses the same AQLs and agreement for their own inspection before release.

> Agree the AQLs, the classification agreement and the general inspection level with the digitization team before the project starts. If you need a different general inspection level, ask the digitization team to change it. Changing them part-way makes lots harder to compare. Lots already sampled keep the settings they started with.

---

## 8. Applying the sample

Applying the sample picks, at random, which records your reviewers will check. Do this once for each lot with status **Released**.

**Step 1.** Open the lot's **Settings**.

**Step 2.** In the **Sample** card, check the figures.
- **ISO projects** show the lot's **inspection level**, the **ISO sample size**, and each class's **AQL**, **acceptance number (Ac)** and **rejection number (Re)**. In the example, LT‑2026‑05 is at **Tightened**, so 20 of its 40 records are sampled. No critical or major defect is allowed (Ac 0), and one minor defect is (Ac 1).
- To sample this lot at another level, choose **Normal**, **Tightened** or **Reduced** above the figures; they update to match. The level the digitization team set is shown underneath. Your choice applies to this lot only, is recorded on the lot's history, and the digitization team is notified.
- **Manual-rate projects** show a slider instead. Set the percentage, and the panel tells you roughly how many records that is.

**Step 3.** Click **Apply ISO Sample**. On manual-rate projects, the button is **Apply Sample**.

![Apply the ISO sample](images/supervisor/15_lot_settings_apply_sample.png)

**Step 4.** A message, **"Sample applied — records selected for QC"**, confirms it. The lot is now **QC In Progress**. In **Records, showing which were chosen**, the sampled records are highlighted and marked **Sampled**.

![The sample applied](images/supervisor/16_sample_applied_records.png)

> A sample can't be redrawn once applied: a sample you could change wouldn't be a fair random sample. If you applied it by mistake, contact the digitization team.

Close the panel with the **×** at its top left.

---

## 9. Assigning the sample to reviewers

You hand sampled records out in **QC batches**. A batch is a set of records that goes to one person's QC Workspace. You choose how many batches to create and how many records go in each, so you can hand out the whole sample at once or a part of it now and the rest later.

**Step 1.** Click **Assign to QC** on the lot's row.

![Assign to QC](images/supervisor/17_lots_assign_button.png)

The panel has three parts:
- **Assign batches**, the form for handing out records. Its title says how many sampled records are still unassigned.
- **QC batches for this lot**, the batches already handed out.
- **Sampled records**, every sampled record with who it's assigned to and how its review is going.

![The Assign to QC panel](images/supervisor/18_assign_drawer.png)

**Step 2.** Fill in the form:
- **Number of batches:** how many batches to create now.
- **Records per batch:** how many records go in each batch.
- **Document type:** the kind of record in the lot, here *Land Title Card*. This decides which fields reviewers check. A project with only one document type fills it in for you.
- **Assign to:** start typing a name and pick one or more people. You can pick reviewers, other supervisors, or yourself (marked **(you)**).

The line under **Assign to** shows what will happen. Batches go to the people you picked in turn. In the example, 3 batches of 4 records hand out 12 of the 20 sampled records: 2 batches (8 records) for Priya and 1 batch (4 records) for Marcus. The other **8 stay unassigned for later**.

**Step 3.** Click **Assign 3 batches**. The button shows the number of batches you're creating.

![The assignment filled in](images/supervisor/19_assign_filled.png)

**Step 4.** A message, **"3 QC batches assigned"**, confirms it. The records appear straight away in each person's QC Workspace. The form's title now shows how many records are still unassigned; you can come back at any time and assign them in the same way.

The new batches are listed under **QC batches for this lot**, with who holds each one and its progress.

![The batches created](images/supervisor/20b_assign_batches_table.png)

> **Tips**
> - Share a sample between two or more reviewers so no one person's judgement decides a lot.
> - A lot waits for your decision only when **every** sampled record has been reviewed and every batch submitted, so don't leave records unassigned for long.
> - Only active reviewers and supervisors from your own organisation can be chosen. If someone is missing, ask your administrator to add them or reactivate their account.

### The QC Batches page

Click **QC Batches** in the menu to see every batch handed out on the project, across all its lots. Newest batches are at the top.

![The QC Batches page](images/supervisor/20c_qc_batches.png)

| Column | Meaning |
|---|---|
| **Batch** | The batch's name. Hover over it to see the full name. |
| **Lot** | The lot the batch's records come from |
| **Assigned to** | Who holds the batch. A blue name still has records open; hover over it to see how many. Supervisors are marked **· supervisor**. |
| **Progress** | Records reviewed out of the batch's total. Hover over the bar for the breakdown: passed, rejected, in progress and not started. A fully reviewed batch is tagged **Reviewed, not submitted** until its reviewer submits it, then **Submitted**. |
| **Created** | When the batch was handed out |

To narrow the list, click the filter icon in the **Assigned to** column to pick people, or in the **Progress** column to show only batches that are **Not started**, **In progress**, **Reviewed, not submitted** or **Submitted**.

**Submitting a batch for a reviewer.** Reviewers submit their own batches once they've checked them ([Section 10](#10-following-qc-and-reading-the-result)). If a reviewer has reviewed every record but can't submit, for example because they're away, click **Submit** on the batch's row and confirm. After that, its reviews can't be changed by the reviewer.

### Reassigning a batch

If a reviewer is away or has too much work, move their open records to someone else.

**Step 1.** Click **Reassign** on the batch's row. It's greyed out once every record in the batch has been reviewed (the row then offers **Submit** instead).

![Reassign a batch](images/supervisor/20d_qc_batches_reassign_button.png)

**Step 2.** Pick the person to take over, then click **Reassign**.

![Choosing who takes over](images/supervisor/20e_reassign_modal.png)

The batch's **open** records move to that person. Records already reviewed stay with whoever reviewed them. If someone had a record open, it starts again from the beginning for the new person, so anything they hadn't recorded on it is lost.

**Step 3.** A message, for example **"4 open records reassigned"**, confirms it.

![The batch reassigned](images/supervisor/20f_reassigned.png)

You can also reassign from the **QC batches for this lot** list in the **Assign to QC** panel.

---

## 10. Following QC and reading the result

Open the lot's **Settings** at any time to see how QC is going. In the **Records, showing which were chosen** list, each sampled record's status changes as reviewers work:
- **qc pending:** waiting for review.
- **qc passed:** accepted.
- **qc failed:** rejected.

Reviewers can go back and change a verdict until they **submit** their batch, so these statuses can still change while the lot is **QC In Progress**. The **QC Batches** page shows which batches have been submitted ([Section 9](#the-qc-batches-page)).

### How the result is worked out

- **ISO projects.** Reviewers mark each field as accepted or defective, and say what was wrong with each defective field. DocMate counts the defects in each class (critical, major and minor). The lot **fails** if any class reaches its **rejection number**. Otherwise, with every class within its acceptance number, it **passes**.
- **Manual-rate projects.** Reviewers pass or reject whole records. The lot **passes** when at least **90 %** of the sampled records passed.

DocMate works this out as the reviewers go, but nothing is final until you confirm it. When the last batch is submitted, the lot's status becomes **Awaiting your decision**, and its **Settings** show a blue banner with a **Review & decide** button.

### Reviewing the defects and confirming the result

Before you confirm, check the defects the reviewers found. A reviewer can misread a card too, and every defect you confirm counts against the lot and sends its record back to the digitization team.

**Step 1.** Click **Review & decide** on the lot's row.

![Review & decide on a lot awaiting your decision](images/supervisor/24a_review_decide_button.png)

**Step 2.** The QC review opens.

![The QC review](images/supervisor/24b_qc_review.png)

- **The bar at the top** shows the defects found in each class against what the class allows (for example **Minor 3 / 1**: three found, one allowed), what the lot will do (**Lot will pass** or **Lot will fail**), how many records are rejected, and **Confirm decision**.
- **The list on the left** (**To review**) shows the records with defects or corrections, each with how many it has and who reviewed it. Click **All** to see every sampled record.
- **The rest of the screen** shows the selected record's image and indexed data. Scroll down to **Field review** to see the reviewer's mark on each field, with the error type, class and note.

**Step 3.** Click each record in turn and compare the marked fields with the image.
- **The reviewer is right:** leave the mark as it is.
- **The field is in fact correct:** click **Accepted** to dismiss the defect.
- **The field is wrong, but not as the reviewer said:** keep **Defective** and pick another error type. The class follows from the error type, as it does for reviewers.
- **The reviewer missed an error:** click **Defective** on an accepted field and choose what was wrong.

Each change asks for a **reason**: say what you saw on the card. In the example, Lena marked *Date registered* on record 89 as a typo. Dana checks the card, finds the date matches what was entered, clicks **Accepted** and writes *"Checked the card: it reads 1975-07-16, as entered."*

**Step 4.** Click **Save changes**. **Discard** puts the record back as it was. Save or discard before moving to another record.

![Dismissing a defect, with the reason](images/supervisor/24c_change_mark.png)

A message, **"Changes saved"**, confirms it. The record is tagged **Changed**, and the counts at the top update straight away: in the example, minor defects drop from 3 to 2. The reviewer's own mark is kept beside yours, and the change is recorded in the record's history with your name and reason.

**Step 5.** When you've been through the records, click **Confirm decision**.

![Changes saved: confirm the decision](images/supervisor/24d_changed.png)

**Step 6.** Check the summary: the result for each class, whether the lot will be accepted or rejected, how many records will go back to the digitization team, and how many records you changed. Click **Confirm — accept lot** or **Confirm — reject lot**. **Cancel** takes you back to the review.

![Confirming the decision](images/supervisor/24e_confirm_decision.png)

In the example, LT‑2026‑03 is still rejected after Dana's change. It was sampled at Tightened, where no major defect and one minor defect are allowed: one encumbrance on a card wasn't entered (major), and a folio was mistyped and a district misread (two minor).

**Step 7.** You're returned to the Lots page, which shows the new status. An accepted lot is **Passed**. A rejected lot is **Failed**, ready to [send for remediation](#11-when-a-lot-fails-sending-it-for-remediation).

![The lot decided](images/supervisor/24f_lot_decided.png)

> - **You can't change the result directly.** It always follows the sampling plan applied to the marks as you leave them. To accept a lot, the marks themselves must be within the limits.
> - **Confirming is final.** After it, the review opens read-only (as **QC results**), and records still rejected go back to the digitization team's QA for correction.
> - **On a manual-rate project**, the review shows each record as **Passed** or **Rejected**. You can change a record's result, with a reason, in its **Record result** card.

### Corrections made by reviewers

On projects where your reviewers may correct data, the review also shows what they changed:

- The bar at the top counts the **fields corrected by reviewers**, and the list on the left tags each record with how many fields were corrected. **To review** lists the records with defects or corrections; **All** lists every sampled record.
- In **Field review**, a corrected field is shaded blue and tagged **Corrected by** *reviewer*, with the old value struck through and the new value beside it.
- A correction stays in the data. If it hides a non-conformity (the team's entry was wrong and should count against the lot), click **Defective** on the field, choose what was wrong and give a reason, as for any change to a reviewer's mark. The reviewer's correction is kept either way.

### Correcting a value yourself

On the same projects (where **QC reviewers may correct data** is **Yes**), you can also put a wrong value right while you review the lot. This is for a field that is non-conforming: one marked **Defective**, by the reviewer or by you. The defect isn't the reason the record goes back, and the data the team delivers should be right.

**Step 1.** On a field marked **Defective**, click **Correct value**. If you've changed marks on this record and not saved them, save or discard them first.

![Correct value on a non-conforming field](images/supervisor/24g_correct_value.png)

**Step 2.** The box shows the value as it is now. Enter the right value (for a list, edit its entries) and click **Save correction**.

![Entering the right value](images/supervisor/24h_correct_value_box.png)

**Step 3.** A message, **"Value corrected"**, confirms it. The field is tagged **Corrected by** with your name, with the old value struck through and the new one beside it.

![The value corrected](images/supervisor/24i_value_corrected.png)

> - **A correction doesn't change the ruling.** The field stays **Defective** and still counts against the lot. If the field was right all along, dismiss the defect with **Accepted** instead.
> - **Only non-conforming fields** can be corrected, and only until you confirm the decision. A required field can't be left empty.
> - Each correction is saved as a new version of the record, recorded in its history under your name, and listed on the QC report with the value before and after.

### The QC inspection report

Once you've confirmed a lot's result, **QC report** on its row in the Lots page opens the report of your QC: the sampling plan and result, the defects by field, the records sent back with their defects and, at the bottom, **Fields corrected by QC reviewers**: each correction (your reviewers' and yours) with the record, the field, the value before and after, who made it and the ruling on the field. Long values and lists wrap inside their column, one list entry per line, on screen and when printed. The summary at the top gives the total number of corrected fields and how many were still ruled non-conforming. For a resubmitted lot, choose the round. **Print / Save as PDF** prints it. The digitization team sees the same report, without your reviewers' names.

### The QC field defect tabulation (ISO projects)

![A passed lot: status and accuracy](images/supervisor/21_passed_lot_top.png)

![QC field defect tabulation](images/supervisor/22_passed_lot_tabulation.png)

The first table has one row per class: its **AQL**, **acceptance (Ac)** and **rejection (Re)** numbers, the defects **found**, and the **result**: **Within limit** or **Rejects lot**.

Below it, for each field, the tabulation shows the following. A list field's parts are counted across all entries: **Encumbrances › Reference** adds up the reference of every encumbrance on every record.
- whether the field is an **identifier** (any error in it is critical);
- how many times it was marked **defective** (after your changes in the QC review);
- **by class:** how many of those defects were critical, major or minor;
- **what was wrong:** missing data, typographic or interpretation errors;
- how many times it was **accepted**;
- which **QC agents** marked it.

Use the tabulation to see which fields cause most of the errors, and what kind of errors they are, and raise those with the digitization team.

### Lot history

At the bottom of the panel, **Lot history** lists everything that has happened to the lot: release, sampling, your decision, remediation and so on. Each entry shows who did it and when. Click **Lot history** to expand it.

![Lot history](images/supervisor/23_lot_history.png)

---

## 11. When a lot fails: sending it for remediation

Once you've confirmed a rejection ([Section 10](#reviewing-the-defects-and-confirming-the-result)), the lot is **Failed**. A failed lot shows a red banner at the top of its **Settings**, saying which classes failed. In the example: *"Lot failed QC — major and minor non-conformities reached the rejection number."*

![A failed lot](images/supervisor/24_failed_lot.png)

**Step 1.** Scroll down to the **QC field defect tabulation** to see which fields were defective. In the example, LT‑2026‑03 was sampled at Tightened, where no major defect and one minor defect are allowed. After Dana's review there is one major defect (an encumbrance on the card that wasn't entered) and two minor ones (a mistyped folio and a misread district), so both the major and the minor class reject the lot. Each rejected record also keeps the reviewer's note, which you can see in [Record History](#17-record-history).

![The failed lot's defects](images/supervisor/25_failed_lot_tabulation.png)

**Step 2.** Click **Send for Remediation** in the red banner.

**Step 3.** A message, **"Lot sent for remediation"**, confirms it. The lot's status changes to **Remediation**.

![The lot in remediation](images/supervisor/26_remediation_status.png)

### What happens next

1. Every record still rejected when you confirmed the decision has already gone back to the digitization team's QA, who correct it. The team sees each defect you confirmed, with its note.
2. When all of them are fixed, the team **resubmits** the lot. They can do this whether or not you've sent it for remediation: sending it tells the team you've finished with the failed round. They inspect it again, and it comes back to you as **Released** on its next **QC round**.
3. You apply a fresh sample and assign it, exactly as before ([Sections 8–9](#8-applying-the-sample)). Records that passed last time can be sampled again.

A resubmitted lot's **Settings** shows an **Earlier QC rounds** card. It summarises every finished round: its result, inspection level, sample, accuracy, defects and completion date. In the example, LT‑2026‑02 failed round 1 (13 of 40 records, sampled at Normal) with one critical defect, a mistyped registered owner, and is now on round 2 at Tightened.

![Earlier QC rounds](images/supervisor/27_earlier_qc_rounds.png)

> Only a lot's first round counts towards the suggested inspection level ([Section 7](#7-lot-settings-and-the-aql-configuration)).

The lot list after these steps:

![The Lots page after sampling, assigning and remediation](images/supervisor/28_lots_list_after.png)

---

## 12. The QC Workspace

As a supervisor you see the **QC Workspace** too, because it's everyone's home page. It lists the records assigned to **you**. Usually that's nothing, and it shows *"No QC tasks assigned to you"*.

You can review records yourself by picking your own name (marked **(you)**) when you assign batches ([Section 9](#9-assigning-the-sample-to-reviewers)), or another supervisor can assign some to you. They then appear in your QC Workspace, and you review them exactly as a reviewer does, submitting the batch when you're done. How reviewing works is described in the *Reviewer User Manual*.

---

## 13. Flagged records: guiding the digitization team

Sometimes an indexer can't tell how a record should be entered. A name might be crossed out, a corner torn off, or a date impossible. They **flag** the record. When the team needs your organisation's decision, their supervisor **shares** the flag with you. You see the record and the question, and reply in a discussion with the team.

Everything in a discussion is kept in the record's audit trail.

**Step 1.** Click **Flagged Records** in the menu. The **Open** tab lists the flags shared with you that are still waiting for an answer.

![Flagged Records](images/supervisor/34_flagged_records.png)

The **Messages** column counts the posts in each discussion.

**Finding a flag.** Type in the search box above the list to find flags by record name, identifier or number, by batch, by the team's question, by the resolution, or by anything said in the discussion. The list narrows as you type, and the count beside the box says how many flags match in the tab you're on. To search resolved or withdrawn flags, switch tab first. Clear the box to see every flag again.

![Searching flagged records](images/supervisor/34b_flag_search.png)

**Step 2.** Click **Review** on a flag.

![Open a flag](images/supervisor/37_flag_review_button.png)

**Step 3.** The panel shows:
- the team's question, in the yellow box;
- the discussion so far;
- the record's image and indexed data, further down. You can zoom and rotate the image as in the QC Workspace.

![A shared flag with its discussion and the record](images/supervisor/38_flag_drawer.png)

**Step 4.** Type your guidance in the box, saying how the team should process the record, and click **Post**.

![Writing a reply](images/supervisor/39_flag_reply.png)

![The reply posted](images/supervisor/40_flag_reply_posted.png)

Your message appears straight away, and the team's supervisors are notified. They can reply in turn. When they've acted on it, they **resolve** the flag and record what was done.

**Resolved and Withdrawn flags.** Use the tabs at the top right:
- **Resolved** lists flags the team has closed, with their resolution.
- **Withdrawn** lists flags the indexer removed themselves, for example because they found the answer.

Click **View** to read the whole exchange.

![Resolved flags](images/supervisor/41_flagged_resolved.png)

![A resolved flag](images/supervisor/42_flag_resolved_drawer.png)

> You can only post on **open** flags that have been shared with you. Only the digitization team can resolve a flag. If they stop sharing a flag, it disappears from your list.

---

## 14. Notifications

The bell in the header shows how many unread notifications you have.

![The notifications bell](images/supervisor/35_bell.png)

You're notified when the digitization team:
- shares a flagged record with you;
- posts in a flag's discussion;
- resolves a shared flag;
- stops sharing a flag;
- changes the project's general inspection level;
- cancels a lot it had released to you before you sampled it (the lot then disappears from your Lots page).

Click the bell to see your latest notifications. Unread ones are highlighted.
- Click a notification to go straight to that flag, or to the Lots page for an inspection-level change.
- Click **Mark all read** to clear the count.

![Notifications](images/supervisor/36_notifications.png)

The bell checks for new notifications every 30 seconds.

---

## 15. Project KPIs

Click **Project KPIs** and choose a project to see how the work is going.

![Project KPIs](images/supervisor/29_project_kpis.png)

| Figure | Meaning |
|---|---|
| **Completion** | The share of the project's records that the digitization team has finished |
| **Records Remaining** | Records not yet finished |
| **Days to Deadline** | Days left until the project's agreed end date |
| **On Track** | **Yes** if, at the current rate, the work will finish by the deadline |
| **Daily Throughput** | Records the team finished per day, averaged over the last 7 days |
| **Projected End** | When the work will finish at the current rate |
| **Lots Quality Checked** | QC rounds your organisation has completed. A lot that failed and was checked again counts twice. |
| **Lots Rejected** | QC rounds that failed |
| **Records Passed** | Sampled records your reviewers passed |
| **QC Daily Throughput** | Records your reviewers checked per day |
| **Suggested Inspection Level** | The level the switching rules suggest for the next lot, and the current run of failed lots ([Section 7](#7-lot-settings-and-the-aql-configuration)) |

- **Path to Completion** plots records finished over time. The dashed line marks the deadline.
- **Lots Processed** lists every lot released to you, with:
  - its QC round (rounds after the first are highlighted);
  - its release date;
  - its inspection level;
  - when QC finished;
  - the result;
  - its critical, major and minor errors.

The page refreshes every minute.

---

## 16. Staff Productivity

Click **Staff Productivity** to see what each of your reviewers has done. Choose a date with the date picker; it starts on today.

![QC Staff Productivity](images/supervisor/30_staff_productivity.png)

| Column | Meaning |
|---|---|
| **Today** | Records the reviewer finished on the chosen date |
| **Total** | Records the reviewer has finished on this project |
| **Avg Time** | The average time spent on each record |
| **Error Rate** | The share of the reviewer's records that they rejected |
| **In Progress** | Records the reviewer has open right now |

**How time is counted.** DocMate counts only the time a reviewer is actually working on a record: the record is open, the window is in front, and they've clicked, typed or scrolled in the last few minutes. If they leave a record and come back to it later, the two sittings are added together; the time in between isn't counted. Records reviewed before version 0.9.3 were timed from the last time they were opened to when they were finished.

### Time per record

**Step 1.** Click a reviewer's name, or their **Avg Time**, to see every record behind the figures.

![Click a reviewer's name](images/supervisor/30b_productivity_name.png)

**Step 2.** The panel lists each record they reviewed, with its batch, when they started and finished it, the **time** spent, the number of **sessions** (sittings) it took, and the **outcome** (**Passed** or **Rejected**). Above the list are the totals: records finished, total time, average, median, fastest and slowest, and how many records were **reopened** (took more than one session).

![Time per record](images/supervisor/30c_time_per_record.png)

- The dates at the top start on the day chosen on the report. Change them to look at a longer period, or click **All time**.
- Click the **Time** or **Finished** column heading to sort by it.
- Click **Download CSV** to get the list as a spreadsheet.

> A high error rate isn't necessarily a problem. It may simply mean the reviewer got a weak part of a lot. Compare reviewers over several lots before drawing conclusions.

---

## 17. Record History

**Record History** shows the complete, unchangeable audit trail of any record: who created, indexed, checked, rejected and corrected it, and when.

**Step 1.** Click **Record History** and choose the project.

![Record History](images/supervisor/31_record_history_empty.png)

**Step 2.** Choose a **batch**. Records that customer QC rejected are moved to their own **QC Rework** batch while they're being corrected, which makes them easy to find.

![Choose a batch](images/supervisor/31b_record_history_batch_list.png)

**Step 3.** Choose a **record**. You can type part of its name or number to search.

![Choose a record](images/supervisor/31c_record_history_record_list.png)

**Step 4.** The **Audit Timeline** tab lists every event in order, with who did it and when. Some events also show the details recorded with them.

![A record's audit timeline](images/supervisor/32_record_history_timeline.png)

The example record shows its whole journey:
1. created;
2. indexed by the team (*Indexing submitted*);
3. passed by their QA;
4. **rejected** by Acme's reviewer Marcus Bell (*QC rejected*);
5. corrected by the team's QA (*Version created: rework_after_customer_rejection*);
6. passed again.

**Step 5.** The **Versions** tab shows each saved version of the record's data in full, with the reason it was saved:
- *initial_indexing*: the first version.
- *correction*: the indexer fixed their own entry before the batch was finished.
- *rework_after_qa*: re-entered after the team's own QA rejected it.
- *rework_after_customer_rejection*: corrected after your reviewers rejected it.
- *supervisor_requeue*: sent back by the team's supervisor.

Compare versions to see exactly what changed. In the example, the correction changed the registered owner from *Ruth Radcliffe* to *Ruth Barrington*.

![A record's versions](images/supervisor/33_record_history_versions.png)

---

## 18. Signing out

**Step 1.** Click **Sign Out** at the top right.

![Sign out](images/supervisor/43_sign_out.png)

**Step 2.** You're returned to the sign-in page. It's now safe to close the browser.

![Signed out](images/supervisor/44_signed_out.png)

> Always sign out on a shared computer. Closing the tab alone may leave you signed in.

---

## 19. Troubleshooting

| What you see | What to do |
|---|---|
| **"Unknown Portal"** when opening the portal | Check the address. The first part must be your organisation's portal name, for example `acme-archive`. |
| **"Failed to connect to the authentication service"** | DocMate's sign-in service can't be reached. Try again in a few minutes, then contact your administrator. |
| **"Invalid username or password"** | Retype your password, checking Caps Lock. Ask your administrator to reset it if needed. |
| **"You need to change your password to activate your account"** | You signed in with a temporary password. Choose your own ([Section 3](#3-signing-in)). |
| **"Select a project above to continue"** | Choose a project in the **Project** box at the top of the page. |
| **"No lots released to your organisation yet"** | The digitization team hasn't released a lot on this project yet. |
| **Assign to QC is greyed out** | Apply a sample first ([Section 8](#8-applying-the-sample)). |
| **A reviewer is missing from the Assign to list** | Only active reviewers and supervisors from your organisation are listed. Ask your administrator. |
| **The lot stays QC In Progress** | Some sampled records haven't been reviewed yet, or a batch hasn't been submitted. Open **Assign to QC**: the form's title shows how many are still unassigned, and **Sampled records** shows each record's review status. On the **QC Batches** page, look for batches tagged **Reviewed, not submitted**: ask the reviewer to submit, or submit it for them ([Section 9](#the-qc-batches-page)). |
| **Confirm decision is greyed out** | You have unsaved changes on the record you're looking at. Click **Save changes** or **Discard**. |
| **Save changes is greyed out** | Each change needs a reason, and each defective field needs an error type. Hover over the button to see which is missing. |
| **The lot can't be accepted although you agree with the reviewers** | The result follows the sampling plan applied to the marks. If the marks are right and a class reaches its rejection number, the lot is rejected. |
| **A reviewer is away with records still open** | Reassign their batch on the **QC Batches** page ([Section 9](#reassigning-a-batch)). |
| **Reassign is greyed out** | Every record in that batch has already been reviewed, so there's nothing to move. The row offers **Submit** if the reviewer hasn't submitted it yet. |
| **A search on Flagged Records finds nothing** | The search covers only the tab you're on. Try the **Resolved** or **Withdrawn** tab, or a shorter search. |
| **You're asked to sign in again** | Your session ended after a period of inactivity. Sign in again; saved work is kept. |

---

## 20. Glossary

| Term | Meaning |
|---|---|
| **Acceptance number (Ac)** | The most defects of one class a sample can contain and still pass. Each class has its own (ISO projects). |
| **Awaiting your decision** | A lot whose sample has been fully reviewed and submitted, waiting for you to check the defects and confirm the result |
| **AQL** | *Acceptable Quality Level.* A quality requirement, set for each defect class. With the lot size and inspection level, it decides the sample size and acceptance number. Lower is stricter. |
| **Batch (QC batch)** | A group of sampled records assigned to one person as a unit of work. They review its records, then submit it. |
| **Change (to a mark)** | Your correction of a reviewer's mark in the QC review: dismissing a defect, changing its error type or adding one. The reviewer's own mark is kept beside it. |
| **Classification agreement** | The project's rule for whether each kind of error (missing data, typographic, interpretation) counts as major or minor |
| **Defect class** | Critical, major or minor: how serious a defect is. Each class has its own AQL and acceptance number. |
| **Error type** | What was wrong with a defective field: **Missing** data, a **Typo**, or an **Interpretation** error |
| **Customer QC** | Your organisation's independent quality check of the digitization team's work |
| **General inspection level** | I, II or III. The ISO 2859‑1 setting that makes samples smaller (I) or larger (III) than the standard (II). |
| **Flag** | A question an indexer raises about a record they can't index with confidence |
| **Identifier field** | A field that identifies the record, such as the title number. Any error in it is a critical defect. |
| **Indexed data** | The information typed up from a record's image |
| **ISO 2859‑1** | The international standard for sampling inspection that DocMate follows |
| **List entry** | One item in a list field, such as the second encumbrance. Each part of each entry is reviewed separately ("Encumbrances 2 › Reference"). |
| **Lot** | A group of records the digitization team hands over together for QC |
| **Non-conformity** | One defective field. Non-conformities are counted per class. |
| **Outgoing inspection** | The digitization team's own sampling inspection, carried out before releasing a lot to you |
| **QC round** | One pass of customer QC over a lot. A resubmitted lot starts a new round. |
| **Reassign** | Moving a QC batch's open records to another person |
| **Rejection number (Re)** | The number of defects of one class that fails the lot (ISO projects) |
| **Remediation** | Sending a failed lot back to the digitization team to correct the rejected records |
| **Sample** | The records picked at random from a lot for your reviewers to check |
| **Submit (a batch)** | A reviewer hands in their reviews of a batch. After that they can't change them. |
| **Inspection level** | Normal, Tightened or Reduced. Set for each lot by the digitization team's supervisor, usually following the level DocMate suggests from recent lot results; you can override it for a lot when you apply its sample. |
| **Suggested level** | The inspection level ISO 2859‑1's switching rules recommend for the next lot |
| **Version** | A saved copy of a record's data, made whenever the data is indexed or corrected |
