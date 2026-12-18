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


# --- history, classification and status ----------------------------------------

from datetime import timedelta

from english_coach.frontmatter import write_note
from english_coach.models import Habit, HabitDigest

TODAY = date(2026, 12, 18)


def _daily(vault, day, body="", **fm):
    write_note(vault / "Daily" / f"{day.isoformat()}.md", {"from": day, "to": day, **fm}, body)


def _h(name, before="b"):
    return Habit(name, "r", "w", before, "a")


def test_recent_history_reads_last_seven_days_oldest_first(tmp_path):
    _daily(tmp_path, TODAY - timedelta(days=9), focus="Too old", softer_move="hedge")
    _daily(tmp_path, TODAY - timedelta(days=3), focus="Articles", softer_move="hedge")
    _daily(tmp_path, TODAY - timedelta(days=1), focus="Prepositions", softer_move="thing-not-person")
    _daily(tmp_path, TODAY, focus="Same day")  # a re-run of today is not history
    assert h.recent_history(tmp_path, TODAY) == (["Articles", "Prepositions"],
                                                 ["hedge", "thing-not-person"])


def test_recent_history_falls_back_to_focus_heading_for_old_notes(tmp_path):
    _daily(tmp_path, TODAY - timedelta(days=2),
           body="## Wins\n- x\n\n## Focus pattern\n**[[Question formation]]** — explain\n")
    _daily(tmp_path, TODAY - timedelta(days=1), body="## Focus pattern\n(none this time)\n")
    assert h.recent_history(tmp_path, TODAY) == (["Question formation"], [])


def test_recent_history_without_daily_folder(tmp_path):
    assert h.recent_history(tmp_path, TODAY) == ([], [])


def test_classify_new_came_back_still_and_beaten(tmp_path):
    h.ensure_habit_note(tmp_path, "explain me", right="r", why="w", seen=TODAY)
    h.ensure_habit_note(tmp_path, "an access", right="r", why="w", seen=TODAY)
    h.ensure_habit_note(tmp_path, "how to … ?", right="r", why="w", seen=TODAY)
    h.ensure_habit_note(tmp_path, "possibility to", right="r", why="w", seen=TODAY)
    _daily(tmp_path, TODAY - timedelta(days=40), habits_seen=["how to … ?"])
    _daily(tmp_path, TODAY - timedelta(days=30), habits_seen=["possibility to"])  # turns beaten today
    _daily(tmp_path, TODAY - timedelta(days=2), habits_seen=["explain me"])
    _daily(tmp_path, TODAY - timedelta(days=1), habits_seen=["explain me", "an access"])
    h.recompute_habits(tmp_path, TODAY - timedelta(days=1))
    h._set_status(tmp_path, "how to … ?", "beaten")   # beaten earlier, comes back today

    d = h.classify_habits(tmp_path, [_h("explain me"), _h("how to … ?"), _h("ask to + verb")], TODAY)
    assert [x.habit for x in d.new] == ["ask to + verb"]
    assert [(x.habit, last) for x, last in d.came_back] == [("how to … ?", TODAY - timedelta(days=40))]
    assert [(x.habit, n) for x, n in d.still] == [("explain me", 3)]
    assert d.beaten == ["possibility to"]


def test_classify_with_no_habits_and_no_folder(tmp_path):
    assert h.classify_habits(tmp_path, [], TODAY) == HabitDigest()


def test_recompute_sets_counts_dates_and_status(tmp_path):
    h.ensure_habit_note(tmp_path, "explain me", right="r", why="w", seen=TODAY)
    h.ensure_habit_note(tmp_path, "an access", right="r", why="w", seen=TODAY)
    h.ensure_habit_note(tmp_path, "never seen", right="r", why="w", seen=TODAY - timedelta(days=31))
    _daily(tmp_path, TODAY - timedelta(days=45), habits_seen=["explain me", "an access"])
    _daily(tmp_path, TODAY - timedelta(days=5), habits_seen=["explain me"])
    _daily(tmp_path, TODAY - timedelta(days=4))  # old note without the key
    h.recompute_habits(tmp_path, TODAY)
    fm, _ = read_note(tmp_path / "Habits" / "explain me.md")
    assert (fm["seen_count"], fm["first_seen"], fm["last_seen"], fm["status"]) == (
        2, TODAY - timedelta(days=45), TODAY - timedelta(days=5), "active")
    fm, _ = read_note(tmp_path / "Habits" / "an access.md")
    assert (fm["seen_count"], fm["status"]) == (1, "beaten")
    fm, _ = read_note(tmp_path / "Habits" / "never seen.md")
    assert (fm["seen_count"], fm["status"]) == (0, "beaten")


def test_recompute_reactivates_a_beaten_habit_seen_again(tmp_path):
    h.ensure_habit_note(tmp_path, "explain me", right="r", why="w", seen=TODAY)
    h._set_status(tmp_path, "explain me", "beaten")
    _daily(tmp_path, TODAY, habits_seen=["explain me"])
    h.recompute_habits(tmp_path, TODAY)
    fm, _ = read_note(tmp_path / "Habits" / "explain me.md")
    assert fm["status"] == "active" and fm["last_seen"] == TODAY


# --- review fixes -----------------------------------------------------------------

def test_habit_key_collapses_spacing_left_by_removed_question_mark():
    assert h.habit_key("how to … ? (direct question)") == h.habit_key("how to ...? (direct question)")


def _simulate_run(vault, habits_today, day):
    from english_coach.models import Analysis
    a = Analysis(wins=[], focus_pattern=None, recurring=[], new_phrases=[], reused_phrases=[],
                 snapshot=[], habits=habits_today)
    h.apply_habit_notes(vault, a, day, day.isoformat())
    _daily(vault, day, prompt_count=5, habits_seen=[x.habit for x in habits_today])
    h.recompute_habits(vault, day)


def test_classify_is_stable_when_the_same_day_is_reprocessed(tmp_path):
    old = TODAY - timedelta(days=40)
    _simulate_run(tmp_path, [_h("how to … ?")], old)
    _daily(tmp_path, TODAY - timedelta(days=1), prompt_count=5)
    today = [_h("how to … ?"), _h("ask to + verb")]
    first = h.classify_habits(tmp_path, today, TODAY)
    _simulate_run(tmp_path, today, TODAY)            # e.g. --include-today, then the scheduled run
    second = h.classify_habits(tmp_path, today, TODAY)
    assert first == second
    assert [x.habit for x in second.new] == ["ask to + verb"]
    assert [(x.habit, d) for x, d in second.came_back] == [("how to … ?", old)]


def test_beaten_crossing_on_a_quiet_day_is_celebrated_on_the_next_working_day(tmp_path):
    _simulate_run(tmp_path, [_h("explain me")], TODAY - timedelta(days=32))  # 30 days → crossing at -2
    _daily(tmp_path, TODAY - timedelta(days=3), prompt_count=5)
    _daily(tmp_path, TODAY - timedelta(days=2), prompt_count=0)   # quiet: the status flips here
    h.recompute_habits(tmp_path, TODAY - timedelta(days=2))
    _daily(tmp_path, TODAY - timedelta(days=1), prompt_count=0)
    assert h.classify_habits(tmp_path, [], TODAY).beaten == ["explain me"]
    _daily(tmp_path, TODAY, prompt_count=5)
    assert h.classify_habits(tmp_path, [], TODAY + timedelta(days=1)).beaten == []


def test_rerunning_a_past_day_does_not_reactivate_a_beaten_habit(tmp_path):
    _simulate_run(tmp_path, [_h("explain me")], TODAY - timedelta(days=40))
    _daily(tmp_path, TODAY - timedelta(days=1), prompt_count=5)
    h.recompute_habits(tmp_path, TODAY - timedelta(days=35))     # --from/--to on an old date
    fm, _ = read_note(tmp_path / "Habits" / "explain me.md")
    assert fm["status"] == "beaten"
