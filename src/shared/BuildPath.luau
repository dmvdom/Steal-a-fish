-- The aquarium build path: what a player buys, piece by piece, to turn a bare deck into an Ocean
-- Palace (tycoon base). Shared by the server (BuildService builds and sells it) and the HUD.
--
-- A base starts as a deck with its machines. Glowing pads offer the next SHOWN pieces in order;
-- step on one to buy it. Every piece adds INCOME_EACH to the fish's cash, every finished stage
-- STAGE_BONUS more. Kept through rebirths. Saved as profile.build = { [pieceId] = true }.
--
-- Positions are deck space: x / z from the middle of the plot's Floor, y from the deck's top.
-- The front (gate) is -z, the Big Tank is at the back (+z), landmarks stand on the sand behind it.
-- Pieces stay off the open deck, because that's where players place their own decor.
--   place = kit models: { kit, model, x, y, z, yaw=, pitch=, roll=, s=scale, c={Part={r,g,b}},
--           neon={parts}, fx="smoke"|"glow", bob=true }
--   make  = name of a builder in BuildService (fences, awnings, floors...)
--   redo  = pieces that change look when this one is bought (they get rebuilt)
local BuildPath = {}

BuildPath.SHOWN = 3 -- pads on offer at once
BuildPath.INCOME_EACH = 0.02
BuildPath.STAGE_BONUS = 0.05
BuildPath.BASE_COST = 60
BuildPath.COST_GROWTH = 1.66

local G = -0.6 -- the sand around the deck
local REEF, DECOR, LAND, PLAZA, NATURE = "ReefKit", "DecorTemplates", "LandmarksKit", "PlazaKit", "BlenderModels"

-- where pads may stand (clear of the machines, stands and walkway); used in turn. BuildService picks
-- the next free one when a spot is taken; shared/Decor keeps decorations off them
BuildPath.PadSpots = {
	{ -24, -22 }, { 22, -16 }, { -24, -11 }, { 22, -5 }, { -24, 0 }, { 22, 6 }, { -24, 11 }, { 22, 17 },
}

BuildPath.Stages = {
	{ name = "Beach Shack", color = { 255, 200, 110 } },
	{ name = "Reef Garden", color = { 255, 130, 160 } },
	{ name = "Shipwreck Cove", color = { 230, 180, 90 } },
	{ name = "Volcanic Depths", color = { 255, 120, 50 } },
	{ name = "Crystal Cavern", color = { 130, 220, 255 } },
	{ name = "Ocean Palace", color = { 255, 215, 80 } },
}

-- a row of models along a side fence, cycling through `models`
local CORALS = { "ReefBranchCoral", "ReefTubeCoral", "ReefAnemone", "ReefFanCoral", "ReefBrainCoral" }
local CORAL_COLORS = {
	{ 255, 118, 140 }, { 255, 160, 70 }, { 190, 110, 255 }, { 70, 215, 200 }, { 255, 215, 90 },
}
local function coralHedge(x: number)
	local list = {}
	for i = 0, 10 do
		local model = CORALS[i % #CORALS + 1]
		local col = CORAL_COLORS[(i * 2) % #CORAL_COLORS + 1]
		table.insert(list, {
			kit = REEF, model = model, x = x, y = G, z = -40 + i * 8, yaw = if model == "ReefFanCoral" then 90 else i * 55,
			s = if model == "ReefFanCoral" then 0.95 else 1.15,
			c = { Branches = col, Tubes = col, Tentacles = col, Fan = col, Body = col },
		})
	end
	return list
end

local function both(list)
	local out = {}
	for _, p in list do
		table.insert(out, p)
		local m = table.clone(p)
		m.x = -p.x
		m.yaw = -(p.yaw or 0)
		table.insert(out, m)
	end
	return out
end

local function torches()
	local list = {}
	for _, x in { -43, -36, -26, -21, 21, 38, 43 } do -- the claim sign stands at x 30
		table.insert(list, { kit = DECOR, model = "DecorTikiTorch", x = x, y = G, z = -48.6, s = 1.25, glow = { 255, 160, 70 }, bright = 0.2 })
	end
	return list
end

local function glowStalks()
	local list = {}
	for i, z in { -22, -10, 2, 14, 26 } do
		table.insert(list, { kit = REEF, model = "ReefGlowStalk", x = 37, y = 0, z = z, yaw = i * 70, s = 1.7, c = { Bulbs = if i % 2 == 0 then { 90, 255, 220 } else { 255, 120, 230 } } })
	end
	return both(list)
end

-- darker than they look: neon draws them about 1.6 times brighter, and the kit colours burned out to white
local JELLY = { Glow = { 172, 96, 150 }, Glow2 = { 84, 150, 168 } }
local function jellies()
	local list = {}
	for i, p in { { -13, 15, -20 }, { 13, 17, -20 }, { -24, 19, -4 }, { 24, 18, -4 }, { -17, 16, 12 }, { 18, 19, 12 } } do
		table.insert(list, { kit = DECOR, model = "DecorGlowJellies", c = JELLY, x = p[1], y = p[2], z = p[3], yaw = i * 60, s = 1.9, bob = true, drop = { "Rock" }, fx = "glow", glow = { 200, 150, 255 } })
	end
	return list
end

local function crystalRoofs()
	local list = {}
	for i, z in { -29, -11, 7, 25 } do
		table.insert(list, { kit = REEF, model = "ReefCrystalCluster", x = 37.2, y = 18.6, z = z, yaw = i * 80, s = 0.95 + (i % 2) * 0.35, neon = { "CrystalsDeep" }, c = { Rock = { 70, 70, 110 } } })
	end
	return both(list)
end

local P = {
	-- 1 Beach Shack
	{ id = "Fence", name = "Bamboo Fence", make = "fence" },
	{ id = "Gate", name = "Tiki Gate", make = "gate" },
	{ id = "Torches", name = "Tiki Torches", place = torches() },
	{ id = "Lounge", name = "Surf Lounge", place = {
		{ kit = DECOR, model = "DecorSurfboardRack", x = -39.5, y = G, z = -50.6, s = 1.2 },
		{ kit = DECOR, model = "DecorUmbrellaChair", x = -31, y = G, z = -51.4, yaw = 180, s = 0.85 },
		{ kit = DECOR, model = "DecorUmbrellaChair", x = 40, y = G, z = -51.4, yaw = 180, s = 0.85 },
	} },
	{ id = "Palms", name = "Palm Grove", place = {
		{ kit = NATURE, model = "PalmTall", x = -42, y = G, z = 53, yaw = 200, s = 1.25 },
		{ kit = NATURE, model = "PalmTwin", x = 42, y = G, z = 53, yaw = 20, s = 1.25 },
		{ kit = NATURE, model = "PalmTall", x = -13, y = G, z = 66, yaw = 90, s = 1.6 },
		{ kit = NATURE, model = "PalmLean", x = 13, y = G, z = 66, yaw = 0, s = 1.6 },
	} },
	{ id = "AwningL", name = "Hatchery Awning (left)", make = "awningL" },
	-- 2 Reef Garden
	{ id = "AwningR", name = "Hatchery Awning (right)", make = "awningR" },
	{ id = "CoralL", name = "Coral Hedge (left)", place = coralHedge(-47.7) },
	{ id = "CoralR", name = "Coral Hedge (right)", place = coralHedge(47.7) },
	{ id = "ShellPath", name = "Shell Path", make = "path" },
	{ id = "Clams", name = "Giant Pearl Clams", place = both({
		{ kit = REEF, model = "ReefClam", x = 21.5, y = G, z = -50.6, s = 1.9, yaw = 180, neon = { "Pearl" }, fx = "glow", glow = { 255, 240, 220 } },
	}) },
	{ id = "CoralArch", name = "Grand Coral Arch", big = true, place = {
		{ kit = LAND, model = "LandmarkCoralArch", x = 0, y = G - 1, z = 56, s = 1.2 },
	} },
	-- 3 Shipwreck Cove
	-- hung from the awnings (always built earlier): on their poles they hid the eggs in the hatcheries
	{ id = "Lanterns", name = "Lantern Strings", place = both({
		{ kit = LAND, model = "LandmarkLanternString", x = 29.2, y = 8.2, z = -20, yaw = 90, s = 1.05, drop = { "Poles" } },
		{ kit = LAND, model = "LandmarkLanternString", x = 29.2, y = 8.2, z = 8, yaw = 90, s = 1.05, drop = { "Poles" } },
	}) },
	{ id = "Cannons", name = "Gate Cannons", place = both({
		{ kit = REEF, model = "ReefCannon", x = 11.5, y = 22.6, z = -45, yaw = 90, s = 1.25 },
	}) },
	{ id = "Cargo", name = "Smuggler's Cargo", place = {
		{ kit = REEF, model = "ReefCrate", x = -45.5, y = G, z = -49.5, yaw = 12, s = 1.3 },
		{ kit = REEF, model = "ReefCrate", x = -45.3, y = G + 3.2, z = -49.5, yaw = 40, s = 1 },
		{ kit = REEF, model = "ReefBarrel", x = -45.2, y = G, z = -53.2, yaw = 70, s = 1.3 },
		{ kit = REEF, model = "ReefBarrel", x = 46, y = G, z = -49, yaw = 100, s = 1.3 },
		{ kit = REEF, model = "ReefTreasure", x = 46, y = G, z = -53, yaw = 200, s = 0.95 },
	} },
	{ id = "Anchors", name = "Giant Anchors", place = both({
		{ kit = REEF, model = "ReefAnchor", x = 30, y = G, z = 48.6, s = 2.6, c = { Metal = { 90, 100, 120 } } },
	}) },
	{ id = "Hoard", name = "Sunken Hoard", place = both({
		{ kit = REEF, model = "ReefTreasure", x = 27.5, y = 0, z = 22, yaw = 150, s = 1.15, fx = "glow", glow = { 255, 200, 80 } },
		{ kit = REEF, model = "ReefTreasure", x = 27.5, y = 0, z = -39.5, yaw = 40, s = 0.9 },
	}) },
	{ id = "GhostShip", name = "Flying Ghost Ship", big = true, place = {
		{ kit = REEF, model = "ReefShipwreck", x = 0, y = 43, z = 38, yaw = 24, s = 1.05, bob = true, fx = "glow", glow = { 110, 255, 210 },
			c = { Hull = { 86, 150, 150 }, Planks = { 140, 205, 195 }, Mast = { 120, 175, 165 }, Sail = { 190, 255, 235 }, Coral = { 90, 255, 210 }, Barnacles = { 90, 255, 210 } }, neon = { "Barnacles" } },
	} },
	-- 4 Volcanic Depths
	{ id = "Kelp", name = "Kelp Towers", place = both({
		{ kit = REEF, model = "ReefKelpTall", x = 36, y = G, z = 48.5, yaw = 20, s = 1.7 },
		{ kit = REEF, model = "ReefKelpTall", x = 45.5, y = G, z = 47.5, yaw = 140, s = 1.35 },
	}) },
	{ id = "Magma", name = "Magma Veins", place = both({
		{ kit = REEF, model = "ReefLavaCrack", x = 29.6, y = 0.02, z = -25, yaw = 90, s = 0.95 },
		{ kit = REEF, model = "ReefLavaCrack", x = 29.6, y = 0.02, z = -8, yaw = 90, s = 0.95 },
		{ kit = REEF, model = "ReefLavaCrack", x = 29.6, y = 0.02, z = 9, yaw = 90, s = 0.95 },
	}) },
	{ id = "Vents", name = "Vent Chimneys", place = both({
		{ kit = REEF, model = "ReefVentChimney", x = 45, y = G, z = 62, yaw = 30, s = 2, fx = "smoke" },
	}) },
	{ id = "Stalks", name = "Glow Stalk Rows", place = glowStalks() },
	{ id = "RibWalk", name = "Whale Rib Walkway", place = { -- walk in through a giant whale's ribs
		{ kit = REEF, model = "ReefRibcage", x = 0, y = 0, z = -26, s = 1 },
	} },
	{ id = "Volcano", name = "The Volcano", big = true, place = {
		{ kit = REEF, model = "ReefVentChimney", x = -32, y = G - 1, z = 76, yaw = 200, s = 4.6, fx = "smoke", glow = { 255, 110, 40 } },
	} },
	-- 5 Crystal Cavern
	{ id = "CrystalPosts", name = "Crystal Posts", make = "none", redo = { "Fence" } },
	{ id = "CrystalRoofs", name = "Crystal Roofs", place = crystalRoofs() },
	{ id = "CrystalFloor", name = "Crystal Floor", make = "crystalFloor" },
	{ id = "Jellies", name = "Floating Jellies", place = jellies() },
	{ id = "Beams", name = "Sky Beams", make = "beams" },
	{ id = "CrystalPeak", name = "The Crystal Peak", big = true, place = {
		{ kit = REEF, model = "ReefCrystalCluster", x = 32, y = G - 1, z = 76, yaw = 30, s = 6.4, neon = { "CrystalsDeep" }, c = { Rock = { 60, 60, 100 } }, fx = "glow", glow = { 140, 210, 255 } },
	} },
	-- 6 Ocean Palace
	{ id = "GoldFence", name = "Golden Fence", make = "none", redo = { "Fence" } },
	{ id = "GoldRoofs", name = "Golden Awnings", make = "none", redo = { "AwningL", "AwningR" } },
	{ id = "GoldEggs", name = "Golden Egg Statues", place = both({
		{ kit = PLAZA, model = "PlazaGoldenEgg", x = 16.5, y = 23.6, z = -45, s = 1.2, fx = "glow", glow = { 255, 220, 120 } },
	}) },
	{ id = "PearlFloor", name = "Pearl Palace Floor", make = "pearlFloor" },
	{ id = "Lighthouse", name = "Royal Lighthouse", big = true, place = {
		{ kit = LAND, model = "LandmarkLighthouse", x = 0, y = G - 1, z = 80, s = 1.75, fx = "glow", glow = { 255, 220, 150 } },
	} },
	{ id = "SkyWhale", name = "The Sky Whale", big = true, make = "whale" },
}

-- index, stage and price of every piece
BuildPath.Pieces = P
BuildPath.ById = {}
BuildPath.PER_STAGE = #P / #BuildPath.Stages
for i, p in P do
	p.index = i
	p.stage = math.ceil(i / BuildPath.PER_STAGE)
	-- two significant digits, so prices read cleanly ($2.7K, not $2,714)
	local raw = BuildPath.BASE_COST * BuildPath.COST_GROWTH ^ (i - 1)
	local mag = 10 ^ (math.floor(math.log10(raw)) - 1)
	p.cost = math.floor(raw / mag + 0.5) * mag
	BuildPath.ById[p.id] = p
end

-- Bases built before the build path came with these already standing.
BuildPath.Legacy = { "Fence", "Gate", "Torches", "Lounge" }

-- The next `n` pieces this player can buy, in order.
function BuildPath.nextPieces(build: any, n: number?): { any }
	local out = {}
	for _, p in P do
		if not (build and build[p.id]) then
			table.insert(out, p)
			if #out >= (n or BuildPath.SHOWN) then
				break
			end
		end
	end
	return out
end

function BuildPath.count(build: any): number
	local n = 0
	for _, p in P do
		if build and build[p.id] then
			n += 1
		end
	end
	return n
end

function BuildPath.stageDone(build: any, stage: number): boolean
	for _, p in P do
		if p.stage == stage and not (build and build[p.id]) then
			return false
		end
	end
	return true
end

-- Extra fish cash from what's built (0.12 = +12%).
function BuildPath.bonus(build: any): number
	if not build then
		return 0
	end
	local b = BuildPath.count(build) * BuildPath.INCOME_EACH
	for s in BuildPath.Stages do
		if BuildPath.stageDone(build, s) then
			b += BuildPath.STAGE_BONUS
		end
	end
	return b
end

return BuildPath
