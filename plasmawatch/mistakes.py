"""Evaluation methods that are wrong on purpose, one realistic mistake each.

The lab has to catch every one of them. Never use these to score anything.
"""

from __future__ import annotations

import math
import struct
from dataclasses import replace

from .engine import (
    DETECTED, NO_ALARM, TOO_EARLY, TOO_LATE, Rules, evaluate, find_alarm, judge, summarise,
)


def _with_alarm(find):
    """A method that is correct except for how it finds the alarm."""
    def method(shots, rules):
        return summarise({s.id: judge(find(s, rules), s.disruption_time, rules) for s in shots})
    return method


def _with_risks(change):
    """A method that is correct except that it alters the risks first."""
    return lambda shots, rules: evaluate(
        [replace(s, risks=tuple(change(s.risks))) for s in shots], rules)


def _with_verdict(change):
    """A method that is correct except that it alters each verdict."""
    def method(shots, rules):
        verdicts = evaluate(shots, rules).verdicts
        return summarise({id: change(v, rules) for id, v in verdicts.items()})
    return method


def _crossings(shot, rules):
    above = [r is not None and r >= rules.threshold for r in shot.risks]
    return [t for t, now, before in zip(shot.times, above, [False] + above) if now and not before]


def _last_alarm(shot, rules):
    return max(_crossings(shot, rules), default=None)


def _peak(shot, rules):
    risk, time = max(((r, -t) for t, r in zip(shot.times, shot.risks) if r is not None),
                     default=(-math.inf, 0))
    return -time if risk >= rules.threshold else None


def _only_near_disruption(shot, rules):
    start = -math.inf if shot.disruption_time is None else shot.disruption_time - rules.max_warning
    kept = [(t, r) for t, r in zip(shot.times, shot.risks) if t >= start]
    return find_alarm([t for t, _ in kept], [r for _, r in kept], rules.threshold)


def _smooth_both_ways(risks, reach=5):
    for i in range(len(risks)):
        near = [r for r in risks[max(0, i - reach):i + reach + 1] if r is not None]
        yield sum(near) / len(near) if near else None


def _scale_to_own_peak(risks):
    peak = max((r for r in risks if r is not None), default=0) or 1
    return [None if r is None else r / peak for r in risks]


def _compare_with_own_average(risks):
    """The average is only known when the discharge is over."""
    known = [r for r in risks if r is not None]
    average = sum(known) / len(known) if known else 0
    return [None if r is None else r - average + 0.5 for r in risks]


def _window_edge_as_disruption(shots, rules):
    """A moment inside the discharge, such as the edge of a data window, taken as the time of the
    disruption."""
    return evaluate([
        s if s.disruption_time is None
        else replace(s, disruption_time=s.times[len(s.times) // 2]) for s in shots], rules)


def _tuned_on_test(shots, rules):
    def score(report):
        return (report.detection_rate or 0) - (report.false_alarm_rate or 0)
    options = [evaluate(shots, replace(rules, threshold=n / 20)) for n in range(1, 20)]
    return max(options, key=score)


def _limits_not_included(shots, rules):
    tight = Rules(rules.threshold, rules.min_warning + 1e-6, rules.max_warning - 1e-6)
    return evaluate(shots, tight)


def _rounded_times(shots, rules):
    """Found in the first version of this project: times stored in single precision come back a
    little off, so alarms exactly on a limit fall on the wrong side of it."""
    def rounded(times):
        return struct.unpack(f"{len(times)}f", struct.pack(f"{len(times)}f", *times))
    return evaluate([replace(s, times=rounded(s.times)) for s in shots], rules)


def _ignores_silent_misses(shots, rules):
    verdicts = evaluate(shots, rules).verdicts
    return summarise({id: v for id, v in verdicts.items() if v.outcome != NO_ALARM})


def _zero_when_unmeasured(shots, rules):
    report = evaluate(shots, rules)
    return replace(report, false_alarm_rate=report.false_alarm_rate or 0.0)


def _counts_every_alarm(shots, rules):
    report = evaluate(shots, rules)
    alarms = sum(len(_crossings(s, rules)) for s in shots if s.disruption_time is None)
    return replace(report, counts={**report.counts, "false alarm": alarms})


MISTAKES = {
    "Uses the last alarm, not the first": _with_alarm(_last_alarm),
    "Uses the moment of highest risk": _with_alarm(_peak),
    "Only looks close to the known disruption": _with_alarm(_only_near_disruption),
    "Smooths risks using later values": _with_risks(_smooth_both_ways),
    "Scales risks by the peak of the whole discharge": _with_risks(_scale_to_own_peak),
    "Compares risks with the average of the whole discharge": _with_risks(
        _compare_with_own_average),
    "Takes a window edge as the disruption time": _window_edge_as_disruption,
    "Treats lost readings as an alarm": _with_risks(
        lambda risks: [1.0 if r is None else r for r in risks]),
    "Picks the threshold that scores best on the test": _tuned_on_test,
    "Accepts alarms that come too late": _with_verdict(
        lambda v, rules: replace(v, outcome=DETECTED) if v.outcome == TOO_LATE else v),
    "Accepts alarms however early": _with_verdict(
        lambda v, rules: replace(v, outcome=DETECTED) if v.outcome == TOO_EARLY else v),
    "Rejects alarms exactly on a time limit": _limits_not_included,
    "Stores times in single precision": _rounded_times,
    "Leaves out disruptions that had no alarm": _ignores_silent_misses,
    "Reports 0% false alarms with no normal discharges": _zero_when_unmeasured,
    "Counts one discharge as several false alarms": _counts_every_alarm,
}
