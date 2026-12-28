import unittest

from plasmawatch.engine import Predictions, Rules, evaluate
from plasmawatch.predict import choose_threshold, simulated_ai, uses_future
from plasmawatch.simulate import (
    Discharge, lose_readings, make_discharge, make_experiment, shift_readings,
)


def outcome(shot, threshold=0.3):
    risks = tuple(simulated_ai(shot.times, shot.sensors))
    shots = [Predictions(shot.id, shot.times, risks, shot.disruption_time)]
    return evaluate(shots, Rules(threshold)).verdicts[shot.id].outcome


class Simulator(unittest.TestCase):
    def test_same_seed_same_experiment(self):
        self.assertEqual(make_experiment(3, 3, 7), make_experiment(3, 3, 7))
        self.assertNotEqual(make_experiment(3, 3, 7), make_experiment(3, 3, 8))

    def test_kinds_and_known_disruption_times(self):
        shots = make_experiment(4, 6, 1)
        times = [s.disruption_time for s in shots if s.disruption_time is not None]
        self.assertEqual((len(shots), len(times)), (10, 6))
        self.assertTrue(all(0.7 <= t <= 1.3 for t in times))

    def test_disruption_only_affects_readings_from_the_buildup_on(self):
        normal = make_discharge("a", 1)
        disruptive = make_discharge("a", 1, disruption_time=1.0, buildup=0.3)
        for name in normal.sensors:
            pairs = list(zip(normal.times, normal.sensors[name], disruptive.sensors[name]))
            self.assertTrue(all(a == b for t, a, b in pairs if t < 0.69))
            self.assertTrue(all(a != b for t, a, b in pairs if t > 0.71))

    def test_lost_readings(self):
        shot = make_discharge("a", 1)
        broken = lose_readings(shot, ["magnetic"], start=0.5, end=0.6)
        lost = [t for t, v in zip(broken.times, broken.sensors["magnetic"]) if v is None]
        self.assertEqual((lost[0], lost[-1], len(lost)), (0.5, 0.6, 11))
        self.assertEqual(broken.sensors["current"], shot.sensors["current"])
        some = lose_readings(shot, ["magnetic"], chance=0.3).sensors["magnetic"].count(None)
        self.assertTrue(20 < some < 75)

    def test_wrong_readings(self):
        shot = make_discharge("a", 1)
        broken = shift_readings(shot, ["current"], 0.25, start=1.0)
        for t, a, b in zip(shot.times, shot.sensors["current"], broken.sensors["current"]):
            self.assertAlmostEqual(b - a, 0.25 if t >= 1.0 else 0.0)

    def test_impossible_discharges_are_refused(self):
        for times, readings, disruption in [
            ((), (), None), ((0, 0), (1, 1), None), ((0, 1), (1,), None), ((0, 1), (1, 1), 5),
        ]:
            with self.assertRaises(ValueError):
                Discharge("bad", times, {"current": readings}, disruption)


class SimulatedAI(unittest.TestCase):
    def test_faults_have_the_expected_effect(self):
        normal = make_discharge("n", 1)
        disruptive = make_discharge("d", 2, disruption_time=1.0)
        everything = list(normal.sensors)
        self.assertEqual(outcome(normal), "correctly quiet")
        self.assertEqual(outcome(disruptive), "detected")
        self.assertEqual(outcome(lose_readings(disruptive, everything)), "no alarm")
        self.assertEqual(outcome(shift_readings(normal, ["magnetic"], 0.8)), "false alarm")

    def test_future_use_is_noticed(self):
        shot = make_discharge("d", 2, disruption_time=1.0)

        def looks_ahead(times, sensors):
            risks = simulated_ai(times, sensors)
            return [max(risks[i:i + 2]) for i in range(len(risks))]

        def counts_down_to_the_end(times, sensors):
            return [float(times[-1] - t < 0.3) for t in times]

        def notices_later_gaps(times, sensors):
            return [float(None in sensors["magnetic"][i:]) for i in range(len(times))]

        self.assertFalse(uses_future(simulated_ai, shot))
        self.assertTrue(uses_future(looks_ahead, shot))
        self.assertTrue(uses_future(counts_down_to_the_end, shot))
        self.assertTrue(uses_future(notices_later_gaps, lose_readings(shot, ["magnetic"], start=0.9)))

    def test_threshold_uses_normal_discharges_only(self):
        normal = make_experiment(5, 0, 1)
        mixed = normal + [make_discharge("d", 2, disruption_time=1.0)]
        self.assertEqual(choose_threshold(simulated_ai, normal),
                         choose_threshold(simulated_ai, mixed))
        with self.assertRaises(ValueError):
            choose_threshold(simulated_ai, mixed[-1:])


if __name__ == "__main__":
    unittest.main()
