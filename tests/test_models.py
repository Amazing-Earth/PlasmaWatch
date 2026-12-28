"""Tests of the parts that need every package in requirements.txt, on small made-up readings."""

import json
import tempfile
import unittest
import warnings
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

missing = [name for name in ("numpy", "torch", "xgboost", "sklearn") if find_spec(name) is None]
if missing:
    raise unittest.SkipTest(f"needs {', '.join(missing)}, see requirements.txt")

import numpy as np
import torch

from realdata import bench, checks, experiment, faults, report, watch
from realdata.models import Recurrent, Trees, answers_for, inputs_for
from realdata.networks import Reader
from realdata.record import OtherData
from realdata.scale import Scale
from realdata.signals import SIGNALS
from tests.test_realdata import made_up, write_folder

CONFIG = {"name": "small", "data": "data", "shares": [0.5, 0.25, 0.25], "split_seed": 0,
          "model_seeds": [1], "allowed_false_alarms": 0.1, "allowed_wrong_flags": 0.05,
          "min_warning": 0.03, "max_warning": 0.1,
          "other_min_warnings": [0.01], "fault_lead": 0.1, "several_groups": [2], "resamples": 20}


def quiet(*_, **__):
    pass


class Models(unittest.TestCase):
    def setUp(self):
        self.shot = made_up(length=120, disruption=0.12, start=0)
        self.scale = Scale.fit([self.shot])
        self.x = self.scale.apply(self.shot.readings)

    def test_answers_start_exactly_100_ms_before_the_disruption(self):
        for end in (300, 390):
            answers = answers_for(made_up(length=end, disruption=end / 1000))
            self.assertEqual((answers[end - 101], answers[end - 100], answers[-1]), (0, 1, 1))
        self.assertEqual(answers_for(made_up(disruption=None)).sum(), 0)

    def test_nothing_looks_ahead(self):
        """Every number of readings from 1 to all of them, scoring from the first sample."""
        network, trees = Recurrent(), Trees()
        torch.manual_seed(0)
        network.network = Reader(len(SIGNALS) + 1, network.HIDDEN, 1)
        examples = mock.Mock(table=lambda scale, every: (inputs_for(self.x, 0, scale).T,
                                                         answers_for(self.shot) * (np.arange(120) > 60)))
        trees.fit(examples, examples, self.scale, 0, log=quiet)
        for name, risk in (
                ("inputs", lambda n: inputs_for(self.x[:, :n], 0, self.scale).sum(0)),
                ("network", lambda n: network.risks([self.x[:, :n]], [0], self.scale)[0]),
                ("trees", lambda n: trees.risks([self.x[:, :n]], [0], self.scale)[0])):
            with self.subTest(name):
                self.assertIsNone(checks.looks_ahead(risk, 120))


class Watching(unittest.TestCase):
    def test_the_small_ai_does_not_look_ahead(self):
        torch.manual_seed(0)
        found = watch.Watcher()
        found.network = Reader(3 * len(SIGNALS), found.HIDDEN, len(watch.NAMES))
        x = made_up(length=60).readings
        self.assertIsNone(checks.looks_ahead(lambda n: found.suspicions([x[:, :n]])[0].sum(0), 60))

    def test_delays_by_hand(self):
        """One discharge per line: what broke, when, when it was flagged, and what has to come out."""
        density, light = watch.NAMES.index("density"), watch.NAMES.index("D-alpha light")
        for name, starts, flag, expected in (
                ("found after 7 ms", 100, {density: 107}, ([7], 0)),
                ("never found", 100, {}, ([None], 0)),
                ("another group flagged", 100, {density: 107, light: 50}, ([7], 1)),
                ("flagged before it broke", 100, {density: 40}, ([], 1)),
                ("too little time left", 185, {density: 190}, ([], 0)),
                ("nothing broke", 200, {}, ([], 0)),
                ("nothing broke, but flagged", 200, {density: 40}, ([], 1))):
            with self.subTest(name):
                truth = np.zeros((len(SIGNALS), 200), "f4")
                scaled = truth.copy()
                scaled[faults.rows_of(["density"]), starts:] = 1
                flags = np.zeros((len(watch.NAMES), 200), bool)
                for group, begin in flag.items():
                    flags[group, begin:] = True
                self.assertEqual(experiment._delays([flags], [scaled], [truth], [["density"]], [starts]),
                                 expected)

    def test_unknown_detector_is_refused(self):
        with self.assertRaises(ValueError):
            bench.Bench.detector(None, "rule")

    def test_failures_of_the_test_are_those_of_phase_6(self):
        before = {json.dumps(c) for c in experiment.fault_cases(CONFIG)}
        for case in experiment.watch_cases(CONFIG):
            if case["part"] == "test":
                same = {k: v for k, v in case.items() if k not in ("part", "size")}
                self.assertIn(json.dumps(same), before)


class SmallExperiment(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_folder(self.root / "data", 40)
        for patch in (mock.patch.object(bench, "ROOT", self.root), mock.patch("builtins.print")):
            patch.start()
            self.addCleanup(patch.stop)
        warnings.simplefilter("ignore", FutureWarning)  # scikit-learn renames a setting

    def test_models_are_tied_to_their_data(self):
        first = bench.Bench(CONFIG)
        with self.assertRaisesRegex(OtherData, "no trained models"):
            first.run_id()
        first.train("logistic regression", "normal", 1)
        run = bench.Bench(CONFIG).run_id()
        self.assertEqual(run, first.run_id())
        first.train("logistic regression", "shuffled answers", 1)
        self.assertNotEqual(run, first.run_id())
        write_folder(self.root / "data", 40, leave_out=[3])
        with self.assertRaises(OtherData):
            bench.Bench(CONFIG)

    def test_main_results_use_the_first_seed_and_the_limits_that_were_asked_for(self):
        jobs = experiment.training_jobs(CONFIG)
        self.assertEqual({job[2] for job in jobs if len(job) == 3}, {1})
        small = bench.Bench(CONFIG)
        small.train("logistic regression", "normal", 1)
        small.score("logistic regression")  # needs the model with seed 1 and no other
        # The alarm goes off at the last sample, 1 ms before the disruption.
        last = [np.where(np.arange(len(d.times)) == len(d.times) - 1, 9.0, 0.0)
                for d in small.parts["test"]]
        self.assertEqual(small.score("clock", risks=last)["detection_rate"], 0)
        self.assertEqual(small.score("clock", risks=last, min_warning=0)["detection_rate"], 1)


class Dashboard(unittest.TestCase):
    def test_every_alarm_can_be_seen_crossing_its_level(self):
        """Risks with a peak of one single millisecond, some just under the alarm level."""
        level = 0.3
        shots = [made_up(str(i), disruption=0.3 if i < 8 else None) for i in range(12)]
        random = np.random.default_rng(0)
        risks = {}
        for d in shots:
            risks[d.id] = np.full(300, 0.1)
            risks[d.id][random.integers(50, 300)] = (level, np.nextafter(level, 0), 0.7)[int(d.id) % 3]
        fake = mock.Mock(parts={"test": shots}, scaled={"test": [d.id for d in shots]})
        fake.broken.return_value = ([d.id for d in shots], None, [60] * 12, [["density"]] * 12)
        fake.risks.side_effect = lambda model, ids, starts: [risks[i] for i in ids]
        fake.threshold.return_value = level
        with mock.patch.object(report, "SHOWN", (8, 4)):
            found = report.examples(fake)
        alarms = 0
        for e in found:
            for kind in ("clean", "broken"):
                for model, line in e["risk"][kind].items():
                    crossings = [e["from"] + i * e["step"] for i, v in enumerate(line) if v >= 1]
                    self.assertEqual(e["alarm"][kind][model], crossings[0] if crossings else None)
                    alarms += bool(crossings)
        self.assertEqual(alarms, 8 * 6)

    def test_results_of_different_runs_are_not_mixed(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(report, "ROOT", Path(folder)), \
                mock.patch.object(report, "run_id", return_value="new"):
            root = Path(folder)
            (root / "results" / "small").mkdir(parents=True)
            (root / "config.json").write_text(json.dumps(CONFIG))
            (root / "results" / "small" / "phase5.json").write_text(json.dumps({"run": "old"}))
            with self.assertRaisesRegex(report.OtherRun, "phase5"):
                report.build(root / "config.json")


if __name__ == "__main__":
    unittest.main()
