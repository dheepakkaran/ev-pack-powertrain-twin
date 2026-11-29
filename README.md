# ev-pack-powertrain-twin

A simulation twin of a **battery-electric Hindustan Ambassador**: traction pack sizing (LFP vs NMC
21700), a 2-RC cell model fitted to a public test dataset, EKF state-of-charge and simple
state-of-health estimation, passive balancing, a lumped thermal model, PMSM field-oriented control
with regenerative braking, CC-CV charging, the HV pre-charge / contactor sequence with a short
ISO 26262-style HARA, and the pack signals on CAN. Core models are Python; a MATLAB hand-off
re-runs the calculations and builds the Simulink and Simscape models from scripts.

![cycles and battery power](docs/figures/cycles_power.png)

## The story behind it

In 2021, for our BE (EEE) final-year project, a team of
three of us took a real white Hindustan Ambassador, pulled out the engine, fuel system and exhaust,
put a traction battery pack in the boot, and drove the car on the campus road. I handled the
battery. (The twin keeps the gearbox and rear axle, as the conversion method in our report did.)

The car moved. The report did not hold up: it has **no pack calculation at all** - no voltage, no
kWh, no cell count, no range or charging estimate for the car we built, and the motor table in it
is a catalogue page. This project does that missing engineering properly, for the same body, with
every input cited and every result produced by code:

- what pack the Ambassador actually needs, and why LFP beats NMC 21700 for this car,
- how far it goes on the Indian MIDC and the WLTP class 3 cycle, and how fast it charges,
- how the BMS knows its state of charge, keeps cells balanced and protects them,
- how the motor is controlled, how much regen the battery can take, and how the HV system
  switches on safely.

The real pack's numbers are still unknown (the report never recorded them), so this is a design
for that car, not a reconstruction of it.

## Results

<!-- RESULTS:BEGIN -->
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
<!-- RESULTS:END -->

Every number above comes from `results/*.json`.
Full tables and all figures: [RESULTS.md](RESULTS.md). Inputs with sources:
[ASSUMPTIONS.md](ASSUMPTIONS.md).

| | |
|---|---|
| ![sizing](docs/figures/sizing_sweep.png) | ![ekf](docs/figures/ekf_soc.png) |
| ![foc](docs/figures/foc_current.png) | ![regen](docs/figures/speed_regen.png) |
| ![charging](docs/figures/charging.png) | ![balancing](docs/figures/balancing.png) |

## Architecture

```
 drive cycle (MIDC / WLTC 3b, 1 Hz)
        |
        v
 vehicle: road load (Crr, Cd*A, grade) + inertia (car, wheels, rotor through the gear)
        |  wheel force -> motor torque / speed (two kept-gearbox ratios)
        v
 drive: EMRAX 188 PMSM dq model (MTPA / field weakening solve) + FS400 IGBT inverter losses
        |  loss map P_loss(T, w, Vdc), torque envelope T_max(w, Vdc)
        v
 pack: n_s x n_p cells, 2-RC model (OCV(SOC), R0, R1C1, R2C2) + lumped thermal node
        |  current, terminal voltage, SOC, temperature
        +--> BMS: limits + debounce, passive balancing, charge-current limit -> regen clamp
        +--> EKF SOC + capacity (SOH)           +--> CAN frames (can/ev_pack.dbc)
        +--> CC-CV charger / on-board charger   +--> HV sequencer: K-, pre-charge, K+, HVIL

 FOC (separate time-domain sim at 10 kHz): Clarke/Park -> complex-vector PI (d, q) ->
 circle voltage limit -> SVPWM (averaged, duty held per period) -> one-period delay -> dq PMSM (RK4);
 speed PI outside it; regen torque clamped by the BMS charge limit.
```

| Module | What it does |
|---|---|
| `src/evtwin/params.py` | every input number with unit, source and kind (spec / datasheet / regulation / market / design / assumption) |
| `cycles.py` | MIDC and WLTC class 3b speed traces |
| `vehicle.py` | mass build-up, road load, backward drive-cycle sim, range test, 0-60 / top speed / grade |
| `motor.py` | PMSM steady state (lowest-current dq solve under the voltage limit), iron loss, inverter conduction + switching losses (Graovac & Purschel), drive loss map |
| `pack.py`, `sizing.py` | pack figures and dynamics; series/parallel sweep against the requirements |
| `ecm.py`, `hg2.py`, `lfp.py` | 2-RC model; fit to LG HG2 HPPC at four temperatures; LFP cell from a PyBaMM DFN |
| `ekf.py` | 3-state EKF, coulomb counting, capacity least squares |
| `bms.py` | protection with debounce, passive balancing simulation |
| `foc.py` | transforms, SVPWM, PI tuning, loop analysis (python-control), 10 kHz FOC simulation |
| `charging.py` | CC-CV with thermal derating, on-board charger loss model |
| `safety.py` | pre-charge sizing, HV contactor state machine with fault cases |
| `canbus.py` | DBC encode with CRC-8, python-can virtual bus round trip, candump log |

## How to run

```bash
uv sync                  # Python 3.12 env
uv run python -m pytest -q   # physics sanity tests on the stored results
```

## MATLAB / Simulink / Simscape

`matlab/` contains `.m` scripts that re-run the pack sizing,
the drive-cycle range test, CC-CV charging, the EKF and the FOC current-loop design, and that
**build four models programmatically**: a 2-RC pack in plain Simulink blocks, the same cell as a
Simscape Foundation electrical network, a 10 kHz FOC drive (controller, delay, averaged inverter,
dq PMSM) in Simulink, and a best-effort Simscape Electrical PMSM version. `run_all.m` runs
everything and writes a JSON comparison against the Python numbers. Steps for MATLAB Online:
[matlab/README.md](matlab/README.md).

## CAN

`can/ev_pack.dbc`: pack status, cell extremes, current/power limits, energy + SOH, charge request,
faults and the VCU command, CRC-8 SAE J1850, 4-bit alive counter, little-endian signals.

## Repo layout

```
src/evtwin/   models (above)                 results/   JSON from the studies
tests/        pytest                         can/       DBC
docs/         HARA, figures                  matlab/    MATLAB / Simulink / Simscape models
```

## Limits

- Simulation only; the real converted car's pack numbers were never recorded.
- MATLAB Online R2026b run: **31 of 34 checks** match the Python results. The 3 misses are in
  Simscape (pack minimum voltage logged on too few samples, and the Simscape Electrical PMSM
  angle convention); fixes are written and a second run is planned.
- More limits and what broke: [FAILURES.md](FAILURES.md).
- EKF loses to coulomb counting on US06 when the start SOC is correct (table above).

## Data and licences

LG 18650HG2 data: Kollmeyer et al., McMaster University, Mendeley Data V3,
doi:10.17632/cp3473x7xv.3, CC BY 4.0. Drive-cycle tables: JRC `wltp` package (EUPL). LFP cell:
PyBaMM `Prada2013` parameter set. Datasheets cited in ASSUMPTIONS.md.
