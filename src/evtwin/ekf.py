"""SOC estimation: extended Kalman filter on the 2-RC model vs plain coulomb counting.

State x = [SOC, v1, v2], input I (+ = discharge), output V.
SOH (capacity) estimate: weighted least squares of Ah throughput against the EKF's own SOC
change over a drive, i.e. Q_hat = sum(dAh * dSOC) / sum(dSOC^2).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .ecm import Cell


@dataclass
class SensorModel:
    i_noise: float = 0.02  # A, white, 1 sigma
    i_bias: float = 0.03  # A, constant offset (+ reads more discharge)
    v_noise: float = 0.005  # V, white, 1 sigma

    def corrupt(self, i: np.ndarray, v: np.ndarray, rng: np.random.Generator
                ) -> tuple[np.ndarray, np.ndarray]:
        return (i + self.i_bias + rng.normal(0, self.i_noise, i.size),
                v + rng.normal(0, self.v_noise, v.size))


def coulomb_count(t: np.ndarray, i: np.ndarray, q_ah: float, soc0: float) -> np.ndarray:
    dt = np.diff(t, prepend=t[0])
    ah = np.concatenate([[0.0], np.cumsum(i[:-1] * dt[1:])]) / 3600
    return soc0 - ah / q_ah


class _Table:
    """Uniform-grid linear lookup in plain Python floats (the EKF runs ~10^5 steps per test)."""

    def __init__(self, x: np.ndarray, y: np.ndarray, n: int = 401) -> None:
        self.x0, self.x1 = float(x[0]), float(x[-1])
        self.n = n
        self.h = (self.x1 - self.x0) / (n - 1)
        self.y = np.interp(np.linspace(self.x0, self.x1, n), x, y).tolist()

    def __call__(self, x: float) -> float:
        u = (min(max(x, self.x0), self.x1) - self.x0) / self.h
        k = min(int(u), self.n - 2)
        f = u - k
        return self.y[k] * (1 - f) + self.y[k + 1] * f


def ekf_soc(cell: Cell, t: np.ndarray, i: np.ndarray, v: np.ndarray, soc0: float,
            p0_soc: float = 0.1**2, q_soc: float = 1e-9, q_rc: float = 1e-7,
            r_v: float = 0.010**2, q_ah: float | None = None) -> dict[str, np.ndarray]:
    """Run the EKF. r_v is deliberately larger than the sensor noise to cover model error.

    Same maths as the textbook 3-state EKF (Plett 2004), written out element by element in
    Python floats: F = diag(1, a1, a2), H = [dOCV/dSOC, -1, -1].
    """
    q = cell.q_ah if q_ah is None else q_ah
    par = cell.par
    tab = {k: _Table(par.soc, getattr(par, k)) for k in ("r0", "r1", "tau1", "r2", "tau2")}
    grid = np.linspace(0, 1, 401)
    ocv_t = _Table(grid, cell.ocv(grid))
    slope_t = _Table(grid, cell.ocv.slope(grid))
    n = t.size
    tt, ii, vv = t.tolist(), i.tolist(), v.tolist()
    x0, x1, x2 = soc0, 0.0, 0.0
    # covariance (symmetric), stored as 6 floats
    p00, p01, p02, p11, p12, p22 = p0_soc, 0.0, 0.0, 1e-4, 0.0, 1e-4
    soc = np.empty(n)
    vhat = np.empty(n)
    sig = np.empty(n)
    for k in range(n):
        if k > 0:
            h = tt[k] - tt[k - 1]
            s = x0
            a1, a2 = math.exp(-h / tab["tau1"](s)), math.exp(-h / tab["tau2"](s))
            ik = ii[k - 1]
            x0 = x0 - ik * h / (3600 * q)
            x1 = a1 * x1 + tab["r1"](s) * (1 - a1) * ik
            x2 = a2 * x2 + tab["r2"](s) * (1 - a2) * ik
            hq = max(h, 1e-3)
            p00, p01, p02 = p00 + q_soc * hq, a1 * p01, a2 * p02
            p11, p12, p22 = a1 * a1 * p11 + q_rc * hq, a1 * a2 * p12, a2 * a2 * p22 + q_rc * hq
        y = ocv_t(x0) - x1 - x2 - tab["r0"](x0) * ii[k]
        c0 = slope_t(x0)
        # P H^T with H = [c0, -1, -1]
        ph0 = p00 * c0 - p01 - p02
        ph1 = p01 * c0 - p11 - p12
        ph2 = p02 * c0 - p12 - p22
        sk = c0 * ph0 - ph1 - ph2 + r_v
        k0, k1, k2 = ph0 / sk, ph1 / sk, ph2 / sk
        e = vv[k] - y
        x0, x1, x2 = x0 + k0 * e, x1 + k1 * e, x2 + k2 * e
        x0 = min(max(x0, -0.05), 1.05)
        # P = P - K S K^T  (Joseph-free form, symmetric by construction)
        p00, p01, p02 = p00 - k0 * ph0, p01 - k0 * ph1, p02 - k0 * ph2
        p11, p12, p22 = p11 - k1 * ph1, p12 - k1 * ph2, p22 - k2 * ph2
        soc[k], vhat[k], sig[k] = x0, y, math.sqrt(max(p00, 0.0))
    return {"soc": soc, "v_pred": vhat, "sigma": sig}


def rmse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def capacity_wls(t: np.ndarray, i: np.ndarray, soc_est: np.ndarray, t_skip: float = 600.0
                 ) -> float:
    """Q_hat (Ah) from Ah throughput vs estimated SOC change after the filter has converged."""
    dt = np.diff(t, prepend=t[0])
    ah = np.concatenate([[0.0], np.cumsum(i[:-1] * dt[1:])]) / 3600
    m = t >= t[0] + t_skip
    k0 = np.argmax(m)
    d_ah = ah[m] - ah[k0]
    d_soc = soc_est[k0] - soc_est[m]
    return float(np.sum(d_ah * d_soc) / np.sum(d_soc**2))
