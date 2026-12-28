"""What the saved models were trained on, so that they are never scored on it by accident.

The days are divided at random. With one day more or less on file the division would come out
differently, and days a model was trained on could end up in its test. So the division is saved
next to the models, and other data is refused.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np

from .signals import SIGNALS

NAME = "trained-on.json"
FORMAT = 2  # 1 had no checksums of the readings


class OtherData(Exception):
    """The readings on this computer are not the ones the saved models were trained on."""


def write_whole(path: Path, text: str) -> None:
    """Never leaves half a file behind."""
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def checksum(discharge) -> str:
    """Of every time and reading that is used, also those before scoring starts. The same on every
    computer: fixed number formats, one kind of missing reading and one kind of zero."""
    readings = np.where(np.isnan(discharge.readings), np.nan, discharge.readings) + 0.0
    found = hashlib.sha256(repr(readings.shape).encode())
    found.update(np.asarray(discharge.times, "<f8").tobytes())
    found.update(np.asarray(readings, "<f4").tobytes())
    return found.hexdigest()[:16]


def describe(config: dict, parts: dict, scale, horizon: float) -> dict:
    return {
        "format": FORMAT,
        "settings": {"shares": config["shares"], "split_seed": config["split_seed"],
                     "horizon": horizon, "signals": list(SIGNALS)},
        "scale": {"mean": scale.mean.tolist(), "spread": scale.spread.tolist()},
        "discharges": {part: {d.id: [d.day, d.disruption_time, len(d.times), d.start, checksum(d)]
                              for d in shots} for part, shots in parts.items()}}


def differences(saved: dict, now: dict) -> list[str]:
    """What is different, in words. Empty if the models fit the data."""
    if saved.get("format") != now["format"]:
        return [f"their {NAME} comes from an older version, without checksums of the readings"]
    out = [f"the setting '{name}' was {value!r} and is now {now['settings'].get(name)!r}"
           for name, value in saved["settings"].items() if now["settings"].get(name) != value]
    before, after = ({i: (part, facts) for part, shots in side["discharges"].items()
                      for i, facts in shots.items()} for side in (saved, now))

    def count(ids, what):
        if ids:
            out.append(f"{len(ids)} {what}, for example {min(ids)}")
    count(before.keys() - after.keys(), "discharges are missing")
    count(after.keys() - before.keys(), "discharges are new")
    both = before.keys() & after.keys()
    count({i for i in both if before[i][0] == "train" != after[i][0]},
          "training discharges would now be used for choosing thresholds or testing")
    count({i for i in both if before[i][0] != after[i][0] and before[i][0] != "train"},
          "other discharges moved to another part")
    count({i for i in both if before[i][1][:-1] != after[i][1][:-1]},
          "discharges have another day, label or length")
    count({i for i in both if before[i][1][-1] != after[i][1][-1]}, "discharges have other readings")
    if not out and not all(np.allclose(saved["scale"][k], now["scale"][k], rtol=1e-5, atol=0)
                           for k in ("mean", "spread")):
        out.append("the scale of the readings comes out differently")
    return out


def check(folder: Path, now: dict) -> None:
    """Refuse to use saved models with other data than their own."""
    path = folder / NAME
    if not path.exists():
        if any(folder.glob("*.pt")):
            raise OtherData(f"{folder} has models but no {NAME}, so nobody knows what they were "
                            "trained on. Delete the models and train again.")
        return
    problems = differences(json.loads(path.read_text(encoding="utf-8")), now)
    if problems:
        raise OtherData(
            f"The models in {folder} do not fit the data: " + "; ".join(problems) + ". If a download "
            "failed, run it again. Otherwise give the settings file a new name and train new models.")


def save(folder: Path, now: dict) -> None:
    if not (folder / NAME).exists():
        write_whole(folder / NAME, json.dumps(now))


def run_id(folder: Path, config: dict) -> str:
    """Changes when the settings, the data or any trained model changes. Every result file
    carries it, so that results of different runs are never put in one report."""
    if not (folder / NAME).exists():
        raise OtherData(f"{folder} has no trained models. Run: python -m realdata train")
    found = hashlib.sha256(json.dumps(config, sort_keys=True).encode())
    for path in sorted([folder / NAME, *folder.glob("*.pt")]):
        found.update(path.name.encode() + path.read_bytes())
    return found.hexdigest()[:12]
