# Hazard analysis and risk assessment (ISO 26262-3 style, short)

**Item:** high-voltage traction pack (76s1p LFP, 190-277 V), BMS, contactors + pre-charge, inverter
and PMSM of the battery-electric Hindustan Ambassador twin. Rear-wheel drive through the kept
gearbox and differential; friction brakes and steering unchanged.

This is a student design exercise, not a safety case. Severity (S), exposure (E) and
controllability (C) are my judgement for an Indian city/highway car; ASIL follows the ISO 26262-3
table (equivalent to S + E + C: 10 = D, 9 = C, 8 = B, 7 = A, lower = QM). "Twin evidence" says
what in this repo exercises the safety mechanism; none of it is a verified implementation.

## Operational situations

| ID | Situation | E |
|---|---|---|
| OS1 | Urban driving, mixed traffic, 0-60 km/h | E4 |
| OS2 | Highway, 80-120 km/h | E4 |
| OS3 | DC fast charging or overnight AC charging, parked (people nearby, garage) | E4 |
| OS4 | Wet road braking (monsoon) | E3 |
| OS5 | After a crash, or in a workshop with covers open | E2 |

## Hazards, ASIL and safety goals

| ID | Malfunction | Hazardous event | Sit. | S | E | C | ASIL | Safety goal | Twin evidence |
|---|---|---|---|---|---|---|---|---|---|
| H1 | Cell over-charged (BMS misses OV, charger keeps current) | Thermal runaway / fire while parked or charging | OS3 | S3 | E4 | C3 | D | SG1: stop charge current before any cell exceeds its datasheet maximum (3.65 V LFP) | OV and charge over-current flags with 1 s debounce (`bms.Protection`, RESULTS sec. 7); CV at n_s x 3.65 V in `charging.cc_cv`; ChargeCurrentLimit on CAN |
| H2 | Over-temperature or over-current not detected while driving | Thermal event with occupants inside | OS1, OS2 | S3 | E4 | C2 | C | SG2: limit current and open contactors before cell temperature or current leaves the datasheet window | OT/OC flags, 30 s continuous-current window; lumped thermal cases (RESULTS sec. 7) |
| H3 | Torque error from the drive (current-sensor offset, wrong angle, controller windup) | Unintended acceleration | OS1 | S3 | E4 | C2 | C | SG3: actual torque follows the request within a bound; torque request rate-limited | FOC current-loop step tests, anti-windup, circle voltage limit (RESULTS sec. 5); no plausibility monitor implemented |
| H4 | Excessive regen on the rear axle | Rear wheels lock, car yaws on a wet road | OS4 | S3 | E3 | C2 | B | SG4: limit regen deceleration and hand braking over to friction brakes | regen capped at 0.25 g and faded below 5 km/h (`vehicle.run_cycle`); BMS charge limit clamps regen torque (RESULTS sec. 5) |
| H5 | Unexpected loss of propulsion (false BMS fault, HVIL glitch opens contactors) | Car stops in highway traffic | OS2 | S2 | E4 | C2 | B | SG5: no contactor opening without a confirmed fault; warn and derate first | 1 s debounce on all faults; normal-drive case raises no fault (RESULTS sec. 7). Derate-before-open not implemented |
| H6 | HV not isolated (contactor welded by inrush, no pre-charge) | Electric shock after a crash or in service | OS5 | S3 | E2 | C3 | B | SG6: pre-charge the DC link before closing K+; detect a welded K+ before every start | pre-charge to 95 % with timeout, weld check on K- close (`safety.HVSequencer`, RESULTS sec. 8) |
| H7 | DC-link short not detected during pre-charge | Pre-charge resistor overheats, fire | OS3 | S2 | E4 | C3 | C | SG7: abort pre-charge if 95 % is not reached in time | PRECHARGE_TIMEOUT case (RESULTS sec. 8) |
| H8 | SOC overestimated | Car stranded on a highway shoulder | OS2 | S1 | E4 | C1 | QM | quality goal: SOC error < 3 % | EKF vs coulomb counting study (RESULTS sec. 4); LFP plateau weakness noted in FAILURES.md |

## Technical safety concepts left out (honest gaps)

- No second, independent measurement path (no redundant cell-voltage monitor, no current-sensor
  plausibility check against the inverter's own DC-current estimate).
- No isolation-resistance monitor model (IEC 61851 / UN R100 requirement for the real car).
- No fault tolerant time intervals were derived; the 1 s debounce is a placeholder.
- No hardware metrics (SPFM / LFM / PMHF); there is no hardware design to compute them on.
