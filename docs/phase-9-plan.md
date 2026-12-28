# Plan for Phase 9, written before seeing any test result

**Noticing by itself that a sensor is noisy or frozen.** Fixed on 27 December 2026. Until then only
training discharges with working sensors had been looked at. Anything changed later is listed at the
bottom, with the reason.

## Why

In Phase 6, noisy and frozen sensors caused 96 of the 147 harmful cases. The recovery methods of Phase 7
cannot help there, because they have to be told which sensor is broken.

## How it works

1. A detector gives every sensor group a suspicion at every millisecond. It uses only present and
   past readings.
2. A group whose suspicion reaches the limit counts as lost for the rest of the discharge.
3. From then on its readings are filled in by the AI reconstruction, the best method of Phase 7.
4. The three AI models and their alarm levels stay exactly as they are.

Two detectors are compared:

- **Rules, no AI.** Noisy: the reading jumps about more than that sensor normally does (median over
  5 ms of the change of its slope). Frozen: the reading has not changed at all for longer than that
  sensor normally stays the same.
- **A small AI**, trained on training discharges in which sensors were made noisy or frozen. The noise
  in training has a random strength between 0.2 and 2 standard deviations.

The limit of each detector is the lowest one that wrongly flags a sensor in at most 5% of the
**validation** discharges with working sensors. The main detector is the one that leaves the fewest
harmful cases on **validation** discharges. The other one is reported as well.

## The test

The same noisy and frozen failures as in Phase 6, with the same random numbers: 13 choices of sensors,
for the whole discharge or from 100 ms before the disruption, for three AI models. That makes 156
combinations. Four ways are compared: doing nothing, both detectors, and being told at once which
sensors are broken. The last one shows the best that a detector could reach.

## What counts as success

| Claim | Needed |
|---|---|
| It **finds** broken sensors | At least 90% of the noisy and at least 90% of the frozen sensor groups flagged within 20 ms |
| It is **safe** | With all sensors working, detection falls by at most 2 points and false alarms rise by at most 2 points, for each AI model |
| It **helps** | At most half as many harmful cases as without it, by the unchanged Phase 6 rule |

A failure that changes no reading does not count for "finds". An example is freezing a sensor that was
never recorded.

## Also reported, without a claim

- Delayed sensors, which neither detector was made for.
- Harder failures: noise of 0.3 instead of 1 standard deviation, and frozen sensors that still tremble
  a little (0.02 standard deviations).
- The replay check: detector, filling in and prediction together never use a later reading.

## Changes after this plan was fixed

Made after trials on validation discharges and before any test result:

- If both detectors leave equally many harmful cases on validation, the rules are the main detector,
  because they are simpler.
- For "finds", a failure is left out if less than 20 ms of the discharge remain after it, or if the
  sensor had already been wrongly flagged before it broke.

Made after the test, because of a review, and followed by a new run:

- The limit of the small AI was rounded, so it wrongly flagged 45 validation discharges instead of the
  44 allowed. That is corrected. No result changed.
- A group that is flagged before it breaks now counts as a wrong flag.
