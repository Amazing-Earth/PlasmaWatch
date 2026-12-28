"""Get the readings of about 5,000 real MAST discharges and label each one.

Passing them on needs a credit and the same licence. See docs/licences.md.
"""

from __future__ import annotations

import csv
import io
import os
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests

from .discharges import DOWNLOAD_FAILED
from .labels import UNCLEAR, label
from .signals import reduce_discharge
from .store import Store

SPLITS = ("https://raw.githubusercontent.com/UKAEA-IBM-STFC-Fusion-FMs/tokamark/"
          "976e156/src/tokamark/metadata/TokaMark_data_splits.csv")
DATABASE = "https://s3.echo.stfc.ac.uk/mast/fairmast-meta/l1_shots.parquet"
FROM_TRAINING = 2800


def choose_discharges() -> list[int]:
    """All test and validation discharges of TokaMark's list, and some of its training ones."""
    rows = list(csv.DictReader(io.StringIO(requests.get(SPLITS, timeout=60).text)))
    def part(name):
        return [int(r["shot_id"]) for r in rows if r[name].lower() == "true"]
    training = part("train")
    random.Random(0).shuffle(training)
    return part("test") + part("val") + training[:FROM_TRAINING]


def experiment_days(discharges) -> dict[int, str]:
    """The day of each discharge, or "" if it cannot be known."""
    import pandas
    table = pandas.read_parquet(io.BytesIO(requests.get(DATABASE, timeout=300).content),
                                columns=["shot_id", "shot_experiment_date"])
    dated = table.dropna().drop_duplicates("shot_id").sort_values("shot_id")
    numbers = dated.shot_id.to_numpy()
    days = [str(d)[:10] for d in dated.shot_experiment_date]
    out = {}
    for n in discharges:
        k = int(np.searchsorted(numbers, n))
        if k < len(numbers) and numbers[k] == n:
            out[n] = days[k]
        else:  # not on record: only certain if the neighbours on both sides agree
            same = 0 < k < len(numbers) and days[k - 1] == days[k]
            out[n] = days[k] if same else ""
    return out


def download(folder: Path, workers: int = 32) -> None:
    (folder / "readings").mkdir(parents=True, exist_ok=True)
    discharges = choose_discharges()
    days = experiment_days(discharges)

    def one(number: int):
        path = folder / "readings" / f"{number}.npz"
        try:
            store = Store(number)
            times, current = store.read("summary/time"), store.read("summary/ip")
            if times is None or current is None:
                return number, {"kind": UNCLEAR, "why": "no plasma current on record"}
            found = label(times, current)
            if not path.exists():
                times, readings = reduce_discharge(number)
                with open(path.with_suffix(".part"), "wb") as file:
                    np.savez(file, t=times, x=readings)
                os.replace(file.name, path)
            return number, found
        except FileNotFoundError:
            return number, {"kind": "not in the store"}
        except (ValueError, RuntimeError, requests.RequestException) as problem:
            print("failed", number, problem, flush=True)
            return number, {"kind": DOWNLOAD_FAILED}

    # Every discharge gets a row, also the ones that failed. The old list stays until the new one
    # is complete.
    new, failed = folder / "labels.csv.part", 0
    with open(new, "w", newline="") as file, ThreadPoolExecutor(workers) as pool:
        table = csv.writer(file)
        table.writerow(["discharge", "day", "kind", "disruption", "end", "why"])
        for done, (number, found) in enumerate(pool.map(one, discharges), 1):
            failed += found["kind"] == DOWNLOAD_FAILED
            table.writerow([number, days[number], found["kind"],
                            *(round(found[k], 6) if k in found else "" for k in ("disruption", "end")),
                            found.get("why", "")])
            if done % 100 == 0:
                print(f"{done}/{len(discharges)}", flush=True)
    os.replace(new, folder / "labels.csv")
    if failed:
        print(f"{failed} discharges failed. Run the same command again before training: it only gets "
              "the readings that are missing.")
