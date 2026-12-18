# tests/test_models.py
from datetime import datetime, timezone, date
from english_coach.models import UserPrompt, Window, Analysis


def test_userprompt_holds_text_and_utc():
    p = UserPrompt(text="hello", timestamp_utc=datetime(2026, 7, 5, tzinfo=timezone.utc))
    assert p.text == "hello"
    assert p.timestamp_utc.tzinfo is timezone.utc


def test_window_is_empty_when_no_days():
    w = Window(
        start_utc=datetime(2026, 7, 5, tzinfo=timezone.utc),
        end_utc=datetime(2026, 7, 5, tzinfo=timezone.utc),
        days=[],
    )
    assert w.is_empty is True


def test_window_not_empty_with_days():
    w = Window(
        start_utc=datetime(2026, 7, 5, tzinfo=timezone.utc),
        end_utc=datetime(2026, 7, 6, tzinfo=timezone.utc),
        days=[date(2026, 7, 5)],
    )
    assert w.is_empty is False


def test_analysis_defaults_constructible():
    a = Analysis(wins=[], focus_pattern=None, recurring=[], new_phrases=[], reused_phrases=[], snapshot=[])
    assert a.wins == []


def test_analysis_construction_fields_default_empty():
    from english_coach.models import Analysis
    a = Analysis(wins=[], focus_pattern=None, recurring=[], new_phrases=[],
                 reused_phrases=[], snapshot=[])
    assert a.construction_wins == []
    assert a.missed_constructions == []
    assert a.new_constructions == []


def test_construction_dataclasses():
    from english_coach.models import ConstructionInfo, MissedConstruction, NewConstruction
    assert MissedConstruction("be supposed to", "b", "a").after == "a"
    assert NewConstruction("unless", "rule", "ex").rule == "rule"
    assert ConstructionInfo("unless", "active", 2).rule == ""


def test_habit_and_softer_hold_their_fields():
    from english_coach.models import Habit, Softer
    h = Habit(habit="explain me", right="explain it to me", why="Explain needs 'to'.",
              before="explain me the flow", after="explain the flow to me")
    s = Softer(before="you broke it", after="it looks broken", move="thing-not-person",
               why="Talk about the thing.")
    assert (h.habit, h.right, h.before, h.after) == (
        "explain me", "explain it to me", "explain me the flow", "explain the flow to me")
    assert s.move == "thing-not-person"


def test_analysis_habit_fields_default_empty():
    a = Analysis(wins=[], focus_pattern=None, recurring=[], new_phrases=[],
                 reused_phrases=[], snapshot=[])
    assert a.habits == []
    assert a.softer is None


def test_habit_info_and_digest():
    from english_coach.models import Habit, HabitDigest, HabitInfo
    info = HabitInfo(habit="explain me", right="explain it to me", status="active")
    h = Habit("explain me", "explain it to me", "", "a", "b")
    d = HabitDigest(new=[h], came_back=[(h, date(2026, 11, 1))], still=[(h, 3)],
                    beaten=["an access"])
    assert info.status == "active"
    assert d.beaten == ["an access"] and d.still[0][1] == 3
    assert HabitDigest().new == [] and HabitDigest().beaten == []
