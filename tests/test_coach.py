from datetime import datetime, timezone, date
from pathlib import Path
from english_coach.coach import run
from english_coach.config import Config
from english_coach.models import Analysis, UserPrompt
from english_coach.state import read_watermark


def _cfg(tmp_path):
    return Config(vault_path=tmp_path, timezone="Europe/Berlin")


def _p(text, ts="2026-07-05T09:00:00+00:00"):
    return UserPrompt(text=text, timestamp_utc=datetime.fromisoformat(ts))


class FakeSource:
    def __init__(self, prompts):
        self._prompts = prompts

    def fetch_prompts(self, start_utc, end_utc):
        return self._prompts


class FakeAnalyzer:
    def __init__(self, analysis):
        self._analysis = analysis
        self.called = False

    def analyze(self, prompts, phrasebook, known_patterns=(), constructions=(), **history):
        self.history = history
        self.called = True
        self.known_patterns = list(known_patterns)
        self.constructions = list(constructions)
        return self._analysis


def _empty_analysis():
    return Analysis(wins=[], focus_pattern=None, recurring=[], new_phrases=[],
                    reused_phrases=["park it"], snapshot=["ok"])


NOW = datetime(2026, 7, 6, 5, tzinfo=timezone.utc)  # Mon; yesterday = Sun 07-05


def test_run_writes_daily_and_advances_watermark(tmp_path):
    prompts = [_p("Why we need here the reference?", "2026-07-05T09:00:00+00:00")]
    analyzer = FakeAnalyzer(_empty_analysis())
    status = run(_cfg(tmp_path), FakeSource(prompts), analyzer, now_utc=NOW)
    assert status == "wrote:2026-07-05"
    assert (tmp_path / "Daily" / "2026-07-05.md").exists()
    assert (tmp_path / "English Coaching.md").exists()
    assert analyzer.called is True
    assert read_watermark(tmp_path) is not None


def test_run_quiet_day_when_only_noise(tmp_path):
    prompts = [_p("ok", "2026-07-05T09:00:00+00:00")]
    analyzer = FakeAnalyzer(_empty_analysis())
    status = run(_cfg(tmp_path), FakeSource(prompts), analyzer, now_utc=NOW)
    assert status == "quiet"
    assert analyzer.called is False
    assert (tmp_path / "Daily" / "2026-07-05.md").exists()


def test_run_empty_window_is_noop(tmp_path):
    # Pre-seed watermark at end of yesterday so window is empty.
    from english_coach.state import write_watermark
    write_watermark(tmp_path, datetime(2026, 7, 5, 22, tzinfo=timezone.utc))
    status = run(_cfg(tmp_path), FakeSource([]), FakeAnalyzer(_empty_analysis()), now_utc=NOW)
    assert status == "empty"


def test_run_override_does_not_advance_watermark(tmp_path):
    from english_coach.state import write_watermark, read_watermark
    from datetime import date
    wm = datetime(2026, 7, 5, 22, tzinfo=timezone.utc)
    write_watermark(tmp_path, wm)
    prompts = [_p("Why we need here the reference?", "2026-06-30T09:00:00+00:00")]
    run(_cfg(tmp_path), FakeSource(prompts), FakeAnalyzer(_empty_analysis()), now_utc=NOW,
        override_from=date(2026, 6, 30), override_to=date(2026, 6, 30))
    assert read_watermark(tmp_path) == wm  # unchanged by override reprocessing


def test_run_calls_curator_on_normal_day(tmp_path):
    prompts = [_p("Why we need here the reference?", "2026-07-05T09:00:00+00:00")]
    calls = []
    status = run(_cfg(tmp_path), FakeSource(prompts), FakeAnalyzer(_empty_analysis()),
                 now_utc=NOW, curator=lambda: calls.append(1) or 1)
    assert status == "wrote:2026-07-05"
    assert calls == [1]


def test_run_calls_curator_on_quiet_day(tmp_path):
    prompts = [_p("ok", "2026-07-05T09:00:00+00:00")]
    calls = []
    status = run(_cfg(tmp_path), FakeSource(prompts), FakeAnalyzer(_empty_analysis()),
                 now_utc=NOW, curator=lambda: calls.append(1) or 0)
    assert status == "quiet"
    assert calls == [1]


def test_run_survives_curator_failure(tmp_path):
    prompts = [_p("Why we need here the reference?", "2026-07-05T09:00:00+00:00")]

    def boom():
        raise RuntimeError("LLM down")

    status = run(_cfg(tmp_path), FakeSource(prompts), FakeAnalyzer(_empty_analysis()),
                 now_utc=NOW, curator=boom)
    assert status == "wrote:2026-07-05"  # run still succeeds
    assert (tmp_path / "Daily" / "2026-07-05.md").exists()


def test_run_passes_vault_patterns_to_analyzer(tmp_path):
    from english_coach.vault import ensure_pattern_note
    ensure_pattern_note(tmp_path, "Articles", "a/an/the usage")
    analyzer = FakeAnalyzer(_empty_analysis())
    run(_cfg(tmp_path), FakeSource([_p("Why we need here the reference?")]), analyzer, now_utc=NOW)
    assert analyzer.known_patterns == [("Articles", "a/an/the usage")]


def test_run_survives_enricher_failure_and_advances_watermark(tmp_path, capsys):
    prompts = [_p("Why we need here the reference?", "2026-07-05T09:00:00+00:00")]

    def boom(items):
        raise RuntimeError("enrich LLM down")

    from english_coach.vault import ensure_pattern_note, ensure_phrase_note
    # bare notes so both enrichers get called
    ensure_phrase_note(tmp_path, "park it", date(2026, 7, 1))
    ensure_pattern_note(tmp_path, "Articles", "a/an/the usage")
    status = run(_cfg(tmp_path), FakeSource(prompts), FakeAnalyzer(_empty_analysis()),
                 now_utc=NOW, enricher=boom, pattern_enricher=boom)
    assert status == "wrote:2026-07-05"
    assert read_watermark(tmp_path) is not None
    err = capsys.readouterr().err
    assert err.count("Enrichment failed (skipped): enrich LLM down") == 2


from english_coach.frontmatter import read_note
from english_coach.models import Win


def test_run_seeds_constructions_into_existing_vault_and_passes_them(tmp_path):
    (tmp_path / "Phrases").mkdir()  # an existing vault without Constructions/
    analyzer = FakeAnalyzer(Analysis(wins=[], focus_pattern=None, recurring=[], new_phrases=[],
                                     reused_phrases=[], snapshot=[],
                                     construction_wins=[Win("be supposed to", "it's supposed to retry")]))
    status = run(_cfg(tmp_path), FakeSource([_p("Why isn't it retried here?")]), analyzer, now_utc=NOW)
    assert status == "wrote:2026-07-05"
    names = {c.construction for c in analyzer.constructions}
    assert "be supposed to" in names
    fm, _ = read_note(tmp_path / "Constructions" / "be supposed to.md")
    assert fm["reuse_count"] == 1
    daily_fm, _ = read_note(tmp_path / "Daily" / "2026-07-05.md")
    assert daily_fm["constructions_used"] == ["be supposed to"]


def test_construction_curator_and_enricher_are_called_and_fail_soft(tmp_path, capsys):
    calls = []

    def boom():
        calls.append("curator")
        raise RuntimeError("curator down")

    def enricher(items):
        calls.append("enricher")
        raise RuntimeError("enricher down")

    status = run(_cfg(tmp_path), FakeSource([_p("Why isn't it retried here?")]),
                 FakeAnalyzer(_empty_analysis()), now_utc=NOW,
                 construction_curator=boom, construction_enricher=enricher)
    assert status == "wrote:2026-07-05"
    assert calls == ["curator", "enricher"]
    err = capsys.readouterr().err
    assert "curator down" in err and "enricher down" in err
    assert read_watermark(tmp_path) is not None


def test_quiet_day_still_seeds_constructions(tmp_path):
    run(_cfg(tmp_path), FakeSource([_p("ok")]), FakeAnalyzer(_empty_analysis()), now_utc=NOW)
    assert (tmp_path / "Constructions" / "be supposed to.md").exists()


def test_run_reformats_old_notes_first(tmp_path):
    from english_coach.frontmatter import read_note, write_note
    write_note(tmp_path / "Patterns" / "Articles.md", {"pattern": "Articles"},
               "# Articles\n\n**Rule:** r\n\n## Before → after\n- ✗ use mcp → ✓ use the mcp")
    run(_cfg(tmp_path), FakeSource([]), FakeAnalyzer(_empty_analysis()), now_utc=NOW)
    assert "- use **the** mcp" in read_note(tmp_path / "Patterns" / "Articles.md")[1]


def test_run_survives_reformat_failure(tmp_path, monkeypatch, capsys):
    from english_coach import coach

    def boom(v):
        raise OSError("locked")

    monkeypatch.setattr(coach.vault, "reformat_notes", boom)
    prompts = [_p("Why we need here the reference?")]
    assert run(_cfg(tmp_path), FakeSource(prompts), FakeAnalyzer(_empty_analysis()),
               now_utc=NOW) == "wrote:2026-07-05"
    assert "Reformat failed (skipped): locked" in capsys.readouterr().err


# --- habits -----------------------------------------------------------------------

from english_coach import habits
from english_coach.frontmatter import read_note, write_note
from english_coach.models import Habit, HabitInfo

_ASK = Habit("ask to + verb", "ask it to + verb", "needs an object", "ask to review it",
             "ask it to review it")


def _habit_analysis():
    a = _empty_analysis()
    return Analysis(**{**a.__dict__, "habits": [_ASK]})


def test_run_passes_habits_and_recent_history_to_analyzer(tmp_path):
    habits.ensure_habit_note(tmp_path, "explain me", right="explain it to me", why="w",
                             seen=date(2026, 7, 1))
    write_note(tmp_path / "Daily" / "2026-07-04.md",
               {"from": date(2026, 7, 4), "to": date(2026, 7, 4), "focus": "Articles",
                "softer_move": "hedge"}, "x")
    analyzer = FakeAnalyzer(_empty_analysis())
    run(_cfg(tmp_path), FakeSource([_p("Why we need here the reference?")]), analyzer, now_utc=NOW)
    assert analyzer.history["habits"] == [HabitInfo("explain me", "explain it to me", "active")]
    assert analyzer.history["recent_focus"] == ["Articles"]
    assert analyzer.history["recent_moves"] == ["hedge"]


def test_run_writes_habit_note_and_new_label(tmp_path):
    run(_cfg(tmp_path), FakeSource([_p("ask to review it")]), FakeAnalyzer(_habit_analysis()),
        now_utc=NOW)
    fm, body = read_note(tmp_path / "Daily" / "2026-07-05.md")
    assert fm["habits_seen"] == ["ask to + verb"]
    assert body.startswith("## Habits") and "**New:** [[ask to + verb]]" in body
    hfm, _ = read_note(tmp_path / "Habits" / "ask to + verb.md")
    assert (hfm["seen_count"], hfm["last_seen"], hfm["status"]) == (1, date(2026, 7, 5), "active")


def test_quiet_day_still_updates_habit_status(tmp_path):
    habits.ensure_habit_note(tmp_path, "explain me", right="r", why="w", seen=date(2026, 5, 1))
    run(_cfg(tmp_path), FakeSource([_p("ok")]), FakeAnalyzer(_empty_analysis()), now_utc=NOW)
    fm, _ = read_note(tmp_path / "Habits" / "explain me.md")
    assert fm["status"] == "beaten"


def test_run_survives_habit_failures(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("habit boom")
    for name in ("read_habits", "recent_history", "classify_habits", "recompute_habits",
                 "apply_habit_notes"):
        monkeypatch.setattr(habits, name, boom)
    analyzer = FakeAnalyzer(_habit_analysis())
    status = run(_cfg(tmp_path), FakeSource([_p("ask to review it")]), analyzer, now_utc=NOW)
    assert status == "wrote:2026-07-05"
    assert analyzer.history["habits"] == [] and analyzer.history["recent_focus"] == []
    _, body = read_note(tmp_path / "Daily" / "2026-07-05.md")
    assert "[[ask to + verb]]" in body
    assert read_watermark(tmp_path) is not None
    assert "habit boom" in capsys.readouterr().err
