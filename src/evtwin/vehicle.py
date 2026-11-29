"""Ambassador EV: mass build-up, road load, backward-facing drive-cycle sim, range, performance."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .cycles import Cycle, accel
from .motor import DriveMap
from .pack import Pack
from .params import MOTOR, REQUIREMENTS, VEHICLE, value

G = 9.81


@dataclass
class Vehicle:
    pack_mass: float
    gear: float  # high (cruise) ratio: motor speed / wheel speed
    gear_low: float | None = None  # launch ratio (kept Ambassador gearbox), None = single gear
    v_shift: float = 70 / 3.6  # use gear_low below this speed
    cd: float = value(VEHICLE, "cd")
    crr: float = value(VEHICLE, "crr")
    payload: float = value(VEHICLE, "test_payload")

    @property
    def r_wheel(self) -> float:
        free = value(VEHICLE, "rim_diameter") / 2 + value(VEHICLE, "tyre_width") * value(
            VEHICLE, "tyre_aspect")
        return free * value(VEHICLE, "rolling_radius_factor")

    @property
    def area(self) -> float:
        return value(VEHICLE, "frontal_area_factor") * value(VEHICLE, "width") * value(
            VEHICLE, "height")

    @property
    def kerb_ev(self) -> float:
        return (value(VEHICLE, "kerb_mass_ice") - value(VEHICLE, "removed_ice_mass")
                + value(MOTOR, "mass") + value(VEHICLE, "ev_parts_other_mass") + self.pack_mass)

    @property
    def mass(self) -> float:
        return self.kerb_ev + self.payload

    def gear_at(self, v: float) -> float:
        if self.gear_low is not None and v < self.v_shift:
            return self.gear_low
        return self.gear

    def m_eff(self, gear: float | None = None) -> float:
        """Translational + rotating mass (motor rotor through the gear, four wheels)."""
        g = self.gear if gear is None else gear
        j = value(MOTOR, "j_rotor") * g**2 + 4 * value(VEHICLE, "wheel_inertia_each")
        return self.mass + j / self.r_wheel**2

    def road_load(self, v: np.ndarray | float, grade: float = 0.0) -> np.ndarray:
        v = np.asarray(v, float)
        th = np.arctan(grade)
        roll = np.where(v > 0.01, self.mass * G * self.crr * np.cos(th), 0.0)
        aero = 0.5 * value(VEHICLE, "rho_air") * self.cd * self.area * v**2
        return roll + aero + self.mass * G * np.sin(th)


@dataclass
class SimResult:
    t: np.ndarray
    v: np.ndarray
    p_bat: np.ndarray
    i_bat: np.ndarray
    v_bat: np.ndarray
    soc: np.ndarray
    temp: np.ndarray
    t_motor: np.ndarray
    w_motor: np.ndarray
    p_loss_drive: np.ndarray
    e_regen_wh: float
    e_friction_wh: float
    miss_s: int  # seconds the trace could not be met
    distance_km: float

    @property
    def wh_out(self) -> float:
        return float(np.sum(self.p_bat) / 3600)

    @property
    def wh_per_km(self) -> float:
        return self.wh_out / self.distance_km


def run_cycle(veh: Vehicle, pack: Pack, drive: DriveMap, cyc: Cycle,
              aux_w: float = value(VEHICLE, "aux_power")) -> SimResult:
    """Backward-facing 1 Hz sim; pack state carries over (call repeatedly for range)."""
    eta = value(VEHICLE, "driveline_eff")
    v_min_regen = value(VEHICLE, "regen_min_speed") / 3.6
    a_regen_max = value(VEHICLE, "regen_decel_max") * G
    a = accel(cyc)
    n = cyc.t.size
    out = {k: np.zeros(n) for k in ("p", "i", "vb", "soc", "temp", "tm", "wm", "loss")}
    e_regen = e_fric = 0.0
    miss = 0
    for k in range(n):
        dt = 1.0
        v0 = cyc.v[k]
        v1 = cyc.v[k + 1] if k + 1 < n else v0
        vm = 0.5 * (v0 + v1)
        gr = veh.gear_at(vm)
        f = veh.m_eff(gr) * a[k] + float(veh.road_load(vm))
        w_m = vm / veh.r_wheel * gr
        vdc = pack.terminal_v(0.0)
        t_env = float(drive.t_max(w_m, vdc))
        if f >= 0:
            t_m = f * veh.r_wheel / (gr * eta)
            if t_m > t_env:
                miss += 1
                t_m = t_env
        else:
            t_req = f * veh.r_wheel * eta / gr
            t_cap = -veh.m_eff(gr) * a_regen_max * veh.r_wheel * eta / gr
            t_m = max(t_req, t_cap, -t_env) if vm > v_min_regen else 0.0
            # battery charge-current limit (BMS): soc above 95% -> taper to zero at 100%
            i_lim = pack.i_chg_max * float(np.clip((1.0 - pack.soc) / 0.05, 0, 1))
            if pack.temp >= 55.0 or pack.temp <= 0.0:
                i_lim = 0.0
            p_lim = -i_lim * vdc
            loss = float(drive.loss(t_m, w_m, vdc))
            if t_m * w_m + loss < p_lim:  # shrink regen torque to fit the charge limit
                t_m = min(0.0, (p_lim - loss) / max(w_m, 1e-6))
            e_fric += (t_m - t_req) * w_m / 3600 if t_req < t_m else 0.0
        loss = float(drive.loss(t_m, w_m, vdc)) if w_m > 0 or t_m != 0 else 0.0
        p_dc = t_m * w_m + loss
        p_b = p_dc + aux_w
        i_b = pack.current_for_power(p_b)
        if i_b > pack.i_pulse:
            i_b = pack.i_pulse
            miss += 1
        out["vb"][k] = pack.terminal_v(i_b)
        out["p"][k] = out["vb"][k] * i_b
        out["i"][k] = i_b
        out["soc"][k] = pack.soc
        out["temp"][k] = pack.temp
        out["tm"][k] = t_m
        out["wm"][k] = w_m
        out["loss"][k] = loss
        if p_dc < 0:
            e_regen += -p_dc * dt / 3600
        pack.step(i_b, dt)
    dist = float(np.trapezoid(cyc.v, cyc.t) / 1000)
    return SimResult(cyc.t, cyc.v, out["p"], out["i"], out["vb"], out["soc"], out["temp"],
                     out["tm"], out["wm"], out["loss"], e_regen, e_fric, miss, dist)


def range_test(veh: Vehicle, pack: Pack, drive: DriveMap, cyc: Cycle, soc_start: float,
               soc_end: float, t_amb: float = 30.0, max_cycles: int = 60) -> dict[str, float]:
    """Repeat the cycle from soc_start until SOC reaches soc_end (or the cell cut-off)."""
    pack.t_amb = t_amb
    pack.reset(soc_start, t_amb)
    dist = wh = 0.0
    n_cyc = 0
    t_max = t_amb
    miss = 0
    last: SimResult | None = None
    while n_cyc < max_cycles:
        snap = (pack.soc, pack.v1, pack.v2, pack.temp, pack.ah_out)
        r = run_cycle(veh, pack, drive, cyc)
        miss += r.miss_s
        below = np.where((r.soc <= soc_end) | (r.v_bat <= pack.v_min))[0]
        if below.size:  # partial last cycle: count distance up to the crossing
            k = int(below[0])
            dist += float(np.trapezoid(cyc.v[:k + 1], cyc.t[:k + 1]) / 1000)
            wh += float(np.sum(r.p_bat[:k]) / 3600)
            t_max = max(t_max, float(r.temp[:k + 1].max()))
            pack.soc, pack.v1, pack.v2, pack.temp, pack.ah_out = snap
            break
        dist += r.distance_km
        wh += r.wh_out
        t_max = max(t_max, float(r.temp.max()))
        n_cyc += 1
        last = r
    return {"range_km": dist, "wh_per_km": wh / dist if dist else float("nan"),
            "battery_wh": wh, "cycles_full": n_cyc, "trace_miss_s": miss,
            "pack_temp_max": t_max,
            "regen_wh_per_cycle": last.e_regen_wh if last else float("nan"),
            "friction_wh_per_cycle": last.e_friction_wh if last else float("nan")}


def wheel_force_max(veh: Vehicle, drive: DriveMap, v: np.ndarray | float, vdc: float, i_lim: float,
                    gear: float) -> np.ndarray:
    """Max tractive force (N) at speeds v for a DC voltage and battery current cap."""
    eta = value(VEHICLE, "driveline_eff")
    v = np.atleast_1d(np.asarray(v, float))
    w_m = v / veh.r_wheel * gear
    t = drive.t_max(w_m, vdc) * (w_m <= drive.motor.w_max)
    p_cap = vdc * i_lim - value(VEHICLE, "aux_power")
    for _ in range(40):  # shrink torque until DC power fits the battery current cap
        p = t * w_m + drive.loss(t, w_m, vdc)
        t = np.where(p > p_cap, t * 0.97, t)
    return t * gear * eta / veh.r_wheel


def performance(veh: Vehicle, pack: Pack, drive: DriveMap, soc: float) -> dict[str, float]:
    """0-60 km/h, top speed (pulse + continuous current), max grade at standstill at GVW."""
    pack.reset(soc)
    vdc0 = pack.terminal_v(pack.i_pulse * 0.5)
    gears = [veh.gear] if veh.gear_low is None else [veh.gear_low, veh.gear]

    def f_best(v: np.ndarray, i_lim: float) -> np.ndarray:
        return np.max([wheel_force_max(veh, drive, v, vdc0, i_lim, g) for g in gears], axis=0)

    v, t, dt = 0.0, 0.0, 0.02
    while v < 60 / 3.6 and t < 60:
        gr = veh.gear_at(v)
        f = float(wheel_force_max(veh, drive, max(v, 0.01), vdc0, pack.i_pulse, gr)[0])
        v += (f - float(veh.road_load(v))) / veh.m_eff(gr) * dt
        t += dt
    vs = np.linspace(5, 200, 391) / 3.6
    rl = veh.road_load(vs)

    def vmax(i_lim: float) -> float:
        ok = vs[f_best(vs, i_lim) >= rl]
        return float(ok.max() * 3.6) if ok.size else 0.0

    m_gvw = value(VEHICLE, "gvw")
    s = float(f_best(np.array([0.05]), pack.i_pulse)[0]) / (m_gvw * G)
    th = 0.0
    for _ in range(50):  # sin(th) + crr*cos(th) = s
        th = float(np.arcsin(np.clip(s - veh.crr * np.cos(th), -1, 1)))
    return {"t_0_60_s": t, "v_top_kmh": vmax(pack.i_pulse), "v_cont_kmh": vmax(pack.i_cont),
            "grade_max": float(np.tan(th)), "vdc_used": vdc0}


def required_gear(r_wheel: float, v_top_kmh: float = value(REQUIREMENTS, "top_speed"),
                  margin: float = 1.05) -> float:
    """Highest ratio that still reaches top speed x margin at the motor's limiting speed."""
    return value(MOTOR, "n_max") * 2 * np.pi / 60 * r_wheel / (v_top_kmh * margin / 3.6)


def launch_gear(veh: Vehicle, grade: float = value(REQUIREMENTS, "grade_start"),
                margin: float = 1.05) -> float:
    """Lowest ratio that starts the car at GVW on `grade` with the motor's peak torque."""
    eta = value(VEHICLE, "driveline_eff")
    th = np.arctan(grade)
    f = value(VEHICLE, "gvw") * G * (np.sin(th) + veh.crr * np.cos(th))
    return float(f * veh.r_wheel / (value(MOTOR, "t_peak") * eta) * margin)
