"""Put all signals on one scale: 0 is the training average, 1 is one standard deviation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .signals import INDEX

LIMIT = 8.0  # readings further out than this are cut back to it


@dataclass(frozen=True)
class Scale:
    mean: np.ndarray
    spread: np.ndarray

    @classmethod
    def fit(cls, training) -> "Scale":
        rows = np.concatenate([d.readings[:, d.start:] for d in training], axis=1).astype(float)
        # A few wild readings would otherwise decide the whole scale.
        low, high = np.nanquantile(rows, (0.005, 0.995), axis=1)
        rows = np.clip(rows, low[:, None], high[:, None])
        return cls(np.nanmean(rows, 1), np.nanstd(rows, 1))

    def apply(self, readings: np.ndarray) -> np.ndarray:
        """A signal that was never recorded gets its training average, which is 0."""
        scaled = (readings - self.mean[:, None]) / self.spread[:, None]
        return np.clip(np.nan_to_num(scaled, nan=0.0), -LIMIT, LIMIT).astype("f4")

    def zero(self) -> np.ndarray:
        """Where a reading of plain 0 lands on this scale."""
        return np.clip(-self.mean / self.spread, -LIMIT, LIMIT).astype("f4")

    def current_gap(self, scaled: np.ndarray) -> np.ndarray:
        """Planned minus measured current, in standard deviations of the measured current."""
        ip, plan = INDEX["ip"], INDEX["ip_ref"]
        planned = scaled[plan] * self.spread[plan] + self.mean[plan]
        measured = scaled[ip] * self.spread[ip] + self.mean[ip]
        return ((np.abs(planned) - np.abs(measured)) / self.spread[ip]).astype("f4")
