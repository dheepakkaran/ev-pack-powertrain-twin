"""Battery pack: n_s series x n_p parallel cells of one 2-RC cell model + a lumped thermal node.

All cells are taken as identical here (balancing / spread lives in bms.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .ecm import Cell
from .params import CELLS, PACK, P, value


@dataclass
class CellSpec:
    name: str
    table: dict[str, P]

    def v(self, key: str) -> float:
        return value(self.table, key)

    @property
    def energy_wh(self) -> float:
        return self.v("capacity_ah") * self.v("v_nom")


LFP = CellSpec("LFP_EVE_LF105", CELLS["LFP_EVE_LF105"])
NMC = CellSpec("NMC_SAMSUNG_50E", CELLS["NMC_SAMSUNG_50E"])


@dataclass
class Pack:
    spec: CellSpec
    cell: Cell
    n_s: int
    n_p: int
    soc_window: tuple[float, float]
    g_th: float = value(PACK, "thermal_h_air")  # W/K to ambient / coolant
    t_amb: float = 30.0
    # state
    soc: float = 0.9
    v1: float = 0.0
    v2: float = 0.0
    temp: float = 30.0
    ah_out: float = field(default=0.0)

    # ------------------------------------------------------------ static figures
    @property
    def q_ah(self) -> float:
        return self.cell.q_ah * self.n_p

    @property
    def n_cells(self) -> int:
        return self.n_s * self.n_p

    @property
    def e_nom_kwh(self) -> float:
        return self.n_cells * self.spec.energy_wh / 1000

    @property
    def e_usable_kwh(self) -> float:
        lo, hi = self.soc_window
        return self.e_nom_kwh * (hi - lo)

    @property
    def v_nom(self) -> float:
        return self.n_s * self.spec.v("v_nom")

    @property
    def v_max(self) -> float:
        return self.n_s * self.spec.v("v_max")

    @property
    def v_min(self) -> float:
        return self.n_s * self.spec.v("v_min")

    @property
    def cell_mass(self) -> float:
        return self.n_cells * self.spec.v("mass_kg")

    @property
    def mass(self) -> float:
        return self.cell_mass / value(PACK, "cell_to_pack_mass")

    @property
    def heat_capacity(self) -> float:
        cp = value(self.spec.table, "cp") if "cp" in self.spec.table else 1000.0
        return self.cell_mass * cp

    @property
    def i_cont(self) -> float:
        return self.spec.v("i_cont_c") * self.cell.q_ah * self.n_p

    @property
    def i_pulse(self) -> float:
        c = self.spec.v("i_pulse_dis_c") if "i_pulse_dis_c" in self.spec.table \
            else self.spec.v("i_cont_c") * 1.5
        return c * self.cell.q_ah * self.n_p

    @property
    def i_chg_max(self) -> float:
        key = "i_pulse_chg_c" if "i_pulse_chg_c" in self.spec.table else "i_chg_max_c"
        return self.spec.v(key) * self.cell.q_ah * self.n_p

    def cost_usd(self) -> float:
        return self.e_nom_kwh * self.spec.v("price_pack_usd_kwh") * value(PACK, "retrofit_cost_markup")

    # ------------------------------------------------------------ dynamics
    def ocv(self) -> float:
        return self.n_s * float(self.cell.ocv(self.soc))

    def r0(self) -> float:
        return self.n_s / self.n_p * float(self.cell.par.at(self.soc)[0])

    def emf(self) -> float:
        """OCV minus RC overpotentials (pack level)."""
        return self.ocv() - self.n_s * (self.v1 + self.v2)

    def current_for_power(self, p_w: float) -> float:
        """Pack current (+ discharge) that delivers p_w at the terminals."""
        e, r = self.emf(), self.r0()
        disc = e * e - 4 * r * p_w
        if disc < 0:  # beyond max power transfer -> deliver the max-power current
            return e / (2 * r)
        return (e - np.sqrt(disc)) / (2 * r)

    def terminal_v(self, i: float) -> float:
        return self.emf() - self.r0() * i

    def step(self, i_pack: float, dt: float) -> float:
        """Advance by dt with pack current i_pack. Returns heat generated (W)."""
        ic = i_pack / self.n_p
        r0, r1, t1, r2, t2 = (float(a) for a in self.cell.par.at(self.soc))
        heat = self.n_cells * (r0 * ic**2 + ic * (self.v1 + self.v2))
        a1, a2 = np.exp(-dt / t1), np.exp(-dt / t2)
        self.v1 = a1 * self.v1 + r1 * (1 - a1) * ic
        self.v2 = a2 * self.v2 + r2 * (1 - a2) * ic
        self.soc -= ic * dt / (3600 * self.cell.q_ah)
        self.ah_out += i_pack * dt / 3600
        self.temp += dt * (heat - self.g_th * (self.temp - self.t_amb)) / self.heat_capacity
        return heat

    def reset(self, soc: float, temp: float | None = None) -> None:
        self.soc, self.v1, self.v2, self.ah_out = soc, 0.0, 0.0, 0.0
        self.temp = self.t_amb if temp is None else temp

    def summary(self) -> dict[str, float | str | int]:
        return {"cell": self.spec.name, "n_s": self.n_s, "n_p": self.n_p,
                "n_cells": self.n_cells, "e_nom_kwh": self.e_nom_kwh,
                "e_usable_kwh": self.e_usable_kwh, "v_nom": self.v_nom, "v_min": self.v_min,
                "v_max": self.v_max, "q_ah": self.q_ah, "cell_mass_kg": self.cell_mass,
                "pack_mass_kg": self.mass, "i_cont_a": self.i_cont, "i_pulse_a": self.i_pulse,
                "i_chg_max_a": self.i_chg_max, "cost_usd": self.cost_usd(),
                "soc_lo": self.soc_window[0], "soc_hi": self.soc_window[1]}
