import numpy as np
import pytest

from evtwin import canbus
from evtwin.safety import HVSequencer, Precharge


def test_precharge_time_constant():
    pc = Precharge(r_pre=200.0, c_link=500e-6)
    assert pc.t_to(0.95) == pytest.approx(0.1 * np.log(20), rel=1e-9)


def test_normal_sequence_reaches_ready_before_timeout():
    r = HVSequencer(277.0).run(1.0)
    assert r["final_state"] == "READY" and r["fault"] == ""
    assert r["v_link_at_kpos_close"] >= 0.95 * 277.0
    assert r["i_precharge_max_a"] == pytest.approx(277.0 / 200.0, rel=0.01)


@pytest.mark.parametrize("kw,fault", [({"link_short": True}, "PRECHARGE_TIMEOUT"),
                                      ({"welded_pos": True}, "WELD_KPOS"),
                                      ({"hvil_break_at": 0.8}, "HVIL")])
def test_faults_open_everything(kw, fault):
    s = HVSequencer(277.0)
    r = s.run(1.5, **kw)
    assert r["final_state"] == "FAULT" and r["fault"] == fault
    assert not (s.k_neg or s.k_pos or s.k_pre)


def test_crc8_j1850_check_value():
    assert canbus.crc8_j1850(b"123456789") == 0x4B


def test_dbc_loads_and_round_trips():
    db = canbus.load_db()
    ids = [m.frame_id for m in db.messages]
    assert len(ids) == len(set(ids))
    enc = canbus.PackEncoder(db)
    vals = {"PackVoltage": 251.37, "PackCurrent": -88.4, "SOC": 63.5, "PackState": 4, "ContactorPos": 1}
    data = enc.encode("EVP_PackStatus", vals)
    assert canbus.check_frame(db, 0x300, data)
    dec = db.decode_message(0x300, data, decode_choices=False)
    assert dec["PackVoltage"] == pytest.approx(251.37, abs=0.005)
    assert dec["PackCurrent"] == pytest.approx(-88.4, abs=0.05)
    bad = bytearray(data)
    bad[0] ^= 0x01
    assert not canbus.check_frame(db, 0x300, bytes(bad))


def test_bus_load_is_low():
    assert canbus.bus_load(canbus.load_db())["load_pct"] < 10
