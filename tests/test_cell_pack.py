import numpy as np
import pytest

from evtwin.ecm import OCV, Cell, ECMParams
from evtwin.ekf import SensorModel, coulomb_count, ekf_soc, rmse
from evtwin.pack import LFP, Pack
from tests.conftest import needs_data


def toy_cell(q=2.0):
    soc = np.linspace(0, 1, 11)
    ocv = OCV(soc, 3.0 + 1.2 * soc)
    one = np.ones(2)
    par = ECMParams(np.array([0.0, 1.0]), 0.02 * one, 0.01 * one, 5.0 * one, 0.01 * one, 100.0 * one)
    return Cell(ocv, par, q)


def test_charge_conservation():
    c = toy_cell(2.0)
    t = np.arange(0, 3601.0)
    r = c.simulate(t, np.full(t.size, 1.0), 0.9)
    assert r["soc"][-1] == pytest.approx(0.9 - 1.0 / 2.0, abs=1e-9)


def test_rc_reaches_steady_state_overpotential():
    c = toy_cell()
    t = np.arange(0, 2000.0)
    r = c.simulate(t, np.full(t.size, 1.0), 0.5)
    assert r["v1"][-1] == pytest.approx(0.01, rel=1e-3)
    assert r["v2"][-1] == pytest.approx(0.01, rel=1e-3)


def test_rest_voltage_equals_ocv():
    c = toy_cell()
    t = np.arange(0, 100.0)
    r = c.simulate(t, np.zeros(t.size), 0.4)
    assert np.allclose(r["v"], 3.0 + 1.2 * 0.4)


def test_ekf_converges_from_wrong_start_on_model_data():
    c = toy_cell()
    t = np.arange(0, 3000.0)
    i = 1.0 + 0.8 * np.sin(t / 30)
    sim = c.simulate(t, i, 0.9)
    im, vm = SensorModel(i_bias=0.0).corrupt(i, sim["v"], np.random.default_rng(0))
    e = ekf_soc(c, t, im, vm, 0.6, r_v=0.01**2)
    late = t > 600
    assert rmse(e["soc"][late], sim["soc"][late]) < 0.01
    cc = coulomb_count(t, im, c.q_ah, 0.6)
    assert rmse(cc[late], sim["soc"][late]) > 0.25


def test_pack_static_figures():
    c = toy_cell(105.0)
    p = Pack(LFP, c, 76, 1, (0.1, 0.9))
    assert p.e_nom_kwh == pytest.approx(76 * 105 * 3.2 / 1000)
    assert p.v_max == pytest.approx(76 * 3.65)
    assert p.mass > p.cell_mass


def test_pack_energy_balance_on_discharge():
    c = toy_cell(105.0)
    p = Pack(LFP, c, 10, 1, (0.1, 0.9))
    p.reset(0.9, 25.0)
    e_out = 0.0
    for _ in range(3600):
        v = p.terminal_v(50.0)
        e_out += v * 50.0
        p.step(50.0, 1.0)
    # terminal energy + losses = OCV energy (integral of OCV * I)
    assert e_out / 3.6e6 < p.n_s * 50 * (3.0 + 1.2 * 0.9) / 1000


@needs_data
def test_hg2_fit_quality_and_validation():
    from evtwin.hg2 import fitted_cell, load

    cell, fits = fitted_cell("25degC")
    assert np.mean([f.rmse_mv for f in fits]) < 5.0
    assert 2.7 < cell.q_ah < 3.1  # HG2 nominal 3.0 Ah
    tr = load("UDDS_25degC")
    sim = cell.simulate(tr.t, tr.i, 1.0)
    truth = 1 - (tr.ah - tr.ah[0]) / cell.q_ah
    m = truth > 0.1
    assert rmse(sim["v"][m], tr.v[m]) < 0.015
