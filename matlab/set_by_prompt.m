function set_by_prompt(blk, pairs)
%SET_BY_PROMPT  Set Simscape block parameters by matching their dialog prompt text, because the
%   internal parameter names change between releases. pairs = {'prompt words', 'value'; ...}.
dp = get_param(blk, 'DialogParameters');
names = fieldnames(dp);
for k = 1:size(pairs, 1)
    hit = '';
    for j = 1:numel(names)
        pr = lower(dp.(names{j}).Prompt);
        words = strsplit(lower(pairs{k, 1}));
        if all(cellfun(@(w) contains(pr, w), words)) && ~endsWith(names{j}, '_unit') ...
                && ~endsWith(names{j}, '_conf')
            hit = names{j};
            break
        end
    end
    if isempty(hit)
        fprintf('  [set_by_prompt] %s: no parameter matches "%s" (left at default)\n', blk, pairs{k, 1});
    else
        set_param(blk, hit, pairs{k, 2});
        fprintf('  [set_by_prompt] %s: %s = %s\n', blk, hit, pairs{k, 2});
    end
end
end
