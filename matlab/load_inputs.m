function [P, R] = load_inputs()
%LOAD_INPUTS  Read the numbers exported from the Python results.
%   P = model inputs (same values the Python twin uses), R = Python results to reproduce.
here = fileparts(mfilename('fullpath'));
P = jsondecode(fileread(fullfile(here, 'data', 'twin_inputs.json')));
R = jsondecode(fileread(fullfile(here, 'data', 'python_results.json')));
end
