"""Phase 2: the evaluation engine. The rules are written out in README.md."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from statistics import median

DETECTED = "detected"
TOO_EARLY = "too early"
TOO_LATE = "too late"
NO_ALARM = "no alarm"
FALSE_ALARM = "false alarm"
CORRECTLY_QUIET = "correctly quiet"

# Times like 0.70 - 0.65 come out a hair under 0.05 on a computer. Without this
# allowance, alarms exactly on a limit would pass or fail at random.
ROUNDING = 1e-9


@dataclass(frozen=True)
class Rules:
    """Example values, not physical claims. Fix them before looking at any result."""

    threshold: float = 0.5
    min_warning: float = 0.05  # seconds needed to react
    max_warning: float = 0.50  # an alarm earlier than this is not a prediction

    def __post_init__(self) -> None:
        if not all(map(math.isfinite, (self.threshold, self.min_warning, self.max_warning))):
            raise ValueError("rules must be ordinary numbers")
        if not 0 <= self.min_warning <= self.max_warning:
            raise ValueError("need 0 <= min_warning <= max_warning")


@dataclass(frozen=True)
class Predictions:
    """The risks an AI gave during one discharge, and what really happened."""

    id: str
    times: tuple[float, ...]
    risks: tuple[float | None, ...]
    disruption_time: float | None = None


@dataclass(frozen=True)
class Verdict:
    outcome: str
    alarm_time: float | None = None
    warning: float | None = None  # seconds before the disruption; negative if after


@dataclass(frozen=True)
class Report:
    verdicts: dict[str, Verdict]
    counts: dict[str, int]
    detection_rate: float | None  # None: no disruptions, so it cannot be measured
    false_alarm_rate: float | None  # None: no normal discharges, so it cannot be measured
    median_warning: float | None  # of detected disruptions only

    @property
    def missed(self) -> int:
        return sum(self.counts.get(o, 0) for o in (TOO_EARLY, TOO_LATE, NO_ALARM))


class AlarmMonitor:
    """Receives risks one at a time, as they would arrive in a control room.

    It cannot see later risks, and once the alarm has gone off it never changes.
    """

    def __init__(self, threshold: float) -> None:
        self.threshold = threshold
        self.alarm_time: float | None = None
        self._last = -math.inf

    def receive(self, time: float, risk: float | None) -> None:
        if not time > self._last or math.isinf(time):
            raise ValueError(f"time {time} does not come after {self._last}")
        self._last = time
        if self.alarm_time is None and risk is not None and risk >= self.threshold:
            self.alarm_time = time  # a missing risk (None or NaN) never sets it off


def find_alarm(times, risks, threshold: float) -> float | None:
    monitor = AlarmMonitor(threshold)
    for time, risk in zip(times, risks, strict=True):
        monitor.receive(time, risk)
    return monitor.alarm_time


def judge(alarm_time: float | None, disruption_time: float | None, rules: Rules) -> Verdict:
    """Compare a finished alarm decision with what really happened."""
    if disruption_time is None:
        return Verdict(CORRECTLY_QUIET if alarm_time is None else FALSE_ALARM, alarm_time)
    if not math.isfinite(disruption_time):
        raise ValueError("the disruption time must be an ordinary number")
    if alarm_time is None:
        return Verdict(NO_ALARM)
    warning = disruption_time - alarm_time
    if warning < rules.min_warning - ROUNDING or warning <= 0:
        outcome = TOO_LATE
    elif warning > rules.max_warning + ROUNDING:
        outcome = TOO_EARLY
    else:
        outcome = DETECTED
    return Verdict(outcome, alarm_time, warning)


def evaluate(shots: list[Predictions], rules: Rules) -> Report:
    verdicts: dict[str, Verdict] = {}
    for shot in shots:
        if shot.id in verdicts:
            raise ValueError(f"discharge {shot.id} appears twice")
        # The alarm is settled first, without the disruption time.
        alarm = find_alarm(shot.times, shot.risks, rules.threshold)
        verdicts[shot.id] = judge(alarm, shot.disruption_time, rules)
    return summarise(verdicts)


def summarise(verdicts: dict[str, Verdict]) -> Report:
    counts = Counter(v.outcome for v in verdicts.values())
    normal = counts[FALSE_ALARM] + counts[CORRECTLY_QUIET]
    disruptive = len(verdicts) - normal
    warnings = [v.warning for v in verdicts.values() if v.outcome == DETECTED]
    return Report(
        verdicts=verdicts,
        counts=dict(counts),
        detection_rate=counts[DETECTED] / disruptive if disruptive else None,
        false_alarm_rate=counts[FALSE_ALARM] / normal if normal else None,
        median_warning=median(warnings) if warnings else None,
    )
