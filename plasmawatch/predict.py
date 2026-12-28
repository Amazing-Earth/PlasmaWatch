"""Simulated AI: turns sensor readings into a risk between 0 and 1.

A predictor is any function (times, sensors) -> list of risks. It is never given
the disruption time, so it cannot read the answer.
"""

from __future__ import annotations

from .simulate import SENSORS, Discharge


def simulated_ai(times, sensors) -> list[float | None]:
    """How far the working sensors have moved toward their pre-disruption levels, on
    average. Uses only the readings of the same moment. No readings: no risk (None)."""
    risks = []
    for i in range(len(times)):
        moved = [
            min(1.0, max(0.0, (values[i] - SENSORS[name][0]) / SENSORS[name][1]))
            for name, values in sensors.items() if values[i] is not None
        ]
        risks.append(sum(moved) / len(moved) if moved else None)
    return risks


def choose_threshold(predictor, tuning_shots: list[Discharge], margin: float = 0.05) -> float:
    """Just above the highest risk seen in normal tuning discharges.

    Use discharges that are not in the test set, or the test results mean nothing.
    """
    risks = [
        r for shot in tuning_shots if shot.disruption_time is None
        for r in predictor(shot.times, shot.sensors) if r is not None
    ]
    if not risks:
        raise ValueError("choosing a threshold needs normal discharges with readings")
    return max(risks) + margin


def uses_future(predictor, shot: Discharge) -> bool:
    """True if any risk differs when the predictor is given only the past.

    Replays the discharge as it would have arrived, one sample longer each time.
    """
    full = list(predictor(shot.times, shot.sensors))
    for n in range(1, len(shot.times) + 1):
        past = {name: values[:n] for name, values in shot.sensors.items()}
        if list(predictor(shot.times[:n], past)) != full[:n]:
            return True
    return False
