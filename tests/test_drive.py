import math

import numpy as np
import pytest

from evtwin.foc import (
    FOCSim,
    clarke,
    inv_clarke,
    inv_park,
    loop_analysis,
    park,
    step_metrics,
    svpwm,
    svpwm_phase_avg,
    tune,
)
from evtwin.motor import PMSM, RPM, Inverter


def test_clarke_park_round_trip():
    th = np.linspace(0, 6, 7)
    d, q = 3.0, -2.0
    al, be = inv_park(d, q, th)
    a, b, c = inv_clarke(al, be)
    assert np.allclose(a + b + c, 0)
    d2, q2 = park(*clarke(a, b, c), th)
    assert np.allclose(d2, d) and np.allclose(q2, q)


def test_svpwm_reproduces_command_in_linear_range():
    vdc = 300.0
    for ang in np.linspace(0, 2 * math.pi, 13):
        mag = 0.95 * vdc / math.sqrt(3)
        va, vb = mag * math.cos(ang), mag * math.sin(ang)
        duty = svpwm(va, vb, vdc)
        assert all(0.0 <= x <= 1.0 for x in duty)
        al, be = clarke(*svpwm_phase_avg(duty, vdc))
        assert al == pytest.approx(va, abs=1e-9) and be == pytest.approx(vb, abs=1e-9)


def test_torque_calibrated_to_datasheet_peak():
    m = PMSM()
    assert float(m.torque(0.0, m.i_max)) == pytest.approx(100.0, rel=1e-6)


def test_steady_state_solver_respects_voltage_and_current():
    m = PMSM()
    vdc = 250.0
    op = m.solve(np.array([60.0]), np.array([6000 * RPM]), vdc)
    assert op["ok"][0]
    assert math.hypot(op["vd"][0], op["vq"][0]) <= m.m_max * vdc / math.sqrt(3) + 1e-9
    assert op["id"][0] < 0  # field weakening needed at 6000 rpm on 250 V


def test_inverter_regen_moves_conduction_to_diodes():
    inv = Inverter()
    mot = inv.losses(np.array([200.0]), 300.0, np.array([0.9]), np.array([0.95]))
    gen = inv.losses(np.array([200.0]), 300.0, np.array([0.9]), np.array([-0.95]))
    assert mot["total"][0] > 0 and gen["total"][0] > 0
    assert mot["sw"][0] == pytest.approx(gen["sw"][0])


def test_current_loop_margins_and_step():
    m = PMSM()
    g = tune(m, m.j)
    lp = loop_analysis(m, g, 1e-4)
    assert lp["phase_margin_deg"] > 45
    assert lp["crossover_hz"] == pytest.approx(500, rel=0.02)
    r = FOCSim(m, g, 300.0).run(0.01, iq_ref_fn=lambda t: 80.0 if t >= 0.002 else 0.0, locked=True)
    sm = step_metrics(r["t"], r["iq"], 0.002, 0, 80)
    assert sm["overshoot_pct"] < 5 and sm["rise_10_90_s"] < 1e-3


def test_complex_vector_pi_beats_textbook_pi_at_speed():
    m = PMSM()
    g = tune(m, m.j)
    over = {}
    for mode in ("pi_dec", "dcvcr"):
        r = FOCSim(m, g, 300.0, mode=mode).run(0.012, iq_ref_fn=lambda t: 80.0 if t >= 0.002 else 0.0,
                                               w0=5000 * RPM, locked=True)
        over[mode] = step_metrics(r["t"], r["iq"], 0.002, 0, 80)["overshoot_pct"]
    assert over["dcvcr"] < over["pi_dec"]


def test_power_balance_dq_vs_abc():
    m = PMSM()
    g = tune(m, m.j)
    r = FOCSim(m, g, 300.0).run(0.01, iq_ref_fn=lambda t: 50.0, w0=3000 * RPM, locked=True)
    k = -1  # steady state: electrical power = shaft power + copper loss (L di/dt ~ 0)
    w = 3000 * RPM
    p_cu = 1.5 * m.rs_hot * (r["id"][k] ** 2 + r["iq"][k] ** 2)
    assert r["p_dc"][k] == pytest.approx(r["te"][k] * w + p_cu, rel=0.01)


def test_stator_and_rotor_frame_hold_agree_at_standstill_only():
    m = PMSM()
    g = tune(m, m.j)

    def ref(t):
        return 80.0 if t >= 0.002 else 0.0

    res = {}
    for w0 in (0.0, 5500 * RPM):
        a = FOCSim(m, g, 243.0, hold="abc").run(0.008, iq_ref_fn=ref, w0=w0, locked=True)
        b = FOCSim(m, g, 243.0, hold="dq").run(0.008, iq_ref_fn=ref, w0=w0, locked=True)
        res[w0] = float(np.max(np.abs(a["iq"] - b["iq"])))
    assert res[0.0] < 1e-9
    assert res[5500 * RPM] > 1.0  # the rotor turns 0.58 rad per period: the hold frame matters
