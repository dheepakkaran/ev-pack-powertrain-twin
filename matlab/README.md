# MATLAB / Simulink / Simscape

The twin's core models are Python (they run on the Linux build machine, which has no MATLAB).
This folder re-runs the key calculations in MATLAB and **builds the Simulink and Simscape models
from scripts**, then compares every number with the Python results. Status: **run in MATLAB Online R2026b on 2026-11-24: 31 of 34 checks within tolerance** (all calcs, Simulink 2-RC pack, Simulink 10 kHz FOC; the 3 misses are Simscape: pack min voltage logged on only 19 samples, and the best-effort Simscape Electrical PMSM: iq 73.0 A at 0 rpm / -106.2 A at 5500 rpm vs 80 A). Second run pending with fixes (1 s logging grid, PMSM d-axis angle definition, per-connection log). The plain calc scripts and the FOC controller code were first checked under GNU Octave. The numbers to match are in `data/python_results.json`.

## Run in MATLAB

Export `data/` from the Python results, then in MATLAB (R2026b):
```matlab
run_all
```
It runs every step below, keeps going if one fails (error and line in `out/matlab_run_log.txt`),
and writes `out/matlab_results.json` for comparison with the Python numbers.

## Files

| File | What it does | Needs |
|---|---|---|
| `run_all.m` | runs every step below, logs, writes `out/matlab_results.json` | MATLAB |
| `calc_sizing.m` | pack kWh, voltage window, mass, cost from the cell datasheet numbers | MATLAB |
| `calc_range.m` | line-by-line copy of the Python backward drive-cycle sim (road load, gear, motor + inverter loss map via `interpn`, 2-RC pack, thermal node, regen limits): MIDC + WLTC range and Wh/km | MATLAB |
| `calc_charge.m` | CC-CV 20 -> 80 % on the 30 kW DC charger | MATLAB |
| `calc_ekf.m` | 3-state EKF vs coulomb counting on the exact corrupted HG2 UDDS samples Python used | MATLAB |
| `calc_foc_design.m` | current-loop PI design, `margin`, `bandwidth` with the 1.5-sample delay (Pade), plus `pidtune` for reference | Control System Toolbox |
| `build_pack_model.m` | builds `out/ev_pack_2rc.slx` from basic Simulink blocks (OCV lookup, R0, two RC integrators, SOC), drives it with the Python WLTC pack current, compares voltage and SOC | Simulink |
| `build_pack_simscape.m` | builds `out/ev_pack_simscape.slx`: the cell as a Simscape Foundation electrical network (controlled OCV source, R0, two RC pairs, controlled current source), same comparison | Simscape |
| `build_foc_model.m` | builds `out/ev_foc_drive.slx`: 10 kHz discrete FOC (Clarke/Park, complex-vector PI, circle limit, SVPWM in MATLAB Function blocks) -> one-period delay -> averaged inverter -> continuous dq PMSM; runs the 0 -> 80 A iq step at 0 and 5500 rpm | Simulink |
| `build_foc_simscape.m` | best effort: same controller driving the Simscape Electrical PMSM block through a three-phase controlled voltage source, rotor held at speed | Simscape Electrical |
| `load_inputs.m`, `pack_*.m`, `foc_code.m`, `add_blk.m`, `set_mfunc.m`, `ps_ports.m`, `connect_try.m`, `set_by_prompt.m`, `report_row.m`, `compare_pack.m` | helpers | |
| `data/twin_inputs.json` | every model input (vehicle, pack, cell tables, drive loss map, cycles, motor, control) | |
| `data/python_results.json` | the Python numbers to reproduce | |
| `data/ekf_udds_input.csv` | LG HG2 UDDS (Kollmeyer et al., Mendeley Data, doi:10.17632/cp3473x7xv.3, CC BY 4.0) with the Python sensor noise and bias already added | |
| `data/wltc_pack_trace.csv` | pack current, voltage and SOC of one WLTC run from Python | |

## Expected agreement

- `calc_sizing`, `calc_foc_design` gains: exact (same formulas).
- `calc_range`, `calc_charge`, `calc_ekf`: same algorithm; small differences from `interp1`/`interpn`
  vs numpy only (tolerances 0.5-2 %).
- Simulink pack: fixed-step ode4 vs the Python exact exponential update; expect mV-level voltage RMSE.
- Simulink FOC: same controller code and timing as the Python `FOCSim` (duty held per period in
  the stator frame, command rotated by 1.5 Ts, one-period delay). The only difference is the
  integrator (ode4 at Ts/20 vs RK4 with 4 sub-steps), so rise time and overshoot should agree to
  a few percent. The same code already ran under GNU Octave in a loop with this timing
  (GNU Octave check).
- Simscape models: never run. Port order and the PMSM angle convention depend on the release; the
  scripts try each port until the domain matches and print every parameter they set.
