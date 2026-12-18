# Habits and "softer version" — design

Status: draft for approval · 2026-12-18 · size: small-to-medium change

## Why

After three months the daily note stopped feeling useful. The learner said the
most valuable suggestions were about **specific incorrect forms they use out
of habit**, e.g. a direct question written as "how to check it?" instead of
"How do I check it?". Today such forms get folded into broad pattern names
("Question formation", "Articles"), so:

- the same form is corrected again and again as if it were new, and the coach
  never says whether it is fading or coming back;
- other habitual forms ("explain me", "ask to review" with no object) end up
  filed under unrelated broad patterns and are easy to miss;
- the focus pattern has been one of the same two topics for weeks, because the
  analyzer has no memory of what it already taught.

The learner also wants to sound less blunt and more natural in tone: e.g.
"I broke it" / "you broke it" → "it looks broken", talking about the thing
rather than the person.

## Goals

1. Track each habitual wrong form as its own item, with the correct form, a
   short reason, how often it is seen and when it was last seen.
2. Lead the daily note with habits that are **new**, that **came back**, or that
   are **still showing up**, and celebrate the ones that are **beaten**.
3. Stop repeating the same focus pattern day after day.
4. Offer at most one **softer version** a day: a rewrite of a sentence that
   would sound blunt to a colleague.

## Non-goals

- Reading sources other than Claude Code prompts (PR comments, Jira, chat).
  This may come later; it raises a privacy question.
- Live reminders while typing (an option, "C", for after this ships).
- Back-filling habits from old daily notes. The tracker starts from the next run.
- Reworking the phrase and construction features. That includes the noisy
  "What if we…?" suggestions; that fix belongs in a separate change.

## Anti-goals (would make this a failure even if it works)

- Flagging correct English as a "habit" (style preferences, typos, one-off slips).
- Softer versions that make the learner sound evasive. Owning a mistake is fine:
  "I think I broke it" is natural; "it seems broken" fits when the cause is
  unknown or you don't want to point at someone.
- Tone-policing plain instructions to Claude ("fix it and push" is fine).
- A longer daily note. Habits replace space, they don't just add it.

## Approaches considered

- **A. Change only the prompt** to name exact wrong forms. Cheap, but there is
  still no memory, so repetition comes back.
- **B. Habit tracker (chosen).** One note per habit, counted across days, with
  history fed back to the analyzer. Fixes the repetition directly, reuses the
  existing per-item note and counting machinery.
- **C. B plus live reminders** via a Claude Code hook. Deferred: interrupts
  work; worth it only once B proves useful.

Chosen by the learner: **B**, plus the softer-version section.

## Design

### Habits

**What counts.** A specific word- or phrase-level form the learner produced
that one fixed correction always repairs, usually transferred from their native
language: "how to + verb?" as a direct question, "explain me", "ask to + verb"
with no object, "an access", "possibility to". Not typos, not one-off
vocabulary slips, not broad rules like "articles in general".

**Identity.** A habit is named by its short wrong form with a placeholder where
needed: `how to … ? (direct question)`, `explain me`, `ask to + verb`. The
analyzer gets the list of known habits (name → correct form, status) and must
reuse a known name verbatim for a repeat. Matching uses a tolerant key, the
same way `construction_key` does.

**Analyzer output** (both `ANALYSIS_TOOL` and the CLI JSON shape gain):

```
"habits": [{"habit": "<name>", "right": "<correct form>",
            "why": "<one plain sentence>", "before": "<verbatim>",
            "after": "<fixed>"}]
```

Limits: every known habit seen today may be reported (one example each); at
most 2 **new** habits per run. An empty list is fine.
`PATTERN_NAMING_RULE` keeps applying to patterns only. Habits are named by
the form, and the prompt says so explicitly. An example that becomes a habit is
not also listed under recurring patterns.

**Vault.** New folder `Habits/`, one note per habit:

```
---
habit: explain me
right: explain (it) to me
status: active          # active | beaten
seen_count: 6
first_seen: 2026-11-03
last_seen: 2026-12-14
tags: [habit]
---
# explain me
**Why:** "Explain" needs "to" before the person: explain it to me.

## Seen
- ~~explain me~~ **explain it to me** like I'm new to this  · _12-14_
```

The daily frontmatter gains `habits_seen: [names]`. `seen_count`, `first_seen`
and `last_seen` are recomputed from the daily notes, as `recompute_reuse`
already does for phrases, so the vault can always be rebuilt.

**Status rules** (deterministic, in code):

- new note → `active`;
- `active` and not seen for 30 days → `beaten`;
- `beaten` and seen again → `active`, and shown as *came back* that day.

**Daily note**, new first section:

```
## Habits
NEW         ✗ ask to review  →  ✓ ask it to review   — "Ask" needs a person or thing before "to".
CAME BACK   ✗ How to fix it?  →  ✓ How do I fix it?   (last seen 5 weeks ago)
STILL HERE  ✗ explain me  →  ✓ explain it to me     (3× this week)
BEATEN      possibility to · an access   (not seen for 30 days)
```

The exact markup (tables vs. lines, wiki links) follows the existing daily
note style and is left to the builder.

### Focus pattern without repetition

The analyzer receives the focus patterns from the last 7 daily notes and must
not pick any of them again unless nothing else is worth teaching. Recurring
patterns are unchanged.

### Softer version

Optional, at most one per run:

```
"softer": {"before": "<verbatim>", "after": "<rewrite>",
           "move": "thing-not-person | hedge | question-not-demand",
           "why": "<one sentence>"}
```

- Only from sentences the learner might say to a colleague: opinions,
  disagreement, reporting a problem, review feedback. Never plain instructions
  to Claude.
- Skip it if the sentence is already fine; an empty result is the normal case
  on many days.
- Rotate: the analyzer gets the moves used in the last 7 days and prefers a
  different one.
- Not counted and not tracked: it is a suggestion, not a correction.
- The prompt states the ownership nuance (own mistakes stay owned).
- Wins must not praise blunt criticism of a person as "idiomatic".

The daily frontmatter gains `softer_move`. It appears in the note as
`## Softer version`, right after Habits.

### Section order of the daily note

Habits → Softer version → Wins → Focus pattern → Recurring patterns →
New phrases → Constructions → Snapshot.

### Dashboard

`English Coaching.md` gains "Habits — active" (sorted by last_seen) and
"Habits — beaten" Dataview tables.

## Constraints

- The repo is public. `tests/test_no_personal_data.py` must keep passing, and
  all example sentences in prompts and code must be invented. None may be
  copied from the learner's prompts.
- Both backends (API tool schema and CLI JSON instruction) stay in sync.
- Fail-soft as today: a bad habit entry is dropped individually, and nothing here
  may block the daily note or the watermark.
- Existing vault notes and the learner's own edits in notes are preserved (edit
  in place, as constructions do).
- After merging, reinstall the tool (`uv tool install --reinstall <repo>`) so
  the scheduled task picks it up.

## Calls made by Claude (please check)

- Habit names are the short wrong form, not a rule name.
- 30 days unseen = beaten; at most 2 new habits per day.
- Focus-pattern cooldown of 7 days instead of an "articles trend line". An
  LLM's count of slips per day isn't reliable enough to show as a trend.
- No back-fill from old daily notes in this change.
- Softer version: at most 1 a day, 3 named moves, rotated.

## Left to the builder

Exact markdown for the Habits section, tolerant-key details, module layout
(likely a new `habits.py` modelled on `constructions.py`), and test structure.
