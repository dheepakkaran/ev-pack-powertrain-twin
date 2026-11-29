function rows = compare_pack(out, d, label)
%COMPARE_PACK  Pack voltage/SOC from a Simulink run vs the Python trace at the 1 s samples.
V = out.V_sim; S = out.SOC_sim;
tv = V.Time; vv = squeeze(V.Data);
[ok, idx] = ismembertol(d(:, 1), tv, 1e-6);
vm = vv(idx(ok)); vp = d(ok, 3);
sm = squeeze(S.Data); sm = sm(idx(ok)); sp = d(ok, 4);
rmse_v = sqrt(mean((vm - vp).^2));
fprintf('\n[%s] %d samples matched, voltage RMSE vs Python %.4f V, max %.4f V\n', label, nnz(ok), ...
        rmse_v, max(abs(vm - vp)));
rows = [report_row([label ' end SOC'], sm(end), sp(end), 1e-3)
        report_row([label ' min voltage (V)'], min(vm), min(vp), 2e-3)
        report_row([label ' voltage RMSE vs Python (V)'], rmse_v, 0, inf)];
end
