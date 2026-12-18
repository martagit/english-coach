from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, date


@dataclass(frozen=True)
class UserPrompt:
    text: str
    timestamp_utc: datetime


@dataclass(frozen=True)
class Window:
    start_utc: datetime
    end_utc: datetime
    days: list[date]

    @property
    def is_empty(self) -> bool:
        return not self.days or self.start_utc >= self.end_utc


@dataclass(frozen=True)
class Win:
    phrase: str
    quote: str


@dataclass(frozen=True)
class BeforeAfter:
    before: str
    after: str


@dataclass(frozen=True)
class FocusPattern:
    pattern: str
    explanation: str
    examples: list[BeforeAfter]


@dataclass(frozen=True)
class Recurring:
    pattern: str
    before: str
    after: str


@dataclass(frozen=True)
class NewPhrase:
    phrase: str
    meaning: str
    example: str


@dataclass(frozen=True)
class MissedConstruction:
    construction: str
    before: str
    after: str


@dataclass(frozen=True)
class NewConstruction:
    construction: str
    rule: str
    example: str


@dataclass(frozen=True)
class Habit:
    """A habitual wrong form, named by the form itself (e.g. 'explain me')."""
    habit: str
    right: str
    why: str
    before: str
    after: str


@dataclass(frozen=True)
class Softer:
    """One optional rewrite of a blunt colleague-facing sentence (not a correction)."""
    before: str
    after: str
    move: str
    why: str


@dataclass(frozen=True)
class Analysis:
    wins: list[Win]
    focus_pattern: FocusPattern | None
    recurring: list[Recurring]
    new_phrases: list[NewPhrase]
    reused_phrases: list[str]
    snapshot: list[str]
    construction_wins: list[Win] = field(default_factory=list)
    missed_constructions: list[MissedConstruction] = field(default_factory=list)
    new_constructions: list[NewConstruction] = field(default_factory=list)
    habits: list[Habit] = field(default_factory=list)
    softer: Softer | None = None


@dataclass(frozen=True)
class PhraseInfo:
    phrase: str
    status: str
    reuse_count: int


@dataclass(frozen=True)
class ConstructionInfo:
    construction: str
    status: str
    reuse_count: int
    rule: str = ""


@dataclass(frozen=True)
class HabitInfo:
    habit: str
    right: str
    status: str


@dataclass(frozen=True)
class HabitDigest:
    """How today's habits relate to the vault: new, came back (with the date last seen
    before today), still showing up (with times seen in the last 7 days), and the
    names of habits that turn beaten today."""
    new: list[Habit] = field(default_factory=list)
    came_back: list[tuple[Habit, date | None]] = field(default_factory=list)
    still: list[tuple[Habit, int]] = field(default_factory=list)
    beaten: list[str] = field(default_factory=list)
