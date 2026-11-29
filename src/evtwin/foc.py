"""Field-oriented control of the EMRAX 188 PMSM with an averaged SVPWM inverter.

Chain per control period Ts (10 kHz):
  measure i_abc -> Clarke -> Park(theta) -> PI (d, q) + decoupling -> v_dq* -> circle limit
  (|v| <= Vdc/sqrt3, d-axis first) -> inverse Park -> SVPWM duties (min-max injection)
  -> averaged phase voltages -> applied one period later (computation delay).
Plant: continuous dq PMSM, RK4 with two sub-steps per Ts.
Current PI by pole-zero cancellation: Kp = wc*L, Ki = wc*R  -> closed loop ~ wc/(s+wc).
Speed PI: Kp = J*ww/kt, Ki = Kp*ww/4 (PI zero a quarter of the speed bandwidth), anti-windup by
back-calculation. Regen: the speed loop's negative q-current is clamped to the torque the BMS
charge-current limit allows (t_min_fn).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import control as ct
import numpy as np

from .motor import PMSM
from .params import CONTROL, value

SQRT3 = math.sqrt(3.0)
Num = float | np.ndarray


# --------------------------------------------------------------------------- transforms
def clarke(a: Num, b: Num, c: Num) -> tuple[Num, Num]:
    """Amplitude-invariant Clarke."""
    alpha = (2 * a - b - c) / 3
    beta = (b - c) / SQRT3
    return alpha, beta


def inv_clarke(alpha: Num, beta: Num) -> tuple[Num, Num, Num]:
    a = alpha
    b = -0.5 * alpha + SQRT3 / 2 * beta
    c = -0.5 * alpha - SQRT3 / 2 * beta
    return a, b, c


def park(alpha: Num, beta: Num, th: Num) -> tuple[Num, Num]:
    c, s = np.cos(th), np.sin(th)
    return alpha * c + beta * s, -alpha * s + beta * c


def inv_park(d: Num, q: Num, th: Num) -> tuple[Num, Num]:
    c, s = np.cos(th), np.sin(th)
    return d * c - q * s, d * s + q * c


def svpwm(v_alpha: float, v_beta: float, vdc: float) -> tuple[float, float, float]:
    """Duty cycles (0..1) by min-max zero-sequence injection (= centred SVPWM)."""
    va = v_alpha
    vb = -0.5 * v_alpha + SQRT3 / 2 * v_beta
    vc = -0.5 * v_alpha - SQRT3 / 2 * v_beta
    v0 = -0.5 * (max(va, vb, vc) + min(va, vb, vc))
    da, db, dc = (min(max(0.5 + (x + v0) / vdc, 0.0), 1.0) for x in (va, vb, vc))
    return da, db, dc


def svpwm_phase_avg(duty: tuple[float, float, float], vdc: float) -> tuple[float, float, float]:
    """Averaged phase-to-neutral voltages of a star load from leg duties."""
    va, vb, vc = (d * vdc for d in duty)
    vn = (va + vb + vc) / 3
    return va - vn, vb - vn, vc - vn


# --------------------------------------------------------------------------- tuning
@dataclass
class Gains:
    kp_d: float
    ki_d: float
    kp_q: float
    ki_q: float
    kp_w: float
    ki_w: float


def tune(m: PMSM, j_eq: float, bw_i_hz: float = value(CONTROL, "bw_current_hz"),
         bw_w_hz: float = value(CONTROL, "bw_speed_hz")) -> Gains:
    wc = 2 * math.pi * bw_i_hz
    kt = 1.5 * m.p * m.psi
    ww = 2 * math.pi * bw_w_hz
    kp_w = j_eq * ww / kt  # A per rad/s
    return Gains(wc * m.ld, wc * m.rs_hot, wc * m.lq, wc * m.rs_hot, kp_w, kp_w * ww / 4)


def loop_analysis(m: PMSM, g: Gains, ts: float) -> dict[str, float]:
    """q-axis current loop with 1.5*Ts delay (computation + PWM), 3rd-order Pade."""
    s = ct.tf("s")
    plant = 1 / (m.lq * s + m.rs_hot)
    pi = g.kp_q + g.ki_q / s
    num, den = ct.pade(1.5 * ts, 3)
    delay = ct.tf(num, den)
    ol = pi * plant * delay
    cl = ct.feedback(ol, 1)
    w = np.logspace(1, 6, 4000)
    mag = np.abs(cl(1j * w))
    bw = float(w[np.argmax(mag < 1 / math.sqrt(2))] / (2 * math.pi))
    gm, pm, _wcg, wcp = ct.margin(ol)
    cl_ideal = ct.feedback(pi * plant, 1)
    bw_ideal = float(ct.bandwidth(cl_ideal) / (2 * math.pi))
    return {"bw_hz": bw, "bw_ideal_hz": bw_ideal, "phase_margin_deg": float(pm),
            "gain_margin_db": float(20 * math.log10(gm)) if np.isfinite(gm) else float("inf"),
            "crossover_hz": float(wcp / (2 * math.pi)), "peak_db": float(20 * np.log10(mag.max())),
            "delay_s": 1.5 * ts}


def bode_data(m: PMSM, g: Gains, ts: float, w: np.ndarray) -> dict[str, list[float]]:
    s = ct.tf("s")
    num, den = ct.pade(1.5 * ts, 3)
    ol = (g.kp_q + g.ki_q / s) * (1 / (m.lq * s + m.rs_hot)) * ct.tf(num, den)
    cl = ct.feedback(ol, 1)
    h = cl(1j * w)
    return {"f_hz": (w / 2 / math.pi).tolist(), "mag_db": (20 * np.log10(np.abs(h))).tolist(),
            "phase_deg": np.degrees(np.unwrap(np.angle(h))).tolist()}


# --------------------------------------------------------------------------- time-domain sim
TimeFn = Callable[[float], float]


@dataclass
class FOCSim:
    m: PMSM
    g: Gains
    vdc: float
    ts: float = 1 / value(CONTROL, "f_ctrl")
    j_eq: float = 0.0147
    i_max: float = 0.0  # peak current limit (A), 0 = motor rating
    # "pi_dec" = PI + measured-current decoupling (textbook), "cvcr" = complex-vector PI with a
    # forward-Euler integrator, "dcvcr" = discrete complex-vector PI, zero placed exactly on the
    # zero-order-hold plant pole exp(-(R/L + j*we)*Ts) (Kim & Sul 2011 style)
    mode: str = "dcvcr"
    # "abc": the inverter holds each leg's duty for a whole PWM period, so the averaged voltage is
    # fixed in the stator frame while the rotor turns (physical); the controller rotates its
    # command to the middle of the period it will be applied in (theta + 1.5*we*Ts).
    # "dq": the voltage is held constant in the rotor frame (idealised; hides angle error).
    hold: str = "abc"
    n_sub: int = 4  # RK4 sub-steps per PWM period

    def run(self, t_end: float, iq_ref_fn: TimeFn | None = None, id_ref_fn: TimeFn | None = None,
            w_ref_fn: TimeFn | None = None, w0: float = 0.0,
            load_fn: Callable[[float, float], float] | None = None, locked: bool = False,
            t_min_fn: Callable[[float], float] | None = None) -> dict[str, np.ndarray]:
        """iq_ref_fn(t) for current-loop tests, or w_ref_fn(t) for the speed loop.

        load_fn(t, w) -> load torque at the motor shaft (N*m); t_min_fn(w) -> most negative
        torque the battery allows (regen limit from the BMS). locked = speed held at w0.
        """
        m, g, ts, vdc = self.m, self.g, self.ts, self.vdc
        p, rs, ld, lq, psi = m.p, m.rs_hot, m.ld, m.lq, m.psi
        i_lim = self.i_max or m.i_max
        v_lim = vdc / SQRT3
        kt = 1.5 * p * psi
        n = int(round(t_end / ts))
        keys = ("t", "id", "iq", "id_ref", "iq_ref", "vd", "vq", "w", "w_ref", "te", "p_dc",
                "da", "db", "dc", "ia", "ib", "ic")
        rec = {k: np.zeros(n) for k in keys}
        i_d = i_q = 0.0
        w = w0
        th = 0.0
        x_d = x_q = x_w = 0.0  # integrators
        # voltage applied this period (computed last period); start from the steady state of a
        # spinning, unloaded machine (back-EMF), not from a short circuit
        def avg_ab(vd: float, vq: float, ang: float) -> tuple[float, float, tuple[float, float, float]]:
            """dq command at angle ang -> SVPWM duties -> averaged alpha-beta phase voltage."""
            ca, sa = math.cos(ang), math.sin(ang)
            duty = svpwm(vd * ca - vq * sa, vd * sa + vq * ca, vdc)
            pa, pb, pc = svpwm_phase_avg(duty, vdc)
            return (2 * pa - pb - pc) / 3, (pb - pc) / SQRT3, duty

        vd_app, vq_app = 0.0, p * w0 * psi
        ua_h, ub_h, duty = avg_ab(vd_app, vq_app, 0.5 * p * w0 * ts)
        abc = self.hold == "abc"

        def f(i_d: float, i_q: float, w: float, th: float, ud: float, uq: float, tl: float
              ) -> tuple[float, float, float, float]:
            if abc:  # stator-frame voltage held over the period, seen from the turning rotor
                c, s = math.cos(th), math.sin(th)
                ud, uq = ua_h * c + ub_h * s, -ua_h * s + ub_h * c
            we = p * w
            did = (ud - rs * i_d + we * lq * i_q) / ld
            diq = (uq - rs * i_q - we * (ld * i_d + psi)) / lq
            te = 1.5 * p * (psi * i_q + (ld - lq) * i_d * i_q)
            dw = 0.0 if locked else (te - tl) / self.j_eq
            return did, diq, dw, p * w

        for k in range(n):
            t = k * ts
            # ---- measurement through abc (exercise the transforms)
            c, s = math.cos(th), math.sin(th)
            al_true, be_true = i_d * c - i_q * s, i_d * s + i_q * c
            ia = al_true
            ib = -0.5 * al_true + SQRT3 / 2 * be_true
            ic = -0.5 * al_true - SQRT3 / 2 * be_true
            al, be = (2 * ia - ib - ic) / 3, (ib - ic) / SQRT3
            imd, imq = al * c + be * s, -al * s + be * c
            # ---- outer loop
            if w_ref_fn is not None:
                w_ref = w_ref_fn(t)
                e_w = w_ref - w
                iq_u = g.kp_w * e_w + x_w
                lo = -i_lim
                if t_min_fn is not None:
                    lo = max(lo, t_min_fn(w) / kt)
                iq_ref = min(max(iq_u, lo), i_lim)
                x_w += g.ki_w * ts * e_w + (iq_ref - iq_u) * 0.5  # back-calculation
            else:
                w_ref = w
                iq_ref = iq_ref_fn(t) if iq_ref_fn else 0.0
            id_ref = id_ref_fn(t) if id_ref_fn else 0.0
            # ---- current PI + decoupling
            we = p * w
            ed, eq = id_ref - imd, iq_ref - imq
            if self.mode == "dcvcr":
                lm = 0.5 * (ld + lq)
                ad = complex(math.exp(-rs / lm * ts) * math.cos(-we * ts),
                             math.exp(-rs / lm * ts) * math.sin(-we * ts))
                gz = g.kp_q * (1 - ad) / ts  # integrator gain (per second), complex
                vd_c = g.kp_d * ed + x_d
                vq_c = g.kp_q * eq + x_q + we * psi
                dx = gz * complex(ed, eq)
                dxd, dxq = dx.real - g.ki_d * ed, dx.imag - g.ki_q * eq
            elif self.mode == "cvcr":
                # Briz del Blanco 2000: C(s) = Kp (s + R/L + j*we)/s, zero on the rotating plant
                # pole; the cross-coupling is cancelled through the integrator, not from stale
                # current samples, so it stays stable at high we*Ts.
                vd_c = g.kp_d * ed + x_d
                vq_c = g.kp_q * eq + x_q + we * psi
                dxd, dxq = -we * g.kp_q * eq, we * g.kp_d * ed
            else:
                vd_c = g.kp_d * ed + x_d - we * lq * imq
                vq_c = g.kp_q * eq + x_q + we * (ld * imd + psi)
                dxd = dxq = 0.0
            # circle limit, d-axis priority
            vd_s = min(max(vd_c, -v_lim), v_lim)
            vq_max = math.sqrt(max(v_lim**2 - vd_s**2, 0.0))
            vq_s = min(max(vq_c, -vq_max), vq_max)
            x_d += (g.ki_d * ed + dxd) * ts + (vd_s - vd_c) * 0.5
            x_q += (g.ki_q * eq + dxq) * ts + (vq_s - vq_c) * 0.5
            # ---- voltage applied during THIS period (the command from the last period)
            th_mid = th + we * ts / 2
            cm, sm = math.cos(th_mid), math.sin(th_mid)
            if not abc:  # idealised: hold the dq command, SVPWM-averaged at the mid-point angle
                ua_h, ub_h, duty = avg_ab(vd_app, vq_app, th_mid)
            ud, uq = ua_h * cm + ub_h * sm, -ua_h * sm + ub_h * cm  # period-mid dq voltage
            # ---- plant RK4
            tl = load_fn(t, w) if load_fn else 0.0
            h = ts / self.n_sub
            p_sum = 0.0
            for _ in range(self.n_sub):
                k1 = f(i_d, i_q, w, th, ud, uq, tl)
                k2 = f(i_d + h / 2 * k1[0], i_q + h / 2 * k1[1], w + h / 2 * k1[2], th + h / 2 * k1[3],
                       ud, uq, tl)
                k3 = f(i_d + h / 2 * k2[0], i_q + h / 2 * k2[1], w + h / 2 * k2[2], th + h / 2 * k2[3],
                       ud, uq, tl)
                k4 = f(i_d + h * k3[0], i_q + h * k3[1], w + h * k3[2], th + h * k3[3], ud, uq, tl)
                i_d += h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
                i_q += h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
                w += h / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
                th += h / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3])
                c, s = math.cos(th), math.sin(th)
                al, be = i_d * c - i_q * s, i_d * s + i_q * c
                p_sum += 1.5 * (ua_h * al + ub_h * be)  # averaged inverter: DC power = AC power
            te = 1.5 * p * (psi * i_q + (ld - lq) * i_d * i_q)
            p_dc = p_sum / self.n_sub
            vals = (t, i_d, i_q, id_ref, iq_ref, ud, uq, w, w_ref, te, p_dc, duty[0], duty[1],
                    duty[2], ia, ib, ic)
            for key, val in zip(keys, vals, strict=True):
                rec[key][k] = val
            vd_app, vq_app = vd_s, vq_s
            if abc:  # duties for the next period, at that period's mid-point angle
                ua_h, ub_h, duty = avg_ab(vd_s, vq_s, th + 0.5 * p * w * ts)
        return rec


def _cross(tt: np.ndarray, yy: np.ndarray, level: float) -> float:
    k = int(np.argmax(yy >= level))
    if k == 0:
        return float(tt[0])
    return float(tt[k - 1] + (level - yy[k - 1]) / (yy[k] - yy[k - 1]) * (tt[k] - tt[k - 1]))


def step_metrics(t: np.ndarray, y: np.ndarray, t0: float, y0: float, y1: float
                 ) -> dict[str, float]:
    """Rise time (linear interpolation between samples), overshoot, 2% settling."""
    m = t >= t0 - 1e-12
    tt, yy = t[m] - t0, (y[m] - y0) / (y1 - y0)
    tr = _cross(tt, yy, 0.9) - _cross(tt, yy, 0.1)
    over = float(max(yy.max() - 1, 0) * 100)
    outside = np.where(np.abs(yy - 1) > 0.02)[0]
    ts2 = float(tt[outside[-1] + 1]) if outside.size and outside[-1] + 1 < tt.size else float("nan")
    return {"rise_10_90_s": tr, "overshoot_pct": over, "settle_2pct_s": ts2,
            "bw_from_rise_hz": 0.35 / tr if tr > 0 else float("nan")}
