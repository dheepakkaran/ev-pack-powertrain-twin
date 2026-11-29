"""Pack signals on CAN per can/ev_pack.dbc: encode sim traces, send them over a python-can
virtual bus, receive + decode, and check every signal round-trips within its resolution.

Checksum = CRC-8 SAE J1850 (poly 0x1D, init 0xFF, final xor 0xFF) over the bytes before it,
the same as projects/bms-firmware-rtos/can/bms.dbc. Bus load uses the worst-case stuffed
length of a standard-ID data frame: 47 + 8*DLC + floor((34 + 8*DLC - 1) / 4) bits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import can
import cantools
import numpy as np

DBC = Path(__file__).resolve().parents[2] / "can" / "ev_pack.dbc"
FAULT_BITS = ["OV", "UV", "OT_CHG", "OT_DIS", "UT_CHG", "OC_CHG", "OC_DIS_PULSE", "OC_DIS_CONT",
              "PRECHARGE_TIMEOUT", "HVIL", "WELD_KPOS", "CMD_TIMEOUT"]
CHECKED = {"EVP_PackStatus": 7, "EVP_Faults": 7, "VCU_PackCommand": 1}  # bytes covered by CRC


def crc8_j1850(data: bytes) -> int:
    crc = 0xFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1D) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc ^ 0xFF


def load_db() -> cantools.database.can.Database:
    db = cantools.database.load_file(DBC)
    assert isinstance(db, cantools.database.can.Database)
    return db


def frame_bits_worst(dlc: int) -> int:
    return 47 + 8 * dlc + (34 + 8 * dlc - 1) // 4


def bus_load(db: cantools.database.can.Database, bitrate: float = 500e3) -> dict[str, float]:
    bits_s = sum(frame_bits_worst(m.length) * 1000.0 / m.cycle_time for m in db.messages
                 if m.cycle_time)
    return {"bits_per_s": bits_s, "load_pct": bits_s / bitrate * 100, "bitrate": bitrate}


def clamp_to(sig: cantools.database.can.Signal, x: float) -> float:
    lo = sig.minimum if sig.minimum is not None else -np.inf
    hi = sig.maximum if sig.maximum is not None else np.inf
    return float(min(max(x, lo), hi))


@dataclass
class PackEncoder:
    db: cantools.database.can.Database = field(default_factory=load_db)
    alive: dict[str, int] = field(default_factory=dict)

    def encode(self, name: str, values: dict[str, float]) -> bytes:
        msg = self.db.get_message_by_name(name)
        vals = {s.name: clamp_to(s, values.get(s.name, 0.0)) for s in msg.signals}
        if "AliveCounter" in vals:
            c = self.alive.get(name, 0)
            vals["AliveCounter"] = c
            self.alive[name] = (c + 1) % 16
        if "Checksum" in vals:
            vals["Checksum"] = 0
        data = bytearray(msg.encode(vals, strict=False))
        if name in CHECKED:
            n = CHECKED[name]
            data[n] = crc8_j1850(bytes(data[:n]))
        return bytes(data)


def check_frame(db: cantools.database.can.Database, frame_id: int, data: bytes) -> bool:
    msg = db.get_message_by_frame_id(frame_id)
    if msg.name not in CHECKED:
        return True
    n = CHECKED[msg.name]
    return data[n] == crc8_j1850(bytes(data[:n]))


def frames_from_trace(enc: PackEncoder, tr: dict[str, np.ndarray], t_sample: float
                      ) -> list[tuple[float, int, bytes, dict[str, float]]]:
    """tr holds 1 Hz (or faster) arrays: t, v, i, soc, temp, vcell_max, vcell_min, idx_max,
    idx_min, i_dis_lim, i_chg_lim, e_rem_kwh, e_nom_kwh, soh. Sampled at each message's cycle."""
    out = []
    t = tr["t"]
    for msg in enc.db.messages:
        if msg.senders != ["PACK"] or not msg.cycle_time:
            continue
        period = msg.cycle_time / 1000
        for ts in np.arange(t[0], t[-1] + 1e-9, max(period, t_sample)):
            k = int(np.searchsorted(t, ts, side="right") - 1)

            def g(key: str, k: int = k) -> float:
                return float(tr[key][k])

            vals: dict[str, float]
            if msg.name == "EVP_PackStatus":
                vals = {"PackVoltage": g("v"), "PackCurrent": g("i"), "SOC": g("soc") * 100,
                        "PackState": 4, "ContactorPos": 1, "ContactorNeg": 1, "HvilClosed": 1}
            elif msg.name == "EVP_CellStats":
                vals = {"CellVoltageMax": g("vcell_max"), "CellVoltageMin": g("vcell_min"),
                        "CellMaxIndex": g("idx_max"), "CellMinIndex": g("idx_min"),
                        "TempMax": g("temp"), "TempMin": g("temp") - 1}
            elif msg.name == "EVP_Limits":
                vals = {"DischargeCurrentLimit": g("i_dis_lim"), "ChargeCurrentLimit": g("i_chg_lim"),
                        "DischargePowerLimit": g("i_dis_lim") * g("v") / 1e3,
                        "ChargePowerLimit": g("i_chg_lim") * g("v") / 1e3}
            elif msg.name == "EVP_Energy":
                vals = {"EnergyRemaining": g("e_rem_kwh"), "EnergyNominal": g("e_nom_kwh"),
                        "SOH": g("soh") * 100, "CapacityEstimate": g("q_est")}
            elif msg.name == "EVP_ChargeRequest":
                vals = {}
            else:  # EVP_Faults
                vals = {"LastFault": 255}
            out.append((float(ts), msg.frame_id, enc.encode(msg.name, vals), vals))
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def roundtrip(frames: list[tuple[float, int, bytes, dict[str, float]]],
              db: cantools.database.can.Database, channel: str = "evtwin"
              ) -> dict[str, object]:
    """Send every frame on a python-can virtual bus, receive it on a second node, decode."""
    tx = can.Bus(interface="virtual", channel=channel, receive_own_messages=False)
    rx = can.Bus(interface="virtual", channel=channel)
    worst: dict[str, float] = {}
    bad_crc = 0
    n_rx = 0
    try:
        for ts, fid, data, vals in frames:
            tx.send(can.Message(timestamp=ts, arbitration_id=fid, data=data, is_extended_id=False))
            m = rx.recv(timeout=1.0)
            if m is None:
                continue
            n_rx += 1
            if not check_frame(db, m.arbitration_id, bytes(m.data)):
                bad_crc += 1
            dec = db.decode_message(m.arbitration_id, bytes(m.data), decode_choices=False)
            assert isinstance(dec, dict)
            msg = db.get_message_by_frame_id(fid)
            for s in msg.signals:
                if s.name in vals and s.name not in ("AliveCounter", "Checksum"):
                    err = abs(float(dec[s.name])  # type: ignore[arg-type]
                               - clamp_to(s, vals[s.name])) / s.scale
                    worst[f"{msg.name}.{s.name}"] = max(worst.get(f"{msg.name}.{s.name}", 0.0), err)
    finally:
        tx.shutdown()
        rx.shutdown()
    return {"sent": len(frames), "received": n_rx, "bad_crc": bad_crc,
            "worst_error_lsb": worst, "max_error_lsb": max(worst.values()) if worst else 0.0}


def write_candump(frames: list[tuple[float, int, bytes, dict[str, float]]], path: Path,
                  iface: str = "vcan0") -> None:
    """Linux can-utils `candump -l` format: (timestamp) iface ID#DATA."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for ts, fid, data, _ in frames:
            f.write(f"({1_800_000_000 + ts:.6f}) {iface} {fid:03X}#{data.hex().upper()}\n")
