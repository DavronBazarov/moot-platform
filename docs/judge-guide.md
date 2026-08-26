# Judge guide

## 1. Register

Go to **`/register/judge/`** to create your account (**email address** + password). This address is
also your login identifier — it is not case-sensitive (`Name@Example.com` and `name@example.com`
sign in to the same account), and there is no country restriction on it.

**You are signed in immediately** and land in your cabinet — no waiting. In the background, though,
a confirmation link is sent to the address you registered with. Open it before you try to submit
your application (step 3 below): an unconfirmed account can still sign in, browse the cabinet, and
fill everything in, but **submitting** the application is blocked until the address is confirmed
(`/accounts/verify/` shows the status and lets you resend the link, or correct a mistyped address).
Your account is not your accreditation either way: the application itself is reviewed by hand
(step 3).

**If you forget your password:** go to **`/accounts/password/reset/`** — a reset link is emailed to
you. If your mailbox is dead or you mistyped your address at sign-up, contact the organizing
committee instead; an administrator can issue you a temporary password (and, if needed, mark your
address confirmed from their side). Change any temporary password right away at
**`/accounts/password/`**.

## 2. Complete your profile and documents

Log in and go to your dashboard at **`/judge/`**. Before submitting, fill in:

- **`/judge/profile/`** — your professional profile (organization, position, country, experience,
  biography, languages). Your email address is **not** here: it is your login identifier and is
  held on the account itself.
- **`/judge/expertise/`** — areas of legal expertise (add/remove entries).
- **`/judge/documents/`** — upload at least one supporting document (CV, diploma, or certificate).
  **At least one document is required before you can submit** — the system will reject submission
  without it. Documents are stored privately and reviewed/verified individually by the organizing
  committee at `/judge/documents/<pk>/delete/` to remove one if you uploaded the wrong file.
- **`/judge/availability/`** — the dates/slots you're available to judge.

## 3. Submit your application

Once your profile is complete, go to **`/judge/submit/`**. This moves your application from `Draft`
to `Submitted`. The organizing committee then moves it to `Under Review` and finally `Approved` or
`Rejected` — you'll get both an in-cabinet notification (`/notifications/`) and an email at each
step; check the cabinet regardless, since a handful of routine events are cabinet-only by design. If
approved, an administrator also sets your workload caps (maximum written assignments and maximum
oral rounds) — you cannot be assigned more than these limits.

## 4. Declare conflicts of interest

At **`/judge/conflicts/`**, declare any conflict of interest — with a specific team, a specific
institution, or a season-wide statement that you have none. Each declaration must be digitally
confirmed (**`/judge/conflicts/<pk>/confirm/`**). This is not optional paperwork: the automatic
assignment algorithm for both written evaluations and oral rounds actively excludes you from any
team/institution you've declared a conflict against, so keeping this accurate protects both you and
the integrity of the scoring.

## 5. Written evaluation assignments

Once the organizing committee runs assignment, you'll see your memoranda at
**`/judge/assignments/`**. Each memorandum you're assigned:

- Is shown to you **anonymously** — only the team's code (`IDL-YYYY-XNNNN`), never a team or
  university name. If you recognize the team anyway (e.g. from writing style or an accidental
  reveal), flag it as an anonymity violation on the evaluation form rather than guessing who wrote
  it.
- Its PDF is served through a protected link
  (`/files/assignments/<assignment_id>/memorandum.pdf`), not a public URL.

Open an assignment (**`/judge/assignments/<pk>/`**) to score it on **5 criteria totalling 30
points**, in 0.5-point steps:

| Criterion | Max |
|---|---:|
| Legal analysis | 10 |
| Facts | 5 |
| Sources | 3 |
| Structure | 5 |
| Formatting | 7 |
| **Total** | **30** |

You can **Save Draft** as many times as you like while working — partial scores are allowed in a
draft. Once you click **Submit**, all 5 criteria must be filled in and valid, and **the evaluation
becomes locked**: you cannot edit a submitted score yourself. If a correction is genuinely needed
after submission, contact the organizing committee — only an administrator can reopen it, with a
stated reason.

## 6. Oral rounds

Once the schedule is published, your assigned rounds appear at **`/judge/rounds/`**, with the date,
time, and venue/meeting link. During or after a round, evaluate each team separately at
**`/judge/rounds/<pk>/evaluate/<team_id>/`** on **5 criteria × 15 points = 75 total**:

| Criterion | Max |
|---|---:|
| Legal knowledge | 15 |
| Answers to questions | 15 |
| Advocacy | 15 |
| Rebuttal | 15 |
| Etiquette / professionalism | 15 |
| **Total** | **75** |

On the same form you also score individual **speakers** on that team for the Best Oralist award —
this speaker score does not affect the team's round score, it only feeds the separate award. Like
written evaluations, once you submit an oral evaluation for a team it cannot be edited by you
afterward.

Timing for each speaking segment (Claimant main, Claimant rebuttal, Respondent main, Respondent
final reply) is run by a dedicated timer operator using a separate time-limited link — you don't
need to manage the clock yourself, just watch it if the venue displays it.
