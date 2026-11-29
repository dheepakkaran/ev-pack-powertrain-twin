import numpy as np
import pytest

from evtwin.cycles import accel, midc, wltc_class3b
from evtwin.params import SOURCES, all_tables

KINDS = {"spec", "datasheet", "regulation", "market", "dataset", "design", "assumption"}


def test_every_input_has_kind_unit_and_source():
    for name, table in all_tables().items():
        for key, p in table.items():
            assert p.kind in KINDS, (name, key)
            assert p.source.strip(), (name, key)
            assert p.unit, (name, key)
            assert "journal" not in p.source.lower(), "Journal[suma] numbers must never be used"


def test_source_keys_cited_exist():
    for table in all_tables().values():
        for p in table.values():
            head = p.source.split(":")[0].strip()
            if head.islower() and "_" in head and " " not in head:
                assert head in SOURCES, head


def test_wltc_class3b_matches_gtr15():
    c = wltc_class3b()
    assert c.duration_s == pytest.approx(1800)
    assert c.distance_km == pytest.approx(23.27, abs=0.02)  # GTR 15: 23 266 m
    assert c.v_max_kmh == pytest.approx(131.3, abs=0.05)


def test_midc_is_nedc_with_90_cap():
    c = midc()
    assert c.v_max_kmh == pytest.approx(90.0)
    assert c.duration_s == pytest.approx(1179)
    assert 10.5 < c.distance_km < 10.9


def test_capped_wltc_never_exceeds_cap():
    assert wltc_class3b(120.0).v_max_kmh <= 120.0 + 1e-9


def test_accel_integrates_back_to_speed():
    c = midc()
    a = accel(c)
    v = np.concatenate([[c.v[0]], c.v[0] + np.cumsum(a[:-1])])
    assert np.allclose(v, c.v, atol=1e-9)
