function set_mfunc(blk, code)
%SET_MFUNC  Put MATLAB code into a MATLAB Function block (Stateflow API).
rt = sfroot;
ch = rt.find('-isa', 'Stateflow.EMChart', 'Path', blk);
ch.Script = code;
end
