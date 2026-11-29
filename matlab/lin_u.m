function y = lin_u(g, tab, x)
%LIN_U  Linear lookup on a UNIFORM grid g with clamping (same as numpy interp / the Python
%   _Table on a uniform grid, but much faster than interp1 inside a time loop).
u = (min(max(x, g(1)), g(end)) - g(1)) / (g(2) - g(1));
k = min(floor(u), numel(g) - 2);
f = u - k;
y = tab(k + 1) * (1 - f) + tab(k + 2) * f;
end
