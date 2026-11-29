function [rows, out] = calc_range(P, R)
%CALC_RANGE  Backward-facing 1 Hz drive-cycle range test, a line-by-line MATLAB copy of
%   evtwin.vehicle.run_cycle / range_test: road load -> motor torque through the gear ->
%   motor+inverter loss map (interpn on the exported grid) -> 2-RC pack with thermal node.
names = {'MIDC', 'WLTC'};
rows = [];
fprintf('\n[calc_range]\n');
for j = 1:2
    cy = P.cycles.(names{j});
    r = range_test(P, cy.v(:), P.pack.soc_hi, P.pack.soc_lo, 30.0);
    out.(names{j}) = r;
    py = R.range.(names{j});
    rows = [rows; report_row([names{j} ' range (km)'], r.range_km, py.range_km, 0.005)]; %#ok<AGROW>
    rows = [rows; report_row([names{j} ' Wh/km'], r.wh_per_km, py.wh_per_km, 0.005)]; %#ok<AGROW>
    rows = [rows; report_row([names{j} ' pack T max (degC)'], r.pack_temp_max, py.pack_temp_max, 0.01)]; %#ok<AGROW>
end
end

% ------------------------------------------------------------------------------------------
function r = range_test(P, v, soc_start, soc_end, t_amb)
st = struct('soc', soc_start, 'v1', 0, 'v2', 0, 'temp', t_amb, 't_amb', t_amb);
dist = 0; wh = 0; ncyc = 0; tmax = t_amb; miss = 0;
v_min = P.pack.n_s * P.pack.v_min_cell;
while ncyc < 60
    snap = st;
    [st, rec, m] = run_cycle(P, v, st);
    miss = miss + m;
    k = find(rec.soc <= soc_end | rec.vb <= v_min, 1);
    if ~isempty(k)
        dist = dist + trapz(v(1:k)) / 1000;
        wh = wh + sum(rec.p(1:k-1)) / 3600;
        tmax = max(tmax, max(rec.temp(1:k)));
        st = snap; %#ok<NASGU>
        break
    end
    dist = dist + trapz(v) / 1000;
    wh = wh + sum(rec.p) / 3600;
    tmax = max(tmax, max(rec.temp));
    ncyc = ncyc + 1;
end
r = struct('range_km', dist, 'wh_per_km', wh / dist, 'battery_wh', wh, 'cycles_full', ncyc, ...
           'trace_miss_s', miss, 'pack_temp_max', tmax);
end

function [st, rec, miss] = run_cycle(P, v, st)
V = P.vehicle; pk = P.pack; M = P.motor;
G = 9.81; eta = V.driveline_eff;
v_min_regen = V.regen_min_speed / 3.6;
a_regen_max = V.regen_decel_max * G;
n = numel(v);
a = [diff(v); 0];
rec.p = zeros(n, 1); rec.vb = zeros(n, 1); rec.soc = zeros(n, 1); rec.temp = zeros(n, 1);
miss = 0;
for k = 1:n
    v0 = v(k);
    if k < n, v1 = v(k + 1); else, v1 = v0; end
    vm = 0.5 * (v0 + v1);
    if vm < V.v_shift, gr = V.gear_low; else, gr = V.gear_high; end
    m_eff = V.mass + (M.j_rotor * gr^2 + 4 * V.wheel_inertia_each) / V.r_wheel^2;
    roll = 0;
    if vm > 0.01, roll = V.mass * G * V.crr; end
    f = m_eff * a(k) + roll + 0.5 * V.rho_air * V.cd * V.area * vm^2;
    w_m = vm / V.r_wheel * gr;
    [e, rr] = pack_emf(P, st);
    vdc = e;                               % terminal_v(0)
    t_env = drive_tmax(P, w_m, vdc);
    if f >= 0
        t_m = f * V.r_wheel / (gr * eta);
        if t_m > t_env, miss = miss + 1; t_m = t_env; end
    else
        t_req = f * V.r_wheel * eta / gr;
        t_cap = -m_eff * a_regen_max * V.r_wheel * eta / gr;
        if vm > v_min_regen, t_m = max([t_req, t_cap, -t_env]); else, t_m = 0; end
        i_lim = pk.i_chg_max * min(max((1 - st.soc) / 0.05, 0), 1);
        if st.temp >= 55 || st.temp <= 0, i_lim = 0; end
        p_lim = -i_lim * vdc;
        loss = drive_loss(P, t_m, w_m, vdc);
        if t_m * w_m + loss < p_lim
            t_m = min(0, (p_lim - loss) / max(w_m, 1e-6));
        end
    end
    if w_m > 0 || t_m ~= 0, loss = drive_loss(P, t_m, w_m, vdc); else, loss = 0; end
    p_b = t_m * w_m + loss + V.aux_power;
    disc = e^2 - 4 * rr * p_b;
    if disc < 0, i_b = e / (2 * rr); else, i_b = (e - sqrt(disc)) / (2 * rr); end
    if i_b > pk.i_pulse, i_b = pk.i_pulse; miss = miss + 1; end
    rec.vb(k) = e - rr * i_b;
    rec.p(k) = rec.vb(k) * i_b;
    rec.soc(k) = st.soc;
    rec.temp(k) = st.temp;
    st = pack_step(P, st, i_b, 1.0);
end
end

function t = drive_tmax(P, w, vdc)
% bilinear on the uniform (Vdc, w) grid with clamping - same as DriveMap.t_max
D = P.drive;
[iv, fv] = frac_u(vdc, D.vdc_grid); [iw, fw] = frac_u(abs(w), D.w_grid);
E = D.t_env;
t = (1 - fv) * ((1 - fw) * E(iv, iw) + fw * E(iv, iw + 1)) + fv * ((1 - fw) * E(iv + 1, iw) + fw * E(iv + 1, iw + 1));
end

function L = drive_loss(P, t, w, vdc)
% trilinear on the uniform (Vdc, w, T) grid with clamping - same as DriveMap.loss
D = P.drive;
[iv, fv] = frac_u(vdc, D.vdc_grid); [iw, fw] = frac_u(abs(w), D.w_grid); [it, ft] = frac_u(t, D.t_grid);
C = D.p_loss(iv:iv + 1, iw:iw + 1, it:it + 1);
wv = [1 - fv, fv]; ww = [1 - fw, fw]; wt = [1 - ft, ft];
L = 0;
for a = 1:2, for b = 1:2, for c = 1:2
    L = L + wv(a) * ww(b) * wt(c) * C(a, b, c);
end, end, end
end

function [i, f] = frac_u(x, g)
u = (min(max(x, g(1)), g(end)) - g(1)) / (g(2) - g(1));
i = min(floor(u), numel(g) - 2);
f = u - i;
i = i + 1;   % MATLAB index
end
