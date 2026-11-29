function row = report_row(name, matlab_value, python_value, tol_rel)
%REPORT_ROW  Print one MATLAB-vs-Python comparison line and return it as a struct.
if nargin < 4, tol_rel = 0.01; end
den = max(abs(python_value), eps);
rel = abs(matlab_value - python_value) / den;
ok = rel <= tol_rel;
flag = 'OK  ';
if ~ok, flag = 'DIFF'; end
fprintf('  %s %-46s MATLAB %12.5g   Python %12.5g   rel %.2e\n', flag, name, matlab_value, python_value, rel);
row = struct('name', name, 'matlab', matlab_value, 'python', python_value, 'rel_err', rel, ...
             'tol_rel', tol_rel, 'ok', ok);
end
