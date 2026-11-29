# Failures, workarounds and limits

What broke while building this, and what the results do **not** show. Read this before quoting a
number. Section numbers point to [RESULTS.md](RESULTS.md).

## It is a design, not a measurement of the 2021 car

1. **Nothing measured on the real Ambassador.** The 2021 report has no pack voltage, kWh, chemistry,
   motor or controller rating for the car the team built (see README). The twin designs a pack and
   drive *for that body*; it does not reproduce what was fitted. The 2025 "Journal" draft numbers
   (55 km, 8.92 kWh, a generator hybrid) belong to another car and are never used (a test checks
   that no input cites it).
2. **Body numbers are partly guesses.** Mass, size and tyres are the public Ambassador 1.8 spec. Cd
   (0.45), frontal-area factor, rolling resistance, the 200 kg of removed petrol parts and the 35 kg
   of added EV parts are assumptions (ASSUMPTIONS.md). Cd +-20 % moves the MIDC range by roughly
   -9 % / +9 % (sec. 2 sensitivity table).
3. **Gear ratios are computed, not the Ambassador's.** The two overall ratios come from the top-speed
   and 20 % grade-start targets. I found no citable source for the Ambassador gearbox and axle
   ratios, so the twin does not claim to match them.
4. **Pack packaging is not checked.** Pack mass uses a 0.70 cell-to-pack ratio and volume a 0.50
   ratio (assumptions). Whether 146 L of LFP pack fits the Ambassador boot was not checked.
5. **Cost is a market average x 2.** BNEF 2025 average pack prices with an assumed x2 retrofit
   markup and a rounded exchange rate. It ranks LFP vs NMC; it is not a quote.

## Drive cycles

6. **MIDC is built, not downloaded.** MIDC for M1 cars = 4 x ECE-15 + EUDC with the top speed held
   at 90 km/h; the twin caps the NEDC table from the JRC `wltp` package at 90 km/h in the EUDC part.
   The official ARAI trace was not available to compare against.
7. **WLTC is capped without distance compensation.** The car's top speed is 126 km/h (motor speed
   limit x gear), below the WLTC 3b peak of 131.3 km/h, so the trace is capped at 126 km/h (GTR 15
   capped-speed rule) but the extra distance segments that rule adds are not added.

## Cell and pack model

8. **The LFP pack cell is simulated, not measured.** No public dynamic test of the EVE LF105 exists.
   Its 2-RC model is fitted to a PyBaMM DFN HPPC of the Prada2013 parameter set (an A123 26650 LFP
   cell), resistances scaled by capacity (2.29 -> 105 Ah) and R0 floored at the LF105 datasheet
   1 kHz bound. The measured-data fit (sec. 3) is on a different cell (LG HG2 NMC).
9. **The NMC pack cell reuses the HG2 fit.** The Samsung 50E (21700) model is the LG HG2 (18650)
   fit with resistances scaled by capacity and R0 floored at the 50E datasheet impedance. The 50E
   datasheet gives no pulse rating, so the pulse limit is 1.5 x continuous (assumption).
10. **Sizing on one cycle is not enough.** The cheapest NMC pack passes every sizing check on MIDC,
    but on WLTC it misses the trace for 29 s and reaches 63 degC (sec. 2). The LFP choice does not
    depend on this, but the sizing rule should also run WLTC.
11. **No temperature dependence in the pack.** The HG2 fit shows R0 about doubling from 25 to 0 degC
    (sec. 3), but the pack model uses 25 degC parameters at every temperature, so the thermal cases
    show the same range at 30 and 40 degC and cold-weather range/charging is not modelled.
12. **One thermal node per pack.** No cell-to-cell temperature spread, no cooling-plate design; the
    air (4 W/K) and cold-plate (60 W/K) conductances are assumptions.
13. **No hysteresis.** LFP has a large charge/discharge OCV hysteresis; it is not modelled.
14. **LFP CC-CV barely shows a CV phase.** The Prada2013 OCV only rises steeply above ~98 % SOC, so
    the pack reaches 76 x 3.65 V almost at full charge and the 10 -> 100 % time is CC-dominated
    (sec. 6). A real LF105 pack has a longer CV tail; the 20 -> 80 % number is not affected (CC,
    cell-current limited).

## Fitting bug found and fixed this run

15. **HG2 fit at 0/10/40 degC was broken.** The first run gave 128 / 94 / 61 mV mean fit error at
    0 / 10 / 40 degC (25 degC was fine). Cause: the last "block" of those HPPC files is the
    charge-back segment, which has no discharge pulse but was still fitted (one block had 1,083 mV
    RMSE). Fix in `hg2.fit_hppc`: skip blocks without a discharge pulse. After: 8.1 / 4.2 / 2.6 /
    2.4 mV.

## SOC / SOH estimation

16. **The EKF does not always beat coulomb counting.** With a correct start, coulomb counting with
    a 1 % C bias still wins on US06 (0.73 % vs EKF 2.11 % RMSE): at 6.5C peaks the 2-RC model is
    36 mV off (sec. 3), and the EKF follows that model error. The EKF's value is that it recovers
    from a wrong start and cancels bias drift (sec. 4), not lower error when coulomb counting is
    well initialised.
17. **EKF tuning used UDDS.** The voltage-noise setting (80 mV) was picked on UDDS, so UDDS rows are
    not a clean test; LA92 and US06 are held out. "True SOC" is the cycler's own Ah counter.
18. **LFP plateau defeats a voltage-based EKF.** The LFP OCV slope is 2.4 mV per % SOC between 20 and
    80 % (HG2: 9.1). Started 20 % low, the EKF stays stuck for the first ~45 min and ends at 3.6 %
    RMSE with an 18 % peak error (sec. 4, figure). A real LFP BMS needs rest-OCV resets at the
    ends of the plateau, a hysteresis model, or an independent capacity reference.
19. **SOH is biased by current-sensor offset.** The capacity estimate is within about 1 % of truth
    with noise only on synthetic cells, but a 1 % C current bias adds about 5-6 % (sec. 4), because
    the Ah throughput itself is biased. Offset learning at rest would be needed first.

## Motor drive

20. **Averaged inverter, ideal plant.** No switching ripple, dead time or sensor quantisation; the dq
    plant is linear (no saturation), so the current is capped at the torque-equivalent 312 A peak
    instead of the datasheet 438 A peak. Rotor speed is held constant in the current-loop tests.
21. **The first FOC sim had a start-up artefact.** Starting a spinning motor with zero applied
    voltage short-circuits the back-EMF (up to -308 A d-axis at 700 rad/s), which looked like an
    unstable controller. Fixed by starting from the back-EMF voltage (`FOCSim.run`).
22. **Textbook PI + decoupling degrades with speed, and my first inverter model hid part of it.**
    With 10 pole pairs at 10 kHz the rotor turns 0.58 electrical rad per sample at 5500 rpm. The
    first FOC model held the voltage constant in the rotor (dq) frame over each PWM period, which
    is an idealisation: a real inverter holds each leg's duty, so the voltage is fixed in the
    stator frame while the rotor turns. Running the MATLAB model's controller code in an
    abc-hold loop under Octave showed the difference, so the Python model now holds the voltage in
    the stator frame and the controller rotates its command by 1.5 Ts (sec. 5 shows both). With
    the physical hold, overshoot at 5500 rpm is about 11 % for the discrete complex-vector PI and
    about 29 % for PI + decoupling; at standstill both are 2 %. At 5500 rpm the 243 V pack leaves
    little voltage headroom (back-EMF is close to the SVPWM limit), which adds to the overshoot.
    A higher PWM frequency or a delay-compensating (Smith-predictor or deadbeat) design would be
    the next step.
23. **Iron loss is a one-number fit.** The iron-loss coefficient is set so the motor's peak
    efficiency equals the datasheet 96 %; part-load efficiency (81-83 % at 30-50 km/h cruise) is
    therefore uncertain. The EMRAX efficiency map was not digitised to check it.
24. **Inverter losses from datasheet points at 125 degC** with assumed knee voltages; no inverter
    thermal model.
25. **Regen limit uses a 2 % margin.** The clamp is computed from mechanical power; the d-axis
    current adds a little electrical power, so without the margin the cold-pack case exceeded the
    limit by about 1 %.

## HV safety

26. **No cable inductance.** Pre-charge and inrush currents are limited only by resistance, so the
    13.9 kA "no pre-charge" and 692 A "K+ closes at 95 %" peaks are upper bounds. Raising the close
    threshold to 98 % would cut the second one further.
27. **The HARA is a student exercise** (docs/HARA.md): S/E/C are judgement calls, no FTTI, no
    hardware metrics, no isolation monitor.

## Not run here

28. **MATLAB / Simulink / Simscape hand-off: run 2026-11-24 (R2026b), 31/34 OK.** Misses: Simscape pack min voltage (only 19 of 1,801 samples logged by the variable-step solver → fixed with a 1 s To Workspace sample time), Simscape Electrical PMSM iq 73.0 A (0 rpm) and -106.2 A (5500 rpm) vs 80 A (suspected q-axis rotor angle default + one mechanical connection skipped → d-axis set + connection log added; re-run pending). Earlier: written, not run (no MATLAB on this Linux machine).
    The plain calculation scripts (`calc_sizing`, `calc_range`, `calc_charge`, `calc_ekf`) and the
    FOC model's controller/plant code (in a loop that copies the Simulink timing) were run under GNU
    Octave; `calc_foc_design` (Control System Toolbox) and the four
    model builders need MATLAB Online. The Simscape models are the least certain (port order and
    the PMSM angle convention are release dependent).
29. **CI workflow: written, not run.**
