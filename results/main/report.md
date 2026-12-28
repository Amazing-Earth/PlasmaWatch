# PlasmaWatch results on real discharges

Made by `python -m realdata report`. Do not edit: change the settings and run it again.
What the numbers mean is in `docs/findings.md`.

## Discharges

| Part | Days | Disruptive | Normal |
|---|---|---|---|
| train | 359 | 2081 | 490 |
| validation | 119 | 760 | 139 |
| test | 119 | 635 | 143 |

Left out: 741 unclear (ends partly fast, partly slowly), 6 too small or short, 5 unclear (no plasma current on record), 25 no planned current on record.

## Phase 5: detection with an alarm 30 to 100 ms before the disruption

95% intervals in brackets.

| Alarm | Detected | False alarms | Too early | Too late | No alarm | Middle warning |
|---|---|---|---|---|---|---|
| logistic regression | 12% (10 to 15) | 13% (9 to 20) | 24 | 425 | 108 | 60 ms |
| boosted trees | 26% (23 to 30) | 13% (8 to 19) | 24 | 375 | 71 | 58 ms |
| recurrent network | 22% (19 to 25) | 14% (9 to 21) | 23 | 388 | 84 | 47 ms |
| always on | 1% (1 to 2) | 100% (97 to 100) | 628 | 0 | 0 | 94 ms |
| clock | 0% (0 to 1) | 10% (6 to 16) | 0 | 0 | 635 | none |
| random | 1% (1 to 2) | 10% (6 to 16) | 19 | 6 | 602 | 70 ms |
| current gap | 0% (0 to 1) | 5% (2 to 10) | 0 | 0 | 635 | none |

Detected with other limits for the shortest warning, and with no longest warning:

| Alarm | 5 ms | 10 ms | 20 ms | 50 ms | no longest warning |
|---|---|---|---|---|---|
| logistic regression | 26% | 21% | 16% | 8% | 16% |
| boosted trees | 44% | 38% | 31% | 17% | 30% |
| recurrent network | 40% | 33% | 27% | 10% | 26% |
| always on | 1% | 1% | 1% | 1% | 100% |
| clock | 0% | 0% | 0% | 0% | 0% |
| random | 2% | 2% | 1% | 1% | 4% |
| current gap | 0% | 0% | 0% | 0% | 0% |

Against the best simple alarm (random), in percentage points:

| Model | Detection | False alarms | Useful | Reliable | Looks ahead | Trained on shuffled answers |
|---|---|---|---|---|---|---|
| logistic regression | +11 (+7 to +15) | +3 (-5 to +12) | yes | no | no | 0% detected |
| boosted trees | +25 (+20 to +29) | +3 (-4 to +10) | yes | no | no | 1% detected |
| recurrent network | +21 (+17 to +25) | +4 (-3 to +12) | yes | no | no | 0% detected |

Looks ahead: checked by replaying 40 of the 778 test discharges, one millisecond at a time.

Trained again with other random seeds (detected / false alarms):

- logistic regression: 12% / 13%, 12% / 13%, 12% / 13%
- boosted trees: 26% / 13%, 26% / 9%, 24% / 10%
- recurrent network: 22% / 14%, 17% / 10%, 20% / 13%

## Phase 6: sensor failures

Change in detection / false alarms in percentage points. **Bold**: does harm by the rule in the plan.

### Whole discharge

logistic regression (no failure: 12% detected, 13% false alarms)

| Sensors | dead | frozen | noisy | intermittent | delayed |
|---|---|---|---|---|---|
| plasma current | +6 / +3 | **+21 / +41** | **+25 / +72** | **+11 / +10** | -1 / +1 |
| density | +1 / -1 | +3 / +1 | **+9 / +8** | +1 / +3 | -1 / 0 |
| D-alpha light | -1 / -6 | -1 / -5 | **+16 / +27** | +1 / +2 | -1 / -3 |
| soft X-rays | -1 / 0 | 0 / 0 | **+6 / +6** | 0 / 0 | 0 / -1 |
| saddle coils | -1 / -4 | 0 / -2 | **+14 / +25** | +1 / +4 | 0 / -3 |
| Mirnov coils | -3 / -1 | -5 / -3 | +2 / +4 | -1 / 0 | -1 / -1 |
| field probes | -4 / -3 | **-5 / -6** | **-3 / +80** | **+12 / +18** | -1 / -1 |
| magnet currents | **-12 / +59** | **-12 / -13** | **-9 / +87** | **-6 / +74** | **-2 / +13** |
| radiated power | -1 / -3 | -2 / -4 | +1 / +3 | -1 / -2 | 0 / -2 |
| heating and gas | 0 / 0 | +2 / +3 | **+12 / +17** | +1 / +3 | 0 / 0 |
| 2 random groups | -4 / +4 | 0 / +1 | **+10 / +52** | **+5 / +22** | -2 / +2 |
| 3 random groups | **-5 / +13** | -2 / +4 | **+7 / +64** | **+5 / +26** | -2 / -1 |
| 5 random groups | **-7 / +17** | -2 / +1 | **-2 / +85** | **+2 / +41** | -1 / +2 |

boosted trees (no failure: 26% detected, 13% false alarms)

| Sensors | dead | frozen | noisy | intermittent | delayed |
|---|---|---|---|---|---|
| plasma current | 0 / -2 | **-7 / -9** | +7 / +1 | +2 / -1 | +1 / -2 |
| density | **-5 / -3** | **+14 / +34** | **+17 / +33** | +4 / +2 | -2 / -1 |
| D-alpha light | -1 / +1 | -2 / +1 | +2 / -1 | 0 / 0 | +1 / -2 |
| soft X-rays | -3 / -3 | 0 / +1 | **+10 / +15** | 0 / 0 | +1 / -1 |
| saddle coils | +2 / +1 | -3 / -4 | **+9 / +12** | +4 / +3 | -2 / -3 |
| Mirnov coils | 0 / -1 | -1 / -3 | +1 / +1 | 0 / 0 | -1 / -3 |
| field probes | **-10 / -8** | **-13 / -10** | **+16 / +26** | +2 / 0 | -1 / 0 |
| magnet currents | **-26 / -12** | **-26 / -13** | **0 / +71** | **+9 / +13** | -3 / +1 |
| radiated power | -3 / -3 | 0 / -1 | +3 / +3 | 0 / -1 | 0 / -2 |
| heating and gas | -3 / -1 | +2 / +3 | +2 / +4 | 0 / +2 | 0 / -1 |
| 2 random groups | **-10 / -6** | **-9 / +2** | **+9 / +37** | 0 / +4 | -2 / +1 |
| 3 random groups | **-13 / -6** | **-10 / +1** | **+9 / +45** | +5 / +5 | -2 / -3 |
| 5 random groups | **-20 / -10** | **-17 / +1** | **-1 / +71** | **+6 / +10** | -2 / -2 |

recurrent network (no failure: 22% detected, 14% false alarms)

| Sensors | dead | frozen | noisy | intermittent | delayed |
|---|---|---|---|---|---|
| plasma current | +5 / +3 | -3 / -3 | **+8 / +15** | +6 / +5 | 0 / 0 |
| density | -4 / +3 | **+16 / +53** | **+13 / +20** | **+3 / +8** | -3 / -1 |
| D-alpha light | 0 / +2 | **-6 / -2** | **+4 / +7** | +2 / +1 | -1 / -2 |
| soft X-rays | -3 / +2 | **-5 / -1** | **+3 / +8** | 0 / +5 | -1 / +1 |
| saddle coils | +1 / +6 | -5 / +5 | **+11 / +20** | **+3 / +8** | -2 / 0 |
| Mirnov coils | -2 / +3 | **-6 / -1** | **-6 / -3** | -2 / 0 | -1 / +1 |
| field probes | -5 / -4 | **-9 / -6** | **+7 / +11** | -1 / -1 | 0 / 0 |
| magnet currents | **-21 / -13** | **-22 / -14** | **+14 / +41** | **-12 / -4** | **-6 / +4** |
| radiated power | -4 / -4 | -3 / -5 | **+6 / +10** | -1 / +1 | -1 / 0 |
| heating and gas | -1 / +3 | **-5 / -2** | **0 / +8** | +1 / +3 | 0 / -1 |
| 2 random groups | **-6 / -3** | **-9 / +7** | **+9 / +25** | -2 / +3 | -4 / -1 |
| 3 random groups | **-8 / -1** | **-10 / +6** | **+14 / +29** | 0 / +4 | -4 / 0 |
| 5 random groups | **-13 / -7** | **-14 / +3** | **+12 / +39** | -3 / +1 | **-6 / +4** |

### Starting 100 ms before the disruption

logistic regression (no failure: 12% detected, 13% false alarms)

| Sensors | dead | frozen | noisy | intermittent | delayed |
|---|---|---|---|---|---|
| plasma current | +14 / +5 | +1 / +1 | **+64 / +59** | **+18 / +9** | -1 / +1 |
| density | +4 / 0 | 0 / -1 | **+9 / +8** | +4 / +3 | -1 / +1 |
| D-alpha light | -2 / -4 | -2 / -5 | **+20 / +17** | +2 / +1 | -1 / -3 |
| soft X-rays | 0 / 0 | 0 / -1 | **+6 / +7** | +1 / 0 | 0 / -1 |
| saddle coils | +3 / -3 | -1 / -3 | **+19 / +15** | +2 / +3 | -1 / -3 |
| Mirnov coils | -3 / 0 | 0 / -3 | +3 / +2 | -1 / 0 | 0 / 0 |
| field probes | **-5 / -1** | -3 / -1 | **+78 / +72** | **+15 / +13** | 0 / +1 |
| magnet currents | **-11 / +6** | **-6 / +9** | **+83 / +83** | **+3 / +37** | **-3 / +10** |
| radiated power | -1 / -3 | -1 / -3 | +4 / +3 | 0 / -2 | 0 / -1 |
| heating and gas | +1 / +1 | 0 / +1 | **+12 / +11** | +2 / +2 | 0 / 0 |
| 2 random groups | -1 / +1 | -2 / -1 | **+52 / +49** | **+8 / +19** | 0 / 0 |
| 3 random groups | -1 / +3 | -4 / -3 | **+65 / +59** | **+9 / +15** | -1 / 0 |
| 5 random groups | -3 / -4 | **-5 / 0** | **+79 / +77** | **+11 / +24** | -2 / -1 |

boosted trees (no failure: 26% detected, 13% false alarms)

| Sensors | dead | frozen | noisy | intermittent | delayed |
|---|---|---|---|---|---|
| plasma current | +2 / 0 | -1 / -1 | +9 / +2 | +4 / +1 | 0 / -1 |
| density | -3 / -1 | **-4 / +8** | **+28 / +20** | +5 / +4 | -2 / +1 |
| D-alpha light | -1 / +1 | -1 / -1 | +2 / +1 | +1 / +2 | +1 / -2 |
| soft X-rays | -4 / -2 | -2 / -1 | **+14 / +13** | 0 / +1 | +1 / -1 |
| saddle coils | +3 / +1 | -3 / -3 | **+16 / +9** | **+6 / +6** | -2 / -2 |
| Mirnov coils | 0 / -2 | 0 / -2 | +1 / +1 | 0 / +1 | -1 / -2 |
| field probes | **-11 / -6** | -4 / -4 | **+25 / +22** | +1 / +1 | -1 / 0 |
| magnet currents | **-26 / -8** | **-13 / -4** | **+58 / +66** | **+9 / +6** | -3 / +2 |
| radiated power | -3 / -3 | -2 / -2 | +4 / +3 | 0 / -1 | -1 / -1 |
| heating and gas | -2 / -1 | -1 / -1 | **+2 / +6** | 0 / 0 | -1 / 0 |
| 2 random groups | **-8 / 0** | **-8 / -1** | **+30 / +29** | +4 / +5 | -1 / -1 |
| 3 random groups | **-11 / -2** | **-9 / -4** | **+41 / +38** | +3 / +3 | -2 / -2 |
| 5 random groups | **-18 / -7** | **-14 / -4** | **+55 / +55** | +6 / +5 | **-5 / -5** |

recurrent network (no failure: 22% detected, 14% false alarms)

| Sensors | dead | frozen | noisy | intermittent | delayed |
|---|---|---|---|---|---|
| plasma current | +12 / +1 | -1 / +1 | **+8 / +8** | **+12 / +6** | 0 / -1 |
| density | 0 / +2 | **-5 / +10** | **+15 / +15** | +7 / +3 | -3 / -1 |
| D-alpha light | -1 / 0 | -2 / -2 | **+5 / +6** | +1 / +2 | -1 / -3 |
| soft X-rays | -2 / +1 | -5 / -1 | **+4 / +8** | 0 / +3 | -2 / 0 |
| saddle coils | +2 / +3 | -4 / -1 | **+16 / +15** | +3 / +4 | -3 / 0 |
| Mirnov coils | -2 / +3 | 0 / 0 | **-6 / -3** | -3 / +1 | -1 / 0 |
| field probes | **-6 / -2** | -3 / -1 | **+7 / +12** | -1 / 0 | -1 / +1 |
| magnet currents | **-22 / -8** | **-11 / -1** | **+31 / +28** | **-14 / -4** | **-6 / +4** |
| radiated power | -4 / -3 | -4 / -3 | **+7 / +8** | -1 / +1 | -1 / +1 |
| heating and gas | -1 / 0 | -1 / 0 | +1 / +3 | 0 / +1 | 0 / 0 |
| 2 random groups | -5 / -1 | **-6 / -2** | **+16 / +15** | +1 / +3 | -4 / +1 |
| 3 random groups | -4 / 0 | **-9 / -3** | **+23 / +22** | +2 / 0 | -5 / -1 |
| 5 random groups | **-9 / -3** | **-11 / -1** | **+34 / +29** | +1 / +3 | **-6 / -1** |

### Extra check: boosted trees that never had a sensor group

Trained and tested without it. Changes in percentage points, with 95% intervals.

| Never had | Detected | False alarms | Change in detection | Change in false alarms |
|---|---|---|---|---|
| plasma current | 27% | 10% | +1 (-1 to +2) | -2 (-6 to +1) |
| density | 24% | 15% | -2 (-4 to 0) | +2 (-2 to +6) |
| D-alpha light | 23% | 10% | -3 (-5 to -2) | -3 (-7 to +1) |
| soft X-rays | 24% | 10% | -2 (-3 to 0) | -3 (-6 to 0) |
| saddle coils | 23% | 8% | -3 (-5 to -1) | -5 (-9 to -2) |
| Mirnov coils | 25% | 10% | -1 (-2 to 0) | -3 (-6 to -1) |
| field probes | 27% | 11% | +1 (-1 to +3) | -1 (-6 to +3) |
| magnet currents | 18% | 10% | -8 (-10 to -5) | -2 (-7 to +3) |
| radiated power | 25% | 10% | -1 (-3 to +1) | -2 (-5 to +1) |
| heating and gas | 24% | 10% | -2 (-4 to 0) | -2 (-6 to +2) |

## Phase 7: recovering lost readings

Detected / false alarms. **Bold**: works by the rule in the plan. Error is in standard deviations of the signal.

### logistic regression

No failure: 12% / 13%

| Failure | zeros | averages | last value | linear | network | trained with faults |
|---|---|---|---|---|---|---|
| dead, plasma current, whole discharge | 36% / 59% | 19% / 16% | 34% / 56% | 12% / 13% | 12% / 10% | 10% / 18% |
| dead, density, whole discharge | 16% / 17% | 13% / 13% | 15% / 15% | 13% / 12% | 11% / 13% | 12% / 17% |
| dead, D-alpha light, whole discharge | 12% / 9% | 11% / 7% | 11% / 8% | 11% / 10% | 11% / 13% | 11% / 12% |
| dead, soft X-rays, whole discharge | 12% / 13% | 11% / 13% | 12% / 13% | 11% / 13% | 11% / 13% | 10% / 16% |
| dead, saddle coils, whole discharge | 10% / 8% | 12% / 9% | 12% / 10% | 10% / 9% | 11% / 14% | 12% / 13% |
| dead, Mirnov coils, whole discharge | 7% / 9% | 9% / 12% | 8% / 10% | 9% / 12% | 10% / 13% | 7% / 17% |
| dead, field probes, whole discharge | 6% / 6% | 8% / 10% | 7% / 8% | 12% / 13% | 10% / 13% | 5% / 17% |
| dead, magnet currents, whole discharge | 0% / 0% | 0% / 72% | 0% / 0% | **9% / 17%** | **13% / 14%** | 3% / 5% |
| dead, radiated power, whole discharge | 10% / 9% | 11% / 10% | 11% / 9% | 12% / 12% | 13% / 13% | 11% / 13% |
| dead, heating and gas, whole discharge | 14% / 17% | 12% / 13% | 14% / 16% | 15% / 15% | 12% / 14% | 12% / 16% |
| dead, 2 random groups, whole discharge | 11% / 16% | 9% / 17% | 11% / 17% | 9% / 13% | 10% / 14% | 6% / 8% |
| dead, 3 random groups, whole discharge | 10% / 19% | 7% / 26% | 9% / 17% | 10% / 12% | 9% / 11% | 5% / 9% |
| dead, 5 random groups, whole discharge | **12% / 17%** | 5% / 30% | **11% / 13%** | 7% / 14% | 8% / 13% | 1% / 6% |
| dead, plasma current, last 100 ms | 80% / 59% | 26% / 18% | 13% / 15% | 12% / 14% | 13% / 12% | 10% / 17% |
| dead, density, last 100 ms | 29% / 19% | 16% / 13% | 12% / 13% | 14% / 12% | 11% / 13% | 16% / 20% |
| dead, D-alpha light, last 100 ms | 11% / 10% | 11% / 9% | 10% / 9% | 11% / 12% | 12% / 13% | 10% / 13% |
| dead, soft X-rays, last 100 ms | 12% / 13% | 12% / 13% | 12% / 13% | 11% / 13% | 12% / 13% | 11% / 16% |
| dead, saddle coils, last 100 ms | 18% / 10% | 15% / 10% | 11% / 10% | 11% / 9% | 12% / 13% | 17% / 16% |
| dead, Mirnov coils, last 100 ms | 8% / 11% | 10% / 13% | 12% / 14% | 10% / 13% | 11% / 14% | 8% / 17% |
| dead, field probes, last 100 ms | 4% / 9% | 7% / 12% | 9% / 14% | **14% / 13%** | **13% / 15%** | 3% / 18% |
| dead, magnet currents, last 100 ms | 0% / 7% | 2% / 20% | 6% / 20% | 14% / 20% | 16% / 19% | 2% / 8% |
| dead, radiated power, last 100 ms | 9% / 9% | 11% / 10% | 12% / 10% | 12% / 12% | 13% / 13% | 11% / 14% |
| dead, heating and gas, last 100 ms | 15% / 17% | 14% / 15% | 12% / 14% | 15% / 15% | 13% / 14% | 15% / 17% |
| dead, 2 random groups, last 100 ms | 19% / 19% | 11% / 14% | 9% / 15% | 11% / 15% | 12% / 15% | 8% / 13% |
| dead, 3 random groups, last 100 ms | 20% / 22% | 12% / 16% | 8% / 15% | 14% / 15% | 15% / 14% | 8% / 13% |
| dead, 5 random groups, last 100 ms | 18% / 17% | 9% / 9% | 5% / 13% | 14% / 9% | 13% / 13% | 5% / 6% |
| intermittent, 2 random groups, whole discharge | 17% / 41% | 17% / 35% | 12% / 15% | 17% / 23% | 14% / 18% | 12% / 24% |
| intermittent, 3 random groups, whole discharge | 20% / 39% | 17% / 39% | 12% / 13% | 17% / 26% | 13% / 20% | 13% / 20% |
| intermittent, 5 random groups, whole discharge | 20% / 49% | 14% / 54% | 12% / 12% | 22% / 36% | 16% / 22% | 13% / 22% |
| intermittent, 2 random groups, last 100 ms | 35% / 30% | 20% / 32% | 12% / 12% | 18% / 20% | 14% / 17% | 14% / 20% |
| intermittent, 3 random groups, last 100 ms | 37% / 33% | 21% / 28% | 12% / 12% | 20% / 20% | 16% / 16% | 16% / 20% |
| intermittent, 5 random groups, last 100 ms | 36% / 38% | 23% / 38% | 11% / 12% | 24% / 27% | 20% / 21% | 16% / 21% |

### boosted trees

No failure: 26% / 13%

| Failure | zeros | averages | last value | linear | network | trained with faults |
|---|---|---|---|---|---|---|
| dead, plasma current, whole discharge | 18% / 3% | 26% / 10% | 19% / 3% | 26% / 13% | 27% / 13% | 23% / 11% |
| dead, density, whole discharge | 41% / 50% | 21% / 10% | 40% / 47% | 22% / 8% | 21% / 13% | 18% / 10% |
| dead, D-alpha light, whole discharge | 24% / 13% | 25% / 13% | 24% / 14% | 26% / 10% | 26% / 10% | 25% / 14% |
| dead, soft X-rays, whole discharge | 34% / 25% | 23% / 9% | 27% / 14% | 25% / 12% | 26% / 11% | 23% / 10% |
| dead, saddle coils, whole discharge | 20% / 6% | 28% / 14% | 23% / 9% | 26% / 17% | 25% / 15% | 24% / 9% |
| dead, Mirnov coils, whole discharge | 26% / 10% | 26% / 11% | 25% / 10% | 25% / 13% | 26% / 13% | 24% / 12% |
| dead, field probes, whole discharge | 11% / 2% | 16% / 5% | 13% / 2% | **21% / 8%** | **23% / 10%** | **21% / 9%** |
| dead, magnet currents, whole discharge | 0% / 0% | 0% / 1% | 0% / 0% | 13% / 10% | 24% / 20% | 12% / 7% |
| dead, radiated power, whole discharge | 27% / 12% | 23% / 9% | 26% / 12% | 25% / 11% | 25% / 13% | 22% / 7% |
| dead, heating and gas, whole discharge | 27% / 20% | 23% / 12% | 28% / 16% | 22% / 12% | 23% / 11% | 26% / 14% |
| dead, 2 random groups, whole discharge | 20% / 16% | 16% / 7% | 20% / 12% | 20% / 10% | **23% / 14%** | 19% / 10% |
| dead, 3 random groups, whole discharge | 15% / 20% | 13% / 7% | 14% / 18% | 18% / 8% | **22% / 10%** | 15% / 8% |
| dead, 5 random groups, whole discharge | 10% / 15% | 6% / 2% | 10% / 13% | 11% / 13% | 15% / 17% | 8% / 6% |
| dead, plasma current, last 100 ms | 19% / 8% | 28% / 13% | 25% / 12% | 27% / 13% | 28% / 13% | 23% / 12% |
| dead, density, last 100 ms | 54% / 39% | 23% / 11% | 22% / 17% | 22% / 10% | 22% / 13% | 20% / 10% |
| dead, D-alpha light, last 100 ms | 24% / 14% | 25% / 13% | 25% / 12% | 26% / 11% | 26% / 11% | 25% / 15% |
| dead, soft X-rays, last 100 ms | 37% / 22% | 22% / 10% | 23% / 10% | 25% / 13% | 27% / 12% | 23% / 11% |
| dead, saddle coils, last 100 ms | 19% / 8% | 29% / 14% | 24% / 11% | 29% / 15% | 26% / 16% | 24% / 11% |
| dead, Mirnov coils, last 100 ms | 26% / 10% | 26% / 10% | 26% / 10% | 25% / 12% | 27% / 11% | 24% / 11% |
| dead, field probes, last 100 ms | 10% / 4% | 15% / 7% | **22% / 8%** | **22% / 10%** | **25% / 11%** | **21% / 10%** |
| dead, magnet currents, last 100 ms | 0% / 3% | 0% / 4% | 12% / 9% | **16% / 12%** | 30% / 19% | 12% / 9% |
| dead, radiated power, last 100 ms | 27% / 12% | 23% / 10% | 24% / 12% | 25% / 11% | 25% / 13% | 22% / 9% |
| dead, heating and gas, last 100 ms | 28% / 17% | 24% / 11% | 25% / 13% | 22% / 11% | 22% / 13% | 25% / 12% |
| dead, 2 random groups, last 100 ms | 22% / 13% | 18% / 13% | 21% / 13% | 22% / 13% | **25% / 17%** | 18% / 10% |
| dead, 3 random groups, last 100 ms | 20% / 22% | 15% / 10% | 16% / 11% | 20% / 12% | **26% / 13%** | 15% / 10% |
| dead, 5 random groups, last 100 ms | 14% / 11% | 8% / 6% | 13% / 8% | **17% / 8%** | **24% / 13%** | 11% / 8% |
| intermittent, 2 random groups, whole discharge | 31% / 20% | 26% / 17% | 25% / 10% | 28% / 17% | 27% / 16% | 27% / 16% |
| intermittent, 3 random groups, whole discharge | 32% / 28% | 31% / 17% | 26% / 13% | 32% / 22% | 29% / 21% | 29% / 16% |
| intermittent, 5 random groups, whole discharge | 32% / 31% | 32% / 22% | 27% / 10% | 31% / 24% | 30% / 23% | 27% / 22% |
| intermittent, 2 random groups, last 100 ms | 34% / 22% | 30% / 17% | 26% / 12% | 30% / 20% | 29% / 20% | 27% / 15% |
| intermittent, 3 random groups, last 100 ms | 35% / 26% | 29% / 15% | 25% / 11% | 33% / 19% | 33% / 17% | 28% / 17% |
| intermittent, 5 random groups, last 100 ms | 35% / 23% | 32% / 17% | 26% / 10% | 37% / 21% | 37% / 21% | 31% / 19% |

### recurrent network

No failure: 22% / 14%

| Failure | zeros | averages | last value | linear | network | trained with faults |
|---|---|---|---|---|---|---|
| dead, plasma current, whole discharge | 16% / 8% | 27% / 17% | 19% / 10% | 21% / 15% | 21% / 15% | 13% / 10% |
| dead, density, whole discharge | 39% / 82% | 18% / 17% | 38% / 68% | 13% / 9% | 14% / 10% | 17% / 10% |
| dead, D-alpha light, whole discharge | 9% / 10% | 22% / 16% | 16% / 12% | 21% / 15% | 21% / 13% | 19% / 13% |
| dead, soft X-rays, whole discharge | 15% / 14% | 19% / 16% | 17% / 13% | 21% / 16% | 26% / 16% | 15% / 8% |
| dead, saddle coils, whole discharge | 6% / 4% | 23% / 20% | 17% / 17% | 21% / 13% | 18% / 17% | 19% / 15% |
| dead, Mirnov coils, whole discharge | 16% / 13% | 20% / 17% | 16% / 13% | 23% / 15% | 24% / 15% | 15% / 13% |
| dead, field probes, whole discharge | 13% / 5% | 17% / 10% | 14% / 8% | 22% / 13% | 22% / 14% | 12% / 7% |
| dead, magnet currents, whole discharge | 0% / 0% | 1% / 1% | 0% / 0% | **11% / 10%** | **20% / 15%** | 5% / 6% |
| dead, radiated power, whole discharge | 19% / 10% | 18% / 10% | 19% / 9% | 20% / 12% | 20% / 13% | 15% / 6% |
| dead, heating and gas, whole discharge | 16% / 11% | 21% / 17% | 17% / 12% | 20% / 16% | 20% / 13% | 16% / 13% |
| dead, 2 random groups, whole discharge | 11% / 13% | 16% / 11% | 15% / 15% | 18% / 10% | **19% / 15%** | 11% / 11% |
| dead, 3 random groups, whole discharge | 11% / 20% | 14% / 13% | 12% / 21% | 15% / 8% | 18% / 12% | 11% / 10% |
| dead, 5 random groups, whole discharge | 9% / 15% | 9% / 7% | 9% / 11% | 11% / 11% | **16% / 12%** | 5% / 6% |
| dead, plasma current, last 100 ms | 42% / 15% | 34% / 15% | 21% / 13% | 20% / 15% | 21% / 15% | 16% / 11% |
| dead, density, last 100 ms | 79% / 64% | 22% / 16% | 18% / 22% | 15% / 10% | 14% / 13% | 18% / 12% |
| dead, D-alpha light, last 100 ms | 9% / 12% | 21% / 14% | 21% / 13% | 21% / 15% | 20% / 12% | 19% / 13% |
| dead, soft X-rays, last 100 ms | 16% / 12% | 20% / 15% | 18% / 12% | 21% / 14% | 26% / 15% | 15% / 9% |
| dead, saddle coils, last 100 ms | 6% / 8% | 24% / 17% | 17% / 10% | 21% / 14% | 19% / 16% | 19% / 14% |
| dead, Mirnov coils, last 100 ms | 17% / 15% | 20% / 17% | 21% / 15% | 22% / 15% | 24% / 15% | 16% / 11% |
| dead, field probes, last 100 ms | 10% / 6% | 16% / 12% | **19% / 11%** | **22% / 13%** | **22% / 16%** | 12% / 9% |
| dead, magnet currents, last 100 ms | 0% / 6% | 0% / 6% | 11% / 13% | **12% / 13%** | **22% / 16%** | 10% / 6% |
| dead, radiated power, last 100 ms | 18% / 12% | 18% / 11% | 18% / 12% | 20% / 13% | 21% / 14% | 15% / 8% |
| dead, heating and gas, last 100 ms | 16% / 10% | 21% / 14% | 21% / 14% | 20% / 14% | 21% / 15% | 16% / 13% |
| dead, 2 random groups, last 100 ms | 21% / 20% | 17% / 13% | 16% / 13% | 16% / 16% | 18% / 15% | 15% / 11% |
| dead, 3 random groups, last 100 ms | 21% / 22% | 18% / 14% | 14% / 15% | 17% / 15% | 20% / 14% | 11% / 11% |
| dead, 5 random groups, last 100 ms | 16% / 15% | 13% / 10% | 10% / 13% | 13% / 13% | 17% / 16% | 11% / 8% |
| intermittent, 2 random groups, whole discharge | 18% / 27% | 20% / 17% | 21% / 11% | 20% / 15% | 22% / 15% | 17% / 12% |
| intermittent, 3 random groups, whole discharge | 22% / 27% | 22% / 18% | 22% / 13% | 22% / 20% | 25% / 19% | 18% / 17% |
| intermittent, 5 random groups, whole discharge | 15% / 24% | 20% / 15% | 20% / 14% | 22% / 17% | 24% / 17% | 15% / 16% |
| intermittent, 2 random groups, last 100 ms | 31% / 21% | 23% / 17% | 21% / 13% | 21% / 13% | 23% / 15% | 19% / 11% |
| intermittent, 3 random groups, last 100 ms | 29% / 23% | 24% / 14% | 21% / 15% | 23% / 17% | 23% / 17% | 18% / 13% |
| intermittent, 5 random groups, last 100 ms | 25% / 24% | 23% / 17% | 21% / 14% | 23% / 15% | 26% / 17% | 16% / 14% |

No recovery method uses later readings, checked by replaying 8 test discharges with each.

### How close the filled-in readings are

| Failure | zeros | averages | last value | linear | network |
|---|---|---|---|---|---|
| dead, plasma current, whole discharge | 3.02 | 1.00 | 2.31 | 0.32 | 0.29 |
| dead, density, whole discharge | 2.28 | 1.05 | 1.78 | 0.73 | 0.67 |
| dead, D-alpha light, whole discharge | 1.99 | 1.10 | 1.40 | 0.93 | 0.76 |
| dead, soft X-rays, whole discharge | 1.19 | 1.05 | 0.86 | 0.91 | 0.81 |
| dead, saddle coils, whole discharge | 1.46 | 1.05 | 1.20 | 0.83 | 0.75 |
| dead, Mirnov coils, whole discharge | 1.06 | 0.96 | 1.03 | 0.79 | 0.69 |
| dead, field probes, whole discharge | 1.71 | 0.98 | 1.26 | 0.70 | 0.56 |
| dead, magnet currents, whole discharge | 1.99 | 0.95 | 2.46 | 0.56 | 0.39 |
| dead, radiated power, whole discharge | 1.20 | 0.88 | 1.04 | 0.72 | 0.68 |
| dead, heating and gas, whole discharge | 1.50 | 1.03 | 1.43 | 0.77 | 0.66 |
| dead, 2 random groups, whole discharge | 1.80 | 0.99 | 1.66 | 0.71 | 0.60 |
| dead, 3 random groups, whole discharge | 1.83 | 1.02 | 1.72 | 0.77 | 0.67 |
| dead, 5 random groups, whole discharge | 1.80 | 0.99 | 1.70 | 0.76 | 0.67 |
| dead, plasma current, last 100 ms | 3.16 | 1.07 | 0.72 | 0.39 | 0.34 |
| dead, density, last 100 ms | 2.74 | 1.23 | 0.93 | 0.88 | 0.78 |
| dead, D-alpha light, last 100 ms | 2.32 | 1.37 | 0.94 | 1.13 | 0.83 |
| dead, soft X-rays, last 100 ms | 1.22 | 1.05 | 0.71 | 0.90 | 0.74 |
| dead, saddle coils, last 100 ms | 1.70 | 1.23 | 1.03 | 1.01 | 0.89 |
| dead, Mirnov coils, last 100 ms | 1.30 | 1.17 | 1.17 | 0.96 | 0.80 |
| dead, field probes, last 100 ms | 1.94 | 1.12 | 0.36 | 0.78 | 0.48 |
| dead, magnet currents, last 100 ms | 2.19 | 0.93 | 0.72 | 0.50 | 0.35 |
| dead, radiated power, last 100 ms | 1.61 | 1.23 | 1.09 | 1.00 | 0.90 |
| dead, heating and gas, last 100 ms | 1.90 | 1.26 | 0.82 | 1.01 | 0.86 |
| dead, 2 random groups, last 100 ms | 2.05 | 1.18 | 0.83 | 0.91 | 0.74 |
| dead, 3 random groups, last 100 ms | 2.02 | 1.15 | 0.84 | 0.87 | 0.70 |
| dead, 5 random groups, last 100 ms | 2.02 | 1.13 | 0.90 | 0.89 | 0.71 |
| intermittent, 2 random groups, whole discharge | 1.79 | 1.00 | 0.36 | 0.73 | 0.57 |
| intermittent, 3 random groups, whole discharge | 1.79 | 1.00 | 0.34 | 0.76 | 0.60 |
| intermittent, 5 random groups, whole discharge | 1.82 | 1.02 | 0.35 | 0.80 | 0.61 |
| intermittent, 2 random groups, last 100 ms | 2.05 | 1.09 | 0.42 | 0.83 | 0.64 |
| intermittent, 3 random groups, last 100 ms | 2.00 | 1.14 | 0.41 | 0.86 | 0.69 |
| intermittent, 5 random groups, last 100 ms | 2.03 | 1.12 | 0.44 | 0.89 | 0.68 |

## Phase 9: noticing broken sensors by itself

Main detector, chosen on validation discharges: **small AI**.

| Detector | Finds | Safe | Helps | Discharges with a wrong flag, working sensors |
|---|---|---|---|---|
| rules | no | yes | yes | 7% |
| small AI | yes | yes | yes | 7% |

Harmful cases by the Phase 6 rule:

| Failures | Combinations | nothing | rules | small AI | told at once |
|---|---|---|---|---|---|
| Noisy and frozen | 156 | 96 | 23 | 15 | 14 |
| Delayed | 78 | 7 | 5 | 6 | 7 |
| Slightly noisy, and frozen but trembling | 156 | 65 | 24 | 37 | 14 |
| Noisy and frozen, validation discharges | 156 | 104 | 41 | 26 | 25 |

Broken sensor groups flagged within 20 ms:

| Failure | rules | small AI |
|---|---|---|
| Noisy | 72% | 95% |
| Frozen | 89% | 95% |
| Slightly noisy | 50% | 79% |
| Frozen, trembling | 31% | 0% |
| Delayed | 2% | 6% |

Discharges in which a sensor group was flagged that was not broken (middle failure / worst failure):

| Failures | rules | small AI |
|---|---|---|
| Noisy and frozen | 7% / 7% | 7% / 13% |
| Slightly noisy, and frozen but trembling | 7% / 7% | 8% / 15% |

With all sensors working, change in percentage points:

| AI model | rules: detection | rules: false alarms | small AI: detection | small AI: false alarms |
|---|---|---|---|---|
| logistic regression | 0 (0 to 0) | -3 (-9 to 0) | 0 (-1 to 0) | 0 (0 to 0) |
| boosted trees | 0 (0 to 0) | -1 (-3 to 0) | 0 (-1 to 0) | -1 (-3 to 0) |
| recurrent network | 0 (-1 to 0) | 0 (-2 to +2) | 0 (-1 to 0) | 0 (-2 to +2) |

No detector uses later readings, checked by replaying 16 test discharges with each.

### logistic regression, noisy and frozen sensors

Detected / false alarms. **Bold**: does harm. No failure: 12% / 13%

| Failure | nothing | rules | small AI | told at once |
|---|---|---|---|---|
| frozen, plasma current, whole discharge | **34% / 55%** | 12% / 9% | 12% / 10% | 12% / 10% |
| frozen, density, whole discharge | 15% / 15% | 11% / 10% | 11% / 13% | 11% / 13% |
| frozen, D-alpha light, whole discharge | 11% / 8% | 11% / 10% | 11% / 13% | 11% / 13% |
| frozen, soft X-rays, whole discharge | 12% / 13% | 11% / 10% | 11% / 13% | 11% / 13% |
| frozen, saddle coils, whole discharge | 12% / 11% | 11% / 11% | 11% / 14% | 11% / 14% |
| frozen, Mirnov coils, whole discharge | 7% / 10% | 10% / 10% | 10% / 13% | 10% / 13% |
| frozen, field probes, whole discharge | **7% / 8%** | 10% / 12% | 10% / 13% | 10% / 13% |
| frozen, magnet currents, whole discharge | **0% / 0%** | 13% / 15% | 13% / 14% | 13% / 14% |
| frozen, radiated power, whole discharge | 11% / 9% | 13% / 10% | 12% / 13% | 13% / 13% |
| frozen, heating and gas, whole discharge | 14% / 16% | 12% / 11% | 12% / 14% | 12% / 14% |
| frozen, 2 random groups, whole discharge | 12% / 15% | 11% / 10% | 11% / 12% | 11% / 12% |
| frozen, 3 random groups, whole discharge | 10% / 17% | 11% / 10% | 11% / 13% | 11% / 13% |
| frozen, 5 random groups, whole discharge | 10% / 14% | 9% / 11% | 8% / 12% | 9% / 12% |
| frozen, plasma current, last 100 ms | 13% / 15% | 13% / 10% | 13% / 11% | 13% / 11% |
| frozen, density, last 100 ms | 12% / 13% | 10% / 10% | 10% / 13% | 11% / 13% |
| frozen, D-alpha light, last 100 ms | 10% / 8% | 12% / 10% | 12% / 13% | 12% / 13% |
| frozen, soft X-rays, last 100 ms | 12% / 13% | 12% / 10% | 12% / 13% | 12% / 13% |
| frozen, saddle coils, last 100 ms | 11% / 10% | 12% / 12% | 12% / 15% | 12% / 15% |
| frozen, Mirnov coils, last 100 ms | 12% / 10% | 11% / 10% | 12% / 13% | 11% / 13% |
| frozen, field probes, last 100 ms | 9% / 13% | 14% / 13% | 14% / 15% | 13% / 15% |
| frozen, magnet currents, last 100 ms | **6% / 22%** | 16% / 17% | 16% / 18% | 16% / 19% |
| frozen, radiated power, last 100 ms | 11% / 10% | 13% / 10% | 12% / 13% | 13% / 13% |
| frozen, heating and gas, last 100 ms | 12% / 14% | 13% / 11% | 13% / 14% | 13% / 15% |
| frozen, 2 random groups, last 100 ms | 10% / 13% | 14% / 10% | 14% / 13% | 14% / 13% |
| frozen, 3 random groups, last 100 ms | 8% / 10% | 11% / 8% | 12% / 13% | 11% / 11% |
| frozen, 5 random groups, last 100 ms | **7% / 13%** | 17% / 10% | 18% / 13% | 17% / 13% |
| noisy, plasma current, whole discharge | **37% / 85%** | 12% / 9% | 12% / 10% | 12% / 10% |
| noisy, density, whole discharge | **22% / 22%** | 11% / 10% | 11% / 13% | 11% / 13% |
| noisy, D-alpha light, whole discharge | **28% / 41%** | 11% / 11% | 11% / 13% | 11% / 13% |
| noisy, soft X-rays, whole discharge | **18% / 19%** | 11% / 10% | 11% / 13% | 11% / 13% |
| noisy, saddle coils, whole discharge | **26% / 38%** | 11% / 11% | 11% / 14% | 11% / 14% |
| noisy, Mirnov coils, whole discharge | 14% / 17% | 14% / 15% | 10% / 13% | 10% / 13% |
| noisy, field probes, whole discharge | **9% / 94%** | 10% / 12% | 10% / 13% | 10% / 13% |
| noisy, magnet currents, whole discharge | **4% / 100%** | 13% / 15% | 13% / 15% | 13% / 14% |
| noisy, radiated power, whole discharge | 14% / 16% | 14% / 15% | 12% / 13% | 13% / 13% |
| noisy, heating and gas, whole discharge | **24% / 30%** | 12% / 11% | 12% / 14% | 12% / 14% |
| noisy, 2 random groups, whole discharge | **22% / 66%** | 11% / 12% | 10% / 12% | 10% / 12% |
| noisy, 3 random groups, whole discharge | **19% / 78%** | 14% / 15% | 10% / 13% | 10% / 13% |
| noisy, 5 random groups, whole discharge | **10% / 98%** | 12% / 18% | 8% / 12% | 8% / 11% |
| noisy, plasma current, last 100 ms | **76% / 72%** | 23% / 17% | 14% / 12% | 13% / 12% |
| noisy, density, last 100 ms | **21% / 22%** | 12% / 10% | 11% / 13% | 11% / 13% |
| noisy, D-alpha light, last 100 ms | **32% / 30%** | 26% / 17% | 18% / 14% | 12% / 12% |
| noisy, soft X-rays, last 100 ms | **19% / 20%** | 12% / 11% | 12% / 14% | 12% / 13% |
| noisy, saddle coils, last 100 ms | **31% / 29%** | 13% / 10% | 13% / 13% | 12% / 13% |
| noisy, Mirnov coils, last 100 ms | 15% / 15% | 15% / 13% | 14% / 13% | 11% / 13% |
| noisy, field probes, last 100 ms | **90% / 85%** | **39% / 23%** | 16% / 18% | 13% / 17% |
| noisy, magnet currents, last 100 ms | **96% / 97%** | **63% / 47%** | 20% / 20% | 16% / 17% |
| noisy, radiated power, last 100 ms | 16% / 16% | 16% / 15% | 16% / 15% | 13% / 13% |
| noisy, heating and gas, last 100 ms | **25% / 24%** | 14% / 12% | 15% / 13% | 13% / 14% |
| noisy, 2 random groups, last 100 ms | **64% / 62%** | 34% / 20% | 17% / 15% | 14% / 13% |
| noisy, 3 random groups, last 100 ms | **77% / 72%** | **42% / 31%** | 21% / 18% | 14% / 15% |
| noisy, 5 random groups, last 100 ms | **91% / 90%** | **58% / 40%** | **29% / 22%** | 15% / 17% |

### boosted trees, noisy and frozen sensors

Detected / false alarms. **Bold**: does harm. No failure: 26% / 13%

| Failure | nothing | rules | small AI | told at once |
|---|---|---|---|---|
| frozen, plasma current, whole discharge | **19% / 3%** | 27% / 13% | 27% / 12% | 27% / 13% |
| frozen, density, whole discharge | **40% / 47%** | **20% / 12%** | **21% / 13%** | 21% / 13% |
| frozen, D-alpha light, whole discharge | 24% / 13% | 26% / 10% | 26% / 10% | 26% / 10% |
| frozen, soft X-rays, whole discharge | 26% / 14% | 26% / 10% | 26% / 10% | 26% / 11% |
| frozen, saddle coils, whole discharge | 23% / 8% | 24% / 14% | 25% / 15% | 25% / 15% |
| frozen, Mirnov coils, whole discharge | 25% / 10% | 26% / 12% | 26% / 12% | 26% / 13% |
| frozen, field probes, whole discharge | **13% / 2%** | 23% / 9% | 23% / 9% | 23% / 10% |
| frozen, magnet currents, whole discharge | **0% / 0%** | **24% / 20%** | **25% / 20%** | **24% / 20%** |
| frozen, radiated power, whole discharge | 26% / 11% | 25% / 12% | 25% / 12% | 25% / 13% |
| frozen, heating and gas, whole discharge | 28% / 16% | 24% / 10% | 24% / 10% | 23% / 11% |
| frozen, 2 random groups, whole discharge | **17% / 15%** | 24% / 15% | 24% / 14% | 24% / 15% |
| frozen, 3 random groups, whole discharge | **16% / 13%** | **21% / 15%** | **21% / 14%** | **21% / 14%** |
| frozen, 5 random groups, whole discharge | **9% / 13%** | **18% / 16%** | **19% / 16%** | **19% / 17%** |
| frozen, plasma current, last 100 ms | 25% / 12% | 28% / 13% | 28% / 13% | 28% / 13% |
| frozen, density, last 100 ms | **22% / 21%** | 22% / 12% | 22% / 12% | 22% / 13% |
| frozen, D-alpha light, last 100 ms | 25% / 11% | 26% / 10% | 25% / 10% | 26% / 11% |
| frozen, soft X-rays, last 100 ms | 24% / 11% | 27% / 13% | 26% / 13% | 27% / 13% |
| frozen, saddle coils, last 100 ms | 23% / 10% | 25% / 13% | 26% / 13% | 26% / 15% |
| frozen, Mirnov coils, last 100 ms | 26% / 10% | 27% / 12% | 26% / 12% | 27% / 13% |
| frozen, field probes, last 100 ms | 22% / 8% | 25% / 10% | 25% / 9% | 25% / 10% |
| frozen, magnet currents, last 100 ms | **13% / 8%** | 31% / 17% | **31% / 18%** | **30% / 19%** |
| frozen, radiated power, last 100 ms | 24% / 10% | 25% / 12% | 25% / 12% | 25% / 13% |
| frozen, heating and gas, last 100 ms | 25% / 12% | 23% / 10% | 23% / 10% | 22% / 11% |
| frozen, 2 random groups, last 100 ms | **18% / 11%** | 25% / 13% | 24% / 12% | 25% / 15% |
| frozen, 3 random groups, last 100 ms | **17% / 8%** | 26% / 15% | 26% / 16% | 26% / 17% |
| frozen, 5 random groups, last 100 ms | **12% / 8%** | 24% / 11% | 24% / 12% | 24% / 13% |
| noisy, plasma current, whole discharge | 33% / 14% | 27% / 13% | 27% / 12% | 27% / 13% |
| noisy, density, whole discharge | **43% / 45%** | 21% / 13% | 21% / 13% | 21% / 13% |
| noisy, D-alpha light, whole discharge | 28% / 12% | 26% / 10% | 26% / 10% | 26% / 10% |
| noisy, soft X-rays, whole discharge | **36% / 27%** | 26% / 10% | 26% / 10% | 26% / 11% |
| noisy, saddle coils, whole discharge | **35% / 24%** | 24% / 14% | 25% / 15% | 25% / 15% |
| noisy, Mirnov coils, whole discharge | 27% / 13% | 26% / 13% | 26% / 12% | 26% / 13% |
| noisy, field probes, whole discharge | **42% / 38%** | 23% / 9% | 23% / 9% | 23% / 10% |
| noisy, magnet currents, whole discharge | **26% / 84%** | **24% / 20%** | 25% / 19% | **24% / 20%** |
| noisy, radiated power, whole discharge | 29% / 15% | 29% / 15% | 25% / 12% | 25% / 13% |
| noisy, heating and gas, whole discharge | 28% / 17% | 23% / 10% | 23% / 10% | 23% / 11% |
| noisy, 2 random groups, whole discharge | **35% / 50%** | 26% / 18% | 26% / 14% | 25% / 15% |
| noisy, 3 random groups, whole discharge | **35% / 58%** | 25% / 17% | 22% / 15% | 22% / 15% |
| noisy, 5 random groups, whole discharge | **25% / 84%** | **21% / 29%** | **14% / 19%** | **14% / 19%** |
| noisy, plasma current, last 100 ms | 35% / 15% | 28% / 13% | 27% / 12% | 28% / 13% |
| noisy, density, last 100 ms | **54% / 32%** | 26% / 13% | 24% / 14% | 22% / 13% |
| noisy, D-alpha light, last 100 ms | 28% / 13% | 26% / 12% | 26% / 11% | 26% / 11% |
| noisy, soft X-rays, last 100 ms | **40% / 26%** | 27% / 13% | 27% / 13% | 27% / 13% |
| noisy, saddle coils, last 100 ms | **42% / 22%** | 26% / 15% | 26% / 15% | 26% / 15% |
| noisy, Mirnov coils, last 100 ms | 27% / 13% | 27% / 13% | 26% / 12% | 27% / 13% |
| noisy, field probes, last 100 ms | **51% / 35%** | 26% / 11% | 24% / 10% | 25% / 11% |
| noisy, magnet currents, last 100 ms | **84% / 78%** | **38% / 24%** | **31% / 21%** | **30% / 21%** |
| noisy, radiated power, last 100 ms | 30% / 15% | 30% / 15% | 28% / 14% | 25% / 13% |
| noisy, heating and gas, last 100 ms | **28% / 19%** | 22% / 12% | 22% / 12% | 22% / 13% |
| noisy, 2 random groups, last 100 ms | **56% / 42%** | 29% / 16% | 25% / 14% | 23% / 15% |
| noisy, 3 random groups, last 100 ms | **67% / 51%** | **36% / 22%** | 30% / 15% | 28% / 15% |
| noisy, 5 random groups, last 100 ms | **81% / 67%** | **48% / 31%** | **33% / 22%** | 24% / 14% |

### recurrent network, noisy and frozen sensors

Detected / false alarms. **Bold**: does harm. No failure: 22% / 14%

| Failure | nothing | rules | small AI | told at once |
|---|---|---|---|---|
| frozen, plasma current, whole discharge | 19% / 10% | 21% / 14% | 22% / 15% | 21% / 15% |
| frozen, density, whole discharge | **38% / 67%** | **14% / 10%** | **14% / 10%** | **14% / 10%** |
| frozen, D-alpha light, whole discharge | **16% / 12%** | 21% / 13% | 21% / 12% | 21% / 13% |
| frozen, soft X-rays, whole discharge | **17% / 13%** | 25% / 13% | 25% / 15% | 26% / 16% |
| frozen, saddle coils, whole discharge | 17% / 19% | 18% / 15% | 19% / 16% | 18% / 17% |
| frozen, Mirnov coils, whole discharge | **16% / 13%** | 23% / 15% | 23% / 15% | 24% / 15% |
| frozen, field probes, whole discharge | **14% / 8%** | 22% / 13% | 22% / 13% | 22% / 14% |
| frozen, magnet currents, whole discharge | **0% / 0%** | 20% / 15% | 21% / 14% | 20% / 15% |
| frozen, radiated power, whole discharge | 19% / 9% | 20% / 13% | 20% / 15% | 20% / 13% |
| frozen, heating and gas, whole discharge | **17% / 12%** | 20% / 13% | 21% / 14% | 20% / 13% |
| frozen, 2 random groups, whole discharge | **13% / 21%** | 20% / 13% | 19% / 13% | 19% / 13% |
| frozen, 3 random groups, whole discharge | **12% / 20%** | 19% / 16% | 19% / 15% | 19% / 15% |
| frozen, 5 random groups, whole discharge | **8% / 17%** | **13% / 17%** | **13% / 17%** | **14% / 18%** |
| frozen, plasma current, last 100 ms | 21% / 15% | 21% / 15% | 21% / 16% | 21% / 16% |
| frozen, density, last 100 ms | **17% / 24%** | **14% / 10%** | **14% / 10%** | **14% / 11%** |
| frozen, D-alpha light, last 100 ms | 20% / 12% | 21% / 13% | 21% / 13% | 20% / 14% |
| frozen, soft X-rays, last 100 ms | 17% / 13% | 26% / 15% | 25% / 14% | 26% / 15% |
| frozen, saddle coils, last 100 ms | 18% / 13% | 19% / 17% | 18% / 16% | 19% / 17% |
| frozen, Mirnov coils, last 100 ms | 22% / 14% | 23% / 14% | 24% / 14% | 24% / 14% |
| frozen, field probes, last 100 ms | 19% / 13% | 21% / 15% | 21% / 15% | 22% / 16% |
| frozen, magnet currents, last 100 ms | **11% / 13%** | 22% / 17% | 22% / 17% | 22% / 17% |
| frozen, radiated power, last 100 ms | 18% / 10% | 21% / 13% | 21% / 13% | 21% / 13% |
| frozen, heating and gas, last 100 ms | 21% / 14% | 22% / 13% | 21% / 14% | 21% / 14% |
| frozen, 2 random groups, last 100 ms | **16% / 12%** | 21% / 12% | 20% / 13% | 20% / 14% |
| frozen, 3 random groups, last 100 ms | **13% / 10%** | 19% / 15% | 19% / 15% | 20% / 15% |
| frozen, 5 random groups, last 100 ms | **11% / 13%** | 20% / 10% | 20% / 10% | 19% / 12% |
| noisy, plasma current, whole discharge | **30% / 29%** | 21% / 14% | 21% / 15% | 21% / 15% |
| noisy, density, whole discharge | **35% / 34%** | **14% / 10%** | **14% / 10%** | **14% / 10%** |
| noisy, D-alpha light, whole discharge | **26% / 21%** | 21% / 13% | 21% / 13% | 21% / 13% |
| noisy, soft X-rays, whole discharge | **25% / 22%** | 25% / 14% | 26% / 15% | 26% / 16% |
| noisy, saddle coils, whole discharge | **33% / 34%** | 18% / 15% | 19% / 16% | 18% / 17% |
| noisy, Mirnov coils, whole discharge | **16% / 10%** | **16% / 12%** | 24% / 15% | 24% / 15% |
| noisy, field probes, whole discharge | **29% / 25%** | 22% / 13% | 22% / 13% | 22% / 14% |
| noisy, magnet currents, whole discharge | **36% / 55%** | 20% / 15% | 21% / 14% | 20% / 15% |
| noisy, radiated power, whole discharge | **28% / 24%** | **28% / 23%** | 20% / 15% | 20% / 13% |
| noisy, heating and gas, whole discharge | **22% / 22%** | 20% / 13% | 21% / 14% | 20% / 13% |
| noisy, 2 random groups, whole discharge | **31% / 39%** | 19% / 15% | 20% / 15% | 20% / 16% |
| noisy, 3 random groups, whole discharge | **36% / 43%** | 20% / 14% | 19% / 12% | 19% / 12% |
| noisy, 5 random groups, whole discharge | **34% / 53%** | **19% / 22%** | **15% / 17%** | **15% / 16%** |
| noisy, plasma current, last 100 ms | **30% / 22%** | 21% / 15% | 21% / 14% | 21% / 15% |
| noisy, density, last 100 ms | **37% / 29%** | **16% / 13%** | **15% / 13%** | **14% / 12%** |
| noisy, D-alpha light, last 100 ms | **27% / 20%** | 24% / 16% | 21% / 13% | 20% / 13% |
| noisy, soft X-rays, last 100 ms | **26% / 22%** | 26% / 14% | 26% / 15% | 26% / 14% |
| noisy, saddle coils, last 100 ms | **38% / 29%** | 20% / 16% | 19% / 16% | 19% / 17% |
| noisy, Mirnov coils, last 100 ms | **16% / 11%** | **16% / 11%** | 20% / 15% | 24% / 15% |
| noisy, field probes, last 100 ms | **29% / 26%** | 22% / 13% | 21% / 14% | 22% / 14% |
| noisy, magnet currents, last 100 ms | **54% / 42%** | 23% / 18% | 22% / 17% | 22% / 18% |
| noisy, radiated power, last 100 ms | **29% / 22%** | **29% / 22%** | 25% / 15% | 21% / 13% |
| noisy, heating and gas, last 100 ms | 23% / 17% | 21% / 13% | 21% / 13% | 21% / 14% |
| noisy, 2 random groups, last 100 ms | **38% / 29%** | 23% / 14% | 21% / 14% | 21% / 14% |
| noisy, 3 random groups, last 100 ms | **46% / 36%** | 22% / 16% | 20% / 13% | 19% / 12% |
| noisy, 5 random groups, last 100 ms | **56% / 43%** | 25% / 15% | 18% / 14% | **17% / 11%** |
