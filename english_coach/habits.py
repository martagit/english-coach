"""Habits: specific wrong forms the learner keeps producing (e.g. 'explain me').

Notes live in <vault>/Habits/, one per habit, named by the wrong form itself. Each run
appends the sentences where the habit was seen; counts and status (active / beaten)
are recomputed from the daily notes' `habits_seen` frontmatter.
"""
from __future__ import annotations

import re
from datetime import date as _date, timedelta
from pathlib import Path

from english_coach.constructions import _edit_section
from english_coach.fix_markup import text_key
from english_coach.frontmatter import read_note, write_note
from english_coach.models import HabitDigest, HabitInfo
from english_coach.vault import construction_key, example_line, note_name, parse_example_line

FOLDER = "Habits"
_WHY = "**Why:**"
_SEEN = "## Seen"
_NOTHING = "_(nothing yet)_"


def habit_key(name: str) -> str:
    """Tolerant identity: the model may re-type '...' for '…', curly quotes, or capitals."""
    return construction_key(name).lower()


def _path(vault, name: str) -> Path:
    return Path(vault) / FOLDER / f"{note_name(name)}.md"


def ensure_habit_note(vault, name: str, right: str, why: str, seen) -> Path:
    path = _path(vault, name)
    if path.exists():
        return path
    fm = {"habit": name, "right": right, "status": "active", "seen_count": 0,
          "first_seen": seen, "last_seen": seen, "tags": ["habit"]}
    body = "\n".join([f"# {name}", "", f"{_WHY} {why}".rstrip(), "", _SEEN, _NOTHING])
    write_note(path, fm, body)
    return path


def _seen_pairs(lines: list[str]) -> set[tuple[str, str]]:
    out, inside = set(), False
    for line in lines:
        s = line.strip()
        if s == _SEEN:
            inside = True
        elif s.startswith("#"):
            inside = False
        elif inside and s.startswith("- ") and (p := parse_example_line(s)):
            out.add((text_key(p[0]), text_key(p[1])))
    return out


def append_habit_evidence(vault, name: str, pairs, day_label: str) -> None:
    """Append (before, after) sightings under '## Seen', skipping ones already there.
    Edits in place, so the learner's own sections survive."""
    path = _path(vault, name)
    if not path.exists():
        return
    fm, body = read_note(path)
    lines = body.splitlines()
    seen = _seen_pairs(lines)
    new = []
    for b, a in pairs:
        b, a = b.strip(), a.strip()
        k = (text_key(b), text_key(a))
        if b and a and k not in seen:
            seen.add(k)
            new.append(example_line(b, a, day_label))
    if not new:
        return
    lines = [l for l in lines if l.strip() != _NOTHING]
    _edit_section(lines, _SEEN, new, append=True)
    write_note(path, fm, "\n".join(lines))


def apply_habit_notes(vault, analysis, introduced, day_label: str) -> None:
    """Create a note for each new habit and append today's sighting to every habit."""
    for x in analysis.habits:
        ensure_habit_note(vault, x.habit, right=x.right, why=x.why, seen=introduced)
        append_habit_evidence(vault, x.habit, [(x.before, x.after)], day_label)


def read_habits(vault) -> list[HabitInfo]:
    folder = Path(vault) / FOLDER
    if not folder.is_dir():
        return []
    out = []
    for note in sorted(folder.glob("*.md")):
        fm, _ = read_note(note)
        out.append(HabitInfo(habit=str(fm.get("habit", note.stem)), right=str(fm.get("right", "")),
                             status=str(fm.get("status", "active"))))
    return out


# --- history, classification and status ----------------------------------------

BEATEN_AFTER_DAYS = 30
HISTORY_DAYS = 7
_FOCUS_LINK = re.compile(r"^\*\*\[\[(?P<name>.+?)\]\]\*\*")


def _as_date(v) -> _date | None:
    if isinstance(v, _date):
        return v
    try:
        return _date.fromisoformat(str(v))
    except (TypeError, ValueError):
        return None


def _dailies(vault):
    """(to-date, frontmatter, body) for every daily note with a readable `to` date."""
    folder = Path(vault) / "Daily"
    if not folder.is_dir():
        return []
    out = []
    for note in sorted(folder.glob("*.md")):
        fm, body = read_note(note)
        to = _as_date(fm.get("to"))
        if to is not None:
            out.append((to, fm, body))
    return sorted(out, key=lambda t: t[0])


def _focus_from_body(body: str) -> str | None:
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "## Focus pattern":
            for nxt in lines[i + 1:]:
                s = nxt.strip()
                if s.startswith("## "):
                    return None
                if m := _FOCUS_LINK.match(s):
                    return m.group("name")
    return None


def recent_history(vault, today, days: int = HISTORY_DAYS) -> tuple[list[str], list[str]]:
    """Focus patterns and softer moves from daily notes in [today - days, today), oldest
    first, without repeats. Old notes without a `focus` key fall back to the note body."""
    focus, moves = [], []
    for to, fm, body in _dailies(vault):
        if not (today - timedelta(days=days) <= to < today):
            continue
        f = fm.get("focus") or _focus_from_body(body)
        if f and f not in focus:
            focus.append(str(f))
        m = fm.get("softer_move")
        if m and m not in moves:
            moves.append(str(m))
    return focus, moves


def _sightings(vault) -> dict[str, list[_date]]:
    """habit_key -> sorted dates of daily notes that list it under `habits_seen`."""
    out: dict[str, list[_date]] = {}
    for to, fm, _ in _dailies(vault):
        for name in fm.get("habits_seen") or []:
            out.setdefault(habit_key(str(name)), []).append(to)
    return out


def _notes(vault):
    folder = Path(vault) / FOLDER
    return sorted(folder.glob("*.md")) if folder.is_dir() else []


def _set_status(vault, name: str, status: str) -> None:
    path = _path(vault, name)
    fm, body = read_note(path)
    fm["status"] = status
    write_note(path, fm, body)


def classify_habits(vault, habits, today) -> HabitDigest:
    """Relate today's habits to the vault, before today's notes are applied."""
    notes = {}
    for note in _notes(vault):
        fm, _ = read_note(note)
        notes[habit_key(str(fm.get("habit", note.stem)))] = fm
    sightings = _sightings(vault)
    today_keys = {habit_key(x.habit) for x in habits}
    digest = HabitDigest()
    for x in habits:
        fm = notes.get(habit_key(x.habit))
        if fm is None:
            digest.new.append(x)
        elif fm.get("status") == "beaten":
            digest.came_back.append((x, _as_date(fm.get("last_seen"))))
        else:
            week = [d for d in sightings.get(habit_key(x.habit), [])
                    if today - timedelta(days=HISTORY_DAYS) <= d < today]
            digest.still.append((x, len(week) + 1))
    for key, fm in notes.items():
        last = _as_date(fm.get("last_seen"))
        if (key not in today_keys and fm.get("status") != "beaten" and last is not None
                and (today - last).days >= BEATEN_AFTER_DAYS):
            digest.beaten.append(str(fm.get("habit")))
    return digest


def recompute_habits(vault, today) -> None:
    """seen_count, first_seen, last_seen and status from the daily notes' `habits_seen`.
    Beaten = not seen for BEATEN_AFTER_DAYS days, counted from the run date `today`."""
    sightings = _sightings(vault)
    for note in _notes(vault):
        fm, body = read_note(note)
        dates = sightings.get(habit_key(str(fm.get("habit", note.stem))), [])
        new = dict(fm)
        new["seen_count"] = len(dates)
        if dates:
            new["first_seen"], new["last_seen"] = dates[0], dates[-1]
        last = _as_date(new.get("last_seen"))
        stale = last is not None and (today - last).days >= BEATEN_AFTER_DAYS
        new["status"] = "beaten" if stale else "active"
        if new != fm:
            write_note(note, new, body)
