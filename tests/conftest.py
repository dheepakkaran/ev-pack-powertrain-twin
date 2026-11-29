from __future__ import annotations

import pytest

from evtwin.hg2 import DATA

needs_data = pytest.mark.skipif(not (DATA / "HPPC_25degC.mat").exists(),
                                reason="LG HG2 data not downloaded (see data/README.md)")
