"""CC-CV charging of the pack (DC fast charger or AC through the on-board charger).

Current command each step = min( charger power / terminal voltage, charger current limit,
cell current limit x thermal derating ). When the terminal voltage reaches n_s * V_cv the
charger holds that voltage (CV) and the current tapers. The run stops at the target SOC or when
the CV current falls below the cut-off (C/20).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .pack import Pack
from .params import CHARGING, value


@dataclass
class Charger:
    p_max_w: float
    i_max_a: float = 500.0
    v_max: float = 500.0
    name: str = "DC"


def derate(temp: float, pack: Pack) -> float:
    """1 below derate_start, linear to 0 at the datasheet charge limit; 0 below t_chg_min."""
    t0 = value(CHARGING, "derate_start")
    t1 = pack.spec.v("t_chg_max")
    t0 = min(t0, t1 - 5.0)
    if temp <= pack.spec.v("t_chg_min"):
        return 0.0
    return float(np.clip((t1 - temp) / (t1 - t0), 0.0, 1.0))


def cc_cv(pack: Pack, ch: Charger, soc0: float, soc1: float, t_amb: float, dt: float = 5.0,
          t_limit_h: float = 30.0) -> dict[str, object]:
    pack.t_amb = t_amb
    pack.reset(soc0, t_amb)
    v_cv = pack.n_s * pack.spec.v("v_max")
    i_cut = pack.q_ah / 20
    rec: dict[str, list[float]] = {k: [] for k in ("t", "soc", "i", "v", "p", "temp")}
    t = 0.0
    e_in = loss = 0.0
    t_cc_end = None
    cv = False
    while pack.soc < soc1 and t < t_limit_h * 3600:
        i_cell = pack.i_chg_max * derate(pack.temp, pack)
        emf, r = pack.emf(), pack.r0()
        # CC candidate: current that gives power p at the terminals -> (emf + r i) i = p
        i_p = (-emf + np.sqrt(emf**2 + 4 * r * ch.p_max_w)) / (2 * r)
        i_cmd = min(i_p, ch.i_max_a, i_cell)
        if emf + r * i_cmd >= v_cv:  # would exceed the CV set point -> CV
            i_cmd = max((v_cv - emf) / r, 0.0)
            if not cv:
                cv, t_cc_end = True, t
        if cv and i_cmd < i_cut:
            break
        v_term = emf + r * i_cmd
        rec["t"].append(t)
        rec["soc"].append(pack.soc)
        rec["i"].append(i_cmd)
        rec["v"].append(v_term)
        rec["p"].append(v_term * i_cmd)
        rec["temp"].append(pack.temp)
        heat = pack.step(-i_cmd, dt)
        e_in += v_term * i_cmd * dt
        loss += heat * dt
        t += dt
    arr = {k: np.asarray(v) for k, v in rec.items()}
    return {"time_s": t, "soc_end": pack.soc, "energy_in_kwh": e_in / 3.6e6,
            "pack_heat_kwh": loss / 3.6e6, "temp_max_c": float(arr["temp"].max()),
            "t_cc_end_s": t_cc_end, "i_avg_a": float(arr["i"].mean()),
            "i_max_a": float(arr["i"].max()), "p_max_kw": float(arr["p"].max() / 1e3),
            "trace": {k: v[:: max(1, int(60 / dt))].tolist() for k, v in arr.items()}}


def obc_loss(p_ac: float | np.ndarray, v_ac: float = value(CHARGING, "ac_grid_v")) -> np.ndarray:
    """On-board charger loss (W) at AC input power p_ac: fixed + linear + conduction."""
    i_ac = np.asarray(p_ac, float) / v_ac
    return np.asarray(value(CHARGING, "obc_p_fixed") + value(CHARGING, "obc_k_lin") * p_ac
            + value(CHARGING, "obc_r_eq") * i_ac**2)


def obc_efficiency(p_ac: np.ndarray) -> np.ndarray:
    p_ac = np.asarray(p_ac, float)
    return np.where(p_ac > 0, (p_ac - obc_loss(p_ac)) / np.maximum(p_ac, 1e-9), 0.0)


def ac_charger() -> Charger:
    """15 A Indian socket -> OBC; the DC side power is AC input minus OBC loss."""
    p_ac = value(CHARGING, "ac_grid_v") * value(CHARGING, "ac_socket_a")
    return Charger(p_ac - float(obc_loss(p_ac)), name="AC 230 V / 15 A + OBC")
