-- Creature Boats + captain outfits: pieces you unlock by playing. Boat parts bolt onto any hull (four
-- slots) and give small boosts; four parts of the same creature add a set bonus and colour your
-- bubble trail. Outfits (hat + back) are looks only. Models: assets/blender/make_captain.py ->
-- ServerStorage.CaptainKit, sizes in shared/CaptainModels. Server: CaptainService. Client: CaptainLocker.
--
-- need = { what, amount }: "steals" (eggs you got home), "found" (different fish hatched), "build"
-- (base pieces built), "rebirths". Everything unlocks for free by doing it; nothing here costs Robux.
local BuildPath = require(script.Parent.BuildPath)

local CaptainKit = {}

CaptainKit.BoatSlots = { "Bow", "Fins", "Tail", "Mast" }
CaptainKit.OutfitSlots = { "Hat", "Back" }
CaptainKit.COOLDOWN = 0.3

CaptainKit.NEEDS = {
	steals = "Bring home %d eggs",
	found = "Discover %d different fish",
	build = "Build %d pieces of your base",
	rebirths = "Rebirth %d times",
}

-- boost kinds: speed (boat top speed), claw (how far the claw reaches), dive (rise / dive speed)
CaptainKit.Sets = {
	Shark = { name = "Shark", glyph = "🦈", color = { 120, 170, 215 }, part = { speed = 0.05 }, bonus = { speed = 0.15 }, bubbles = { { 235, 245, 255 }, { 255, 80, 90 } } },
	Angler = { name = "Deep Angler", glyph = "🔦", color = { 90, 255, 220 }, part = { claw = 0.08 }, bonus = { claw = 0.2 }, bubbles = { { 90, 255, 220 }, { 255, 110, 210 } } },
	Kraken = { name = "Kraken", glyph = "🐙", color = { 190, 100, 220 }, part = { dive = 0.15 }, bonus = { dive = 0.4, claw = 0.1 }, bubbles = { { 150, 62, 176 }, { 60, 20, 90 } } },
	Dragon = { name = "Sea Dragon", glyph = "🐉", color = { 255, 190, 70 }, part = { speed = 0.05, claw = 0.05, dive = 0.05 }, bonus = { speed = 0.15, claw = 0.15, dive = 0.2 }, bubbles = { { 255, 200, 70 }, { 255, 90, 30 } } },
}
CaptainKit.SetOrder = { "Shark", "Angler", "Kraken", "Dragon" }

CaptainKit.Items = {
	SharkBow = { name = "Shark Jaws", slot = "Bow", set = "Shark", need = { "steals", 3 } },
	SharkFins = { name = "Shark Fins", slot = "Fins", set = "Shark", need = { "steals", 10 } },
	SharkTail = { name = "Shark Tail", slot = "Tail", set = "Shark", need = { "steals", 25 } },
	SharkMast = { name = "Dorsal Fin", slot = "Mast", set = "Shark", need = { "steals", 50 } },
	AnglerBow = { name = "Angler Face", slot = "Bow", set = "Angler", need = { "found", 8 } },
	AnglerFins = { name = "Glow Fins", slot = "Fins", set = "Angler", need = { "found", 16 } },
	AnglerTail = { name = "Lantern Tail", slot = "Tail", set = "Angler", need = { "found", 28 } },
	AnglerMast = { name = "The Lure", slot = "Mast", set = "Angler", need = { "found", 45 } },
	KrakenBow = { name = "Kraken Head", slot = "Bow", set = "Kraken", need = { "build", 7 } },
	KrakenFins = { name = "Paddle Tentacles", slot = "Fins", set = "Kraken", need = { "build", 12 } },
	KrakenTail = { name = "Tentacle Tail", slot = "Tail", set = "Kraken", need = { "build", 18 } },
	KrakenMast = { name = "Lantern Tentacle", slot = "Mast", set = "Kraken", need = { "build", 24 } },
	DragonBow = { name = "Dragon Head", slot = "Bow", set = "Dragon", need = { "rebirths", 1 } },
	DragonFins = { name = "Dragon Wings", slot = "Fins", set = "Dragon", need = { "rebirths", 2 } },
	DragonTail = { name = "Flame Tail", slot = "Tail", set = "Dragon", need = { "rebirths", 3 } },
	DragonMast = { name = "Fire Trident", slot = "Mast", set = "Dragon", need = { "rebirths", 4 } },

	CaptainHat = { name = "Captain's Cap", slot = "Hat", need = { "steals", 1 }, keepHair = true },
	SharkHood = { name = "Shark Hood", slot = "Hat", need = { "steals", 20 } },
	AnglerHat = { name = "Angler Hood", slot = "Hat", need = { "found", 20 } },
	KrakenHat = { name = "Baby Kraken", slot = "Hat", need = { "build", 15 } },
	DragonHelm = { name = "Dragon Helm", slot = "Hat", need = { "rebirths", 2 } },
	TurtlePack = { name = "Turtle Shell", slot = "Back", need = { "found", 5 } },
	SharkFinPack = { name = "Back Fin", slot = "Back", need = { "steals", 15 } },
	JellyCape = { name = "Jelly Cape", slot = "Back", need = { "found", 35 } },
	PearlTrident = { name = "Pearl Trident", slot = "Back", need = { "build", 30 } },
	DragonWings = { name = "Dragon Wings", slot = "Back", need = { "rebirths", 3 } },
}
CaptainKit.BoatOrder = {
	"SharkBow", "SharkFins", "SharkTail", "SharkMast", "AnglerBow", "AnglerFins", "AnglerTail", "AnglerMast",
	"KrakenBow", "KrakenFins", "KrakenTail", "KrakenMast", "DragonBow", "DragonFins", "DragonTail", "DragonMast",
}
CaptainKit.OutfitOrder = { "CaptainHat", "SharkHood", "AnglerHat", "KrakenHat", "DragonHelm", "TurtlePack", "SharkFinPack", "JellyCape", "PearlTrident", "DragonWings" }

-- the template models of an item (fins come as a left and a right one)
function CaptainKit.models(id: string): { string }
	local it = CaptainKit.Items[id]
	if it.slot == "Fins" then
		return { it.set .. "FinL", it.set .. "FinR" }
	end
	return { id }
end

-- how far a player is, from their saved profile
function CaptainKit.stats(profile): { [string]: number }
	local found = 0
	for _ in profile.discovered or {} do
		found += 1
	end
	return { steals = profile.escapes or 0, found = found, build = BuildPath.count(profile.build), rebirths = profile.rebirths or 0 }
end

function CaptainKit.needText(id: string): string
	local need = CaptainKit.Items[id].need
	if need[2] == 1 then
		return if need[1] == "rebirths" then "Rebirth once" else "Bring home your first egg"
	end
	return string.format(CaptainKit.NEEDS[need[1]], need[2])
end

function CaptainKit.unlocked(id: string, stats: any): boolean
	local it = CaptainKit.Items[id]
	return it ~= nil and (stats[it.need[1]] or 0) >= it.need[2]
end

-- the creature whose four parts are all on (nil if mixed)
function CaptainKit.fullSet(kit: any): string?
	local set = nil
	for _, slot in CaptainKit.BoatSlots do
		local it = kit and kit[slot] and CaptainKit.Items[kit[slot]]
		if not it or (set and it.set ~= set) then
			return nil
		end
		set = it.set
	end
	return set
end

-- summed boosts of what's on the boat: { speed, claw, dive } as fractions
function CaptainKit.boosts(kit: any): { speed: number, claw: number, dive: number }
	local out = { speed = 0, claw = 0, dive = 0 }
	local function add(list)
		for k, v in list do
			(out :: any)[k] += v
		end
	end
	for _, slot in CaptainKit.BoatSlots do
		local it = kit and kit[slot] and CaptainKit.Items[kit[slot]]
		if it then
			add(CaptainKit.Sets[it.set].part)
		end
	end
	local full = CaptainKit.fullSet(kit)
	if full then
		add(CaptainKit.Sets[full].bonus)
	end
	return out
end

local WORDS = { speed = "speed", claw = "claw reach", dive = "dive speed" }
function CaptainKit.boostText(list: any): string
	local t = {}
	for _, k in { "speed", "claw", "dive" } do
		if (list[k] or 0) > 0 then
			table.insert(t, string.format("+%d%% %s", math.floor(list[k] * 100 + 0.5), WORDS[k]))
		end
	end
	return table.concat(t, ", ")
end

return CaptainKit
