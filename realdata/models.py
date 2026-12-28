"""Phase 5: the predictors. Each turns scaled readings into one risk per millisecond.

They are trained to say whether a disruption comes within HORIZON seconds.
"""

from __future__ import annotations

import numpy as np
import torch
import xgboost
from sklearn.linear_model import LogisticRegression

from .networks import Reader, pad, run, train

HORIZON = 0.100
AI_MODELS = ("logistic regression", "boosted trees", "recurrent network")
SIMPLE_ALARMS = ("always on", "clock", "random", "current gap")


def inputs_for(scaled: np.ndarray, start: int, scale) -> np.ndarray:
    """Readings, their change over 10 and 50 ms, the current gap and the time so far."""
    def change(ms):
        earlier = np.maximum(np.arange(scaled.shape[1]) - ms, 0)
        return scaled - scaled[:, earlier]
    clock = (np.arange(scaled.shape[1]) - start) / 200.0
    return np.concatenate([scaled, change(10), change(50),
                           scale.current_gap(scaled)[None], clock[None]]).astype("f4")


def answers_for(discharge) -> np.ndarray:
    """1 from HORIZON seconds before a disruption, otherwise 0."""
    if discharge.disruption_time is None:
        return np.zeros(len(discharge.times), "f4")
    return (discharge.times >= discharge.disruption_time - HORIZON - 1e-9).astype("f4")


class Examples:
    """Scaled readings with the starts of scoring and the answers, ready for training."""

    def __init__(self, scaled, starts, answers) -> None:
        self.scaled, self.starts, self.answers = scaled, starts, answers

    def table(self, scale, every: int):
        x = [inputs_for(s, a, scale)[:, a::every] for s, a in zip(self.scaled, self.starts)]
        y = [t[a::every] for t, a in zip(self.answers, self.starts)]
        return np.concatenate(x, axis=1).T, np.concatenate(y)


class Logistic:
    def fit(self, training, validation, scale, seed, log=print):
        x, y = training.table(scale, every=4)
        vx, vy = validation.table(scale, every=4)
        def loss(model):
            p = np.clip(model.predict_proba(vx)[:, 1], 1e-6, 1 - 1e-6)
            return -np.mean(vy * np.log(p) + (1 - vy) * np.log(1 - p))
        tried = [LogisticRegression(C=c, max_iter=400).fit(x, y) for c in (0.0001, 0.001, 0.01)]
        best = min(tried, key=loss)
        log("strength", best.C, "validation loss", round(loss(best), 4), flush=True)
        self.weights, self.offset = best.coef_[0].astype("f4"), float(best.intercept_[0])
        return self

    def state(self):
        return {"weights": torch.from_numpy(self.weights), "offset": self.offset}

    def restore(self, state):
        self.weights, self.offset = state["weights"].numpy(), state["offset"]
        return self

    def risks(self, scaled, starts, scale):
        return [1 / (1 + np.exp(-(self.weights @ inputs_for(s, a, scale) + self.offset)))
                for s, a in zip(scaled, starts)]


class Trees:
    def fit(self, training, validation, scale, seed, log=print):
        x, y = training.table(scale, every=4)
        vx, vy = validation.table(scale, every=4)
        model = xgboost.train(
            {"objective": "binary:logistic", "eval_metric": "logloss", "eta": 0.05,
             "max_depth": 5, "min_child_weight": 20, "subsample": 0.7, "colsample_bytree": 0.5,
             "seed": seed, "nthread": 2},
            xgboost.QuantileDMatrix(x, y), num_boost_round=1500,
            evals=[(xgboost.DMatrix(vx, vy), "validation")], early_stopping_rounds=50,
            verbose_eval=False)
        self.model = model[:model.best_iteration + 1]
        log("trees", model.best_iteration + 1, "validation loss", round(model.best_score, 4), flush=True)
        return self

    def state(self):
        return {"trees": self.model.save_raw("ubj").hex()}

    def restore(self, state):
        self.model = xgboost.Booster({"nthread": 1})
        self.model.load_model(bytearray.fromhex(state["trees"]))
        return self

    def risks(self, scaled, starts, scale):
        tables = [inputs_for(s, a, scale) for s, a in zip(scaled, starts)]
        risks = self.model.inplace_predict(np.concatenate(tables, axis=1).T)
        return np.split(risks, np.cumsum([t.shape[1] for t in tables])[:-1])


class Recurrent:
    HIDDEN = 64

    def _inputs(self, scaled, scale):
        return [np.concatenate([s, scale.current_gap(s)[None]]) for s in scaled]

    def fit(self, training, validation, scale, seed, log=print):
        torch.manual_seed(seed)
        x, vx = self._inputs(training.scaled, scale), self._inputs(validation.scaled, scale)
        self.network = Reader(len(x[0]), self.HIDDEN, 1)
        measure = torch.nn.functional.binary_cross_entropy_with_logits

        def loss(rows, examples, chosen):
            out = self.network(pad([rows[i] for i in chosen]))[..., 0]
            target, counts = torch.zeros_like(out), torch.zeros_like(out)
            for k, i in enumerate(chosen):
                n = len(examples.answers[i])
                target[k, :n] = torch.from_numpy(examples.answers[i])
                counts[k, examples.starts[i]:n] = 1
            return measure(out, target, counts, reduction="sum"), counts.sum()

        def make_batch(chosen, random):
            total, n = loss(x, training, chosen)
            return total / n

        order = np.argsort([r.shape[1] for r in vx])

        def validation_loss():
            parts = [loss(vx, validation, order[k:k + 64]) for k in range(0, len(order), 64)]
            return float(sum(p[0] for p in parts) / sum(p[1] for p in parts))

        train(self.network, [r.shape[1] for r in x], make_batch, validation_loss, rounds=40, patience=6,
              batch=32, rate=3e-3, seed=seed, log=log)
        return self

    def state(self):
        return dict(self.network.state_dict())

    def restore(self, state):
        self.network = Reader(state["memory.weight_ih_l0"].shape[1], self.HIDDEN, 1)
        self.network.load_state_dict(state)
        return self

    def risks(self, scaled, starts, scale):
        return [1 / (1 + np.exp(-out[0].astype(float)))
                for out in run(self.network, self._inputs(scaled, scale))]


KINDS = {"logistic regression": Logistic, "boosted trees": Trees, "recurrent network": Recurrent}


def simple_risks(name: str, scaled, starts, scale, seed: int = 0):
    """Alarms with no AI in them. Any AI worth using has to beat these."""
    if name == "always on":
        return [np.ones(s.shape[1]) for s in scaled]
    if name == "clock":
        return [(np.arange(s.shape[1]) - a) / 1000 for s, a in zip(scaled, starts)]
    if name == "random":
        random = np.random.default_rng(seed)
        return [random.random(s.shape[1]) for s in scaled]
    if name == "current gap":
        return [scale.current_gap(s) for s in scaled]
    raise ValueError(f"unknown alarm {name!r}")
