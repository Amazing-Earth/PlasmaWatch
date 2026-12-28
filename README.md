<p align="center">
  <a href="https://github.com/Amazing-Earth"><img src="https://img.shields.io/badge/By-Amazing--Earth-F59E0B?style=for-the-badge&labelColor=0b0f19" alt="By Amazing-Earth" /></a>
  <img src="https://img.shields.io/badge/Python-3.10+-22D3EE?style=for-the-badge&labelColor=0b0f19" alt="Python 3.10 or newer" />
  <a href="#licences"><img src="https://img.shields.io/badge/Licence-GPL--3.0-8B5CF6?style=for-the-badge&labelColor=0b0f19" alt="Licence: GPL-3.0" /></a>
</p>

# PlasmaWatch

**Can AI warn that a fusion machine is about to lose its plasma? And does it still work when sensors break?**

Fusion machines try to make energy the way the sun does. They hold extremely hot gas, called plasma, in place with magnets. Sometimes the plasma suddenly escapes. That is a *disruption*, and it can damage the machine, so scientists want AI to warn them just before it happens.

That AI depends on sensors, and sensors break. PlasmaWatch tests how much its warnings can be trusted, on recordings of about 5,000 real runs of [MAST](https://en.wikipedia.org/wiki/Mega_Ampere_Spherical_Tokamak), a fusion machine in the UK.

![The dashboard: how many disruptions each alarm caught in time, and how often it gave a false alarm](docs/images/dashboard.png)

## What came out

| Question | Answer |
|---|---|
| Can AI warn in time? | **Sometimes.** The best of three AI models warned 30 to 100 ms ahead for 26% of 635 real disruptions, with false alarms in 13% of normal runs |
| Is that better than no AI? | **Yes.** The best simple alarm caught 1% |
| Is it reliable enough? | **No.** The goal was 90% caught with at most 10% false alarms |
| Does it cope with broken sensors? | **Often not.** 147 of 390 tested combinations of failure and AI model did harm |
| Can it notice a noisy or frozen sensor by itself? | **Mostly.** With a small extra AI for that, harmful cases fell from 96 to 15 of 156 |

The goals were written down before the results were known. More in [what PlasmaWatch found](docs/findings.md), and every number is in the [full report](results/main/report.md).

> [!NOTE]
> This is a hobby research project. The code was written with AI (Claude) and reviewed by two other AIs (Codex and Gemini). No fusion expert has checked the results yet. The sensor failures were made on the computer, and nothing here is meant for running a real machine.

## Start here

### See the results (nothing to install)

1. Click the green **Code** button at the top of this page, then **Download ZIP**.
2. Right-click the ZIP file and choose **Extract All**.
3. Open the extracted folder and double-click **`index.html`**.

The dashboard opens in your browser and works without internet. You can step through single runs, break sensors with a button, and compare the AI models.

![Broken sensors: what happens when nothing is done, and what happens when the program notices them by itself](docs/images/broken-sensors.png)

### Run the simulated laboratory (a few seconds)

This part makes up its own data, and catches wrong ways of judging such an AI. It needs [Python](https://www.python.org/downloads/) 3.10 or newer and nothing else.

1. Open the extracted folder in File Explorer.
2. Click the address bar, type `cmd` and press Enter.
3. Type this and press Enter:

```
python -m plasmawatch
```

It should end with `RESULT: everything passed`. If Windows can't find `python`, try `py -m plasmawatch`.

To run the tests, type `python -m unittest`. Tests that need extra packages are skipped if those are missing.

### Run the real experiments again (a few hours)

This needs 1 to 3 GB of packages, a 250 MB download of measurements, and no graphics card. In the same window:

```
python -m pip install -r requirements.txt
python -m realdata download    # 30 to 60 minutes, once
python -m realdata phase5      # compare the AI models
python -m realdata phase6      # break the sensors
python -m realdata phase7      # fill in lost readings
python -m realdata phase9      # notice broken sensors by itself, about 15 minutes
python -m realdata without     # train without each sensor group
python -m realdata report      # write the report and the dashboard
```

The trained models are included. To train them yourself, copy `configs/main.json`, change its `name`, and give the new file as the last word of each command, starting with `python -m realdata train configs/your-file.json` (about 1 hour).

If a download failed, run it again. The program refuses data that differs from what the models were trained on.

## How an alarm is judged

An AI gives a risk for every moment of a run. The first risk that reaches the alarm level sets off the alarm, and that decision is final.

| What happened | Result |
|---|---|
| Disruption, alarm 30 to 100 ms before it | caught in time |
| Disruption, alarm earlier than that | too early, counts as missed |
| Disruption, alarm later than that | too late, counts as missed |
| Disruption, no alarm | missed |
| Normal run, any alarm | false alarm |

"Too early" exists because an alarm that is always on would otherwise look perfect. Why 30 and 100 ms: see the [plan](docs/phase-5-to-7-plan.md).

To keep the test fair, runs from the same day never appear in both training and test, alarm levels are never adjusted on the test runs, and a replay checks that no AI uses readings from the future.

## What is where

| Folder or file | Contents |
|---|---|
| `index.html` | Opens the dashboard |
| `results/main/` | Dashboard, report and all numbers |
| `docs/` | Findings, and the plans that were written before the results |
| `plasmawatch/` | The simulated laboratory: a scoring engine, 24 cases worked out by hand, and 16 methods that are wrong on purpose |
| `realdata/` | The experiments on real runs: download, AI models, sensor failures, recovery and report |
| `models/main/` | The trained AI models |
| `configs/` | Settings of the experiments |
| `tests/` | Automatic tests |

The work was done in phases, and the files use their numbers: 1 and 2 are the laboratory, 5 compares the AI models, 6 breaks sensors, 7 fills in lost readings, 8 is the dashboard, and 9 notices broken sensors. Phases 3 and 4 were background research and are not included.

To test your own way of judging an AI, write a function that takes `(list of Predictions, Rules)` and returns a `Report`, then call `plasmawatch.lab.examine(your_method)`.

## Limits

- One machine, which closed in 2013. The results say nothing certain about other machines.
- Small AI models with little tuning. Better ones may do better.
- A frozen sensor that still trembles a little goes unnoticed, and so does one that reports late.
- Nobody has repeated the experiments independently from the raw measurements yet.

## Licences

- **Code:** [GPL-3.0](LICENSE). Free to use, change and share under the same licence.
- **Measurements, and what was made from them** (`results/` and `models/`, and the pictures in `docs/images/`): [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Measurements: MAST tokamak, UK Atomic Energy Authority (UKAEA), from the [FAIR-MAST](https://github.com/ukaea/fair-mast) archive and [TokaMark](https://github.com/UKAEA-IBM-STFC-Fusion-FMs/tokamark). They were reduced to one value per millisecond, and sensors were broken on purpose. UKAEA has not made or approved this project.
