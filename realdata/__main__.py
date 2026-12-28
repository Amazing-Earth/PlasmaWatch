"""Run the real-data experiments:  python -m realdata <step> [configs/main.json]

Steps, in order:
  download   get the readings from the public store and label each discharge (slow, once)
  train      train every predictor and the two networks for broken sensors (slow, once)
  phase5     improved evaluation
  phase6     equipment failures
  phase7     recovery methods
  phase9     noticing broken sensors
  without    extra check: boosted trees that never had one of the sensor groups
  report     build the report and the dashboard
"""

import json
import sys
from pathlib import Path

from .bench import ROOT, Bench


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    step, path = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ROOT / "configs" / "main.json"
    if step == "download":
        from .download import download
        download(ROOT / json.loads(Path(path).read_text())["data"])
        return 0
    if step == "report":
        from .report import build
        build(path)
        return 0
    from . import experiment
    bench = Bench.open(path)
    if step == "train":
        # python -m realdata train configs/main.json 0 3  trains every third job, from the first
        first, of = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 1)
        for job in experiment.training_jobs(bench.config)[first::of]:
            print("training", *job, flush=True)
            if job == ("network estimate",):
                bench.train_network_estimate()
            elif job == ("watcher",):
                bench.train_watcher()
            else:
                bench.train(*job)
    elif step == "without":
        experiment.without_each_group(bench)
    elif step in ("phase5", "phase6", "phase7", "phase9"):
        getattr(experiment, step)(bench)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
