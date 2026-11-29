function [e, r] = pack_emf(P, st)
%PACK_EMF  Pack OCV minus RC overpotentials, and pack ohmic resistance (Pack.emf / Pack.r0).
c = P.cell; pk = P.pack;
ocv = lin_u(c.ocv_soc, c.ocv_v, st.soc);   % uniform 0..1 grid
e = pk.n_s * ocv - pk.n_s * (st.v1 + st.v2);
r0 = pack_par(P, st.soc);
r = pk.n_s / pk.n_p * r0;
end
