# DocMate Digitizing Portal — Indexer User Manual

**For:** Indexers (data-entry staff)

This manual explains how to index records in the DocMate Digitizing Portal: what your role is and why accuracy matters so much, how to get your work right first time, and how to work through a batch from signing in to completing it.

The examples use a fictitious project, **Acme Land Titles**, for the customer **Acme Archive Corp**. The indexer is **Tom Reyes**, the QA reviewer is **Alice Grant** and the supervisor is **Sam Okafor**. Your own projects and colleagues will appear in their place.

> **How to read the pictures.** A **red outline** marks the button or area to click in that step.

---

## Contents

1. [Your role](#1-your-role)
2. [Getting the highest accuracy](#2-getting-the-highest-accuracy)
3. [Signing in](#3-signing-in)
4. [Finding your way around](#4-finding-your-way-around)
5. [My Tasks](#5-my-tasks)
6. [Opening a batch](#6-opening-a-batch)
7. [The data-entry screen](#7-the-data-entry-screen)
8. [Entering a record](#8-entering-a-record)
9. [Going back to a record](#9-going-back-to-a-record)
10. [Records you can't index](#10-records-you-cant-index)
11. [Asking your supervisor: flags](#11-asking-your-supervisor-flags)
12. [Completing the batch](#12-completing-the-batch)
13. [Records sent back to you](#13-records-sent-back-to-you)
14. [Signing out](#14-signing-out)
15. [Troubleshooting](#15-troubleshooting)
16. [Glossary](#16-glossary)

---

## 1. Your role

### What you do

Each **record** is the scan of one original card or page from the customer's archive. Your job is to **type the information on the image into DocMate**, field by field, exactly as it is written. What you type becomes the record's **indexed data**: the searchable copy of the archive that the customer will rely on for years.

Your supervisor gives you records in **batches**. You work through a batch one record at a time, and complete the batch when every record is done.

### What happens to your work next

Your record passes through several checks before the customer accepts it:

1. **You** index it.
2. **A QA reviewer** on your team compares every field with the image and corrects anything that's wrong (see the *Quality Assurance (QA) User Manual* in Help).
3. **Your supervisor** groups finished records into **lots**, draws a random sample from each lot, and inspects every field of the sampled records before releasing the lot to the customer.
4. **The customer's reviewers** draw their own random sample and check every field again.

Steps 3 and 4 follow an international sampling standard (**ISO 2859‑1**). Only a sample is checked, and **the result of the sample decides the fate of the whole lot.** Each error the reviewers find is classed:
- **Critical:** an error in an **identifier** field, such as a title number or the registered owner. A single critical error rejects the entire lot.
- **Major** or **minor:** other errors. Only a very small number are allowed in each sample. One more than that, and the lot is rejected.

### Why it matters

A lot can hold hundreds of records. If the customer's sample of 20 or 30 records turns up one error too many, **the whole lot is rejected**. It then comes back to the team: the rejected records are corrected, the lot is inspected again, released again and sampled again. One careless keystroke can cost the team days of work, and it makes the customer trust everyone's work a little less.

Records that are wrong but never sampled are worse still: they go into the customer's archive, where someone searching for the right name or number never finds it.

**So accuracy comes first, speed second.** A steady pace with every record right is worth far more than a fast pace with occasional mistakes. Your supervisor does see how much you complete, but they also see every record that is sent back.

### What is expected of you

- **Type exactly what the image shows**, in the field it belongs to. Don't correct, complete, reword or guess. Where the project has its own rules (abbreviations, how to write dates), follow them.
- **Check every record before you press Done.**
- **Ask, don't guess.** When you're unsure what to enter, flag the record for your supervisor ([Section 11](#11-asking-your-supervisor-flags)).
- **Use Skip only for records that genuinely can't be indexed**, with the right reason ([Section 10](#10-records-you-cant-index)).
- **Learn from rework.** When a record comes back to you, the screen tells you what was wrong. Fix it, and avoid the same slip next time.

---

## 2. Getting the highest accuracy

The reviewers record three kinds of error. Knowing them helps you avoid them:
- **Missing:** a value on the image was left out, such as an encumbrance not entered or an empty field that should hold a date.
- **Typo:** wrong, extra or swapped characters, such as *387* typed for *783*.
- **Interpretation:** the image was read or understood wrongly, such as a value put in the wrong field or a word misread.

Work through these steps on every record:

1. **Read the whole card first.** Before typing, look over the whole image so you know what's on it: how many owners, how many encumbrances, any notes in the margin, anything crossed out.
2. **Zoom in on anything small or faint.** Use the mouse wheel or **Zoom In** ([Section 7](#7-the-data-entry-screen)). Never guess at a character you can't read clearly at normal size.
3. **Type exactly what you see.** Keep the spelling, punctuation and capitalisation of names. Don't fix what looks like a spelling mistake on the card, and don't expand abbreviations unless the project's instructions say to.
4. **Read numbers digit by digit.** Swapped digits are the most common typo: say the number to yourself in groups as you type it, then check it against the card. Watch for look-alikes: *1* and *7*, *0* and *O*, *5* and *S*, *8* and *B*.
5. **Take extra care with identifier fields.** Fields such as the title number and registered owner are the ones a customer searches by, and an error in one rejects a whole lot. Check them twice.
6. **Check dates carefully.** Make sure the day and month are the right way round. You can type a date in any recognisable format; DocMate turns it into *YYYY‑MM‑DD* when you leave the field, so check the result.
7. **Enter every entry of a list.** If the card shows three encumbrances, the record needs three entries. Count them on the card and in the form.
8. **Leave a field empty only when the card is empty.** If the card shows nothing for a field, leave it empty. If it shows something you can't read or don't understand, flag it.
9. **Put each value in its own field.** Don't put the district in the land description or two owners in two separate records. If the card's layout doesn't fit the form, ask your supervisor.
10. **Do a final check before Done.** Run your eye down the form and the card side by side, field by field. Most mistakes are caught in these few seconds.
11. **Fix mistakes straight away.** If you realise you got the last record wrong, use **Previous record** ([Section 9](#9-going-back-to-a-record)) rather than leaving it for QA.
12. **Keep a steady, comfortable pace.** Errors creep in when you rush or are tired. Take your breaks. Speed comes with practice; it shouldn't come from cutting checks.

> **Tip.** Keep the project's indexing instructions to hand, and add to your own notes whenever your supervisor answers a flag. The same questions tend to come up again.

---

## 3. Signing in

Your DocMate administrator gives you two things:
- **The Digitizing Portal address.** For this manual's examples it is `https://www.docmate.local`.
- **Your username and password.** Your username is your email address.

**Step 1.** Open the portal address in a web browser. Chrome, Edge, Firefox and Safari all work. The sign-in page appears with the DocMate logo and your organisation's name.

![The Digitizing Portal sign-in page](images/indexer/01_sign_in_page.png)

**Step 2.** Enter your email address and password, then click **Sign In**.

![Sign-in details entered](images/indexer/02_sign_in_filled.png)

**Step 3 (first sign-in only).** The password you were given is temporary, so you're asked to choose your own.

![Choose a new password](images/indexer/03_update_password.png)

Type a new password in **New Password** and again in **Confirm password**, then click **Submit**.

![New password entered](images/indexer/04_update_password_filled.png)

**Step 4.** The portal opens on **My Tasks** ([Section 5](#5-my-tasks)).

From now on, sign in with your email address and your new password. If you forget it, ask your supervisor or administrator to reset it.

**Staying signed in.** DocMate keeps you signed in while you're working. After about half an hour without any activity, you'll be asked to sign in again. Work you've saved is kept.

---

## 4. Finding your way around

![The screen layout](images/indexer/06_header_and_menu.png)

- **The menu (left)** has **My Tasks**, where you do your work, and **Help** (see below). The arrow at the bottom collapses the menu. On a phone or narrow window, the menu is behind the **☰** button at the top left.
- **The header (top)** shows the DocMate logo and version, the notifications bell, your name and **Sign Out**.

### Getting help in the portal

**Help** in the menu opens the DocMate manuals inside the portal: this manual and the *Quality Assurance (QA) User Manual*.

![Help: a manual open in the portal](images/indexer/06b_help.png)

- **Choose a manual** in the box at the top. The contents list on the left jumps to any section.
- **Open in new tab** shows the manual in its own browser tab, which is handy beside the screen you're working on.
- **Download PDF** saves a copy to print or read offline. Your organisation's name is on the cover and at the foot of every page.

The manuals always match the version of DocMate you're using.

---

## 5. My Tasks

**My Tasks** lists the work assigned to you.

![My Tasks with three indexing batches](images/indexer/05_my_tasks.png)

- **Indexing batches** are the batches you're indexing. Each shows its number, how many of its records you've done (for example *0 of 6 records done*) and, in orange, how many of its records are flagged.
- **Other tasks**, if you have any, are single records assigned to you in another way, such as a quality check. Click **Start** (or **Resume**) to open one.

A batch stays in your list until you complete it ([Section 12](#12-completing-the-batch)).

---

## 6. Opening a batch

**Step 1.** Click **Continue** on the batch you want to work on.

![Continue a batch](images/indexer/07_open_batch.png)

**Step 2.** The batch opens and lists its records.

![A batch's records](images/indexer/08_batch_records.png)

Each record shows its file name, its status (**Pending** until you've done it, then **Indexed**, or the reason you skipped it) and a **Flagged** tag if it has an open flag. The button reads **Open** for a record you haven't done and **Review / Correct** for one you have.

At the top are **← Back to tasks** and **Complete Batch** ([Section 12](#12-completing-the-batch)).

**Step 3.** Click **Open** on the first record. You can work in any order, but going from top to bottom means DocMate can take you through the batch automatically.

---

## 7. The data-entry screen

![The data-entry screen](images/indexer/09_workspace.png)

- **The bar at the top** has **← Back to batch** and, once you've done a record in this sitting, **Previous record**.
- **"Record locked by you — submit to release."** While you have a record open, nobody else can change it.
- **The left side** shows the record's image, with its file name above it.
- **The right side** shows the form: **Data Entry — Record #** with the record's number and version, and every field to fill in. A red **\*** marks a required field.
- **The buttons at the bottom** are always visible: **Flag**, **Skip**, **Save Progress** and **Done**.

### Working with the image

![The image toolbar](images/indexer/10_image_toolbar.png)

| To… | Do this |
|---|---|
| Zoom in or out | Scroll the mouse wheel over the image, or use **Zoom In** / **Zoom Out** |
| Move around a zoomed image | Click and drag the image |
| See the whole page | **Fit Page** |
| Fill the width of the pane | **Fit Width** |
| Turn a sideways scan upright | **Rotate** |
| Move between pages of a multi-page record | **Previous Page** / **Next Page**, which appear only when the record has more than one page |

![Zoomed in on the card](images/indexer/11_image_zoomed.png)

You can also drag the divider between the image and the form to give either side more room.

---

## 8. Entering a record

**Step 1.** Click in the first field and type its value from the image.

**Step 2.** Press **Enter** (or **Tab**) to move to the next field. **Enter never submits the record**, so you can't send it off half-finished by accident. In a box that holds several lines, such as *Land description*, Enter starts a new line; use **Tab** to move on.

![Enter moves to the next field](images/indexer/12_typing_enter_moves_on.png)

**Step 3.** Fill in every field the image has a value for:
- **Dates:** type the date in any recognisable format. When you leave the field, DocMate turns it into *YYYY‑MM‑DD*. Check that the result is the date on the card.
- **Choices:** fields with a fixed list of values (such as an encumbrance's *Type*) open a list to pick from.
- **Lists:** a field such as *Encumbrances* can hold several entries. Click the **+** button under the list to add an entry, and fill in its parts. The red bin button removes an entry. Add one entry for each item on the card, and none when the card shows none.

**Step 4 (optional). Save Progress.** If you need to stop part-way, click **Save Progress**. Your entries are kept, and the record stays with you. If required fields are still empty, DocMate says which ones; you'll need them before **Done**.

![Save Progress lists the required fields still empty](images/indexer/13_save_progress_missing.png)

**Step 5.** Check the whole form against the image ([Section 2](#2-getting-the-highest-accuracy)), then click **Done**.

![The finished record, ready for Done](images/indexer/14_form_filled_done.png)

If a required field is empty, the form scrolls to it and marks it **Required**. Fill it in and click **Done** again.

**Step 6.** The next record you haven't done opens automatically.

![The next record opens](images/indexer/15_next_record.png)

---

## 9. Going back to a record

You can correct any record in the batch until you complete the batch.

- **Previous record**, at the top of the screen, reopens the record you finished just before this one. Use it as soon as you notice a mistake.
- From the batch's list, **Review / Correct** reopens any record you've done.

A reopened record shows *"Editing submitted data — version 2. Previous data is pre-filled."* Make your correction and click **Done** again. Every version is kept, so nothing is lost.

![A reopened record](images/indexer/16_reopened_previous.png)

---

## 10. Records you can't index

Some records can't be indexed at all: a blank page, a scan nobody can read, a document that doesn't belong to the project. For these, use **Skip** instead of entering anything.

**Step 1.** Click **Skip**.

![A blank card: use Skip](images/indexer/17_blank_card.png)

**Step 2.** Choose the reason. Your supervisor will tell you which reasons your project uses and what each means for it; in general:

| Reason | Use it when… |
|---|---|
| **Withdrawn** | The document has been withdrawn and is not to be indexed |
| **Excluded** | The customer has asked for this kind of document to be left out |
| **Ineligible** | The document doesn't belong to this project (wrong type or collection) |
| **Lapsed** | The document has lapsed or expired, and the project doesn't index lapsed documents |
| **Illegible** | The image is blank or can't be read, even zoomed in |

![Choose why the record can't be indexed](images/indexer/18_skip_modal.png)

No data is submitted. The record stays in your batch marked with the reason you chose, and DocMate moves on to the next record. If you change your mind, open it again from the batch list and index it.

> **Don't use Skip to avoid a difficult record.** If a record *can* be read but you're unsure how to enter it, flag it instead ([Section 11](#11-asking-your-supervisor-flags)).

---

## 11. Asking your supervisor: flags

When you're unsure what to enter (two values where the form has room for one, something crossed out, a date that doesn't exist), flag the record so your supervisor can decide.

**Step 1.** Click **Flag**.

![The Flag button](images/indexer/25_flag_button.png)

**Step 2.** Say what your supervisor needs to look at, then click **Flag**.

![Describe the question](images/indexer/26_flag_modal.png)

The button now reads **Flagged**, and the record shows your question at the top. You can keep working on the record and on the rest of the batch.

![A flagged record](images/indexer/27_flagged.png)

- **To change or withdraw your question,** click **Flagged**: **Update** saves a new wording and **Remove flag** takes the flag away.
- **Flagged records are tagged** in the batch's list and counted on the batch in My Tasks.

![Flagged records in the batch list](images/indexer/23_flagged_in_list.png)

**When your supervisor answers,** they resolve the flag, and the record shows their answer at the top: *"Supervisor resolved your flag (date): …"*. Open the record, follow their instructions, and click **Done**.

![The supervisor's answer on the record](images/indexer/24_flag_resolved_banner.png)

A batch can't be completed while any of its records has an open flag. Your supervisor may also share a flag with the customer to ask them, which can take longer, so flag early.

---

## 12. Completing the batch

When you've done the last record, DocMate shows *"All records done — review and press Complete Batch when ready"* and goes back to the batch's list.

**Step 1.** Check the list: every record should be **Indexed** or show the reason you skipped it. Reopen any record you want to check again with **Review / Correct**.

**Step 2.** Click **Complete Batch**.

![Complete Batch](images/indexer/19_all_done.png)

**Complete Batch** stays greyed out while any record still needs indexing or has an open flag; hover over it to see why.

**Step 3.** DocMate shows *"Batch completed — sent for QA"*. The batch leaves your list and goes to a QA reviewer.

![The batch is sent for QA](images/indexer/20_batch_completed.png)

After this you can no longer change the batch's records. If you notice a mistake later, tell your supervisor: they can send the record back to you.

---

## 13. Records sent back to you

A record can come back to you for correction when:
- your supervisor's inspection of a lot found an error in it;
- your supervisor sent it back with a note.

It arrives in a new batch in My Tasks. When you open it, a yellow **Rework** banner says who sent it back, when, and why, with each field that was wrong, the kind of error, its class and the reviewer's note.

![A record sent back after an inspection](images/indexer/21_rework_banner.png)

Each field that was wrong is also marked in the form, in red, with the same note: *"Sent back: Typographic error — Card reads 783"*.

![The field that was wrong, marked in the form](images/indexer/22_rework_field_note.png)

**Step 1.** Check the marked field against the image and correct it.

**Step 2.** Check the rest of the record too. A reviewer only checks a sample of records, and other fields may have the same problem.

**Step 3.** Click **Done**, then **Complete Batch**. The corrected record goes back through QA.

The red marks are there to guide you; they don't stop you from clicking **Done**. If you think the reviewer is mistaken and the original entry was right, don't change it: flag the record and say why.

> **Learn from every rework.** Each banner is a free lesson in what reviewers catch. If the same kind of error keeps coming back, mention it to your supervisor: it may point to a rule that needs clarifying.

---

## 14. Signing out

When you finish work, click **Sign Out** at the top right. Records you were working on stay as you left them; anything you didn't save with **Save Progress** or **Done** is lost.

![Sign Out](images/indexer/28_sign_out.png)

You're returned to the sign-in page.

![Signed out](images/indexer/29_signed_out.png)

---

## 15. Troubleshooting

| What you see | What it means / what to do |
|---|---|
| **Done does nothing, and a field shows "Required"** | A required field is empty. Fill it in, or flag the record if the image has no value for it. |
| **Complete Batch is greyed out** | A record still needs indexing, or a record has an open flag. Hover over the button to see which. |
| **"This record is locked by another user"** | Someone else has the record open. Ask your supervisor. |
| **The image doesn't appear** | Click **← Back to batch** and open the record again. If it still doesn't load, flag the record. |
| **I pressed Done on a record by mistake** | Click **Previous record** straight away, correct it and click **Done** again. |
| **A batch I expected isn't in My Tasks** | It may not have been allocated to you yet, or it was completed. Ask your supervisor. |
| **I was asked to sign in again** | You were inactive for about half an hour. Sign in; saved work is kept. |

---

## 16. Glossary

| Term | Meaning |
|---|---|
| **Record** | The scan of one card or page, with the data typed from it |
| **Indexed data** | The information typed from a record's image |
| **Batch** | A group of records given to one indexer |
| **QA** | Quality assurance: a colleague's check and correction of every record after indexing |
| **Lot** | A group of finished records handed over to the customer together |
| **Outgoing inspection** | The supervisor's check of a random sample of a lot before it goes to the customer |
| **Customer QC** | The customer's own check of a random sample of each lot |
| **ISO 2859‑1** | The international sampling standard the inspections follow |
| **Identifier field** | A field the customer finds records by, such as a title number; an error in one is **critical** |
| **Critical / major / minor** | How serious an error is. One critical error rejects a lot; only a few major or minor errors are allowed |
| **Flag** | A question about a record, raised for your supervisor |
| **Skip** | Marking a record that can't be indexed, with the reason |
| **Rework** | A record sent back for correction |
| **Version** | Each time a record's data is submitted, a numbered version is kept |
