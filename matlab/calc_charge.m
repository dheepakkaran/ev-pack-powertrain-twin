function rows = calc_charge(P, R)
%CALC_CHARGE  DC CC-CV charge 20 -> 80 % at 25 degC on the 30 kW charger, a copy of
%   evtwin.charging.cc_cv (5 s steps, thermal derating, CV at n_s * V_max).
pk = P.pack; ch = P.charging;
p_max = ch.dc_charger_kw * 1e3; i_max = 500;
st = struct('soc', 0.2, 'v1', 0, 'v2', 0, 'temp', 25.0, 't_amb', 25.0);
v_cv = pk.n_s * pk.v_max_cell;
i_cut = pk.q_cell_ah * pk.n_p / 20;
dt = 5; t = 0; cv = false;
while st.soc < 0.8 && t < 30 * 3600
    t0 = min(ch.derate_start, pk.t_chg_max - 5);
    if st.temp <= pk.t_chg_min, der = 0; else, der = min(max((pk.t_chg_max - st.temp) / (pk.t_chg_max - t0), 0), 1); end
    i_cell = pk.i_chg_max * der;
    [e, r] = pack_emf(P, st);
    i_p = (-e + sqrt(e^2 + 4 * r * p_max)) / (2 * r);
    i_cmd = min([i_p, i_max, i_cell]);
    if e + r * i_cmd >= v_cv
        i_cmd = max((v_cv - e) / r, 0);
        cv = true;
    end
    if cv && i_cmd < i_cut, break; end
    st = pack_step(P, st, -i_cmd, dt);
    t = t + dt;
end
fprintf('\n[calc_charge]\n');
rows = report_row('DC 30 kW 20->80 % time (min)', t / 60, R.charge_20_80_min, 0.01);
end
