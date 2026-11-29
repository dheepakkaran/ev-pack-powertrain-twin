"""LFP cell model for the pack: 2-RC fitted to a PyBaMM DFN (Prada2013, A123 26650 LFP) HPPC,
then scaled to the 105 Ah EVE LF105 prismatic cell.

Why: no public dynamic test exists for the LF105, but its chemistry (LFP / graphite) matches the
peer-reviewed Prada2013 parameter set. OCV shape and time constants carry over; resistances are
scaled by capacity (2.3 Ah -> 105 Ah) and R0 is floored at the LF105 datasheet 1 kHz AC
impedance bound (0.5 mOhm) so the pack is never more optimistic than the datasheet.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .ecm import OCV, Cell, ECMParams
from .hg2 import Trace, fit_hppc_global
from .params import CELLS, value

CACHE = Path(__file__).resolve().parents[2] / "results" / "cache"
LF105 = CELLS["LFP_EVE_LF105"]


def _pybamm_run(steps: list[str], initial_soc: float = 1.0) -> Trace:
    import pybamm  # heavy import kept local

    pv = pybamm.ParameterValues("Prada2013")
    sim = pybamm.Simulation(pybamm.lithium_ion.DFN(), parameter_values=pv,
                            experiment=pybamm.Experiment(steps, period="1 second"))
    sol = sim.solve(initial_soc=initial_soc)
    t = sol["Time [s]"].entries
    keep = np.concatenate([[True], np.diff(t) > 1e-6])
    return Trace(t[keep] - t[0], sol["Voltage [V]"].entries[keep],
                 sol["Current [A]"].entries[keep],
                 sol["Discharge capacity [A.h]"].entries[keep],
                 np.full(keep.sum(), 25.0))


def pybamm_hppc() -> tuple[Trace, Trace]:
    c25 = _pybamm_run(["Discharge at C/25 until 2.0 V"])
    block = ["Rest for 1 hour",
             "Discharge at 1C for 10 seconds", "Rest for 40 seconds",
             "Charge at 0.75C for 10 seconds", "Rest for 600 seconds",
             "Discharge at 2C for 10 seconds", "Rest for 40 seconds",
             "Charge at 1C for 10 seconds", "Rest for 600 seconds",
             "Discharge at 0.4C for 900 seconds or until 2.5 V"]
    hppc = _pybamm_run(block * 9)
    return c25, hppc


def build_lf105(force: bool = False) -> tuple[Cell, dict[str, object]]:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "lfp_prada_2rc.json"
    if f.exists() and not force:
        d = json.loads(f.read_text())
    else:
        c25, hppc = pybamm_hppc()
        dis = c25.i > 0
        q_src = float(c25.ah[dis][-1])
        soc = 1 - c25.ah[dis] / q_src
        order = np.argsort(soc)
        grid = np.linspace(0, 1, 201)
        vg = np.maximum.accumulate(np.interp(grid, soc[order], c25.v[dis][order]))
        ocv_src = OCV(grid, vg)
        # fit the 1C/2C pulses: in this experiment the SOC steps run at 0.4C
        hppc_fit = Trace(hppc.t, hppc.v, hppc.i, hppc.ah, hppc.temp)
        par, rmse = fit_hppc_global(_restep(hppc_fit), ocv_src, q_src, i_fit_max=2.0 * q_src)
        d = {"q_src": q_src, "ocv_soc": grid.tolist(), "ocv_v": vg.tolist(),
             "par": par.to_dict(), "fit_rmse_mv": rmse}
        f.write_text(json.dumps(d))
    q_cell = value(LF105, "capacity_ah")
    p = d["par"]
    par_src = ECMParams(*(np.asarray(p[k]) for k in ("soc", "r0", "r1", "tau1", "r2", "tau2")))
    scale = d["q_src"] / q_cell
    par = par_src.scaled(scale)
    r0_floor = value(LF105, "r_ac_1khz")
    par = ECMParams(par.soc, np.maximum(par.r0, r0_floor), par.r1, par.tau1, par.r2, par.tau2)
    ocv = OCV(np.asarray(d["ocv_soc"]), np.asarray(d["ocv_v"]))
    info = {"q_src_ah": d["q_src"], "r_scale": scale, "r0_src_mohm": float(np.mean(p["r0"])) * 1e3,
            "r0_scaled_mohm": float(np.mean(par_src.r0) * scale * 1e3),
            "r0_used_mohm": float(np.mean(par.r0) * 1e3), "r0_floor_mohm": r0_floor * 1e3,
            "fit_rmse_mv": float(d["fit_rmse_mv"]),
            "r1_mohm": float(par.r1[0] * 1e3), "tau1_s": float(par.tau1[0]),
            "r2_mohm": float(par.r2[0] * 1e3), "tau2_s": float(par.tau2[0])}
    return Cell(ocv, par, q_cell), info


def _restep(tr: Trace) -> Trace:
    """fit_hppc splits blocks at 0.5-1.5 A steps (HG2 layout); map our 0.4C steps onto that."""
    q = 2.3
    i = tr.i.copy()
    step = (i > 0.3 * q) & (i < 0.5 * q)
    scaled = np.where(step, 1.0, i)  # tag SOC steps as 1.0 A so hppc_blocks finds them
    # hppc_blocks treats 0.5-1.5 A as a SOC step: lift 0.75C charge pulses (1.7 A) clear of it
    return Trace(tr.t, tr.v, scaled, tr.ah, tr.temp)


def prada_cell() -> Cell:
    """The fitted 2-RC model of the 2.3 Ah source cell itself (no scaling to the LF105)."""
    build_lf105()  # makes sure the cache exists
    d = json.loads((CACHE / "lfp_prada_2rc.json").read_text())
    p = d["par"]
    par = ECMParams(*(np.asarray(p[k]) for k in ("soc", "r0", "r1", "tau1", "r2", "tau2")))
    return Cell(OCV(np.asarray(d["ocv_soc"]), np.asarray(d["ocv_v"])), par, float(d["q_src"]))


def dfn_drive(i_profile: np.ndarray, t: np.ndarray, soc0: float, name: str) -> dict[str, np.ndarray]:
    """PyBaMM DFN (Prada2013) response to a current profile (A, + = discharge), cached."""
    f = CACHE / f"dfn_{name}.npz"
    if f.exists():
        d = np.load(f)
        return {k: d[k] for k in d.files}
    import pybamm

    pv = pybamm.ParameterValues("Prada2013")
    pv["Current function [A]"] = pybamm.Interpolant(t, i_profile, pybamm.t)
    sim = pybamm.Simulation(pybamm.lithium_ion.DFN(), parameter_values=pv,
                            solver=pybamm.IDAKLUSolver())
    sol = sim.solve(t_eval=[float(t[0]), float(t[-1])], t_interp=t, initial_soc=soc0)
    out = {"t": sol["Time [s]"].entries, "v": sol["Voltage [V]"].entries,
           "i": sol["Current [A]"].entries, "ah": sol["Discharge capacity [A.h]"].entries}
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(f, **out)
    return out
