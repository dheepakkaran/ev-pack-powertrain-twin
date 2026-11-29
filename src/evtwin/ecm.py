"""2-RC equivalent-circuit cell model.

    V = OCV(SOC) - v1 - v2 - R0 * I          (I > 0 = discharge)
    dv_k/dt = -v_k / (R_k C_k) + I / C_k
    dSOC/dt = -I / (3600 * Q)

Parameters are tables over SOC (one table per temperature); they are interpolated linearly.
The RC states are stepped with the exact zero-order-hold solution, so any sample time works.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class ECMParams:
    soc: np.ndarray  # grid, increasing
    r0: np.ndarray
    r1: np.ndarray
    tau1: np.ndarray
    r2: np.ndarray
    tau2: np.ndarray

    def at(self, soc: float | np.ndarray) -> tuple[np.ndarray, ...]:
        s = np.clip(soc, self.soc[0], self.soc[-1])
        return tuple(np.interp(s, self.soc, x) for x in (self.r0, self.r1, self.tau1,
                                                          self.r2, self.tau2))

    def scaled(self, r_factor: float) -> ECMParams:
        """Same chemistry, bigger/smaller cell: R scales by r_factor, tau stays."""
        return ECMParams(self.soc, self.r0 * r_factor, self.r1 * r_factor, self.tau1,
                         self.r2 * r_factor, self.tau2)

    def to_dict(self) -> dict[str, list[float]]:
        return {k: getattr(self, k).tolist() for k in ("soc", "r0", "r1", "tau1", "r2", "tau2")}


@dataclass
class OCV:
    soc: np.ndarray
    v: np.ndarray

    def __call__(self, soc: float | np.ndarray) -> np.ndarray:
        return np.interp(np.clip(soc, 0, 1), self.soc, self.v)

    def slope(self, soc: float | np.ndarray, h: float = 0.01) -> np.ndarray:
        s = np.clip(np.asarray(soc, float), h, 1 - h)
        return (self(s + h) - self(s - h)) / (2 * h)

    def inverse(self, v: float | np.ndarray) -> np.ndarray:
        order = np.argsort(self.v)
        return np.interp(v, self.v[order], self.soc[order])


@dataclass
class Cell:
    ocv: OCV
    par: ECMParams
    q_ah: float

    def step(self, x: np.ndarray, i: float, dt: float) -> tuple[np.ndarray, float]:
        """x = [soc, v1, v2]; returns new state and the terminal voltage at the step start."""
        soc, v1, v2 = x
        r0, r1, t1, r2, t2 = (float(a) for a in self.par.at(soc))
        v = float(self.ocv(soc)) - v1 - v2 - r0 * i
        a1, a2 = np.exp(-dt / t1), np.exp(-dt / t2)
        xn = np.array([soc - i * dt / (3600 * self.q_ah),
                       a1 * v1 + r1 * (1 - a1) * i,
                       a2 * v2 + r2 * (1 - a2) * i])
        return xn, v

    def simulate(self, t: np.ndarray, i: np.ndarray, soc0: float) -> dict[str, np.ndarray]:
        """Vectorised-in-time simulation; current held constant over each sample interval."""
        n = t.size
        dt = np.diff(t, append=t[-1])
        soc = np.empty(n)
        v1 = np.zeros(n)
        v2 = np.zeros(n)
        soc[0] = soc0
        for k in range(n - 1):
            r0, r1, t1, r2, t2 = self.par.at(soc[k])
            a1, a2 = np.exp(-dt[k] / t1), np.exp(-dt[k] / t2)
            v1[k + 1] = a1 * v1[k] + r1 * (1 - a1) * i[k]
            v2[k + 1] = a2 * v2[k] + r2 * (1 - a2) * i[k]
            soc[k + 1] = soc[k] - i[k] * dt[k] / (3600 * self.q_ah)
        r0 = np.interp(np.clip(soc, self.par.soc[0], self.par.soc[-1]), self.par.soc, self.par.r0)
        v = self.ocv(soc) - v1 - v2 - r0 * i
        return {"v": v, "soc": soc, "v1": v1, "v2": v2}
