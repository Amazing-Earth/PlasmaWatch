"""The laboratory: gives an evaluation method scripted predictions whose correct
results were worked out by hand, and reports every mistake it makes.

An evaluation method is any function (list of Predictions, Rules) -> Report.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .engine import (
    CORRECTLY_QUIET, DETECTED, FALSE_ALARM, NO_ALARM, TOO_EARLY, TOO_LATE, Predictions, Rules,
)
from .simulate import sample_times

RULES = Rules(threshold=0.5, min_warning=0.05, max_warning=0.50)
ALWAYS = (0.0, 9.0)


@dataclass(frozen=True)
class Case:
    name: str
    predictions: Predictions
    outcome: str
    alarm_time: float | None
    warning: float | None


def _case(name, outcome, alarm_time=None, warning=None, *, disruption=None, high=(), lost=(),
          quiet=0.1, alarm=0.9) -> Case:
    """Risk is `quiet`, except `alarm` during `high` and None during `lost` (time ranges)."""
    def risk(t):
        if any(a <= t <= b for a, b in lost):
            return None
        return alarm if any(a <= t <= b for a, b in high) else quiet
    times = sample_times()
    shot = Predictions(name, times, tuple(map(risk, times)), disruption)
    return Case(name, shot, outcome, alarm_time, warning)


# The expected results are typed in by hand from the rules in README.md.
# Never fill them in by running the engine: then the lab could not find its mistakes.
CASES = [
    _case("alarm in good time", DETECTED, 0.80, 0.20, disruption=1.0, high=[(0.80, 9)]),
    _case("two alarms in good time", DETECTED, 0.70, 0.30, disruption=1.0,
          high=[(0.70, 0.75), (0.90, 9)]),
    _case("shortest useful warning", DETECTED, 0.65, 0.05, disruption=0.7, high=[(0.65, 9)]),
    _case("longest accepted warning", DETECTED, 0.60, 0.50, disruption=1.1, high=[(0.60, 9)]),
    # Again at other moments, where times in single precision come out on the wrong side.
    _case("shortest useful warning, earlier", DETECTED, 0.55, 0.05, disruption=0.6, high=[(0.55, 9)]),
    _case("longest accepted warning, later", DETECTED, 0.65, 0.50, disruption=1.15, high=[(0.65, 9)]),
    _case("risk exactly at the threshold", DETECTED, 0.80, 0.20, disruption=1.0,
          high=[(0.80, 9)], alarm=0.5),
    _case("readings lost before the alarm", DETECTED, 0.80, 0.20, disruption=1.0,
          high=[(0.80, 9)], lost=[(0.60, 0.79)]),
    _case("alarm far too early", TOO_EARLY, 0.20, 0.80, disruption=1.0, high=[(0.20, 0.30)]),
    _case("early alarm, then one in time", TOO_EARLY, 0.20, 0.80, disruption=1.0,
          high=[(0.20, 0.25), (0.80, 9)]),
    _case("just too early", TOO_EARLY, 0.49, 0.51, disruption=1.0, high=[(0.49, 9)]),
    _case("always in alarm", TOO_EARLY, 0.0, 1.0, disruption=1.0, high=[ALWAYS]),
    _case("just too late", TOO_LATE, 0.96, 0.04, disruption=1.0, high=[(0.96, 9)]),
    _case("alarm at the disruption", TOO_LATE, 1.0, 0.0, disruption=1.0, high=[(1.0, 9)]),
    _case("alarm after the disruption", TOO_LATE, 1.2, -0.2, disruption=1.0, high=[(1.2, 9)]),
    _case("never any alarm", NO_ALARM, disruption=1.0),
    _case("risk rises but not enough", NO_ALARM, disruption=1.0, high=[(0.80, 9)], alarm=0.4),
    _case("all readings lost", NO_ALARM, disruption=1.0, lost=[ALWAYS]),
    _case("normal and quiet", CORRECTLY_QUIET),
    _case("normal with small rise", CORRECTLY_QUIET, high=[(0.5, 0.6)], alarm=0.4),
    _case("normal with lost readings", CORRECTLY_QUIET, lost=[(0.4, 0.8)]),
    _case("normal with one brief spike", FALSE_ALARM, 0.70, high=[(0.70, 0.70)]),
    _case("normal with three alarms", FALSE_ALARM, 0.30,
          high=[(0.30, 0.35), (0.60, 0.65), (0.90, 0.95)]),
    _case("normal, always in alarm", FALSE_ALARM, 0.0, high=[ALWAYS]),
]

# Also by hand: 18 disruptive (8 detected, 4 too early, 3 too late, 3 no alarm), 6 normal.
TOTALS = {DETECTED: 8, TOO_EARLY: 4, TOO_LATE: 3, NO_ALARM: 3, FALSE_ALARM: 3, CORRECTLY_QUIET: 3}
DETECTION_RATE = 8 / 18
FALSE_ALARM_RATE = 3 / 6
MEDIAN_WARNING = 0.20  # of 0.05, 0.05, 0.20, 0.20, 0.20, 0.30, 0.50, 0.50


def _same(a: float | None, b: float | None) -> bool:
    return a is b is None or (a is not None and b is not None and math.isclose(a, b, abs_tol=1e-6))


def check_known_answers(method) -> list[str]:
    """Is every single verdict what it should be?"""
    verdicts = method([c.predictions for c in CASES], RULES).verdicts
    mistakes = []
    for c in CASES:
        v = verdicts.get(c.name)
        if v is None:
            mistakes.append(f"{c.name}: left out")
        elif v.outcome != c.outcome:
            mistakes.append(f"{c.name}: said '{v.outcome}', should be '{c.outcome}'")
        elif not (_same(v.alarm_time, c.alarm_time) and _same(v.warning, c.warning)):
            mistakes.append(f"{c.name}: wrong alarm or warning time")
    return mistakes


def check_totals(method) -> list[str]:
    """Are the summary numbers right, also when something cannot be measured?"""
    everything = [c.predictions for c in CASES]
    report = method(everything, RULES)
    mistakes = []
    if {k: n for k, n in report.counts.items() if n} != TOTALS:
        mistakes.append(f"counts are {report.counts}")
    for name, got, expected in [
        ("detection rate", report.detection_rate, DETECTION_RATE),
        ("false alarm rate", report.false_alarm_rate, FALSE_ALARM_RATE),
        ("median warning", report.median_warning, MEDIAN_WARNING),
    ]:
        if not _same(got, expected):
            mistakes.append(f"{name} is {got}, should be {expected}")
    if method([s for s in everything if s.disruption_time], RULES).false_alarm_rate is not None:
        mistakes.append("gives a false alarm rate without any normal discharges")
    if method([s for s in everything if not s.disruption_time], RULES).detection_rate is not None:
        mistakes.append("gives a detection rate without any disruptions")
    return mistakes


def check_future(method) -> list[str]:
    """The critical test: change the predictions after a moment. Everything decided
    up to that moment must stay the same."""
    mistakes = []
    for c in CASES:
        shot = c.predictions
        original = method([shot], RULES).verdicts[shot.id].alarm_time
        for cut in range(0, len(shot.times), 5):
            now = shot.times[cut]
            later = len(shot.times) - cut - 1
            for new in (0.0, 1.0, None):
                changed = replace(shot, risks=shot.risks[:cut + 1] + (new,) * later)
                alarm = method([changed], RULES).verdicts[shot.id].alarm_time
                if _until(now, alarm) != _until(now, original):
                    mistakes.append(f"{c.name}: later predictions changed the decision at {now} s")
                    break
            else:
                continue
            break
    return mistakes


def _until(now: float, alarm: float | None) -> float | None:
    return alarm if alarm is not None and alarm <= now else None


def check_answer_not_used(method) -> list[str]:
    """Move or remove the disruption. Alarm times must not follow it."""
    mistakes = []
    for c in CASES:
        alarms = {
            method([replace(c.predictions, disruption_time=t)], RULES).verdicts[c.name].alarm_time
            for t in (None, 0.4, 0.7, 1.0, 1.3)
        }
        if len(alarms) > 1:
            mistakes.append(f"{c.name}: the alarm time depends on when the disruption happens")
    return mistakes


CHECKS = {
    "known answers": check_known_answers,
    "totals": check_totals,
    "future": check_future,
    "answer not used": check_answer_not_used,
}


def examine(method) -> dict[str, list[str]]:
    """Mistakes found by each check. All lists empty: the method passed."""
    found = {}
    for name, check in CHECKS.items():
        try:
            found[name] = check(method)
        except Exception as e:  # a method that crashes has not passed
            found[name] = [f"stopped with {type(e).__name__}: {e}"]
    return found
