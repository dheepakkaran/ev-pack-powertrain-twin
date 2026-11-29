"""Every input number in one place, each with a unit, a source and a kind.

kind is one of:
  spec        public vehicle spec sheet
  datasheet   component datasheet (manufacturer document)
  regulation  test standard / regulation / official data
  market      published market price survey
  dataset     measured public dataset (fitted here)
  design      a design target or design choice made in this project
  assumption  an engineering guess with no direct source (flagged; see ASSUMPTIONS.md)

ASSUMPTIONS.md is generated from this file, so the table there can never
drift from what the code uses.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class P:
    value: float
    unit: str
    source: str
    kind: str


SOURCES: dict[str, str] = {
    "autodata": "auto-data / autodata1.com, 'Hindustan Ambassador 1.8 i (75 Hp)' spec page "
    "(https://www.autodata1.com/en/car/hindustan/ambassador/ambassador-18-i-75-hp), read 2026-11-17",
    "cardekho": "CarDekho, 'Ambassador Classic Nova Petrol' spec page "
    "(https://www.cardekho.com/overview/Ambassador/Ambassador_Classic_Nova_Petrol.htm), read 2026-11-17",
    "eve_lf105": "EVE Energy, LF105 (3.2V 105Ah) Product Specification, File No. LF105-73103, "
    "Version F, 2019-12-02",
    "samsung_50e": "Samsung SDI, Specification of Product INR21700-50E (Version 2), "
    "Spec. No. INR21700-50E2, V1.0, 2019-11-05",
    "emrax188": "EMRAX d.o.o., EMRAX 188 datasheet v1.7 "
    "(https://emrax.com/wp-content/uploads/2025/03/EMRAX-188_datasheet_v1.7.pdf), MV column",
    "fs400": "Infineon, FS400R07A1E3_S7 HybridPACK 1 final data sheet V3.2, 2017-09-28",
    "graovac": "D. Graovac, M. Purschel, 'IGBT Power Losses Calculation Using the Data-Sheet "
    "Parameters', Infineon application note V1.1, 2009",
    "bnef2025": "BloombergNEF press release, 'Lithium-ion battery pack prices fall to $108 per "
    "kilowatt-hour despite rising metal prices', Dec 2025: LFP packs avg $81/kWh, NMC packs "
    "avg $128/kWh",
    "lg_hg2": "P. Kollmeyer et al., LG 18650HG2 Li-ion Battery Data, Mendeley Data V3, "
    "doi:10.17632/cp3473x7xv.3, CC BY 4.0",
    "prada2013": "E. Prada et al., 'A simplified electrochemical and thermal aging model of "
    "LiFePO4-graphite Li-ion batteries', J. Electrochem. Soc. 160 (2013) A616; PyBaMM parameter "
    "set 'Prada2013' (A123 ANR26650 LFP cell)",
    "jrc_wltp": "JRC 'wltp' Python package v0.1.2a0 (EUPL 1.1+), cycle tables transcribed from "
    "UN GTR No. 15 (WLTC class 3b) and UN ECE R83 (NEDC = 4 x ECE-15 + EUDC)",
    "midc": "India MIDC for M1 cars = ECE-15 x 4 + EUDC with the top speed reduced to 90 km/h "
    "(ARAI / CMVR type-approval cycle; see FAILURES.md F2 for how the 90 km/h part is built)",
    "morth2018": "MoRTH notification S.O. 1522(E), 6 Apr 2018: M1 speed limits 120 km/h "
    "(expressway), 100 km/h (four-lane national highway)",
    "r83_refmass": "UN ECE R83 / R101 reference-mass convention: unladen mass + 100 kg",
    "gillespie": "T. D. Gillespie, Fundamentals of Vehicle Dynamics, SAE 1992, ch. 4 "
    "(rolling resistance of passenger-car radial tyres ~0.008-0.015)",
}


# --------------------------------------------------------------------------- vehicle
VEHICLE: dict[str, P] = {
    "kerb_mass_ice": P(1150.0, "kg", "autodata: kerb 1150 kg (CarDekho Classic Nova: 1104 kg); "
                       "higher value used", "spec"),
    "gvw": P(1550.0, "kg", "autodata: max weight 1550 kg (CarDekho: 1554 kg)", "spec"),
    "width": P(1.662, "m", "cardekho: 1662 mm", "spec"),
    "height": P(1.593, "m", "cardekho: 1593 mm", "spec"),
    "length": P(4.325, "m", "cardekho/autodata: 4325 mm", "spec"),
    "wheelbase": P(2.464, "m", "cardekho: 2464 mm", "spec"),
    "tyre_width": P(0.165, "m", "165/80 R15 (cardekho, autodata)", "spec"),
    "tyre_aspect": P(0.80, "-", "165/80 R15", "spec"),
    "rim_diameter": P(15 * 0.0254, "m", "165/80 R15", "spec"),
    "rolling_radius_factor": P(0.97, "-", "dynamic / free radius under load; typical 0.96-0.98, "
                               "no Ambassador figure", "assumption"),
    "frontal_area_factor": P(0.85, "-", "A = k * width * height; k=0.85 for a tall saloon, "
                             "common rule of thumb, no measured A exists", "assumption"),
    "cd": P(0.45, "-", "no published Cd for the Ambassador (Morris Oxford III body, 1956); "
            "guess for an upright 1950s three-box saloon; +-20% sensitivity is reported",
            "assumption"),
    "crr": P(0.011, "-", "gillespie: radial passenger tyres 0.008-0.015; mid value used",
             "assumption"),
    "removed_ice_mass": P(200.0, "kg", "engine, radiator, exhaust, fuel tank + fuel, starter, "
                          "alternator removed (report sec. 4.2.1 list); no weighed value exists",
                          "assumption"),
    "ev_parts_other_mass": P(35.0, "kg", "inverter, DC/DC, on-board charger, HV cables, motor "
                             "mount; not counting motor and pack", "assumption"),
    "test_payload": P(100.0, "kg", "r83_refmass", "regulation"),
    "occupants_full": P(4 * 75.0, "kg", "payload kept after conversion: 4 adults x 75 kg "
                        "(GVW check)", "design"),
    "driveline_eff": P(0.95, "-", "kept manual gearbox (two gears used) + rear differential; "
                       "typical 0.93-0.97 for a mechanical driveline", "assumption"),
    "wheel_inertia_each": P(0.9, "kg*m^2", "15-inch steel wheel + 165/80 tyre + drum", "assumption"),
    "aux_power": P(300.0, "W", "12 V loads via DC/DC (lights, wipers, BMS, fans); no A/C",
                   "assumption"),
    "rho_air": P(1.20, "kg/m^3", "air at ~20 degC, sea level", "assumption"),
    "regen_min_speed": P(5.0, "km/h", "regen fades out below this speed (friction brake holds)",
                         "design"),
    "regen_decel_max": P(0.25, "g", "max braking handed to the rear-axle motor; above this the "
                         "friction brakes blend in (RWD stability)", "design"),
}

# --------------------------------------------------------------------------- requirements
REQUIREMENTS: dict[str, P] = {
    "range_midc": P(150.0, "km", "design target: MIDC range on the 90->10% SOC window", "design"),
    "range_margin": P(1.03, "-", "sizing estimate must beat the target by 3% (the full "
                      "range test then confirms it)", "design"),
    "top_speed": P(120.0, "km/h", "morth2018: expressway limit for M1 cars", "regulation"),
    "cont_speed": P(100.0, "km/h", "morth2018: national-highway limit, held continuously", "regulation"),
    "t_0_60": P(10.0, "s", "design target: 0-60 km/h at test mass (city traffic)", "design"),
    "grade_start": P(0.20, "-", "design target: start on a 20% ramp at GVW", "design"),
    "soc_hi": P(0.90, "-", "eve_lf105: recommended SOC window 10-90%", "datasheet"),
    "soc_lo": P(0.10, "-", "eve_lf105: recommended SOC window 10-90%", "datasheet"),
}

# --------------------------------------------------------------------------- cells
CELLS: dict[str, dict[str, P]] = {
    "LFP_EVE_LF105": {
        "capacity_ah": P(105.0, "Ah", "eve_lf105: nominal capacity", "datasheet"),
        "v_nom": P(3.2, "V", "eve_lf105", "datasheet"),
        "v_max": P(3.65, "V", "eve_lf105: charge cut-off", "datasheet"),
        "v_min": P(2.5, "V", "eve_lf105: discharge cut-off", "datasheet"),
        "mass_kg": P(1.98, "kg", "eve_lf105: 1980 +-100 g", "datasheet"),
        "dim_l": P(0.1303, "m", "eve_lf105: width 130.3 mm", "datasheet"),
        "dim_w": P(0.0367, "m", "eve_lf105: thickness 36.7 mm", "datasheet"),
        "dim_h": P(0.2005, "m", "eve_lf105: total height 200.5 mm", "datasheet"),
        "r_ac_1khz": P(0.5e-3, "ohm", "eve_lf105: AC impedance (1 kHz) <= 0.5 mOhm", "datasheet"),
        "i_cont_c": P(1.0, "C", "eve_lf105: constant charge/discharge 1C/1C", "datasheet"),
        "i_pulse_dis_c": P(3.0, "C", "eve_lf105: pulse discharge 3C (30 s)", "datasheet"),
        "i_pulse_chg_c": P(1.0, "C", "eve_lf105: pulse charge 1C (30 s)", "datasheet"),
        "t_chg_min": P(0.0, "degC", "eve_lf105: charge temperature 0-55 degC", "datasheet"),
        "t_chg_max": P(55.0, "degC", "eve_lf105: charge temperature 0-55 degC", "datasheet"),
        "t_dis_max": P(55.0, "degC", "eve_lf105: discharge temperature -20-55 degC", "datasheet"),
        "cycle_life": P(3500.0, "cycles", "eve_lf105: >=3500 cycles 1C/1C to 80%", "datasheet"),
        "cp": P(1000.0, "J/(kg*K)", "LFP prismatic cell specific heat, literature range "
                "~900-1100", "assumption"),
        "price_pack_usd_kwh": P(81.0, "USD/kWh", "bnef2025: LFP pack average", "market"),
    },
    "NMC_SAMSUNG_50E": {
        "capacity_ah": P(4.9, "Ah", "samsung_50e: standard capacity >=4900 mAh (0.2C)", "datasheet"),
        "v_nom": P(3.63, "V", "samsung_50e: nominal voltage", "datasheet"),
        "v_max": P(4.2, "V", "samsung_50e: charging voltage", "datasheet"),
        "v_min": P(2.5, "V", "samsung_50e: discharge cut-off", "datasheet"),
        "mass_kg": P(0.0695, "kg", "samsung_50e: 69.5 g max", "datasheet"),
        "dim_d": P(0.02125, "m", "samsung_50e: top diameter max 21.25 mm", "datasheet"),
        "dim_h": P(0.0708, "m", "samsung_50e: height max 70.80 mm", "datasheet"),
        "r_ac_1khz": P(14.0e-3, "ohm", "samsung_50e: initial impedance <=14.0+-5.0 mOhm", "datasheet"),
        "i_cont_c": P(9.8 / 4.9, "C", "samsung_50e: 9,800 mA continuous discharge", "datasheet"),
        "i_chg_max_c": P(1.0, "C", "samsung_50e: max charge current 4,900 mA", "datasheet"),
        "t_chg_min": P(0.0, "degC", "samsung_50e: charge 0-45 degC", "datasheet"),
        "t_chg_max": P(45.0, "degC", "samsung_50e: charge 0-45 degC", "datasheet"),
        "cycle_life": P(500.0, "cycles", "samsung_50e: >=80% capacity after 500 cycles", "datasheet"),
        "price_pack_usd_kwh": P(128.0, "USD/kWh", "bnef2025: NMC pack average", "market"),
    },
}

PACK: dict[str, P] = {
    "cell_to_pack_mass": P(0.70, "-", "cell mass / pack mass for a module-based retrofit pack "
                           "(housing, busbars, BMS, cooling); typical 0.6-0.75", "assumption"),
    "cell_to_pack_vol": P(0.50, "-", "cell volume / pack envelope volume", "assumption"),
    "retrofit_cost_markup": P(2.0, "-", "one-off retrofit buys at retail, not at BNEF volume "
                              "prices; x2 markup used for the cost line", "assumption"),
    "inr_per_usd": P(84.0, "INR/USD", "rounded 2025 exchange rate", "assumption"),
    "v_min_system": P(220.0, "V", "lowest DC link the inverter/motor sizing assumes", "design"),
    "v_max_system": P(450.0, "V", "below the 705 V IGBT rating with margin; within EMRAX MV",
                      "design"),
    "nmc_soc_window": P(0.90, "-", "NMC usable window 95->5% (no datasheet window)", "assumption"),
    "thermal_h_air": P(4.0, "W/K", "pack-to-boot-air conductance, natural convection on the "
                       "orange steel box", "assumption"),
    "thermal_h_plate": P(60.0, "W/K", "pack-to-coolant conductance with a cold plate under the "
                         "cells", "assumption"),
}

# --------------------------------------------------------------------------- motor (EMRAX 188 MV)
MOTOR: dict[str, P] = {
    "pole_pairs": P(10, "-", "emrax188", "datasheet"),
    "rs": P(6.31e-3, "ohm", "emrax188: phase resistance 25 degC (MV)", "datasheet"),
    "ld": P(40e-6, "H", "emrax188: Ld (MV)", "datasheet"),
    "lq": P(44e-6, "H", "emrax188: Lq (MV)", "datasheet"),
    "flux_pm": P(0.02133, "Vs", "emrax188: PM flux linkage (MV)", "datasheet"),
    "t_peak": P(100.0, "N*m", "emrax188: peak torque", "datasheet"),
    "t_cont": P(43.0, "N*m", "emrax188: continuous torque, liquid cooled", "datasheet"),
    "i_peak_rms": P(310.0, "A", "emrax188: peak current (MV)", "datasheet"),
    "i_cont_rms": P(160.0, "A", "emrax188: continuous current LC (MV)", "datasheet"),
    "n_max": P(8000.0, "rpm", "emrax188: limiting speed", "datasheet"),
    "p_peak": P(60e3, "W", "emrax188: 60 kW S2 30 s", "datasheet"),
    "p_cont": P(29e3, "W", "emrax188: 29 kW S1 liquid cooled", "datasheet"),
    "j_rotor": P(0.0147, "kg*m^2", "emrax188: rotor inertia LC", "datasheet"),
    "mass": P(7.9, "kg", "emrax188: LC weight", "datasheet"),
    "eta_peak": P(0.96, "-", "emrax188: peak efficiency (iron-loss coefficient is fitted so the "
                  "model peak equals this)", "datasheet"),
}

# --------------------------------------------------------------------------- inverter (FS400R07A1E3_S7)
INVERTER: dict[str, P] = {
    "vce_sat_ref": P(1.60, "V", "fs400: VCEsat at 400 A, 125 degC", "datasheet"),
    "vce0": P(0.80, "V", "IGBT knee voltage; not tabulated, read as typical for trench IGBT3",
              "assumption"),
    "vf_ref": P(1.50, "V", "fs400: diode VF at 400 A, 125 degC", "datasheet"),
    "vf0": P(0.80, "V", "diode knee voltage; not tabulated", "assumption"),
    "i_ref": P(400.0, "A", "fs400: test current", "datasheet"),
    "v_ref": P(300.0, "V", "fs400: switching test voltage", "datasheet"),
    "eon_ref": P(6.90e-3, "J", "fs400: Eon at 125 degC", "datasheet"),
    "eoff_ref": P(17.0e-3, "J", "fs400: Eoff at 125 degC", "datasheet"),
    "erec_ref": P(7.10e-3, "J", "fs400: Erec at 125 degC", "datasheet"),
    "vces": P(705.0, "V", "fs400: VCES", "datasheet"),
    "f_sw": P(10e3, "Hz", "switching frequency = control rate", "design"),
    "c_dc_link": P(500e-6, "F", "film DC-link capacitor for a 30-60 kW inverter", "assumption"),
}

# --------------------------------------------------------------------------- control
CONTROL: dict[str, P] = {
    "f_ctrl": P(10e3, "Hz", "current loop sample rate (= PWM)", "design"),
    "bw_current_hz": P(500.0, "Hz", "current-loop design bandwidth (pole-zero cancel PI)", "design"),
    "bw_speed_hz": P(5.0, "Hz", "speed-loop design bandwidth", "design"),
}

# --------------------------------------------------------------------------- charging + safety
CHARGING: dict[str, P] = {
    "dc_charger_kw": P(30.0, "kW", "CCS2 DC charger power class common in Indian cities",
                       "assumption"),
    "ac_grid_v": P(230.0, "V", "India single-phase", "regulation"),
    "ac_socket_a": P(15.0, "A", "India 15 A power socket (IS 1293)", "regulation"),
    "obc_p_fixed": P(40.0, "W", "OBC fixed loss (control, gate drive, fans)", "assumption"),
    "obc_k_lin": P(0.025, "-", "OBC loss proportional to power (switching)", "assumption"),
    "obc_r_eq": P(0.25, "ohm", "OBC conduction loss, referred to the AC input current",
                  "assumption"),
    "ambient_hot": P(35.0, "degC", "hot Chennai afternoon for the charge test", "assumption"),
    "derate_start": P(45.0, "degC", "charge current derates linearly from 1C here to 0 at "
                      "t_chg_max (no EVE derating MAP available)", "assumption"),
}

SAFETY: dict[str, P] = {
    "precharge_target": P(0.95, "-", "close main + when V_link >= 95% of V_pack", "design"),
    "precharge_timeout": P(1.0, "s", "precharge must finish within this time", "design"),
    "precharge_r": P(200.0, "ohm", "precharge resistor (sized in safety.size_precharge)", "design"),
    "contactor_close_ms": P(20.0, "ms", "contactor close time", "assumption"),
    "r_contactor_path": P(0.02, "ohm", "contactor + busbar + cap ESR path without precharge",
                          "assumption"),
}


def value(table: dict[str, P], key: str) -> float:
    return float(table[key].value)


def all_tables() -> dict[str, dict[str, P]]:
    out: dict[str, dict[str, P]] = {
        "VEHICLE": VEHICLE,
        "REQUIREMENTS": REQUIREMENTS,
        "PACK": PACK,
        "MOTOR": MOTOR,
        "INVERTER": INVERTER,
        "CONTROL": CONTROL,
        "CHARGING": CHARGING,
        "SAFETY": SAFETY,
    }
    for name, cell in CELLS.items():
        out[f"CELL {name}"] = cell
    return out
