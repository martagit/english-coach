from __future__ import annotations

import sys
from datetime import datetime, date

from english_coach.config import Config
from english_coach.filtering import filter_prompts
from english_coach.window import compute_window, note_basename
from english_coach.state import read_watermark, write_watermark
from english_coach import constructions, habits, vault


def run(config: Config, source, analyzer, now_utc: datetime,
        backfill_days: int = 1, override_from: date | None = None,
        override_to: date | None = None, enricher=None, pattern_enricher=None,
        include_today: bool = False, curator=None, construction_curator=None,
        construction_enricher=None) -> str:
    _run_reformat(config.vault_path)
    is_override = override_from is not None and override_to is not None
    # Today (and explicit range reprocessing) are partial/manual → don't advance
    # the watermark, so the next scheduled run still does the authoritative pass.
    no_advance = is_override or include_today

    watermark = read_watermark(config.vault_path)
    window = compute_window(now_utc, watermark, config.timezone, backfill_days,
                            override_from, override_to, include_today)
    if window.is_empty:
        print("Nothing new to process.")
        return "empty"

    constructions.seed_constructions(config.vault_path, introduced=window.days[-1],
                                     max_active=config.max_active_constructions)

    prompts = filter_prompts(source.fetch_prompts(window.start_utc, window.end_utc))
    stats = getattr(source, "last_stats", None)
    if stats is not None:
        print(stats.summary())
    label = note_basename(window.days)
    today = window.days[-1]

    if not prompts:
        vault.write_quiet_note(config.vault_path, window)
        vault.recompute_reuse(config.vault_path, config.adopted_threshold,
                              config.construction_adopted_threshold)
        _soft("Habit status", habits.recompute_habits, None, config.vault_path, today)
        _run_curator(curator, "phrase")
        _run_curator(construction_curator, "construction")
        vault.write_dashboard(config.vault_path)
        if not no_advance:
            write_watermark(config.vault_path, window.end_utc)
        print(f"Quiet day ({label}).")
        return "quiet"

    phrasebook = vault.read_phrasebook(config.vault_path)
    known_patterns = vault.read_known_patterns(config.vault_path)
    cons = constructions.read_constructions(config.vault_path)
    known_habits = _soft("Reading habits", habits.read_habits, [], config.vault_path)
    recent_focus, recent_moves = _soft("Reading history", habits.recent_history, ([], []),
                                       config.vault_path, today)
    analysis = analyzer.analyze(prompts, phrasebook, known_patterns, cons, habits=known_habits,
                                recent_focus=recent_focus, recent_moves=recent_moves)
    digest = _soft("Classifying habits", habits.classify_habits, None, config.vault_path,
                   analysis.habits, today)
    vault.write_daily_note(config.vault_path, window, len(prompts), analysis, digest)
    vault.apply_analysis_notes(config.vault_path, analysis, introduced=window.days[-1], day_label=label)
    vault.recompute_reuse(config.vault_path, config.adopted_threshold,
                          config.construction_adopted_threshold)
    _soft("Habit status", habits.recompute_habits, None, config.vault_path, today)
    _run_curator(curator, "phrase")
    _run_curator(construction_curator, "construction")
    vault.write_dashboard(config.vault_path)
    # Give any newly-created (and still bare) phrase/pattern notes content.
    _run_enricher(vault.enrich_phrase_notes, config.vault_path, enricher, "phrase")
    _run_enricher(vault.enrich_pattern_notes, config.vault_path, pattern_enricher, "pattern")
    _run_enricher(constructions.enrich_construction_notes, config.vault_path,
                  construction_enricher, "construction")
    if not no_advance:
        write_watermark(config.vault_path, window.end_utc)
    print(f"Wrote report for {label} ({len(prompts)} prompts).")
    return f"wrote:{label}"


def _soft(what: str, fn, default, *args):
    """Fail-soft: habit features must never break the daily note or the watermark."""
    try:
        return fn(*args)
    except Exception as exc:
        print(f"{what} failed (skipped): {exc}", file=sys.stderr)
        return default


def _run_reformat(vault_path) -> None:
    """Fail-soft: bring older notes to the current before → after format."""
    try:
        n = vault.reformat_notes(vault_path)
        if n:
            print(f"Reformatted {n} note(s).")
    except Exception as exc:
        print(f"Reformat failed (skipped): {exc}", file=sys.stderr)


def _run_enricher(enrich_notes, vault_path, enricher, kind: str) -> None:
    """Fail-soft: the daily note is already written, so an enrichment failure must
    not stop the watermark from advancing (that would re-analyze the same days)."""
    if enricher is None:
        return
    try:
        n = enrich_notes(vault_path, enricher)
        if n:
            print(f"Enriched {n} new {kind} note(s).")
    except Exception as exc:
        print(f"Enrichment failed (skipped): {exc}", file=sys.stderr)


def _run_curator(curator, kind: str = "phrase") -> None:
    """Fail-soft: curation must never break the daily run."""
    if curator is None:
        return
    try:
        changed = curator()
        if changed:
            print(f"Curated {changed} {kind} note(s).")
    except Exception as exc:
        print(f"Curator failed (skipped): {exc}", file=sys.stderr)
