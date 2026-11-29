function rows = calc_foc_design(P, R)
%CALC_FOC_DESIGN  Current-loop PI design (pole-zero cancellation) and its frequency response
%   with the 1.5-sample computation + PWM delay (3rd-order Pade), Control System Toolbox.
Ts = 1 / P.control.f_ctrl;
wc = 2 * pi * P.control.bw_current_hz;
Lq = P.motor.lq; Rs = P.motor.rs_hot;
Kp = wc * Lq; Ki = wc * Rs;
s = tf('s');
plant = 1 / (Lq * s + Rs);
C = Kp + Ki / s;
[num, den] = pade(1.5 * Ts, 3);
L = C * plant * tf(num, den);
T = feedback(L, 1);
[Gm, Pm, ~, Wcp] = margin(L);
bw = bandwidth(T) / (2 * pi);
fprintf('\n[calc_foc_design] Kp %.4f V/A, Ki %.2f V/(A s)\n', Kp, Ki);
rows = [report_row('current loop Kp (V/A)', Kp, R.foc.kp_q, 1e-9)
        report_row('current loop Ki (V/(A s))', Ki, R.foc.ki_q, 1e-9)
        report_row('crossover (Hz)', Wcp / (2 * pi), R.foc.crossover_hz, 0.01)
        report_row('phase margin (deg)', Pm, R.foc.phase_margin_deg, 0.01)
        report_row('gain margin (dB)', 20 * log10(Gm), R.foc.gain_margin_db, 0.02)
        report_row('closed-loop -3 dB bandwidth (Hz)', bw, R.foc.bw_hz, 0.02)];
% MATLAB's own tuner on the same plant and delay, for reference (not compared)
try
    Cp = pidtune(plant * tf(num, den), 'PI', wc);
    fprintf('  pidtune at the same crossover: Kp %.4f, Ki %.2f (reference only)\n', Cp.Kp, Cp.Ki);
catch err
    fprintf('  pidtune skipped: %s\n', err.message);
end
end
