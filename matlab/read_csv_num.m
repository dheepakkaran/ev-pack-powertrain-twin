function d = read_csv_num(f)
%READ_CSV_NUM  Numeric CSV with one header line (readmatrix in MATLAB, dlmread in Octave).
if exist('readmatrix', 'file') || exist('readmatrix', 'builtin')
    d = readmatrix(f, 'NumHeaderLines', 1);
else
    d = dlmread(f, ',', 1, 0);
end
end
