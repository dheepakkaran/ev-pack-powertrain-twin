function [st, heat] = pack_step(P, st, i_pack, dt)
%PACK_STEP  Advance the pack by dt with current i_pack (+ = discharge) - same as Pack.step.
pk = P.pack;
ic = i_pack / pk.n_p;
[r0, r1, t1, r2, t2] = pack_par(P, st.soc);
heat = pk.n_s * pk.n_p * (r0 * ic^2 + ic * (st.v1 + st.v2));
a1 = exp(-dt / t1); a2 = exp(-dt / t2);
st.v1 = a1 * st.v1 + r1 * (1 - a1) * ic;
st.v2 = a2 * st.v2 + r2 * (1 - a2) * ic;
st.soc = st.soc - ic * dt / (3600 * pk.q_cell_ah);
st.temp = st.temp + dt * (heat - pk.g_th * (st.temp - st.t_amb)) / pk.heat_capacity;
end
