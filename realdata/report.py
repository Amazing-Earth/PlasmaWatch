"""Phase 8: build the report and the dashboard from the saved results."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from plasmawatch.engine import find_alarm

from .bench import ROOT, Bench
from .checks import failed_checks
from .faults import KINDS as FAULTS
from .models import AI_MODELS, SIMPLE_ALARMS
from .record import run_id
from .signals import GROUPS, INDEX

SHOWN = (36, 12)  # disruptive and normal discharges to look at in the dashboard


class OtherRun(Exception):
    """Result files of different runs cannot go into one report."""


def examples(bench: Bench) -> list[dict]:
    """Randomly picked test discharges, with and without three dead sensor groups."""
    random = np.random.default_rng(8)
    test = bench.parts["test"]
    chosen = []
    for disrupted, count in zip((True, False), SHOWN):
        group = [i for i, d in enumerate(test) if (d.disruption_time is not None) == disrupted]
        chosen += sorted(random.choice(group, count, replace=False).tolist())
    broken, _, begins, failed = bench.broken("dead", 3, True, seed=800)
    clean = bench.scaled["test"]
    risks = {}
    for kind, scaled in (("clean", clean), ("broken", broken)):
        for m in AI_MODELS:
            found = bench.risks(m, [scaled[i] for i in chosen], [test[i].start for i in chosen])
            risks[kind, m] = [np.asarray(r, float) for r in found]
    out = []
    for k, i in enumerate(chosen):
        d = test[i]
        times = d.times[d.start:].tolist()

        def line(values, scale=1.0, digits=2):
            return [round(float(v) * scale, digits) for v in values[d.start:]]

        def level(m, values):
            """Risk as a share of the alarm level. At 1 or more the alarm goes off, never below."""
            threshold = bench.threshold(m)
            return [round(min(max(v / threshold, 1), 2), 2) if v >= threshold
                    else min(round(v / threshold, 2), 0.99) for v in values[d.start:].tolist()]

        def alarm(m, values):
            found = find_alarm(times, values[d.start:].tolist(), bench.threshold(m))
            return None if found is None else round(found * 1000)

        out.append({
            "id": d.id, "from": round(times[0] * 1000), "step": 1,
            "end": round((d.disruption_time or float(d.times[-1])) * 1000, 2),
            "disrupted": d.disruption_time is not None,
            "current": line(np.abs(d.readings[INDEX["ip"]]), 1e-3, 0),
            "planned": line(np.abs(d.readings[INDEX["ip_ref"]]), 1e-3, 0),
            "failed": failed[i], "failure": round(float(d.times[begins[i]]) * 1000),
            "risk": {kind: {m: level(m, risks[kind, m][k]) for m in AI_MODELS}
                     for kind in ("clean", "broken")},
            "alarm": {kind: {m: alarm(m, risks[kind, m][k]) for m in AI_MODELS}
                      for kind in ("clean", "broken")},
        })
    return out


def _read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def percent(rate) -> str:
    return "not measurable" if rate is None else f"{rate * 100:.0f}%"


def _signed(rate) -> str:
    if rate is None:
        return "not measurable"
    points = round(rate * 100)
    return f"{points:+d}" if points else "0"


def _points(change) -> str:
    if change["change"] is None:
        return "not measurable"
    low, high = change["interval"]
    return f"{_signed(change['change'])} ({_signed(low)} to {_signed(high)})"


def name_of(groups) -> str:
    return f"{groups} random groups" if isinstance(groups, int) else groups[0]


def failure_name(case) -> str:
    """The failures of Phase 9, with the harder versions."""
    if case["size"] is None:
        return case["fault"]
    return "slightly noisy" if case["fault"] == "noisy" else "frozen, trembling"


def _found(entry) -> str:
    share = entry["found in time"] / entry["broken groups"] if entry["broken groups"] else None
    return percent(share)


def phase9_lines(p9: dict, lead: str) -> list[str]:
    ways = [w for w in p9["totals"]["test"] if w != "combinations"]
    detectors = list(p9["claims"])
    lines = ["", "## Phase 9: noticing broken sensors by itself", "",
             f"Main detector, chosen on validation discharges: **{p9['main detector']}**.", "",
             "| Detector | Finds | Safe | Helps | Discharges with a wrong flag, working sensors |",
             "|---|---|---|---|---|"]
    lines += [f"| {d} | " + " | ".join("yes" if p9["claims"][d][c] else "no" for c in ("finds", "safe", "helps"))
              + f" | {percent(p9['wrongly flagged with working sensors'][d])} |" for d in detectors]
    lines += ["", "Harmful cases by the Phase 6 rule:", "",
              "| Failures | Combinations | " + " | ".join(ways) + " |", "|---" * (len(ways) + 2) + "|"]
    names = {"test": "Noisy and frozen", "delayed": "Delayed", "harder": "Slightly noisy, and frozen but trembling",
             "validation": "Noisy and frozen, validation discharges"}
    lines += [f"| {text} | {p9['totals'][k]['combinations']} | "
              + " | ".join(str(p9["totals"][k][w]["harmful"]) for w in ways) + " |" for k, text in names.items()]
    lines += ["", "Broken sensor groups flagged within 20 ms:", "",
              "| Failure | " + " | ".join(detectors) + " |", "|---" * (len(detectors) + 1) + "|"]
    for key, fault, text in (("test", "noisy", "Noisy"), ("test", "frozen", "Frozen"),
                             ("harder", "noisy", "Slightly noisy"), ("harder", "frozen", "Frozen, trembling"),
                             ("delayed", "delayed", "Delayed")):
        lines.append(f"| {text} | " + " | ".join(_found(p9["totals"][key][d][fault]) for d in detectors) + " |")
    lines += ["", "Discharges in which a sensor group was flagged that was not broken (middle failure / worst "
              "failure):", "", "| Failures | " + " | ".join(detectors) + " |",
              "|---" * (len(detectors) + 1) + "|"]
    for text, harder in (("Noisy and frozen", False), ("Slightly noisy, and frozen but trembling", True)):
        cells = []
        for d in detectors:
            shares = sorted(c["ways"][d]["wrongly flagged discharges"] / c["ways"][d]["discharges"]
                            for c in p9["cases"] if c["part"] == "test" and c["fault"] != "delayed"
                            and (c["size"] is not None) == harder)
            cells.append(f"{percent(shares[len(shares) // 2])} / {percent(shares[-1])}")
        lines.append(f"| {text} | " + " | ".join(cells) + " |")
    lines += ["", "With all sensors working, change in percentage points:", "",
              "| AI model | " + " | ".join(f"{d}: detection | {d}: false alarms" for d in detectors) + " |",
              "|---" * (2 * len(detectors) + 1) + "|"]
    lines += [f"| {m} | " + " | ".join(f"{_points(p9['working sensors'][d][m]['change'][k])}"
                                       for d in detectors for k in ("detection", "false_alarms")) + " |"
              for m in AI_MODELS]
    if not any(p9["looks ahead"].values()):
        lines += ["", f"No detector uses later readings, checked by replaying {p9['replayed discharges']} test "
                  "discharges with each."]
    for m in AI_MODELS:
        clean = p9["clean"][m]
        lines += ["", f"### {m}, noisy and frozen sensors", "",
                  f"Detected / false alarms. **Bold**: does harm. No failure: {percent(clean['detection_rate'])} / "
                  f"{percent(clean['false_alarm_rate'])}", "",
                  "| Failure | " + " | ".join(ways) + " |", "|---" * (len(ways) + 1) + "|"]
        for case in p9["cases"]:
            if case["part"] != "test" or case["size"] is not None or case["fault"] == "delayed":
                continue
            cells = []
            for way in ways:
                x = case["ways"][way]["models"][m]
                text = f"{percent(x['detection_rate'])} / {percent(x['false_alarm_rate'])}"
                cells.append(f"**{text}**" if x["harm"] else text)
            when = f"last {lead}" if case["just_before"] else "whole discharge"
            lines.append(f"| {case['fault']}, {name_of(case['groups'])}, {when} | " + " | ".join(cells) + " |")
    return lines


def write_report(folder: Path, p5: dict, p6: dict | None, p7: dict | None,
                 without: dict | None = None, p9: dict | None = None) -> None:
    c, r = p5["config"], p5["results"]
    low, high = c["min_warning"] * 1000, c["max_warning"] * 1000
    lead = f"{c['fault_lead'] * 1000:.0f} ms"
    failed = failed_checks(p5, p7, p9)
    lines = [
        "# PlasmaWatch results on real discharges", "",
        "Made by `python -m realdata report`. Do not edit: change the settings and run it again.",
        "What the numbers mean is in `docs/findings.md`.", "",
        *(line for text in failed for line in (f"**CHECK FAILED. {text}**", "")),
        "## Discharges", "", "| Part | Days | Disruptive | Normal |", "|---|---|---|---|"]
    lines += [f"| {part} | {n['days']} | {n['disruptive']} | {n['normal']} |"
              for part, n in p5["discharges"].items()]
    lines += ["", "Left out: " + ", ".join(f"{n} {why}" for why, n in p5["left out"].items()) + ".",
              "", f"## Phase 5: detection with an alarm {low:.0f} to {high:.0f} ms before the disruption",
              "", "95% intervals in brackets.", "",
              "| Alarm | Detected | False alarms | Too early | Too late | No alarm | Middle warning |",
              "|---|---|---|---|---|---|---|"]

    def rate(value, interval):
        if value is None:
            return percent(value)
        return f"{percent(value)} ({interval[0] * 100:.0f} to {interval[1] * 100:.0f})"
    for name in AI_MODELS + SIMPLE_ALARMS:
        m = r[name]["main"]
        warning = "none" if m["median_warning_ms"] is None else f"{m['median_warning_ms']:.0f} ms"
        lines.append(
            f"| {name} | {rate(m['detection_rate'], m['detection_interval'])} "
            f"| {rate(m['false_alarm_rate'], m['false_alarm_interval'])} "
            + "".join(f"| {m['counts'].get(k, 0)} " for k in ("too early", "too late", "no alarm"))
            + f"| {warning} |")
    shortest = list(r[AI_MODELS[0]]["any warning up to 100 ms"])
    lines += ["", "Detected with other limits for the shortest warning, and with no longest warning:", "",
              "| Alarm | " + " | ".join(f"{s} ms" for s in shortest) + " | no longest warning |",
              "|---" * (len(shortest) + 2) + "|"]
    lines += [f"| {name} | " + " | ".join(
        percent(r[name]["any warning up to 100 ms"][s]["detection_rate"]) for s in shortest)
        + f" | {percent(r[name]['no upper limit']['detection_rate'])} |" for name in AI_MODELS + SIMPLE_ALARMS]
    lines += ["", f"Against the best simple alarm ({p5['best simple alarm']}), in percentage points:", "",
              "| Model | Detection | False alarms | Useful | Reliable | Looks ahead | Trained on shuffled answers |",
              "|---|---|---|---|---|---|---|"]
    for name in AI_MODELS:
        a, s = r[name]["against best simple alarm"], r[name]["shuffled answers"]
        lines.append(f"| {name} | {_points(a['detection'])} | {_points(a['false_alarms'])} "
                     f"| {'yes' if a['useful'] else 'no'} | {'yes' if a['reliable'] else 'no'} "
                     f"| {'YES' if r[name]['checks']['looks ahead'] else 'no'} | {percent(s['detection_rate'])} detected |")
    lines += ["", f"Looks ahead: checked by replaying {r[AI_MODELS[0]]['checks']['replayed discharges']} of the "
              f"{p5['discharges']['test']['disruptive'] + p5['discharges']['test']['normal']} test discharges, "
              "one millisecond at a time."]
    lines += ["", "Trained again with other random seeds (detected / false alarms):", ""]
    lines += [f"- {name}: " + ", ".join(
        f"{percent(s['detection_rate'])} / {percent(s['false_alarm_rate'])}" for s in r[name]["other seeds"])
        for name in AI_MODELS]
    if p6:
        lines += ["", "## Phase 6: sensor failures", "",
                  "Change in detection / false alarms in percentage points. **Bold**: does harm by the "
                  "rule in the plan."]
        for before in (False, True):
            lines += ["", "### " + (f"Starting {lead} before the disruption" if before else "Whole discharge")]
            for m in AI_MODELS:
                lines += ["", f"{m} (no failure: {percent(p6['clean'][m]['detection_rate'])} detected, "
                              f"{percent(p6['clean'][m]['false_alarm_rate'])} false alarms)", "",
                          "| Sensors | " + " | ".join(FAULTS) + " |", "|---" * (len(FAULTS) + 1) + "|"]
                rows: dict = {}
                for case in p6["cases"]:
                    if case["just_before"] == before:
                        x = case["models"][m]
                        text = (f"{_signed(x['change']['detection']['change'])} / "
                                f"{_signed(x['change']['false_alarms']['change'])}")
                        rows.setdefault(name_of(case["groups"]), {})[case["fault"]] = (
                            f"**{text}**" if x["harm"] else text)
                lines += [f"| {g} | " + " | ".join(row[f] for f in FAULTS) + " |" for g, row in rows.items()]
    if without:
        lines += ["", "### Extra check: boosted trees that never had a sensor group", "",
                  "Trained and tested without it. Changes in percentage points, with 95% intervals.", "",
                  "| Never had | Detected | False alarms | Change in detection | Change in false alarms |",
                  "|---|---|---|---|---|"]
        lines += [f"| {g} | {percent(x['detection_rate'])} | {percent(x['false_alarm_rate'])} "
                  f"| {_points(x['change']['detection'])} | {_points(x['change']['false_alarms'])} |"
                  for g, x in without["groups"].items()]
    if p7:
        methods = list(p7["cases"][0]["methods"])
        lines += ["", "## Phase 7: recovering lost readings", "",
                  "Detected / false alarms. **Bold**: works by the rule in the plan. "
                  "Error is in standard deviations of the signal."]
        for m in AI_MODELS:
            clean = p7["clean"][m]
            lines += ["", f"### {m}", "", f"No failure: {percent(clean['detection_rate'])} / "
                      f"{percent(clean['false_alarm_rate'])}", "",
                      "| Failure | " + " | ".join(methods) + " |", "|---" * (len(methods) + 1) + "|"]
            for case in p7["cases"]:
                cells = []
                for method in methods:
                    x = case["methods"][method]["models"][m]
                    text = f"{percent(x['detection_rate'])} / {percent(x['false_alarm_rate'])}"
                    cells.append(f"**{text}**" if x["works"] else text)
                when = f"last {lead}" if case["just_before"] else "whole discharge"
                lines.append(f"| {case['fault']}, {name_of(case['groups'])}, {when} | " + " | ".join(cells) + " |")
        measured = [n for n in methods if "error" in p7["cases"][0]["methods"][n]]
        lines += ["", f"No recovery method uses later readings, checked by replaying "
                  f"{p7['replayed discharges']} test discharges with each." if not any(
                      p7["looks ahead"].values()) else "A recovery method uses later readings: see the top."]
        lines += ["", "### How close the filled-in readings are", "",
                  "| Failure | " + " | ".join(measured) + " |", "|---" * (len(measured) + 1) + "|"]
        for case in p7["cases"]:
            when = f"last {lead}" if case["just_before"] else "whole discharge"
            lines.append(f"| {case['fault']}, {name_of(case['groups'])}, {when} | " + " | ".join(
                f"{case['methods'][n]['error']:.2f}" for n in measured) + " |")
    if p9:
        lines += phase9_lines(p9, lead)
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _for_dashboard(p9: dict | None) -> dict | None:
    """Only what the page shows: the full file would double its size."""
    if p9 is None:
        return None
    cases = [{"failure": failure_name(c), "groups": c["groups"], "just_before": c["just_before"],
              "ways": {way: {"found": None if "found" not in e or not e["broken groups"]
                             else e["found in time"] / e["broken groups"],
                             "models": {m: [x["detection_rate"], x["false_alarm_rate"], x["harm"]]
                                        for m, x in e["models"].items()}}
                       for way, e in c["ways"].items()}}
             for c in p9["cases"] if c["part"] == "test"]
    return {**{k: p9[k] for k in ("main detector", "claims", "totals", "clean")}, "cases": cases}


def _embedded(data) -> str:
    return json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")


def build(config_path) -> None:
    config = json.loads(Path(config_path).read_text())
    folder = ROOT / "results" / config["name"]
    run = run_id(ROOT / "models" / config["name"], config)

    def result(name):
        found = _read(folder / f"{name}.json")
        if found is not None and found.get("run") != run:
            raise OtherRun(f"{name}.json was made with other settings, data or models. "
                           f"Run it again: python -m realdata {name} {config_path}")
        return found
    p5, p6, p7, p9, without = (result(p) for p in ("phase5", "phase6", "phase7", "phase9", "without"))
    if p5 is None:
        raise SystemExit("Run phase5 first.")
    write_report(folder, p5, p6, p7, without, p9)
    shown = _read(folder / "examples.json")
    if not isinstance(shown, dict) or shown.get("run") != run:
        shown = {"run": run, "discharges": examples(Bench.open(config_path))}
        (folder / "examples.json").write_text(json.dumps(shown))
    data = {"phase5": p5, "phase6": p6, "phase7": p7, "phase9": _for_dashboard(p9), "examples": shown["discharges"],
            "failed": failed_checks(p5, p7, p9), "groups": list(GROUPS)}
    page = (Path(__file__).with_name("dashboard.html")).read_text(encoding="utf-8")
    page = page.replace("/*DATA*/null", _embedded(data))
    # reproduction/ is optional. With it dashboard.html gets one more part, and web-page.html does not.
    part, study = ROOT / "reproduction" / "dashboard-part.html", _read(ROOT / "results" / "published.json")
    pages = {"dashboard.html": ""}
    if part.exists() and study is not None:
        pages = {"dashboard.html": part.read_text(encoding="utf-8").replace("/*STUDY*/null", _embedded(study)),
                 "web-page.html": ""}
    for name, more in pages.items():
        (folder / name).write_text(page.replace("<!--MORE-->", more), encoding="utf-8")
    print("wrote report.md and", " and ".join(pages), "in", folder)
