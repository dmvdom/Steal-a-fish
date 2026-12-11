-- Old Barnacle's shop (the fisherman stall in Shell Square): Swimming Gear makes your boat faster.
-- Each piece multiplies your boat's top speed (the cap BoatService checks and client/Boats drives
-- to); it never changes your walking speed or the treadmill. You own a piece forever and wear one
-- at a time (buying one puts it on). Seashell prices take earned Seashells only (Net.spendGems,
-- cosmetic = false), so Robux never buys speed.
-- Server: server/GearShop.server.luau. Panel: client/FishermanShop.client.luau.
local SwimGear = {}

SwimGear.Order = { "Flippers", "Propeller", "TurboJet", "TideEngine" }

SwimGear.Defs = {
	Flippers = { name = "Flippers", mult = 1.5, price = { cash = 25000 }, glyph = "🏊", desc = "Kick along 1.5x faster" },
	Propeller = { name = "Propeller", mult = 2, price = { cash = 500000 }, glyph = "🌀", desc = "A brass prop: 2x boat speed" },
	TurboJet = { name = "Turbo Jet", mult = 2.5, price = { gems = 600 }, glyph = "🚀", desc = "Jet bubbles: 2.5x boat speed" },
	TideEngine = { name = "Tide Engine", mult = 3, price = { cash = 50000000 }, glyph = "⚡", desc = "Rides the tide: 3x boat speed" },
}

SwimGear.COOLDOWN = 0.5 -- seconds between buys / switches

-- the boat speed multiplier for a gear id (nil / unknown = none)
function SwimGear.mult(id: string?): number
	local def = id and SwimGear.Defs[id]
	return if def then def.mult else 1
end

return SwimGear
