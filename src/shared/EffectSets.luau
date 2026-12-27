-- Effect sets (Robux game passes): each one is an aura round you, a trail behind you and a burst.
-- Looks only: nothing here changes speed, guardians, eggs or cash.
-- Pass key in Config.Store.Passes = "Fx" .. id; the pass "FxVault" owns every set.
-- Server: StoreService.effect (checks ownership, sets the player's "Effect" attribute).
-- Client: client/EffectShow draws them, client/PassShop sells them.
local rgb = Color3.fromRGB
local EffectSets = {}

EffectSets.VAULT = "FxVault"
EffectSets.TRY_SECONDS = 20
EffectSets.Order = { "Dragon", "Wings", "Kraken", "Galaxy", "Treasure", "Storm", "Jelly", "Magma", "Frost", "Bloom" }

-- color = its main colour (shop card, burst, light); trail = the ribbon behind you
EffectSets.Defs = {
	Dragon = { name = "Sea Dragon", glyph = "🐉", color = rgb(60, 235, 190), trail = { rgb(120, 255, 215), rgb(255, 205, 90) } },
	Wings = { name = "Manta Wings", glyph = "🦋", color = rgb(80, 190, 255), trail = { rgb(150, 245, 255), rgb(70, 110, 255) } },
	Kraken = { name = "Kraken's Grasp", glyph = "🐙", color = rgb(170, 90, 255), trail = { rgb(200, 110, 255), rgb(50, 20, 90) } },
	Galaxy = { name = "Galaxy Drift", glyph = "🌌", color = rgb(150, 120, 255), trail = { rgb(255, 150, 240), rgb(110, 110, 255), rgb(90, 230, 255) } },
	Treasure = { name = "Treasure King", glyph = "👑", color = rgb(255, 200, 60), trail = { rgb(255, 240, 150), rgb(255, 160, 40) } },
	Storm = { name = "Storm Caller", glyph = "⚡", color = rgb(90, 200, 255), trail = { rgb(235, 250, 255), rgb(70, 140, 255) } },
	Jelly = { name = "Jelly Rave", glyph = "🪼", color = rgb(255, 110, 210), trail = { rgb(255, 120, 220), rgb(120, 255, 230), rgb(255, 235, 110) } },
	Magma = { name = "Magma Core", glyph = "🌋", color = rgb(255, 110, 40), trail = { rgb(255, 215, 90), rgb(255, 70, 30) } },
	Frost = { name = "Frost Tide", glyph = "❄️", color = rgb(150, 225, 255), trail = { rgb(255, 255, 255), rgb(130, 215, 255) } },
	Bloom = { name = "Coral Bloom", glyph = "🌸", color = rgb(255, 150, 190), trail = { rgb(255, 215, 230), rgb(255, 120, 170) } },
}

function EffectSets.passKey(id: string): string
	return "Fx" .. id
end

-- The set a pass key sells, or nil.
function EffectSets.fromPass(key: string): string?
	local id = string.match(key, "^Fx(%a+)$")
	return if id and EffectSets.Defs[id] then id else nil
end

function EffectSets.owned(passes: { [string]: any }?, id: string): boolean
	return passes ~= nil and (passes[EffectSets.VAULT] == true or passes["Fx" .. id] == true)
end

function EffectSets.trailColor(def): ColorSequence
	local kps = {}
	for i, c in def.trail do
		table.insert(kps, ColorSequenceKeypoint.new((i - 1) / (#def.trail - 1), c))
	end
	return ColorSequence.new(kps)
end

return EffectSets
