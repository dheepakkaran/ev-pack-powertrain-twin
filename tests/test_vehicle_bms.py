import numpy as np
import pytest

from evtwin.bms import Limits, Protection, simulate_balancing
from evtwin.charging import Charger, cc_cv, obc_efficiency
from evtwin.ecm import OCV, Cell, ECMParams
from evtwin.pack import LFP, Pack
from evtwin.params import VEHICLE, value
from evtwin.vehicle import G, Vehicle, launch_gear, required_gear


def lfp_like(q=105.0):
    soc = np.linspace(0, 1, 21)
    ocv = OCV(soc, 3.0 + 0.3 * soc + 0.35 * np.maximum(soc - 0.95, 0) / 0.05)
    one = np.ones(2)
    return Cell(ocv, ECMParams(np.array([0.0, 1.0]), 6e-4 * one, 2e-4 * one, 15 * one, 1.5e-4 * one,
                               600 * one), q)


def test_road_load_terms():
    v = Vehicle(pack_mass=200.0, gear=7.5)
    f0 = float(v.road_load(1.0))
    assert f0 == pytest.approx(v.mass * G * v.crr + 0.5 * 1.2 * v.cd * v.area, rel=1e-9)
    f_grade = float(v.road_load(0.0, grade=0.1)) - 0.0
    assert f_grade == pytest.approx(v.mass * G * np.sin(np.arctan(0.1)), rel=1e-9)


def test_mass_build_up():
    v = Vehicle(pack_mass=215.0, gear=7.5)
    expected = (value(VEHICLE, "kerb_mass_ice") - value(VEHICLE, "removed_ice_mass") + 7.9
                + value(VEHICLE, "ev_parts_other_mass") + 215.0)
    assert v.kerb_ev == pytest.approx(expected)


def test_gear_ratios_meet_their_requirements():
    v = Vehicle(pack_mass=215.0, gear=1.0)
    g_hi = required_gear(v.r_wheel)
    w_max = 8000 * 2 * np.pi / 60
    assert w_max / g_hi * v.r_wheel * 3.6 == pytest.approx(126.0, rel=1e-6)
    g_lo = launch_gear(v)
    assert g_lo > g_hi


def test_cc_cv_energy_balance():
    p = Pack(LFP, lfp_like(), 20, 1, (0.1, 0.9))
    r = cc_cv(p, Charger(30e3), 0.2, 0.8, 25.0, dt=1.0)
    # energy into the terminals = stored chemical energy + heat (+ RC energy, small)
    soc = np.linspace(0.2, p.soc, 400)
    e_chem = p.n_s * np.trapezoid(p.cell.ocv(soc), soc) * p.cell.q_ah / 1000
    assert r["energy_in_kwh"] == pytest.approx(e_chem + r["pack_heat_kwh"], rel=0.02)
    assert r["i_max_a"] <= p.i_chg_max + 1e-9


def test_hot_pack_charges_slower():
    p = Pack(LFP, lfp_like(), 20, 1, (0.1, 0.9))
    cold = cc_cv(p, Charger(30e3), 0.2, 0.8, 25.0)["time_s"]
    hot = cc_cv(p, Charger(30e3), 0.2, 0.8, 50.0)["time_s"]
    assert hot > cold


def test_obc_efficiency_shape():
    eta = obc_efficiency(np.array([300.0, 1500.0, 3450.0]))
    assert np.all((eta > 0.5) & (eta < 1.0))
    assert eta[1] > eta[0]


def test_balancing_shrinks_spread():
    c = lfp_like()
    off = simulate_balancing(c, 20, days=10, balance=False)
    on = simulate_balancing(c, 20, days=10, balance=True)
    assert on.soc_spread_top[-1] < 0.2 * off.soc_spread_top[-1]
    assert on.usable_ah[-1] > off.usable_ah[-1]


def test_protection_trips_and_stays_quiet():
    lim = Limits.from_spec(LFP, 105.0)
    p = Protection(lim)
    v = np.full(10, 3.3)
    assert not p.check(0.0, 0.5, v, 50.0, 30.0)
    v[3] = 3.8
    p.check(0.5, 0.5, v, -10.0, 30.0)
    assert "OV" in p.check(1.0, 0.5, v, -10.0, 30.0)
