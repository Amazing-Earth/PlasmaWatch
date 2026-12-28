"""The signals, and how one discharge is reduced to one value per millisecond.

Every value uses only samples taken up to its own moment.
"""

from __future__ import annotations

import warnings

import numpy as np

# Sensor groups fail together. The planned current is an input, not a sensor.
GROUPS = {
    "plasma current": ("ip",),
    "density": ("density",),
    "D-alpha light": ("dalpha",),
    "soft X-rays": ("sxr_core", "sxr_edge"),
    "saddle coils": ("saddle_n1", "saddle_rms"),
    "Mirnov coils": ("mirnov_rms",),
    "field probes": ("probe_updown", "probe_sum"),
    "magnet currents": ("solenoid", "coil_p3", "coil_p4", "coil_p5"),
    "radiated power": ("prad",),
    "heating and gas": ("nbi", "gas"),
}
PLAN = "ip_ref"
SIGNALS = ("ip", "ip_ref", "density", "dalpha", "sxr_core", "sxr_edge", "saddle_n1",
           "saddle_rms", "mirnov_rms", "probe_updown", "probe_sum", "solenoid", "coil_p3",
           "coil_p4", "coil_p5", "nbi", "prad", "gas")
INDEX = {name: i for i, name in enumerate(SIGNALS)}

# A moment at which no sensor of a group worked has no average. NaN is the right answer.
warnings.filterwarnings("ignore", "Mean of empty slice", RuntimeWarning)

SADDLE_MEMORY = 0.98  # per ms: the slow drift of an integrated voltage fades in about 50 ms


def _per_ms(times, values, grid, how="mean"):
    """Mean (or spread around the mean) of the samples in the millisecond ending at each
    grid time. NaN where there are no samples."""
    values = np.atleast_2d(values)
    slot = np.ceil((times - grid[0]) / 1e-3 - 1e-6).astype(int)
    inside = (slot >= 0) & (slot < len(grid))
    slot, values = slot[inside], values[:, inside]
    out = np.full((len(values), len(grid)), np.nan)
    for i, row in enumerate(values):
        good = np.isfinite(row)
        where, y = slot[good], row[good]
        n = np.bincount(where, minlength=len(grid))
        mean = np.bincount(where, y, minlength=len(grid)) / np.maximum(n, 1)
        if how == "spread":
            square = np.bincount(where, y * y, minlength=len(grid)) / np.maximum(n, 1)
            mean = np.sqrt(np.maximum(square - mean * mean, 0))
        out[i] = np.where(n > 0, mean, np.nan)
    return out


def _saddle_mode(volts):
    """Size of the once-around pattern in the saddle coils, a sign of a locked mode."""
    total, field = np.zeros(len(volts)), np.full(volts.shape, np.nan)
    for k in range(volts.shape[1]):
        now = volts[:, k]
        good = np.isfinite(now)
        total = total * SADDLE_MEMORY + np.where(good, now, 0)
        field[:, k] = np.where(good, total, np.nan)
    field -= np.nanmean(field, 0)
    angle = np.exp(2j * np.pi * np.arange(len(field)) / len(field))[:, None]
    working = np.isfinite(field).sum(0)
    size = np.abs(np.nansum(field * angle, 0)) / np.maximum(working, 1)
    return np.where(working >= 6, size, np.nan)


def reduce_discharge(number: int) -> tuple[np.ndarray, np.ndarray]:
    """Download one discharge. Returns times and an array (signals, times), NaN = no reading."""
    from .store import Store  # here, because only downloading needs the network packages
    store = Store(number)
    clock = store.read("summary/time")
    if clock is None:
        raise ValueError("no plasma current on record")
    grid = np.arange(np.ceil(max(clock[0], -0.02) * 1000), np.floor(clock[-1] * 1000) + 1) / 1000
    out = {}

    def get(name, time_name, how="mean", rows=None):
        values, times = store.read(name), store.read(time_name)
        if values is None or times is None or values.dtype.kind != "f":
            return None
        if values.shape[-1] != len(times):
            return None
        return _per_ms(times, values if rows is None else values[rows], grid, how)

    for key, name, time_name in (
        ("ip", "summary/ip", "summary/time"),
        ("ip_ref", "pulse_schedule/i_plasma", "pulse_schedule/time"),
        ("density", "interferometer/n_e_line", "interferometer/time"),
        ("nbi", "summary/power_nbi", "summary/time"),
        ("prad", "summary/power_radiated", "summary/time"),
        ("gas", "gas_injection/total_injected", "gas_injection/time"),
        ("solenoid", "pf_active/solenoid_current", "pf_active/time"),
    ):
        rows = get(name, time_name)
        if rows is not None:
            out[key] = rows[0]
    for time_name in ("time", "time_dalpha", "time_filter"):
        rows = get("spectrometer_visible/filter_spectrometer_dalpha_voltage",
                   f"spectrometer_visible/{time_name}")
        if rows is not None:
            out["dalpha"] = np.nanmean(rows, 0)
            break
    rows = get("soft_x_rays/horizontal_cam_lower", "soft_x_rays/time")
    if rows is not None:
        out["sxr_core"] = np.nanmean(rows[6:12], 0)
        out["sxr_edge"] = np.nanmean(np.r_[rows[:4], rows[14:]], 0)
    saddle = ("magnetics/b_field_tor_probe_saddle_voltage", "magnetics/time_saddle")
    rows = get(*saddle)
    if rows is not None:
        out["saddle_n1"] = _saddle_mode(rows)
        out["saddle_rms"] = np.nanmean(get(*saddle, how="spread"), 0)
    rows = get("magnetics/b_field_pol_probe_omv_voltage", "magnetics/time_mirnov", "spread")
    if rows is not None:
        out["mirnov_rms"] = np.nanmean(rows, 0)
    rows = get("magnetics/b_field_pol_probe_obr_field", "magnetics/time")
    if rows is not None:
        half = len(rows) // 2
        out["probe_updown"] = np.nanmean(rows[:half], 0) - np.nanmean(rows[-half:], 0)
        out["probe_sum"] = np.nanmean(rows, 0)
    rows = get("pf_active/coil_current", "pf_active/time")
    if rows is not None:
        names = [str(x).upper().replace("AMC_", "")
                 for x in store.read("pf_active/current_channel")]
        for coil in ("P3", "P4", "P5"):
            chosen = [i for i, name in enumerate(names) if coil in name]
            if chosen:
                out[f"coil_{coil.lower()}"] = np.nanmean(rows[chosen], 0)
    nothing = np.full(len(grid), np.nan)
    return (grid,  # whole milliseconds in full precision: warning times are judged on them
            np.stack([out.get(name, nothing) for name in SIGNALS]).astype("f4"))
