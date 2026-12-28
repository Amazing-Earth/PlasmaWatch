# Plan for Phases 5 to 7, written before seeing any results

Fixed on 27 December 2026, before any predictor was trained. Anything changed later is
listed at the bottom, with the reason.

## Data

- Real MAST discharges from the public TokaMark store: all 1,110 test and 1,115 validation
  discharges of its official split, plus 2,500 picked at random from its training part.
- Readings are reduced to one value per millisecond. Each value uses only samples taken up
  to that moment.
- 19 signals: 18 measurements in 10 sensor groups, plus the planned plasma current. The
  plan is an input, not a sensor, so it never fails.

## Which discharges disrupted, and when

Decided from the measured plasma current with a fixed rule:

- **Disruptive**: the current falls from 70% to 20% of its peak within 5 ms. The disruption
  time is when that fall begins (last moment at 90% of the level 5 to 10 ms earlier).
- **Normal**: the same fall takes 15 ms or more, and no 2 ms contains a loss above 25%.
- **Unclear** or too short: left out of the scores, and counted in the report.

Checked against records the rule never saw: the operators' notes and the end time in the
MAST database.

## Splitting

By experiment day: 60% of days for training, 20% for choosing settings (validation), 20%
for the final test. Discharges from one day are often near copies of each other, so a day
is never shared between parts.

## Scoring

- The Phase 2 engine, unchanged. The first alarm decides.
- Shortest useful warning: **30 ms**. Source: "Present guidance for the minimum required
  warning time for successful disruption mitigation on ITER is about 30 milliseconds"
  (Kates-Harbeck and others, Nature 568, 526, 2019). Also shown for 5, 10, 20 and 50 ms.
- Longest accepted warning: **100 ms**. This one is my choice, not a sourced value: MAST
  discharges last about 0.3 to 0.5 s, so an earlier alarm says little about when. The same
  table also shows results with no upper limit, which is how most papers count.
- Scoring starts when the *planned* current passes 200 kA and stops at the disruption, or
  at the end of the plasma in a normal discharge.

## Alarm threshold

The lowest threshold that gives false alarms in at most 10% of normal **validation**
discharges. Never adjusted on test discharges.

## Predictors

Three AI models: logistic regression, boosted trees and a small recurrent neural network.
They are trained to say whether a disruption comes within 100 ms.

Four simple alarms to beat, each tuned by the same rule:

1. always on
2. a clock that fires at a fixed time
3. random
4. the gap between the planned and the measured current

## What counts as success

| Claim | Needed |
|---|---|
| The AI is **useful** | Beats the best simple alarm on detection in the test set, with the 95% interval of the difference above zero |
| The AI is **reliable** | At least 90% detected with at most 10% false alarms |
| A sensor fault **does harm** | Detection drops, or false alarms rise, by 5 points or more, with the 95% interval of the change excluding zero |
| A recovery method **works** | Wins back at least half of the lost detection, and false alarms end at most 5 points above the no-fault level |

Intervals: Wilson for single rates. For differences, resampling whole experiment days 2,000
times.

## Phase 6 faults (test discharges only)

Dead, frozen, noisy (extra noise of one standard deviation), intermittent (half of all 5 ms
stretches lost) and delayed by 20 ms. Each for one sensor group at a time, then for several
groups at once. A fault "just before the disruption" starts 100 ms before it. In normal
discharges it starts at a random moment, so that the fault itself does not give the answer
away.

A lost reading is replaced by its training average unless a recovery method says otherwise.

## Phase 7 recovery methods

Zeros, training averages, last value, estimate from the other sensors (linear), AI
reconstruction (neural network), and one addition: training the predictor with faults in it.

## Checks that must pass before any result counts

- No predictor uses the future (replayed one sample at a time).
- A predictor trained on shuffled labels shows no skill.

## Changes after this plan was fixed

After Phase 6, an extra check was added: boosted trees trained without each sensor group in turn.
It is not used for any of the claims above.

After an outside review of the code on 27 December 2026, mistakes were corrected and everything was
run again. The rules, limits and settings above stayed the same.

The others were made on 27 December 2026 before any predictor was trained:

- 2,800 training discharges were downloaded, not 2,500 (a counting slip in the script).
- 18 signals, not 19: the current in magnet coil P6 is missing from almost all discharges. That
  leaves 17 measurements in the same 10 sensor groups, plus the planned current.
- Some discharges have no date in the MAST database. They get the date of their neighbours when
  the dated discharges before and after agree. The others are used for training only.
- Discharges with no planned current on record are left out and counted, because scoring starts
  from the planned current.
