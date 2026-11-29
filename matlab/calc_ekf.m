function rows = calc_ekf(R)
%CALC_EKF  3-state EKF (SOC, v1, v2) on the LG HG2 2-RC model vs coulomb counting, on the exact
%   corrupted UDDS samples the Python study used (seed 1, 1 % C current bias, start 20 % low).
%   Tables are resampled to 401 points like the Python filter, so results should match closely.
here = fileparts(mfilename('fullpath'));
c = jsondecode(fileread(fullfile(here, 'data', 'hg2_cell.json')));
d = read_csv_num(fullfile(here, 'data', 'ekf_udds_input.csv'));
t = d(:, 1); im = d(:, 2); vm = d(:, 3); truth = d(:, 4);
q = c.q_ah; soc0 = 0.8;
rv = (R.ekf_udds_low_start.r_v_mv / 1e3)^2;
g = linspace(c.par_soc(1), c.par_soc(end), 401)';
T.r0 = interp1(c.par_soc, c.r0, g); T.r1 = interp1(c.par_soc, c.r1, g);
T.tau1 = interp1(c.par_soc, c.tau1, g); T.r2 = interp1(c.par_soc, c.r2, g);
T.tau2 = interp1(c.par_soc, c.tau2, g);
go = linspace(0, 1, 401)';
ocv = @(s) interp1(c.ocv_soc, c.ocv_v, min(max(s, 0), 1));
h = 0.01; sc = min(max(go, h), 1 - h);
ocv_t = ocv(go); slope_t = (ocv(sc + h) - ocv(sc - h)) / (2 * h);
lk = @(tab, x) lin_u(g, tab, x);
lo = @(tab, x) lin_u(go, tab, x);
x = [soc0; 0; 0];
Pm = diag([0.01, 1e-4, 1e-4]);
n = numel(t); soc = zeros(n, 1);
for k = 1:n
    if k > 1
        dtk = t(k) - t(k - 1); s = x(1);
        a1 = exp(-dtk / lk(T.tau1, s)); a2 = exp(-dtk / lk(T.tau2, s));
        ik = im(k - 1);
        x = [x(1) - ik * dtk / (3600 * q); a1 * x(2) + lk(T.r1, s) * (1 - a1) * ik; ...
             a2 * x(3) + lk(T.r2, s) * (1 - a2) * ik];
        F = diag([1, a1, a2]);
        hq = max(dtk, 1e-3);
        Pm = F * Pm * F' + diag([1e-9, 1e-7, 1e-7]) * hq;
    end
    y = lo(ocv_t, x(1)) - x(2) - x(3) - lk(T.r0, x(1)) * im(k);
    H = [lo(slope_t, x(1)), -1, -1];
    S = H * Pm * H' + rv;
    K = Pm * H' / S;
    x = x + K * (vm(k) - y);
    x(1) = min(max(x(1), -0.05), 1.05);
    Pm = Pm - K * S * K';
    soc(k) = x(1);
end
dts = diff([t(1); t]);
ah = [0; cumsum(im(1:end - 1) .* dts(2:end))] / 3600;
cc = soc0 - ah / q;
fprintf('\n[calc_ekf] %d samples\n', n);
rows = [report_row('EKF SOC RMSE, UDDS low start (%)', sqrt(mean((soc - truth).^2)) * 100, ...
                   R.ekf_udds_low_start.ekf_rmse_pct, 0.02)
        report_row('CC SOC RMSE, UDDS low start (%)', sqrt(mean((cc - truth).^2)) * 100, ...
                   R.ekf_udds_low_start.cc_rmse_pct, 1e-4)];
end
