"""Load the prepared discharges and divide them by experiment day."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .labels import DISRUPTIVE, NORMAL, UNCLEAR
from .signals import INDEX, PLAN

PARTS = ("train", "validation", "test")
DOWNLOAD_FAILED = "download failed"
PLANNED_START = 2e5  # amperes: scoring starts when the planned current passes this


@dataclass(frozen=True)
class Discharge:
    id: str
    day: str  # empty if not on record
    times: np.ndarray  # one per millisecond, up to the disruption or the end of the plasma
    readings: np.ndarray  # (signals, times); NaN = no reading
    start: int  # scoring starts here; earlier readings are only history
    disruption_time: float | None  # None: a normal discharge


def split_days(days, shares, seed: int) -> dict[str, str]:
    """Each experiment day goes to exactly one part."""
    days = sorted(set(days))
    order = np.random.default_rng(seed).permutation(len(days))
    ends = np.round(np.cumsum(shares) * len(days)).astype(int)
    return {days[d]: PARTS[int(np.searchsorted(ends, place, side="right"))]
            for place, d in enumerate(order)}


def load(folder: Path, shares, seed: int) -> tuple[dict[str, list[Discharge]], dict[str, int]]:
    """Returns the discharges of each part, and how many were left out and why."""
    left_out: dict[str, int] = {}
    kept = []
    with open(folder / "labels.csv", newline="") as file:
        # In a fixed order, because the made-up failures and the training depend on it.
        rows = sorted(csv.DictReader(file), key=lambda row: int(row["discharge"]))
    for row in rows:
        reason = None if row["kind"] in (DISRUPTIVE, NORMAL) else row["kind"]
        if reason == UNCLEAR and row.get("why"):
            reason += f" ({row['why']})"
        path = folder / "readings" / f"{row['discharge']}.npz"
        if reason is None and not path.exists():
            reason = DOWNLOAD_FAILED
        if reason is None:
            with np.load(path) as saved:
                # The times are whole milliseconds. Files with rounded times get the exact ones back,
                # because an alarm exactly 30 ms ahead has to count.
                times, readings = np.round(saved["t"].astype(float) * 1000) / 1000, saved["x"]
            disruptive = row["kind"] == DISRUPTIVE
            end = float(row["disruption"] if disruptive else row["end"])
            before = times < end - 1e-6
            times, readings = times[before], readings[:, before]
            running = np.flatnonzero(np.abs(readings[INDEX[PLAN]]) > PLANNED_START)
            if len(running) == 0:
                reason = "no planned current on record"
            else:
                kept.append(Discharge(row["discharge"], row["day"], times, readings,
                                      int(running[0]), end if disruptive else None))
        if reason:
            left_out[reason] = left_out.get(reason, 0) + 1
    # Discharges with no known date could share a day with any part, so they only train.
    part_of = split_days([d.day for d in kept if d.day], shares, seed) | {"": "train"}
    parts = {part: [d for d in kept if part_of[d.day] == part] for part in PARTS}
    return parts, left_out
