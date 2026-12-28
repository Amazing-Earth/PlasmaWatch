"""Run the laboratory: python -m plasmawatch"""

import sys

from .engine import NO_ALARM, TOO_EARLY, TOO_LATE, Predictions, Rules, evaluate
from .lab import CASES, examine
from .mistakes import MISTAKES
from .predict import choose_threshold, simulated_ai, uses_future
from .simulate import lose_readings, make_experiment, shift_readings


def percent(rate):
    return "not measurable" if rate is None else f"{rate:.0%}"


def main() -> int:
    ok = True
    print(f"1. Evaluation engine against {len(CASES)} cases with known answers")
    problems = [m for found in examine(evaluate).values() for m in found]
    print("   PASS: no mistakes found" if not problems else "   FAIL")
    for problem in problems:
        print(f"   - {problem}")
    ok &= not problems

    print(f"\n2. {len(MISTAKES)} evaluation methods that are wrong on purpose")
    for name, method in MISTAKES.items():
        caught_by = [check for check, found in examine(method).items() if found]
        ok &= bool(caught_by)
        print(f"   {'caught' if caught_by else 'MISSED'}  {name}"
              + (f"  [{', '.join(caught_by)}]" if caught_by else ""))

    print("\n3. Simulated AI on 100 normal and 100 disruptive made-up discharges")
    threshold = choose_threshold(simulated_ai, make_experiment(50, 0, seed=1))
    test = make_experiment(100, 100, seed=2)
    leaks = any(uses_future(simulated_ai, shot) for shot in test[::20])
    ok &= not leaks
    print(f"   Threshold {threshold:.3f}, chosen on 50 other normal discharges")
    print(f"   Uses future readings: {'YES' if leaks else 'no'}")
    situations = {
        "all sensors working": test,
        "30% of readings lost": [lose_readings(s, list(s.sensors), 0.3) for s in test],
        "magnetic sensor dead": [lose_readings(s, ["magnetic"]) for s in test],
        "magnetic reads 0.5 too high": [shift_readings(s, ["magnetic"], 0.5) for s in test],
        "magnetic reads 0.5 too low": [shift_readings(s, ["magnetic"], -0.5) for s in test],
        "all sensors dead": [lose_readings(s, list(s.sensors)) for s in test],
    }
    print(f"   {'':<29}{'detected':>9}{'early':>7}{'late':>6}{'silent':>8}{'false alarms':>14}")
    for name, shots in situations.items():
        r = evaluate([
            Predictions(s.id, s.times, tuple(simulated_ai(s.times, s.sensors)), s.disruption_time)
            for s in shots
        ], Rules(threshold=threshold))
        early, late, silent = (r.counts.get(o, 0) for o in (TOO_EARLY, TOO_LATE, NO_ALARM))
        print(f"   {name:<29}{percent(r.detection_rate):>9}{early:>7}{late:>6}{silent:>8}"
              f"{percent(r.false_alarm_rate):>14}")
    print("\nMade-up signals only. These numbers say nothing about real plasma or real AI.")
    print("RESULT: " + ("everything passed" if ok else "SOMETHING FAILED, see above"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
