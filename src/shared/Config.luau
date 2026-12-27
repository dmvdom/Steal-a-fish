--!strict
-- Central game data for Steal a Fish: biomes, clams, fish roster, mutations and economy.
local rgb = Color3.fromRGB

local Config = {}

---------------------------------------------------------------------------
-- Map layout (shared by the map builder and runtime systems)
---------------------------------------------------------------------------
Config.SAFE_Z = 8 -- the "SAFE ZONE" line at the shoreline. Beach is Z > 0, the ocean is Z < 0.
Config.MAP_HALF_WIDTH = 350
Config.BIOME_DEPTH = 220
Config.WATER_Y = 0.4 -- height of the ocean surface
Config.SLOPE_LENGTH = 30 -- the sea floor slopes down at the start of each biome
Config.PLOT_XS = { -250, -150, -50, 50, 150, 250 }
Config.PLOT_Z = 170
Config.PLOT_SIZE = 90
Config.NESTS_PER_BIOME = 5 -- each nest has a sleeping guardian
Config.EGGS_PER_NEST = 2

---------------------------------------------------------------------------
-- Rarities
---------------------------------------------------------------------------
Config.RarityOrder = { "Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic", "Secret" }
Config.Rarities = {
	Common = { color = rgb(200, 200, 200), hatch = 3, equipBonus = 0.1 },
	Uncommon = { color = rgb(90, 220, 110), hatch = 6, equipBonus = 0.25 },
	Rare = { color = rgb(60, 160, 255), hatch = 12, equipBonus = 0.5 },
	Epic = { color = rgb(180, 90, 255), hatch = 25, equipBonus = 1 },
	Legendary = { color = rgb(255, 190, 40), hatch = 45, equipBonus = 2 },
	Mythic = { color = rgb(255, 60, 110), hatch = 90, equipBonus = 4 },
	Secret = { color = rgb(30, 255, 220), hatch = 180, equipBonus = 10 },
}

-- "Grade" of a fish for effects: 0 = plain, 1 = special, 2 = great, 3 = epic, 4 = legendary-tier spectacle.
local RARITY_TIER = { Common = 0, Uncommon = 0, Rare = 0, Epic = 1, Legendary = 2, Mythic = 3, Secret = 4 }
function Config.rarityTier(rarity: string?): number
	return RARITY_TIER[rarity or ""] or 0
end

function Config.gradeTier(rarity: string?, mutation: string?): number
	local m = Config.mutation(mutation or "Normal")
	return math.max(Config.rarityTier(rarity), m.tier)
end

-- Colour used for a fish's effects: its mutation colour if that is the bigger deal, else its rarity colour.
function Config.gradeColor(rarity: string?, mutation: string?): Color3
	local m = Config.mutation(mutation or "Normal")
	if m.tier > 0 and m.tier >= Config.rarityTier(rarity) then
		return m.color
	end
	return (Config.Rarities[rarity or ""] or Config.Rarities.Common).color
end

function Config.rarityIndex(rarity: string): number
	for i, r in Config.RarityOrder do
		if r == rarity then
			return i
		end
	end
	return 1
end

---------------------------------------------------------------------------
-- Ocean areas (in order from the beach outwards). Every area is open to everyone:
-- recSpeed is the Speed you need to just outrun that area's guardians (guardSpeed, see Config.chaseRules)
-- while carrying an egg. Below it, the far eggs get risky.
---------------------------------------------------------------------------
Config.Biomes = {
	{
		name = "Shallow Reef",
		recSpeed = 0,
		guardSpeed = 16.5,
		floor = rgb(235, 215, 160),
		accent = rgb(255, 150, 120),
		water = rgb(120, 210, 230),
		clams = { Common = 75, Uncommon = 22, Rare = 3 },
	},
	{
		name = "Kelp Forest",
		recSpeed = 150,
		guardSpeed = 33.3,
		floor = rgb(150, 170, 110),
		accent = rgb(60, 140, 60),
		water = rgb(70, 170, 150),
		clams = { Common = 40, Uncommon = 40, Rare = 17, Epic = 3 },
	},
	{
		name = "Coral Kingdom",
		recSpeed = 1500,
		guardSpeed = 42.5,
		floor = rgb(240, 190, 200),
		accent = rgb(255, 90, 160),
		water = rgb(80, 150, 230),
		clams = { Uncommon = 35, Rare = 40, Epic = 22, Legendary = 3 },
	},
	{
		name = "Sunken Ship",
		recSpeed = 15000,
		guardSpeed = 51.7,
		floor = rgb(130, 120, 100),
		accent = rgb(120, 80, 50),
		water = rgb(40, 90, 150),
		clams = { Rare = 35, Epic = 40, Legendary = 22, Mythic = 3 },
	},
	{
		name = "Volcanic Vents",
		recSpeed = 150000,
		guardSpeed = 60.9,
		floor = rgb(60, 50, 50),
		accent = rgb(255, 90, 20),
		water = rgb(90, 50, 70),
		clams = { Epic = 40, Legendary = 40, Mythic = 18, Secret = 2 },
	},
	{
		name = "Crystal Cave",
		recSpeed = 600000,
		guardSpeed = 66.4,
		floor = rgb(55, 50, 70),
		accent = rgb(120, 220, 255),
		water = rgb(25, 35, 60),
		clams = { Epic = 15, Legendary = 45, Mythic = 35, Secret = 5 },
		cave = true,
	},
	{
		name = "Abyssal Trench",
		recSpeed = 2500000,
		guardSpeed = 72.1,
		floor = rgb(25, 25, 45),
		accent = rgb(120, 60, 255),
		water = rgb(15, 15, 50),
		clams = { Legendary = 40, Mythic = 45, Secret = 15 },
	},
	-- World 2: Cosmic Depths (unlocked by 1 rebirth)
	{
		name = "Nebula Shallows",
		world = 2,
		recSpeed = 1000,
		guardSpeed = 40.8,
		floor = rgb(70, 50, 120),
		accent = rgb(255, 120, 255),
		water = rgb(120, 70, 200),
		clams = { Common = 50, Uncommon = 35, Rare = 15 },
	},
	{
		name = "Asteroid Reef",
		world = 2,
		recSpeed = 100000,
		guardSpeed = 59.2,
		floor = rgb(60, 60, 80),
		accent = rgb(255, 200, 90),
		water = rgb(50, 40, 120),
		clams = { Rare = 40, Epic = 40, Legendary = 20 },
	},
	{
		name = "Black Hole Trench",
		world = 2,
		recSpeed = 10000000,
		guardSpeed = 77.6,
		floor = rgb(15, 10, 25),
		accent = rgb(170, 90, 255),
		water = rgb(20, 5, 40),
		clams = { Legendary = 50, Mythic = 40, Secret = 10 },
	},
	-- World 3: Dream Rift (unlocked by 3 rebirths)
	{
		name = "Candy Lagoon",
		world = 3,
		recSpeed = 10000,
		guardSpeed = 50,
		floor = rgb(255, 190, 220),
		accent = rgb(120, 255, 230),
		water = rgb(255, 150, 210),
		clams = { Common = 50, Uncommon = 35, Rare = 15 },
	},
	{
		name = "Glitch Fields",
		world = 3,
		recSpeed = 1000000,
		guardSpeed = 68.4,
		floor = rgb(25, 45, 40),
		accent = rgb(255, 40, 200),
		water = rgb(30, 120, 80),
		clams = { Rare = 40, Epic = 40, Legendary = 20 },
		glitch = true,
	},
	{
		name = "The Void",
		world = 3,
		recSpeed = 100000000,
		guardSpeed = 86.8,
		floor = rgb(240, 240, 245),
		accent = rgb(0, 0, 0),
		water = rgb(230, 230, 240),
		clams = { Legendary = 50, Mythic = 40, Secret = 10 },
	},
	-- World 4: The Lost Dimension, where everything lost ends up (1 rebirth + an egg brought home from
	-- every zone of The Ocean). eggs = 5: its eggs are the galactic set (see Config.eggSet).
	-- New areas always go at the END of this list: eggs in saves remember their area by number.
	{
		name = "Starship Graveyard",
		world = 4,
		eggs = 5,
		recSpeed = 5000,
		guardSpeed = 47.3,
		floor = rgb(84, 74, 112),
		accent = rgb(150, 255, 70),
		water = rgb(44, 30, 96),
		clams = { Common = 42, Uncommon = 33, Rare = 18, Epic = 7 },
	},
	{
		name = "Fossil Lagoon",
		world = 4,
		recSpeed = 40000,
		guardSpeed = 55.5,
		floor = rgb(196, 160, 104),
		accent = rgb(255, 170, 60),
		water = rgb(96, 176, 120),
		clams = { Common = 50, Uncommon = 35, Rare = 15 },
	},
	{
		name = "Frostbite Bay",
		world = 4,
		recSpeed = 250000,
		guardSpeed = 62.8,
		floor = rgb(226, 240, 250),
		accent = rgb(120, 220, 255),
		water = rgb(110, 190, 235),
		clams = { Uncommon = 40, Rare = 40, Epic = 20 },
	},
	{
		name = "Sunken City",
		world = 4,
		recSpeed = 1200000,
		guardSpeed = 69.1,
		floor = rgb(214, 202, 176),
		accent = rgb(255, 208, 90),
		water = rgb(30, 130, 160),
		clams = { Rare = 45, Epic = 40, Legendary = 15 },
	},
	{
		name = "Ghost Harbor",
		world = 4,
		recSpeed = 5000000,
		guardSpeed = 74.9,
		floor = rgb(62, 74, 72),
		accent = rgb(110, 255, 170),
		water = rgb(28, 64, 62),
		clams = { Epic = 45, Legendary = 40, Mythic = 15 },
	},
	{
		name = "Thunder Reef",
		world = 4,
		recSpeed = 18000000,
		guardSpeed = 80,
		floor = rgb(44, 50, 78),
		accent = rgb(255, 236, 80),
		water = rgb(36, 50, 104),
		clams = { Epic = 15, Legendary = 45, Mythic = 35, Secret = 5 },
	},
	{
		name = "Dragon's Deep",
		world = 4,
		recSpeed = 50000000,
		guardSpeed = 84.1,
		floor = rgb(52, 26, 30),
		accent = rgb(255, 110, 50),
		water = rgb(70, 18, 34),
		clams = { Legendary = 40, Mythic = 45, Secret = 15 },
	},
	{
		name = "Galaxy's Edge",
		world = 4,
		eggs = 5,
		recSpeed = 150000000,
		guardSpeed = 88.6,
		floor = rgb(34, 24, 66),
		accent = rgb(80, 230, 255),
		water = rgb(18, 8, 54),
		clams = { Epic = 10, Legendary = 35, Mythic = 38, Secret = 17 },
	},
}

---------------------------------------------------------------------------
-- Worlds. Each world is its own ocean with a small beach (its safe zone) and is reached
-- through a portal on the home beach. Escaping means reaching that world's beach.
-- rebirths = how many you need; needs = a world you must finish first (an egg brought home from
-- every one of its areas); rank = how good its eggs are next to the other worlds (gift eggs come
-- from the best world you have); beach = its beach's name.
---------------------------------------------------------------------------
Config.Worlds = {
	{ name = "The Ocean", rank = 1, rebirths = 0, originZ = 0, safeZ = 8, zTop = 270, color = rgb(80, 200, 255) },
	{ name = "Cosmic Depths", rank = 2, rebirths = 1, originZ = -1700, safeZ = -1692, zTop = -1620, color = rgb(190, 90, 255), eggPrefix = "Cosmic" },
	{ name = "Dream Rift", rank = 4, rebirths = 3, originZ = -2500, safeZ = -2492, zTop = -2420, color = rgb(255, 120, 200), eggPrefix = "Dream" },
	{ name = "The Lost Dimension", rank = 3, rebirths = 1, needs = 1, beach = "Dragonbone Beach", originZ = -3560, safeZ = -3552, zTop = -3380, color = rgb(255, 180, 80), eggPrefix = "Ancient" },
}

-- Sea floor height of each area (the ocean gets deeper the further out you go).
local FLOOR_Y = { -16, -28, -40, -54, -68, -80, -96, -16, -32, -50, -16, -30, -46, -20, -28, -38, -48, -60, -73, -88, -102 }
local perWorld: { [number]: number } = {}
for i, b in Config.Biomes do
	b.world = b.world or 1
	b.floorY = FLOOR_Y[i]
	perWorld[b.world] = (perWorld[b.world] or 0) + 1
	local k = perWorld[b.world] -- position inside its world
	local origin = Config.Worlds[b.world].originZ
	b.indexInWorld = k
	b.zStart = origin - (k - 1) * Config.BIOME_DEPTH
	b.zEnd = origin - k * Config.BIOME_DEPTH
end
for wi, w in Config.Worlds do
	w.zBottom = w.originZ - (perWorld[wi] or 0) * Config.BIOME_DEPTH
end

-- How a guardian hunts in this area. It sprints until it is `keep` studs behind the thief, then hunts at `speed`.
-- `gear` = the thief's boat multiplier (Swimming Gear x creature parts): guardians match a share of it, almost all
-- of it in the deepest areas, so a faster boat never makes the deep sea safe. `hard` runs 0 (first area of The
-- Ocean) to 1 (the deepest area of any world). At recSpeed a clean straight run home just makes it.
Config.CHASE_SPRINT = 1.25 -- x the thief's own top speed while it is catching up
function Config.chaseRules(biome: number, gear: number): { speed: number, keep: number, delay: number }
	local b = Config.Biomes[biome] :: any
	local hard = (b.indexInWorld - 1) / math.max((perWorld[b.world] or 1) - 1, 1)
	if b.world > 1 then
		hard = 0.4 + 0.6 * hard
	end
	local speed = if biome == 1 then 20 else b.guardSpeed + 1.5 + 1.8 * hard
	return {
		speed = speed * (1 + (0.5 + 0.46 * hard) * (math.max(gear, 1) - 1)),
		keep = 70 - 32 * hard,
		delay = Config.SHARK_DELAY - 0.45 * hard, -- deeper guardians wake up sooner
	}
end

-- Which eggs an area has: a world number, or 5 for the galactic eggs of The Lost Dimension's first and last
-- area. It is saved with the egg (as `world`) and decides its look, its name and the fish inside.
Config.GALACTIC = 5
-- once, when the gate to The Lost Dimension opens (server: DimensionService)
Config.DimensionGift = { gems = 100, egg = "Epic" }
function Config.eggSet(biome: number): number
	local b = Config.Biomes[biome] :: any
	return if b then b.eggs or b.world else 1
end

-- Which world a Z position belongs to (worlds are laid out one after another along -Z).
function Config.worldAtZ(z: number): number
	for i = #Config.Worlds, 1, -1 do
		if z <= Config.Worlds[i].zTop then
			return i
		end
	end
	return 1
end

-- How many areas of a world someone has brought an egg home from, and how many it has.
-- `data` = a save on the server, or the client's state (both carry rebirths and zonesDone).
function Config.zonesDone(data: any, world: number): (number, number)
	local done, all = 0, 0
	for i, b in Config.Biomes do
		if b.world == world then
			all += 1
			if data.zonesDone and data.zonesDone[tostring(i)] then
				done += 1
			end
		end
	end
	return done, all
end

-- May this player enter the world? If not, also what is still missing.
function Config.worldUnlocked(data: any, world: number): (boolean, string?)
	local w = Config.Worlds[world]
	if (data.rebirths or 0) < w.rebirths then
		return false, w.name .. " needs " .. w.rebirths .. " rebirth" .. (if w.rebirths == 1 then "" else "s")
	end
	if w.needs then
		local done, all = Config.zonesDone(data, w.needs)
		if done < all then
			return false, string.format("Bring home an egg from every zone of %s first (%d of %d done)", Config.Worlds[w.needs].name, done, all)
		end
	end
	return true, nil
end

-- The safe-zone line of the world at this Z (the beach is on the +Z side of it).
function Config.safeZAt(z: number): number
	return Config.Worlds[Config.worldAtZ(z)].safeZ
end

-- Area index at this Z, or nil on a beach.
function Config.biomeAtZ(z: number): number?
	local w = Config.worldAtZ(z)
	if z >= Config.Worlds[w].safeZ then
		return nil
	end
	local last
	for i, b in Config.Biomes do
		if b.world == w then
			last = i
			if z > b.zEnd then
				return i
			end
		end
	end
	return last
end

---------------------------------------------------------------------------
-- Clams: what each clam rarity can hatch into (weights per fish rarity)
---------------------------------------------------------------------------
Config.ClamDrops = {
	Common = { Common = 85, Uncommon = 13, Rare = 2 },
	Uncommon = { Common = 30, Uncommon = 58, Rare = 11, Epic = 1 },
	Rare = { Uncommon = 25, Rare = 62, Epic = 12, Legendary = 1 },
	Epic = { Rare = 25, Epic = 63, Legendary = 11.5, Mythic = 0.5 },
	Legendary = { Epic = 25, Legendary = 66, Mythic = 8.8, Secret = 0.2 },
	Mythic = { Legendary = 30, Mythic = 68, Secret = 2 },
	Secret = { Mythic = 60, Secret = 40 },
}

-- What each rarity's stealable container is called (each has its own voxel design).
Config.ClamNames = {
	Common = "Bubble Egg",
	Uncommon = "Kelp Egg",
	Rare = "Conch Shell",
	Epic = "Coral Egg",
	Legendary = "Pearl Clam",
	Mythic = "Magma Egg",
	Secret = "Abyss Egg",
}

-- Clam variants boost the quality-roll luck (like a "mutated" cage).
Config.ClamVariants = {
	{ name = "Normal", luck = 1, chance = 0, color = nil },
	{ name = "Shiny", luck = 3, chance = 0.10, color = rgb(200, 255, 255) },
	{ name = "Golden", luck = 10, chance = 0.03, color = rgb(255, 205, 50) },
	{ name = "Diamond", luck = 40, chance = 0.006, color = rgb(120, 230, 255) },
}

---------------------------------------------------------------------------
-- Fish quality roll (the spinner after a clam opens)
---------------------------------------------------------------------------
Config.Mutations = {
	{ name = "Normal", mult = 1, odds = 1, tier = 0, color = rgb(230, 230, 230) },
	{ name = "Shiny", mult = 1.5, odds = 6, tier = 1, color = rgb(170, 255, 255) },
	{ name = "Glowing", mult = 2.5, odds = 20, tier = 1, color = rgb(120, 255, 120) },
	{ name = "Golden", mult = 4, odds = 60, tier = 2, color = rgb(255, 200, 40) },
	{ name = "Diamond", mult = 7, odds = 250, tier = 3, color = rgb(110, 220, 255) },
	{ name = "Rainbow", mult = 12, odds = 1000, tier = 3, color = rgb(255, 100, 200) },
	{ name = "Cosmic", mult = 25, odds = 5000, tier = 4, color = rgb(150, 80, 255) },
}

function Config.mutation(name: string)
	for _, m in Config.Mutations do
		if m.name == name then
			return m
		end
	end
	return Config.Mutations[1]
end

---------------------------------------------------------------------------
-- Fish roster
-- shape: archetype used by FishBuilder. c1/c2/c3: primary/secondary/accent colors.
---------------------------------------------------------------------------
Config.Fish = {
	-- Common
	{ name = "Clownfish", rarity = "Common", income = 1, weight = 30, shape = "fish", c1 = rgb(255, 120, 20), c2 = rgb(255, 255, 255), c3 = rgb(25, 25, 25), stripes = 3 },
	{ name = "Goldfish", rarity = "Common", income = 1.5, weight = 25, shape = "fish", c1 = rgb(255, 165, 30), c2 = rgb(255, 225, 130), c3 = rgb(255, 120, 40), fancyTail = true },
	{ name = "Sardine", rarity = "Common", income = 2, weight = 20, shape = "fish", c1 = rgb(195, 205, 215), c2 = rgb(60, 95, 150), c3 = rgb(140, 160, 180), long = true, scale = 0.85 },
	{ name = "Guppy", rarity = "Common", income = 2.5, weight = 15, shape = "fish", c1 = rgb(90, 205, 190), c2 = rgb(255, 80, 160), c3 = rgb(255, 200, 60), fancyTail = true, scale = 0.8 },
	{ name = "Blue Tang", rarity = "Common", income = 3, weight = 10, shape = "flat", c1 = rgb(30, 90, 225), c2 = rgb(20, 20, 40), c3 = rgb(255, 215, 30) },
	-- Uncommon
	{ name = "Pufferfish", rarity = "Uncommon", income = 6, weight = 30, shape = "puffer", c1 = rgb(240, 205, 80), c2 = rgb(255, 250, 225), c3 = rgb(140, 100, 50) },
	{ name = "Seahorse", rarity = "Uncommon", income = 8, weight = 25, shape = "seahorse", c1 = rgb(255, 145, 45), c2 = rgb(255, 205, 125), c3 = rgb(200, 90, 30) },
	{ name = "Angelfish", rarity = "Uncommon", income = 10, weight = 20, shape = "flat", tall = true, c1 = rgb(245, 245, 235), c2 = rgb(30, 30, 30), c3 = rgb(255, 210, 60) },
	{ name = "Crab", rarity = "Uncommon", income = 12, weight = 15, shape = "crab", c1 = rgb(220, 50, 40), c2 = rgb(255, 145, 120), c3 = rgb(40, 20, 20) },
	{ name = "Starfish", rarity = "Uncommon", income = 14, weight = 10, shape = "star", faceOn = true, c1 = rgb(255, 110, 150), c2 = rgb(255, 205, 215), c3 = rgb(200, 60, 100) },
	-- Rare
	{ name = "Octopus", rarity = "Rare", income = 30, weight = 30, shape = "octopus", c1 = rgb(150, 70, 205), c2 = rgb(220, 160, 255), c3 = rgb(255, 255, 255) },
	{ name = "Lionfish", rarity = "Rare", income = 38, weight = 25, shape = "fish", spiky = true, c1 = rgb(205, 45, 40), c2 = rgb(255, 240, 230), c3 = rgb(120, 20, 20), stripes = 4 },
	{ name = "Sea Turtle", rarity = "Rare", income = 45, weight = 20, shape = "turtle", c1 = rgb(60, 140, 70), c2 = rgb(175, 205, 125), c3 = rgb(110, 80, 40) },
	{ name = "Jellyfish", rarity = "Rare", income = 55, weight = 15, shape = "jelly", c1 = rgb(255, 120, 220), c2 = rgb(255, 200, 245), c3 = rgb(255, 255, 255) },
	{ name = "Swordfish", rarity = "Rare", income = 65, weight = 10, shape = "fish", long = true, sword = true, c1 = rgb(40, 80, 170), c2 = rgb(205, 215, 235), c3 = rgb(25, 45, 110), scale = 1.2 },
	-- Epic
	{ name = "Manta Ray", rarity = "Epic", income = 150, weight = 30, shape = "ray", c1 = rgb(30, 40, 85), c2 = rgb(240, 240, 245), c3 = rgb(80, 100, 160), scale = 1.2 },
	{ name = "Hammerhead", sprite = "Hammerhead Shark", rarity = "Epic", income = 190, weight = 25, shape = "shark", hammer = true, c1 = rgb(120, 130, 145), c2 = rgb(235, 235, 240), c3 = rgb(25, 25, 25), scale = 1.2 },
	{ name = "Electric Eel", rarity = "Epic", income = 230, weight = 25, shape = "eel", c1 = rgb(40, 40, 45), c2 = rgb(255, 240, 0), c3 = rgb(130, 255, 255) },
	{ name = "Narwhal", rarity = "Epic", income = 280, weight = 20, shape = "whale", horn = true, c1 = rgb(200, 212, 225), c2 = rgb(120, 130, 155), c3 = rgb(255, 250, 230), scale = 1.1 },
	-- Legendary
	{ name = "Anglerfish", rarity = "Legendary", income = 800, weight = 30, shape = "angler", c1 = rgb(45, 32, 65), c2 = rgb(0, 255, 200), c3 = rgb(240, 240, 240) },
	{ name = "Giant Squid", rarity = "Legendary", income = 1000, weight = 25, shape = "octopus", squid = true, c1 = rgb(205, 50, 50), c2 = rgb(255, 150, 130), c3 = rgb(255, 255, 255), scale = 1.2 },
	{ name = "Orca", rarity = "Legendary", income = 1300, weight = 25, shape = "whale", orca = true, c1 = rgb(20, 20, 25), c2 = rgb(245, 245, 245), c3 = rgb(245, 245, 245), scale = 1.25 },
	{ name = "Axolotl Royale", rarity = "Legendary", income = 1600, weight = 20, shape = "axolotl", c1 = rgb(255, 165, 195), c2 = rgb(230, 60, 115), c3 = rgb(255, 200, 40) },
	-- Mythic
	{ name = "Kraken", rarity = "Mythic", income = 5000, weight = 40, shape = "octopus", kraken = true, c1 = rgb(65, 20, 95), c2 = rgb(0, 255, 150), c3 = rgb(160, 90, 210), scale = 1.5 },
	{ name = "Leviathan", rarity = "Mythic", income = 6500, weight = 35, shape = "serpent", c1 = rgb(0, 150, 160), c2 = rgb(0, 255, 230), c3 = rgb(0, 80, 90), scale = 1.3 },
	{ name = "Koi Dragon", rarity = "Mythic", income = 8000, weight = 25, shape = "serpent", dragon = true, c1 = rgb(248, 248, 248), c2 = rgb(230, 40, 40), c3 = rgb(255, 200, 40), scale = 1.3 },
	-- Secret
	{ name = "Megalodon", sprite = "Great White Shark", rarity = "Secret", income = 25000, weight = 60, shape = "shark", mega = true, c1 = rgb(50, 55, 68), c2 = rgb(205, 205, 215), c3 = rgb(255, 30, 30), scale = 1.8 },
	{ name = "Crystal Whale", rarity = "Secret", income = 40000, weight = 40, shape = "whale", crystal = true, c1 = rgb(150, 230, 255), c2 = rgb(220, 250, 255), c3 = rgb(255, 255, 255), scale = 1.6 },
	{ name = "Chronosail", rarity = "Secret", income = 45000, weight = 8, sprite = "Swordfish", c1 = rgb(14, 84, 92), c2 = rgb(224, 128, 84), c3 = rgb(255, 110, 120), scale = 1.65 },

	-- World 2: Cosmic Depths
	{ name = "Star Guppy", world = 2, rarity = "Common", income = 40, weight = 10, c1 = rgb(60, 40, 140), c2 = rgb(255, 240, 120), c3 = rgb(255, 120, 255) },
	{ name = "Comet Minnow", world = 2, rarity = "Uncommon", income = 250, weight = 10, c1 = rgb(120, 200, 255), c2 = rgb(255, 255, 255), c3 = rgb(80, 140, 255) },
	{ name = "Nebula Jelly", world = 2, rarity = "Rare", income = 1200, weight = 10, c1 = rgb(200, 90, 255), c2 = rgb(255, 160, 230), c3 = rgb(120, 220, 255) },
	{ name = "Moon Ray", world = 2, rarity = "Epic", income = 5000, weight = 10, c1 = rgb(200, 205, 215), c2 = rgb(250, 250, 255), c3 = rgb(130, 135, 150) },
	{ name = "Saturn Turtle", world = 2, rarity = "Legendary", income = 30000, weight = 10, c1 = rgb(230, 190, 120), c2 = rgb(255, 230, 170), c3 = rgb(180, 120, 255), pal = { R = rgb(190, 130, 255) } },
	{ name = "Galaxy Whale", world = 2, rarity = "Mythic", income = 150000, weight = 10, c1 = rgb(30, 15, 70), c2 = rgb(255, 255, 255), c3 = rgb(255, 100, 220) },
	{ name = "Eye of the Void", world = 2, rarity = "Secret", income = 800000, weight = 10, c1 = rgb(20, 0, 40), c2 = rgb(255, 60, 200), c3 = rgb(255, 230, 80) },

	-- World 3: Dream Rift
	{ name = "Glitch Fish", world = 3, rarity = "Common", income = 600, weight = 10, c1 = rgb(40, 255, 120), c2 = rgb(255, 40, 200), c3 = rgb(40, 200, 255) },
	{ name = "Eyeball Squid", world = 3, rarity = "Uncommon", income = 4000, weight = 10, c1 = rgb(255, 120, 150), c2 = rgb(255, 255, 255), c3 = rgb(120, 40, 60) },
	{ name = "Cube Puffer", world = 3, rarity = "Rare", income = 20000, weight = 10, c1 = rgb(255, 210, 60), c2 = rgb(255, 255, 255), c3 = rgb(255, 120, 40) },
	{ name = "Clockwork Carp", world = 3, rarity = "Epic", income = 90000, weight = 10, c1 = rgb(200, 150, 60), c2 = rgb(250, 230, 160), c3 = rgb(120, 80, 30) },
	{ name = "Mirror Manta", world = 3, rarity = "Legendary", income = 500000, weight = 10, c1 = rgb(210, 230, 245), c2 = rgb(255, 255, 255), c3 = rgb(150, 180, 210) },
	{ name = "Thousand-Eye Angler", world = 3, rarity = "Mythic", income = 2500000, weight = 10, c1 = rgb(90, 20, 60), c2 = rgb(255, 255, 120), c3 = rgb(255, 255, 255) },
	{ name = "The Dreamer", world = 3, rarity = "Secret", income = 15000000, weight = 10, c1 = rgb(250, 245, 255), c2 = rgb(255, 210, 60), c3 = rgb(140, 100, 255) },

	-- Expansion (2026-12): World 1 ocean zones
	{ name = "Neon Tetra", rarity = "Common", income = 1.0, weight = 22, sprite = "Guppy", c1 = rgb(46, 123, 255), c2 = rgb(255, 48, 72), c3 = rgb(159, 246, 255), scale = 0.75 },
	{ name = "Bubble Goby", rarity = "Common", income = 1.0, weight = 21, sprite = "Clownfish", c1 = rgb(242, 210, 122), c2 = rgb(255, 255, 255), c3 = rgb(107, 74, 42), scale = 0.75 },
	{ name = "Pebble Blenny", rarity = "Common", income = 1.0, weight = 20, sprite = "Sardine", c1 = rgb(140, 123, 106), c2 = rgb(217, 203, 176), c3 = rgb(58, 48, 41), scale = 0.75 },
	{ name = "Sunny Minnow", rarity = "Common", income = 1.0, weight = 19, sprite = "Sardine", c1 = rgb(255, 210, 60), c2 = rgb(255, 244, 194), c3 = rgb(255, 138, 32), scale = 0.75 },
	{ name = "Sand Dollar Fish", rarity = "Common", income = 1.0, weight = 19, sprite = "Blue Tang", c1 = rgb(232, 211, 166), c2 = rgb(255, 243, 214), c3 = rgb(184, 148, 102), scale = 0.75 },
	{ name = "Cherry Barb", rarity = "Common", income = 1.5, weight = 18, sprite = "Goldfish", c1 = rgb(232, 58, 58), c2 = rgb(255, 176, 168), c3 = rgb(138, 20, 20), scale = 0.75 },
	{ name = "Zebra Danio", rarity = "Common", income = 1.5, weight = 17, sprite = "Clownfish", c1 = rgb(216, 226, 240), c2 = rgb(30, 42, 74), c3 = rgb(143, 167, 208), scale = 0.75 },
	{ name = "Mudskipper", rarity = "Common", income = 1.5, weight = 16, sprite = "Giant Catfish", c1 = rgb(122, 107, 74), c2 = rgb(201, 185, 138), c3 = rgb(59, 48, 32), scale = 0.75 },
	{ name = "Damselfish", rarity = "Common", income = 1.5, weight = 15, sprite = "Blue Tang", c1 = rgb(32, 80, 208), c2 = rgb(255, 208, 32), c3 = rgb(16, 32, 74), scale = 0.75 },
	{ name = "Glass Shrimp Fry", rarity = "Common", income = 2.0, weight = 14, sprite = "Comet Minnow", c1 = rgb(216, 244, 255), c2 = rgb(255, 255, 255), c3 = rgb(138, 208, 255), scale = 0.75 },
	{ name = "Silver Smelt", rarity = "Common", income = 2.0, weight = 13, sprite = "Sardine", c1 = rgb(200, 210, 220), c2 = rgb(255, 255, 255), c3 = rgb(90, 112, 144), scale = 0.75 },
	{ name = "Lemon Tetra", rarity = "Common", income = 2.0, weight = 13, sprite = "Guppy", c1 = rgb(255, 240, 96), c2 = rgb(255, 255, 255), c3 = rgb(240, 160, 32), scale = 0.75 },
	{ name = "Kelp Perch", rarity = "Common", income = 2.5, weight = 12, sprite = "Goldfish", c1 = rgb(138, 106, 48), c2 = rgb(194, 160, 96), c3 = rgb(63, 90, 32), scale = 0.75 },
	{ name = "Bluegill", rarity = "Common", income = 2.5, weight = 11, sprite = "Blue Tang", c1 = rgb(58, 106, 138), c2 = rgb(255, 154, 48), c3 = rgb(26, 42, 64), scale = 0.75 },
	{ name = "Coral Chromis", rarity = "Common", income = 3.0, weight = 10, sprite = "Guppy", c1 = rgb(64, 208, 160), c2 = rgb(160, 255, 224), c3 = rgb(255, 112, 160), scale = 0.75 },
	{ name = "Hermit Crab", rarity = "Uncommon", income = 5.0, weight = 22, sprite = "Crab", c1 = rgb(224, 112, 64), c2 = rgb(245, 214, 168), c3 = rgb(106, 58, 32), scale = 0.85 },
	{ name = "Boxfish", rarity = "Uncommon", income = 5.5, weight = 21, sprite = "Cube Puffer", c1 = rgb(255, 216, 48), c2 = rgb(42, 42, 42), c3 = rgb(255, 255, 255), scale = 0.85 },
	{ name = "Sea Bunny", rarity = "Uncommon", income = 6.0, weight = 20, sprite = "Blobfish", c1 = rgb(255, 255, 255), c2 = rgb(255, 224, 236), c3 = rgb(32, 32, 32), scale = 0.85 },
	{ name = "Mandarin Dragonet", rarity = "Uncommon", income = 6.5, weight = 19, sprite = "Lionfish", c1 = rgb(42, 96, 224), c2 = rgb(255, 138, 32), c3 = rgb(48, 224, 192), scale = 0.85 },
	{ name = "Candy Shrimp", rarity = "Uncommon", income = 7.0, weight = 18, sprite = "Giant Lobster", c1 = rgb(255, 111, 168), c2 = rgb(255, 255, 255), c3 = rgb(255, 45, 106), scale = 0.85 },
	{ name = "Butterflyfish", rarity = "Uncommon", income = 7.5, weight = 17, sprite = "Angelfish", c1 = rgb(255, 224, 64), c2 = rgb(255, 255, 255), c3 = rgb(32, 32, 32), scale = 0.85 },
	{ name = "Porcupinefish", rarity = "Uncommon", income = 8.0, weight = 16, sprite = "Pufferfish", c1 = rgb(200, 176, 128), c2 = rgb(255, 246, 220), c3 = rgb(106, 74, 32), scale = 0.85 },
	{ name = "Banded Sea Snake", rarity = "Uncommon", income = 8.5, weight = 15, sprite = "Electric Eel", c1 = rgb(240, 240, 240), c2 = rgb(32, 32, 32), c3 = rgb(58, 106, 160), scale = 0.85 },
	{ name = "Moon Jelly", rarity = "Uncommon", income = 9.5, weight = 14, sprite = "Jellyfish", c1 = rgb(200, 224, 255), c2 = rgb(240, 248, 255), c3 = rgb(154, 184, 255), scale = 0.85 },
	{ name = "Cushion Star", rarity = "Uncommon", income = 10, weight = 13, sprite = "Starfish", c1 = rgb(255, 154, 48), c2 = rgb(255, 208, 138), c3 = rgb(192, 80, 16), scale = 0.85 },
	{ name = "Sea Urchin Puff", rarity = "Uncommon", income = 11, weight = 12, sprite = "Pufferfish", c1 = rgb(74, 32, 96), c2 = rgb(176, 112, 224), c3 = rgb(26, 10, 32), scale = 0.85 },
	{ name = "Leafy Seahorse", rarity = "Uncommon", income = 12, weight = 11, sprite = "Seahorse", c1 = rgb(154, 192, 64), c2 = rgb(224, 240, 144), c3 = rgb(90, 122, 32), scale = 0.85 },
	{ name = "Flounder", rarity = "Uncommon", income = 13, weight = 10, sprite = "Giant Stingray", c1 = rgb(176, 154, 112), c2 = rgb(230, 216, 184), c3 = rgb(90, 74, 48), scale = 0.85 },
	{ name = "Cuttlefish", rarity = "Rare", income = 25, weight = 22, sprite = "Giant Cuttlefish", c1 = rgb(192, 138, 96), c2 = rgb(242, 216, 176), c3 = rgb(106, 58, 80), scale = 0.95 },
	{ name = "Mimic Octopus", rarity = "Rare", income = 27, weight = 21, sprite = "Octopus", c1 = rgb(200, 160, 96), c2 = rgb(255, 240, 208), c3 = rgb(58, 42, 32), scale = 0.95 },
	{ name = "Spiny Lobster", rarity = "Rare", income = 30, weight = 20, sprite = "Giant Lobster", c1 = rgb(192, 64, 32), c2 = rgb(240, 160, 96), c3 = rgb(58, 16, 16), scale = 0.95 },
	{ name = "Gumdrop Jelly", rarity = "Rare", income = 33, weight = 18, sprite = "Jellyfish", c1 = rgb(255, 90, 160), c2 = rgb(255, 208, 240), c3 = rgb(154, 255, 218), scale = 0.95 },
	{ name = "Parrotfish", rarity = "Rare", income = 35, weight = 17, sprite = "Giant Grouper", c1 = rgb(48, 192, 160), c2 = rgb(255, 128, 192), c3 = rgb(26, 106, 128), scale = 0.95 },
	{ name = "Moray Eel", rarity = "Rare", income = 39, weight = 16, sprite = "Moray Eel", c1 = rgb(90, 122, 48), c2 = rgb(200, 216, 112), c3 = rgb(42, 58, 16), scale = 0.95 },
	{ name = "Stingray", rarity = "Rare", income = 42, weight = 15, sprite = "Giant Stingray", c1 = rgb(106, 90, 80), c2 = rgb(232, 221, 208), c3 = rgb(42, 36, 32), scale = 0.95 },
	{ name = "Triggerfish", rarity = "Rare", income = 46, weight = 14, sprite = "Blue Tang", c1 = rgb(58, 58, 80), c2 = rgb(255, 224, 64), c3 = rgb(64, 208, 255), scale = 0.95 },
	{ name = "Blue-Ringed Octopus", rarity = "Rare", income = 50, weight = 12, sprite = "Octopus", c1 = rgb(232, 200, 96), c2 = rgb(255, 240, 176), c3 = rgb(32, 80, 255), scale = 0.95 },
	{ name = "Barracuda", rarity = "Rare", income = 55, weight = 11, sprite = "Swordfish", c1 = rgb(144, 160, 176), c2 = rgb(224, 232, 240), c3 = rgb(42, 58, 74), scale = 0.95 },
	{ name = "Spotted Boxfish", rarity = "Rare", income = 60, weight = 10, sprite = "Cube Puffer", c1 = rgb(42, 58, 106), c2 = rgb(255, 255, 255), c3 = rgb(255, 208, 48), scale = 0.95 },
	{ name = "Ocean Sunfish", rarity = "Epic", income = 120, weight = 22, sprite = "Blobfish", c1 = rgb(154, 168, 184), c2 = rgb(224, 232, 240), c3 = rgb(90, 106, 128), scale = 1.05 },
	{ name = "Sawfish", rarity = "Epic", income = 130, weight = 21, sprite = "Hammerhead Shark", c1 = rgb(176, 160, 128), c2 = rgb(240, 230, 208), c3 = rgb(90, 74, 48), scale = 1.05 },
	{ name = "Beluga", rarity = "Epic", income = 140, weight = 19, sprite = "Orca", c1 = rgb(242, 246, 250), c2 = rgb(255, 255, 255), c3 = rgb(176, 192, 208), scale = 1.05 },
	{ name = "Crystal Crab", rarity = "Epic", income = 160, weight = 18, sprite = "Coconut Crab", c1 = rgb(154, 232, 255), c2 = rgb(224, 250, 255), c3 = rgb(255, 255, 255), scale = 1.05 },
	{ name = "Frilled Shark", rarity = "Epic", income = 170, weight = 17, sprite = "Goblin Shark", c1 = rgb(74, 58, 58), c2 = rgb(154, 128, 112), c3 = rgb(255, 96, 96), scale = 1.05 },
	{ name = "Tiger Shark", rarity = "Epic", income = 180, weight = 15, sprite = "Tiger Shark", c1 = rgb(122, 128, 144), c2 = rgb(230, 232, 238), c3 = rgb(42, 42, 48), scale = 1.05 },
	{ name = "Wolf Eel", rarity = "Epic", income = 200, weight = 14, sprite = "Wolf Eel", c1 = rgb(122, 122, 128), c2 = rgb(200, 200, 208), c3 = rgb(58, 58, 64), scale = 1.05 },
	{ name = "Electric Ray", rarity = "Epic", income = 220, weight = 13, sprite = "Electric Ray", c1 = rgb(216, 176, 112), c2 = rgb(255, 240, 200), c3 = rgb(255, 224, 64), scale = 1.05 },
	{ name = "Dumbo Octopus", rarity = "Epic", income = 240, weight = 11, sprite = "Octopus", c1 = rgb(255, 154, 186), c2 = rgb(255, 224, 236), c3 = rgb(192, 74, 112), scale = 1.05 },
	{ name = "Giant Grouper", rarity = "Epic", income = 260, weight = 10, sprite = "Giant Grouper", c1 = rgb(122, 106, 64), c2 = rgb(200, 184, 128), c3 = rgb(58, 48, 32), scale = 1.05 },
	{ name = "Oarfish", rarity = "Legendary", income = 650, weight = 22, sprite = "Oarfish", c1 = rgb(216, 224, 234), c2 = rgb(255, 48, 64), c3 = rgb(138, 154, 176), scale = 1.2 },
	{ name = "Coelacanth", rarity = "Legendary", income = 730, weight = 20, sprite = "Giant Grouper", c1 = rgb(42, 74, 128), c2 = rgb(224, 232, 255), c3 = rgb(138, 176, 224), scale = 1.2 },
	{ name = "Whale Shark", rarity = "Legendary", income = 830, weight = 19, sprite = "Basking Shark", c1 = rgb(42, 74, 112), c2 = rgb(240, 244, 255), c3 = rgb(220, 232, 255), scale = 1.2 },
	{ name = "Lava Eel", rarity = "Legendary", income = 930, weight = 17, sprite = "Gulper Eel", c1 = rgb(58, 10, 0), c2 = rgb(255, 106, 16), c3 = rgb(255, 208, 64), scale = 1.2 },
	{ name = "Ghost Shark", rarity = "Legendary", income = 1000, weight = 15, sprite = "Goblin Shark", c1 = rgb(220, 230, 240), c2 = rgb(255, 255, 255), c3 = rgb(128, 224, 255), scale = 1.2 },
	{ name = "Barreleye", rarity = "Legendary", income = 1200, weight = 13, sprite = "Barreleye Fish", c1 = rgb(42, 58, 64), c2 = rgb(154, 255, 224), c3 = rgb(255, 255, 255), scale = 1.2 },
	{ name = "Spider Crab King", rarity = "Legendary", income = 1300, weight = 12, sprite = "Japanese Spider Crab", c1 = rgb(224, 106, 48), c2 = rgb(255, 192, 144), c3 = rgb(90, 26, 10), scale = 1.2 },
	{ name = "Golden Arowana", rarity = "Legendary", income = 1500, weight = 10, sprite = "Swordfish", c1 = rgb(255, 200, 48), c2 = rgb(255, 240, 160), c3 = rgb(200, 138, 16), scale = 1.2 },
	{ name = "Hydra Serpent", rarity = "Mythic", income = 4000, weight = 22, sprite = "Leviathan", c1 = rgb(42, 122, 64), c2 = rgb(144, 255, 96), c3 = rgb(16, 48, 26), scale = 1.35 },
	{ name = "Coral Golem", rarity = "Mythic", income = 4300, weight = 20, sprite = "Giant Isopod", c1 = rgb(255, 106, 128), c2 = rgb(255, 208, 160), c3 = rgb(48, 224, 192), scale = 1.35 },
	{ name = "Thunder Ray", rarity = "Mythic", income = 4700, weight = 19, sprite = "Electric Ray", c1 = rgb(26, 42, 90), c2 = rgb(255, 240, 64), c3 = rgb(128, 240, 255), scale = 1.35 },
	{ name = "Tidal Phoenix Fish", rarity = "Mythic", income = 5100, weight = 18, sprite = "Koi Dragon", c1 = rgb(255, 90, 32), c2 = rgb(255, 208, 64), c3 = rgb(255, 255, 255), scale = 1.35 },
	{ name = "Sea Unicorn", rarity = "Mythic", income = 5500, weight = 16, sprite = "Narwhal", c1 = rgb(255, 240, 255), c2 = rgb(255, 144, 224), c3 = rgb(144, 224, 255), scale = 1.35 },
	{ name = "Abyssal Dragonfish", rarity = "Mythic", income = 5900, weight = 14, sprite = "Dragonfish", c1 = rgb(26, 10, 42), c2 = rgb(255, 48, 128), c3 = rgb(255, 224, 240), scale = 1.35 },
	{ name = "Storm Kraken", rarity = "Mythic", income = 6400, weight = 13, sprite = "Kraken", c1 = rgb(42, 58, 90), c2 = rgb(128, 240, 255), c3 = rgb(255, 255, 255), scale = 1.35 },
	{ name = "Jade Leviathan", rarity = "Mythic", income = 6900, weight = 12, sprite = "Leviathan", c1 = rgb(26, 138, 96), c2 = rgb(192, 255, 208), c3 = rgb(255, 208, 64), scale = 1.35 },
	{ name = "Bone Shark", rarity = "Mythic", income = 7500, weight = 10, sprite = "Bull Shark", c1 = rgb(232, 224, 208), c2 = rgb(255, 255, 255), c3 = rgb(255, 48, 48), scale = 1.35 },
	{ name = "Abyssal Titan", rarity = "Secret", income = 18000, weight = 22, sprite = "Megamouth Shark", c1 = rgb(16, 10, 32), c2 = rgb(128, 64, 255), c3 = rgb(255, 64, 192), scale = 1.55 },
	{ name = "Rainbow Leviathan", rarity = "Secret", income = 21000, weight = 20, sprite = "Koi Dragon", c1 = rgb(255, 74, 154), c2 = rgb(64, 224, 255), c3 = rgb(255, 224, 64), scale = 1.55 },
	{ name = "Nessie", rarity = "Secret", income = 24000, weight = 17, sprite = "Loch Ness Monster", c1 = rgb(58, 106, 80), c2 = rgb(160, 208, 160), c3 = rgb(32, 48, 42), scale = 1.55 },
	{ name = "Sunken Sun Turtle", rarity = "Secret", income = 27000, weight = 15, sprite = "Sea Turtle", c1 = rgb(255, 176, 32), c2 = rgb(255, 240, 160), c3 = rgb(255, 90, 16), scale = 1.55 },
	{ name = "Phantom Megalodon", rarity = "Secret", income = 31000, weight = 12, sprite = "Great White Shark", c1 = rgb(192, 232, 255), c2 = rgb(255, 255, 255), c3 = rgb(64, 240, 255), scale = 1.55 },
	{ name = "Golden Kraken", rarity = "Secret", income = 36000, weight = 10, sprite = "Kraken", c1 = rgb(232, 176, 32), c2 = rgb(255, 240, 160), c3 = rgb(255, 255, 255), scale = 1.55 },
	{ name = "Vampire Squid", rarity = "Epic", income = 250, weight = 12, sprite = "Eyeball Squid", c1 = rgb(122, 30, 46), c2 = rgb(42, 16, 32), c3 = rgb(111, 216, 240), scale = 1.05 },
	{ name = "Mermaid Manatee", rarity = "Legendary", income = 1400, weight = 11, sprite = "Orca", c1 = rgb(159, 167, 180), c2 = rgb(255, 107, 74), c3 = rgb(47, 196, 168), scale = 1.2 },
	{ name = "Surf Stallion", rarity = "Mythic", income = 7200, weight = 12, sprite = "Narwhal", c1 = rgb(44, 143, 214), c2 = rgb(245, 252, 255), c3 = rgb(127, 232, 224), scale = 1.35 },
	{ name = "Lighthouse Angler", rarity = "Secret", income = 42000, weight = 10, sprite = "Anglerfish", c1 = rgb(47, 72, 88), c2 = rgb(229, 72, 59), c3 = rgb(255, 226, 138), scale = 1.55 },
	-- Expansion: Cosmic Depths
	{ name = "Meteor Minnow", world = 2, rarity = "Common", income = 24, weight = 22, sprite = "Comet Minnow", c1 = rgb(255, 122, 48), c2 = rgb(255, 224, 160), c3 = rgb(255, 58, 16), scale = 0.85 },
	{ name = "Space Krill", world = 2, rarity = "Common", income = 28, weight = 20, sprite = "Giant Lobster", c1 = rgb(255, 176, 208), c2 = rgb(255, 255, 255), c3 = rgb(255, 96, 160), scale = 0.85 },
	{ name = "Orbit Tetra", world = 2, rarity = "Common", income = 33, weight = 18, sprite = "Star Guppy", c1 = rgb(32, 64, 160), c2 = rgb(128, 240, 255), c3 = rgb(255, 255, 255), scale = 0.85 },
	{ name = "Asteroid Goby", world = 2, rarity = "Common", income = 39, weight = 16, sprite = "Clownfish", c1 = rgb(106, 106, 112), c2 = rgb(176, 176, 184), c3 = rgb(255, 208, 96), scale = 0.85 },
	{ name = "Twinkle Fry", world = 2, rarity = "Common", income = 46, weight = 14, sprite = "Star Guppy", c1 = rgb(255, 224, 96), c2 = rgb(255, 255, 255), c3 = rgb(255, 128, 255), scale = 0.85 },
	{ name = "Plasma Smelt", world = 2, rarity = "Common", income = 54, weight = 12, sprite = "Sardine", c1 = rgb(160, 64, 255), c2 = rgb(255, 192, 255), c3 = rgb(64, 255, 255), scale = 0.85 },
	{ name = "Rocket Sardine", world = 2, rarity = "Common", income = 64, weight = 10, sprite = "Sardine", c1 = rgb(224, 224, 232), c2 = rgb(255, 64, 32), c3 = rgb(255, 208, 64), scale = 0.85 },
	{ name = "Meteor Puffer", world = 2, rarity = "Uncommon", income = 150, weight = 22, sprite = "Pufferfish", c1 = rgb(90, 74, 80), c2 = rgb(255, 122, 48), c3 = rgb(255, 208, 64), scale = 0.95 },
	{ name = "Satellite Crab", world = 2, rarity = "Uncommon", income = 180, weight = 20, sprite = "Crab", c1 = rgb(192, 200, 208), c2 = rgb(64, 160, 255), c3 = rgb(255, 208, 64), scale = 0.95 },
	{ name = "Starlight Seahorse", world = 2, rarity = "Uncommon", income = 220, weight = 17, sprite = "Seahorse", c1 = rgb(48, 64, 160), c2 = rgb(255, 240, 128), c3 = rgb(255, 255, 255), scale = 0.95 },
	{ name = "Lunar Star", world = 2, rarity = "Uncommon", income = 270, weight = 15, sprite = "Starfish", c1 = rgb(216, 216, 224), c2 = rgb(255, 255, 255), c3 = rgb(160, 160, 176), scale = 0.95 },
	{ name = "Quasar Angelfish", world = 2, rarity = "Uncommon", income = 330, weight = 12, sprite = "Angelfish", c1 = rgb(26, 16, 64), c2 = rgb(255, 96, 224), c3 = rgb(128, 240, 255), scale = 0.95 },
	{ name = "Solar Flare Fish", world = 2, rarity = "Uncommon", income = 400, weight = 10, sprite = "Goldfish", c1 = rgb(255, 96, 16), c2 = rgb(255, 224, 96), c3 = rgb(255, 255, 255), scale = 0.95 },
	{ name = "Aurora Seahorse", world = 2, rarity = "Rare", income = 720, weight = 22, sprite = "Seahorse", c1 = rgb(48, 224, 160), c2 = rgb(160, 96, 255), c3 = rgb(255, 255, 255), scale = 1.05 },
	{ name = "Pulsar Squid", world = 2, rarity = "Rare", income = 880, weight = 20, sprite = "Giant Squid", c1 = rgb(42, 16, 96), c2 = rgb(96, 240, 255), c3 = rgb(255, 255, 255), scale = 1.05 },
	{ name = "Comet Ray", world = 2, rarity = "Rare", income = 1100, weight = 17, sprite = "Moon Ray", c1 = rgb(58, 96, 192), c2 = rgb(255, 255, 255), c3 = rgb(128, 224, 255), scale = 1.05 },
	{ name = "Cosmic Lionfish", world = 2, rarity = "Rare", income = 1300, weight = 15, sprite = "Lionfish", c1 = rgb(48, 16, 80), c2 = rgb(255, 128, 255), c3 = rgb(255, 255, 255), scale = 1.05 },
	{ name = "Gravity Eel", world = 2, rarity = "Rare", income = 1600, weight = 12, sprite = "Electric Eel", c1 = rgb(26, 16, 48), c2 = rgb(160, 96, 255), c3 = rgb(255, 255, 255), scale = 1.05 },
	{ name = "Starcrust Turtle", world = 2, rarity = "Rare", income = 1900, weight = 10, sprite = "Sea Turtle", c1 = rgb(58, 42, 96), c2 = rgb(255, 224, 96), c3 = rgb(160, 160, 255), scale = 1.05 },
	{ name = "Black Hole Eel", world = 2, rarity = "Epic", income = 3000, weight = 22, sprite = "Gulper Eel", c1 = rgb(5, 0, 8), c2 = rgb(160, 64, 255), c3 = rgb(255, 64, 192), scale = 1.15 },
	{ name = "Nova Hammerhead", world = 2, rarity = "Epic", income = 3800, weight = 19, sprite = "Hammerhead Shark", c1 = rgb(42, 42, 106), c2 = rgb(255, 208, 64), c3 = rgb(255, 255, 255), scale = 1.15 },
	{ name = "Astro Orca", world = 2, rarity = "Epic", income = 4900, weight = 16, sprite = "Orca", c1 = rgb(16, 16, 48), c2 = rgb(224, 232, 255), c3 = rgb(128, 240, 255), scale = 1.15 },
	{ name = "Supernova Jelly", world = 2, rarity = "Epic", income = 6300, weight = 13, sprite = "Nebula Jelly", c1 = rgb(255, 90, 32), c2 = rgb(255, 224, 96), c3 = rgb(255, 255, 255), scale = 1.15 },
	{ name = "Wormhole Angler", world = 2, rarity = "Epic", income = 8000, weight = 10, sprite = "Anglerfish", c1 = rgb(32, 8, 64), c2 = rgb(255, 64, 255), c3 = rgb(255, 255, 255), scale = 1.15 },
	{ name = "Comet Narwhal", world = 2, rarity = "Legendary", income = 18000, weight = 22, sprite = "Narwhal", c1 = rgb(26, 42, 96), c2 = rgb(128, 240, 255), c3 = rgb(255, 255, 255), scale = 1.3 },
	{ name = "Constellation Manta", world = 2, rarity = "Legendary", income = 25000, weight = 18, sprite = "Manta Ray", c1 = rgb(10, 10, 48), c2 = rgb(255, 255, 255), c3 = rgb(128, 160, 255), scale = 1.3 },
	{ name = "Ringed Planet Puffer", world = 2, rarity = "Legendary", income = 35000, weight = 14, sprite = "Cube Puffer", c1 = rgb(224, 160, 96), c2 = rgb(255, 224, 160), c3 = rgb(160, 96, 255), scale = 1.3 },
	{ name = "Starforged Shark", world = 2, rarity = "Legendary", income = 48000, weight = 10, sprite = "Great White Shark", c1 = rgb(42, 42, 64), c2 = rgb(255, 208, 96), c3 = rgb(255, 96, 32), scale = 1.3 },
	{ name = "Celestial Dragon", world = 2, rarity = "Mythic", income = 90000, weight = 22, sprite = "Koi Dragon", c1 = rgb(16, 16, 64), c2 = rgb(255, 224, 96), c3 = rgb(128, 240, 255), scale = 1.45 },
	{ name = "Solar Leviathan", world = 2, rarity = "Mythic", income = 150000, weight = 16, sprite = "Leviathan", c1 = rgb(255, 138, 16), c2 = rgb(255, 240, 128), c3 = rgb(255, 48, 16), scale = 1.45 },
	{ name = "Star Kraken", world = 2, rarity = "Mythic", income = 240000, weight = 10, sprite = "Kraken", c1 = rgb(32, 10, 64), c2 = rgb(255, 224, 96), c3 = rgb(255, 128, 255), scale = 1.45 },
	{ name = "Big Bang Whale", world = 2, rarity = "Secret", income = 480000, weight = 22, sprite = "Crystal Whale", c1 = rgb(255, 224, 160), c2 = rgb(255, 255, 255), c3 = rgb(255, 96, 192), scale = 1.65 },
	{ name = "Starmaker Ray", world = 2, rarity = "Secret", income = 1300000, weight = 10, sprite = "Mirror Manta", c1 = rgb(42, 16, 96), c2 = rgb(255, 224, 96), c3 = rgb(255, 255, 255), scale = 1.65 },
	{ name = "Moo-Moon Cowfish", world = 2, rarity = "Uncommon", income = 300, weight = 13, sprite = "Cube Puffer", c1 = rgb(245, 243, 255), c2 = rgb(59, 46, 114), c3 = rgb(255, 179, 207), scale = 0.95 },
	{ name = "Spyglass Squid", world = 2, rarity = "Rare", income = 1450, weight = 12, sprite = "Giant Squid", c1 = rgb(201, 143, 62), c2 = rgb(60, 78, 158), c3 = rgb(154, 240, 255), scale = 1.05 },
	{ name = "Eclipse Penguin", world = 2, rarity = "Epic", income = 6800, weight = 12, sprite = "Orca", c1 = rgb(23, 21, 43), c2 = rgb(255, 241, 194), c3 = rgb(255, 158, 61), scale = 1.15 },
	{ name = "Nebula Dancer", world = 2, rarity = "Legendary", income = 41000, weight = 12, sprite = "Blobfish", c1 = rgb(224, 64, 138), c2 = rgb(106, 61, 232), c3 = rgb(255, 196, 107), scale = 1.3 },
	{ name = "Nine-Comet Fox Shark", world = 2, rarity = "Mythic", income = 195000, weight = 12, sprite = "Tiger Shark", c1 = rgb(255, 122, 53), c2 = rgb(255, 243, 224), c3 = rgb(88, 216, 255), scale = 1.45 },
	{ name = "Day and Night Koi", world = 2, rarity = "Secret", income = 1100000, weight = 10, sprite = "Koi Dragon", c1 = rgb(255, 233, 176), c2 = rgb(30, 35, 96), c3 = rgb(255, 154, 60), scale = 1.65 },
	-- Expansion: Dream Rift
	{ name = "Pillow Puffer", world = 3, rarity = "Common", income = 360, weight = 22, sprite = "Pufferfish", c1 = rgb(240, 232, 255), c2 = rgb(255, 255, 255), c3 = rgb(192, 176, 255), scale = 0.95 },
	{ name = "Bubblegum Guppy", world = 3, rarity = "Common", income = 420, weight = 20, sprite = "Guppy", c1 = rgb(255, 144, 192), c2 = rgb(255, 255, 255), c3 = rgb(128, 224, 255), scale = 0.95 },
	{ name = "Sock Fish", world = 3, rarity = "Common", income = 500, weight = 18, sprite = "Sardine", c1 = rgb(255, 96, 96), c2 = rgb(255, 255, 255), c3 = rgb(64, 96, 255), scale = 0.95 },
	{ name = "Doodle Fish", world = 3, rarity = "Common", income = 590, weight = 16, sprite = "Clownfish", c1 = rgb(255, 255, 255), c2 = rgb(32, 32, 32), c3 = rgb(255, 64, 64), scale = 0.95 },
	{ name = "Static Minnow", world = 3, rarity = "Common", income = 690, weight = 14, sprite = "Glitch Fish", c1 = rgb(128, 128, 128), c2 = rgb(255, 255, 255), c3 = rgb(32, 32, 32), scale = 0.95 },
	{ name = "Daydream Tang", world = 3, rarity = "Common", income = 820, weight = 12, sprite = "Blue Tang", c1 = rgb(176, 160, 255), c2 = rgb(255, 255, 255), c3 = rgb(255, 224, 96), scale = 0.95 },
	{ name = "Lullaby Fry", world = 3, rarity = "Common", income = 960, weight = 10, sprite = "Star Guppy", c1 = rgb(160, 192, 255), c2 = rgb(255, 255, 255), c3 = rgb(255, 224, 240), scale = 0.95 },
	{ name = "Melting Clockfish", world = 3, rarity = "Uncommon", income = 2400, weight = 22, sprite = "Clockwork Carp", c1 = rgb(192, 200, 208), c2 = rgb(255, 255, 255), c3 = rgb(255, 96, 160), scale = 1.05 },
	{ name = "Teacup Crab", world = 3, rarity = "Uncommon", income = 2900, weight = 20, sprite = "Crab", c1 = rgb(255, 255, 255), c2 = rgb(128, 192, 255), c3 = rgb(255, 208, 64), scale = 1.05 },
	{ name = "Rubber Ducky Fish", world = 3, rarity = "Uncommon", income = 3600, weight = 17, sprite = "Goldfish", c1 = rgb(255, 224, 48), c2 = rgb(255, 255, 255), c3 = rgb(255, 138, 32), scale = 1.05 },
	{ name = "Paper Starfish", world = 3, rarity = "Uncommon", income = 4300, weight = 15, sprite = "Starfish", c1 = rgb(248, 240, 224), c2 = rgb(255, 255, 255), c3 = rgb(160, 144, 128), scale = 1.05 },
	{ name = "Balloon Octopus", world = 3, rarity = "Uncommon", income = 5300, weight = 12, sprite = "Octopus", c1 = rgb(255, 64, 96), c2 = rgb(255, 160, 176), c3 = rgb(255, 255, 255), scale = 1.05 },
	{ name = "Mismatched Seahorse", world = 3, rarity = "Uncommon", income = 6400, weight = 10, sprite = "Seahorse", c1 = rgb(64, 224, 160), c2 = rgb(255, 96, 224), c3 = rgb(255, 224, 64), scale = 1.05 },
	{ name = "Paper Crane Ray", world = 3, rarity = "Rare", income = 12000, weight = 22, sprite = "Manta Ray", c1 = rgb(248, 248, 240), c2 = rgb(255, 255, 255), c3 = rgb(255, 64, 64), scale = 1.15 },
	{ name = "Upside-Down Shark", world = 3, rarity = "Rare", income = 15000, weight = 20, sprite = "Tiger Shark", c1 = rgb(160, 224, 255), c2 = rgb(255, 255, 255), c3 = rgb(255, 128, 192), scale = 1.15 },
	{ name = "Jelly Lamp", world = 3, rarity = "Rare", income = 18000, weight = 17, sprite = "Jellyfish", c1 = rgb(255, 224, 96), c2 = rgb(255, 248, 192), c3 = rgb(255, 255, 255), scale = 1.15 },
	{ name = "Pixel Squid", world = 3, rarity = "Rare", income = 22000, weight = 15, sprite = "Eyeball Squid", c1 = rgb(64, 255, 128), c2 = rgb(32, 32, 32), c3 = rgb(255, 64, 255), scale = 1.15 },
	{ name = "Marshmallow Turtle", world = 3, rarity = "Rare", income = 26000, weight = 12, sprite = "Sea Turtle", c1 = rgb(255, 240, 248), c2 = rgb(255, 255, 255), c3 = rgb(255, 176, 208), scale = 1.15 },
	{ name = "Echo Eel", world = 3, rarity = "Rare", income = 32000, weight = 10, sprite = "Electric Eel", c1 = rgb(96, 64, 160), c2 = rgb(192, 160, 255), c3 = rgb(255, 255, 255), scale = 1.15 },
	{ name = "Nightmare Angler", world = 3, rarity = "Epic", income = 54000, weight = 22, sprite = "Thousand-Eye Angler", c1 = rgb(32, 0, 16), c2 = rgb(255, 32, 64), c3 = rgb(255, 255, 255), scale = 1.25 },
	{ name = "Kaleidoscope Koi", world = 3, rarity = "Epic", income = 69000, weight = 19, sprite = "Goldfish", c1 = rgb(255, 64, 160), c2 = rgb(64, 255, 224), c3 = rgb(255, 224, 64), scale = 1.25 },
	{ name = "Snoozing Orca", world = 3, rarity = "Epic", income = 88000, weight = 16, sprite = "Orca", c1 = rgb(58, 42, 106), c2 = rgb(224, 216, 255), c3 = rgb(255, 224, 96), scale = 1.25 },
	{ name = "Origami Swordfish", world = 3, rarity = "Epic", income = 110000, weight = 13, sprite = "Swordfish", c1 = rgb(240, 240, 240), c2 = rgb(255, 96, 96), c3 = rgb(64, 96, 255), scale = 1.25 },
	{ name = "Inkblot Octopus", world = 3, rarity = "Epic", income = 140000, weight = 10, sprite = "Octopus", c1 = rgb(16, 16, 16), c2 = rgb(255, 255, 255), c3 = rgb(64, 64, 64), scale = 1.25 },
	{ name = "Hourglass Narwhal", world = 3, rarity = "Legendary", income = 300000, weight = 22, sprite = "Narwhal", c1 = rgb(224, 192, 128), c2 = rgb(255, 240, 192), c3 = rgb(128, 96, 255), scale = 1.4 },
	{ name = "Moonbeam Jelly", world = 3, rarity = "Legendary", income = 420000, weight = 18, sprite = "Nebula Jelly", c1 = rgb(192, 208, 255), c2 = rgb(255, 255, 255), c3 = rgb(255, 224, 96), scale = 1.4 },
	{ name = "Cloud Whale", world = 3, rarity = "Legendary", income = 580000, weight = 14, sprite = "Galaxy Whale", c1 = rgb(240, 244, 255), c2 = rgb(255, 255, 255), c3 = rgb(160, 192, 255), scale = 1.4 },
	{ name = "Prism Puffer", world = 3, rarity = "Legendary", income = 800000, weight = 10, sprite = "Cube Puffer", c1 = rgb(128, 240, 255), c2 = rgb(255, 128, 255), c3 = rgb(255, 255, 255), scale = 1.4 },
	{ name = "Dream Eater Leviathan", world = 3, rarity = "Mythic", income = 1500000, weight = 22, sprite = "Leviathan", c1 = rgb(58, 16, 96), c2 = rgb(255, 96, 224), c3 = rgb(255, 224, 96), scale = 1.55 },
	{ name = "Mirror Kraken", world = 3, rarity = "Mythic", income = 2400000, weight = 16, sprite = "Kraken", c1 = rgb(208, 224, 240), c2 = rgb(255, 255, 255), c3 = rgb(160, 176, 192), scale = 1.55 },
	{ name = "Fever Dream Dragon", world = 3, rarity = "Mythic", income = 4000000, weight = 10, sprite = "Koi Dragon", c1 = rgb(128, 64, 255), c2 = rgb(64, 255, 224), c3 = rgb(255, 64, 128), scale = 1.55 },
	{ name = "The Sleepwalker", world = 3, rarity = "Secret", income = 9000000, weight = 22, sprite = "Eye of the Void", c1 = rgb(240, 232, 255), c2 = rgb(128, 96, 255), c3 = rgb(255, 224, 96), scale = 1.75 },
	{ name = "Endless Serpent", world = 3, rarity = "Secret", income = 24000000, weight = 10, sprite = "Leviathan", c1 = rgb(255, 255, 255), c2 = rgb(255, 224, 96), c3 = rgb(128, 96, 255), scale = 1.75 },
	{ name = "Pop-Pop Turtle", world = 3, rarity = "Uncommon", income = 5000, weight = 13, sprite = "Sea Turtle", c1 = rgb(255, 111, 145), c2 = rgb(255, 209, 102), c3 = rgb(79, 195, 247), scale = 1.05 },
	{ name = "Umbrella Jelly", world = 3, rarity = "Rare", income = 24500, weight = 13, sprite = "Jellyfish", c1 = rgb(232, 69, 60), c2 = rgb(255, 244, 228), c3 = rgb(62, 123, 214), scale = 1.15 },
	{ name = "Merry-Go-Seahorse", world = 3, rarity = "Epic", income = 120000, weight = 12, sprite = "Seahorse", c1 = rgb(255, 242, 246), c2 = rgb(255, 126, 182), c3 = rgb(244, 192, 74), scale = 1.25 },
	{ name = "Storybook Ray", world = 3, rarity = "Legendary", income = 650000, weight = 12, sprite = "Manta Ray", c1 = rgb(178, 58, 72), c2 = rgb(255, 243, 214), c3 = rgb(231, 184, 74), scale = 1.4 },
	{ name = "Rollercoaster Eel", world = 3, rarity = "Mythic", income = 3200000, weight = 12, sprite = "Leviathan", c1 = rgb(255, 79, 154), c2 = rgb(255, 210, 63), c3 = rgb(53, 198, 216), scale = 1.55 },
	{ name = "Under-the-Bed Monster", world = 3, rarity = "Secret", income = 20000000, weight = 10, sprite = "Eye of the Void", c1 = rgb(90, 70, 184), c2 = rgb(243, 166, 208), c3 = rgb(255, 224, 122), scale = 1.75 },
	-- The Lost Dimension (world 4): ancient eggs
	{ name = "Amber Minnow", world = 4, rarity = "Common", income = 90, weight = 22, sprite = "Sardine", c1 = rgb(255, 166, 40), c2 = rgb(255, 220, 120), c3 = rgb(110, 60, 20), scale = 0.95 },
	{ name = "Fern Guppy", world = 4, rarity = "Common", income = 110, weight = 20, sprite = "Guppy", c1 = rgb(96, 170, 70), c2 = rgb(180, 220, 110), c3 = rgb(60, 110, 50), scale = 0.95 },
	{ name = "Snowflake Tetra", world = 4, rarity = "Common", income = 130, weight = 17, sprite = "Blue Tang", c1 = rgb(130, 205, 255), c2 = rgb(245, 252, 255), c3 = rgb(70, 130, 220), scale = 0.95 },
	{ name = "Mosaic Goby", world = 4, rarity = "Common", income = 155, weight = 15, sprite = "Clownfish", c1 = rgb(40, 160, 170), c2 = rgb(255, 214, 110), c3 = rgb(240, 236, 224), scale = 0.95 },
	{ name = "Wisp Fry", world = 4, rarity = "Common", income = 180, weight = 12, sprite = "Star Guppy", c1 = rgb(90, 240, 160), c2 = rgb(210, 255, 230), c3 = rgb(40, 120, 90), scale = 0.95 },
	{ name = "Spark Sardine", world = 4, rarity = "Common", income = 220, weight = 10, sprite = "Sardine", c1 = rgb(60, 80, 160), c2 = rgb(255, 226, 60), c3 = rgb(120, 190, 255), scale = 0.95 },
	{ name = "Trilobite Pup", world = 4, rarity = "Uncommon", income = 600, weight = 22, sprite = "Crab", c1 = rgb(150, 110, 70), c2 = rgb(214, 176, 120), c3 = rgb(70, 48, 34), scale = 1.05 },
	{ name = "Penguin Puffer", world = 4, rarity = "Uncommon", income = 750, weight = 19, sprite = "Pufferfish", c1 = rgb(44, 56, 84), c2 = rgb(250, 250, 250), c3 = rgb(255, 160, 50), scale = 1.05 },
	{ name = "Vase Hermit", world = 4, rarity = "Uncommon", income = 950, weight = 16, sprite = "Crab", c1 = rgb(206, 110, 64), c2 = rgb(40, 36, 44), c3 = rgb(250, 214, 150), scale = 1.05 },
	{ name = "Lantern Ghostfish", world = 4, rarity = "Uncommon", income = 1200, weight = 13, sprite = "Anglerfish", c1 = rgb(180, 220, 210), c2 = rgb(90, 255, 160), c3 = rgb(70, 100, 96), scale = 1.05 },
	{ name = "Battery Blowfish", world = 4, rarity = "Uncommon", income = 1500, weight = 10, sprite = "Pufferfish", c1 = rgb(60, 66, 90), c2 = rgb(255, 220, 50), c3 = rgb(200, 110, 60), scale = 1.05 },
	{ name = "Baby Ammonite", world = 4, rarity = "Rare", income = 3000, weight = 22, sprite = "Octopus", c1 = rgb(214, 150, 96), c2 = rgb(250, 220, 170), c3 = rgb(150, 70, 60), scale = 1.15 },
	{ name = "Icicle Seahorse", world = 4, rarity = "Rare", income = 3800, weight = 19, sprite = "Seahorse", c1 = rgb(120, 205, 255), c2 = rgb(235, 250, 255), c3 = rgb(70, 120, 220), scale = 1.15 },
	{ name = "Centurion Crab", world = 4, rarity = "Rare", income = 4700, weight = 16, sprite = "Crab", c1 = rgb(190, 60, 50), c2 = rgb(236, 190, 80), c3 = rgb(120, 30, 34), scale = 1.15 },
	{ name = "Phantom Betta", world = 4, rarity = "Rare", income = 5800, weight = 13, sprite = "Guppy", c1 = rgb(70, 210, 150), c2 = rgb(190, 255, 224), c3 = rgb(40, 90, 84), scale = 1.15 },
	{ name = "Thundercloud Jelly", world = 4, rarity = "Rare", income = 7200, weight = 10, sprite = "Jellyfish", c1 = rgb(90, 100, 140), c2 = rgb(255, 226, 70), c3 = rgb(190, 200, 230), scale = 1.15 },
	{ name = "Fossil Coelacanth", world = 4, rarity = "Epic", income = 13000, weight = 22, sprite = "Blue Tang", c1 = rgb(70, 120, 150), c2 = rgb(196, 176, 140), c3 = rgb(120, 100, 80), scale = 1.25 },
	{ name = "Glacier Axolotl", world = 4, rarity = "Epic", income = 17000, weight = 18, sprite = "Axolotl Royale", c1 = rgb(190, 232, 255), c2 = rgb(90, 190, 255), c3 = rgb(250, 250, 255), scale = 1.25 },
	{ name = "Treasure Chest Turtle", world = 4, rarity = "Epic", income = 22000, weight = 14, sprite = "Sea Turtle", c1 = rgb(140, 90, 50), c2 = rgb(255, 206, 70), c3 = rgb(70, 140, 110), scale = 1.25 },
	{ name = "Stormwing Ray", world = 4, rarity = "Epic", income = 29000, weight = 10, sprite = "Manta Ray", c1 = rgb(48, 58, 112), c2 = rgb(255, 226, 60), c3 = rgb(120, 190, 255), scale = 1.25 },
	{ name = "Frost Dragonet", world = 4, rarity = "Legendary", income = 70000, weight = 22, sprite = "Koi Dragon", c1 = rgb(130, 214, 255), c2 = rgb(245, 252, 255), c3 = rgb(80, 110, 220), scale = 1.4 },
	{ name = "Poseidon's Koi", world = 4, rarity = "Legendary", income = 110000, weight = 16, sprite = "Koi Dragon", c1 = rgb(250, 250, 244), c2 = rgb(255, 200, 60), c3 = rgb(40, 150, 170), scale = 1.4 },
	{ name = "Ghost Galleon Whale", world = 4, rarity = "Legendary", income = 170000, weight = 10, sprite = "Galaxy Whale", c1 = rgb(70, 130, 120), c2 = rgb(120, 255, 180), c3 = rgb(110, 90, 70), scale = 1.4 },
	{ name = "Skeleton Leviathan", world = 4, rarity = "Mythic", income = 380000, weight = 22, sprite = "Leviathan", c1 = rgb(236, 226, 200), c2 = rgb(90, 255, 160), c3 = rgb(120, 110, 96), scale = 1.55 },
	{ name = "Thunder Drake", world = 4, rarity = "Mythic", income = 620000, weight = 16, sprite = "Leviathan", c1 = rgb(50, 60, 120), c2 = rgb(255, 226, 50), c3 = rgb(120, 200, 255), scale = 1.55 },
	{ name = "Atlantean Sea Dragon", world = 4, rarity = "Mythic", income = 1000000, weight = 10, sprite = "Koi Dragon", c1 = rgb(240, 236, 224), c2 = rgb(255, 204, 80), c3 = rgb(40, 170, 180), scale = 1.55 },
	{ name = "Ancient One", world = 4, rarity = "Secret", income = 2200000, weight = 22, sprite = "Sea Turtle", c1 = rgb(70, 120, 90), c2 = rgb(255, 190, 70), c3 = rgb(90, 80, 66), scale = 1.75 },
	{ name = "Egg-Keeper Dragon", world = 4, rarity = "Secret", income = 6000000, weight = 10, sprite = "Koi Dragon", c1 = rgb(50, 150, 110), c2 = rgb(255, 150, 50), c3 = rgb(36, 34, 44), scale = 1.75 },
	{ name = "Eggshell Fry", world = 4, rarity = "Common", income = 140, weight = 16, sprite = "Goldfish", c1 = rgb(143, 214, 160), c2 = rgb(255, 244, 220), c3 = rgb(224, 138, 90), scale = 0.95 },
	{ name = "Snowball Blenny", world = 4, rarity = "Common", income = 200, weight = 13, sprite = "Pufferfish", c1 = rgb(244, 250, 255), c2 = rgb(143, 200, 240), c3 = rgb(242, 138, 58), scale = 0.95 },
	{ name = "Stego Snapper", world = 4, rarity = "Uncommon", income = 700, weight = 16, sprite = "Goldfish", c1 = rgb(111, 168, 79), c2 = rgb(240, 138, 60), c3 = rgb(242, 227, 168), scale = 1.05 },
	{ name = "Foghorn Fish", world = 4, rarity = "Uncommon", income = 1000, weight = 14, sprite = "Goldfish", c1 = rgb(217, 164, 65), c2 = rgb(91, 127, 134), c3 = rgb(233, 245, 238), scale = 1.05 },
	{ name = "Toga Shrimp", world = 4, rarity = "Uncommon", income = 1400, weight = 12, sprite = "Giant Lobster", c1 = rgb(255, 154, 122), c2 = rgb(250, 246, 234), c3 = rgb(138, 95, 192), scale = 1.05 },
	{ name = "Igloo Snail", world = 4, rarity = "Rare", income = 3400, weight = 16, sprite = "Crab", c1 = rgb(234, 246, 255), c2 = rgb(111, 183, 232), c3 = rgb(255, 182, 90), scale = 1.15 },
	{ name = "Champion Discus", world = 4, rarity = "Rare", income = 5200, weight = 14, sprite = "Blue Tang", c1 = rgb(201, 138, 60), c2 = rgb(63, 167, 154), c3 = rgb(255, 230, 160), scale = 1.15 },
	{ name = "Peg-Fin Pirate", world = 4, rarity = "Rare", income = 7700, weight = 11, sprite = "Angelfish", c1 = rgb(35, 181, 143), c2 = rgb(227, 71, 63), c3 = rgb(255, 210, 87), scale = 1.15 },
	{ name = "T-Rex Trout", world = 4, rarity = "Epic", income = 18500, weight = 15, sprite = "Great White Shark", c1 = rgb(194, 86, 47), c2 = rgb(244, 194, 122), c3 = rgb(91, 43, 36), scale = 1.25 },
	{ name = "Storm Drummer", world = 4, rarity = "Epic", income = 31000, weight = 11, sprite = "Octopus", c1 = rgb(75, 79, 168), c2 = rgb(255, 225, 74), c3 = rgb(217, 80, 63), scale = 1.25 },
	{ name = "Woolly Mammoth Whale", world = 4, rarity = "Legendary", income = 90000, weight = 15, sprite = "Orca", c1 = rgb(138, 90, 60), c2 = rgb(234, 223, 203), c3 = rgb(158, 216, 245), scale = 1.4 },
	{ name = "Trojan Seahorse", world = 4, rarity = "Legendary", income = 185000, weight = 10, sprite = "Seahorse", c1 = rgb(181, 122, 66), c2 = rgb(233, 194, 122), c3 = rgb(47, 163, 155), scale = 1.4 },
	{ name = "Sabertooth Sea Lion", world = 4, rarity = "Mythic", income = 920000, weight = 12, sprite = "Orca", c1 = rgb(224, 169, 78), c2 = rgb(247, 243, 232), c3 = rgb(95, 200, 245), scale = 1.55 },
	{ name = "Dragonskull King", world = 4, rarity = "Secret", income = 7000000, weight = 9, sprite = "Coconut Crab", c1 = rgb(232, 221, 194), c2 = rgb(201, 58, 44), c3 = rgb(255, 176, 46), scale = 1.75 },
	-- The galactic eggs (egg set 5, Config.eggSet): aliens, robots and living planets
	{ name = "Gloop Fry", world = 5, rarity = "Common", income = 140, weight = 22, sprite = "Glitch Fish", c1 = rgb(130, 240, 40), c2 = rgb(210, 255, 120), c3 = rgb(40, 90, 30), scale = 0.95 },
	{ name = "Jetpack Guppy", world = 5, rarity = "Common", income = 190, weight = 18, sprite = "Guppy", c1 = rgb(255, 140, 60), c2 = rgb(190, 200, 214), c3 = rgb(255, 80, 30), scale = 0.95 },
	{ name = "Tri-Eye Tetra", world = 5, rarity = "Common", income = 240, weight = 14, sprite = "Blue Tang", c1 = rgb(255, 70, 190), c2 = rgb(120, 255, 230), c3 = rgb(80, 30, 140), scale = 0.95 },
	{ name = "Helmet Goldfish", world = 5, rarity = "Uncommon", income = 1000, weight = 20, sprite = "Goldfish", c1 = rgb(255, 150, 40), c2 = rgb(240, 244, 250), c3 = rgb(90, 200, 255), scale = 1.05 },
	{ name = "Martian Crab", world = 5, rarity = "Uncommon", income = 1500, weight = 14, sprite = "Crab", c1 = rgb(224, 60, 50), c2 = rgb(170, 180, 200), c3 = rgb(150, 255, 70), scale = 1.05 },
	{ name = "UFO Flounder", world = 5, rarity = "Rare", income = 4500, weight = 20, sprite = "Star Guppy", c1 = rgb(170, 180, 200), c2 = rgb(150, 255, 70), c3 = rgb(255, 70, 200), scale = 1.15 },
	{ name = "Laser Swordfish", world = 5, rarity = "Rare", income = 6000, weight = 16, sprite = "Swordfish", c1 = rgb(60, 66, 90), c2 = rgb(255, 50, 70), c3 = rgb(190, 200, 220), scale = 1.15 },
	{ name = "Blorp", world = 5, rarity = "Rare", income = 8000, weight = 12, sprite = "Eyeball Squid", c1 = rgb(170, 90, 255), c2 = rgb(255, 190, 240), c3 = rgb(90, 255, 210), scale = 1.15 },
	{ name = "Tiny Planet Puffer", world = 5, rarity = "Epic", income = 20000, weight = 20, sprite = "Pufferfish", c1 = rgb(50, 130, 230), c2 = rgb(90, 200, 90), c3 = rgb(250, 250, 255), scale = 1.25 },
	{ name = "Robo Shark", world = 5, rarity = "Epic", income = 30000, weight = 14, sprite = "Narwhal", c1 = rgb(180, 190, 206), c2 = rgb(80, 230, 255), c3 = rgb(50, 54, 70), scale = 1.25 },
	{ name = "Alien Queen Jelly", world = 5, rarity = "Legendary", income = 110000, weight = 20, sprite = "Jellyfish", c1 = rgb(120, 60, 210), c2 = rgb(110, 255, 220), c3 = rgb(255, 90, 220), scale = 1.4 },
	{ name = "Starship Whale", world = 5, rarity = "Legendary", income = 180000, weight = 14, sprite = "Galaxy Whale", c1 = rgb(210, 216, 230), c2 = rgb(255, 150, 50), c3 = rgb(60, 80, 140), scale = 1.4 },
	{ name = "Galaxy Serpent", world = 5, rarity = "Mythic", income = 600000, weight = 20, sprite = "Leviathan", c1 = rgb(24, 16, 60), c2 = rgb(120, 210, 255), c3 = rgb(255, 200, 90), scale = 1.55 },
	{ name = "Antimatter Dragon", world = 5, rarity = "Mythic", income = 1100000, weight = 12, sprite = "Koi Dragon", c1 = rgb(14, 12, 20), c2 = rgb(245, 245, 255), c3 = rgb(255, 50, 200), scale = 1.55 },
	{ name = "Cosmic Overlord", world = 5, rarity = "Secret", income = 3500000, weight = 20, sprite = "Kraken", c1 = rgb(90, 40, 170), c2 = rgb(110, 255, 220), c3 = rgb(255, 200, 70), scale = 1.75 },
	{ name = "First Star", world = 5, rarity = "Secret", income = 8000000, weight = 9, sprite = "Eye of the Void", c1 = rgb(255, 220, 120), c2 = rgb(255, 255, 240), c3 = rgb(255, 130, 60), scale = 1.75 },
	{ name = "Mooncheese Minnow", world = 5, rarity = "Common", income = 155, weight = 16, sprite = "Sardine", c1 = rgb(255, 210, 74), c2 = rgb(255, 240, 168), c3 = rgb(217, 138, 30), scale = 0.95 },
	{ name = "Spudnik", world = 5, rarity = "Common", income = 175, weight = 15, sprite = "Comet Minnow", c1 = rgb(185, 133, 73), c2 = rgb(230, 196, 138), c3 = rgb(200, 210, 222), scale = 0.95 },
	{ name = "Wi-Fish", world = 5, rarity = "Common", income = 205, weight = 14, sprite = "Sardine", c1 = rgb(244, 247, 251), c2 = rgb(53, 182, 255), c3 = rgb(43, 58, 103), scale = 0.95 },
	{ name = "Toaster Tetra", world = 5, rarity = "Common", income = 255, weight = 12, sprite = "Cube Puffer", c1 = rgb(213, 220, 230), c2 = rgb(232, 165, 82), c3 = rgb(255, 90, 74), scale = 0.95 },
	{ name = "Pickle Jar Alien", world = 5, rarity = "Uncommon", income = 1050, weight = 16, sprite = "Eyeball Squid", c1 = rgb(155, 216, 74), c2 = rgb(216, 246, 255), c3 = rgb(224, 178, 74), scale = 1.05 },
	{ name = "Wingnut Snail", world = 5, rarity = "Uncommon", income = 1200, weight = 15, sprite = "Crab", c1 = rgb(174, 185, 200), c2 = rgb(240, 138, 60), c3 = rgb(90, 100, 120), scale = 1.05 },
	{ name = "Vacuum Catfish", world = 5, rarity = "Uncommon", income = 1350, weight = 14, sprite = "Giant Catfish", c1 = rgb(216, 67, 78), c2 = rgb(242, 211, 75), c3 = rgb(58, 63, 85), scale = 1.05 },
	{ name = "Boing Eel", world = 5, rarity = "Uncommon", income = 1600, weight = 12, sprite = "Electric Eel", c1 = rgb(108, 92, 255), c2 = rgb(255, 122, 217), c3 = rgb(255, 228, 92), scale = 1.05 },
	{ name = "Two-Way Tuna", world = 5, rarity = "Rare", income = 4900, weight = 15, sprite = "Sardine", c1 = rgb(63, 123, 224), c2 = rgb(255, 176, 59), c3 = rgb(234, 243, 255), scale = 1.15 },
	{ name = "Big-Brain Blobfish", world = 5, rarity = "Rare", income = 5700, weight = 14, sprite = "Blobfish", c1 = rgb(242, 167, 181), c2 = rgb(255, 111, 160), c3 = rgb(168, 244, 255), scale = 1.15 },
	{ name = "Rover Lobster", world = 5, rarity = "Rare", income = 6800, weight = 13, sprite = "Giant Lobster", c1 = rgb(233, 237, 243), c2 = rgb(242, 160, 58), c3 = rgb(39, 64, 126), scale = 1.15 },
	{ name = "Disco Jelly", world = 5, rarity = "Rare", income = 8600, weight = 11, sprite = "Jellyfish", c1 = rgb(201, 212, 232), c2 = rgb(255, 79, 200), c3 = rgb(69, 224, 255), scale = 1.15 },
	{ name = "Star-Cracker Otter", world = 5, rarity = "Epic", income = 21500, weight = 16, sprite = "Narwhal", c1 = rgb(46, 42, 107), c2 = rgb(185, 166, 255), c3 = rgb(255, 226, 122), scale = 1.25 },
	{ name = "Arcade Hermit", world = 5, rarity = "Epic", income = 25500, weight = 14, sprite = "Crab", c1 = rgb(255, 79, 123), c2 = rgb(42, 212, 232), c3 = rgb(43, 35, 80), scale = 1.25 },
	{ name = "Solar Sailfish", world = 5, rarity = "Epic", income = 32000, weight = 11, sprite = "Swordfish", c1 = rgb(232, 178, 58), c2 = rgb(42, 62, 140), c3 = rgb(255, 240, 184), scale = 1.25 },
	{ name = "Knockout Shrimp", world = 5, rarity = "Legendary", income = 125000, weight = 16, sprite = "Giant Lobster", c1 = rgb(24, 184, 154), c2 = rgb(255, 86, 48), c3 = rgb(255, 210, 74), scale = 1.4 },
	{ name = "Fake-Out Shark", world = 5, rarity = "Legendary", income = 190000, weight = 12, sprite = "Great White Shark", c1 = rgb(67, 217, 255), c2 = rgb(232, 255, 255), c3 = rgb(255, 138, 60), scale = 1.4 },
	{ name = "Planet Juggler", world = 5, rarity = "Mythic", income = 820000, weight = 14, sprite = "Orca", c1 = rgb(38, 51, 122), c2 = rgb(255, 201, 77), c3 = rgb(242, 108, 167), scale = 1.55 },
	{ name = "Shortcut Eel", world = 5, rarity = "Mythic", income = 1250000, weight = 11, sprite = "Leviathan", c1 = rgb(92, 240, 138), c2 = rgb(28, 35, 80), c3 = rgb(255, 92, 200), scale = 1.55 },
	{ name = "Infinity Nautilus", world = 5, rarity = "Secret", income = 9500000, weight = 8, sprite = "Octopus", c1 = rgb(58, 42, 140), c2 = rgb(255, 198, 90), c3 = rgb(125, 242, 255), scale = 1.75 },
}
for _, f in Config.Fish do
	f.world = f.world or 1
end

Config.FishByName = {} :: { [string]: any }
for _, f in Config.Fish do
	Config.FishByName[f.name] = f
end

-- Chance (0-1) of a given fish hatching from a given clam rarity.
function Config.fishChance(clamRarity: string, fishName: string): number
	local fish = Config.FishByName[fishName]
	local drops = Config.ClamDrops[clamRarity]
	if not fish or not drops then
		return 0
	end
	local total = 0
	for _, w in drops do
		total += w
	end
	local groupWeight = drops[fish.rarity] or 0
	local groupTotal = 0
	for _, f in Config.Fish do
		if f.rarity == fish.rarity and f.world == fish.world then
			groupTotal += f.weight
		end
	end
	return (groupWeight / total) * (fish.weight / groupTotal)
end

---------------------------------------------------------------------------
-- Economy & tuning
---------------------------------------------------------------------------
Config.START_CASH = 100
Config.START_TANKS = 4
Config.MAX_TANKS = 12
Config.HATCHERY_SPOTS = 14 -- 12 bought with cash + 2 with the +2 Hatcheries pass (Config.Store)
Config.MAX_EQUIPPED = 3
Config.CARRY_SLOW = 0.92
Config.MAX_WALKSPEED = 110
Config.SELL_MULT = 20 -- sell value = income/s * this (income already counts rarity, mutation, size)
Config.SELL_CONFIRM_RARITY = "Epic" -- selling one fish this rare or rarer asks to confirm first
Config.OFFLINE_RATE = 0.5
Config.OFFLINE_MAX_SECONDS = 6 * 3600
Config.CLAM_RESPAWN = 40
Config.GLOBAL_RESET = 300
Config.STEP_INTERVAL = 0.35
Config.SHARK_CATCH_DIST = 7
Config.SHARK_DELAY = 1.6 -- seconds a startled guardian takes to wake up (less in deeper areas: Config.chaseRules)

function Config.walkSpeed(speed: number): number
	return math.min(16 + 10 * math.log10(1 + math.max(speed, 0)), Config.MAX_WALKSPEED)
end

function Config.tankCost(tankNumber: number): number
	-- price of unlocking tank #tankNumber (5..12)
	return math.floor(250 * 3 ^ (tankNumber - Config.START_TANKS - 1))
end

-- The Big Tank (one per player, holds the fish that earn cash) and the inventory (fish kept
-- aside, not earning). Both hold more slots as they are upgraded with cash.
Config.BIG_TANK_MAX_LEVEL = 20
Config.INV_MAX_LEVEL = 15
function Config.bigTankCap(level: number): number
	return 6 + (level - 1) * 3
end
function Config.bigTankCost(level: number): number
	-- price of going from `level` to `level + 1`
	return math.floor(400 * 2.4 ^ (level - 1))
end
function Config.invCap(level: number): number
	return 10 + (level - 1) * 5
end
function Config.invCost(level: number): number
	return math.floor(250 * 2.2 ^ (level - 1))
end

function Config.treadmillGain(level: number): number
	return 1.6 ^ (level - 1)
end

function Config.treadmillCost(level: number): number
	-- price to go from `level` to `level + 1`
	return math.floor(100 * 2.4 ^ (level - 1))
end

function Config.escapeGems(streak: number): number
	-- 5 gems, +2 for each escape in a row (up to +20)
	return 5 + 2 * math.clamp(streak - 1, 0, 10)
end

Config.GemShop = {
	{ id = "Luck", name = "Luck Potion", desc = "2x roll luck for 10 min", price = 120, duration = 600 },
	{ id = "Speed", name = "Current Potion", desc = "2x treadmill speed for 10 min", price = 120, duration = 600 },
	{ id = "Repel", name = "Shark Repellent", desc = "Sharks swim 25% slower for 10 min", price = 150, duration = 600 },
	{ id = "HatchRush", name = "Hatch Rush", desc = "Eggs you set while it's active hatch 25% faster (10 min)", price = 150, duration = 600 },
}
Config.HATCH_RUSH_MULT = 0.75
Config.REPEL_MULT = 0.75

---------------------------------------------------------------------------
-- Hatchery tiers + Seashells. Eggs from deeper zones take much longer to hatch unless the
-- player's hatchery tier (one per base, bought with cash, kept through rebirths) is at least
-- that zone's `hatchTier`; then they hatch in their rarity's normal time. Seashells (the
-- in-game name of gems) can speed up or finish a hatch. Eggs with no zone (gifts, old saves)
-- and the tutorial's first egg always hatch at the normal time.
---------------------------------------------------------------------------
Config.Hatchery = {
	MAX_TIER = 7,
	-- zone index (Config.Biomes) -> tier that hatches its eggs at normal speed
	ZoneTier = { 1, 2, 3, 4, 5, 6, 7, 3, 5, 7, 4, 6, 7, 3, 3, 4, 5, 6, 6, 7, 7 },
	-- price of going up to each tier (index = the new tier)
	Cost = { 0, 1500, 12000, 90000, 600000, 3500000, 18000000 },
	-- hatch time when the hatchery is under the zone's tier: minutes by zone tier...
	SlowMinutes = { 0, 5, 12, 25, 45, 75, 120 },
	-- ...times this per egg rarity (so a Secret from the Abyssal Trench takes 4 hours)
	SlowRarity = { Common = 0.6, Uncommon = 0.7, Rare = 0.8, Epic = 1, Legendary = 1.2, Mythic = 1.5, Secret = 2 },
	-- Seashells: Hatch now costs SHELLS_PER_MIN for each minute left (at least 1); Speed up takes
	-- SPEED_UP_SECONDS off for SPEED_UP_SHELLS (same rate, in small steps).
	SHELLS_PER_MIN = 1,
	SPEED_UP_SECONDS = 600,
	SPEED_UP_SHELLS = 10,
	-- Skipping is convenience, like the Fast Hatch pass, so bought Seashells may pay for it
	-- (set false to make skips take earned Seashells only, like potions).
	SKIP_USES_BOUGHT = true,
}

function Config.zoneTier(biome: number?): number
	return if biome then Config.Hatchery.ZoneTier[biome] or 1 else 1
end

-- Seconds a slow (under-tier) egg from this zone takes, before Fast Hatch.
function Config.slowHatch(biome: number, rarity: string): number
	local H = Config.Hatchery
	local minutes = H.SlowMinutes[Config.zoneTier(biome)] or 0
	return math.floor(minutes * 60 * (H.SlowRarity[rarity] or 1))
end

-- Zones each tier hatches at normal speed, e.g. { "Shallow Reef", "Kelp Forest" } for tier 2.
function Config.zonesForTier(tier: number, exact: boolean?): { string }
	local list = {}
	for i, b in Config.Biomes do
		local t = Config.zoneTier(i)
		if (exact and t == tier) or (not exact and t <= tier) then
			table.insert(list, b.name)
		end
	end
	return list
end

function Config.hatchNowCost(secondsLeft: number): number
	return math.max(1, math.ceil(secondsLeft / 60 * Config.Hatchery.SHELLS_PER_MIN))
end

-- Rare Seashell pickups in the sea (server: SeashellService). Every CHECK seconds each zone
-- with no shell out rolls its chance (by depth inside its world) to wash one up.
Config.SeashellPickups = {
	CHECK = 30,
	CHANCE = { 0.015, 0.025, 0.04, 0.055, 0.07, 0.085, 0.1, 0.1 }, -- by zone position in its world
	VALUE = { 1, 1, 2, 2, 2, 3, 3, 3 }, -- Seashells per pickup, by zone position
	LIFETIME = 240, -- seconds before an unclaimed shell washes away
	DAILY_CAP = 25, -- most Seashells one player can pick up per day
}

---------------------------------------------------------------------------
-- Decor Shop (cosmetic only: decor never changes income or Speed). Most items cost cash; the
-- animated or glowing ones cost gems. Ids match shared/DecorModels.luau. Buying puts the item
-- in your Decor storage (no limit); only what's placed is capped (Decor.CAPS).
---------------------------------------------------------------------------
Config.Decor = {
	Prices = {
		-- deck
		TikiTorch = { cash = 750 },
		SurfboardRack = { cash = 2500 },
		FishStatue = { cash = 6000 },
		UmbrellaChair = { cash = 12000 },
		PalmTree = { cash = 20000 },
		RingPool = { cash = 35000 },
		ShellFountain = { gems = 90 }, -- running water
		LanternString = { gems = 120 }, -- glows
		-- Big Tank
		KelpBunch = { cash = 1000 },
		StoneArch = { cash = 3500 },
		TreasureChest = { cash = 8000 },
		CoralCastle = { cash = 15000 },
		ShipwreckBow = { cash = 40000 },
		DiverHelmet = { gems = 60 }, -- bubbles
		BubbleVolcano = { gems = 100 }, -- bubbles
		GlowingAnemone = { gems = 150 }, -- glows
	},
	-- Decor Kit 2 zone sets (place a whole set for its banner on your base sign). Joins Prices
	-- only once its templates are in ReplicatedStorage.DecorTemplates (see below).
	Prices2 = {
		SandcastleKeep = { cash = 9000 },
		GoldHeap = { cash = 18000 },
		RescuePost = { cash = 3000 },
		TideLantern = { gems = 60 },
		BrainCoral = { cash = 5000 },
		StaghornCoral = { cash = 10000 },
		SeaFanTrio = { cash = 22000 },
		GlowJellies = { gems = 120 },
		SunkenCannon = { cash = 30000 },
		AnchorStatue = { cash = 45000 },
		BarrelStack = { cash = 60000 },
		WreckLantern = { gems = 90 },
		TurtleIdol = { gems = 150 },
		AnglerLamp = { gems = 110 },
		CrystalSpire = { gems = 200 },
		SunkenHoard = { gems = 250 },
	},
	FEATURED_COUNT = 3, -- items in the daily Featured row
	FEATURED_OFF = 0.25, -- Featured items are 25% off
	BUY_COOLDOWN = 0.5, -- seconds between purchases
}

do -- Kit 2 is on sale only when its models are in the place (never sell invisible decor)
	local tpl = game:GetService("ReplicatedStorage"):FindFirstChild("DecorTemplates")
	if tpl and tpl:FindFirstChild("DecorSunkenHoard") then
		for id, p in Config.Decor.Prices2 do
			Config.Decor.Prices[id] = p
		end
	end
end

-- Day number used for the Featured row: the same on every server, changes at 00:00 UTC.
function Config.decorDay(t: number?): number
	return math.floor((t or os.time()) / 86400)
end

-- Today's Featured items (ids), picked by a date-seeded shuffle so every server agrees.
function Config.decorFeatured(day: number?): { string }
	local ids = {}
	for id in Config.Decor.Prices do
		table.insert(ids, id)
	end
	table.sort(ids) -- pairs order isn't stable; the shuffle must start from the same list
	local rng = Random.new((day or Config.decorDay()) * 7919 + 13)
	for i = #ids, 2, -1 do
		local j = rng:NextInteger(1, i)
		ids[i], ids[j] = ids[j], ids[i]
	end
	return { table.unpack(ids, 1, Config.Decor.FEATURED_COUNT) }
end

-- Price of an item today: (amount, "cash" | "gems", featured), or nil for an unknown id.
function Config.decorPrice(id: string, day: number?): (number?, string?, boolean)
	local p = Config.Decor.Prices[id]
	if not p then
		return nil, nil, false
	end
	local featured = table.find(Config.decorFeatured(day), id) ~= nil
	local amount = p.cash or p.gems
	local currency = if p.cash then "cash" else "gems"
	if featured then
		amount = math.floor(amount * (1 - Config.Decor.FEATURED_OFF))
	end
	return amount, currency, featured
end

-- Big Tank skins (cosmetic only; models in shared/TankSkins.luau). Bamboo Hut is free, boss
-- trophies are only won in the Boss Lagoon (no price = can't be bought). `Shine` is the flex
-- level shown on the base sign and the Fanciest Tank board.
Config.TankSkins = {
	DEFAULT = "BambooHut",
	Order = { "BambooHut", "CoralReef", "PirateGalleon", "SunsetGlass", "CrystalCavern", "AbyssRune", "GoldenThrone", "ClamjawWreck", "MatriarchLantern", "TidewyrmStorm", "MoonlitPearl", "AuroraJelly", "SunsetKoi" },
	Prices = {
		CoralReef = { cash = 100000 },
		PirateGalleon = { cash = 500000 },
		SunsetGlass = { cash = 2000000 },
		CrystalCavern = { gems = 300 },
		AbyssRune = { gems = 600 },
		GoldenThrone = { gems = 1200 },
	},
	Shine = { BambooHut = 0, CoralReef = 1, PirateGalleon = 2, SunsetGlass = 3, CrystalCavern = 4, AbyssRune = 5, GoldenThrone = 6, ClamjawWreck = 7, MatriarchLantern = 8, TidewyrmStorm = 9, MoonlitPearl = 4, AuroraJelly = 5, SunsetKoi = 6 }, -- last 3: Tide Glass Skins pass
	COOLDOWN = 0.5, -- seconds between skin buys / switches
}

---------------------------------------------------------------------------
-- Boats (boats chat, 2026-12-04). You sail the ocean in your own little sub and grab eggs with a
-- claw. Subs cruise underwater a few studs above the sea floor (the user wants players to see the
-- reefs on the way), following the slopes on their own: the stick only steers. Speed is boat speed (Config.walkSpeed curve, same guardSpeed balance as
-- before). The hull is picked by Speed: each tier starts at a world-1 area's recSpeed, so a new
-- boat means you can now outrun that area's guardians. Models: ServerStorage.BoatKit (shared/BoatKit).
---------------------------------------------------------------------------
Config.Boats = {
	Tiers = {
		{ id = "Raft", name = "Driftwood Raft", speed = 0 },
		{ id = "Dinghy", name = "Coral Dinghy", speed = 150 },
		{ id = "Skiff", name = "Lagoon Skiff", speed = 1500 },
		{ id = "Speedboat", name = "Sunset Speedboat", speed = 15000 },
		{ id = "Hydrofoil", name = "Hydrofoil", speed = 150000 },
		{ id = "JetBoat", name = "Twin Jet Boat", speed = 600000 },
		{ id = "StormCruiser", name = "Storm Cruiser", speed = 2500000 },
	},
	TURN_RATE = 2.6, -- radians per second at full stick
	ACCEL = 2.2, -- how fast the boat reaches the speed you steer for (per second)
	GRAB_RADIUS = 7, -- studs (flat) from the boat's centre to an egg the claw can reach
	CLAW_TIME = 1.2, -- seconds for the claw to drop and come back up
	CRUISE = 6, -- how high the sub's centre holds above the sea floor until you rise or dive
	MIN_CLEAR = 2.5, -- diving: the sub's centre never goes closer to the floor than this
	SURFACE_GAP = 2.5, -- rising: always at least this far under the water surface
	DIVE_SPEED = 16, -- studs per second up or down while you hold rise / dive
	GRAB_HEIGHT = 14, -- the claw reaches eggs at most this far below (or above) the sub
	EMBARK = 4, -- walk this far past the safe line into the sea and your boat appears
	DOCK = 1, -- sail to within this of the safe line and you hop out onto the beach
	TUTORIAL_GUARD = 0.66, -- the tutorial egg's guardian swims at this fraction of its speed
	TUTORIAL_DELAY = 1.5, -- ...and wakes up this much later
}

function Config.boatTier(speed: number): number
	local tier = 1
	for i, t in Config.Boats.Tiers do
		if speed >= t.speed then
			tier = i
		end
	end
	return tier
end

Config.CAVE_HEIGHT = 30 -- a cave area's rock roof hangs this far above its floor (Map/Terrain, Map/Reefs)
local ROOF_GAP = 6 -- in a cave a sub's centre stays at least this far under the roof
local CAVE_MARGIN = 12 -- this close to a cave mouth already counts as inside, so the sub dips before the rock

-- The highest a sub's centre may go at this Z: just under the water surface, or under the rock roof in a cave.
function Config.subTopAt(z: number): number
	local top = Config.WATER_Y - Config.Boats.SURFACE_GAP
	for _, b in Config.Biomes do
		if b.cave and z < b.zStart + CAVE_MARGIN and z > b.zEnd - CAVE_MARGIN then
			top = math.min(top, b.floorY + Config.CAVE_HEIGHT - ROOF_GAP)
		end
	end
	return top
end

-- Boat skins: recolour the boat's Hull / Trim / Accent parts. Cosmetic only, never faster.
-- `price` = { cash = n } or { gems = n } (Seashells); `pass` = only with that Robux pass.
Config.BoatSkins = {
	DEFAULT = "Classic",
	Order = { "Classic", "SunsetStripe", "SeaGlass", "CoralCandy", "PearlShell", "SunriseCaptain", "NeonLagoon", "GoldenGalleon" },
	Defs = {
		Classic = { name = "Classic", desc = "Each boat's own paint" },
		SunsetStripe = { name = "Sunset Stripe", price = { cash = 25000 }, Hull = rgb(255, 176, 92), Trim = rgb(255, 104, 120), Accent = rgb(250, 236, 210) },
		SeaGlass = { name = "Sea Glass", price = { cash = 400000 }, Hull = rgb(130, 225, 205), Trim = rgb(250, 250, 246), Accent = rgb(40, 180, 175), HullMaterial = "Glass" },
		CoralCandy = { name = "Coral Candy", price = { gems = 150 }, Hull = rgb(255, 150, 190), Trim = rgb(255, 235, 245), Accent = rgb(120, 220, 255) },
		PearlShell = { name = "Pearl Shell", price = { gems = 450 }, Hull = rgb(245, 238, 250), Trim = rgb(215, 190, 255), Accent = rgb(255, 210, 120), HullMaterial = "Foil" },
		SunriseCaptain = { name = "Sunrise Captain", pass = "StarterPack", Hull = rgb(255, 128, 88), Trim = rgb(255, 222, 120), Accent = rgb(90, 215, 235), TrimMaterial = "Neon" },
		NeonLagoon = { name = "Neon Lagoon", pass = "BoatSkins", Hull = rgb(30, 28, 60), Trim = rgb(90, 255, 220), Accent = rgb(255, 90, 200), TrimMaterial = "Neon", AccentMaterial = "Neon" },
		GoldenGalleon = { name = "Golden Galleon", pass = "BoatSkins", Hull = rgb(120, 70, 40), Trim = rgb(255, 205, 70), Accent = rgb(255, 245, 200), TrimMaterial = "Metal" },
	},
	COOLDOWN = 0.5,
}

---------------------------------------------------------------------------
-- Robux store (store chat; design + fairness notes in the Brain: 20 Plans/Game passes.md).
-- Cosmetic or convenience only: nothing sold changes Speed, guardians, eggs per trip or the Big
-- Tank. id = 0 means "not created on the Creator Dashboard yet": the store shows it as coming
-- soon and never prompts a purchase. Prices are what to set on the dashboard (shown in the panel).
---------------------------------------------------------------------------
Config.Store = {
	PassOrder = { "StarterPack", "VIP", "FastHatch", "AutoCollect", "ExtraHatcheries", "BigBackpack", "Radio", "Emotes", "TideSkins", "SunsetDecor", "BoatSkins" },
	Passes = {
		StarterPack = { id = 2134284267, price = 99, name = "Starter Pack", desc = "400 Seashells and the Sunrise Captain boat skin", gems = 400 }, -- the shells come once (profile.passGifts)
		VIP = { id = 2110611227, price = 249, name = "VIP", desc = "VIP chat tag, gold base sign, the VIP Cabana in Shell Square and +10% cash" },
		FastHatch = { id = 2110241307, price = 149, name = "Fast Hatch", desc = "Eggs hatch 2x faster" },
		AutoCollect = { id = 2109486283, price = 199, name = "Auto-Collect", desc = "Your cash collects itself, no walk to the pad" },
		ExtraHatcheries = { id = 2111299186, price = 249, name = "+2 Hatcheries", desc = "Two extra hatchery spots at your base (14 total)" },
		BigBackpack = { id = 2111095191, price = 99, name = "Big Backpack", desc = "+30 inventory slots for fish kept aside" },
		Radio = { id = 2110893190, price = 99, name = "Lagoon Radio", desc = "A shell radio at your base with beach tunes" },
		Emotes = { id = 2108323287, price = 79, name = "Emote Pack", desc = "4 extra emotes on the emote wheel" },
		TideSkins = { id = 2108323288, price = 299, name = "Tide Glass Skins", desc = "3 Big Tank skins you can only get here" },
		SunsetDecor = { id = 2107945238, price = 199, name = "Sunset Decor Pack", desc = "6 glowing decor pieces you can only get here" },
		BoatSkins = { id = 2133823616, price = 199, name = "Boat Skin Pack", desc = "2 glowing boat skins you can only get here: Neon Lagoon and Golden Galleon" },
		-- effect sets (shared/EffectSets): aura + trail + burst, looks only. Key = "Fx" .. set id
		FxVault = { id = 2134107240, price = 999, name = "Effects Vault", desc = "Every effect set, all 10. Swap any time" },
		FxDragon = { id = 2133947321, price = 449, name = "Sea Dragon", desc = "A glowing dragon swims round you" },
		FxWings = { id = 2134136993, price = 349, name = "Manta Wings", desc = "Huge ray wings that really beat" },
		FxKraken = { id = 2133783786, price = 299, name = "Kraken's Grasp", desc = "Tentacles rise from a dark pool" },
		FxGalaxy = { id = 2133568048, price = 249, name = "Galaxy Drift", desc = "Stars, planets and a comet orbit you" },
		FxTreasure = { id = 2133675756, price = 199, name = "Treasure King", desc = "A floating crown and flying gold" },
		FxStorm = { id = 2133943435, price = 149, name = "Storm Caller", desc = "Your own thundercloud and lightning" },
		FxJelly = { id = 2133678088, price = 149, name = "Jelly Rave", desc = "Dancing jellies that change colour" },
		FxMagma = { id = 2134039457, price = 129, name = "Magma Core", desc = "A ring of fire and lava rocks" },
		FxFrost = { id = 2133915458, price = 99, name = "Frost Tide", desc = "A giant snowflake, ice and snow" },
		FxBloom = { id = 2133664222, price = 79, name = "Coral Bloom", desc = "Flowers open and petals swirl" },
	},
	EffectOrder = { "FxVault", "FxDragon", "FxWings", "FxKraken", "FxGalaxy", "FxTreasure", "FxStorm", "FxJelly", "FxMagma", "FxFrost", "FxBloom" }, -- the store's Effects tab
	ProductOrder = { "Gems150", "Gems650", "Gems1400", "Gems3600", "HatchAll", "ShellShower", "GiantParade", "Fireworks" },
	Products = {
		Gems150 = { id = 3739693584, price = 49, name = "150 Seashells", gems = 150 },
		Gems650 = { id = 3739693609, price = 199, name = "650 Seashells", gems = 650 },
		Gems1400 = { id = 3739693637, price = 399, name = "1,400 Seashells", gems = 1400 },
		Gems3600 = { id = 3739693669, price = 899, name = "3,600 Seashells", gems = 3600 },
		HatchAll = { id = 3753691506, price = 39, name = "Hatch Everything", desc = "Every egg in your hatchery is ready right now" },
		ShellShower = { id = 3753691534, price = 79, name = "Seashell Shower", desc = "150 Seashells for you, 50 for everyone else here" },
		GiantParade = { id = 3753691565, price = 49, name = "Giant Parade", desc = "Giant fish swim over the beach under your name" },
		Fireworks = { id = 3739693692, price = 25, name = "Sunset Fireworks", desc = "A fireworks show over your base, with your name in the sky" },
	},
	VIP_INCOME = 0.10, -- +10% cash income (a fifth of one rebirth's +50%)
	HATCH_MULT = 0.5, -- Fast Hatch: hatch time x0.5
	BACKPACK_SLOTS = 30,
	EXTRA_HATCHERIES = 2, -- hatchery spots 13 and 14 (MAX_TANKS + 1, + 2)
	AUTO_COLLECT_EVERY = 10, -- seconds between automatic collects (with one quiet notification)
	SHOWER_YOU = 150, -- Seashell Shower: the buyer, and everyone else on the server
	SHOWER_OTHERS = 50,
	HATCH_ALL_FALLBACK = 120, -- Seashells instead, if the last egg finished while they were paying
	PARADE_SECONDS = 26, -- one Giant Parade at a time
	FIREWORKS_COOLDOWN = 20, -- seconds between shows on one server (queued, never refused)
	-- Bought gems spend only on cosmetics (decor, tank skins). Potions spend earned gems only.
	-- Pass-only content: ids filled in when the models / clips exist (hidden until then).
	TideSkins = { "MoonlitPearl", "AuroraJelly", "SunsetKoi" },
	SunsetDecor = { "LanternArch", "KoiPond", "PearlLamp", "SunsetGate", "JellyLamp", "GlowShellBench" },
	FreeEmotes = { "Cheer", "Victory", "Flip" }, -- the emote wheel for everyone
	PassEmotes = { "Dance", "Flex", "FishingCast", "BellyFlop" }, -- Emote Pack (clips from the assets chat)
	RadioTracks = { -- songs from Roblox's own library, the same ones the game plays (shared/Sounds)
		{ name = "Beach Party", id = 1837779005 },
		{ name = "Cheerful Tropical House", id = 1836105254 },
		{ name = "Poolside", id = 9046863253 },
		{ name = "Beachwave", id = 9046863960 },
		{ name = "Dreamy Tropical House", id = 1836105188 },
		{ name = "Cute Be Bubbles", id = 9043433567 },
		{ name = "Fun Arcade", id = 1843599021 },
	} :: { { name: string, id: number } },
}

---------------------------------------------------------------------------
-- Rebirth: resets cash, Speed and treadmill level (fish, tanks and gems are kept) for a
-- permanent income and Speed boost. Rebirths also unlock new worlds.
---------------------------------------------------------------------------
function Config.rebirthCost(rebirths: number): number
	return 1000000 * 8 ^ rebirths
end
function Config.rebirthIncomeMult(rebirths: number): number
	return 1 + 0.5 * rebirths
end
function Config.rebirthSpeedMult(rebirths: number): number
	return 1 + 0.25 * rebirths
end

---------------------------------------------------------------------------
-- Mini-games on the Mini-Game Island (layout in shared/MGLayout). Stand on a game's queue pad to
-- play; every few minutes one game is "featured" (double gifts) and everyone gets an invite.
---------------------------------------------------------------------------
Config.MiniGames = {
	walkSpeed = 26, -- everyone runs at the same speed inside a game (fair for new players)
	jumpHeight = 7.2,
	springJump = 26, -- with a Spring Shell
	queueTime = 12, -- countdown once someone stands on a queue pad
	maxPlayers = 12,
	featuredInterval = 240,
	featuredWindow = 25,
	games = {
		Dodge = { name = "Shark Dodge", duration = 60, goal = "Dodge the red circles! Survive with your hearts." },
		Pearl = { name = "Keep the Pearl", duration = 60, goal = "Hold the pearl! Tag the holder or a crab to steal it." },
		Treasure = { name = "Treasure Rush", duration = 60, goal = "Grab coins (1), gems (3) and chests (10)!" },
		Tiles = { name = "Jelly Drop", duration = 90, goal = "Tiles fall when you step on them. Don't fall!" },
		Race = { name = "Current Run", duration = 120, goal = "Race to the finish! Don't let the serpent catch you!" },
		Boss = { name = "Boss Lagoon", duration = 180, goal = "Dodge its slams, then hit the glowing weak spot together!" },
	},
	-- Co-op bosses in the Boss Lagoon: one surfaces every `interval` seconds (first after `first`),
	-- everyone is invited for `callWindow` seconds. Getting hit = `respawn` seconds on the rock.
	boss = { interval = 900, first = 300, callWindow = 30, respawn = 3, hitCooldown = 1 },
	powerups = {
		Turbo = { name = "Turbo Fin", duration = 8, prop = "TurboFin", color = rgb(70, 170, 255), desc = "Super speed" },
		Spring = { name = "Spring Shell", duration = 10, prop = "SpringShell", color = rgb(90, 230, 160), desc = "Super jump" },
		Shield = { name = "Bubble Shield", duration = 10, prop = "BubbleShield", color = rgb(140, 225, 255), desc = "Blocks one hit or steal" },
		Magnet = { name = "Pearl Magnet", duration = 10, prop = "PearlMagnet", color = rgb(255, 80, 90), desc = "Pulls treasure to you" },
		Ink = { name = "Ink Bomb", duration = 0, prop = "InkBomb", color = rgb(130, 70, 190), desc = "Dizzies everyone near you" },
		Double = { name = "Double Points", duration = 10, prop = "StarDouble", color = rgb(255, 210, 40), desc = "x2 points" },
	},
	turboMult = 1.6,
	inkDuration = 2.5,
	inkRadius = 30,
	-- Everyone gets a gift after a round; how well you did picks the tier, then the gift is
	-- rolled: cash / gems / egg weights (shown on the odds board on the island).
	gifts = {
		Bronze = { cash = 45, gems = 35, egg = 20, cashSeconds = 60, minCash = 500, gemsMin = 10, gemsMax = 25, eggs = { Common = 60, Uncommon = 30, Rare = 10 }, color = rgb(220, 140, 80) },
		Silver = { cash = 40, gems = 35, egg = 25, cashSeconds = 150, minCash = 2000, gemsMin = 25, gemsMax = 60, eggs = { Uncommon = 45, Rare = 40, Epic = 15 }, color = rgb(210, 220, 235) },
		Gold = { cash = 35, gems = 35, egg = 30, cashSeconds = 300, minCash = 6000, gemsMin = 60, gemsMax = 150, eggs = { Rare = 45, Epic = 38, Legendary = 15, Mythic = 2 }, color = rgb(255, 205, 50) },
	},
	tierOrder = { "Bronze", "Silver", "Gold" },
	arena = Vector3.new(0, 600, 150), -- the island plaza (older code read this)
}

return Config
