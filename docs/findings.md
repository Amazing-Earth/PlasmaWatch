# What PlasmaWatch found

27 December 2026, corrected and run again after reviews by two other AIs. Every number comes from
`results/main/report.md`.
The success criteria were written down before any AI was trained (`phase-5-to-7-plan.md`).

A *discharge* is one run of the machine. A *disruption* is the sudden loss of its plasma.

## The answers

1. **Can AI warn of disruptions in time? Sometimes.** The best of three AI models warned 30 to
   100 ms ahead for 26% of 635 real disruptions (95% interval 23 to 30%), with false alarms in
   13% of 143 normal discharges (8 to 19%).
2. **Is that better than no AI? Yes.** The best simple alarm caught 1%.
3. **Is it reliable? No.** The bar was 90% caught with at most 10% false alarms.
4. **Does it survive sensor failures? Often not.** 147 of 390 combinations of failure and AI
   model did harm.
5. **Can lost readings be recovered? Often.** A small AI that fills in lost readings won back
   enough in 14 of the 22 cases where something was lost. Zeros did so in 1.
6. **Can it notice a broken sensor by itself? Mostly.** For noisy and frozen sensors, a small AI that
   notices them cut the harmful cases from 96 to 15. Being told at once would leave 14.

## Phase 5: the improved evaluation

| Alarm | In time | False alarms |
|---|---|---|
| Boosted trees | 26% | 13% |
| Recurrent network | 22% | 14% |
| Logistic regression | 12% | 13% |
| Best simple alarm (random) | 1% | 10% |

- **Most warnings come too late.** The boosted trees did sound an alarm before 89% of the
  disruptions, but for 59% it was less than 30 ms before. If 10 ms were enough, they would catch
  38%.
- Training again with other random seeds gave 24 to 26% for the boosted trees and 17 to 22% for
  the recurrent network. The 26% is the best of three, though it was the version chosen in advance.
- The false alarm rates came out at 13 to 14%, not the 10% they were set to. That is within chance
  for this few normal discharges.

## Phase 6: sensor failures

How often each failure did harm, out of 78 combinations each:

| Failure | Harm | How |
|---|---|---|
| Noisy | 64 | Many more false alarms |
| Frozen | 32 | Mostly missed disruptions |
| Dead (filled with averages) | 23 | Mostly missed disruptions |
| Intermittent | 21 | Mostly false alarms |
| Delayed by 20 ms | 7 | Little effect |

- **The magnet currents matter most.** When they died, the boosted trees caught almost nothing
  (from 26% to 0%). The field probes come second (to 16%).
- **But no sensor group is needed.** Boosted trees that never had the magnet currents, not even in
  training, still caught 18%. For every other group the loss was less than 4 points. So the harm
  comes from an AI relying on a sensor, not from missing information. This was an extra check,
  added after the plan.
- **A noisy sensor is worse than a dead one**, because nothing marks it as broken.
- More detections after a failure are no gain. False alarms rise with them: the alarm just goes
  off more often. It shows most in failures that start 100 ms before the disruption, because an
  alarm set off by the failure itself then counts as in time.

## Phase 7: recovery

"Works" means that at least half of the lost detection comes back and false alarms rise by at
most 5 points. In 22 cases a failure cost at least 5 points of detection to begin with.

| Lost readings replaced by | Works | Highest false alarm rate, dead sensors |
|---|---|---|
| AI reconstruction | 14 of 22 | 20% |
| Linear estimate from the other sensors | 9 of 22 | 20% |
| Averages, with an AI trained on failures | 2 of 22 | 20% |
| Last reading | 3 of 22 | 68% |
| Zeros | 1 of 22 | 82% |
| Averages | starting point | 72% |

- **For sensors that drop out for a few milliseconds, the last reading is best.** Its
  typical error is 0.4, against 0.6 for the AI reconstruction, and it never added 5 points of
  false alarms.
- **For sensors that stay dead, the last reading and zeros are the worst choices** and can set
  off most of the false alarms.
- Training the AI with failures in it helped less than expected.

## Phase 9: noticing broken sensors by itself

Added after the first eight phases. Nobody says which sensor is noisy or frozen. A detector has to
notice, and the AI reconstruction then fills in that sensor. The plan and the limits for success were
fixed before any test result (`phase-9-plan.md`).

| | Nothing done | Simple rules | Small AI | Told at once |
|---|---|---|---|---|
| Harmful cases, of 156 | 96 | 23 | **15** | 14 |
| Noisy sensors noticed within 20 ms | | 72% | 95% | |
| Frozen sensors noticed within 20 ms | | 89% | 95% | |

- **The small AI reached all three goals.** It finds broken sensors, does no harm when all of them
  work, and leaves almost as little damage as being told at once. It was chosen as the main detector on
  the validation discharges.
- **The simple rules also help a lot**, but miss noise in sensors that are always restless, such as the
  Mirnov coils and the radiated power.
- The small AI is weakest on noise in the radiated power (56% noticed within 20 ms) and the Mirnov
  coils (68%), and on frozen heating and gas readings (75%).
- With all sensors working, both detectors wrongly flag a sensor in 7% of the discharges. That hardly
  matters, because the filled-in readings are good: detection and false alarms got no worse by more
  than a point.
- When one sensor breaks, the small AI sometimes flags a working one too: in 13% of the discharges
  for the worst of these failures, against 7% for the rules.
- **It has a clear blind spot.** A frozen sensor that still trembles a little (0.02 standard
  deviations) was almost never noticed by the small AI, and only 31% of the time by the rules. With
  such sensors and weaker noise together, 65 harmful cases became 37 with the small AI and 24 with
  the rules.
- Sensors that are 20 ms late are not noticed either. They did little harm to begin with.
- What remains harmful is mostly not the detector's fault. Even when told at once, 14 cases stay
  harmful, because some readings, such as the density, cannot be filled in well enough.

## What this does not show

- One machine (MAST), small models with little tuning, one random selection of discharges.
- Of 5,025 discharges, 5,020 had a plasma current on record and 4,248 were used. 741 had an unclear
  ending and may be the hard ones. The other 31 left out were too small or had no planned current.
- All sensor failures were made on the computer. The small AI of Phase 9 was trained on the same two
  kinds it was tested on. Sensors that break in another way may go unnoticed, as the trembling ones do.
- With this many comparisons, some of the small effects are chance.

## Best next step

Close the blind spot of Phase 9: compare each sensor with what the other sensors say it should read.
That could also catch sensors that tremble, lag, drift or read too high, which look normal on their
own.
