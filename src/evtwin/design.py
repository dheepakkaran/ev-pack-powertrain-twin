"""Shared, cached builders: the drive loss map, the cells, and the chosen packs.

The chosen series/parallel counts are an *output* of the sizing sweep (results/sizing.json); every
later study reads them from there so no design number is typed twice.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from .ecm import OCV, Cell, ECMParams
from .lfp import build_lf105
from .motor import PMSM, DriveMap, Inverter, fit_iron_loss
from .pack import LFP, NMC, CellSpec, Pack
from .params import CELLS, PACK, REQUIREMENTS, value

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
CACHE = RESULTS / "cache"
VDC_GRID = np.linspace(150.0, 470.0, 17)


def write_json(name: str, obj: object) -> Path:
    RESULTS.mkdir(exist_ok=True)
    f = RESULTS / f"{name}.json"
    f.write_text(json.dumps(obj, indent=1, default=_np_default) + "\n")
    return f


def read_json(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text())


def _np_default(o: object) -> object:
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


@lru_cache(maxsize=1)
def drive_map() -> DriveMap:
    """Motor + inverter loss map, cached to results/cache/drive_map.npz (~15 s to build)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "drive_map.npz"
    m, inv = PMSM(), Inverter()
    if f.exists():
        d = np.load(f)
        m.k_fe = float(d["k_fe"])
        if np.array_equal(d["vdc_grid"], VDC_GRID):
            return DriveMap(m, inv, d["vdc_grid"], d["w_grid"], d["t_grid"], d["p_loss"], d["t_env"])
    fit_iron_loss(m, 350.0)
    dm = DriveMap.build(m, inv, VDC_GRID)
    np.savez(f, k_fe=m.k_fe, vdc_grid=dm.vdc_grid, w_grid=dm.w_grid, t_grid=dm.t_grid,
             p_loss=dm.p_loss, t_env=dm.t_env)
    return dm


@lru_cache(maxsize=1)
def lfp_cell() -> Cell:
    return build_lf105()[0]


@lru_cache(maxsize=1)
def nmc_cell() -> Cell:
    """Samsung 50E pack cell: no public dynamic test exists, so the LG HG2 fit (also an NMC-class
    cylinder with the same 2.5-4.2 V window) is reused: OCV shape as measured, resistances scaled
    by capacity (HG2 Ah / 50E Ah) and R0 floored at the 50E datasheet 1 kHz impedance, like the
    LFP cell. Approximation, see FAILURES.md."""
    from .hg2 import fitted_cell

    hg2, _ = fitted_cell()
    spec = CELLS["NMC_SAMSUNG_50E"]
    scale = hg2.q_ah / value(spec, "capacity_ah")
    par = hg2.par.scaled(scale)
    r0 = np.maximum(par.r0, value(spec, "r_ac_1khz"))
    par = ECMParams(par.soc, r0, par.r1, par.tau1, par.r2, par.tau2)
    return Cell(OCV(hg2.ocv.soc, hg2.ocv.v), par, value(spec, "capacity_ah"))


def soc_window(spec: CellSpec) -> tuple[float, float]:
    if spec.name.startswith("LFP"):
        return value(REQUIREMENTS, "soc_lo"), value(REQUIREMENTS, "soc_hi")
    w = value(PACK, "nmc_soc_window")
    return 0.5 - w / 2, 0.5 + w / 2


def chosen(chem: str = "LFP") -> Pack:
    """The pack picked by the sizing sweep (results/sizing.json)."""
    d = read_json("sizing")["chosen"][chem]
    spec, cell = (LFP, lfp_cell()) if chem == "LFP" else (NMC, nmc_cell())
    return Pack(spec, cell, int(d["n_s"]), int(d["n_p"]), soc_window(spec))
