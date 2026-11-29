"""Load the LG 18650HG2 public dataset and fit the 2-RC model to its HPPC test.

Dataset sign convention: current < 0 while discharging. Here we flip it (I > 0 = discharge).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy.io as sio
from scipy.optimize import least_squares

from .ecm import OCV, Cell, ECMParams

DATA = Path(__file__).resolve().parents[2] / "data" / "lg_hg2"


@dataclass
class Trace:
    t: np.ndarray
    v: np.ndarray
    i: np.ndarray  # + = discharge
    ah: np.ndarray  # cumulative discharged Ah (+)
    temp: np.ndarray


def load(name: str, data_dir: Path = DATA) -> Trace:
    m = sio.loadmat(data_dir / f"{name}.mat", squeeze_me=True, struct_as_record=False)["meas"]
    t = np.asarray(m.Time, float)
    keep = np.concatenate([[True], np.diff(t) > 0])  # drop duplicate time stamps
    return Trace(t[keep] - t[0], np.asarray(m.Voltage, float)[keep],
                 -np.asarray(m.Current, float)[keep], -np.asarray(m.Ah, float)[keep],
                 np.asarray(m.Battery_Temp_degC, float)[keep])


def ocv_from_c20(tr: Trace) -> tuple[OCV, float]:
    """OCV(SOC) from the C/20 discharge; capacity = Ah to the 2.8 V cut-off.

    The C/20 curve sits ~R*0.15 A (a few mV) below true OCV; HPPC fitting re-anchors the level
    at every SOC block on the measured 1 h rest voltage, so this offset does not enter R0.
    """
    dis = tr.i > 0.05
    idx = np.where(dis)[0]
    ah = tr.ah[idx] - tr.ah[idx[0]]
    q = float(ah[-1])
    soc = 1 - ah / q
    order = np.argsort(soc)
    s, v = soc[order], tr.v[idx][order]
    grid = np.linspace(0, 1, 201)
    vg = np.interp(grid, s, v)
    vg = np.maximum.accumulate(vg)  # enforce monotonic OCV
    return OCV(grid, vg), q


def hppc_blocks(tr: Trace) -> list[tuple[int, int]]:
    """Split the HPPC record at the long ~0.9 A SOC-step discharges (between them: pulses)."""
    stepping = (tr.i > 0.5) & (tr.i < 1.5)
    edges = np.where(np.diff(stepping.astype(int)) == -1)[0]  # end of each SOC step
    starts = [0] + list(edges + 1)
    blocks = []
    for a, b in zip(starts, starts[1:] + [tr.t.size - 1], strict=False):
        seg_end = b
        st = np.where(stepping[a:b])[0]
        if st.size:
            seg_end = a + st[0]
        if seg_end - a > 50:
            blocks.append((a, seg_end))
    return blocks


def _sim_block(theta: np.ndarray, t: np.ndarray, i: np.ndarray, v_rest: float,
               dvds: float, q: float) -> np.ndarray:
    r0, r1, t1, r2, t2 = np.exp(theta)
    dt = np.diff(t, prepend=t[0])
    v1 = np.zeros_like(t)
    v2 = np.zeros_like(t)
    for k in range(1, t.size):
        a1, a2 = np.exp(-dt[k] / t1), np.exp(-dt[k] / t2)
        v1[k] = a1 * v1[k - 1] + r1 * (1 - a1) * i[k - 1]
        v2[k] = a2 * v2[k - 1] + r2 * (1 - a2) * i[k - 1]
    ah = np.concatenate([[0], np.cumsum(i[:-1] * dt[1:])]) / 3600
    ocv = v_rest - dvds * ah / q
    return ocv - v1 - v2 - r0 * i


@dataclass
class BlockFit:
    soc: float
    theta: np.ndarray
    rmse_mv: float


def fit_hppc(tr: Trace, ocv: OCV, q: float, i_fit_max: float = 12.0
             ) -> tuple[ECMParams, list[BlockFit]]:
    """Fit R0,R1,tau1,R2,tau2 per SOC block on pulses up to i_fit_max (4C) + their rests."""
    fits: list[BlockFit] = []
    for a0, b0 in hppc_blocks(tr):
        pulses = np.where(np.abs(tr.i[a0:b0]) > 2.0)[0]
        if pulses.size == 0 or not np.any(tr.i[a0:b0] > 2.0):
            continue  # no discharge pulse: the final charge-back segment, not an HPPC block
        a = a0 + max(pulses[0] - 1, 0)  # last rested sample before the first pulse
        big = np.where(tr.i[a0:b0] > i_fit_max + 0.5)[0]  # first pulse above the fit range
        b = a0 + big[0] - 1 if big.size else b0
        t, i, v = tr.t[a:b], tr.i[a:b], tr.v[a:b]
        soc0 = 1 - (tr.ah[a] - tr.ah[0]) / q
        if soc0 < 0.03 or v.min() < 2.85:
            continue  # cut-off clipped pulses distort the fit
        v_rest = float(v[0])
        dvds = float(ocv.slope(soc0))
        x0 = np.log([0.02, 0.01, 3.0, 0.01, 60.0])
        lb = np.log([1e-3, 1e-4, 0.3, 1e-4, 15.0])
        ub = np.log([0.2, 0.2, 15.0, 0.2, 2000.0])
        res = least_squares(lambda th, t=t, i=i, v=v, vr=v_rest, d=dvds:
                            _sim_block(th, t, i, vr, d, q) - v,
                            x0, bounds=(lb, ub), x_scale=1.0)
        rmse = float(np.sqrt(np.mean(res.fun**2)) * 1e3)
        fits.append(BlockFit(float(soc0), res.x, rmse))
    fits.sort(key=lambda f: f.soc)
    soc = np.array([f.soc for f in fits])
    th = np.exp(np.array([f.theta for f in fits]))
    par = ECMParams(soc, th[:, 0], th[:, 1], th[:, 2], th[:, 3], th[:, 4])
    return par, fits


def fitted_cell(temp: str = "25degC") -> tuple[Cell, list[BlockFit]]:
    c20 = load(f"C20_{temp}")
    ocv, q = ocv_from_c20(c20)
    par, fits = fit_hppc(load(f"HPPC_{temp}"), ocv, q)
    # Lift the C/20 curve by its own I*R drop (I ~ C/20, R = R0+R1+R2 at that SOC).
    i_c20 = float(np.median(c20.i[c20.i > 0.05]))
    r0, r1, _, r2, _ = par.at(ocv.soc)
    ocv = OCV(ocv.soc, ocv.v + i_c20 * (r0 + r1 + r2))
    return Cell(ocv, par, q), fits


def fit_hppc_global(tr: Trace, ocv: OCV, q: float, i_fit_max: float,
                    soc_range: tuple[float, float] = (0.15, 0.95)) -> tuple[ECMParams, float]:
    """One SOC-independent parameter set fitted jointly to all blocks in soc_range.

    Used for the LFP cell, where per-block fits are ill-conditioned (flat OCV, R1/R2 trade
    off). Returns the parameters (as a 2-point flat table) and the joint RMSE in mV.
    """
    windows = []
    for a0, b0 in hppc_blocks(tr):
        pulses = np.where(np.abs(tr.i[a0:b0]) > 0.3 * q)[0]
        if pulses.size == 0:
            continue
        a = a0 + max(pulses[0] - 1, 0)
        big = np.where(tr.i[a0:b0] > i_fit_max + 0.5)[0]
        b = a0 + big[0] - 1 if big.size else b0
        soc0 = 1 - (tr.ah[a] - tr.ah[0]) / q
        if soc_range[0] <= soc0 <= soc_range[1]:
            windows.append((tr.t[a:b], tr.i[a:b], tr.v[a:b], float(tr.v[a]),
                            float(ocv.slope(soc0))))

    def resid(th: np.ndarray) -> np.ndarray:
        return np.concatenate([_sim_block(th, t, i, vr, d, q) - v for t, i, v, vr, d in windows])

    x0 = np.log([0.02, 0.01, 5.0, 0.01, 100.0])
    lb = np.log([1e-4, 1e-5, 0.3, 1e-5, 20.0])
    ub = np.log([0.2, 0.2, 20.0, 0.2, 3000.0])
    res = least_squares(resid, x0, bounds=(lb, ub))
    r0, r1, t1, r2, t2 = np.exp(res.x)
    one = np.ones(2)
    par = ECMParams(np.array([0.0, 1.0]), r0 * one, r1 * one, t1 * one, r2 * one, t2 * one)
    return par, float(np.sqrt(np.mean(res.fun**2)) * 1e3)
