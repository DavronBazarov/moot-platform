# Team guide

## 1. Register

Go to **`/register/team/`** to create your account as the team's responsible representative
(**email address** + password). This address is also your login identifier — it is not
case-sensitive (`Name@Example.com` and `name@example.com` sign in to the same account), and it can
be any working address; there is no country restriction.

**You are signed in immediately** and land in your cabinet — no waiting. In the background, though,
a confirmation link is sent to the address you registered with. Open it before you try to submit
your application (step 2 below): an unconfirmed account can still sign in, browse the cabinet, and
fill everything in, but **submitting** the application is blocked until the address is confirmed
(`/accounts/verify/` shows the status and lets you resend the link, or correct a mistyped address).
Your account is not the same thing as your entry either way: the team application itself is
reviewed by hand (step 2). Only one team per representative per season is allowed.

**If you forget your password:** go to **`/accounts/password/reset/`** — a reset link is emailed to
you. If your mailbox is dead or you mistyped your address at sign-up, contact the organizing
committee instead; an administrator can issue you a temporary password (and, if needed, mark your
address confirmed from their side). Change any temporary password right away at
**`/accounts/password/`**.

## 2. Create and submit your application

From your dashboard (**`/team/`**):

1. **`/team/apply/`** — team name, university, country, city, an optional official contact email
   (separate from your own login address).
2. **`/team/members/add/`** — add **2 to 4** students, each with: last name, first name, middle
   name (if any), birth date, **email address** (required), study level, course, a document proving
   student status (`student_document`), and — if your team is foreign — a translated copy of that
   document (`translated_document`). A student's email address can only be used in one team per
   season — this is the key that enforces "one student, one team" — and the check is
   case-insensitive: `Name@Example.com` and `name@example.com` count as the same student.
3. **`/team/coach/`** — add at most **one** coach (name, position, institution, an optional contact
   email).
4. Confirm consent, then **`/team/submit/`**. The form is validated server-side: your own email
   address must be confirmed (see step 1), 2–4 active members, no duplicate student email addresses
   inside or across teams this season, and your university's team quota for the season (usually one
   team per university, admin-configurable) not already reached.

Your application then moves through **Draft → Submitted → Under Review**, and the organizing
committee either **Approves** it, sends it back **Needs Correction** (with a comment — fix and
resubmit), or **Rejects** it. You'll get both an in-cabinet notification (**`/notifications/`**) and
an email at every step — check the cabinet regularly regardless, since a handful of routine events
(such as a repeated deadline reminder) are cabinet-only by design.

**After approval, you cannot change your team's composition yourself** — submit a
**`/team/change-requests/new/`** request instead (visible at **`/team/change-requests/`**), which an
administrator reviews. This is only accepted up until the memorandum submission deadline.

## 3. Get your anonymous code

Once approved, the system automatically assigns your team an anonymous code in the format
**`IDL-YYYY-XNNNN`** (e.g. `IDL-2026-A0047`) — visible on your `/team/` dashboard. This code stands
in for your team and university name everywhere a judge can see your work; **you must use it on
every file you submit** (see §5). Only an administrator can change it, and only with a logged
reason.

## 4. Ask clarification questions

Once the case (fabula) is published at **`/case/`**, go to **`/team/questions/`** to submit
clarification questions before the clarification-questions deadline. Your questions are private to
your team — other teams never see who asked what, only the final published answer. Official answers
are published for everyone at the same time at **`/clarifications/`** — you cannot see them early
just because your question prompted one.

## 5. Submit both memoranda

At **`/team/memorandums/`** you manage two independent submissions — one per side:

- **`/team/memorandums/claimant/upload/`**
- **`/team/memorandums/respondent/upload/`**

Each upload requires **two files together**: a PDF and an editable version (DOCX or DOC). Strict
file-naming rules apply, enforced server-side (not just advisory):

- The **PDF file name must end in `.pdf`**, the editable file name must end in `.docx`/`.doc`.
- **Both file names must contain your anonymous code** (e.g. `IDL-2026-A0047-Claimant.pdf`).
- **Neither file name may contain your team name or university name** (or any word longer than 3
  characters taken from them) — this is checked automatically and the upload is rejected if it
  matches.
- The system also scans the PDF and DOCX **metadata** (author, title, "last modified by", etc.) for
  the same forbidden words after upload — if something slips through, your submission may be flagged
  `Anonymity: Flagged for Review` for the organizing committee to check, so keep your document
  properties (not just the filename) anonymous too.

Every upload becomes a new **version** — nothing is overwritten, and you can see the full history at
**`/team/memorandums/<side>/versions/`**. The most recent clean version is the one judges see.
Uploads are scanned by antivirus in the background before becoming active; there's a size limit per
file (season-configured, typically 20 MB).

**Deadlines and penalties:** each side has its own deadline (Claimant / Respondent memorandum). A
late upload is still accepted but incurs a penalty subtracted from that memorandum's final written
score — see `docs/business-formulas.md` for the exact figures, but roughly: 1 point for being up to
an hour late, then 2 more points for every additional hour started. **More than 24 hours late and
the upload is refused outright** — your team is marked disqualified from the written stage unless
the organizing committee grants an explicit exception for a confirmed technical problem on their
end (in which case they may also extend the deadline for every team at once, not just yours).

## 6. AI declaration

For each memorandum, fill in **`/team/memorandums/<side>/ai-declaration/`**: whether you used AI
tools, which ones, for what purpose, and a description of how — plus an optional supporting file.
This is a factual declaration, not a restriction on AI use itself.

## 7. Schedule

Once oral round pairings are drawn and scheduled, check **`/team/schedule/`** for your round dates,
times, and venue/meeting link.

## 8. Appeals

If you believe a **rule** was violated (not a judge's scoring — there is no appeal against a judge's
subjective score itself), submit it at **`/team/appeals/new/`**; track status at
**`/team/appeals/`**. The organizing committee reviews it, may request more information, and closes
it with a written decision (satisfied or rejected), which appears in **`/notifications/`**.

## 9. Results and certificates

Your own result becomes visible at **`/team/results/`** once the organizing committee has finished
calculating and approving it, and the full public ranking appears at **`/results/`** only after it
is officially **Published** — not the moment it's calculated. Certificates (for each student, your
coach) are generated by the organizing committee after the season concludes; there is currently no
automatic "your certificate is ready" notification, so the committee will share the certificate
(PDF/link) with you directly. Anyone can independently confirm a certificate is genuine at
**`/certificates/verify/`** using its serial number or QR code.
