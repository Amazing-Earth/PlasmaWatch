"""Phase 7: fill in readings that are known to be lost.

Every method uses only the present and the past, and is fitted on training discharges.
"""

from __future__ import annotations

import numpy as np

METHODS = ("zeros", "averages", "last value", "linear", "network")


def zeros(scaled, lost, scale):
    return np.where(lost, scale.zero()[:, None], scaled).astype("f4")


def averages(scaled, lost):
    return np.where(lost, 0, scaled).astype("f4")


def last_value(scaled, lost):
    """The last good reading. With none so far, the training average."""
    places = np.where(lost, -1, np.arange(scaled.shape[1]))
    places = np.maximum.accumulate(places, axis=1)
    held = np.take_along_axis(scaled, np.maximum(places, 0), axis=1)
    return np.where(lost, np.where(places < 0, 0, held), scaled).astype("f4")


class LinearEstimate:
    """The best straight-line guess from the working signals at the same moment."""

    def __init__(self, together: np.ndarray) -> None:
        self.together = together

    @classmethod
    def fit(cls, training_scaled) -> "LinearEstimate":
        rows = np.concatenate(training_scaled, axis=1).astype(float)
        return cls(rows @ rows.T / rows.shape[1] + 1e-3 * np.eye(len(rows)))

    def __call__(self, scaled, lost):
        out = np.where(lost, 0, scaled).astype("f4")
        patterns, which = np.unique(lost, axis=1, return_inverse=True)
        which = which.reshape(-1)
        for p in range(patterns.shape[1]):
            gone = patterns[:, p]
            if not gone.any():
                continue
            weights = np.linalg.solve(self.together[np.ix_(~gone, ~gone)],
                                      self.together[np.ix_(~gone, gone)])
            here = np.flatnonzero(which == p)
            out[np.ix_(gone, here)] = weights.T @ scaled[np.ix_(~gone, here)]
        return out


class NetworkEstimate:
    """A small neural network trained to fill in sensor groups that were hidden from it."""

    HIDDEN = 96

    @staticmethod
    def _inputs(scaled, lost):
        return np.concatenate([np.where(lost, 0, scaled), lost]).astype("f4")

    @classmethod
    def fit(cls, training_scaled, validation_scaled, seed, log=print) -> "NetworkEstimate":
        import torch

        from .networks import Reader, pad, train
        torch.manual_seed(seed)
        self = cls()
        signals = len(training_scaled[0])
        self.network = Reader(2 * signals, cls.HIDDEN, signals)

        def loss(rows, random):
            hidden = [hide_groups(r, random) for r in rows]
            out = self.network(pad([cls._inputs(r, h) for r, h in zip(rows, hidden)]))
            mask = pad([h.astype("f4") for h in hidden])
            return (((out - pad(rows)) ** 2) * mask).sum() / mask.sum()

        def validation_loss():
            random = np.random.default_rng(12345)  # the same hidden groups every round
            parts = [validation_scaled[k:k + 64] for k in range(0, len(validation_scaled), 64)]
            return float(np.mean([float(loss(p, random)) for p in parts]))

        train(self.network, [s.shape[1] for s in training_scaled],
              lambda chosen, random: loss([training_scaled[i] for i in chosen], random),
              validation_loss, rounds=30, patience=5, batch=32, rate=3e-3, seed=seed, log=log)
        return self

    def state(self):
        return dict(self.network.state_dict())

    @classmethod
    def restore(cls, state) -> "NetworkEstimate":
        from .networks import Reader
        self = cls()
        signals = state["answer.bias"].shape[0]
        self.network = Reader(2 * signals, cls.HIDDEN, signals)
        self.network.load_state_dict(state)
        return self

    def fill(self, scaled_list, lost_list):
        from .networks import run
        guesses = run(self.network, [self._inputs(s, l) for s, l in zip(scaled_list, lost_list)])
        return [np.where(l, g, s).astype("f4") for s, l, g in zip(scaled_list, lost_list, guesses)]


def hide_groups(scaled, random) -> np.ndarray:
    """One to five random sensor groups lost, from the start or from a random moment."""
    from .faults import rows_of
    from .signals import GROUPS
    names = list(GROUPS)
    chosen = random.choice(len(names), size=random.integers(1, 6), replace=False)
    start = 0 if random.random() < 0.5 else int(random.integers(scaled.shape[1]))
    lost = np.zeros(scaled.shape, bool)
    lost[rows_of([names[i] for i in chosen]), start:] = True
    return lost
