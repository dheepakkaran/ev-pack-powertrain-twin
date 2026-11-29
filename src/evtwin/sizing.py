"""Requirements -> pack: sweep series/parallel counts for both cell candidates, keep the
cheapest pack that meets range, continuous-power, voltage and payload limits."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .cycles import Cycle
from .ecm import Cell
from .motor import DriveMap
from .pack import CellSpec, Pack
from .params import PACK, REQUIREMENTS, VEHICLE, value
from .vehicle import Vehicle, launch_gear, required_gear, run_cycle


def make_vehicle(pack: Pack, two_gear: bool = True) -> Vehicle:
    veh = Vehicle(pack.mass, 1.0)
    veh.gear = required_gear(veh.r_wheel)
    if two_gear:
        veh.gear_low = launch_gear(veh)
    return veh


def p_cont_required(veh: Vehicle, drive: DriveMap, vdc: float,
                    v_kmh: float = value(REQUIREMENTS, "cont_speed")) -> float:
    """Battery power to hold v_kmh on the flat (high gear), incl. drive losses and aux."""
    v = v_kmh / 3.6
    eta = value(VEHICLE, "driveline_eff")
    f = float(veh.road_load(v))
    w = v / veh.r_wheel * veh.gear
    t = f * veh.r_wheel / (veh.gear * eta)
    return float(t * w + drive.loss(t, w, vdc) + value(VEHICLE, "aux_power"))


@dataclass
class Candidate:
    pack: Pack
    veh: Vehicle
    wh_per_km: float
    range_est_km: float
    p_cont_req_w: float
    i_cont_req_a: float
    payload_kg: float
    feasible: bool
    why: str


def evaluate(spec: CellSpec, cell: Cell, n_s: int, n_p: int, window: tuple[float, float],
             drive: DriveMap, cyc: Cycle) -> Candidate:
    pack = Pack(spec, cell, n_s, n_p, window)
    veh = make_vehicle(pack)
    pack.reset(0.5 * (window[0] + window[1]))
    r = run_cycle(veh, pack, drive, cyc)
    whkm = r.wh_per_km
    rng = pack.e_usable_kwh * 1000 / whkm
    v_lo = n_s * float(cell.ocv(window[0]))
    p_req = p_cont_required(veh, drive, v_lo)
    i_req = p_req / v_lo
    payload = value(VEHICLE, "gvw") - veh.kerb_ev
    why = []
    if pack.v_max > value(PACK, "v_max_system"):
        why.append("V_max > system limit")
    if v_lo < value(PACK, "v_min_system"):
        why.append("OCV at soc_lo below system minimum")
    if rng < value(REQUIREMENTS, "range_midc") * value(REQUIREMENTS, "range_margin"):
        why.append("range short")
    if i_req > pack.i_cont:
        why.append("continuous current at 100 km/h over cell rating")
    if payload < value(VEHICLE, "occupants_full"):
        why.append("payload < 4 adults")
    if r.miss_s > 0:
        why.append("misses MIDC trace")
    return Candidate(pack, veh, whkm, rng, p_req, i_req, payload, not why, "; ".join(why) or "ok")


def sweep(spec: CellSpec, cell: Cell, window: tuple[float, float], drive: DriveMap,
          cyc: Cycle, ns_range: range, np_range: range) -> list[Candidate]:
    out = []
    for n_p in np_range:
        for n_s in ns_range:
            out.append(evaluate(spec, cell, n_s, n_p, window, drive, cyc))
    return out


def best(cands: list[Candidate]) -> Candidate | None:
    ok = [c for c in cands if c.feasible]
    if not ok:
        return None
    return min(ok, key=lambda c: (round(c.pack.cost_usd(), -1), c.pack.mass))


def compare_row(c: Candidate) -> dict[str, float | str | int]:
    pk = c.pack
    spec = pk.spec
    cyc_life = spec.v("cycle_life")
    if spec.name.startswith("LFP"):
        vol_cell = spec.v("dim_l") * spec.v("dim_w") * spec.v("dim_h")
    else:
        vol_cell = np.pi / 4 * spec.v("dim_d") ** 2 * spec.v("dim_h")
    vol_l = pk.n_cells * vol_cell / value(PACK, "cell_to_pack_vol") * 1000
    life_km = cyc_life * c.range_est_km
    row: dict[str, float | str | int] = dict(pk.summary())
    row.update({"wh_per_km_midc": c.wh_per_km, "range_est_km": c.range_est_km,
                "pack_volume_l": vol_l, "wh_per_kg_pack": pk.e_nom_kwh * 1000 / pk.mass,
                "cycle_life": cyc_life, "life_km_to_80pct": life_km,
                "cost_inr": pk.cost_usd() * value(PACK, "inr_per_usd"),
                "cost_usd_per_1000km_life": pk.cost_usd() / life_km * 1000,
                "charge_t_max_c": spec.v("t_chg_max"), "payload_kg": c.payload_kg,
                "i_cont_req_a": c.i_cont_req_a, "feasible": c.why})
    return row
