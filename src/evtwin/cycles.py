"""Drive cycles: MIDC (India) and WLTC class 3b, both at 1 Hz.

Speed tables come from the JRC `wltp` package (EUPL), which transcribes UN GTR 15 (WLTC) and
UN ECE R83 (NEDC = 4 x ECE-15 urban + EUDC). The Indian MIDC for M1 cars is the same ECE-15 x 4
+ EUDC with the EUDC top speed reduced to 90 km/h; we build that part by capping the EUDC trace
at 90 km/h (approximation, FAILURES.md F2).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from wltp.cycles import class3, nedc


@dataclass(frozen=True)
class Cycle:
    name: str
    t: np.ndarray  # s
    v: np.ndarray  # m/s
    source: str

    @property
    def distance_km(self) -> float:
        return float(np.trapezoid(self.v, self.t) / 1000.0)

    @property
    def duration_s(self) -> float:
        return float(self.t[-1] - self.t[0])

    @property
    def v_max_kmh(self) -> float:
        return float(self.v.max() * 3.6)


def nedc_kmh() -> np.ndarray:
    return np.asarray(nedc.cycle_data()["cycle"], dtype=float)


def midc(v_cap_eudc_kmh: float = 90.0) -> Cycle:
    v = nedc_kmh().copy()
    v[780:] = np.minimum(v[780:], v_cap_eudc_kmh)  # EUDC part = samples 780..1179
    t = np.arange(v.size, dtype=float)
    return Cycle("MIDC", t, v / 3.6, "ECE R83 NEDC table (JRC wltp) with EUDC capped at 90 km/h")


def wltc_class3b(v_cap_kmh: float | None = None) -> Cycle:
    v = np.asarray(class3.class_data_b()["cycle"], dtype=float)
    name = "WLTC-3b"
    if v_cap_kmh is not None and v_cap_kmh < v.max():
        # GTR 15 capped-speed procedure: trace limited to the vehicle's maximum speed.
        v = np.minimum(v, v_cap_kmh)
        name = f"WLTC-3b (capped {v_cap_kmh:.0f} km/h)"
    t = np.arange(v.size, dtype=float)
    return Cycle(name, t, v / 3.6, "UN GTR 15 WLTC class 3b table (JRC wltp)")


def accel(c: Cycle) -> np.ndarray:
    """Forward-difference acceleration (m/s^2) consistent with a backward-facing 1 Hz sim."""
    a = np.zeros_like(c.v)
    a[:-1] = np.diff(c.v) / np.diff(c.t)
    return a
