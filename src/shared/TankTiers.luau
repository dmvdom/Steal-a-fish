-- Big Tank look tiers. The Big Tank keeps its 20 slot levels (Config.bigTankCap/Cost); every few
-- levels the tank model gets a new, bigger and fancier look. Models: assets/blender/make_tank_tiers.py
-- (templates ServerStorage.TankTiers.TankTier<N>); without them server/TankTierService builds parts.
local TankTiers = {}

TankTiers.list = {
	{ tier = 1, from = 1, name = "Rock Pool", color = { 200, 200, 200 } },
	{ tier = 2, from = 4, name = "Reef Tank", color = { 255, 140, 120 } },
	{ tier = 3, from = 7, name = "Lagoon Tank", color = { 90, 220, 200 } },
	{ tier = 4, from = 11, name = "Coral Palace", color = { 255, 210, 80 } },
	{ tier = 5, from = 15, name = "Abyss Aquarium", color = { 150, 120, 255 } },
	{ tier = 6, from = 19, name = "Leviathan Dome", color = { 120, 240, 255 } },
}

function TankTiers.of(level: number): number
	local t = 1
	for _, d in TankTiers.list do
		if level >= d.from then
			t = d.tier
		end
	end
	return t
end

-- the next tier's info and the level it starts at (nil at the top tier)
function TankTiers.next(level: number)
	local cur = TankTiers.of(level)
	return TankTiers.list[cur + 1]
end

return TankTiers
