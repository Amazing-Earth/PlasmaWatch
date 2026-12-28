"""Whether and when a real discharge disrupted, from its measured plasma current.

The rule was fixed on training discharges before any predictor existed. It was then checked
against the operators' notes and the MAST database, which it never uses.
"""

from __future__ import annotations

import numpy as np

DISRUPTIVE = "disruptive"
NORMAL = "normal"
UNCLEAR = "unclear"
TOO_SMALL = "too small or short"

FAST = 0.005  # seconds from 70% to 20% of the peak current
SLOW = 0.015
NORMAL_DROP = 0.25  # share of the peak lost within 2 ms
BEFORE = 0.010  # seconds before the fall that show the level it starts from


def label(times: np.ndarray, current: np.ndarray) -> dict:
    """`times` in seconds at 0.25 ms steps, `current` in amperes. NaN = no reading.

    A missing reading is never taken for a current of zero: the whole fall has to be on record.
    """
    current = np.where(np.isfinite(current), current, np.nan)
    recorded = np.flatnonzero(~np.isnan(current))
    if len(recorded) == 0:
        return {"kind": UNCLEAR, "why": "no plasma current on record"}
    # Missing readings at the end mean that the record stops there.
    kept = slice(recorded[0], recorded[-1] + 1)
    times, current = times[kept], current[kept]
    if abs(np.nanmin(current)) > np.nanmax(current):
        current = -current
    # Averaging over 1 ms looks 0.5 ms ahead. It is used for the answer, never for a prediction.
    # A missing reading makes every average that needs it missing as well.
    smooth = np.convolve(current, np.ones(4) / 4, "same")
    if np.isnan(smooth).all():
        return {"kind": UNCLEAR, "why": "too many readings of the current are missing"}
    peak = np.nanmax(smooth)
    if peak < 2e5 or (smooth > 0.5 * peak).sum() * np.median(np.diff(times)) < 0.05:
        return {"kind": TOO_SMALL}
    at70 = np.where(smooth > 0.7 * peak)[0][-1]
    at20 = np.where(smooth > 0.2 * peak)[0][-1]
    if at20 >= len(smooth) - 2:
        return {"kind": UNCLEAR, "why": "the record stops before the current ends"}
    before = np.searchsorted(times, times[at70] - BEFORE)
    if np.isnan(smooth[before:at20 + 2]).any():
        return {"kind": UNCLEAR, "why": "readings are missing around the end of the current"}
    fall = times[at20] - times[at70]
    worst_drop = np.nanmax((smooth[:-8] - smooth[8:]) / peak)
    found = {"end": float(times[at20]), "fall_ms": float(fall * 1000)}
    if fall <= FAST:
        shortly_before = np.searchsorted(times, times[at70] - 0.005)
        level = np.median(smooth[before:shortly_before]) if shortly_before > before else smooth[at70]
        begins = np.where(smooth[:at20 + 1] >= 0.9 * level)[0][-1]
        return {"kind": DISRUPTIVE, "disruption": float(times[begins]), **found}
    if fall >= SLOW and worst_drop <= NORMAL_DROP:
        return {"kind": NORMAL, **found}
    return {"kind": UNCLEAR, "why": "ends partly fast, partly slowly", **found}
