"""Phases 5 to 7 and 9, from one settings file. Results go to results/<name>/ as JSON."""

from __future__ import annotations

import itertools
import json
import math
from multiprocessing import get_context

import numpy as np

from . import checks, watch
from .bench import ROOT, VARIANTS, Bench
from .faults import KINDS as FAULTS
from .models import AI_MODELS, SIMPLE_ALARMS
from .repair import METHODS, hide_groups
from .scoring import DayResampler, choose_threshold, predictions, score
from .signals import GROUPS

REPLAYED = {"models": 40, "recovery": 8}  # test discharges in the replay checks
NO_LIMIT = 1e6  # seconds: any alarm before the disruption counts
HARM = 0.05  # Phase 6 and 7 limits, fixed in docs/phase-5-to-7-plan.md
WON_BACK = 0.5


def _short(result: dict) -> dict:
    return {k: v for k, v in result.items() if k != "verdicts"}


def _save(bench: Bench, name: str, content: dict) -> None:
    folder = ROOT / "results" / bench.config["name"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.json").write_text(json.dumps({"run": bench.run_id(), **content}, indent=1))


def _resampler(bench: Bench, part: str = "test") -> DayResampler:
    return DayResampler(bench.parts[part], bench.config["resamples"])


# --- checks ---------------------------------------------------------------------------

def replayed(bench: Bench, model: str, count: int, method: str | None = None) -> bool:
    """Whether a predictor, with a recovery method or not, uses later readings. Replays `count`
    test discharges millisecond by millisecond."""
    test = bench.parts["test"]
    for i in checks.spread_out(count, len(test)):
        d = test[i]
        # Start from the raw readings, so that the scaling is replayed as well.
        lost = hide_groups(d.readings, np.random.default_rng(i)) if method else None

        def risk(n):
            scaled = [bench.scale.apply(d.readings[:, :n])]
            if method:
                scaled = bench.repaired(method, scaled, [lost[:, :n]])
            return bench.risks(model, scaled, [d.start])[0]

        if checks.looks_ahead(risk, len(d.times)) is not None:
            return True
    return False


def replayed_watch(bench: Bench, detector: str, fault: str) -> bool:
    """The same for finding broken sensors, filling them in and predicting, all together."""
    scaled, _, _, _ = bench.broken(fault, 3, False, 900)
    test = bench.parts["test"]
    for i in checks.spread_out(REPLAYED["recovery"], len(test)):
        def risk(n):
            fixed, _ = bench.watched(detector, [scaled[i][:, :n]])
            return bench.risks("recurrent network", fixed, [test[i].start])[0]
        if checks.looks_ahead(risk, len(test[i].times)) is not None:
            return True
    return False


# --- phase 5 ----------------------------------------------------------------------------

def phase5(bench: Bench) -> dict:
    c = bench.config
    resampler, out = _resampler(bench), {}
    full = {}
    for name in AI_MODELS + SIMPLE_ALARMS:
        seeds = c["model_seeds"] if name in AI_MODELS else [bench.seed]
        risks = bench.risks(name, bench.scaled["test"], bench.starts["test"])
        full[name] = bench.score(name, risks=risks)
        entry = {"main": _short(full[name])}
        entry["any warning up to 100 ms"] = {
            str(int(m * 1000)): _short(bench.score(name, risks=risks, min_warning=m))
            for m in c["other_min_warnings"]}
        entry["no upper limit"] = _short(bench.score(name, risks=risks, max_warning=NO_LIMIT))
        entry["other seeds"] = [
            {"seed": s, **{k: v for k, v in bench.score(name, seed=s).items()
                           if k in ("detection_rate", "false_alarm_rate", "median_warning_ms")}}
            for s in seeds]
        entry["curve"] = curve(bench, risks)
        out[name] = entry
    best = max((n for n in SIMPLE_ALARMS), key=lambda n: full[n]["detection_rate"])
    for name in AI_MODELS:
        gain = resampler.difference(full[name], full[best])
        shuffled = bench.score(name, variant="shuffled answers")
        against_random = resampler.difference(shuffled, full["random"])
        out[name]["shuffled answers"] = _short(shuffled) | {"against random alarm": against_random}
        found = {"replayed discharges": REPLAYED["models"],
                 "looks ahead": replayed(bench, name, REPLAYED["models"]),
                 "skill from shuffled answers": checks.shows_skill(against_random)}
        out[name]["checks"] = found
        out[name]["against best simple alarm"] = {**gain, **checks.claims(gain, full[name], found)}
    counts = {part: {"days": len({d.day for d in shots}),
                     "disruptive": sum(d.disruption_time is not None for d in shots),
                     "normal": sum(d.disruption_time is None for d in shots)}
              for part, shots in bench.parts.items()}
    result = {"config": c, "discharges": counts, "left out": bench.left_out,
              "best simple alarm": best, "results": out}
    _save(bench, "phase5", result)
    return result


def curve(bench: Bench, risks) -> list:
    """Detection against false alarms over many thresholds. For display only: no threshold
    is chosen from it."""
    test = bench.parts["test"]
    out = []
    for allowed in (0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.7, 0.9):
        r = score(predictions(test, risks), choose_threshold(test, risks, allowed),
                  bench.config["min_warning"], bench.config["max_warning"])
        out.append([r["false_alarm_rate"], r["detection_rate"]])
    return out


# --- phases 6 and 7 -----------------------------------------------------------------------

def fault_cases(config: dict) -> list[dict]:
    choices = [[g] for g in GROUPS] + list(config["several_groups"])
    return [{"fault": f, "groups": g, "just_before": b, "seed": 100 + i}
            for i, (f, b, g) in enumerate(itertools.product(FAULTS, (False, True), choices))]


def repair_cases(config: dict) -> list[dict]:
    """The Phase 6 cases in which readings are known to be lost."""
    return [c for c in fault_cases(config) if c["fault"] == "dead"
            or (c["fault"] == "intermittent" and isinstance(c["groups"], int))]


_bench: Bench | None = None  # each worker process has its own
_clean: dict = {}


def _start_worker(config: dict) -> None:
    global _bench
    _bench = Bench(config)
    for m in AI_MODELS:
        for part in ("validation", "test"):
            _clean[part, m] = _bench.score(m, part=part)


def _compare(result: dict, model: str, resampler: DayResampler, part: str = "test") -> dict:
    change = resampler.difference(result, _clean[part, model])
    fewer, more = change["detection"], change["false_alarms"]
    harm = ((fewer["change"] is not None and fewer["change"] <= -HARM and fewer["interval"][1] < 0)
            or (more["change"] is not None and more["change"] >= HARM and more["interval"][0] > 0))
    return {**{k: result[k] for k in ("detection_rate", "false_alarm_rate", "median_warning_ms",
                                      "counts")}, "change": change, "harm": harm}


def _run_fault(case: dict) -> dict:
    scaled, _, _, _ = _bench.broken(case["fault"], case["groups"], case["just_before"], case["seed"])
    resampler = _resampler(_bench)
    return {**case, "models": {m: _compare(_bench.score(m, scaled), m, resampler)
                               for m in AI_MODELS}}


def _run_repair(case: dict) -> dict:
    scaled, lost, _, _ = _bench.broken(case["fault"], case["groups"], case["just_before"], case["seed"])
    resampler, out = _resampler(_bench), {}
    test = _bench.parts["test"]
    truth = _bench.scaled["test"]
    recorded = [np.isfinite(d.readings) for d in test]
    ways = [(m, "normal") for m in METHODS] + [("averages", "with faults")]
    for method, variant in ways:
        name = method if variant == "normal" else "trained with faults"
        fixed = _bench.repaired(method, scaled, lost)
        entry = {"models": {m: _compare(_bench.score(m, fixed, variant), m, resampler)
                            for m in AI_MODELS}}
        if variant == "normal":
            square = count = 0.0
            for f, t, l, r in zip(fixed, truth, lost, recorded):
                here = l & r
                square += float(((f - t)[here] ** 2).sum())
                count += here.sum()
            entry["error"] = math.sqrt(square / count)  # in standard deviations of the signal
        out[name] = entry
    for name, entry in out.items():
        for m in AI_MODELS:
            clean, broken = _clean["test", m]["detection_rate"], out["averages"]["models"][m]["detection_rate"]
            mine, lost_detection = entry["models"][m], clean - broken
            mine["won back"] = ((mine["detection_rate"] - broken) / lost_detection
                                if lost_detection >= HARM else None)
            mine["works"] = None if mine["won back"] is None else (
                mine["won back"] >= WON_BACK
                and mine["false_alarm_rate"] - _clean["test", m]["false_alarm_rate"] <= HARM)
    return {**case, "methods": out}


def _in_parallel(bench: Bench, work, cases, workers: int) -> list:
    # "spawn" works the same on Windows, Mac and Linux.
    with get_context("spawn").Pool(workers, _start_worker, (bench.config,)) as pool:
        out = []
        for done in pool.imap(work, cases, chunksize=1):
            out.append(done)
            print(f"{len(out)}/{len(cases)}", done["fault"], done["groups"], flush=True)
    return out


def phase6(bench: Bench, workers: int = 3) -> dict:
    cases = _in_parallel(bench, _run_fault, fault_cases(bench.config), workers)
    result = {"config": bench.config, "clean": {m: _short(bench.score(m)) for m in AI_MODELS},
              "cases": cases}
    _save(bench, "phase6", result)
    return result


def phase7(bench: Bench, workers: int = 3) -> dict:
    cases = _in_parallel(bench, _run_repair, repair_cases(bench.config), workers)
    ahead = {method: replayed(bench, "recurrent network", REPLAYED["recovery"], method)
             for method in METHODS}
    for case in cases:  # no claim about a method that failed the check
        for method in (m for m in METHODS if ahead[m]):
            for found in case["methods"][method]["models"].values():
                found["works"] = found["works"] and False
    result = {"config": bench.config, "clean": {m: _short(bench.score(m)) for m in AI_MODELS},
              "trained with faults, no fault": {m: _short(bench.score(m, variant="with faults"))
                                                for m in AI_MODELS},
              "looks ahead": ahead, "replayed discharges": REPLAYED["recovery"],
              "cases": cases}
    _save(bench, "phase7", result)
    return result


# --- phase 9 --------------------------------------------------------------------------------

DETECTORS = ("rules", "small AI")
WAYS = ("nothing", *DETECTORS, "told at once")
IN_TIME = 20  # ms, fixed in docs/phase-9-plan.md


def watch_cases(config: dict) -> list[dict]:
    """The Phase 6 cases nobody marks as broken, and harder versions. The detector is chosen on
    the validation discharges, which see the same kinds of failures with other random numbers."""
    hidden = [c for c in fault_cases(config) if c["fault"] in ("noisy", "frozen", "delayed")]
    main = [c for c in hidden if c["fault"] != "delayed"]
    return ([{**c, "part": "validation", "size": None, "seed": c["seed"] + 1000} for c in main]
            + [{**c, "part": "test", "size": None} for c in hidden]
            + [{**c, "part": "test", "size": 0.3 if c["fault"] == "noisy" else 0.02} for c in main])


def _delays(flags, scaled, truth, chosen, begins) -> tuple[list, int]:
    """Milliseconds from the first wrong reading to the flag, for every broken group. None: never
    flagged. Also counts the discharges in which a group was flagged that was working, or not broken
    yet."""
    delays, wrong = [], 0
    for f, x, t, names, begin in zip(flags, scaled, truth, chosen, begins):
        broken = [watch.NAMES.index(name) for name in names]
        mistaken = bool(np.delete(f, broken, axis=0).any())
        for k in broken:
            differs = (x[watch.ROWS[k]] != t[watch.ROWS[k]]).any(0)
            first = int(np.argmax(differs)) if differs.any() else len(differs)
            mistaken |= bool(f[k, :first].any())
            # Left out: nothing changed, too little time left to find it, or flagged before it broke.
            if len(differs) - first <= IN_TIME or f[k, :first].any():
                continue
            hit = np.flatnonzero(f[k])
            delays.append(int(hit[0]) - first if len(hit) else None)
        wrong += mistaken
    return delays, wrong


def _run_watch(case: dict) -> dict:
    part = case["part"]
    scaled, _, begins, chosen = _bench.broken(case["fault"], case["groups"], case["just_before"],
                                              case["seed"], case["size"], part)
    truth, resampler, out = _bench.scaled[part], _resampler(_bench, part), {}
    for way in WAYS:
        entry = {}
        if way == "nothing":
            fixed = scaled
        elif way == "told at once":
            flags = [np.zeros((len(watch.NAMES), s.shape[1]), bool) for s in scaled]
            for f, names, begin in zip(flags, chosen, begins):
                f[[watch.NAMES.index(name) for name in names], begin:] = True
            fixed = _bench.repaired("network", scaled, [watch.lost_readings(f, len(s))
                                                        for f, s in zip(flags, scaled)])
        else:
            fixed, flags = _bench.watched(way, scaled)
            delays, wrong = _delays(flags, scaled, truth, chosen, begins)
            known = sorted(d for d in delays if d is not None)
            entry = {"broken groups": len(delays), "found in time": sum(d <= IN_TIME for d in known),
                     "found": len(known), "median delay_ms": known[len(known) // 2] if known else None,
                     "wrongly flagged discharges": wrong, "discharges": len(scaled)}
        entry["models"] = {m: _compare(_bench.score(m, fixed, part=part), m, resampler, part)
                           for m in AI_MODELS}
        out[way] = entry
    return {**case, "ways": out}


def watch_summary(cases: list[dict]) -> dict:
    """Totals of some cases: harmful ones for each way, and how many broken groups were found."""
    out = {"combinations": len(cases) * len(AI_MODELS)}
    for way in WAYS:
        entries = [c["ways"][way] for c in cases]
        out[way] = {"harmful": sum(e["models"][m]["harm"] for e in entries for m in AI_MODELS)}
        if way in DETECTORS:
            for fault in sorted({c["fault"] for c in cases}):
                mine = [c["ways"][way] for c in cases if c["fault"] == fault]
                out[way][fault] = {k: sum(e[k] for e in mine)
                                   for k in ("broken groups", "found in time", "found")}
    return out


def phase9(bench: Bench, workers: int = 3) -> dict:
    working, flagged = {}, {}
    resampler = _resampler(bench)
    clean = {m: bench.score(m) for m in AI_MODELS}
    for name in DETECTORS:
        fixed, flags = bench.watched(name, bench.scaled["test"])
        flagged[name] = float(np.mean([f.any() for f in flags]))
        working[name] = {}
        for m in AI_MODELS:
            found = bench.score(m, fixed)
            working[name][m] = {**{k: found[k] for k in ("detection_rate", "false_alarm_rate")},
                                "change": resampler.difference(found, clean[m])}
    cases = _in_parallel(bench, _run_watch, watch_cases(bench.config), workers)
    groups = {"validation": [c for c in cases if c["part"] == "validation"]}
    tested = [c for c in cases if c["part"] == "test"]
    groups["test"] = [c for c in tested if c["size"] is None and c["fault"] != "delayed"]
    groups["delayed"] = [c for c in tested if c["fault"] == "delayed"]
    groups["harder"] = [c for c in tested if c["size"] is not None]
    totals = {name: watch_summary(some) for name, some in groups.items()}
    chosen = min(DETECTORS, key=lambda name: totals["validation"][name]["harmful"])
    ahead = {name: any(replayed_watch(bench, name, kind) for kind in ("noisy", "frozen"))
             for name in DETECTORS}
    claims = {name: checks.watch_claims(totals["test"][name], totals["test"]["nothing"],
                                        [w["change"] for w in working[name].values()], ahead[name])
              for name in DETECTORS}
    result = {"config": bench.config, "main detector": chosen, "claims": claims,
              "limits": {name: bench.detector(name)[1] for name in DETECTORS},
              "clean": {m: _short(clean[m]) for m in AI_MODELS}, "working sensors": working,
              "wrongly flagged with working sensors": flagged, "totals": totals,
              "looks ahead": ahead, "replayed discharges": 2 * REPLAYED["recovery"], "cases": cases}
    _save(bench, "phase9", result)
    return result


def without_each_group(bench: Bench) -> dict:
    """Extra check, added after Phase 6: how good are the boosted trees when they never had a
    sensor group, not even in training? Shows whether a group is needed or only relied on."""
    from .faults import rows_of
    from .models import Trees
    test, resampler = bench.parts["test"], _resampler(bench)
    full, out = bench.score("boosted trees"), {}
    everything = {p: s for p, s in bench.scaled.items()}
    for group in GROUPS:
        rows = rows_of([group])
        for part, shots in everything.items():
            bench.scaled[part] = [s.copy() for s in shots]
            for s in bench.scaled[part]:
                s[rows] = 0
        model = Trees().fit(bench._examples("train", "normal", bench.seed),
                            bench._examples("validation", "normal", bench.seed), bench.scale, bench.seed)
        risks = {p: model.risks(bench.scaled[p], bench.starts[p], bench.scale)
                 for p in ("validation", "test")}
        threshold = choose_threshold(bench.parts["validation"], risks["validation"],
                                     bench.config["allowed_false_alarms"])
        found = score(predictions(test, risks["test"]), threshold,
                      bench.config["min_warning"], bench.config["max_warning"])
        out[group] = {"detection_rate": found["detection_rate"],
                      "false_alarm_rate": found["false_alarm_rate"],
                      "change": resampler.difference(found, full)}
        print(group, out[group], flush=True)
    bench.scaled = everything
    _save(bench, "without", {"groups": out})
    return out


def training_jobs(config: dict) -> list[tuple]:
    jobs = [("network estimate",), ("watcher",)]
    for model in AI_MODELS:
        jobs += [(model, "normal", s) for s in config["model_seeds"]]
        jobs += [(model, v, config["model_seeds"][0]) for v in VARIANTS[1:]]
    return jobs
