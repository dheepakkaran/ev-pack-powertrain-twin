# Results

Generated from `results/*.json`. Do not edit by hand.
Inputs and their sources: [ASSUMPTIONS.md](ASSUMPTIONS.md). Limits: [FAILURES.md](FAILURES.md).

## Headline

| Measure | Result |
|---|---|
| Chosen pack | 76s1p EVE LF105 LFP: 25.5 kWh, 243 V nominal (190-277 V), 215 kg, USD 4,137 (INR 3.47 lakh) |
| Car after conversion | kerb 1,208 kg (petrol car 1,150 kg), payload left 342 kg |
| MIDC range / energy | 163 km, 125 Wh/km (90 -> 10 % SOC) |
| WLTC class 3b range / energy | 127 km, 159 Wh/km |
| 0-60 km/h / top speed / grade start | 7.4 s / 126 km/h / 21 % at GVW |
| SOC RMSE, measured HG2 LA92 (held out), start 20 % off + 1 % C current bias | EKF 0.92 % vs coulomb counting 21.6 % |
| SOC RMSE, measured HG2 US06 (held out), correct start + bias | EKF 2.11 % vs coulomb counting 0.73 % (EKF loses here) |
| FOC current loop | -3 dB 1,084 Hz, phase margin 63 deg, step rise 0.32 ms, overshoot 2.2 % |
| DC charge 20 -> 80 % (30 kW, 25 degC) | 36.1 min, cell-current limited (1C = 105 A) |
| Passive balancing, cell SOC spread at top of charge | 9.3 % -> 0.05 % in 30 days (off: 9.3 %) |

## 1. Pack sizing: LFP vs NMC 21700

Sweep on MIDC: 54 LFP and 144 NMC series/parallel layouts, 8 and 69 feasible. A layout must give 150 km MIDC range x 1.03 margin, hold 100 km/h on its continuous current, keep the pack OCV at the low SOC limit above the inverter minimum, stay under the system voltage limit, meet the MIDC trace and keep a 4-adult payload under GVW. Cheapest feasible pack wins.

| | LFP (EVE LF105, 3.2 V 105 Ah prismatic) | NMC (Samsung INR21700-50E, 3.63 V 4.9 Ah) |
|---|---|---|
| Layout | 76s1p (76 cells) | 84s14p (1176 cells) |
| Energy nominal / usable (kWh) | 25.5 / 20.4 | 20.9 / 18.8 |
| SOC window | 10%-90% | 5%-95% |
| Voltage min / nominal / max (V) | 190 / 243 / 277 | 210 / 305 / 353 |
| Pack mass (kg) / Wh per kg | 215 / 119 | 117 / 179 |
| Pack volume (L) | 146 | 59 |
| Current continuous / pulse / charge (A) | 105 / 315 / 105 | 137 / 206 / 69 |
| Current needed at 100 km/h (A) | 87 | 74 |
| Cost (USD, BNEF 2025 avg x retrofit markup) | 4,137 | 5,355 |
| Cycle life (datasheet) / km to 80 % capacity | 3,500 / 571,249 | 500 / 77,295 |
| Pack cost per 1,000 km of life (USD) | 7.24 | 69.28 |
| Charge temperature max (datasheet, degC) | 55 | 45 |
| Payload left under GVW (kg) | 342 | 440 |

![sizing](docs/figures/sizing_sweep.png)

## 2. Range, energy and performance

Backward-facing 1 Hz simulation: road load (rolling + aero + grade) + inertia incl. rotor and wheels -> motor torque/speed through the gear -> motor + inverter loss map -> pack (2-RC, lumped thermal). Regen above 5 km/h, up to 0.25 g, clamped by the BMS charge limit. Range = repeat the cycle from the top to the bottom of the SOC window. Test mass = kerb + 100 kg.

| Design | Cycle | Range (km) | Wh/km (battery) | Regen per cycle (Wh) | Friction brake per cycle (Wh) | Trace missed (s) | Pack T max (degC) |
|---|---|---|---|---|---|---|---|
| LFP | MIDC | 163.3 | 124.8 | 233 | 5 | 0 | 35.3 |
| LFP | WLTC-3b (capped 126 km/h) | 126.8 | 158.8 | 578 | 2 | 0 | 41.0 |
| NMC | MIDC | 156.1 | 121.4 | 212 | 5 | 0 | 42.6 |
| NMC | WLTC-3b (capped 126 km/h) | 116.6 | 158.4 | 469 | 57 | 29 | 63.1 |

Wall-to-battery through the 3.45 kW on-board charger (94.7 % at full power, model): MIDC 132 Wh/km, WLTC 168 Wh/km from the socket (pack charge efficiency not included).

| Design | 0-60 km/h (s) | Top speed (km/h) | Max continuous speed (km/h) | Grade start at GVW |
|---|---|---|---|---|
| LFP | 7.4 | 126 | 110 | 21 % |
| NMC | 6.8 | 126 | 126 | 21 % |

Vehicle: kerb 1,208 kg, frontal area 2.25 m2, Cd 0.45, Crr 0.011, wheel radius 0.313 m, overall ratios 10.88 (below 70 km/h) and 7.49.

Sensitivity (LFP pack):

| Case | MIDC range (km) | MIDC Wh/km | WLTC range (km) | WLTC Wh/km |
|---|---|---|---|---|
| baseline | 163.3 | 124.8 | 126.8 | 158.8 |
| cd x0.8 | 178.5 | 114.2 | 141.3 | 142.7 |
| cd x1.2 | 149.0 | 136.7 | 112.4 | 178.7 |
| four adults | 153.5 | 132.6 | 119.3 | 168.3 |
| single gear | 163.2 | 124.9 | 126.6 | 159.0 |

Single fixed gear (no launch gear): 0-60 km/h 10.9 s and grade start 14 %, so the 20 % ramp target needs the second (kept gearbox) ratio.

![cycles](docs/figures/cycles_power.png)

Drive losses at named operating points (LFP pack, nominal voltage):

| Point | Motor rpm | Torque (N*m) | Shaft kW | Cu loss (W) | Iron loss (W) | Inverter cond. (W) | Inverter sw. (W) | Motor eff. | Inverter eff. |
|---|---|---|---|---|---|---|---|---|---|
| city 30 km/h cruise | 2,767 | 5.5 | 1.61 | 4 | 362 | 28 | 21 | 81.5 % | 97.6 % |
| 50 km/h cruise | 4,612 | 7.8 | 3.78 | 7 | 778 | 40 | 30 | 82.8 % | 98.5 % |
| 100 km/h cruise | 6,349 | 26.8 | 17.84 | 114 | 1,058 | 181 | 119 | 93.8 % | 98.4 % |
| 0.2 g at 40 km/h | 3,689 | 87.5 | 33.79 | 1,455 | 507 | 913 | 427 | 94.5 % | 96.4 % |

![efficiency map](docs/figures/efficiency_map.png)

## 3. Cell model (2-RC) fitted to a public dataset

Dataset: LG 18650HG2, Kollmeyer et al., Mendeley Data V3, doi:10.17632/cp3473x7xv.3 (CC BY 4.0). HPPC pulses up to 4C fitted per SOC block (R0, R1, tau1, R2, tau2) by least squares; OCV from the C/20 discharge.

| Temperature | Capacity (Ah) | SOC blocks | Fit RMSE mean (mV) | R0 at 50 % SOC (mOhm) |
|---|---|---|---|---|
| 0 degC | 2.596 | 8 | 8.13 | 38.8 |
| 10 degC | 2.646 | 9 | 4.23 | 27.6 |
| 25 degC | 2.778 | 10 | 2.60 | 18.6 |
| 40 degC | 2.687 | 10 | 2.42 | 15.9 |

Validation of the 25 degC model on drive cycles it was not fitted on (10-100 % SOC):

| Cycle | Peak C-rate | Voltage RMSE (mV) | Max error (mV) | Cell temperature rise (K) |
|---|---|---|---|---|
| UDDS | 3.3 | 7.3 | 90 | 0.8 |
| LA92 | 4.4 | 16.4 | 137 | 1.3 |
| US06 | 6.4 | 36.3 | 234 | 2.9 |

LFP pack cell: 2-RC fitted to a PyBaMM DFN HPPC of the Prada2013 LFP cell (2.29 Ah, joint fit RMSE 3.8 mV), resistances scaled by capacity to the 105 Ah LF105 (x0.0218), R0 = 0.595 mOhm (datasheet 1 kHz bound 0.50 mOhm). OCV slope 20-80 % SOC: LFP 2.39 mV/% vs HG2 9.07 mV/%.

![cell](docs/figures/cell_fit.png)

## 4. SOC estimation: EKF vs coulomb counting

Sensor model: current noise 20 mA (1 sigma), bias 30 mA (about 1 % of 1C), voltage noise 5 mV; mean of 3 noise seeds. True SOC = the cycler's own Ah counter. EKF voltage noise R tuned on UDDS only: 80 mV (so UDDS is not a clean test; LA92 and US06 are held out).

| Data | Case | EKF RMSE (%) | CC RMSE (%) | EKF max error (%) | CC end error (%) |
|---|---|---|---|---|---|
| HG2 measured UDDS | noise only, correct start | 0.31 | 0.02 | 1.2 | -0.1 |
| HG2 measured UDDS | noise + 1% C bias, correct start | 0.29 | 2.78 | 1.3 | -4.9 |
| HG2 measured UDDS | noise + 1% C bias, start 20% low | 0.28 | 22.45 | 10.0 | -24.9 |
| HG2 measured LA92 | noise only, correct start | 1.26 | 0.06 | 4.0 | -0.1 |
| HG2 measured LA92 | noise + 1% C bias, correct start | 1.25 | 1.80 | 4.3 | -3.1 |
| HG2 measured LA92 | noise + 1% C bias, start 20% low | 0.92 | 21.58 | 9.8 | -23.1 |
| HG2 measured US06 | noise only, correct start | 2.17 | 0.03 | 4.3 | -0.0 |
| HG2 measured US06 | noise + 1% C bias, correct start | 2.11 | 0.73 | 4.3 | -1.3 |
| HG2 measured US06 | noise + 1% C bias, start 20% low | 2.11 | 20.63 | 10.1 | -21.3 |
| LFP DFN UDDS (C-rate scaled) | noise only, correct start | 1.37 | 0.10 | 3.8 | 0.2 |
| LFP DFN UDDS (C-rate scaled) | noise + 1% C bias, correct start | 2.04 | 3.11 | 3.8 | -5.3 |
| LFP DFN UDDS (C-rate scaled) | noise + 1% C bias, start 20% low | 3.62 | 22.75 | 18.3 | -25.3 |

Simple SOH (capacity) estimate: weighted least squares of Ah throughput against the EKF's SOC change after the first 10 minutes.

| Case | True Q (Ah) | Estimated Q (Ah) | Error (%) |
|---|---|---|---|
| measured UDDS, noise only | 2.778 | 2.784 | 0.2 |
| measured UDDS, noise + 1% C bias | 2.778 | 2.923 | 5.2 |
| measured LA92, noise only | 2.778 | 2.755 | -0.8 |
| measured LA92, noise + 1% C bias | 2.778 | 2.826 | 1.7 |
| measured US06, noise only | 2.778 | 2.874 | 3.5 |
| measured US06, noise + 1% C bias | 2.778 | 2.905 | 4.6 |
| synthetic SOH 100%, noise only | 2.778 | 2.778 | -0.0 |
| synthetic SOH 100%, noise + 1% C bias | 2.778 | 2.917 | 5.0 |
| synthetic SOH 90%, noise only | 2.500 | 2.512 | 0.5 |
| synthetic SOH 90%, noise + 1% C bias | 2.500 | 2.640 | 5.6 |
| synthetic SOH 80%, noise only | 2.223 | 2.246 | 1.1 |
| synthetic SOH 80%, noise + 1% C bias | 2.223 | 2.361 | 6.2 |

![ekf](docs/figures/ekf_soc.png)

## 5. PMSM field-oriented control

EMRAX 188 MV (10 pole pairs) at 243 V DC, 10 kHz control = PWM, Clarke/Park, PI current loops by pole-zero cancellation, circle voltage limit (d first), averaged min-max SVPWM, 1.5-sample delay, RK4 plant. The averaged inverter holds each leg's duty for the whole period (fixed voltage in the stator frame) and the controller rotates its command to the middle of the period it is applied in; the last row group repeats the test with the voltage held in the rotor frame instead (the idealisation the first version of this model used).

| Current loop | Value |
|---|---|
| Design crossover | 500 Hz |
| Phase margin / gain margin (with 1.5 Ts delay) | 63.0 deg / 10.5 dB |
| Closed-loop -3 dB bandwidth (delay model) | 1,084 Hz (no delay: 499 Hz) |
| Gains Kp / Ki (q axis) | 0.1382 V/A / 24.11 V/(A*s) |

q-axis step 0 -> 80 A, rotor held at speed (time-domain sim):

| Controller | rpm | Rise 10-90 % (ms) | Overshoot (%) | 2 % settling (ms) | Bandwidth from rise (Hz) | d-axis disturbance (A) |
|---|---|---|---|---|---|---|
| PI + decoupling | 0 | 0.321 | 2.0 | 0.50 | 1,090 | 0.0 |
| PI + decoupling | 2000 | 0.360 | 5.5 | 1.30 | 971 | 18.0 |
| PI + decoupling | 4000 | 0.444 | 16.1 | 3.90 | 789 | 31.1 |
| PI + decoupling | 5500 | 0.464 | 29.3 | 9.50 | 755 | 36.6 |
| discrete complex-vector PI | 0 | 0.320 | 2.2 | 0.80 | 1,093 | 0.0 |
| discrete complex-vector PI | 2000 | 0.320 | 2.8 | 0.80 | 1,095 | 6.4 |
| discrete complex-vector PI | 4000 | 0.349 | 4.8 | nan | 1,002 | 13.4 |
| discrete complex-vector PI | 5500 | 0.271 | 11.4 | nan | 1,290 | 23.9 |
| same, idealised dq-frame voltage hold | 0 | 0.320 | 2.2 | 0.80 | 1,093 | 0.0 |
| same, idealised dq-frame voltage hold | 2000 | 0.323 | 2.4 | 0.80 | 1,085 | 6.8 |
| same, idealised dq-frame voltage hold | 4000 | 0.329 | 3.3 | 0.90 | 1,063 | 13.5 |
| same, idealised dq-frame voltage hold | 5500 | 0.336 | 4.9 | 9.60 | 1,041 | 18.5 |

Speed loop (design 5 Hz, car inertia reflected to the shaft 2.36 kg*m2 vs rotor 0.0147):

| Speed test | Value |
|---|---|
| Small step 2000 -> 2010 rpm: rise / overshoot | 46 ms / 13.7 % (bandwidth from rise 7.6 Hz) |
| Large step 2000 -> 2500 rpm: rise (torque-limited) | 0.99 s, accel 43.0 rad/s2 vs limit 42.3 |
| 15 N*m load step: speed dip | 1.4 rpm |

Regenerative braking (0.25 g request from 6000 rpm, BMS charge-current limit clamps the negative torque):

| BMS case | Charge limit (A) | Power limit (kW) | Peak regen (kW) | Limit held |
|---|---|---|---|---|
| full charge limit (1C) | 105 | 25.54 | 24.37 | yes |
| cold/full pack (0.2C) | 21 | 5.11 | 5.57 | no |

![foc](docs/figures/foc_current.png)

![speed and regen](docs/figures/speed_regen.png)

## 6. Charging (CC-CV)

| Run | Time (min) | Energy in (kWh) | Peak current (A) | Peak power (kW) | Pack T max (degC) | CV reached |
|---|---|---|---|---|---|---|
| LFP, DC 30 kW, 20%->80%, 25 degC | 36.1 | 16.01 | 105 | 27.1 | 34.9 | no |
| LFP, DC 60 kW, 20%->80%, 25 degC | 36.1 | 16.01 | 105 | 27.1 | 34.9 | no |
| LFP, DC 30 kW, 20%->80%, 35 degC | 36.1 | 16.01 | 105 | 27.1 | 44.9 | no |
| LFP, DC 30 kW, 10%->100%, 25 degC | 54.0 | 23.96 | 105 | 28.9 | 39.9 | yes |
| LFP, AC 230 V / 15 A + OBC, 20%->80%, 25 degC | 286.6 | 15.61 | 14 | 3.3 | 26.1 | no |
| LFP, AC 230 V / 15 A + OBC, 10%->100%, 25 degC | 429.2 | 23.37 | 14 | 3.3 | 26.4 | no |
| NMC, DC 30 kW, 20%->80%, 25 degC | 46.8 | 13.40 | 69 | 23.2 | 43.4 | no |
| NMC, DC 60 kW, 20%->80%, 25 degC | 46.8 | 13.40 | 69 | 23.2 | 43.4 | no |
| NMC, DC 30 kW, 20%->80%, 35 degC | 106.4 | 13.20 | 69 | 21.7 | 44.1 | no |
| NMC, DC 30 kW, 10%->100%, 25 degC | 111.9 | 20.12 | 69 | 22.1 | 43.6 | yes |
| NMC, AC 230 V / 15 A + OBC, 20%->80%, 25 degC | 239.0 | 13.02 | 11 | 3.3 | 27.6 | no |
| NMC, AC 230 V / 15 A + OBC, 10%->100%, 25 degC | 361.9 | 19.71 | 12 | 3.3 | 28.1 | no |

On-board charger model at the 230 V / 15 A socket limit: 94.7 % efficient, 182 W loss.

![charging](docs/figures/charging.png)

## 7. BMS: balancing, protection, thermal

Passive balancing, 76 series cells, capacity spread 1% and initial SOC spread 2% (1 sigma), 20 Ohm bleed resistors (~0.17 A) switched in the LFP top knee during charge and the overnight rest; one 2 h drive + full charge per day.

| Measure | Balancing off | Balancing on |
|---|---|---|
| Cell SOC spread at top of charge, day 1 -> day 30 | 9.32 -> 9.34 % | 9.32 -> 0.046 % |
| Usable Ah on day 30 | 85.5 | 92.3 |
| Days to spread < 1 % | - | 8 |

![balancing](docs/figures/balancing.png)

Protection (fault injected at t = 5 s, 1 s debounce):

| Injected | Detected | Latency (s) | Fault flags |
|---|---|---|---|
| over-voltage (cell 3.75 V while charging) | yes | 1.0 | OV |
| under-voltage (cell 2.40 V) | yes | 1.0 | UV |
| discharge pulse over 3C | yes | 1.0 | OC_DIS_PULSE |
| continuous over 1C (1.3C) | yes | 20.0 | OC_DIS_CONT |
| charge over-current (1.2C) | yes | 1.0 | OC_CHG |
| charge over-temperature (57 degC) | yes | 1.0 | OT_CHG |
| charge under-temperature (-2 degC) | yes | 1.0 | UT_CHG |
| normal drive (60 A, 3.3 V, 30 degC) | no | - | - |

Lumped thermal (heat capacity 150 kJ/K, heat = I^2 R0 + I x RC overpotentials), full WLTC range drive:

| Case | Pack T max (degC) | Rise (K) |
|---|---|---|
| WLTC-3b range, air (natural convection), 30 degC | 41.0 | 11.0 |
| WLTC-3b range, air (natural convection), 40 degC | 51.0 | 11.0 |
| WLTC-3b range, cold plate, 30 degC | 34.1 | 4.1 |
| WLTC-3b range, cold plate, 40 degC | 44.1 | 4.1 |

LF105 discharge limit: 55 degC.

## 8. HV pre-charge and contactor sequence

DC link 500 uF, pre-charge 200 Ohm (allowed range 55-334 Ohm for a 5 A relay and half the timeout), at the pack maximum 277 V: tau 100 ms, 95 % in 300 ms, peak 1.39 A / 385 W, 19.2 J in the resistor. Closing K+ with no pre-charge: up to 13.9 kA (path resistance only).

| Case | Final state | Fault | Ready at (s) | Peak current (A) | Sequence |
|---|---|---|---|---|---|
| normal | READY | - | 0.465 | 692 | OPEN -> WELD_CHECK -> CLOSE_NEG -> PRECHARGE -> CLOSE_POS -> READY |
| HVIL opens at 1.0 s | FAULT | HVIL | 0.465 | 692 | OPEN -> WELD_CHECK -> CLOSE_NEG -> PRECHARGE -> CLOSE_POS -> READY -> FAULT |
| DC link shorted | FAULT | PRECHARGE_TIMEOUT | - | 1 | OPEN -> WELD_CHECK -> CLOSE_NEG -> PRECHARGE -> FAULT |
| K+ welded | FAULT | WELD_KPOS | - | 13,870 | OPEN -> WELD_CHECK -> CLOSE_NEG -> FAULT |

![precharge](docs/figures/precharge.png)

Hazard analysis: [docs/HARA.md](docs/HARA.md).

## 9. CAN

`can/ev_pack.dbc`: 7 messages, worst-case bus load 1.28 % at 500 kbit/s. One WLTC-3b (capped 126 km/h) drive encoded, sent on a python-can virtual bus and decoded: 75606 frames sent, 75606 received, 0 CRC errors, worst signal error 0.50 LSB (rounding). Log: `results/can/ev_pack_wltc.log` (candump format, 75606 lines, gitignored).

| Message | ID | DLC | Cycle (ms) | Signals |
|---|---|---|---|---|
| EVP_PackStatus | 0x300 | 8 | 100 | PackVoltage, PackCurrent, SOC, PackState, ContactorPos, ContactorNeg, PrechargeRelay, HvilClosed, AliveCounter, BalancingActive, Checksum |
| EVP_CellStats | 0x301 | 8 | 100 | CellVoltageMax, CellVoltageMin, CellMaxIndex, CellMinIndex, TempMax, TempMin |
| EVP_Limits | 0x302 | 8 | 100 | DischargeCurrentLimit, ChargeCurrentLimit, DischargePowerLimit, ChargePowerLimit |
| EVP_Energy | 0x303 | 8 | 1000 | EnergyRemaining, EnergyNominal, SOH, CapacityEstimate |
| EVP_ChargeRequest | 0x304 | 8 | 1000 | ChargeVoltageRequest, ChargeCurrentRequest, TimeToSoc80, ChargeMode, ChargeComplete |
| EVP_Faults | 0x305 | 8 | 100 | FaultActive, FaultLatched, FaultEventCount, LastFault, AliveCounter, Checksum |
| VCU_PackCommand | 0x310 | 2 | 100 | RequestMode, ClearFaults, BalancingEnable, AliveCounter, Checksum |


## 10. MATLAB / Simulink / Simscape cross-check

Run in MATLAB 26.2.0.3468271 (R2026b) Update 2 on 24-Nov-2026 15:58:54. Step status: calc_sizing ran, calc_range ran, calc_charge ran, calc_ekf ran, calc_foc_design ran, build_pack_model ran, build_pack_simscape ran, build_foc_model ran, build_foc_simscape ran.

| Step | Quantity | MATLAB | Python | Within tolerance |
|---|---|---|---|---|
| calc_sizing | pack energy nominal (kWh) | 25.536 | 25.536 | yes |
| calc_sizing | pack energy usable (kWh) | 20.429 | 20.429 | yes |
| calc_sizing | pack voltage nominal (V) | 243.2 | 243.2 | yes |
| calc_sizing | pack voltage min (V) | 190 | 190 | yes |
| calc_sizing | pack voltage max (V) | 277.4 | 277.4 | yes |
| calc_sizing | pack mass (kg) | 214.97 | 214.97 | yes |
| calc_sizing | pack cost (USD) | 4136.8 | 4136.8 | yes |
| calc_range | MIDC range (km) | 163.27 | 163.27 | yes |
| calc_range | MIDC Wh/km | 124.79 | 124.79 | yes |
| calc_range | MIDC pack T max (degC) | 35.324 | 35.324 | yes |
| calc_range | WLTC range (km) | 126.79 | 126.79 | yes |
| calc_range | WLTC Wh/km | 158.78 | 158.78 | yes |
| calc_range | WLTC pack T max (degC) | 41.006 | 41.006 | yes |
| calc_charge | DC 30 kW 20->80 % time (min) | 36.083 | 36.083 | yes |
| calc_ekf | EKF SOC RMSE, UDDS low start (%) | 0.27574 | 0.27575 | yes |
| calc_ekf | CC SOC RMSE, UDDS low start (%) | 22.443 | 22.443 | yes |
| calc_foc_design | current loop Kp (V/A) | 0.13823 | 0.13823 | yes |
| calc_foc_design | current loop Ki (V/(A s)) | 24.108 | 24.108 | yes |
| calc_foc_design | crossover (Hz) | 500 | 500 | yes |
| calc_foc_design | phase margin (deg) | 63 | 63 | yes |
| calc_foc_design | gain margin (dB) | 10.459 | 10.459 | yes |
| calc_foc_design | closed-loop -3 dB bandwidth (Hz) | 1081.9 | 1084 | yes |
| build_pack_model | Simulink 2-RC pack end SOC | 0.65306 | 0.65306 | yes |
| build_pack_model | Simulink 2-RC pack min voltage (V) | 237.29 | 237.29 | yes |
| build_pack_model | Simulink 2-RC pack voltage RMSE vs Python (V) | 0.0004706 | 0 | yes |
| build_pack_simscape | Simscape 2-RC pack end SOC | 0.65307 | 0.65306 | yes |
| build_pack_simscape | Simscape 2-RC pack min voltage (V) | 248.66 | 247.84 | no |
| build_pack_simscape | Simscape 2-RC pack voltage RMSE vs Python (V) | 1.2782 | 0 | yes |
| build_foc_model | iq step rise 10-90 % at 0 rpm (ms) | 0.32033 | 0.32035 | yes |
| build_foc_model | iq step overshoot at 0 rpm (%) | 2.1748 | 2.1748 | yes |
| build_foc_model | iq step rise 10-90 % at 5500 rpm (ms) | 0.26503 | 0.27128 | yes |
| build_foc_model | iq step overshoot at 5500 rpm (%) | 11.445 | 11.444 | yes |
| build_foc_simscape | Simscape PMSM iq settles to 80 A at 0 rpm | 72.99 | 80 | no |
| build_foc_simscape | Simscape PMSM iq settles to 80 A at 5500 rpm | -106.24 | 80 | no |
