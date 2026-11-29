function used = connect_try(mdl, src, dstBlk, candidates)
%CONNECT_TRY  Connect port handle SRC to one port of DSTBLK, trying candidate port indexes (into
%   ps_ports(dstBlk)) in order until Simulink accepts the connection (domain must match).
%   Needed because port order of some Simscape blocks differs between releases.
ph = ps_ports(dstBlk);
for k = candidates(:)'
    if k > numel(ph), continue; end
    try
        add_line(mdl, src, ph(k), 'autorouting', 'on');
        used = k;
        return
    catch
    end
end
error('connect_try:none', 'no compatible port on %s', dstBlk);
end
