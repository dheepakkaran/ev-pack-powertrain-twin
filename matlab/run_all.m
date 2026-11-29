function run_all()
%RUN_ALL  Re-run the key calculations of ev-pack-powertrain-twin in MATLAB, build the Simulink /
%   Simscape models programmatically, simulate them, and compare every number with the Python
%   twin. Writes out/matlab_results.json, out/matlab_run_log.txt and out/*.slx.
here = fileparts(mfilename('fullpath'));
cd(here);
outdir = fullfile(here, 'out');
if ~exist(outdir, 'dir'), mkdir(outdir); end
logf = fullfile(outdir, 'matlab_run_log.txt');
if exist(logf, 'file'), delete(logf); end
diary(logf);
cleanup = onCleanup(@() diary('off'));
fprintf('ev-pack-powertrain-twin MATLAB check\n%s, MATLAB %s\n', char(datetime('now')), version);
have.simulink = license('test', 'Simulink') && ~isempty(ver('simulink'));
have.simscape = license('test', 'Simscape') && ~isempty(ver('simscape'));
have.sps = license('test', 'Power_System_Blocks') && ~isempty(ver('sps'));
have.control = license('test', 'Control_Toolbox') && ~isempty(ver('control'));
fprintf('toolboxes: Simulink %d, Simscape %d, Simscape Electrical %d, Control %d\n', ...
        have.simulink, have.simscape, have.sps, have.control);
[P, R] = load_inputs();
steps = {
    'calc_sizing',         true,          @() calc_sizing(P, R)
    'calc_range',          true,          @() calc_range(P, R)
    'calc_charge',         true,          @() calc_charge(P, R)
    'calc_ekf',            true,          @() calc_ekf(R)
    'calc_foc_design',     have.control,  @() calc_foc_design(P, R)
    'build_pack_model',    have.simulink, @() build_pack_model(P, outdir)
    'build_pack_simscape', have.simscape, @() build_pack_simscape(P, outdir)
    'build_foc_model',     have.simulink, @() build_foc_model(P, R, outdir)
    'build_foc_simscape',  have.sps,      @() build_foc_simscape(P, R, outdir)
};
res = struct('matlab_version', version, 'date', char(datetime('now')), 'toolboxes', have);
n_ok = 0; n_diff = 0;
for k = 1:size(steps, 1)
    name = steps{k, 1};
    if ~steps{k, 2}
        fprintf('\n[%s] SKIPPED (toolbox not available)\n', name);
        res.steps.(name) = struct('status', 'skipped');
        continue
    end
    try
        t0 = tic;
        rows = steps{k, 3}();
        res.steps.(name) = struct('status', 'ran', 'seconds', toc(t0), 'rows', rows);
        n_ok = n_ok + nnz([rows.ok]); n_diff = n_diff + nnz(~[rows.ok]);
    catch err
        fprintf(2, '\n[%s] FAILED: %s\n', name, err.message);
        for s = err.stack(1:min(3, end))'
            fprintf(2, '    at %s line %d\n', s.name, s.line);
        end
        res.steps.(name) = struct('status', 'failed', 'error', err.message);
    end
end
fprintf('\nSUMMARY: %d comparisons within tolerance, %d outside.\n', n_ok, n_diff);
fid = fopen(fullfile(outdir, 'matlab_results.json'), 'w');
fprintf(fid, '%s', jsonencode(res, 'PrettyPrint', true));
fclose(fid);
fprintf('Wrote %s\n', fullfile(outdir, 'matlab_results.json'));
end
