"""Date spans: merge, gap, overlap, and membership.

Everything is inclusive of both ends, because that is how a coverage record
reads: 2026-01-01 to 2026-01-31 covers 31 days, both dates included.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Iterable, List, Optional

Date = dt.date


@dataclass(frozen=True)
class Span:
    start: Date
    end: Date
    label: str = ""

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(f"span ends before it starts: {self.start} to {self.end}")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def contains(self, day: Date) -> bool:
        return self.start <= day <= self.end

    def overlaps(self, other: "Span") -> bool:
        return self.start <= other.end and other.start <= self.end

    def intersection(self, other: "Span") -> Optional["Span"]:
        if not self.overlaps(other):
            return None
        return Span(max(self.start, other.start), min(self.end, other.end))

    def __str__(self) -> str:
        return f"{self.start.isoformat()}..{self.end.isoformat()}"


def merge(spans: Iterable[Span]) -> List[Span]:
    """Union of spans, sorted, with touching or overlapping ones joined."""
    ordered = sorted(spans, key=lambda span: (span.start, span.end))
    merged: List[Span] = []
    for span in ordered:
        if not merged:
            merged.append(span)
            continue
        last = merged[-1]
        if span.start <= last.end + dt.timedelta(days=1):
            merged[-1] = Span(last.start, max(last.end, span.end), last.label or span.label)
        else:
            merged.append(span)
    return merged


def gaps(spans: Iterable[Span]) -> List[Span]:
    """Uncovered days between the first and last span."""
    merged = merge(spans)
    out: List[Span] = []
    for previous, current in zip(merged, merged[1:]):
        start = previous.end + dt.timedelta(days=1)
        end = current.start - dt.timedelta(days=1)
        if start <= end:
            out.append(Span(start, end))
    return out


def overlaps(spans: Iterable[Span]) -> List[Span]:
    """Days covered by more than one span."""
    ordered = sorted(spans, key=lambda span: (span.start, span.end))
    out: List[Span] = []
    for index, first in enumerate(ordered):
        for second in ordered[index + 1:]:
            if second.start > first.end:
                break
            shared = first.intersection(second)
            if shared is not None:
                out.append(shared)
    return merge(out)


def total_days(spans: Iterable[Span]) -> int:
    return sum(span.days for span in merge(spans))


def covering(spans: Iterable[Span], day: Date) -> List[Span]:
    return [span for span in spans if span.contains(day)]


def in_any(spans: Iterable[Span], day: Date) -> bool:
    return any(span.contains(day) for span in spans)
