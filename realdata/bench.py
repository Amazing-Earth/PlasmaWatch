"""Everything an experiment needs: discharges, scale, trained predictors and thresholds."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from . import record, repair, watch
from .discharges import load
from .faults import add_fault, start_before
from .models import HORIZON, KINDS, Examples, answers_for, simple_risks
from .repair import LinearEstimate, NetworkEstimate, hide_groups
from .scale import Scale
from .scoring import choose_threshold, predictions, score

ROOT = Path(__file__).resolve().parent.parent
VARIANTS = ("normal", "with faults", "shuffled answers")


class Bench:
    def __init__(self, config: dict) -> None:
        torch.set_num_threads(1)
        self.config = config
        self.models_folder = ROOT / "models" / config["name"]
        self.parts, self.left_out = load(ROOT / config["data"], config["shares"], config["split_seed"])
        self.scale = Scale.fit(self.parts["train"])
        self.scaled = {part: [self.scale.apply(d.readings) for d in shots]
                       for part, shots in self.parts.items()}
        self.starts = {part: [d.start for d in shots] for part, shots in self.parts.items()}
        self.data = record.describe(config, self.parts, self.scale, HORIZON)
        record.check(self.models_folder, self.data)
        self.seed = config["model_seeds"][0]  # of the models all main results come from
        self._kept: dict = {}

    @classmethod
    def open(cls, config_path) -> "Bench":
        return cls(json.loads(Path(config_path).read_text()))

    # --- training -----------------------------------------------------------------

    def _examples(self, part: str, variant: str, seed: int) -> Examples:
        scaled, starts = list(self.scaled[part]), list(self.starts[part])
        answers = [answers_for(d) for d in self.parts[part]]
        random = np.random.default_rng([seed, len(part)])
        if variant == "with faults":
            broken = [repair.averages(s, hide_groups(s, random)) for s in scaled]
            return Examples(scaled + broken, starts * 2, answers * 2)
        if variant == "shuffled answers":
            # Each discharge gets the answers of another one, moved to a random moment.
            others = random.permutation(len(answers))
            answers = [np.roll(np.resize(answers[o], len(a)), random.integers(len(a)))
                       for a, o in zip(answers, others)]
        return Examples(scaled, starts, answers)

    def _path(self, *name) -> Path:
        return self.models_folder / ("--".join(str(n) for n in name).replace(" ", "-") + ".pt")

    def train(self, model: str, variant: str, seed: int) -> None:
        fitted = KINDS[model]().fit(self._examples("train", variant, seed),
                                    self._examples("validation", variant, seed), self.scale, seed)
        self._save(fitted, model, variant, seed)

    def train_network_estimate(self) -> None:
        self._save(NetworkEstimate.fit(self.scaled["train"], self.scaled["validation"], 0),
                   "network-estimate")

    def train_watcher(self) -> None:
        self._save(watch.Watcher.fit(self.scaled["train"], self.scaled["validation"], 0), "watcher")

    def _save(self, fitted, *name) -> None:
        self.models_folder.mkdir(parents=True, exist_ok=True)
        record.save(self.models_folder, self.data)
        torch.save(fitted.state(), self._path(*name))

    def run_id(self) -> str:
        return record.run_id(self.models_folder, self.config)

    # --- predicting ---------------------------------------------------------------

    def model(self, model: str, variant: str, seed: int):
        key = (model, variant, seed)
        if key not in self._kept:
            state = torch.load(self._path(*key), weights_only=True)
            self._kept[key] = KINDS[model]().restore(state)
        return self._kept[key]

    def risks(self, name: str, scaled, starts, variant="normal", seed=None):
        seed = self.seed if seed is None else seed
        if name in KINDS:
            return self.model(name, variant, seed).risks(scaled, starts, self.scale)
        return simple_risks(name, scaled, starts, self.scale, seed)

    def threshold(self, name: str, variant="normal", seed=None) -> float:
        """Chosen on validation discharges with every sensor working."""
        seed = self.seed if seed is None else seed
        key = ("threshold", name, variant, seed)
        if key not in self._kept:
            risks = self.risks(name, self.scaled["validation"], self.starts["validation"],
                               variant, seed)
            self._kept[key] = 0.5 if name == "always on" else choose_threshold(
                self.parts["validation"], risks, self.config["allowed_false_alarms"])
        return self._kept[key]

    def score(self, name: str, scaled=None, variant="normal", seed=None, min_warning=None,
              max_warning=None, risks=None, part="test") -> dict:
        """Score on the test discharges, unless another part is asked for."""
        if risks is None:
            risks = self.risks(name, self.scaled[part] if scaled is None else scaled,
                               self.starts[part], variant, seed)
        return score(predictions(self.parts[part], risks), self.threshold(name, variant, seed),
                     self.config["min_warning"] if min_warning is None else min_warning,
                     self.config["max_warning"] if max_warning is None else max_warning)

    # --- faults and repairs ---------------------------------------------------------

    def broken(self, kind: str, groups, just_before: bool, seed: int, size=None, part="test"):
        """The test discharges with a fault. `groups` is a list of sensor groups, or a number:
        then each discharge gets that many at random. Returns readings, lost masks and starts."""
        from .signals import GROUPS
        names, out, masks, begins, chosen = list(GROUPS), [], [], [], []
        for i, (d, s) in enumerate(zip(self.parts[part], self.scaled[part])):
            random = np.random.default_rng([seed, i])
            mine = groups if not isinstance(groups, int) else [
                names[k] for k in random.choice(len(names), groups, replace=False)]
            begin = d.start
            if just_before and d.disruption_time is not None:
                begin = start_before(d, self.config["fault_lead"])
            elif just_before:
                # A random moment, so that the fault does not give the answer away.
                begin = int(random.integers(d.start, len(d.times)))
            x, lost = add_fault(kind, s, mine, begin, random, size)
            out.append(x), masks.append(lost), begins.append(begin), chosen.append(list(mine))
        return out, masks, begins, chosen

    def detector(self, name: str):
        """A detector of broken sensors and its limit, chosen on validation discharges."""
        if name not in ("rules", "small AI"):
            raise ValueError(f"unknown detector {name!r}")
        key = ("detector", name)
        if key not in self._kept:
            if name == "rules":
                found = watch.Rules.fit(self.scaled["train"])
            else:
                found = watch.Watcher.restore(torch.load(self._path("watcher"), weights_only=True))
            self._kept[key] = found, watch.choose_limit(
                found.suspicions(self.scaled["validation"]), self.config["allowed_wrong_flags"])
        return self._kept[key]

    def watched(self, name: str, scaled):
        """Find broken sensors and fill in their readings. Returns the readings and the flags."""
        detector, limit = self.detector(name)
        flags = [watch.flagged(s, limit) for s in detector.suspicions(scaled)]
        lost = [watch.lost_readings(f, len(s)) for f, s in zip(flags, scaled)]
        return self.repaired("network", scaled, lost), flags

    def repaired(self, method: str, scaled, lost):
        if method == "zeros":
            return [repair.zeros(s, l, self.scale) for s, l in zip(scaled, lost)]
        if method == "averages":
            return [repair.averages(s, l) for s, l in zip(scaled, lost)]
        if method == "last value":
            return [repair.last_value(s, l) for s, l in zip(scaled, lost)]
        if method == "linear":
            if "linear" not in self._kept:
                self._kept["linear"] = LinearEstimate.fit(
                    [s[:, a:] for s, a in zip(self.scaled["train"], self.starts["train"])])
            return [self._kept["linear"](s, l) for s, l in zip(scaled, lost)]
        if method == "network":
            if "network" not in self._kept:
                self._kept["network"] = NetworkEstimate.restore(
                    torch.load(self._path("network-estimate"), weights_only=True))
            return self._kept["network"].fill(scaled, lost)
        raise ValueError(f"unknown recovery method {method!r}")
