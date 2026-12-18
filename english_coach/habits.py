"""Habits: specific wrong forms the learner keeps producing (e.g. 'explain me').

Notes live in <vault>/Habits/, one per habit, named by the wrong form itself. Each run
appends the sentences where the habit was seen; counts and status (active / beaten)
are recomputed from the daily notes' `habits_seen` frontmatter.
"""
from __future__ import annotations

from pathlib import Path

from english_coach.constructions import _edit_section
from english_coach.fix_markup import text_key
from english_coach.frontmatter import read_note, write_note
from english_coach.models import HabitInfo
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
