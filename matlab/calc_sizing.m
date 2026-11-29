function rows = calc_sizing(P, R)
%CALC_SIZING  Pack energy, voltage window, mass and cost of the chosen LFP pack
%   (76s1p EVE LF105 in the Python run) from the cell datasheet numbers.
pk = P.pack;
n = pk.n_s * pk.n_p;
e_nom = n * pk.q_cell_ah * pk.v_nom_cell / 1000;           % kWh
e_use = e_nom * (pk.soc_hi - pk.soc_lo);
v_nom = pk.n_s * pk.v_nom_cell;
v_min = pk.n_s * pk.v_min_cell;
v_max = pk.n_s * pk.v_max_cell;
mass = n * pk.mass_cell / pk.cell_to_pack_mass;
cost = e_nom * pk.price_usd_kwh * pk.cost_markup;
fprintf('\n[calc_sizing] %ds%dp, %d cells\n', pk.n_s, pk.n_p, n);
rows = [report_row('pack energy nominal (kWh)', e_nom, R.pack.e_nom_kwh, 1e-9)
        report_row('pack energy usable (kWh)', e_use, R.pack.e_usable_kwh, 1e-9)
        report_row('pack voltage nominal (V)', v_nom, R.pack.v_nom, 1e-9)
        report_row('pack voltage min (V)', v_min, R.pack.v_min, 1e-9)
        report_row('pack voltage max (V)', v_max, R.pack.v_max, 1e-9)
        report_row('pack mass (kg)', mass, R.pack.pack_mass_kg, 1e-9)
        report_row('pack cost (USD)', cost, R.pack.cost_usd, 1e-9)];
end
