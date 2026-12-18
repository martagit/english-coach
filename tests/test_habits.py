from datetime import date

from english_coach import habits as h
from english_coach.frontmatter import read_note
from english_coach.models import HabitInfo

D = date(2026, 10, 1)


def test_habit_key_tolerates_ellipsis_quotes_and_case():
    assert h.habit_key("how to ... ? (direct question)") == h.habit_key("How to … ? (direct question)")
    assert h.habit_key("don’t you") == h.habit_key("don't you")


def test_ensure_habit_note_writes_frontmatter_and_body(tmp_path):
    path = h.ensure_habit_note(tmp_path, "explain me", right="explain it to me",
                               why="'Explain' needs 'to' before the person.", seen=D)
    fm, body = read_note(path)
    assert path == tmp_path / "Habits" / "explain me.md"
    assert fm == {"habit": "explain me", "right": "explain it to me", "status": "active",
                  "seen_count": 0, "first_seen": D, "last_seen": D, "tags": ["habit"]}
    assert "# explain me" in body
    assert "**Why:** 'Explain' needs 'to' before the person." in body
    assert "## Seen" in body


def test_ensure_habit_note_keeps_an_existing_note(tmp_path):
    p = h.ensure_habit_note(tmp_path, "explain me", right="explain it to me", why="a", seen=D)
    p.write_text(p.read_text(encoding="utf-8") + "\nmy own note\n", encoding="utf-8")
    h.ensure_habit_note(tmp_path, "explain me", right="other", why="b", seen=D)
    assert "my own note" in p.read_text(encoding="utf-8")


def test_append_habit_evidence_adds_lines_and_skips_duplicates(tmp_path):
    p = h.ensure_habit_note(tmp_path, "explain me", right="explain it to me", why="a", seen=D)
    h.append_habit_evidence(tmp_path, "explain me", [("explain me the flow", "explain the flow to me")],
                            "2026-10-01")
    h.append_habit_evidence(tmp_path, "explain me", [("explain me the flow", "explain the flow to me"),
                                                     ("explain me why", "explain to me why")],
                            "2026-10-02")
    body = p.read_text(encoding="utf-8")
    seen = body.split("## Seen", 1)[1]
    assert seen.count("· _10-01_") == 1
    assert seen.count("· _10-02_") == 1
    assert "_(nothing yet)_" not in seen


def test_append_habit_evidence_preserves_learner_text(tmp_path):
    p = h.ensure_habit_note(tmp_path, "explain me", right="explain it to me", why="a", seen=D)
    p.write_text(p.read_text(encoding="utf-8") + "\n## My notes\nremember this\n", encoding="utf-8")
    h.append_habit_evidence(tmp_path, "explain me", [("explain me X", "explain X to me")], "2026-10-02")
    body = p.read_text(encoding="utf-8")
    assert "## My notes\nremember this" in body
    assert body.index("· _10-02_") < body.index("## My notes")


def test_read_habits_lists_notes(tmp_path):
    h.ensure_habit_note(tmp_path, "explain me", right="explain it to me", why="a", seen=D)
    h.ensure_habit_note(tmp_path, "an access", right="access", why="b", seen=D)
    assert h.read_habits(tmp_path) == [HabitInfo("an access", "access", "active"),
                                       HabitInfo("explain me", "explain it to me", "active")]


def test_read_habits_without_folder_is_empty(tmp_path):
    assert h.read_habits(tmp_path) == []
