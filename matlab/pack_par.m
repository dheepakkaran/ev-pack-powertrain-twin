function [r0, r1, t1, r2, t2] = pack_par(P, soc)
%PACK_PAR  Cell 2-RC parameters at SOC (linear table, clamped) - same as ECMParams.at.
%   The exported tables are on uniform SOC grids, so lin_u is used (fast in a time loop).
c = P.cell;
g = c.par_soc;
r0 = lin_u(g, c.r0, soc); r1 = lin_u(g, c.r1, soc); t1 = lin_u(g, c.tau1, soc);
r2 = lin_u(g, c.r2, soc); t2 = lin_u(g, c.tau2, soc);
end
