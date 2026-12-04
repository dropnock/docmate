# DocMate Digitizing Portal — Quality Assurance (QA) User Manual

**For:** QA reviewers on the digitization team

This manual explains how to check and correct indexed records in the DocMate Digitizing Portal: what your role is and why it matters, how to check a record so nothing slips through, and how to work through your QA tasks, including records the customer has sent back.

The examples use a fictitious project, **Acme Land Titles**, for the customer **Acme Archive Corp**. The QA reviewer is **Alice Grant**, the indexer is **Tom Reyes** and the supervisor is **Sam Okafor**. Your own projects and colleagues will appear in their place.

> **How to read the pictures.** A **red outline** marks the button or area to click in that step.

---

## Contents

1. [Your role](#1-your-role)
2. [Checking for the highest accuracy](#2-checking-for-the-highest-accuracy)
3. [Signing in](#3-signing-in)
4. [Finding your way around](#4-finding-your-way-around)
5. [Your QA tasks](#5-your-qa-tasks)
6. [Checking a record](#6-checking-a-record)
7. [Correcting a record](#7-correcting-a-record)
8. [Records sent back for another check](#8-records-sent-back-for-another-check)
9. [When you can't settle a record: flags](#9-when-you-cant-settle-a-record-flags)
10. [Signing out](#10-signing-out)
11. [Troubleshooting](#11-troubleshooting)
12. [Glossary](#12-glossary)

---

## 1. Your role

### What you do

An indexer types the information on each record's image into DocMate. When they complete a batch, it comes to you. **Your job is to compare every field of every record with its image, and correct anything that's wrong**, so that each record leaves the team right.

You are the team's last check on every single record. After you, records are only checked in samples.

### What happens to your work next

1. **Your supervisor** groups the records you've passed into **lots**, draws a random sample from each lot, and inspects every field of the sampled records.
2. If the lot passes, it's released to **the customer**, whose reviewers draw their own random sample and check every field again.

Both inspections follow the **ISO 2859‑1** sampling standard. **The result of the sample decides the fate of the whole lot.** Each error found is classed:
- **Critical:** an error in an **identifier** field, such as a title number or the registered owner. One critical error rejects the entire lot.
- **Major** or **minor:** other errors. Only a very small number are allowed in each sample.

### Why it matters

Because only a sample is checked after you, **an error you miss can reject a lot of hundreds of records**, or end up in the customer's archive unnoticed. A rejected lot comes back to the team: the rejected records return to QA, the lot is inspected again, released again and sampled again. That costs days, and the customer's confidence.

Your check is what lets the team hand over lots with confidence. A batch that passes through you should be one you'd be happy for the customer to sample anywhere.

### What is expected of you

- **Check every field of every record against the image.** Not just the fields that look suspicious.
- **Correct what's wrong in place.** You don't send a record back to the indexer: you fix it, and your correction is saved as a new version of the record.
- **Change only what the image supports.** The record must say what the card says, not what you think it should say.
- **Ask when you're unsure:** flag the record for your supervisor ([Section 9](#9-when-you-cant-settle-a-record-flags)) rather than passing a record you have doubts about.
- **Tell your supervisor about patterns.** If one indexer keeps making the same slip, or the same field keeps causing trouble, your supervisor needs to know.

---

## 2. Checking for the highest accuracy

The reviewers after you record three kinds of error. Look for all three:
- **Missing:** a value on the image was left out, such as an encumbrance not entered.
- **Typo:** wrong, extra or swapped characters, such as *307* entered for *703*.
- **Interpretation:** the image was read or understood wrongly, such as a value in the wrong field or a misread word.

Work through these steps on every record:

1. **Look at the image first, not the form.** Read the card for yourself before you look at what was typed, so the typed value doesn't shape what you see.
2. **Go field by field, top to bottom.** For each field, find the value on the image and compare it character by character. Don't skip a field because it "looks right".
3. **Zoom in on anything small or faint.** Use the mouse wheel or **Zoom In**.
4. **Read numbers digit by digit.** Swapped and look-alike digits (*1/7*, *0/O*, *5/S*, *8/B*) are the most common typos, and the hardest to spot at a glance.
5. **Check identifier fields twice.** An error in one rejects the whole lot.
6. **Check dates** for day and month the right way round, and against the year on the card.
7. **Count list entries.** If the card shows three encumbrances, the record must have three entries, each with every part filled in.
8. **Check what's empty.** An empty field is right only if the card is empty there. A value left out is an error too.
9. **Check where values went.** Make sure each value is in the field it belongs to.
10. **Check the whole record after correcting.** Fixing one field can reveal another.
11. **Don't "improve" the record.** Keep the card's spelling and wording, and follow the project's rules for abbreviations and formats.
12. **Keep a steady pace.** Checking is concentrated work. Take your breaks: errors slip past a tired reviewer.

---

## 3. Signing in

Your DocMate administrator gives you two things:
- **The Digitizing Portal address.** For this manual's examples it is `https://www.docmate.local`.
- **Your username and password.** Your username is your email address.

**Step 1.** Open the portal address in a web browser. The sign-in page appears with the DocMate logo and your organisation's name.

![The Digitizing Portal sign-in page](images/qa/01_sign_in_page.png)

**Step 2.** Enter your email address and password, then click **Sign In**.

![Sign-in details entered](images/qa/02_sign_in_filled.png)

The first time you sign in, you're asked to choose your own password: type it twice and click **Submit**. The *Indexer User Manual* shows these screens.

**Step 3.** The portal opens on **My Tasks** ([Section 5](#5-your-qa-tasks)).

**Staying signed in.** DocMate keeps you signed in while you're working. After about half an hour without any activity, you'll be asked to sign in again.

---

## 4. Finding your way around

- **The menu (left)** has **My Tasks**, where you do your work, and **Help** (see below). The arrow at the bottom collapses the menu.
- **The header (top)** shows the DocMate logo and version, the notifications bell, your name and **Sign Out**.

### Getting help in the portal

**Help** in the menu opens the DocMate manuals inside the portal: this manual and the *Indexer User Manual*.

![Help: a manual open in the portal](images/qa/06b_help.png)

- **Choose a manual** in the box at the top. The contents list on the left jumps to any section.
- **Open in new tab** shows the manual in its own browser tab.
- **Download PDF** saves a copy to print or read offline. Your organisation's name is on the cover and at the foot of every page.

---

## 5. Your QA tasks

Your supervisor assigns you batches to check. **My Tasks** lists each record of them as a **Quality Check** task: its record number, the batch it belongs to, and whether it's **Pending** or **In Progress**.

![Your QA tasks](images/qa/03_my_tasks.png)

Records the customer has sent back appear here too, each in a batch of its own named *QC Rework* ([Section 8](#8-records-sent-back-for-another-check)).

**Step 1.** Click **Start** on the first record of a batch (**Resume** on one you've already opened).

![Start a quality check](images/qa/04_start_task.png)

---

## 6. Checking a record

The record opens with its image on the left and its data on the right.

![The quality-check screen](images/qa/05_qa_workspace.png)

- **"Record locked by you — submit to release."** While you have a record open, nobody else can change it.
- **The left side** shows the image. Scroll the mouse wheel to zoom, drag to move around, and use the toolbar to **Zoom In**, **Zoom Out**, **Fit Page**, **Fit Width** and **Rotate**. A record with several pages has **Previous Page** / **Next Page**.
- **The right side** shows **Quality Check — Record #** with the record's version, and every field as the indexer entered it. You can change any field.
- **The buttons at the bottom** are **Flag** ([Section 9](#9-when-you-cant-settle-a-record-flags)), **Save Progress** and **Submit & Complete**.

**Step 1.** Check every field against the image ([Section 2](#2-checking-for-the-highest-accuracy)).

**Step 2.** If everything matches, click **Submit & Complete**.

![Submit & Complete](images/qa/06_submit_button.png)

The record is passed, and the next record of the batch opens automatically.

---

## 7. Correcting a record

When a field doesn't match the image, correct it in place.

**Step 1.** Find the wrong value. Here the card shows folio **703**, but **307** was entered.

![A folio entered with its digits swapped](images/qa/07_wrong_value.png)

**Step 2.** Type the correct value, then check the rest of the record.

**Step 3.** Click **Submit & Complete**.

![The corrected folio](images/qa/08_corrected.png)

Your correction is saved as a new version of the record, and the record is passed. The record's history keeps every version, so your supervisor can see what was changed and by whom.

- **Save Progress** keeps your changes without passing the record, if you need to stop part-way. The record stays with you.
- A required field (marked **\***) must have a value before **Submit & Complete**.

When the last record of the batch is done, DocMate says *"Batch complete — nice work!"* and goes back to My Tasks. The batch's records are now ready for your supervisor to put into a lot.

![The batch is complete](images/qa/09_batch_complete.png)

---

## 8. Records sent back for another check

A record can come back to QA when:
- **the customer's reviewers rejected it** in their sample of a lot (the customer's supervisor confirmed the rejection first);
- **your supervisor sent a batch back to QA** for a second check, with a note saying why.

When you open such a record, a yellow **Rework** banner says who sent it back, when and why. For a customer rejection, it lists each field that was wrong, with the kind of error, its class and the reviewer's note.

![A record the customer sent back](images/qa/10_customer_rework.png)

Each field that was wrong is also marked in the form, in red, with the same note, for example *"Sent back: Interpretation error — Card reads Elmstead"*.

![The field the customer marked](images/qa/11_rework_field_note.png)

**Step 1.** Check the marked field against the image and correct it.

**Step 2.** Check every other field too. The customer only looked at this record because it was in their sample; the lot may hold more records with the same problem.

**Step 3.** Click **Submit & Complete**. The corrected record returns to the lot, which your supervisor resubmits to the customer once all its rejected records are back through QA.

If you think the customer's reviewer is mistaken and the record already matches the image, don't change it: flag it for your supervisor instead ([Section 9](#9-when-you-cant-settle-a-record-flags)).

When your supervisor sends a batch back for a second check, the banner shows their note instead, for example *"Customer reports folio errors in this range; please check every folio again."* Pay particular attention to what the note mentions, but check every field.

---

## 9. When you can't settle a record: flags

Sometimes you can't be sure what a record should say: the image is unclear, the card contradicts itself, or a customer's rejection doesn't seem to match the card. **Don't guess, and don't pass the record to get it off your list.** Flag it for your supervisor, the same way indexers do.

**Step 1.** Click **Flag** at the bottom of the record.

**Step 2.** Say what the supervisor needs to look at, for example *"Folio could be 703 or 708 — the corner is torn"*, and click **Flag**.

The button turns orange and reads **Flagged**, a yellow banner above the record shows your note, and the record is marked **Flagged** in My Tasks.

**While the record is flagged:**
- It stays in your tasks. You can keep correcting it and click **Save Progress**.
- You **can't submit it.** **Submit & Complete** says the record is flagged for a supervisor. The rest of its batch can't complete until it's submitted.
- Go on with your other records: click **← Back to tasks** and start the next one.

**When your supervisor answers,** open the record again. A green banner shows what they decided. Correct the record if needed, then click **Submit & Complete**.

**Changing or removing your flag.** Click **Flagged** to edit the note, or **Remove flag** if you've settled the question yourself. Then you can submit the record.

---

## 10. Signing out

When you finish work, click **Sign Out** at the top right. Anything you didn't save with **Save Progress** or **Submit & Complete** is lost.

![Sign Out](images/qa/12_sign_out.png)

You're returned to the sign-in page.

![Signed out](images/qa/13_signed_out.png)

---

## 11. Troubleshooting

| What you see | What it means / what to do |
|---|---|
| **Submit & Complete does nothing, and a field shows "Required"** | A required field is empty. Fill it in from the image, or ask your supervisor if the image has no value for it. |
| **"This record is locked by another user"** | Someone else has the record open. Ask your supervisor. |
| **The image doesn't appear** | Click **← Back to tasks** and open the record again. If it still doesn't load, ask your supervisor. |
| **My Tasks is empty** | No batches are waiting for you. Your supervisor assigns new ones as indexers complete them. |
| **Submit & Complete says the record is flagged** | It's waiting for your supervisor ([Section 9](#9-when-you-cant-settle-a-record-flags)). Go on with other records, or remove your flag if you no longer need an answer. |
| **I passed a record and then noticed a mistake** | Tell your supervisor the record number: they can send it back to QA. |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **Record** | The scan of one card or page, with the data typed from it |
| **Indexed data** | The information typed from a record's image |
| **Batch** | A group of records indexed by one indexer, then checked by QA |
| **QA** | Quality assurance: your check and correction of every record after indexing |
| **Lot** | A group of QA-passed records handed over to the customer together |
| **Outgoing inspection** | The supervisor's check of a random sample of a lot before it goes to the customer |
| **Customer QC** | The customer's own check of a random sample of each lot |
| **ISO 2859‑1** | The international sampling standard the inspections follow |
| **Identifier field** | A field the customer finds records by, such as a title number; an error in one is **critical** |
| **Critical / major / minor** | How serious an error is. One critical error rejects a lot; only a few major or minor errors are allowed |
| **Flag** | A question about a record for your supervisor. A flagged record can't be submitted until the flag is resolved or removed |
| **Rework** | A record sent back for correction |
| **Version** | Each time a record's data is submitted, a numbered version is kept |
