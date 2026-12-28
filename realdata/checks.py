"""Checks that have to pass before a result counts."""

from __future__ import annotations

import numpy as np

FOUND, SAFE = 0.9, 0.02  # fixed in docs/phase-9-plan.md
CLOSE = 1e-5  # the networks work in single precision, so equal answers differ by about 1e-7


def looks_ahead(risk, length: int) -> int | None:
    """Give a predictor its first 1, 2, 3... readings and compare with seeing them all.

    `risk(n)` returns the risks for the first n readings. The answer is the first n at which a
    risk still changed afterwards, so it used later readings. None means that this never happened.
    """
    whole = np.asarray(risk(length), float)
    for n in range(1, length):
        if not np.allclose(risk(n), whole[:n], rtol=0, atol=CLOSE, equal_nan=True):
            return n
    return None


def spread_out(count: int, of: int) -> list[int]:
    """`count` places from the first to the last of `of`."""
    return np.unique(np.linspace(0, of - 1, min(count, of)).round().astype(int)).tolist()


def shows_skill(difference: dict) -> bool:
    """Clearly more detections than the alarm it was compared with, by more than chance."""
    interval = difference["detection"]["interval"]
    return interval is not None and interval[0] > 0


def claims(gain: dict, score: dict, found: dict) -> dict:
    """What may be said about a model, by the limits in docs/phase-5-to-7-plan.md. Nothing good
    may be said about one that failed a check."""
    passed = not (found["looks ahead"] or found["skill from shuffled answers"])
    detected, wrong = score["detection_rate"], score["false_alarm_rate"]
    return {"useful": passed and shows_skill(gain),
            "reliable": (passed and detected is not None and detected >= 0.9
                         and wrong is not None and wrong <= 0.1)}


def watch_claims(found: dict, nothing: dict, changes: list[dict], looks_ahead: bool) -> dict:
    """What may be said about a detector of broken sensors, by the limits in docs/phase-9-plan.md.
    What could not be measured is not claimed. `changes` are those with working sensors."""
    passed = not looks_ahead
    lost, extra = ([c[k]["change"] for c in changes] for k in ("detection", "false_alarms"))
    return {
        "finds": passed and all(found[f]["broken groups"] > 0
                                and found[f]["found in time"] >= FOUND * found[f]["broken groups"]
                                for f in ("noisy", "frozen")),
        "safe": (passed and None not in lost + extra
                 and all(v >= -SAFE for v in lost) and all(v <= SAFE for v in extra)),
        "helps": passed and nothing["harmful"] > 0 and 2 * found["harmful"] <= nothing["harmful"]}


def failed_checks(phase5: dict, phase7: dict | None = None, phase9: dict | None = None) -> list[str]:
    """One sentence for every check that did not pass."""
    out = []
    for name, result in phase5["results"].items():
        checks = result.get("checks")
        if checks and checks["looks ahead"]:
            out.append(f"The {name} model uses later readings. Its results do not count.")
        if checks and checks["skill from shuffled answers"]:
            out.append(f"The {name} model shows skill after training on shuffled answers. "
                       "Its results do not count.")
    for method, ahead in (phase7 or {}).get("looks ahead", {}).items():
        if ahead:
            out.append(f"The recovery method '{method}' uses later readings. Its results do not count.")
    for detector, ahead in (phase9 or {}).get("looks ahead", {}).items():
        if ahead:
            out.append(f"The detector '{detector}' uses later readings. Its results do not count.")
    return out
