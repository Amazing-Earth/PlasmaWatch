import math
import random
import unittest

from plasmawatch.engine import AlarmMonitor, Predictions, Rules, evaluate, find_alarm, judge
from plasmawatch.lab import CASES, examine
from plasmawatch.mistakes import MISTAKES


class CriticalTest(unittest.TestCase):
    def test_later_predictions_never_change_an_earlier_decision(self):
        rng = random.Random(0)
        times = [i / 100 for i in range(40)]

        def risks(n):
            return [rng.choice([None, rng.random()]) for _ in range(n)]

        alarms_seen = 0
        for _ in range(300):
            original = risks(40)
            for cut in range(1, 40):
                decided = find_alarm(times[:cut], original[:cut], 0.9)
                after = find_alarm(times, original[:cut] + risks(40 - cut), 0.9)
                if decided is not None:
                    alarms_seen += 1
                    self.assertEqual(after, decided)
                else:
                    self.assertTrue(after is None or after >= times[cut])
        self.assertGreater(alarms_seen, 1000)


class Engine(unittest.TestCase):
    def test_one_discharge_does_not_affect_another(self):
        shots = [c.predictions for c in CASES]
        together = evaluate(shots, Rules()).verdicts
        for shot in shots:
            self.assertEqual(evaluate([shot], Rules()).verdicts[shot.id], together[shot.id])

    def test_limits_do_not_depend_on_rounding(self):
        for ms in range(600, 1500):
            t = ms / 1000
            self.assertEqual(judge((ms - 50) / 1000, t, Rules()).outcome, "detected")
            self.assertEqual(judge((ms - 500) / 1000, t, Rules()).outcome, "detected")
            self.assertEqual(judge((ms - 49) / 1000, t, Rules()).outcome, "too late")
            self.assertEqual(judge((ms - 501) / 1000, t, Rules()).outcome, "too early")

    def test_alarm_at_the_disruption_is_late_even_with_no_minimum(self):
        self.assertEqual(judge(1.0, 1.0, Rules(min_warning=0)).outcome, "too late")

    def test_nan_counts_as_missing(self):
        self.assertIsNone(find_alarm([0, 1], [math.nan, None], 0.5))

    def test_missed_total(self):
        self.assertEqual(evaluate([c.predictions for c in CASES], Rules()).missed, 10)

    def test_bad_input_is_refused(self):
        monitor = AlarmMonitor(0.5)
        monitor.receive(1.0, 0.1)
        for time in (0.5, 1.0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                monitor.receive(time, 0.9)
        shot = Predictions("a", (0.0,), (0.1,))
        for bad in (
            lambda: evaluate([shot, shot], Rules()),
            lambda: find_alarm([0, 1], [0.1], 0.5),
            lambda: judge(0.5, math.nan, Rules()),
            lambda: Rules(threshold=math.nan),
            lambda: Rules(min_warning=0.6),
        ):
            with self.assertRaises(ValueError):
                bad()


class Laboratory(unittest.TestCase):
    def test_correct_engine_passes(self):
        self.assertEqual([m for found in examine(evaluate).values() for m in found], [])

    def test_every_planted_mistake_is_caught(self):
        for name, method in MISTAKES.items():
            with self.subTest(name):
                self.assertTrue(any(examine(method).values()))

    def test_mistakes_are_caught_for_the_right_reason(self):
        for name, check in {
            "Uses the last alarm, not the first": "future",
            "Uses the moment of highest risk": "future",
            "Smooths risks using later values": "future",
            "Scales risks by the peak of the whole discharge": "future",
            "Picks the threshold that scores best on the test": "future",
            "Only looks close to the known disruption": "answer not used",
            "Reports 0% false alarms with no normal discharges": "totals",
        }.items():
            with self.subTest(name):
                found = examine(MISTAKES[name])[check]
                self.assertTrue(found)
                self.assertFalse(any("stopped with" in m for m in found), found)


if __name__ == "__main__":
    unittest.main()
