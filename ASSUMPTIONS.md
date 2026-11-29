# Assumptions and inputs

Generated from `src/evtwin/params.py`. Do not edit by hand.

Every number the models use is listed here with its unit, a **kind** and a source.

| Kind | Meaning |
|---|---|
| spec | public vehicle spec sheet (Hindustan Ambassador) |
| datasheet | component manufacturer document (cell, motor, IGBT module) |
| regulation | test standard, regulation or official data |
| market | published market price survey |
| dataset | measured public dataset (fitted in this repo) |
| design | a target or choice made in this project |
| assumption | an engineering guess with no direct source; sensitivity shown where it matters |

**The real car.** The 2021 college Ambassador conversion left no recorded pack, motor or controller
ratings (see README). So nothing here comes from that car except its body: mass, size and tyres are
the public Ambassador 1.8 spec. The motor is an EMRAX 188 because it is a real, fully documented
motor with the same peak torque (100 N*m) and speed limit (8,000 rpm) as the catalogue table the
report printed (15/27 kW, 39 kg), and its datasheet gives the dq parameters FOC needs (Rs, Ld, Lq,
flux linkage, pole pairs). It has more peak power (60 kW) than that table. The report's motor
table is *not* used as an input.

**Gear ratios are outputs, not inputs.** The overall ratios (motor to wheel) come from the top-speed
and 20 % grade-start requirements (`vehicle.required_gear`, `vehicle.launch_gear`); the Ambassador's
own gearbox ratios were not found in a citable source, so the twin does not claim to match them.

Numbers from the 2025 "Journal" draft are never used (they describe a different, generator-hybrid
car).


## Vehicle

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `kerb_mass_ice` | 1150 | kg | spec | autodata: kerb 1150 kg (CarDekho Classic Nova: 1104 kg); higher value used |
| `gvw` | 1550 | kg | spec | autodata: max weight 1550 kg (CarDekho: 1554 kg) |
| `width` | 1.662 | m | spec | cardekho: 1662 mm |
| `height` | 1.593 | m | spec | cardekho: 1593 mm |
| `length` | 4.325 | m | spec | cardekho/autodata: 4325 mm |
| `wheelbase` | 2.464 | m | spec | cardekho: 2464 mm |
| `tyre_width` | 0.165 | m | spec | 165/80 R15 (cardekho, autodata) |
| `tyre_aspect` | 0.8 | - | spec | 165/80 R15 |
| `rim_diameter` | 0.381 | m | spec | 165/80 R15 |
| `rolling_radius_factor` | 0.97 | - | assumption | dynamic / free radius under load; typical 0.96-0.98, no Ambassador figure |
| `frontal_area_factor` | 0.85 | - | assumption | A = k * width * height; k=0.85 for a tall saloon, common rule of thumb, no measured A exists |
| `cd` | 0.45 | - | assumption | no published Cd for the Ambassador (Morris Oxford III body, 1956); guess for an upright 1950s three-box saloon; +-20% sensitivity is reported |
| `crr` | 0.011 | - | assumption | gillespie: radial passenger tyres 0.008-0.015; mid value used |
| `removed_ice_mass` | 200 | kg | assumption | engine, radiator, exhaust, fuel tank + fuel, starter, alternator removed (report sec. 4.2.1 list); no weighed value exists |
| `ev_parts_other_mass` | 35 | kg | assumption | inverter, DC/DC, on-board charger, HV cables, motor mount; not counting motor and pack |
| `test_payload` | 100 | kg | regulation | r83_refmass |
| `occupants_full` | 300 | kg | design | payload kept after conversion: 4 adults x 75 kg (GVW check) |
| `driveline_eff` | 0.95 | - | assumption | kept manual gearbox (two gears used) + rear differential; typical 0.93-0.97 for a mechanical driveline |
| `wheel_inertia_each` | 0.9 | kg*m^2 | assumption | 15-inch steel wheel + 165/80 tyre + drum |
| `aux_power` | 300 | W | assumption | 12 V loads via DC/DC (lights, wipers, BMS, fans); no A/C |
| `rho_air` | 1.2 | kg/m^3 | assumption | air at ~20 degC, sea level |
| `regen_min_speed` | 5 | km/h | design | regen fades out below this speed (friction brake holds) |
| `regen_decel_max` | 0.25 | g | design | max braking handed to the rear-axle motor; above this the friction brakes blend in (RWD stability) |

## Requirements

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `range_midc` | 150 | km | design | design target: MIDC range on the 90->10% SOC window |
| `range_margin` | 1.03 | - | design | sizing estimate must beat the target by 3% (the full range test then confirms it) |
| `top_speed` | 120 | km/h | regulation | morth2018: expressway limit for M1 cars |
| `cont_speed` | 100 | km/h | regulation | morth2018: national-highway limit, held continuously |
| `t_0_60` | 10 | s | design | design target: 0-60 km/h at test mass (city traffic) |
| `grade_start` | 0.2 | - | design | design target: start on a 20% ramp at GVW |
| `soc_hi` | 0.9 | - | datasheet | eve_lf105: recommended SOC window 10-90% |
| `soc_lo` | 0.1 | - | datasheet | eve_lf105: recommended SOC window 10-90% |

## Pack

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `cell_to_pack_mass` | 0.7 | - | assumption | cell mass / pack mass for a module-based retrofit pack (housing, busbars, BMS, cooling); typical 0.6-0.75 |
| `cell_to_pack_vol` | 0.5 | - | assumption | cell volume / pack envelope volume |
| `retrofit_cost_markup` | 2 | - | assumption | one-off retrofit buys at retail, not at BNEF volume prices; x2 markup used for the cost line |
| `inr_per_usd` | 84 | INR/USD | assumption | rounded 2025 exchange rate |
| `v_min_system` | 220 | V | design | lowest DC link the inverter/motor sizing assumes |
| `v_max_system` | 450 | V | design | below the 705 V IGBT rating with margin; within EMRAX MV |
| `nmc_soc_window` | 0.9 | - | assumption | NMC usable window 95->5% (no datasheet window) |
| `thermal_h_air` | 4 | W/K | assumption | pack-to-boot-air conductance, natural convection on the orange steel box |
| `thermal_h_plate` | 60 | W/K | assumption | pack-to-coolant conductance with a cold plate under the cells |

## Motor

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `pole_pairs` | 10 | - | datasheet | emrax188 |
| `rs` | 0.00631 | ohm | datasheet | emrax188: phase resistance 25 degC (MV) |
| `ld` | 4e-05 | H | datasheet | emrax188: Ld (MV) |
| `lq` | 4.4e-05 | H | datasheet | emrax188: Lq (MV) |
| `flux_pm` | 0.02133 | Vs | datasheet | emrax188: PM flux linkage (MV) |
| `t_peak` | 100 | N*m | datasheet | emrax188: peak torque |
| `t_cont` | 43 | N*m | datasheet | emrax188: continuous torque, liquid cooled |
| `i_peak_rms` | 310 | A | datasheet | emrax188: peak current (MV) |
| `i_cont_rms` | 160 | A | datasheet | emrax188: continuous current LC (MV) |
| `n_max` | 8000 | rpm | datasheet | emrax188: limiting speed |
| `p_peak` | 6e+04 | W | datasheet | emrax188: 60 kW S2 30 s |
| `p_cont` | 2.9e+04 | W | datasheet | emrax188: 29 kW S1 liquid cooled |
| `j_rotor` | 0.0147 | kg*m^2 | datasheet | emrax188: rotor inertia LC |
| `mass` | 7.9 | kg | datasheet | emrax188: LC weight |
| `eta_peak` | 0.96 | - | datasheet | emrax188: peak efficiency (iron-loss coefficient is fitted so the model peak equals this) |

## Inverter

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `vce_sat_ref` | 1.6 | V | datasheet | fs400: VCEsat at 400 A, 125 degC |
| `vce0` | 0.8 | V | assumption | IGBT knee voltage; not tabulated, read as typical for trench IGBT3 |
| `vf_ref` | 1.5 | V | datasheet | fs400: diode VF at 400 A, 125 degC |
| `vf0` | 0.8 | V | assumption | diode knee voltage; not tabulated |
| `i_ref` | 400 | A | datasheet | fs400: test current |
| `v_ref` | 300 | V | datasheet | fs400: switching test voltage |
| `eon_ref` | 0.0069 | J | datasheet | fs400: Eon at 125 degC |
| `eoff_ref` | 0.017 | J | datasheet | fs400: Eoff at 125 degC |
| `erec_ref` | 0.0071 | J | datasheet | fs400: Erec at 125 degC |
| `vces` | 705 | V | datasheet | fs400: VCES |
| `f_sw` | 1e+04 | Hz | design | switching frequency = control rate |
| `c_dc_link` | 0.0005 | F | assumption | film DC-link capacitor for a 30-60 kW inverter |

## Control

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `f_ctrl` | 1e+04 | Hz | design | current loop sample rate (= PWM) |
| `bw_current_hz` | 500 | Hz | design | current-loop design bandwidth (pole-zero cancel PI) |
| `bw_speed_hz` | 5 | Hz | design | speed-loop design bandwidth |

## Charging

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `dc_charger_kw` | 30 | kW | assumption | CCS2 DC charger power class common in Indian cities |
| `ac_grid_v` | 230 | V | regulation | India single-phase |
| `ac_socket_a` | 15 | A | regulation | India 15 A power socket (IS 1293) |
| `obc_p_fixed` | 40 | W | assumption | OBC fixed loss (control, gate drive, fans) |
| `obc_k_lin` | 0.025 | - | assumption | OBC loss proportional to power (switching) |
| `obc_r_eq` | 0.25 | ohm | assumption | OBC conduction loss, referred to the AC input current |
| `ambient_hot` | 35 | degC | assumption | hot Chennai afternoon for the charge test |
| `derate_start` | 45 | degC | assumption | charge current derates linearly from 1C here to 0 at t_chg_max (no EVE derating MAP available) |

## Safety

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `precharge_target` | 0.95 | - | design | close main + when V_link >= 95% of V_pack |
| `precharge_timeout` | 1 | s | design | precharge must finish within this time |
| `precharge_r` | 200 | ohm | design | precharge resistor (sized in safety.size_precharge) |
| `contactor_close_ms` | 20 | ms | assumption | contactor close time |
| `r_contactor_path` | 0.02 | ohm | assumption | contactor + busbar + cap ESR path without precharge |

## Cell Lfp_Eve_Lf105

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `capacity_ah` | 105 | Ah | datasheet | eve_lf105: nominal capacity |
| `v_nom` | 3.2 | V | datasheet | eve_lf105 |
| `v_max` | 3.65 | V | datasheet | eve_lf105: charge cut-off |
| `v_min` | 2.5 | V | datasheet | eve_lf105: discharge cut-off |
| `mass_kg` | 1.98 | kg | datasheet | eve_lf105: 1980 +-100 g |
| `dim_l` | 0.1303 | m | datasheet | eve_lf105: width 130.3 mm |
| `dim_w` | 0.0367 | m | datasheet | eve_lf105: thickness 36.7 mm |
| `dim_h` | 0.2005 | m | datasheet | eve_lf105: total height 200.5 mm |
| `r_ac_1khz` | 0.0005 | ohm | datasheet | eve_lf105: AC impedance (1 kHz) <= 0.5 mOhm |
| `i_cont_c` | 1 | C | datasheet | eve_lf105: constant charge/discharge 1C/1C |
| `i_pulse_dis_c` | 3 | C | datasheet | eve_lf105: pulse discharge 3C (30 s) |
| `i_pulse_chg_c` | 1 | C | datasheet | eve_lf105: pulse charge 1C (30 s) |
| `t_chg_min` | 0 | degC | datasheet | eve_lf105: charge temperature 0-55 degC |
| `t_chg_max` | 55 | degC | datasheet | eve_lf105: charge temperature 0-55 degC |
| `t_dis_max` | 55 | degC | datasheet | eve_lf105: discharge temperature -20-55 degC |
| `cycle_life` | 3500 | cycles | datasheet | eve_lf105: >=3500 cycles 1C/1C to 80% |
| `cp` | 1000 | J/(kg*K) | assumption | LFP prismatic cell specific heat, literature range ~900-1100 |
| `price_pack_usd_kwh` | 81 | USD/kWh | market | bnef2025: LFP pack average |

## Cell Nmc_Samsung_50E

| Key | Value | Unit | Kind | Source / reasoning |
|---|---|---|---|---|
| `capacity_ah` | 4.9 | Ah | datasheet | samsung_50e: standard capacity >=4900 mAh (0.2C) |
| `v_nom` | 3.63 | V | datasheet | samsung_50e: nominal voltage |
| `v_max` | 4.2 | V | datasheet | samsung_50e: charging voltage |
| `v_min` | 2.5 | V | datasheet | samsung_50e: discharge cut-off |
| `mass_kg` | 0.0695 | kg | datasheet | samsung_50e: 69.5 g max |
| `dim_d` | 0.02125 | m | datasheet | samsung_50e: top diameter max 21.25 mm |
| `dim_h` | 0.0708 | m | datasheet | samsung_50e: height max 70.80 mm |
| `r_ac_1khz` | 0.014 | ohm | datasheet | samsung_50e: initial impedance <=14.0+-5.0 mOhm |
| `i_cont_c` | 2 | C | datasheet | samsung_50e: 9,800 mA continuous discharge |
| `i_chg_max_c` | 1 | C | datasheet | samsung_50e: max charge current 4,900 mA |
| `t_chg_min` | 0 | degC | datasheet | samsung_50e: charge 0-45 degC |
| `t_chg_max` | 45 | degC | datasheet | samsung_50e: charge 0-45 degC |
| `cycle_life` | 500 | cycles | datasheet | samsung_50e: >=80% capacity after 500 cycles |
| `price_pack_usd_kwh` | 128 | USD/kWh | market | bnef2025: NMC pack average |

## Count by kind

| Kind | Inputs |
|---|---|
| datasheet | 54 |
| assumption | 29 |
| design | 16 |
| spec | 9 |
| regulation | 5 |
| market | 2 |

## Sources

- **autodata**: auto-data / autodata1.com, 'Hindustan Ambassador 1.8 i (75 Hp)' spec page (https://www.autodata1.com/en/car/hindustan/ambassador/ambassador-18-i-75-hp), read 2026-11-17
- **cardekho**: CarDekho, 'Ambassador Classic Nova Petrol' spec page (https://www.cardekho.com/overview/Ambassador/Ambassador_Classic_Nova_Petrol.htm), read 2026-11-17
- **eve_lf105**: EVE Energy, LF105 (3.2V 105Ah) Product Specification, File No. LF105-73103, Version F, 2019-12-02
- **samsung_50e**: Samsung SDI, Specification of Product INR21700-50E (Version 2), Spec. No. INR21700-50E2, V1.0, 2019-11-05
- **emrax188**: EMRAX d.o.o., EMRAX 188 datasheet v1.7 (https://emrax.com/wp-content/uploads/2025/03/EMRAX-188_datasheet_v1.7.pdf), MV column
- **fs400**: Infineon, FS400R07A1E3_S7 HybridPACK 1 final data sheet V3.2, 2017-09-28
- **graovac**: D. Graovac, M. Purschel, 'IGBT Power Losses Calculation Using the Data-Sheet Parameters', Infineon application note V1.1, 2009
- **bnef2025**: BloombergNEF press release, 'Lithium-ion battery pack prices fall to $108 per kilowatt-hour despite rising metal prices', Dec 2025: LFP packs avg $81/kWh, NMC packs avg $128/kWh
- **lg_hg2**: P. Kollmeyer et al., LG 18650HG2 Li-ion Battery Data, Mendeley Data V3, doi:10.17632/cp3473x7xv.3, CC BY 4.0
- **prada2013**: E. Prada et al., 'A simplified electrochemical and thermal aging model of LiFePO4-graphite Li-ion batteries', J. Electrochem. Soc. 160 (2013) A616; PyBaMM parameter set 'Prada2013' (A123 ANR26650 LFP cell)
- **jrc_wltp**: JRC 'wltp' Python package v0.1.2a0 (EUPL 1.1+), cycle tables transcribed from UN GTR No. 15 (WLTC class 3b) and UN ECE R83 (NEDC = 4 x ECE-15 + EUDC)
- **midc**: India MIDC for M1 cars = ECE-15 x 4 + EUDC with the top speed reduced to 90 km/h (ARAI / CMVR type-approval cycle; see FAILURES.md F2 for how the 90 km/h part is built)
- **morth2018**: MoRTH notification S.O. 1522(E), 6 Apr 2018: M1 speed limits 120 km/h (expressway), 100 km/h (four-lane national highway)
- **r83_refmass**: UN ECE R83 / R101 reference-mass convention: unladen mass + 100 kg
- **gillespie**: T. D. Gillespie, Fundamentals of Vehicle Dynamics, SAE 1992, ch. 4 (rolling resistance of passenger-car radial tyres ~0.008-0.015)
