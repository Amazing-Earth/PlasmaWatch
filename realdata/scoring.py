"""Scores real discharges with the Phase 2 engine, and says how certain each score is."""

from __future__ import annotations

import math

import numpy as np

from plasmawatch.engine import DETECTED, FALSE_ALARM, Predictions, Rules, evaluate


def predictions(discharges, risks) -> list[Predictions]:
    """Only the scored part: from the planned start to the disruption or the plasma's end."""
    return [Predictions(d.id, tuple(d.times[d.start:].tolist()),
                        tuple(np.asarray(r, float)[d.start:].tolist()), d.disruption_time)
            for d, r in zip(discharges, risks, strict=True)]


def peak(risks) -> float:
    """The highest risk. Missing risks are passed over, as the alarm engine does."""
    known = np.asarray(risks, float)
    known = known[~np.isnan(known)]
    return float(known.max()) if len(known) else -math.inf


def lowest_limit(peaks, allowed: float) -> float:
    """The lowest limit that at most `allowed` of these peaks reach."""
    highest = sorted(peaks, reverse=True)
    if not highest:
        raise ValueError("there are no discharges to choose a limit on")
    count = math.floor(allowed * len(highest) + 1e-9)
    # If every one of them may reach it, any limit will do.
    return math.nextafter(highest[count] if count < len(highest) else -math.inf, math.inf)


def choose_threshold(discharges, risks, allowed: float) -> float:
    """The lowest threshold with false alarms in at most `allowed` of the normal discharges.

    Give it validation discharges only.
    """
    highest = [peak(r[d.start:]) for d, r in zip(discharges, risks) if d.disruption_time is None]
    if not highest:
        raise ValueError("choosing a threshold needs normal discharges")
    return lowest_limit(highest, allowed)


def wilson(hits: int, total: int) -> tuple[float, float] | None:
    """95% interval of a single rate."""
    if total == 0:
        return None
    z, p = 1.959964, hits / total
    middle = p + z * z / (2 * total)
    reach = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return max(0.0, (middle - reach) / (1 + z * z / total)), min(1.0, (middle + reach) / (1 + z * z / total))


def score(shots: list[Predictions], threshold: float, min_warning: float,
          max_warning: float) -> dict:
    report = evaluate(shots, Rules(threshold, min_warning, max_warning))
    disrupted = [s.id for s in shots if s.disruption_time is not None]
    normal = [s.id for s in shots if s.disruption_time is None]
    caught = [report.verdicts[i].outcome == DETECTED for i in disrupted]
    wrong = [report.verdicts[i].outcome == FALSE_ALARM for i in normal]
    warnings = sorted(v.warning for v in report.verdicts.values() if v.outcome == DETECTED)
    return {
        "threshold": threshold,
        "detected": sum(caught), "disruptions": len(caught),
        "detection_rate": report.detection_rate, "detection_interval": wilson(sum(caught), len(caught)),
        "false_alarms": sum(wrong), "normal": len(wrong),
        "false_alarm_rate": report.false_alarm_rate, "false_alarm_interval": wilson(sum(wrong), len(wrong)),
        "missed": report.missed, "counts": report.counts,
        "median_warning_ms": None if report.median_warning is None else report.median_warning * 1000,
        "warning_quarter_ms": [warnings[len(warnings) // 4] * 1000,
                               warnings[(3 * len(warnings)) // 4] * 1000] if warnings else None,
        "verdicts": {i: (v.outcome, v.alarm_time) for i, v in report.verdicts.items()},
    }


class DayResampler:
    """Intervals for differences between two results on the same discharges.

    Discharges of one day are alike, so whole days are drawn, not single discharges.
    """

    def __init__(self, discharges, draws: int = 2000, seed: int = 0) -> None:
        days = sorted({d.day for d in discharges})
        place = {day: i for i, day in enumerate(days)}
        random = np.random.default_rng(seed)
        self.weights = random.multinomial(len(days), [1 / len(days)] * len(days), draws)
        self.day = np.array([place[d.day] for d in discharges])
        self.ids = [d.id for d in discharges]
        self.disrupted = np.array([d.disruption_time is not None for d in discharges])

    def _rates(self, result, outcome, group):
        hit = np.array([result["verdicts"][i][0] == outcome for i in self.ids], float)
        n = self.weights.shape[1]
        hits = np.bincount(self.day[group], hit[group], n)
        return hits, np.bincount(self.day[group], minlength=n)

    def difference(self, new: dict, old: dict) -> dict:
        """new minus old, in detection rate and false alarm rate, with 95% intervals.

        None where there is nothing to measure it on.
        """
        out = {}
        for name, outcome, group in (("detection", DETECTED, self.disrupted),
                                     ("false_alarms", FALSE_ALARM, ~self.disrupted)):
            a, n = self._rates(new, outcome, group)
            b, _ = self._rates(old, outcome, group)
            if n.sum() == 0:
                out[name] = {"change": None, "interval": None}
                continue
            drawn_n = self.weights @ n
            usable = drawn_n > 0
            drawn = (self.weights[usable] @ (a - b)) / drawn_n[usable]
            out[name] = {"change": float((a.sum() - b.sum()) / n.sum()),
                         "interval": [float(q) for q in np.quantile(drawn, (0.025, 0.975))]}
        return out
