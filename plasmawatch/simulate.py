"""Phase 1: fictional plasma discharges with known answers, and sensor faults.

The signals are invented. They are a test bed with a known truth, not plasma physics.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

STEP = 0.01  # seconds between samples
DURATION = 1.5

# sensor: (healthy level, change by the time of the disruption)
SENSORS = {
    "current": (1.0, -0.4),
    "radiation": (0.3, 0.6),
    "magnetic": (0.1, 0.8),
}


@dataclass(frozen=True)
class Discharge:
    """One experiment. A reading of None means the sensor gave nothing."""

    id: str
    times: tuple[float, ...]
    sensors: dict[str, tuple[float | None, ...]]
    disruption_time: float | None = None  # None: a normal discharge

    def __post_init__(self) -> None:
        if not self.times or any(b <= a for a, b in zip(self.times, self.times[1:])):
            raise ValueError(f"{self.id}: times must be present and increasing")
        if any(len(values) != len(self.times) for values in self.sensors.values()):
            raise ValueError(f"{self.id}: every sensor needs one reading per time")
        t = self.disruption_time
        if t is not None and not self.times[0] < t <= self.times[-1]:
            raise ValueError(f"{self.id}: the disruption must happen during the discharge")


def sample_times() -> tuple[float, ...]:
    return tuple(round(i * STEP, 6) for i in range(round(DURATION / STEP) + 1))


def make_discharge(
    id: str, seed: int | str, disruption_time: float | None = None, buildup: float = 0.35,
    noise: float = 0.02,
) -> Discharge:
    """Healthy readings plus noise. Before a disruption every sensor drifts for
    `buildup` seconds; from the disruption on, all readings collapse to about zero."""
    rng = random.Random(seed)
    times = sample_times()
    sensors = {}
    for name, (healthy, change) in SENSORS.items():
        values = []
        for t in times:
            level = healthy
            if disruption_time is not None:
                if t >= disruption_time:
                    level = 0.0
                else:
                    level += change * max(0.0, 1 - (disruption_time - t) / buildup)
            values.append(level + rng.gauss(0, noise))
        sensors[name] = tuple(values)
    return Discharge(id, times, sensors, disruption_time)


def make_experiment(normal: int, disruptive: int, seed: int) -> list[Discharge]:
    """A repeatable set of discharges. The same seed always gives the same set."""
    rng = random.Random(seed)
    shots = [make_discharge(f"normal-{i}", f"{seed}/normal/{i}") for i in range(normal)]
    for i in range(disruptive):
        shots.append(make_discharge(
            f"disruptive-{i}", f"{seed}/disruptive/{i}",
            disruption_time=round(rng.uniform(0.7, 1.3), 3), buildup=rng.uniform(0.25, 0.45),
        ))
    return shots


def lose_readings(
    shot: Discharge, sensors: list[str], chance: float = 1.0,
    start: float = 0.0, end: float = math.inf, seed: int = 0,
) -> Discharge:
    """Missing readings: each one in the time range is lost with this chance."""
    rng = random.Random(f"{seed}/{shot.id}")
    return _change(shot, sensors, start, end, lambda v: None if rng.random() < chance else v)


def shift_readings(
    shot: Discharge, sensors: list[str], amount: float, start: float = 0.0, end: float = math.inf,
) -> Discharge:
    """Incorrect readings: the sensor still reports, but is wrong by `amount`."""
    return _change(shot, sensors, start, end, lambda v: None if v is None else v + amount)


def _change(shot, sensors, start, end, fault) -> Discharge:
    changed = dict(shot.sensors)
    for name in sensors:
        changed[name] = tuple(
            fault(v) if start <= t <= end else v for t, v in zip(shot.times, shot.sensors[name])
        )
    return replace(shot, sensors=changed)
