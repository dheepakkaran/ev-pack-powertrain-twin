function rows = build_foc_model(P, R, outdir)
%BUILD_FOC_MODEL  Build ev_foc_drive.slx: discrete FOC controller (10 kHz, Clarke/Park,
%   complex-vector PI, SVPWM) -> one-period computation delay -> averaged inverter -> continuous
%   dq PMSM (EMRAX 188), rotor speed held constant. Runs the 0 -> 80 A q-axis step at 0 and
%   5500 rpm and compares rise time / overshoot with the Python FOCSim.
mdl = 'ev_foc_drive';
if bdIsLoaded(mdl), close_system(mdl, 0); end
new_system(mdl);
M = P.motor; Ts = 1 / P.control.f_ctrl;
vdc = P.pack.n_s * P.pack.v_nom_cell;
[cc, pc, ic] = foc_code(P, vdc);
MF = 'simulink/User-Defined Functions/MATLAB Function';
add_blk(mdl, 'simulink/Sources/Step', 'iq_ref', [20 20], 'Time', '0.002', 'Before', '0', 'After', '80');
add_blk(mdl, 'simulink/Sources/Constant', 'id_ref', [20 80], 'Value', '0');
add_blk(mdl, 'simulink/Sources/Constant', 'w_mech', [20 400], 'Value', 'w0');
for k = 1:5
    add_blk(mdl, 'simulink/Discrete/Zero-Order Hold', sprintf('zoh%d', k), [160 120 + 50 * (k - 1)], ...
            'SampleTime', num2str(Ts, 17));
end
add_blk(mdl, 'simulink/Discrete/Zero-Order Hold', 'zoh_ref', [160 20], 'SampleTime', num2str(Ts, 17));
add_blk(mdl, 'simulink/Discrete/Zero-Order Hold', 'zoh_idref', [160 70], 'SampleTime', num2str(Ts, 17));
add_blk(mdl, MF, 'Ctrl', [320 100]);
set_mfunc([mdl '/Ctrl'], cc);
for k = 1:3
    add_blk(mdl, 'simulink/Discrete/Unit Delay', sprintf('delay%d', k), [480 80 + 60 * (k - 1)], ...
            'SampleTime', num2str(Ts, 17), 'InitialCondition', sprintf('d0(%d)', k));
end
add_blk(mdl, MF, 'Inverter', [620 120]);
set_mfunc([mdl '/Inverter'], ic);
add_blk(mdl, MF, 'PMSM', [780 120]);
set_mfunc([mdl '/PMSM'], pc);
add_blk(mdl, 'simulink/Continuous/Integrator', 'id', [940 80]);
add_blk(mdl, 'simulink/Continuous/Integrator', 'iq', [940 160]);
add_blk(mdl, 'simulink/Math Operations/Gain', 'pole_pairs', [160 400], 'Gain', num2str(M.pole_pairs));
add_blk(mdl, 'simulink/Continuous/Integrator', 'theta', [320 400]);
add_blk(mdl, 'simulink/Sinks/To Workspace', 'iq_log', [1080 160], 'VariableName', 'iq_sim', 'SaveFormat', 'Timeseries');
add_blk(mdl, 'simulink/Sinks/To Workspace', 'id_log', [1080 80], 'VariableName', 'id_sim', 'SaveFormat', 'Timeseries');
L = @(a, b) add_line(mdl, a, b, 'autorouting', 'on');
L('iq_ref/1', 'zoh_ref/1'); L('zoh_ref/1', 'Ctrl/1');
L('id_ref/1', 'zoh_idref/1'); L('zoh_idref/1', 'Ctrl/2');
L('PMSM/3', 'zoh1/1'); L('PMSM/4', 'zoh2/1'); L('PMSM/5', 'zoh3/1');
L('theta/1', 'zoh4/1'); L('w_mech/1', 'zoh5/1');
for k = 1:5, L(sprintf('zoh%d/1', k), sprintf('Ctrl/%d', k + 2)); end
for k = 1:3, L(sprintf('Ctrl/%d', k), sprintf('delay%d/1', k)); L(sprintf('delay%d/1', k), sprintf('Inverter/%d', k)); end
for k = 1:3, L(sprintf('Inverter/%d', k), sprintf('PMSM/%d', k)); end
L('PMSM/1', 'id/1'); L('PMSM/2', 'iq/1');
L('id/1', 'PMSM/4'); L('iq/1', 'PMSM/5'); L('theta/1', 'PMSM/6'); L('w_mech/1', 'PMSM/7');
L('w_mech/1', 'pole_pairs/1'); L('pole_pairs/1', 'theta/1');
L('iq/1', 'iq_log/1'); L('id/1', 'id_log/1');
add_blk(mdl, 'simulink/Sinks/Terminator', 'te_end', [940 260]); L('PMSM/6', 'te_end/1');
add_blk(mdl, 'simulink/Sinks/Terminator', 'idm_end', [480 300]); L('Ctrl/4', 'idm_end/1');
add_blk(mdl, 'simulink/Sinks/Terminator', 'iqm_end', [480 350]); L('Ctrl/5', 'iqm_end/1');
set_param(mdl, 'Solver', 'ode4', 'FixedStep', num2str(Ts / 20, 17), 'StopTime', '0.012');
save_system(mdl, fullfile(outdir, [mdl '.slx']));
rows = [];
fprintf('\n[build_foc_model] Vdc %.1f V\n', vdc);
for rpm = [0, 5500]
    w0 = rpm * 2 * pi / 60;
    we = M.pole_pairs * w0;
    % start from the unloaded spinning steady state: v = (0, we*psi) at the first period mid-point
    tc = 0.5 * we * Ts; va = -we * M.flux_pm * sin(tc); vb = we * M.flux_pm * cos(tc);
    Va = va; Vb = -0.5 * va + sqrt(3) / 2 * vb; Vc = -0.5 * va - sqrt(3) / 2 * vb;
    v0 = -0.5 * (max([Va Vb Vc]) + min([Va Vb Vc]));
    d0 = 0.5 + ([Va Vb Vc] + v0) / vdc;
    assignin('base', 'w0', w0); assignin('base', 'd0', d0);
    out = sim(mdl);
    t = out.iq_sim.Time; iq = squeeze(out.iq_sim.Data);
    m = step_metrics_m(t, iq, 0.002, 0, 80);
    if rpm == 0, py = R.foc.step0; else, py = R.foc.step5500; end
    rows = [rows; report_row(sprintf('iq step rise 10-90 %% at %d rpm (ms)', rpm), m.rise * 1e3, ...
                             py.rise_10_90_s * 1e3, 0.1)]; %#ok<AGROW>
    rows = [rows; report_row(sprintf('iq step overshoot at %d rpm (%%)', rpm), m.overshoot, ...
                             py.overshoot_pct, 0.5)]; %#ok<AGROW>
end
close_system(mdl, 0);
end

function m = step_metrics_m(t, y, t0, y0, y1)
k = t >= t0 - 1e-12; tt = t(k) - t0; yy = (y(k) - y0) / (y1 - y0);
m.rise = cross(tt, yy, 0.9) - cross(tt, yy, 0.1);
m.overshoot = max(max(yy) - 1, 0) * 100;
end

function tc = cross(tt, yy, lev)
k = find(yy >= lev, 1);
if isempty(k) || k == 1, tc = tt(1); return; end
tc = tt(k - 1) + (lev - yy(k - 1)) / (yy(k) - yy(k - 1)) * (tt(k) - tt(k - 1));
end
