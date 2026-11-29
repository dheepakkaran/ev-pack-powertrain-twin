function h = add_blk(mdl, lib, name, pos, varargin)
%ADD_BLK  add_block with a position [x y] (100 x 40 box) and name/value parameters.
p = [pos(1), pos(2), pos(1) + 90, pos(2) + 40];
h = add_block(lib, [mdl '/' name], 'Position', p, varargin{:});
end
