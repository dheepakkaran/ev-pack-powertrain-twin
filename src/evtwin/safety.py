"""HV pre-charge + contactor sequence (state machine) on an RC model of the inverter DC link.

Contactors: main negative (K-), pre-charge relay (K-pre, in series with R_pre) and main positive
(K+). Sequence: OPEN -> close K- alone (a live link now means K+ is welded) -> close K-pre
-> wait V_link >= 95 % V_pack -> close K+ -> open K-pre -> READY. Any HVIL break, timeout or
weld detection -> open all (FAULT). Time step 1 ms. Inductance of the HV cables is ignored, so the
"no pre-charge" inrush is an upper bound limited only by the path resistance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .params import INVERTER, SAFETY, value


@dataclass
class Precharge:
    r_pre: float = value(SAFETY, "precharge_r")
    c_link: float = value(INVERTER, "c_dc_link")
    r_bleed: float = 50e3  # passive DC-link discharge resistor (assumption, in FAILURES.md)

    def t_to(self, frac: float) -> float:
        return -self.r_pre * self.c_link * math.log(1 - frac)

    def summary(self, v_pack: float) -> dict[str, float]:
        tau = self.r_pre * self.c_link
        return {"r_pre_ohm": self.r_pre, "c_link_uf": self.c_link * 1e6, "tau_s": tau,
                "t_95_s": self.t_to(value(SAFETY, "precharge_target")),
                "i_peak_a": v_pack / self.r_pre, "p_peak_w": v_pack**2 / self.r_pre,
                "e_resistor_j": 0.5 * self.c_link * v_pack**2,
                "i_inrush_no_precharge_a": v_pack / value(SAFETY, "r_contactor_path"),
                "v_pack": v_pack}


def size_precharge(v_pack_max: float, c_link: float, t_budget: float,
                   i_relay_max: float = 5.0) -> dict[str, float]:
    """R range: big enough that the peak current fits the relay, small enough for 95 % in time."""
    r_min = v_pack_max / i_relay_max
    r_max = t_budget / (c_link * -math.log(1 - value(SAFETY, "precharge_target")))
    return {"r_min_ohm": r_min, "r_max_ohm": r_max}


@dataclass
class HVSequencer:
    v_pack: float
    pc: Precharge = field(default_factory=Precharge)
    dt: float = 1e-3
    state: str = "OPEN"
    k_neg: bool = False
    k_pre: bool = False
    k_pos: bool = False
    v_link: float = 0.0
    fault: str = ""
    t_state: float = 0.0
    log: list[tuple[float, str]] = field(default_factory=list)

    def _go(self, t: float, s: str) -> None:
        self.state, self.t_state = s, 0.0
        self.log.append((round(t, 4), s))

    def run(self, t_end: float, hvil_break_at: float | None = None,
            link_short: bool = False, welded_pos: bool = False, v_link0: float = 0.0
            ) -> dict[str, object]:
        t_close = value(SAFETY, "contactor_close_ms") / 1e3
        target = value(SAFETY, "precharge_target")
        timeout = value(SAFETY, "precharge_timeout")
        self.v_link = v_link0
        r_short = 1.0  # ohm, a failed DC-link capacitor / shorted inverter
        trace: dict[str, list[float]] = {"t": [], "v_link": [], "i": [], "k_neg": [], "k_pre": [],
                                         "k_pos": []}
        self._go(0.0, "OPEN")
        t = 0.0
        i_max_pre = 0.0
        i_peak = 0.0
        t_ready = None
        v_at_close: float | None = None
        while t < t_end:
            hvil_ok = hvil_break_at is None or t < hvil_break_at
            st = self.state
            if not hvil_ok and st not in ("FAULT",):
                self.fault = self.fault or "HVIL"
                self.k_neg = self.k_pre = self.k_pos = False
                self._go(t, "FAULT")
            elif st == "OPEN" and self.t_state >= 0.05:
                self._go(t, "WELD_CHECK")
            elif st == "WELD_CHECK" and self.t_state >= 0.05:
                self.k_neg = True  # K- closes alone: a healthy K+ keeps the link dead
                self._go(t, "CLOSE_NEG")
            elif st == "CLOSE_NEG" and self.t_state >= t_close + 0.02:
                if self.v_link > 0.1 * self.v_pack:  # link live with K+ commanded open
                    self.fault = "WELD_KPOS"
                    self.k_neg = self.k_pre = self.k_pos = False
                    self._go(t, "FAULT")
                else:
                    self.k_pre = True
                    self._go(t, "PRECHARGE")
            elif st == "PRECHARGE":
                if self.v_link >= target * self.v_pack:
                    v_at_close = self.v_link
                    self.k_pos = True
                    self._go(t, "CLOSE_POS")
                elif self.t_state >= timeout:
                    self.fault = "PRECHARGE_TIMEOUT"
                    self.k_neg = self.k_pre = self.k_pos = False
                    self._go(t, "FAULT")
            elif st == "CLOSE_POS" and self.t_state >= t_close:
                self.k_pre = False
                self._go(t, "READY")
                t_ready = t
            # ---- DC-link RC physics (contacts act after their close time; modelled as instant)
            r_load = r_short if link_short else self.pc.r_bleed
            closed_pos = (self.k_pos or welded_pos) and self.k_neg
            closed_pre = self.k_pre and self.k_neg
            if closed_pos:
                r_path = value(SAFETY, "r_contactor_path")
            elif closed_pre:
                r_path = self.pc.r_pre
            else:
                r_path = math.inf
            i_src = 0.0 if math.isinf(r_path) else (self.v_pack - self.v_link) / r_path
            if link_short and not math.isinf(r_path):
                # source -> r_path -> node; node -> r_short: quasi-static divider
                self.v_link = self.v_pack * r_short / (r_short + r_path)
                i_src = self.v_pack / (r_short + r_path)
            else:
                dv = (i_src - self.v_link / r_load) / self.pc.c_link * self.dt
                if closed_pos:  # stiff branch: exact step
                    tau = r_path * self.pc.c_link
                    self.v_link = self.v_pack + (self.v_link - self.v_pack) * math.exp(-self.dt / tau)
                else:
                    self.v_link += dv
            if closed_pre and not closed_pos:
                i_max_pre = max(i_max_pre, i_src)
            i_peak = max(i_peak, abs(i_src))
            for k, val in (("t", t), ("v_link", self.v_link), ("i", i_src), ("k_neg", self.k_neg),
                           ("k_pre", self.k_pre), ("k_pos", self.k_pos)):
                trace[k].append(float(val))
            t += self.dt
            self.t_state += self.dt
        return {"final_state": self.state, "fault": self.fault, "t_ready_s": t_ready,
                "i_precharge_max_a": i_max_pre, "log": self.log,
                "v_link_at_kpos_close": v_at_close, "i_peak_a": i_peak,
                "trace": {k: v[::5] for k, v in trace.items()}}
