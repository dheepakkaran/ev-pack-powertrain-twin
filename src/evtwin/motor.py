"""PMSM (EMRAX 188 MV) steady-state model, torque envelope, loss map; inverter loss model.

dq convention (amplitude-invariant Park):
    vd = Rs*id - we*Lq*iq,   vq = Rs*iq + we*(Ld*id + psi)
    T  = 1.5 * p * (psi*iq + (Ld - Lq)*id*iq)
Voltage limit with SVPWM in the linear range: |v_dq| <= m_max * Vdc / sqrt(3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from .params import INVERTER, MOTOR, value

RPM = 2 * np.pi / 60


@dataclass
class PMSM:
    p: int = int(value(MOTOR, "pole_pairs"))
    rs: float = value(MOTOR, "rs")
    ld: float = value(MOTOR, "ld")
    lq: float = value(MOTOR, "lq")
    psi: float = value(MOTOR, "flux_pm")
    t_max: float = value(MOTOR, "t_peak")
    i_max: float = value(MOTOR, "i_peak_rms") * np.sqrt(2)  # peak phase amplitude
    w_max: float = value(MOTOR, "n_max") * RPM
    j: float = value(MOTOR, "j_rotor")
    p_max: float = value(MOTOR, "p_peak")
    m_max: float = 0.95  # SVPWM headroom kept for the current controller
    # Saturation: torque per amp falls linearly with |i| so that the datasheet peak point
    # (100 N*m at 310 A rms) is met. Without it psi*iq gives 140 N*m at 310 A rms.
    k_sat: float = 0.0
    t_wind: float = 80.0  # winding temperature for Rs (degC)
    k_fe: float = field(default=0.0)

    @property
    def rs_hot(self) -> float:
        return self.rs * (1 + 0.00393 * (self.t_wind - 25.0))

    def __post_init__(self) -> None:
        if self.k_sat == 0.0:
            t_lin = 1.5 * self.p * self.psi * self.i_max  # q-axis only, at peak current
            self.k_sat = 1.0 - self.t_max / t_lin

    def sat(self, i_mag: np.ndarray | float) -> np.ndarray:
        return 1.0 - self.k_sat * np.minimum(np.asarray(i_mag) / self.i_max, 1.0)

    def torque(self, i_d: np.ndarray | float, i_q: np.ndarray | float) -> np.ndarray:
        i_d, i_q = np.asarray(i_d), np.asarray(i_q)
        return 1.5 * self.p * (self.psi * i_q + (self.ld - self.lq) * i_d * i_q) \
            * self.sat(np.hypot(i_d, i_q))

    def t_limit(self, w_m: np.ndarray | float) -> np.ndarray:
        """Datasheet torque/power envelope: min(T_peak, P_peak / w)."""
        w = np.abs(np.asarray(w_m, float))
        with np.errstate(divide="ignore"):
            return np.minimum(self.t_max, np.where(w > 0, self.p_max / np.maximum(w, 1e-9),
                                                   self.t_max))

    def voltages(self, i_d: np.ndarray, i_q: np.ndarray, w_m: np.ndarray | float,
                 rs: float | None = None) -> tuple[np.ndarray, np.ndarray]:
        r = self.rs_hot if rs is None else rs
        we = self.p * np.asarray(w_m)
        vd = r * i_d - we * self.lq * i_q
        vq = r * i_q + we * (self.ld * i_d + self.psi)
        return vd, vq

    def iron_loss(self, w_m: np.ndarray | float, i_d: np.ndarray | float) -> np.ndarray:
        """Iron + mechanical loss ~ k * we^1.5 * (flux/psi)^2 (field weakening lowers it)."""
        we = self.p * np.abs(np.asarray(w_m))
        flux = np.maximum(self.psi + self.ld * np.asarray(i_d), 0.0)
        return self.k_fe * we**1.5 * (flux / self.psi) ** 2

    # ------------------------------------------------------------ operating-point solver
    def solve(self, t_req: np.ndarray, w_m: np.ndarray, vdc: float,
              n_angle: int = 181) -> dict[str, np.ndarray]:
        """Lowest-current (id, iq) that makes |T| and fits the voltage limit.

        Vectorised grid search over the current angle beta in [90, 180] deg (id <= 0) and an
        exact solve of |i| for the torque at each angle. Returns feasibility too.
        """
        t_req = np.atleast_1d(np.asarray(t_req, float))
        w_m = np.atleast_1d(np.asarray(w_m, float))
        t_abs = np.abs(t_req)[:, None]
        beta = np.linspace(np.pi / 2, np.pi, n_angle)[None, :]
        c, s = np.cos(beta), np.sin(beta)
        # T = 1.5p( psi*I*s + (Ld-Lq)*I^2*c*s )  -> quadratic in I
        a = 1.5 * self.p * (self.ld - self.lq) * c * s
        b = 1.5 * self.p * self.psi * s
        i_mag = np.zeros(np.broadcast_shapes(t_abs.shape, beta.shape))
        disc = np.ones_like(i_mag)
        for _ in range(12):  # fixed point on the saturation factor
            t_eff = t_abs / self.sat(np.where(np.isfinite(i_mag), i_mag, self.i_max))
            with np.errstate(invalid="ignore", divide="ignore"):
                disc = b**2 + 4 * a * t_eff
                i_mag = np.where(np.abs(a) > 1e-12,
                                 (-b + np.sqrt(np.maximum(disc, 0))) / (2 * a), t_eff / b)
        i_mag = np.where((disc >= 0) & (i_mag >= 0), i_mag, np.inf)
        i_d = i_mag * c
        i_q = i_mag * s * np.sign(t_req)[:, None]
        i_q = np.where(np.isfinite(i_q), i_q, 0.0)
        i_d = np.where(np.isfinite(i_d), i_d, 0.0)
        vd, vq = self.voltages(i_d, i_q, w_m[:, None] if w_m.size > 1 else w_m)
        v_lim = self.m_max * vdc / np.sqrt(3)
        ok = (np.hypot(vd, vq) <= v_lim) & (i_mag <= self.i_max)
        cost = np.where(ok, i_mag, np.inf)
        k = np.argmin(cost, axis=1)
        rows = np.arange(t_req.size)
        feasible = np.isfinite(cost[rows, k]) & (np.abs(t_req) <= self.t_limit(w_m) + 1e-6) \
            & (np.abs(w_m) <= self.w_max + 1e-9)
        idd = i_d[rows, k]
        iqq = i_q[rows, k]
        vdd = vd[rows, k] if vd.ndim == 2 else vd
        vqq = vq[rows, k] if vq.ndim == 2 else vq
        return {"id": idd, "iq": iqq, "vd": vdd, "vq": vqq, "ok": feasible}

    def losses(self, t_req: np.ndarray, w_m: np.ndarray, vdc: float) -> dict[str, np.ndarray]:
        op = self.solve(t_req, w_m, vdc)
        p_cu = 1.5 * self.rs_hot * (op["id"] ** 2 + op["iq"] ** 2)
        p_fe = self.iron_loss(w_m, op["id"])
        op["p_cu"] = p_cu
        op["p_fe"] = p_fe
        op["p_mech"] = np.asarray(t_req) * np.asarray(w_m)
        return op

    def max_torque(self, w_m: np.ndarray, vdc: float, n_t: int = 101) -> np.ndarray:
        """Torque envelope (motoring) at each speed for a DC-link voltage."""
        w_m = np.atleast_1d(np.asarray(w_m, float))
        t_grid = np.linspace(0, self.t_max, n_t)
        out = np.zeros_like(w_m)
        for i, w in enumerate(w_m):
            op = self.solve(t_grid, np.full_like(t_grid, w), vdc)
            okk = np.where(op["ok"])[0]
            out[i] = t_grid[okk[-1]] if okk.size else 0.0
        return out


def fit_iron_loss(m: PMSM, vdc: float, eta_peak: float = value(MOTOR, "eta_peak")) -> float:
    """Pick k_fe so the motor-only peak efficiency over the map equals the datasheet 96%."""
    w = np.linspace(500, 7500, 29) * RPM
    t = np.linspace(5, m.t_max, 40)
    ww, tt = np.meshgrid(w, t)

    def peak(k: float) -> float:
        m.k_fe = k
        op = m.losses(tt.ravel(), ww.ravel(), vdc)
        pm = op["p_mech"]
        eta = pm / (pm + op["p_cu"] + op["p_fe"])
        eta = np.where(op["ok"], eta, 0)
        return float(eta.max())

    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if peak(mid) > eta_peak:
            lo = mid
        else:
            hi = mid
    m.k_fe = 0.5 * (lo + hi)
    return m.k_fe


# --------------------------------------------------------------------------- inverter
@dataclass
class Inverter:
    vce0: float = value(INVERTER, "vce0")
    vce_ref: float = value(INVERTER, "vce_sat_ref")
    vf0: float = value(INVERTER, "vf0")
    vf_ref: float = value(INVERTER, "vf_ref")
    i_ref: float = value(INVERTER, "i_ref")
    v_ref: float = value(INVERTER, "v_ref")
    e_on: float = value(INVERTER, "eon_ref")
    e_off: float = value(INVERTER, "eoff_ref")
    e_rec: float = value(INVERTER, "erec_ref")
    f_sw: float = value(INVERTER, "f_sw")

    @cached_property
    def r_ce(self) -> float:
        return (self.vce_ref - self.vce0) / self.i_ref

    @cached_property
    def r_f(self) -> float:
        return (self.vf_ref - self.vf0) / self.i_ref

    def losses(self, i_pk: np.ndarray, vdc: float, m: np.ndarray, cos_phi: np.ndarray
               ) -> dict[str, np.ndarray]:
        """Six-switch sinusoidal-PWM losses (Graovac & Purschel 2009, eqs. for one switch x6).

        m = phase-voltage amplitude / (Vdc/2); cos_phi = displacement power factor (signed:
        negative while regenerating, which moves conduction from IGBT to diode).
        """
        i = np.abs(np.asarray(i_pk, float))
        mc = np.asarray(m) * np.asarray(cos_phi)
        p_ct = (1 / (2 * np.pi) + mc / 8) * self.vce0 * i + (1 / 8 + mc / (3 * np.pi)) * self.r_ce * i**2
        p_cd = (1 / (2 * np.pi) - mc / 8) * self.vf0 * i + (1 / 8 - mc / (3 * np.pi)) * self.r_f * i**2
        scale = (i / (np.pi * self.i_ref)) * (vdc / self.v_ref) * self.f_sw
        p_sw = (self.e_on + self.e_off) * scale
        p_rr = self.e_rec * scale
        total = 6 * (np.maximum(p_ct, 0) + np.maximum(p_cd, 0) + p_sw + p_rr)
        return {"cond": 6 * (np.maximum(p_ct, 0) + np.maximum(p_cd, 0)),
                "sw": 6 * (p_sw + p_rr), "total": total}


# --------------------------------------------------------------------------- drive loss map
@dataclass
class DriveMap:
    """Motor + inverter DC-side power map P_dc(T, w, Vdc), built once and interpolated."""

    motor: PMSM
    inverter: Inverter
    vdc_grid: np.ndarray
    w_grid: np.ndarray
    t_grid: np.ndarray
    p_loss: np.ndarray  # [vdc, w, T] total loss W (nan where infeasible)
    t_env: np.ndarray  # [vdc, w] max motoring torque

    @classmethod
    def build(cls, motor: PMSM, inverter: Inverter, vdc_grid: np.ndarray,
              n_w: int = 41, n_t: int = 41) -> DriveMap:
        w_grid = np.linspace(0, motor.w_max, n_w)
        t_grid = np.linspace(-motor.t_max, motor.t_max, n_t)
        p_loss = np.full((vdc_grid.size, n_w, n_t), np.nan)
        t_env = np.zeros((vdc_grid.size, n_w))
        ww, tt = np.meshgrid(w_grid, t_grid, indexing="ij")
        for k, vdc in enumerate(vdc_grid):
            op = motor.losses(tt.ravel(), ww.ravel(), vdc)
            i_pk = np.hypot(op["id"], op["iq"])
            v_pk = np.hypot(op["vd"], op["vq"])
            p_el = 1.5 * (op["vd"] * op["id"] + op["vq"] * op["iq"])
            with np.errstate(invalid="ignore", divide="ignore"):
                cos_phi = np.where(i_pk * v_pk > 0, p_el / (1.5 * i_pk * v_pk), 1.0)
            inv = inverter.losses(i_pk, vdc, v_pk / (vdc / 2), cos_phi)
            loss = op["p_cu"] + op["p_fe"] + inv["total"]
            loss = np.where(op["ok"], loss, np.nan)
            p_loss[k] = loss.reshape(ww.shape)
            t_env[k] = motor.max_torque(w_grid, vdc)
        return cls(motor, inverter, vdc_grid, w_grid, t_grid, p_loss, t_env)

    @cached_property
    def _filled(self) -> np.ndarray:
        return np.where(np.isnan(self.p_loss), np.nanmax(self.p_loss), self.p_loss)

    @staticmethod
    def _frac(x: np.ndarray, grid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Index and weight on a uniform grid (clamped)."""
        u = (np.clip(x, grid[0], grid[-1]) - grid[0]) / (grid[1] - grid[0])
        i = np.minimum(np.floor(u).astype(int), grid.size - 2)
        return i, u - i

    def loss(self, t: np.ndarray | float, w: np.ndarray | float, vdc: np.ndarray | float
             ) -> np.ndarray:
        """Total motor + inverter loss (W), trilinear on the uniform (Vdc, w, T) grid."""
        t, w, vdc = np.broadcast_arrays(np.asarray(t, float), np.asarray(w, float),
                                        np.asarray(vdc, float))
        iv, fv = self._frac(vdc, self.vdc_grid)
        iw, fw = self._frac(np.abs(w), self.w_grid)
        it, ft = self._frac(t, self.t_grid)
        f = self._filled
        out = np.zeros(t.shape)
        for dv in (0, 1):
            for dw in (0, 1):
                for dtt in (0, 1):
                    wgt = ((fv if dv else 1 - fv) * (fw if dw else 1 - fw)
                           * (ft if dtt else 1 - ft))
                    out = out + wgt * f[iv + dv, iw + dw, it + dtt]
        return out

    def t_max(self, w: np.ndarray | float, vdc: np.ndarray | float) -> np.ndarray:
        w, vdc = np.broadcast_arrays(np.asarray(w, float), np.asarray(vdc, float))
        iv, fv = self._frac(vdc, self.vdc_grid)
        iw, fw = self._frac(np.abs(w), self.w_grid)
        e = self.t_env
        return ((1 - fv) * ((1 - fw) * e[iv, iw] + fw * e[iv, iw + 1])
                + fv * ((1 - fw) * e[iv + 1, iw] + fw * e[iv + 1, iw + 1]))
