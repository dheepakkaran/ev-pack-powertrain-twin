function rows = build_pack_simscape(P, outdir)
%BUILD_PACK_SIMSCAPE  Build ev_pack_simscape.slx: one cell as a Simscape Foundation electrical
%   network (controlled OCV source + R0 + two parallel RC pairs) carrying the per-cell current of
%   the Python WLTC run through a controlled current source; SOC (coulomb count) and the OCV
%   lookup stay in Simulink. Pack voltage = n_s x cell voltage. Needs Simscape only.
%   Not run on the Linux build machine: if a block port order differs in your release the
%   error names the block (see README).
mdl = 'ev_pack_simscape';
if bdIsLoaded(mdl), close_system(mdl, 0); end
new_system(mdl);
load_system('fl_lib'); load_system('nesl_utility');
pk = P.pack; c = P.cell;
here = fileparts(mfilename('fullpath'));
d = read_csv_num(fullfile(here, 'data', 'wltc_pack_trace.csv'));
assignin('base', 'I_pack_ts', [d(:, 1), d(:, 2)]);
E = 'fl_lib/Electrical/Electrical Elements/';
S = 'fl_lib/Electrical/Electrical Sources/';
add_blk(mdl, 'simulink/Sources/From Workspace', 'I_pack', [20 300], 'VariableName', 'I_pack_ts', ...
        'Interpolate', 'off', 'OutputAfterFinalValue', 'Holding final value');
add_blk(mdl, 'simulink/Math Operations/Gain', 'per_cell', [140 300], 'Gain', num2str(1 / pk.n_p, 17));
add_blk(mdl, 'simulink/Math Operations/Gain', 'k_soc', [260 200], 'Gain', num2str(-1 / (3600 * pk.q_cell_ah), 17));
add_blk(mdl, 'simulink/Continuous/Integrator', 'SOC', [380 200], 'InitialCondition', num2str(d(1, 4), 17));
add_blk(mdl, 'simulink/Lookup Tables/1-D Lookup Table', 'OCV', [500 200], ...
        'BreakpointsForDimension1', mat2str(c.ocv_soc(:)', 17), 'Table', mat2str(c.ocv_v(:)', 17), ...
        'ExtrapMethod', 'Clip');
add_blk(mdl, 'nesl_utility/Simulink-PS Converter', 'S2PS_ocv', [620 200]);
add_blk(mdl, 'nesl_utility/Simulink-PS Converter', 'S2PS_i', [260 300]);
add_blk(mdl, [S 'Controlled Voltage Source'], 'OCV_src', [740 200]);
add_blk(mdl, [S 'Controlled Current Source'], 'I_src', [380 380]);
add_blk(mdl, [E 'Resistor'], 'R0', [860 120], 'R', num2str(c.r0(1), 17));
add_blk(mdl, [E 'Resistor'], 'R1', [980 60], 'R', num2str(c.r1(1), 17));
add_blk(mdl, [E 'Capacitor'], 'C1', [980 160], 'c', num2str(c.tau1(1) / c.r1(1), 17));
add_blk(mdl, [E 'Resistor'], 'R2', [1100 60], 'R', num2str(c.r2(1), 17));
add_blk(mdl, [E 'Capacitor'], 'C2', [1100 160], 'c', num2str(c.tau2(1) / c.r2(1), 17));
add_blk(mdl, [E 'Electrical Reference'], 'GND', [740 420]);
add_blk(mdl, 'fl_lib/Electrical/Electrical Sensors/Voltage Sensor', 'Vsens', [1220 300]);
add_blk(mdl, 'nesl_utility/PS-Simulink Converter', 'PS2S_v', [1340 300]);
add_blk(mdl, 'nesl_utility/Solver Configuration', 'Solver', [860 420]);
add_blk(mdl, 'simulink/Math Operations/Gain', 'n_s', [1460 300], 'Gain', num2str(pk.n_s));
add_blk(mdl, 'simulink/Sinks/To Workspace', 'V_out', [1580 300], 'VariableName', 'V_sim', 'SaveFormat', 'Timeseries', ...
        'SampleTime', num2str(d(2, 1) - d(1, 1), 17));  % log on the Python 1 s grid (variable-step solver)
add_blk(mdl, 'simulink/Sinks/To Workspace', 'SOC_out', [620 120], 'VariableName', 'SOC_sim', 'SaveFormat', 'Timeseries', ...
        'SampleTime', num2str(d(2, 1) - d(1, 1), 17));  % log on the Python 1 s grid (variable-step solver)
L = @(a, b) add_line(mdl, a, b, 'autorouting', 'on');
% Simulink side
L('I_pack/1', 'per_cell/1'); L('per_cell/1', 'k_soc/1'); L('k_soc/1', 'SOC/1'); L('SOC/1', 'OCV/1');
L('SOC/1', 'SOC_out/1'); L('OCV/1', 'S2PS_ocv/1'); L('per_cell/1', 'S2PS_i/1');
L('PS2S_v/1', 'n_s/1'); L('n_s/1', 'V_out/1');
% physical side. Two-terminal elements: ps_ports = [LConn1 (+), RConn1 (-)].
pR0 = ps_ports([mdl '/R0']); pR1 = ps_ports([mdl '/R1']); pC1 = ps_ports([mdl '/C1']);
pR2 = ps_ports([mdl '/R2']); pC2 = ps_ports([mdl '/C2']); pG = ps_ports([mdl '/GND']);
pV = ps_ports([mdl '/OCV_src']); pI = ps_ports([mdl '/I_src']); pS = ps_ports([mdl '/Vsens']);
s2v = get_param([mdl '/S2PS_ocv'], 'PortHandles'); s2i = get_param([mdl '/S2PS_i'], 'PortHandles');
ps2 = get_param([mdl '/PS2S_v'], 'PortHandles'); sol = ps_ports([mdl '/Solver']);
% physical-signal inputs of the controlled sources: try each port until the domain matches
kv = connect_try(mdl, s2v.RConn(1), [mdl '/OCV_src'], 1:numel(pV));
ki = connect_try(mdl, s2i.RConn(1), [mdl '/I_src'], 1:numel(pI));
ev = setdiff(1:numel(pV), kv); ei = setdiff(1:numel(pI), ki);   % electrical [+ -] in port order
% network: GND - OCV(-) ; OCV(+) - R0 - (R1||C1) - (R2||C2) - node T ; T - Isrc - GND
% the current source pulls the discharge current out of node T (sign checked after the run)
L(pV(ev(2)), pG(1));
L(pV(ev(1)), pR0(1));
L(pR0(2), pR1(1)); L(pR0(2), pC1(1));
L(pR1(2), pC1(2)); L(pR1(2), pR2(1)); L(pR1(2), pC2(1));
L(pR2(2), pC2(2));
L(pR2(2), pI(ei(1))); L(pI(ei(2)), pG(1));
% voltage sensor across node T and ground
ks = connect_try(mdl, ps2.LConn(1), [mdl '/Vsens'], 1:numel(pS));
es = setdiff(1:numel(pS), ks);
L(pS(es(1)), pR2(2)); L(pS(es(2)), pG(1));
L(sol(1), pG(1));
set_param(mdl, 'Solver', 'ode23t', 'MaxStep', '0.1', 'StopTime', num2str(d(end, 1)));
save_system(mdl, fullfile(outdir, [mdl '.slx']));
out = sim(mdl);
v = squeeze(out.V_sim.Data);
if mean(v) < 0  % sensor polarity came out reversed in this release
    out.V_sim = timeseries(-v, out.V_sim.Time);
end
if mean(abs(v)) > 0 && abs(mean(abs(v)) - mean(d(:, 3))) > 0.1 * mean(d(:, 3))
    warning(['Simscape pack voltage is far from Python; the current source direction may be ' ...
             'reversed in this release. Swap I_src ports in build_pack_simscape.m.']);
end
rows = compare_pack(out, d, 'Simscape 2-RC pack');
close_system(mdl, 0);
end
