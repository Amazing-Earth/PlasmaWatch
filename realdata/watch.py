"""Phase 9: notice by itself that a sensor is noisy or frozen.

A detector gives every sensor group a suspicion at every millisecond, from present and past
readings only. A group whose suspicion reaches the limit counts as lost for the rest of the
discharge. The plan is in docs/phase-9-plan.md.
"""

from __future__ import annotations

import numpy as np

from .faults import add_fault, rows_of
from .scale import LIMIT
from .scoring import lowest_limit, peak
from .signals import GROUPS

WINDOW = 5  # ms
NAMES = list(GROUPS)
ROWS = [rows_of([name]) for name in NAMES]


def jumps(scaled: np.ndarray) -> np.ndarray:
    """How much each reading breaks with the straight line through the two before it."""
    out = np.zeros(scaled.shape, "f4")
    out[:, 2:] = np.abs(scaled[:, 2:] - 2 * scaled[:, 1:-1] + scaled[:, :-2])
    return out


def roughness(scaled: np.ndarray) -> np.ndarray:
    """The median jump of the last few milliseconds. A single real jump does not count."""
    padded = np.pad(jumps(scaled), ((0, 0), (WINDOW - 1, 0)))
    return np.median(np.lib.stride_tricks.sliding_window_view(padded, WINDOW, axis=1), axis=2)


def unchanged(scaled: np.ndarray) -> np.ndarray:
    """Milliseconds since each reading last changed. Values that stand for no reading (0) or for
    one beyond the scale do not count: they stay the same with a working sensor as well."""
    same = np.zeros(scaled.shape, bool)
    same[:, 1:] = (scaled[:, 1:] == scaled[:, :-1]) & (scaled[:, 1:] != 0) & (np.abs(scaled[:, 1:]) < LIMIT)
    place = np.broadcast_to(np.arange(scaled.shape[1]), scaled.shape)
    return place - np.maximum.accumulate(np.where(same, 0, place), axis=1)


def by_group(values: np.ndarray) -> np.ndarray:
    return np.stack([values[rows].max(0) for rows in ROWS])


def flagged(suspicion: np.ndarray, limit: float) -> np.ndarray:
    """Which groups count as lost, at every millisecond. Once flagged, always flagged."""
    # In double precision: numpy would round the limit to the precision of the suspicion, and then a
    # suspicion just below the limit reaches it.
    return np.logical_or.accumulate(np.asarray(suspicion, float) >= limit, axis=1)


def lost_readings(flags: np.ndarray, signals: int) -> np.ndarray:
    lost = np.zeros((signals, flags.shape[1]), bool)
    for rows, flag in zip(ROWS, flags):
        lost[rows] = flag
    return lost


class Rules:
    """Compares each sensor with what is usual for it: 1 is the most that 99% of the training
    discharges reach."""

    def __init__(self, rough: np.ndarray, still: np.ndarray) -> None:
        self.rough, self.still = rough, still

    @classmethod
    def fit(cls, training_scaled) -> "Rules":
        rough = np.quantile([roughness(s).max(1) for s in training_scaled], 0.99, axis=0)
        still = np.quantile([unchanged(s).max(1) for s in training_scaled], 0.99, axis=0)
        return cls(np.maximum(rough, 1e-3), np.maximum(still, WINDOW))

    def suspicions(self, scaled_list) -> list[np.ndarray]:
        return [by_group(np.maximum(roughness(s) / self.rough[:, None], unchanged(s) / self.still[:, None]))
                for s in scaled_list]


class Watcher:
    """A small recurrent network that says for each group how likely it is to be broken."""

    HIDDEN = 64

    @staticmethod
    def _inputs(scaled):
        return np.concatenate([scaled, np.minimum(jumps(scaled), LIMIT),
                               np.minimum(unchanged(scaled), 20) / 20]).astype("f4")

    @staticmethod
    def spoil(scaled, random) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """A training example: readings, which groups are broken, and where that can be known."""
        broken = np.zeros((len(NAMES), scaled.shape[1]), "f4")
        known = np.ones(broken.shape, "f4")
        if random.random() < 0.3:
            return scaled, broken, known
        chosen = random.choice(len(NAMES), size=random.integers(1, 6), replace=False)
        start = 0 if random.random() < 0.5 else int(random.integers(scaled.shape[1]))
        kind = ("noisy", "frozen")[random.integers(2)]
        size = float(np.exp(random.uniform(np.log(0.2), np.log(2)))) if kind == "noisy" else None
        out, _ = add_fault(kind, scaled, [NAMES[k] for k in chosen], start, random, size)
        for k in chosen:
            broken[k, start:] = 1
            # Until a reading differs from the true one, nobody could tell.
            differs = np.logical_or.accumulate((out[ROWS[k]] != scaled[ROWS[k]]).any(0))
            known[k, start:] = differs[start:]
        return out, broken, known

    @classmethod
    def fit(cls, training_scaled, validation_scaled, seed, log=print) -> "Watcher":
        import torch

        from .networks import Reader, pad, train
        torch.manual_seed(seed)
        self = cls()
        self.network = Reader(3 * len(training_scaled[0]), cls.HIDDEN, len(NAMES))
        measure = torch.nn.functional.binary_cross_entropy_with_logits

        def loss(rows, random):
            examples = [cls.spoil(r, random) for r in rows]
            out = self.network(pad([cls._inputs(x) for x, _, _ in examples]))
            known = pad([k for _, _, k in examples])
            return measure(out, pad([b for _, b, _ in examples]), known, reduction="sum") / known.sum()

        def validation_loss():
            random = np.random.default_rng(12345)  # the same failures every round
            parts = [validation_scaled[k:k + 64] for k in range(0, len(validation_scaled), 64)]
            return float(np.mean([float(loss(p, random)) for p in parts]))

        train(self.network, [s.shape[1] for s in training_scaled],
              lambda chosen, random: loss([training_scaled[i] for i in chosen], random),
              validation_loss, rounds=30, patience=5, batch=32, rate=3e-3, seed=seed, log=log)
        return self

    def state(self):
        return dict(self.network.state_dict())

    @classmethod
    def restore(cls, state) -> "Watcher":
        from .networks import Reader
        self = cls()
        self.network = Reader(state["memory.weight_ih_l0"].shape[1], cls.HIDDEN, len(NAMES))
        self.network.load_state_dict(state)
        return self

    def suspicions(self, scaled_list) -> list[np.ndarray]:
        from .networks import run
        return run(self.network, [self._inputs(s) for s in scaled_list])


def choose_limit(suspicions, allowed: float) -> float:
    """The lowest limit that wrongly flags something in at most `allowed` of these discharges,
    which all have working sensors."""
    return lowest_limit([peak(s) for s in suspicions], allowed)
