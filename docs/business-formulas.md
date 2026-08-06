# Business formulas

All figures below are computed server-side using Python `Decimal` (never trusted from the client —
TZ §10.18-19). Source of truth for every formula is the code cited next to it; defaults come from
`SeasonScoringConfig` (`apps/competitions/models.py`) and can be changed per season by an
administrator under **Seasons → edit**.

## 1. Late penalty (BR-PEN)

Source: `apps.memorandums.services.compute_late_penalty`.

```text
if late_minutes <= 0:
    penalty = 0
elif late_minutes <= 60:
    penalty = first_hour_points                                   # default 1
else:
    extra_hours = ceil((late_minutes - 60) / 60)
    penalty = first_hour_points + per_hour_points * extra_hours   # default 1 + 2 * extra_hours
```

Defaults (`default_late_penalty_config`): `first_hour_points = 1`, `per_hour_points = 2`,
`max_hours = 24`.

**Worked examples** (default config):

| Late by | Calculation | Penalty |
|---|---|---|
| 0 min (on time) | — | **0** |
| 45 min | ≤ 60 min → flat | **1** |
| 60 min | ≤ 60 min → flat | **1** |
| 61 min | `ceil((61-60)/60) = 1` → `1 + 2×1` | **3** |
| 130 min | `ceil((130-60)/60) = 2` → `1 + 2×2` | **5** |
| 24h 00min (1440 min) | `ceil((1440-60)/60) = 23` → `1 + 2×23` | **47** |
| 24h 01min (1441 min) | exceeds `max_hours=24` and no exception granted → **submission blocked**, memorandum status becomes `disqualified`, `Team.written_stage_disqualified = True` (`_disqualify`) | n/a |

If the team already has a `late_exception_granted=True` override (admin-only, requires a reason),
the >24h block is skipped and the memorandum is accepted late instead of being disqualified.

An administrator can override the computed penalty at any time via **Memorandum detail → Penalty**
(`apps.memorandums.services.override_penalty`) — a reason is mandatory and the change is logged to
`AuditLog`; once overridden, later re-uploads (new versions) no longer auto-recompute the penalty
(`if not memorandum.penalty_overridden: ...` in `upload_version`).

Penalty is applied per memorandum (BR-PEN-004, "standard variant": subtracted from that memorandum's
final written score), not from the season total directly.

## 2. Written score — two-judge average with penalty floor

Source: `apps.written_evaluations.services.memorandum_written_score`.

Five criteria, each scored in 0.5 steps (`decimal_step`, default `0.5`), maximum total **30**:

| Criterion | Max |
|---|---:|
| Legal analysis (`legal_analysis_score`) | 10 |
| Facts (`facts_score`) | 5 |
| Sources (`sources_score`) | 3 |
| Structure (`structure_score`) | 5 |
| Formatting (`formatting_score`) | 7 |
| **Total** | **30** |

Each memorandum is evaluated independently by **two** judges (`JUDGES_PER_MEMORANDUM = 2`,
FR-ASG-001). Once both have submitted:

```text
average = (judge1_total + judge2_total) / 2
final   = max(0, average - penalty_points)
```

**Worked example:** Judge A scores 26.5, Judge B scores 24.0, memorandum was submitted 65 minutes
late (penalty = 3, from table above):

```text
average = (26.5 + 24.0) / 2 = 25.25
final   = max(0, 25.25 - 3) = 22.25
```

If only one judge has submitted, `memorandum_written_score` returns `complete=False` and the team's
written component cannot be calculated yet (see §4).

## 3. Oral round average

Source: `apps.oral_rounds.services.round_team_average` and `submit_oral_evaluation`.

Five criteria, each 0–15 in 0.5 steps, maximum total **75** per judge per team, per round:

| Criterion | Max |
|---|---:|
| Legal knowledge (`legal_knowledge_score`) | 15 |
| Answers to questions (`answers_score`) | 15 |
| Advocacy (`advocacy_score`) | 15 |
| Rebuttal (`rebuttal_score`) | 15 |
| Etiquette / professionalism (`etiquette_score`) | 15 |
| **Total** | **75** |

A round is judged by an odd number of judges (`RoundStage.judge_count`, default 3; enforced odd by
`assign_round_judges`). A team's score for one round is the average of all judges' submitted totals
for that team in that round:

```text
round_team_average = sum(judge_totals_for_team) / count(judge_totals_for_team)
```

**Worked example**, 3 judges scoring the Claimant team: 68, 71, 65 →
`round_team_average = (68 + 71 + 65) / 3 = 68.0`.

The round winner is the team with the higher average (`suggest_winner`); a tie between the two
teams' averages returns no suggestion and the admin must pick the winner explicitly when finalizing
the round (`finalize_round` raises `ValidationError` if no winner is given and there's a tie).

Speaker/"best oralist" scores (`SpeakerEvaluation`) are recorded per team member alongside the team
score but do not feed into the team's round average — they only feed the **Best Oralist** award
(FR-OEV-002, FR-RES-007).

## 4. 30/70 season ranking (FR-RES-001..004)

Source: `apps.results.services` — `team_written_component`, `team_oral_component`,
`calculate_team_result`.

### Written component

```text
written_raw     = (Claimant final score + Respondent final score) / 2
written_percent = written_raw / written_max_score * 100        # written_max_score default 30
```

Both the Claimant and Respondent memorandum must have a `complete` two-judge written score (§2
above) or the team's written component — and therefore its final score — cannot be calculated yet.

### Oral component

```text
oral_raw     = average of round_team_average() over all FINALIZED Qualifying-stage rounds
oral_percent = oral_raw / oral_max_score * 100                 # oral_max_score default 75
```

Only **Qualifying**-stage rounds count toward this component (`StageType.QUALIFYING`) — knockout
rounds (quarterfinal/semifinal/final) determine bracket advancement and wins but are not averaged
into the ranking score.

### Final score

```text
final_score = written_percent * written_weight/100 + oral_percent * oral_weight/100 - extra_penalties
final_score = max(0, final_score)
```

Defaults: `written_weight = 30`, `oral_weight = 70` (TZ FR-RES-001's "30% written / 70% oral").
`extra_penalties` is the sum of any *active* `Penalty` rows for the team (from appeals/rule
violations, TZ §12.11) — separate from, and in addition to, the late-submission penalty already
subtracted from the written score in §2 (BR-PEN-004). Result is rounded to 2 decimal places
(`ROUND_HALF_UP`) at every stage.

**Worked example:**

- Written: Claimant final 22.25, Respondent final 27.00 → `written_raw = 24.625` →
  `written_percent = 24.625 / 30 * 100 = 82.08`
- Oral: two qualifying rounds averaged 68.0 and 70.5 → `oral_raw = 69.25` →
  `oral_percent = 69.25 / 75 * 100 = 92.33`
- One active penalty of 2 points from an upheld appeal.

```text
final_score = 82.08 * 0.30 + 92.33 * 0.70 - 2
            = 24.62 + 64.63 - 2
            = 87.25
```

## 5. Tie-break chain (FR-RES-005)

Source: `apps.results.services.calculate_season_results` / `_tie_break_key`, config field
`SeasonScoringConfig.tie_break_config`.

The TZ text and the model's default (`default_tie_break_config`) describe a **5-stage** chain:

```text
1. oral            — higher oral_percent wins
2. written         — higher written_percent wins
3. wins            — more finalized-round wins
4. judges_decision — judges' authoritative decision
5. admin_decision  — extra round or admin ruling
```

The **implemented** tie-break logic (`_tie_break_key`) only mechanically resolves the first three
stages — `oral`, `written`, `wins` — by sorting on those fields in the order given by
`tie_break_config` (any other names in the list, including `judges_decision` and
`admin_decision`, are filtered out of the *sortable* key). If two teams are still tied after `oral`,
`written`, and `wins` have all been exhausted, `calculate_season_results` sets
`TeamSeasonResult.tie_broken_by = "admin_decision_required"` instead of silently picking a winner —
this is a signal for the administrator to resolve the remaining tie manually (an extra round or an
explicit ruling) before publishing results; it is not resolved automatically by stages 4–5.

Primary sort key is always `final_score` (descending) before any tie-break field is consulted.

## 6. Results status workflow (FR-RES-006)

Source: `apps.results.services.set_results_status`.

```text
Calculated → Under Review → Approved → Published
```

Strictly sequential — `set_results_status` rejects any transition that is not exactly "current status
+1" in that list, and refuses to advance if a season's `TeamSeasonResult` rows are in mixed statuses
(recalculate first). Only once a season's results reach `Published` do they appear on the public
results page (`results:public`) and trigger a "results published" notification to every team.
