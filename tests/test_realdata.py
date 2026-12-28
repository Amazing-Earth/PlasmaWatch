"""Tests of the real-data parts that need NumPy only, on small made-up readings. Nothing is
downloaded. `test_models.py` has the parts that need the other packages."""

import csv
import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

if find_spec("numpy") is None:
    raise unittest.SkipTest("needs NumPy, see requirements.txt")

import numpy as np

from plasmawatch.engine import DETECTED, Rules, evaluate
from realdata import checks, faults, record, repair, scoring, watch
from realdata.discharges import PARTS, Discharge, load, split_days
from realdata.labels import DISRUPTIVE, NORMAL, UNCLEAR, label
from realdata.scale import Scale
from realdata.signals import GROUPS, INDEX, SIGNALS, _per_ms


def made_up(id="1", day="2010-01-01", length=300, disruption=0.3, seed=0, start=50):
    readings = np.random.default_rng(seed).normal(2, 3, (len(SIGNALS), length)).astype("f4")
    return Discharge(id, day, np.arange(length) / 1000, readings, start, disruption)


def current(fall_ms):
    """600 kA that starts to fall at 300 ms and is gone `fall_ms` later."""
    times = np.arange(0, 0.6, 0.00025)
    return times, np.interp(times, [0, 0.05, 0.3, 0.3 + fall_ms / 1000], [0, 6e5, 6e5, 0])


class Labels(unittest.TestCase):
    def test_fast_fall_is_a_disruption_at_its_start(self):
        found = label(*current(3))
        self.assertEqual(found["kind"], DISRUPTIVE)
        self.assertAlmostEqual(found["disruption"], 0.300, delta=0.001)

    def test_slow_fall_is_normal(self):
        self.assertEqual(label(*current(150))["kind"], NORMAL)

    def test_a_missing_reading_is_not_a_current_of_zero(self):
        # All of these stop or have a gap at the moment the current starts to fall (sample 1200).
        for name, fall, missing, kind in (
                ("rest missing", 150, slice(1201, None), UNCLEAR),
                ("gap over the fall", 150, slice(1100, 1500), UNCLEAR),
                ("gap over a fast fall", 3, slice(1160, 1240), UNCLEAR),
                ("gap in the run-up to the fall", 3, slice(1175, 1185), UNCLEAR),
                ("nothing recorded", 3, slice(0, None), UNCLEAR),
                ("fast fall, then missing", 3, slice(1230, None), DISRUPTIVE),
                ("gap long before", 3, slice(500, 600), DISRUPTIVE),
                ("missing at the start", 150, slice(0, 100), NORMAL)):
            with self.subTest(name):
                times, amperes = current(fall)
                amperes[missing] = np.nan
                found = label(times, amperes)
                self.assertEqual(found["kind"], kind)
                if kind == DISRUPTIVE:
                    self.assertAlmostEqual(found["disruption"], 0.300, delta=0.001)

    def test_a_record_that_stops_gives_the_same_answer_as_missing_readings(self):
        times, amperes = current(150)
        short = label(times[:1201], amperes[:1201])
        amperes[1201:] = np.nan
        self.assertEqual(label(times, amperes), short)


class Preparing(unittest.TestCase):
    def test_a_millisecond_holds_only_samples_up_to_its_own_time(self):
        out = _per_ms(np.array([0.0005, 0.0010, 0.0011]), np.array([1.0, 3.0, 100.0]),
                      np.array([0.0, 0.001, 0.002]))
        np.testing.assert_array_equal(out[0], [np.nan, 2, 100])

    def test_no_day_is_in_two_parts(self):
        days = [f"day {i}" for i in range(50)]
        parts = split_days(days * 3, [0.6, 0.2, 0.2], 0)
        self.assertEqual([list(parts.values()).count(p) for p in PARTS], [30, 10, 10])

    def test_every_measurement_is_in_one_group_and_the_plan_in_none(self):
        grouped = [s for group in GROUPS.values() for s in group]
        self.assertEqual(sorted(grouped + ["ip_ref"]), sorted(SIGNALS))


def write_folder(folder, days, leave_out=()):
    """A data folder with one disruptive and one normal discharge per day."""
    (folder / "readings").mkdir(parents=True, exist_ok=True)
    with open(folder / "labels.csv", "w", newline="") as file:
        table = csv.writer(file)
        table.writerow(["discharge", "day", "kind", "disruption", "end", "why"])
        for n in range(2 * days):
            readings = np.random.default_rng(n).normal(2, 3, (len(SIGNALS), 200))
            readings[INDEX["ip_ref"], 20:] = np.linspace(5e5, 6e5, 180)
            times = np.arange(200) / 1000
            np.savez(folder / "readings" / f"{n}.npz", t=times.astype("f4"), x=readings.astype("f4"))
            if n // 2 not in leave_out:
                end = [DISRUPTIVE, 0.150, 0.152] if n % 2 else [NORMAL, "", 0.180]
                table.writerow([n, f"day {n // 2:03}", *end, ""])
        table.writerow([9001, "day 000", UNCLEAR, "", "", "the record stops"])
        table.writerow([9002, "day 000", "download failed", "", "", ""])


class Loading(unittest.TestCase):
    SHARES = [0.6, 0.2, 0.2]

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def described(self, **changes):
        config = {"shares": self.SHARES, "split_seed": 0, **changes}
        parts, _ = load(self.folder, config["shares"], config["split_seed"])
        return record.describe(config, parts, Scale.fit(parts["train"]), 0.1)

    def test_rounded_times_get_their_exact_value_back(self):
        write_folder(self.folder, 10)
        parts, _ = load(self.folder, self.SHARES, 0)
        times = parts["train"][0].times
        self.assertEqual(times.tolist(), [n / 1000 for n in range(len(times))])

    def test_what_is_left_out_is_counted_with_the_reason(self):
        write_folder(self.folder, 10)
        _, left_out = load(self.folder, self.SHARES, 0)
        self.assertEqual(left_out, {"unclear (the record stops)": 1, "download failed": 1})

    def test_the_order_of_the_label_file_does_not_matter(self):
        write_folder(self.folder, 10)
        first, _ = load(self.folder, self.SHARES, 0)
        head, *rows = (self.folder / "labels.csv").read_text().splitlines()
        (self.folder / "labels.csv").write_text("\n".join([head, *reversed(rows)]))
        second, _ = load(self.folder, self.SHARES, 0)
        for part in PARTS:
            self.assertEqual([d.id for d in first[part]], [d.id for d in second[part]])

    def test_saved_models_accept_the_same_data(self):
        write_folder(self.folder, 40)
        record.save(self.folder, self.described())
        record.check(self.folder, self.described())

    def test_saved_models_refuse_data_with_a_day_missing(self):
        write_folder(self.folder, 40)
        before = self.described()
        record.save(self.folder, before)
        write_folder(self.folder, 40, leave_out=[0])
        after = self.described()
        # One missing day moves training days into the test: the mistake this has to prevent.
        self.assertTrue(before["discharges"]["train"].keys() & after["discharges"]["test"].keys())
        with self.assertRaisesRegex(record.OtherData, "training discharges would now be used"):
            record.check(self.folder, after)

    def test_saved_models_refuse_other_settings_labels_and_records(self):
        write_folder(self.folder, 40)
        saved = self.described()
        label_changed, scale_changed, old = (json.loads(json.dumps(saved)) for _ in range(3))
        next(iter(label_changed["discharges"]["test"].values()))[1] = 0.123
        scale_changed["scale"]["mean"][3] *= 1.01
        del old["format"]
        self.assertEqual(record.differences(json.loads(json.dumps(saved)), saved), [])
        for before, now, why in ((saved, self.described(split_seed=1), "split_seed"),
                                 (saved, label_changed, "another day, label"),
                                 (saved, scale_changed, "scale of the readings"),
                                 (old, saved, "older version")):
            with self.subTest(why):
                self.assertIn(why, "; ".join(record.differences(before, now)))

    def test_one_changed_reading_is_noticed_in_every_part(self):
        write_folder(self.folder, 40)
        saved = self.described()
        parts, _ = load(self.folder, self.SHARES, 0)
        for part in PARTS:
            discharge = parts[part][0]
            path = self.folder / "readings" / f"{discharge.id}.npz"
            original = path.read_bytes()
            # Before scoring starts (20) and after. Neither changes the length, start or label.
            for sample in (5, 100):
                with self.subTest(part=part, sample=sample):
                    with np.load(path) as file:
                        times, readings = file["t"], file["x"]
                    row = INDEX["density"]
                    readings[row, sample] = np.nextafter(readings[row, sample], np.float32(np.inf))
                    np.savez(path, t=times, x=readings)
                    self.assertEqual(record.differences(saved, self.described()),
                                     [f"1 discharges have other readings, for example {discharge.id}"])
                    path.write_bytes(original)

    def test_checksum_does_not_depend_on_how_the_numbers_are_stored(self):
        d = made_up()
        d.readings[3, 7], d.readings[4, 7] = np.nan, 0.0
        other = d.readings.astype(">f4")
        other[3, 7], other[4, 7] = np.copysign(np.nan, -1), -0.0
        self.assertEqual(record.checksum(d), record.checksum(
            Discharge(d.id, d.day, d.times.astype(">f8"), np.asfortranarray(other), d.start, None)))

    def test_models_without_a_record_are_refused(self):
        (self.folder / "old.pt").write_bytes(b"")
        with self.assertRaises(record.OtherData):
            record.check(self.folder, {})


class WarningLimits(unittest.TestCase):
    def shot(self, disruption_ms):
        times = np.arange(disruption_ms).astype("f4") / np.float32(1000)
        exact = np.round(times.astype(float) * 1000) / 1000  # as `load` does it
        return Discharge("1", "day", exact, np.zeros((len(SIGNALS), len(times))), 0, disruption_ms / 1000)

    def test_alarms_exactly_on_a_limit_count(self):
        for alarm, disruption in ((270, 300), (290, 390), (200, 300), (360, 390)):
            with self.subTest(alarm=alarm, disruption=disruption):
                d = self.shot(disruption)
                risks = np.where(np.arange(disruption) >= alarm, 1.0, 0.0)
                report = evaluate(scoring.predictions([d], [risks]), Rules(0.5, 0.030, 0.100))
                self.assertEqual(report.verdicts["1"].outcome, DETECTED)

    def test_a_fault_100_ms_before_the_disruption_starts_exactly_there(self):
        for disruption in range(150, 500):
            self.assertEqual(faults.start_before(self.shot(disruption), 0.100), disruption - 100)


class Replay(unittest.TestCase):
    def test_finds_a_single_look_at_the_next_reading(self):
        x = np.random.default_rng(0).random(40)

        def cheat(n):
            out = x[:n].copy()
            if n > 5:
                out[4] = x[5]  # one sample ahead, at one moment only
            return out
        self.assertEqual(checks.looks_ahead(cheat, 40), 5)
        self.assertIsNone(checks.looks_ahead(lambda n: np.cumsum(x[:n]), 40))

    def test_recovery_methods_do_not_look_ahead(self):
        scaled = np.random.default_rng(3).normal(size=(len(SIGNALS), 60)).astype("f4")
        lost = repair.hide_groups(scaled, np.random.default_rng(1))
        lost[:, 10:20] |= lost[:, 59:]
        linear = repair.LinearEstimate.fit([scaled])
        for method in (repair.averages, repair.last_value, linear):
            self.assertIsNone(checks.looks_ahead(lambda n: method(scaled[:, :n], lost[:, :n]).sum(0), 60))

    def test_no_claims_about_a_model_that_failed_a_check(self):
        gain = {"detection": {"change": 0.5, "interval": [0.4, 0.6]}}
        perfect = {"detection_rate": 1.0, "false_alarm_rate": 0.0}
        fine = {"looks ahead": False, "skill from shuffled answers": False}
        self.assertEqual(checks.claims(gain, perfect, fine), {"useful": True, "reliable": True})
        for broken in fine:
            found = {**fine, broken: True}
            self.assertEqual(checks.claims(gain, perfect, found), {"useful": False, "reliable": False})
            self.assertEqual(len(checks.failed_checks({"results": {"trees": {"checks": found}}})), 1)
        self.assertEqual(checks.failed_checks({"results": {"trees": {"checks": fine}, "random": {}}},
                                              {"looks ahead": {"zeros": False}}), [])


class Faults(unittest.TestCase):
    def setUp(self):
        self.scaled = np.random.default_rng(1).normal(size=(len(SIGNALS), 200)).astype("f4")

    def test_only_the_chosen_sensors_change_and_only_after_the_start(self):
        rows = faults.rows_of(["saddle coils"])
        others = [i for i in range(len(SIGNALS)) if i not in rows]
        for kind in faults.KINDS:
            with self.subTest(kind):
                out, lost = faults.add_fault(kind, self.scaled, ["saddle coils"], 80,
                                             np.random.default_rng(0))
                np.testing.assert_array_equal(out[others], self.scaled[others])
                np.testing.assert_array_equal(out[:, :80], self.scaled[:, :80])
                self.assertFalse(np.array_equal(out[rows, 80:], self.scaled[rows, 80:]))
                self.assertFalse(lost[others].any() or lost[:, :80].any())
                self.assertEqual(lost.any(), kind in ("dead", "intermittent"))

    def test_strength_of_the_noise(self):
        row = INDEX["density"]
        for kind, size, expected in (("noisy", None, 1), ("noisy", 0.3, 0.3), ("frozen", 0.02, 0.02)):
            out, _ = faults.add_fault(kind, np.zeros((len(SIGNALS), 5000), "f4"), ["density"], 0,
                                      np.random.default_rng(0), size)
            self.assertAlmostEqual(out[row].std() / expected, 1, delta=0.05)

    def test_delay(self):
        out, _ = faults.add_fault("delayed", self.scaled, ["density"], 50, None)
        row = INDEX["density"]
        np.testing.assert_array_equal(out[row, 50:], self.scaled[row, 30:180])


class Repairs(unittest.TestCase):
    def setUp(self):
        random = np.random.default_rng(2)
        self.scaled = random.normal(size=(len(SIGNALS), 200)).astype("f4")
        self.scaled[INDEX["density"]] = 0.8 * self.scaled[INDEX["ip"]]
        self.lost = np.zeros(self.scaled.shape, bool)
        self.lost[INDEX["density"], 60:90] = True
        self.linear = repair.LinearEstimate.fit([self.scaled])

    def test_working_readings_stay_and_later_ones_do_not_matter(self):
        for method in (repair.averages, repair.last_value, self.linear):
            with self.subTest(method):
                whole = method(self.scaled, self.lost)
                np.testing.assert_array_equal(whole[~self.lost], self.scaled[~self.lost])
                part = method(self.scaled[:, :75], self.lost[:, :75])
                np.testing.assert_allclose(part, whole[:, :75], atol=1e-6)

    def test_last_value(self):
        row = repair.last_value(self.scaled, self.lost)[INDEX["density"]]
        np.testing.assert_array_equal(row[60:90], np.full(30, self.scaled[INDEX["density"], 59]))

    def test_linear_estimate_finds_a_reading_that_follows_another(self):
        row = self.linear(self.scaled, self.lost)[INDEX["density"]]
        np.testing.assert_allclose(row[60:90], self.scaled[INDEX["density"], 60:90], atol=0.02)


class Watching(unittest.TestCase):
    """Finding noisy and frozen sensors without being told."""

    def setUp(self):
        random = np.random.default_rng(4)
        # Slow waves with a little noise, like most real readings.
        waves = np.sin(np.linspace(0, 6, 300) + random.uniform(0, 6, (40, len(SIGNALS), 1)))
        self.shots = list((waves + 0.01 * random.standard_normal(waves.shape)).astype("f4"))
        self.rules = watch.Rules.fit(self.shots[:20])
        self.limit = watch.choose_limit(self.rules.suspicions(self.shots[20:]), 0.05)

    def flags(self, scaled):
        return watch.flagged(self.rules.suspicions([scaled])[0], self.limit)

    def test_unchanged_counts_milliseconds_and_skips_values_without_a_reading(self):
        row = np.array([[1, 1, 1, 2, 2, 0, 0, 0, 8, 8, 8, 3, 3]], "f4")
        self.assertEqual(watch.unchanged(row)[0].tolist(), [0, 1, 2, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1])

    def test_one_real_jump_is_not_noise(self):
        row = np.zeros((1, 40), "f4")
        row[0, 20:] = 5
        self.assertEqual(watch.roughness(row).max(), 0)

    def test_finds_the_broken_group_and_no_other(self):
        for kind in ("noisy", "frozen"):
            for group in ("density", "magnet currents"):
                with self.subTest(kind=kind, group=group):
                    broken, _ = faults.add_fault(kind, self.shots[30], [group], 100,
                                                 np.random.default_rng(0))
                    flags = self.flags(broken)
                    self.assertEqual(np.flatnonzero(flags.any(1)).tolist(), [watch.NAMES.index(group)])
                    first = int(np.argmax(flags[watch.NAMES.index(group)]))
                    self.assertTrue(100 < first <= 120, first)
                    lost = watch.lost_readings(flags, len(SIGNALS))
                    rows = faults.rows_of([group])
                    self.assertTrue(lost[rows, first:].all())
                    self.assertEqual(lost.sum(), len(rows) * (300 - first))

    def test_wrong_flags_stay_within_the_limit(self):
        found = [self.flags(s).any() for s in self.shots[20:]]
        self.assertLessEqual(sum(found), 1)  # 5% of 20

    def test_a_suspicion_just_below_the_limit_is_not_flagged_by_rounding(self):
        """The networks work in single precision. The limit must not be rounded to that."""
        suspicions = [np.full((len(watch.NAMES), 5), (k + 1) / 100, "f4") for k in range(20)]
        limit = watch.choose_limit(suspicions, 0.05)
        self.assertEqual([k for k, s in enumerate(suspicions) if watch.flagged(s, limit).any()], [19])

    def test_limit_in_special_cases(self):
        some = [np.full((2, 3), v, "f4") for v in (1, 2)]
        self.assertTrue(all(watch.flagged(s, watch.choose_limit(some, 1.0)).all() for s in some))
        with self.assertRaises(ValueError):
            watch.choose_limit([], 0.05)
        missing = np.array([[1, np.nan, 5]], "f4")  # the 5 may not be hidden by the missing one
        self.assertFalse(watch.flagged(missing, watch.choose_limit([missing], 0.0)).any())

    def test_nothing_is_claimed_that_was_not_measured(self):
        def claims(found=95, of=100, harmful=10, before=20, detection=0.0, alarms=0.0, ahead=False):
            groups = {"broken groups": of, "found in time": found}
            change = {"detection": {"change": detection}, "false_alarms": {"change": alarms}}
            return list(checks.watch_claims({"noisy": groups, "frozen": groups, "harmful": harmful},
                                            {"harmful": before}, [change], ahead).values())
        self.assertEqual(claims(), [True, True, True])
        self.assertEqual(claims(found=89), [False, True, True])
        self.assertEqual(claims(found=0, of=0), [False, True, True])
        self.assertEqual(claims(detection=-0.03), [True, False, True])
        self.assertEqual(claims(alarms=0.03), [True, False, True])
        self.assertEqual(claims(detection=None), [True, False, True])
        self.assertEqual(claims(alarms=None), [True, False, True])
        self.assertEqual(claims(harmful=11), [True, True, False])
        self.assertEqual(claims(harmful=0, before=0), [True, True, False])
        self.assertEqual(claims(ahead=True), [False, False, False])

    def test_does_not_look_ahead(self):
        broken, _ = faults.add_fault("noisy", self.shots[30], ["density"], 20, np.random.default_rng(0))
        self.assertIsNone(checks.looks_ahead(
            lambda n: self.rules.suspicions([broken[:, :n]])[0].sum(0), 60))

    def test_training_examples_say_what_is_broken_from_the_first_wrong_reading(self):
        random, kinds = np.random.default_rng(0), set()
        for _ in range(60):
            out, broken, known = watch.Watcher.spoil(self.shots[0], random)
            for k, rows in enumerate(watch.ROWS):
                differs = (out[rows] != self.shots[0][rows]).any(0)
                kinds.add(bool(differs.any()))
                self.assertFalse(differs[broken[k] == 0].any())  # nothing broken without the answer 1
                started = np.logical_or.accumulate(differs)
                np.testing.assert_array_equal(known[k], (broken[k] == 0) | started)
        self.assertEqual(kinds, {True, False})


class Scores(unittest.TestCase):
    def test_threshold_allows_exactly_the_false_alarms_it_may(self):
        shots = [made_up(str(i), disruption=None) for i in range(20)]
        risks = [np.full(300, i / 100) for i in range(20)]
        threshold = scoring.choose_threshold(shots, risks, 0.10)
        self.assertEqual(sum(r.max() >= threshold for r in risks), 2)

    def test_risk_before_scoring_starts_does_not_count(self):
        shots = [made_up(str(i), disruption=None) for i in range(20)]
        risks = [np.where(np.arange(300) < 50, 9.0, 0.1) for _ in shots]
        self.assertAlmostEqual(scoring.choose_threshold(shots, risks, 0.0), 0.1)

    def test_missing_risks_do_not_hide_a_false_alarm(self):
        shots = [made_up(str(i), length=2, start=0, disruption=None) for i in range(10)]
        risks = [np.full(2, i / 100) for i in range(9)] + [np.array([0.99, np.nan])]
        threshold = scoring.choose_threshold(shots, risks, 0.10)
        found = scoring.score(scoring.predictions(shots, risks), threshold, 0.03, 0.1)
        self.assertEqual(found["false_alarms"], 1)

    def test_threshold_when_all_risks_are_missing_or_all_alarms_are_allowed(self):
        shots = [made_up(str(i), length=2, start=0, disruption=None) for i in range(4)]
        for risks, allowed, alarms in (([np.full(2, np.nan)] * 4, 0.1, 0), ([np.zeros(2)] * 4, 1.0, 4)):
            threshold = scoring.choose_threshold(shots, risks, allowed)
            found = scoring.score(scoring.predictions(shots, risks), threshold, 0.03, 0.1)
            self.assertEqual(found["false_alarms"], alarms)

    def test_wilson_interval(self):  # checked by hand with the formula
        low, high = scoring.wilson(8, 10)
        self.assertAlmostEqual(low, 0.4902, places=4)
        self.assertAlmostEqual(high, 0.9433, places=4)

    def test_difference_between_two_results(self):
        shots = [made_up(str(i), day=f"day {i % 10}") for i in range(40)]
        shots += [made_up(f"n{i}", day=f"day {i % 10}", disruption=None) for i in range(20)]
        in_time = [np.where(np.arange(300) >= 250, 1.0, 0.0) for _ in shots]
        never = [np.zeros(300) for _ in shots]
        good, bad = (scoring.score(scoring.predictions(shots, r), 0.5, 0.03, 0.1)
                     for r in (in_time, never))
        self.assertEqual((good["detection_rate"], good["false_alarm_rate"]), (1, 1))
        self.assertEqual((bad["detection_rate"], bad["false_alarm_rate"]), (0, 0))
        change = scoring.DayResampler(shots, 200).difference(good, bad)
        self.assertEqual(change["detection"], {"change": 1, "interval": [1, 1]})
        self.assertEqual(scoring.DayResampler(shots, 200).difference(good, good)["detection"]["change"], 0)

    def test_a_difference_that_cannot_be_measured_is_not_zero(self):
        shots = [made_up(str(i), day=f"day {i}") for i in range(5)]  # no normal discharge
        result = scoring.score(scoring.predictions(shots, [np.zeros(300)] * 5), 0.5, 0.03, 0.1)
        change = scoring.DayResampler(shots, 50).difference(result, result)
        self.assertEqual(change["false_alarms"], {"change": None, "interval": None})
        self.assertEqual(change["detection"]["change"], 0)


if __name__ == "__main__":
    unittest.main()
