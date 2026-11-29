"""BMS functions: protection limits with debounce, passive balancing, thermal cases.

Balancing model: n_s series cells with spread capacity and initial SOC, OCV + R0 per cell,
60 s steps. Bleed resistors switch on while a cell is >= 10 mV above the lowest cell and the
pack is in the LFP top knee (max cell >= 3.40 V), during charge and the overnight rest.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .ecm import Cell
from .pack import CellSpec


# --------------------------------------------------------------------------- protection
@dataclass
class Limits:
    v_cell_max: float
    v_cell_min: float
    i_dis_cont: float
    i_dis_pulse: float
    t_pulse: float
    i_chg_max: float
    t_chg_min: float
    t_chg_max: float
    t_dis_max: float

    @classmethod
    def from_spec(cls, spec: CellSpec, q_pack_ah: float) -> Limits:
        q_cell = spec.v("capacity_ah")
        n_p = q_pack_ah / q_cell
        pulse = spec.v("i_pulse_dis_c") if "i_pulse_dis_c" in spec.table else spec.v("i_cont_c")
        chg = spec.v("i_pulse_chg_c") if "i_pulse_chg_c" in spec.table else spec.v("i_chg_max_c")
        return cls(spec.v("v_max"), spec.v("v_min"), spec.v("i_cont_c") * q_cell * n_p,
                   pulse * q_cell * n_p, 30.0, chg * q_cell * n_p, spec.v("t_chg_min"),
                   spec.v("t_chg_max"), spec.v("t_dis_max") if "t_dis_max" in spec.table
                   else 60.0)


@dataclass
class Protection:
    lim: Limits
    debounce_s: float = 1.0
    _timers: dict[str, float] = field(default_factory=dict)
    faults: list[tuple[float, str]] = field(default_factory=list)
    _i_window: list[tuple[float, float]] = field(default_factory=list)

    def check(self, t: float, dt: float, v_cells: np.ndarray, i: float, temp: float
              ) -> set[str]:
        """i > 0 discharge. Returns the set of active (debounced) faults."""
        lim = self.lim
        raw = {
            "OV": float(np.max(v_cells)) > lim.v_cell_max + 0.05,
            "UV": float(np.min(v_cells)) < lim.v_cell_min,
            "OC_DIS_PULSE": i > lim.i_dis_pulse,
            "OC_CHG": -i > lim.i_chg_max * 1.05,
            "OT_DIS": i > 0 and temp > lim.t_dis_max,
            "OT_CHG": i < 0 and temp > lim.t_chg_max,
            "UT_CHG": i < 0 and temp < lim.t_chg_min,
        }
        # continuous-current check: 30 s moving average above the continuous rating
        self._i_window.append((t, i))
        self._i_window = [(tt, ii) for tt, ii in self._i_window if tt > t - lim.t_pulse]
        avg = float(np.mean([ii for _, ii in self._i_window]))
        raw["OC_DIS_CONT"] = avg > lim.i_dis_cont * 1.05
        active = set()
        for name, bad in raw.items():
            self._timers[name] = self._timers.get(name, 0.0) + dt if bad else 0.0
            if self._timers[name] >= self.debounce_s:
                active.add(name)
                if not any(f == name for _, f in self.faults):
                    self.faults.append((t, name))
        return active


# --------------------------------------------------------------------------- balancing
@dataclass
class BalanceResult:
    days: int
    soc_spread_top: np.ndarray  # per day, max-min SOC at end of charge (%)
    v_spread_top: np.ndarray  # mV at end of charge
    usable_ah: np.ndarray  # per day, pack Ah from end of charge to first cell at soc_lo
    bleed_ah_total: float
    bleed_wh_total: float


def simulate_balancing(cell: Cell, n_s: int, days: int = 30, cap_sigma: float = 0.01,
                       soc_sigma: float = 0.02, r_bleed: float = 20.0,
                       i_drive: float = 30.0, drive_h: float = 2.0, i_chg: float = 14.0,
                       v_top: float = 3.60, v_knee: float = 3.40, dv_on: float = 0.010,
                       rest_h: float = 8.0, soc_lo: float = 0.10, seed: int = 7,
                       balance: bool = True) -> BalanceResult:
    rng = np.random.default_rng(seed)
    q = cell.q_ah * (1 + cap_sigma * rng.standard_normal(n_s))
    soc = np.clip(0.5 + soc_sigma * rng.standard_normal(n_s), 0.2, 0.8)
    r0 = float(np.mean(cell.par.r0))
    dt = 60.0
    soc_spread, v_spread, usable = [], [], []
    bleed_ah = bleed_wh = 0.0

    def v_cells(i: float) -> np.ndarray:
        return cell.ocv(soc) - r0 * i

    def bleed_step(i_pack: float) -> None:
        nonlocal soc, bleed_ah, bleed_wh
        if not balance:
            return
        v = v_cells(i_pack)
        on = (v.max() >= v_knee) & (v - v.min() > dv_on)
        i_b = np.where(on, v / r_bleed, 0.0)
        soc = soc - i_b * dt / (3600 * q)
        bleed_ah += float(i_b.sum() * dt / 3600)
        bleed_wh += float((i_b * v).sum() * dt / 3600)

    for _ in range(days):
        # drive
        for _ in range(int(drive_h * 3600 / dt)):
            if v_cells(i_drive).min() <= 2.9 or soc.min() <= soc_lo + 0.05:
                break
            soc = soc - i_drive * dt / (3600 * q)
        # charge CC until the highest cell reaches v_top
        for _ in range(int(20 * 3600 / dt)):
            if v_cells(-i_chg).max() >= v_top:
                break
            soc = soc + i_chg * dt / (3600 * q)
            bleed_step(-i_chg)
        soc_spread.append(float((soc.max() - soc.min()) * 100))
        v_spread.append(float((cell.ocv(soc).max() - cell.ocv(soc).min()) * 1000))
        usable.append(float(np.min((soc - soc_lo) * q)))
        # overnight rest with bleeding
        for _ in range(int(rest_h * 3600 / dt)):
            bleed_step(0.0)
    return BalanceResult(days, np.array(soc_spread), np.array(v_spread), np.array(usable),
                         bleed_ah, bleed_wh)
