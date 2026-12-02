-- All guardian (mob) sprites merged into one lookup table.
local all = {}
for _, part in { script.Sharks, script.Giants, script.Deep, script.Bosses } do
	for name, sprite in require(part) :: any do
		all[name] = sprite
	end
end
return all
