function rows = build_foc_simscape(P, R, outdir)
%BUILD_FOC_SIMSCAPE  Best-effort Simscape Electrical version of the FOC drive: the same discrete
%   controller and averaged inverter (Simulink) drive a Simscape Electrical PMSM block through a
%   three-phase controlled voltage source; the rotor is held at speed by an ideal angular velocity
%   source and the phase currents come back through a three-phase current sensor.
%   Needs Simscape Electrical. Never run on the build machine (no MATLAB there): block paths,
%   port order and the PMSM angle convention are release dependent, so every step prints what it
%   did and run_all.m catches a failure without stopping the other checks.
mdl = 'ev_foc_simscape';
if bdIsLoaded(mdl), close_system(mdl, 0); end
new_system(mdl);
load_system('ee_lib'); load_system('fl_lib'); load_system('nesl_utility');
M = P.motor; Ts = 1 / P.control.f_ctrl; vdc = P.pack.n_s * P.pack.v_nom_cell;
[cc, ~, ic] = foc_code(P, vdc);
MF = 'simulink/User-Defined Functions/MATLAB Function';
pmsm = find_lib({'ee_lib/Electromechanical/Permanent Magnet/PMSM', 'ee_lib/Machines/Permanent Magnet/PMSM'});
vsrc = find_lib({'ee_lib/Sources/Controlled Voltage Source (Three-Phase)'});
isen = find_lib({'ee_lib/Sensors & Transducers/Current Sensor (Three-Phase)', ...
                 'ee_lib/Sensors/Current Sensor (Three-Phase)'});
wsrc = find_lib({'fl_lib/Mechanical/Mechanical Sources/Ideal Angular Velocity Source'});
mref = find_lib({'fl_lib/Mechanical/Rotational Elements/Mechanical Rotational Reference'});
gnd = 'fl_lib/Electrical/Electrical Elements/Electrical Reference';
add_blk(mdl, 'simulink/Sources/Step', 'iq_ref', [20 20], 'Time', '0.002', 'Before', '0', 'After', '80');
add_blk(mdl, 'simulink/Sources/Constant', 'id_ref', [20 80], 'Value', '0');
add_blk(mdl, 'simulink/Sources/Constant', 'w_mech', [20 420], 'Value', 'w0');
add_blk(mdl, 'simulink/Math Operations/Gain', 'pole_pairs', [140 420], 'Gain', num2str(M.pole_pairs));
add_blk(mdl, 'simulink/Continuous/Integrator', 'theta', [260 420]);
for k = 1:7
    add_blk(mdl, 'simulink/Discrete/Zero-Order Hold', sprintf('zoh%d', k), [160 20 + 55 * (k - 1)], ...
            'SampleTime', num2str(Ts, 17));
end
add_blk(mdl, MF, 'Ctrl', [320 120]); set_mfunc([mdl '/Ctrl'], cc);
for k = 1:3
    add_blk(mdl, 'simulink/Discrete/Unit Delay', sprintf('delay%d', k), [480 80 + 60 * (k - 1)], ...
            'SampleTime', num2str(Ts, 17), 'InitialCondition', sprintf('d0(%d)', k));
end
add_blk(mdl, MF, 'Inverter', [620 120]); set_mfunc([mdl '/Inverter'], ic);
add_blk(mdl, 'simulink/Signal Routing/Mux', 'mux_v', [760 120], 'Inputs', '3');
add_blk(mdl, 'nesl_utility/Simulink-PS Converter', 'S2PS_v', [860 120]);
add_blk(mdl, vsrc, 'V3', [980 120]);
add_blk(mdl, isen, 'I3', [1100 120]);
add_blk(mdl, pmsm, 'PMSM', [1220 120]);
add_blk(mdl, wsrc, 'Wsrc', [1220 300]);
add_blk(mdl, mref, 'Mref', [1340 300]);
add_blk(mdl, gnd, 'GND', [980 260]);
add_blk(mdl, 'nesl_utility/Simulink-PS Converter', 'S2PS_w', [1100 300]);
add_blk(mdl, 'nesl_utility/PS-Simulink Converter', 'PS2S_i', [1100 220]);
add_blk(mdl, 'simulink/Signal Routing/Demux', 'demux_i', [1220 220], 'Outputs', '3');
add_blk(mdl, 'nesl_utility/Solver Configuration', 'Solver', [860 260]);
add_blk(mdl, 'simulink/Sinks/Terminator', 'idm_end', [480 300]);
add_blk(mdl, 'simulink/Sinks/To Workspace', 'iq_log', [480 360], 'VariableName', 'iq_sim', 'SaveFormat', 'Timeseries');
set_by_prompt([mdl '/PMSM'], {'pole pairs', num2str(M.pole_pairs); 'stator d-axis inductance', num2str(M.ld, 17); ...
              'stator q-axis inductance', num2str(M.lq, 17); 'stator resistance', num2str(M.rs_hot, 17); ...
              'flux linkage', num2str(M.flux_pm, 17)});
set_dq_axis([mdl '/PMSM']);   % controller Park angle = a-axis to d-axis
L = @(a, b) add_line(mdl, a, b, 'autorouting', 'on');
L('iq_ref/1', 'zoh1/1'); L('zoh1/1', 'Ctrl/1'); L('id_ref/1', 'zoh2/1'); L('zoh2/1', 'Ctrl/2');
L('demux_i/1', 'zoh3/1'); L('demux_i/2', 'zoh4/1'); L('demux_i/3', 'zoh5/1');
L('theta/1', 'zoh6/1'); L('w_mech/1', 'zoh7/1');
for k = 3:7, L(sprintf('zoh%d/1', k), sprintf('Ctrl/%d', k)); end
for k = 1:3, L(sprintf('Ctrl/%d', k), sprintf('delay%d/1', k)); L(sprintf('delay%d/1', k), sprintf('Inverter/%d', k)); end
for k = 1:3, L(sprintf('Inverter/%d', k), sprintf('mux_v/%d', k)); end
L('mux_v/1', 'S2PS_v/1'); L('Ctrl/4', 'idm_end/1'); L('Ctrl/5', 'iq_log/1');
L('w_mech/1', 'pole_pairs/1'); L('pole_pairs/1', 'theta/1'); L('w_mech/1', 'S2PS_w/1');
L('PS2S_i/1', 'demux_i/1');
% physical network, by trying ports until the domain matches
s2v = get_param([mdl '/S2PS_v'], 'PortHandles'); s2w = get_param([mdl '/S2PS_w'], 'PortHandles');
p2i = get_param([mdl '/PS2S_i'], 'PortHandles');
connect_try(mdl, s2v.RConn(1), [mdl '/V3'], 1:4);
pV = ps_ports([mdl '/V3']); pI = ps_ports([mdl '/I3']); pM = ps_ports([mdl '/PMSM']);
pW = ps_ports([mdl '/Wsrc']); pR = ps_ports([mdl '/Mref']); pG = ps_ports([mdl '/GND']);
sol = ps_ports([mdl '/Solver']);
try_pair(mdl, pV, pI, 'V3-I3');        % three-phase source -> current sensor (composite ~ ports)
try_pair(mdl, pI, pM, 'I3-PMSM');      % current sensor -> PMSM stator
connect_try(mdl, p2i.LConn(1), [mdl '/I3'], 1:numel(pI));
connect_try(mdl, s2w.RConn(1), [mdl '/Wsrc'], 1:numel(pW));
try_pair(mdl, pW, pM, 'Wsrc-PMSM');    % velocity source R -> rotor
try_pair(mdl, pW, pR, 'Wsrc-Mref'); try_pair(mdl, pM, pR, 'PMSM-Mref');  % cases to the mechanical reference
try_pair(mdl, pV, pG, 'V3-GND');       % source neutral to ground (if it has one)
add_line(mdl, sol(1), pG(1), 'autorouting', 'on');
set_param(mdl, 'Solver', 'ode23t', 'MaxStep', num2str(Ts / 20, 17), 'StopTime', '0.012');
save_system(mdl, fullfile(outdir, [mdl '.slx']));
rows = [];
for rpm = [0, 5500]
    w0 = rpm * 2 * pi / 60; we = M.pole_pairs * w0;
    tc = 0.5 * we * Ts; va = -we * M.flux_pm * sin(tc); vb = we * M.flux_pm * cos(tc);
    Va = va; Vb = -0.5 * va + sqrt(3) / 2 * vb; Vc = -0.5 * va - sqrt(3) / 2 * vb;
    v0 = -0.5 * (max([Va Vb Vc]) + min([Va Vb Vc]));
    assignin('base', 'w0', w0); assignin('base', 'd0', 0.5 + ([Va Vb Vc] + v0) / vdc);
    out = sim(mdl);
    t = out.iq_sim.Time; iq = squeeze(out.iq_sim.Data);
    k = t >= 0.006;
    rows = [rows; report_row(sprintf('Simscape PMSM iq settles to 80 A at %d rpm', rpm), mean(iq(k)), 80, 0.03)]; %#ok<AGROW>
end
close_system(mdl, 0);
end

function p = find_lib(cands)
for k = 1:numel(cands)
    try
        get_param(cands{k}, 'Handle');
        p = cands{k};
        return
    catch
    end
end
error('build_foc_simscape:lib', 'none of these library blocks exist: %s', strjoin(cands, ' | '));
end

function try_pair(mdl, a, b, label)
% connect the first compatible free pair of ports between two Simscape blocks
for i = 1:numel(a)
    for j = 1:numel(b)
        if get_param(a(i), 'Line') ~= -1 || get_param(b(j), 'Line') ~= -1, continue; end
        try
            add_line(mdl, a(i), b(j), 'autorouting', 'on');
            fprintf('  [build_foc_simscape] %s: connected port %d to port %d\n', label, i, j);
            return
        catch
        end
    end
end
fprintf('  [build_foc_simscape] %s: no compatible free port pair found (skipped)\n', label);
end

function set_dq_axis(blk)
% Simscape Electrical PMSM defaults to "angle between the a-phase axis and the q-axis"; the
% controller (and the Python model) use the d-axis. Find that dropdown by its options and pick
% the d-axis one; print every angle/axis parameter so the log shows what this release offers.
dp = get_param(blk, 'DialogParameters'); names = fieldnames(dp); done = false;
for j = 1:numel(names)
    q = dp.(names{j});
    if ~isfield(q, 'Enum') || isempty(q.Enum), continue; end
    opts = lower(string(q.Enum));
    if any(contains(opts, 'd-axis')) && any(contains(opts, 'q-axis'))
        pick = q.Enum{find(contains(opts, 'd-axis'), 1)}; was = get_param(blk, names{j});
        set_param(blk, names{j}, pick);
        fprintf('  [set_dq_axis] %s: %s = "%s" (was "%s")\n', blk, names{j}, pick, was);
        done = true;
    end
end
if ~done
    fprintf('  [set_dq_axis] %s: no d/q axis option found; angle/axis parameters:\n', blk);
    for j = 1:numel(names)
        pr = lower(dp.(names{j}).Prompt);
        if contains(pr, 'angle') || contains(pr, 'axis'), fprintf('    %s: %s\n', names{j}, dp.(names{j}).Prompt); end
    end
end
end
