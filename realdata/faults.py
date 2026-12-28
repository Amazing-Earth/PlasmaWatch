"""Phase 6: break sensors on purpose, in scaled readings.

Each fault returns the changed readings and a mask of the readings that are known to be
lost. Frozen, noisy and delayed sensors still give a value, so nothing marks them as wrong.
"""

from __future__ import annotations

import numpy as np

from .signals import GROUPS, INDEX

STRETCH = 5  # ms: an intermittent sensor loses whole stretches of this length
DELAY = 20  # ms
KINDS = ("dead", "frozen", "noisy", "intermittent", "delayed")


def rows_of(groups) -> list[int]:
    return [INDEX[name] for group in groups for name in GROUPS[group]]


def start_before(discharge, lead: float) -> int:
    """The first sample at most `lead` seconds before the disruption, and not before scoring starts."""
    return max(discharge.start,
               int(np.searchsorted(discharge.times, discharge.disruption_time - lead - 1e-9)))


def add_fault(kind: str, scaled: np.ndarray, groups, start: int, random: np.random.Generator,
              size: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Break the sensor `groups` from sample `start` to the end.

    `size` is the strength of the noise in standard deviations. If not given, it is 1 for a noisy
    sensor and 0 for a frozen one, which can be made to tremble with it.
    """
    out, lost = scaled.copy(), np.zeros(scaled.shape, bool)
    rows, length = rows_of(groups), scaled.shape[1] - start
    if length <= 0:
        return out, lost
    if kind == "dead":
        lost[rows, start:] = True
    elif kind == "intermittent":
        off = random.random(length // STRETCH + 1) < 0.5
        lost[rows, start:] = np.repeat(off, STRETCH)[:length]
    elif kind == "frozen":
        out[rows, start:] = scaled[rows, start][:, None]
        if size:
            out[rows, start:] += size * random.standard_normal((len(rows), length)).astype("f4")
    elif kind == "noisy":
        out[rows, start:] += (1 if size is None else size) * random.standard_normal(
            (len(rows), length)).astype("f4")
    elif kind == "delayed":
        source = np.maximum(np.arange(start, scaled.shape[1]) - DELAY, 0)
        out[rows, start:] = scaled[np.ix_(rows, source)]
    else:
        raise ValueError(f"unknown fault {kind!r}")
    out[lost] = 0.0  # the training average, until a recovery method fills it in
    return out, lost
