function ph = ps_ports(blk)
%PS_PORTS  All physical (conserving + physical-signal) port handles of a Simscape block, in the
%   order LConn(1..n) then RConn(1..m).
p = get_param(blk, 'PortHandles');
ph = [p.LConn(:); p.RConn(:)];
end
