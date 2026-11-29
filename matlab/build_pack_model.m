function rows = build_pack_model(P, outdir)
%BUILD_PACK_MODEL  Build ev_pack_2rc.slx from basic Simulink blocks: the chosen pack as n_s x n_p
%   identical 2-RC cells (OCV lookup, R0, two RC branches as integrators, SOC by coulomb count),
%   drive it with the pack current of one WLTC run from Python, and compare the voltage.
mdl = 'ev_pack_2rc';
if bdIsLoaded(mdl), close_system(mdl, 0); end
new_system(mdl);
pk = P.pack; c = P.cell;
R1 = c.r1(1); C1 = c.tau1(1) / c.r1(1); R2 = c.r2(1); C2 = c.tau2(1) / c.r2(1); R0 = c.r0(1);
if any(abs(diff(c.r0)) > 0) || any(abs(diff(c.tau2)) > 0)
    warning('LFP table is not flat; this model uses the first table entry only.');
end
here = fileparts(mfilename('fullpath'));
d = read_csv_num(fullfile(here, 'data', 'wltc_pack_trace.csv'));
assignin('base', 'I_pack_ts', [d(:, 1), d(:, 2)]);
soc0 = d(1, 4);

add_blk(mdl, 'simulink/Sources/From Workspace', 'I_pack', [30 100], 'VariableName', 'I_pack_ts', ...
        'Interpolate', 'off', 'OutputAfterFinalValue', 'Holding final value');
add_blk(mdl, 'simulink/Math Operations/Gain', 'per_cell', [160 100], 'Gain', num2str(1 / pk.n_p, 17));
% SOC
add_blk(mdl, 'simulink/Math Operations/Gain', 'k_soc', [300 20], 'Gain', num2str(-1 / (3600 * pk.q_cell_ah), 17));
add_blk(mdl, 'simulink/Continuous/Integrator', 'SOC', [430 20], 'InitialCondition', num2str(soc0, 17));
add_blk(mdl, 'simulink/Lookup Tables/1-D Lookup Table', 'OCV', [560 20], ...
        'BreakpointsForDimension1', mat2str(c.ocv_soc(:)', 17), 'Table', mat2str(c.ocv_v(:)', 17), ...
        'ExtrapMethod', 'Clip');
% RC branch k: dv/dt = i/C - v/(R C)
add_blk(mdl, 'simulink/Math Operations/Gain', 'inv_C1', [300 120], 'Gain', num2str(1 / C1, 17));
add_blk(mdl, 'simulink/Math Operations/Sum', 'sum1', [430 120], 'Inputs', '+-');
add_blk(mdl, 'simulink/Continuous/Integrator', 'v1', [560 120]);
add_blk(mdl, 'simulink/Math Operations/Gain', 'inv_tau1', [560 180], 'Gain', num2str(1 / (R1 * C1), 17));
add_blk(mdl, 'simulink/Math Operations/Gain', 'inv_C2', [300 240], 'Gain', num2str(1 / C2, 17));
add_blk(mdl, 'simulink/Math Operations/Sum', 'sum2', [430 240], 'Inputs', '+-');
add_blk(mdl, 'simulink/Continuous/Integrator', 'v2', [560 240]);
add_blk(mdl, 'simulink/Math Operations/Gain', 'inv_tau2', [560 300], 'Gain', num2str(1 / (R2 * C2), 17));
add_blk(mdl, 'simulink/Math Operations/Gain', 'R0', [300 360], 'Gain', num2str(R0, 17));
% terminal voltage
add_blk(mdl, 'simulink/Math Operations/Sum', 'v_cell', [720 150], 'Inputs', '+---');
add_blk(mdl, 'simulink/Math Operations/Gain', 'n_s', [850 150], 'Gain', num2str(pk.n_s));
add_blk(mdl, 'simulink/Sinks/To Workspace', 'V_out', [980 150], 'VariableName', 'V_sim', 'SaveFormat', 'Timeseries');
add_blk(mdl, 'simulink/Sinks/To Workspace', 'SOC_out', [720 20], 'VariableName', 'SOC_sim', 'SaveFormat', 'Timeseries');

L = @(a, b) add_line(mdl, a, b, 'autorouting', 'on');
L('I_pack/1', 'per_cell/1');
L('per_cell/1', 'k_soc/1'); L('k_soc/1', 'SOC/1'); L('SOC/1', 'OCV/1'); L('SOC/1', 'SOC_out/1');
L('per_cell/1', 'inv_C1/1'); L('inv_C1/1', 'sum1/1'); L('sum1/1', 'v1/1'); L('v1/1', 'inv_tau1/1');
L('inv_tau1/1', 'sum1/2');
L('per_cell/1', 'inv_C2/1'); L('inv_C2/1', 'sum2/1'); L('sum2/1', 'v2/1'); L('v2/1', 'inv_tau2/1');
L('inv_tau2/1', 'sum2/2');
L('per_cell/1', 'R0/1');
L('OCV/1', 'v_cell/1'); L('v1/1', 'v_cell/2'); L('v2/1', 'v_cell/3'); L('R0/1', 'v_cell/4');
L('v_cell/1', 'n_s/1'); L('n_s/1', 'V_out/1');

set_param(mdl, 'Solver', 'ode4', 'FixedStep', '0.1', 'StopTime', num2str(d(end, 1)));
save_system(mdl, fullfile(outdir, [mdl '.slx']));
out = sim(mdl);
rows = compare_pack(out, d, 'Simulink 2-RC pack');
close_system(mdl, 0);
end
