-- Builds the pixelated eggs / shells / clams players steal. Every rarity has its own design:
-- Bubble Egg, Kelp Egg, Conch Shell, Coral Egg, Pearl Clam, Magma Egg, Abyss Egg.
-- Other worlds have their own sets of seven (see WORLD_NAMES): Cosmic Depths (2), Dream Rift (3) and
-- The Lost Dimension, which has two: ancient eggs (4) and intergalactic eggs (5).
-- PrimaryPart "Root" sits at the base; parts are welded to Root.
-- Two looks: the detailed pixel eggs of assets/voxel (voxegg.py) are cloned from ReplicatedStorage.EggModels, where
-- "<set>_<rarity>" holds the parts of the egg (Whole) and of its breaking twin (Broken). An egg that is not there is
-- built from the coarse voxel designs in this file, so the game works before and after the upload.
local CollectionService = game:GetService("CollectionService")
local ContentProvider = game:GetService("ContentProvider")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(script.Parent.Config)
local FishSkins = require(script.Parent.FishSkins)
local Voxel = require(script.Parent.Voxel)

local ClamBuilder = {}

local rgb = Color3.fromRGB
local TAU = math.pi * 2

-- Egg silhouette: radius at normalised height t (0 = bottom, 1 = top), wider near the bottom.
local function eggRadius(t: number, R: number): number
	local u = t - 0.45
	local h = if u < 0 then 0.45 else 0.55
	local v = 1 - (u / h) ^ 2
	return if v > 0 then R * math.sqrt(v) else 0
end

type Design = {
	nx: number,
	ny: number,
	nz: number,
	vox: number,
	palette: { [string]: Color3 },
	styles: { [string]: any },
	fn: (number, number, number) -> string?,
	light: Color3,
	particles: Color3?,
}

local function eggTester(nx: number, ny: number, R: number)
	local c = (nx + 1) / 2
	local function inside(i: number, j: number, k: number): boolean
		if j < 1 or j > ny then
			return false
		end
		local r = eggRadius((j - 0.5) / ny, R) + 0.35
		local dx, dz = i - c, k - c
		return dx * dx + dz * dz <= r * r
	end
	local function surface(i: number, j: number, k: number): boolean
		return inside(i, j, k)
			and not (inside(i + 1, j, k) and inside(i - 1, j, k) and inside(i, j + 1, k) and inside(i, j - 1, k) and inside(i, j, k + 1) and inside(i, j, k - 1))
	end
	return inside, surface, c
end

local DESIGNS: { [string]: () -> Design } = {}

DESIGNS.Common = function() -- Bubble Egg: see-through jelly egg with a tiny fish inside
	local nx, ny = 9, 9
	local inside, surface, c = eggTester(nx, ny, 3.3)
	return {
		nx = nx, ny = ny + 2, nz = nx, vox = 0.55,
		palette = { S = rgb(150, 225, 255), T = rgb(210, 245, 255), F = rgb(255, 140, 40), K = rgb(20, 20, 25), B = rgb(220, 250, 255) },
		styles = { S = { name = "Shell", material = Enum.Material.Glass, transparency = 0.45 }, T = { name = "Shell", material = Enum.Material.Glass, transparency = 0.3 }, B = { name = "Detail", material = Enum.Material.Glass, transparency = 0.4 } },
		fn = function(i, j, k)
			if j > ny then
				if (j == ny + 1 and i == c + 1 and k == c) or (j == ny + 2 and i == c - 1 and k == c + 1) then
					return "B"
				end
				return nil
			end
			if surface(i, j, k) then
				return if (i + j * 2 + k) % 7 == 0 then "T" else "S"
			end
			if j == 4 and k == c and (i == c or i == c + 1) then
				return "F"
			end
			if j == 4 and k == c and i == c - 1 then
				return "K"
			end
			if j == 5 and k == c and i == c + 1 then
				return "F"
			end
			return nil
		end,
		light = rgb(150, 225, 255),
	}
end

DESIGNS.Uncommon = function() -- Kelp Egg: speckled egg wrapped in kelp ribbons with a leaf on top
	local nx, ny = 9, 9
	local inside, surface, c = eggTester(nx, ny, 3.3)
	return {
		nx = nx, ny = ny + 2, nz = nx, vox = 0.55,
		palette = { S = rgb(235, 230, 190), T = rgb(200, 190, 140), K = rgb(50, 140, 60), L = rgb(110, 210, 80) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, K = { name = "Detail", material = Enum.Material.Grass }, L = { name = "Detail" } },
		fn = function(i, j, k)
			if j > ny then
				if (j == ny + 1 and math.abs(i - c) <= 1 and k == c) or (j == ny + 2 and i == c + 1 and k == c) then
					return "L"
				end
				return nil
			end
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local a = math.atan2(k - c, i - c) / TAU
				if (a * 6 + j * 0.45) % 2 < 0.75 then
					return "K"
				end
				if (i * 3 + j * 5 + k * 7) % 11 == 0 then
					return "T"
				end
			end
			return "S"
		end,
		light = rgb(120, 230, 120),
	}
end

DESIGNS.Rare = function() -- Conch Shell: spiral cone with a pink opening
	local n, ny = 9, 10
	local c = (n + 1) / 2
	local function radius(j: number): number
		local t = (j - 0.5) / ny
		return 4.2 * (1 - t) ^ 0.85 + 0.4
	end
	return {
		nx = n, ny = ny, nz = n, vox = 0.5,
		palette = { S = rgb(70, 150, 240), T = rgb(200, 230, 255), O = rgb(255, 160, 190), D = rgb(40, 90, 180) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, D = { name = "Shell" }, O = { name = "Detail" } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local r = radius(j)
			local d2 = dx * dx + dz * dz
			if d2 > r * r then
				return nil
			end
			if j <= 4 and dz < -r * 0.45 and math.abs(dx) <= 1.5 then
				return "O"
			end
			if d2 < (r - 1.2) ^ 2 then
				return "S"
			end
			local a = math.atan2(dz, dx) / TAU
			local band = (a + j * 0.22) % 1
			if band < 0.18 then
				return "T"
			elseif band < 0.26 then
				return "D"
			end
			return "S"
		end,
		light = rgb(90, 170, 255),
	}
end

DESIGNS.Epic = function() -- Coral Egg: purple egg sprouting glowing coral spikes
	local nx, ny = 11, 9
	local inside, surface, c = eggTester(nx, ny, 3.2)
	local spikes = {}
	for s = 0, 5 do
		table.insert(spikes, { a = s * TAU / 6 + 0.3, j = 3 + (s % 3) * 2 })
	end
	return {
		nx = nx, ny = ny + 1, nz = nx, vox = 0.5,
		palette = { S = rgb(150, 80, 230), T = rgb(200, 150, 255), C = rgb(255, 120, 170), N = rgb(255, 200, 120) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, C = { name = "Detail" }, N = { name = "Glow", material = Enum.Material.Neon } },
		fn = function(i, j, k)
			if inside(i, j, k) then
				if surface(i, j, k) and (i + j + k) % 4 == 0 then
					return "T"
				end
				return "S"
			end
			local dx, dz = i - c, k - c
			local a = math.atan2(dz, dx)
			local dist = math.sqrt(dx * dx + dz * dz)
			for _, s in spikes do
				local da = math.abs((a - s.a + math.pi) % TAU - math.pi)
				if da < 0.3 and (j == s.j or j == s.j + 1) then
					local r0 = eggRadius((j - 0.5) / ny, 3.2) + 0.35
					if dist > r0 and dist <= r0 + 2 then
						return if dist > r0 + 1 and j == s.j + 1 then "N" else "C"
					end
				end
			end
			if j == ny + 1 and math.abs(i - c) + math.abs(k - c) <= 0 then
				return "N"
			end
			return nil
		end,
		light = rgb(190, 110, 255),
	}
end

DESIGNS.Legendary = function() -- Pearl Clam: giant open clam with a glowing pearl
	local nx, ny, nz = 11, 12, 9
	local cx, cz = (nx + 1) / 2, (nz + 1) / 2
	local a, b, h = 5.2, 4.2, 2.6
	local yc = 3
	local open = math.rad(40)
	local cosA, sinA = math.cos(open), math.sin(open)
	local function shell(x: number, y: number, z: number, upper: boolean): string?
		local q = (x / a) ^ 2 + (z / b) ^ 2 + (y / h) ^ 2
		if q > 1 or q < 0.45 then
			return nil
		end
		if upper and y < 0 then
			return nil
		end
		if not upper and y > 0 then
			return nil
		end
		if q > 0.85 and math.abs(y) < 0.8 then
			return "R"
		end
		local band = math.floor((math.atan2(x, b - z) + 1.6) * 3) % 2
		return if band == 0 then "S" else "T"
	end
	return {
		nx = nx, ny = ny, nz = nz, vox = 0.48,
		palette = { S = rgb(255, 200, 70), T = rgb(255, 235, 150), R = rgb(200, 130, 30), N = rgb(255, 250, 235) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, R = { name = "Shell" }, N = { name = "Glow", material = Enum.Material.Neon } },
		fn = function(i, j, k)
			local x, y, z = i - cx, j - yc, k - cz
			-- pearl
			local px, py, pz = x, y - 0.6, z + 0.3
			if px * px + py * py + pz * pz <= 2.1 then
				return "N"
			end
			local lower = shell(x, y, z, false)
			if lower then
				return lower
			end
			-- top shell is the bottom shell mirrored and rotated open around the back hinge
			local ry = y
			local rz = z - b
			local uy = ry * cosA + rz * sinA
			local uz = -ry * sinA + rz * cosA + b
			return shell(x, uy, uz, true)
		end,
		light = rgb(255, 220, 120),
	}
end

DESIGNS.Mythic = function() -- Magma Egg: obsidian egg split by glowing lava cracks
	local nx, ny = 9, 10
	local inside, surface, c = eggTester(nx, ny, 3.4)
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.55,
		palette = { S = rgb(30, 25, 35), T = rgb(60, 40, 50), N = rgb(255, 110, 20), Y = rgb(255, 210, 60) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, N = { name = "Glow", material = Enum.Material.Neon }, Y = { name = "Glow", material = Enum.Material.Neon } },
		fn = function(i, j, k)
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local a = math.atan2(k - c, i - c)
				local crack = math.abs(math.sin(a * 3 + j * 1.1))
				if crack < 0.22 then
					return if j > 6 then "Y" else "N"
				end
				if (i + k + j) % 5 == 0 then
					return "T"
				end
			end
			return "S"
		end,
		light = rgb(255, 120, 30),
		particles = rgb(255, 140, 40),
	}
end

DESIGNS.Secret = function() -- Abyss Egg: dark crystal egg with glowing runes and an orbiting ring
	local nx, ny = 13, 10
	local inside, surface, c = eggTester(nx, ny, 3.4)
	return {
		nx = nx, ny = ny + 1, nz = nx, vox = 0.5,
		palette = { S = rgb(25, 15, 45), T = rgb(70, 40, 120), N = rgb(40, 255, 230), M = rgb(200, 120, 255) },
		styles = {
			S = { name = "Shell", material = Enum.Material.Glass, transparency = 0.1 },
			T = { name = "Shell" },
			N = { name = "Glow", material = Enum.Material.Neon },
			M = { name = "Glow", material = Enum.Material.Neon },
		},
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			if inside(i, j, k) then
				if surface(i, j, k) then
					if j == 3 or j == 7 then
						return if (i + k) % 2 == 0 then "N" else "M"
					end
					if (i * 2 + j + k * 3) % 6 == 0 then
						return "T"
					end
				end
				return "S"
			end
			local d = math.sqrt(dx * dx + dz * dz)
			if j == 5 and d >= 5.2 and d <= 6.2 and (math.floor(math.atan2(dz, dx) / TAU * 16) % 2 == 0) then
				return "N"
			end
			if j == ny + 1 and dx == 0 and dz == 0 then
				return "M"
			end
			return nil
		end,
		light = rgb(60, 255, 230),
		particles = rgb(160, 255, 255),
	}
end

---------------------------------------------------------------------------
-- World egg sets: Cosmic Depths (2), Dream Rift (3) and The Lost Dimension (4 = its ancient areas,
-- 5 = its two intergalactic areas, Config.GALACTIC) have their own egg for every rarity, themed to
-- their areas. World 1 uses DESIGNS above. The number is what Config.eggSet gives, not always a world.
---------------------------------------------------------------------------
-- cheap repeatable "random" per voxel (0..n-1)
local function hash(i: number, j: number, k: number, n: number): number
	return (i * 73 + j * 151 + k * 211 + i * j * 17 + j * k * 29 + k * i * 7) % n
end

local NEON = Enum.Material.Neon
local GLASS = Enum.Material.Glass

local WORLD_NAMES: { [number]: { [string]: string } } = {
	[2] = { Common = "Stardust Egg", Uncommon = "Comet Egg", Rare = "Moon Shell", Epic = "Nebula Egg", Legendary = "Saturn Clam", Mythic = "Supernova Egg", Secret = "Black Hole Egg" },
	[3] = { Common = "Gumdrop Egg", Uncommon = "Swirl Egg", Rare = "Candy Shell", Epic = "Glitch Egg", Legendary = "Pixel Clam", Mythic = "Prism Egg", Secret = "Void Egg" },
	[4] = { Common = "Amber Egg", Uncommon = "Fossil Egg", Rare = "Frost Egg", Epic = "Mosaic Egg", Legendary = "Cursed Egg", Mythic = "Storm Egg", Secret = "Dragon Egg" },
	[5] = { Common = "Slime Egg", Uncommon = "Capsule Egg", Rare = "Saucer Egg", Epic = "Planet Egg", Legendary = "Alien Egg", Mythic = "Galaxy Egg", Secret = "Universe Egg" },
}

local WORLD_DESIGNS: { [number]: { [string]: () -> Design } } = { [2] = {}, [3] = {}, [4] = {}, [5] = {} }
local COSMIC, DREAM = WORLD_DESIGNS[2], WORLD_DESIGNS[3]
local LOST, GALACTIC = WORLD_DESIGNS[4], WORLD_DESIGNS[5]

COSMIC.Common = function() -- Stardust Egg: deep-blue glass egg full of twinkling stars
	local nx, ny = 9, 9
	local inside, surface = eggTester(nx, ny, 3.3)
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.55,
		palette = { S = rgb(30, 40, 110), T = rgb(70, 60, 160), W = rgb(255, 255, 255), Y = rgb(255, 240, 150) },
		styles = { S = { name = "Shell", material = GLASS, transparency = 0.25 }, T = { name = "Shell", material = GLASS, transparency = 0.2 }, W = { name = "Glow", material = NEON }, Y = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if not inside(i, j, k) then
				return nil
			end
			local h = hash(i, j, k, 13)
			if surface(i, j, k) then
				return if h == 0 then "W" elseif h == 5 then "Y" elseif h % 4 == 1 then "T" else "S"
			end
			return if h == 3 then "W" else nil
		end,
		light = rgb(140, 160, 255),
		particles = rgb(255, 255, 255),
	}
end

COSMIC.Uncommon = function() -- Comet Egg: icy egg with a glowing comet streak wrapped round it
	local nx, ny = 9, 10
	local inside, surface, c = eggTester(nx, ny, 3.3)
	return {
		nx = nx, ny = ny + 2, nz = nx, vox = 0.55,
		palette = { S = rgb(220, 240, 255), T = rgb(170, 210, 240), N = rgb(90, 220, 255), W = rgb(255, 255, 255) },
		styles = { S = { name = "Shell", material = Enum.Material.Ice }, T = { name = "Shell", material = Enum.Material.Ice }, N = { name = "Glow", material = NEON }, W = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if j > ny then -- little comet riding on top
				if j == ny + 1 and i == c and k == c then
					return "W"
				end
				if j == ny + 2 and i == c + 1 and k == c then
					return "N"
				end
				return nil
			end
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local a = math.atan2(k - c, i - c) / TAU
				local band = (a - j * 0.13) % 1
				if band < 0.12 then
					return "W"
				elseif band < 0.3 then
					return "N"
				end
				return if hash(i, j, k, 7) == 0 then "T" else "S"
			end
			return "S"
		end,
		light = rgb(120, 220, 255),
		particles = rgb(180, 240, 255),
	}
end

COSMIC.Rare = function() -- Moon Shell: grey cratered moon-egg with a glowing crescent on top
	local nx, ny = 11, 10
	local inside, surface, c = eggTester(nx, ny, 4.1)
	return {
		nx = nx, ny = ny + 1, nz = nx, vox = 0.48,
		palette = { S = rgb(185, 185, 195), D = rgb(120, 120, 135), L = rgb(225, 225, 232), Y = rgb(255, 240, 160) },
		styles = { S = { name = "Shell", material = Enum.Material.Slate }, D = { name = "Shell", material = Enum.Material.Slate }, L = { name = "Shell" }, Y = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if j > ny then
				return if j == ny + 1 and k == c and (i == c - 1 or i == c + 1) then "Y" else nil
			end
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local h = hash(i, j, k, 17)
				if h <= 1 then
					return "D" -- crater
				elseif h == 2 or h == 9 then
					return "L" -- crater rim
				end
				if j == ny and k == c then
					return "Y"
				end
			end
			return "S"
		end,
		light = rgb(230, 230, 255),
	}
end

COSMIC.Epic = function() -- Nebula Egg: swirling purple and pink gas bands that glow
	local nx, ny = 11, 10
	local inside, surface, c = eggTester(nx, ny, 3.9)
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.5,
		palette = { S = rgb(70, 30, 130), P = rgb(255, 90, 200), B = rgb(90, 160, 255), W = rgb(255, 230, 255) },
		styles = { S = { name = "Shell", material = GLASS, transparency = 0.15 }, P = { name = "Glow", material = NEON }, B = { name = "Glow", material = NEON }, W = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local a = math.atan2(k - c, i - c)
				local v = math.sin(a * 2 + j * 0.7) + math.sin(a * 3 - j * 0.45) * 0.6
				if v > 1.15 then
					return "W"
				elseif v > 0.55 then
					return "P"
				elseif v < -1.0 then
					return "B"
				end
			end
			return "S"
		end,
		light = rgb(220, 110, 255),
		particles = rgb(255, 150, 230),
	}
end

COSMIC.Legendary = function() -- Saturn Clam: a banded planet with a tilted glowing ring
	local n, ny = 15, 11
	local c, cy, R = (n + 1) / 2, 6, 3.7
	return {
		nx = n, ny = ny, nz = n, vox = 0.42,
		palette = { S = rgb(235, 180, 110), D = rgb(200, 130, 70), L = rgb(255, 225, 170), R = rgb(255, 210, 90), Q = rgb(255, 160, 220) },
		styles = { S = { name = "Shell" }, D = { name = "Shell" }, L = { name = "Shell" }, R = { name = "Glow", material = NEON }, Q = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dy, dz = i - c, j - cy, k - c
			if dx * dx + dy * dy + dz * dz <= R * R then
				local band = (j + math.floor(dx * 0.15)) % 4
				return if band == 0 then "D" elseif band == 2 then "L" else "S"
			end
			local d = math.sqrt(dx * dx + dz * dz)
			if d >= 4.8 and d <= 7.0 and math.abs(dy - 0.3 * dx) < 0.55 then
				return if d > 6.2 then "Q" else "R"
			end
			return nil
		end,
		light = rgb(255, 200, 110),
		particles = rgb(255, 220, 140),
	}
end

COSMIC.Mythic = function() -- Supernova Egg: white-hot core bursting through an orange shell, rays on top
	local nx, ny = 11, 10
	local inside, surface, c = eggTester(nx, ny, 3.9)
	return {
		nx = nx, ny = ny + 2, nz = nx, vox = 0.5,
		palette = { S = rgb(220, 90, 30), D = rgb(150, 40, 20), Y = rgb(255, 240, 140), W = rgb(255, 255, 255) },
		styles = { S = { name = "Shell" }, D = { name = "Shell" }, Y = { name = "Glow", material = NEON }, W = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			if j > ny then -- burst rays
				if (math.abs(dx) == math.abs(dz) and math.abs(dx) == j - ny) or (dx == 0 and dz == 0) then
					return "Y"
				end
				return nil
			end
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local a = math.atan2(dz, dx)
				local crack = math.abs(math.sin(a * 4 + j * 0.25))
				if crack < 0.16 then
					return "W"
				elseif crack < 0.32 then
					return "Y"
				end
				return if hash(i, j, k, 6) == 0 then "D" else "S"
			end
			return "W"
		end,
		light = rgb(255, 210, 120),
		particles = rgb(255, 230, 150),
	}
end

COSMIC.Secret = function() -- Black Hole Egg: pitch-black egg wrapped in a blazing accretion disk
	local n, ny = 15, 10
	local inside, surface, c = eggTester(n, ny, 3.4)
	return {
		nx = n, ny = ny + 1, nz = n, vox = 0.45,
		palette = { S = rgb(5, 5, 10), T = rgb(30, 15, 50), O = rgb(255, 140, 40), Y = rgb(255, 230, 120), V = rgb(170, 80, 255) },
		styles = { S = { name = "Shell", material = Enum.Material.Glass, transparency = 0 }, T = { name = "Shell" }, O = { name = "Glow", material = NEON }, Y = { name = "Glow", material = NEON }, V = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			if inside(i, j, k) then
				if surface(i, j, k) and hash(i, j, k, 9) == 0 then
					return "T"
				end
				return "S"
			end
			local d = math.sqrt(dx * dx + dz * dz)
			if j == 5 and d >= 4.0 and d <= 7.2 then
				local swirl = (math.atan2(dz, dx) / TAU * 10 + d) % 3
				return if d < 4.9 then "Y" elseif swirl < 1.3 then "O" else "V"
			end
			if j == ny + 1 and dx == 0 and dz == 0 then
				return "V"
			end
			return nil
		end,
		light = rgb(200, 100, 255),
		particles = rgb(255, 160, 60),
	}
end

DREAM.Common = function() -- Gumdrop Egg: squishy pink jelly egg with sugar sprinkles
	local nx, ny = 9, 9
	local inside, surface = eggTester(nx, ny, 3.3)
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.55,
		palette = { S = rgb(255, 130, 190), W = rgb(255, 255, 255), Y = rgb(255, 230, 90), B = rgb(120, 220, 255) },
		styles = { S = { name = "Shell", material = GLASS, transparency = 0.2 }, W = { name = "Detail" }, Y = { name = "Detail" }, B = { name = "Detail" } },
		fn = function(i, j, k)
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local h = hash(i, j, k, 11)
				return if h == 0 then "W" elseif h == 4 then "Y" elseif h == 8 then "B" else "S"
			end
			return "S"
		end,
		light = rgb(255, 150, 210),
	}
end

DREAM.Uncommon = function() -- Swirl Egg: candy-cane spiral stripes
	local nx, ny = 9, 10
	local inside, surface, c = eggTester(nx, ny, 3.3)
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.55,
		palette = { S = rgb(255, 255, 255), R = rgb(240, 50, 70), G = rgb(90, 220, 120) },
		styles = { S = { name = "Shell" }, R = { name = "Shell" }, G = { name = "Detail" } },
		fn = function(i, j, k)
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local band = (math.atan2(k - c, i - c) / TAU * 3 + j * 0.2) % 1
				return if band < 0.35 then "R" elseif band < 0.45 then "G" else "S"
			end
			return "S"
		end,
		light = rgb(255, 120, 140),
	}
end

DREAM.Rare = function() -- Candy Shell: a wrapped sweet with twisted wrapper ends
	local n, ny = 13, 9
	local inside, surface, c = eggTester(9, ny, 3.6)
	local off = (n - 9) / 2
	return {
		nx = n, ny = ny, nz = 9, vox = 0.48,
		palette = { S = rgb(140, 90, 255), T = rgb(255, 255, 255), W = rgb(255, 210, 60) },
		styles = { S = { name = "Shell", material = GLASS, transparency = 0.1 }, T = { name = "Shell" }, W = { name = "Detail", material = Enum.Material.Foil } },
		fn = function(i, j, k)
			local ii = i - off
			if inside(ii, j, k) then
				if surface(ii, j, k) and (ii + j) % 3 == 0 then
					return "T"
				end
				return "S"
			end
			-- wrapper twists on both sides, fanning out
			local side = if i <= off then off + 1 - i elseif i > n - off then i - (n - off) else 0
			if side > 0 then
				local spread = 0.6 + side * 0.7
				if math.abs(j - 4.5) <= spread and math.abs(k - c) <= spread then
					return "W"
				end
			end
			return nil
		end,
		light = rgb(190, 140, 255),
	}
end

DREAM.Epic = function() -- Glitch Egg: green / magenta checker egg with missing and drifting pixels
	local nx, ny = 11, 10
	local inside, surface = eggTester(nx, ny, 3.9)
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.5,
		palette = { G = rgb(40, 255, 120), M = rgb(255, 40, 200), K = rgb(15, 15, 20), W = rgb(255, 255, 255) },
		styles = { G = { name = "Shell", material = NEON }, M = { name = "Shell", material = NEON }, K = { name = "Shell" }, W = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if inside(i, j, k) then
				if surface(i, j, k) then
					local h = hash(i, j, k, 10)
					if h == 0 then
						return nil -- missing pixel: the dark core shows through
					elseif h == 1 then
						return "W"
					end
					return if (i + j + k) % 2 == 0 then "G" else "M"
				end
				return "K"
			end
			-- stray pixels just outside the shell
			if inside(i - 1, j, k) and hash(i, j, k, 23) == 0 then
				return "G"
			end
			if inside(i, j, k - 1) and hash(i, j, k, 29) == 0 then
				return "M"
			end
			return nil
		end,
		light = rgb(120, 255, 180),
		particles = rgb(255, 80, 220),
	}
end

DREAM.Legendary = function() -- Pixel Clam: a rainbow-striped pixel egg
	local nx, ny = 11, 11
	local inside, surface = eggTester(nx, ny, 3.9)
	local rainbow = { "R", "O", "Y", "G", "B", "P" }
	return {
		nx = nx, ny = ny, nz = nx, vox = 0.48,
		palette = { R = rgb(255, 60, 70), O = rgb(255, 150, 40), Y = rgb(255, 235, 60), G = rgb(60, 230, 90), B = rgb(60, 150, 255), P = rgb(180, 80, 255), W = rgb(255, 255, 255) },
		styles = { R = { name = "Shell", material = NEON }, O = { name = "Shell", material = NEON }, Y = { name = "Shell", material = NEON }, G = { name = "Shell", material = NEON }, B = { name = "Shell", material = NEON }, P = { name = "Shell", material = NEON }, W = { name = "Shell" } },
		fn = function(i, j, k)
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				return rainbow[(ny - j) % #rainbow + 1]
			end
			return "W"
		end,
		light = rgb(255, 255, 255),
		particles = rgb(255, 200, 255),
	}
end

DREAM.Mythic = function() -- Prism Egg: clear crystal egg with rainbow facets
	local nx, ny = 11, 11
	local inside, surface, c = eggTester(nx, ny, 3.9)
	local facets = { "R", "Y", "G", "B", "P", "C" }
	return {
		nx = nx, ny = ny + 1, nz = nx, vox = 0.48,
		palette = { S = rgb(230, 245, 255), R = rgb(255, 90, 120), Y = rgb(255, 230, 90), G = rgb(90, 255, 150), B = rgb(90, 170, 255), P = rgb(200, 110, 255), C = rgb(120, 255, 255) },
		styles = { S = { name = "Shell", material = GLASS, transparency = 0.35 }, R = { name = "Glow", material = NEON }, Y = { name = "Glow", material = NEON }, G = { name = "Glow", material = NEON }, B = { name = "Glow", material = NEON }, P = { name = "Glow", material = NEON }, C = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if j > ny then
				return if i == c and k == c then "C" else nil
			end
			if not inside(i, j, k) then
				return nil
			end
			if surface(i, j, k) then
				local sector = math.floor((math.atan2(k - c, i - c) / TAU + 0.5) * 6 + j * 0.34) % 6
				if (i + j + k) % 3 == 0 then
					return facets[sector + 1]
				end
				return "S"
			end
			return if j == 5 and math.abs(i - c) <= 1 and math.abs(k - c) <= 1 then "C" else nil
		end,
		light = rgb(200, 240, 255),
		particles = rgb(255, 255, 255),
	}
end

DREAM.Secret = function() -- Void Egg: blank white egg split by black static, with floating fragments
	local n, ny = 13, 10
	local inside, surface, c = eggTester(n, ny, 3.4)
	return {
		nx = n, ny = ny + 2, nz = n, vox = 0.48,
		palette = { S = rgb(250, 250, 252), K = rgb(10, 10, 12), G = rgb(160, 160, 170), N = rgb(255, 255, 255) },
		styles = { S = { name = "Shell" }, K = { name = "Shell" }, G = { name = "Shell" }, N = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			if inside(i, j, k) then
				if surface(i, j, k) then
					local a = math.atan2(dz, dx)
					if math.abs(math.sin(a * 2.5 + j * 0.9)) < 0.18 then
						return "K"
					end
					if hash(i, j, k, 8) == 0 then
						return "G"
					end
				end
				return "S"
			end
			-- fragments drifting round the egg
			local d = math.sqrt(dx * dx + dz * dz)
			if d > 4.6 and d < 6.4 and hash(i, j, k, 31) == 0 and j >= 2 then
				return if hash(i, j, k, 2) == 0 then "K" else "N"
			end
			return nil
		end,
		light = rgb(255, 255, 255),
		particles = rgb(20, 20, 25),
	}
end

---------------------------------------------------------------------------
-- The Lost Dimension (world 4) has two egg sets: 4 = ancient (LOST) and 5 = intergalactic (GALACTIC),
-- see Config.eggSet. Their front (faces, portholes) looks to -Z, like the clams. They are hollow, so the
-- pieces of a hatching egg look like shell.
---------------------------------------------------------------------------
-- One letter of a small pixel picture: rows from the top, "." = empty, x and y from the bottom left.
local function pixel(rows: { string }, x: number, y: number): string?
	local row = rows[#rows + 1 - y]
	local ch = if row and x >= 1 then row:sub(x, x) else ""
	return if ch ~= "" and ch ~= "." then ch else nil
end

-- how far apart two angles are (0..pi)
local function turn(a: number, b: number): number
	return math.abs((a - b + math.pi) % TAU - math.pi)
end

LOST.Common = function() -- Amber Egg: a polished drop of honey amber with swirls in it and a little prehistoric dragonfly caught inside
	local n, ny = 11, 10
	local c = (n + 1) / 2
	local bug = {
		"..KKK..",
		"WW.K.WW",
		".WWKWW.",
		"..KKK..",
		".WWKWW.",
		"WW.K.WW",
		"...K...",
	}
	-- polished flat in front and at the back, so the dragonfly lies on an even window
	local function inside(i: number, j: number, k: number): boolean
		local dx, dz = i - c, k - c
		return j >= 1 and j <= ny and math.abs(dz) <= 3 and dx * dx + dz * dz * 0.64 <= (eggRadius((j - 0.5) / ny, 3.9) + 0.35) ^ 2
	end
	return {
		nx = n, ny = ny + 2, nz = n, vox = 0.47,
		palette = { S = rgb(255, 168, 30), T = rgb(255, 204, 92), D = rgb(236, 116, 18), H = rgb(255, 252, 235), W = rgb(255, 244, 205), K = rgb(62, 26, 14), G = rgb(255, 160, 0) },
		-- (not Glass: that hides see-through things behind it)
		styles = { S = { name = "Shell", transparency = 0.1 }, T = { name = "Shell", transparency = 0.1 }, D = { name = "Shell", transparency = 0.1 }, H = { name = "Shell" }, W = { name = "Detail" }, K = { name = "Detail" }, G = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			if j > ny then -- the tip of the drop
				return if (j == ny + 1 and math.abs(dx) + math.abs(dz) <= 1) or (dx == 0 and dz == 0) then "T" else nil
			elseif not inside(i, j, k) then
				return nil
			end
			local side = if k < c then 1 else -1 -- the back is the front turned round
			if k ~= c and not inside(i, j, k - side) then
				local x = -dx * side
				local ch = pixel(bug, x + 4, j - 1)
				if ch then
					return ch
				elseif (j == 9 and (x == -2 or x == -1)) or (j == 1 and x == 1) then
					return "H" -- shine on the shoulder and a tiny bubble
				elseif j > 2 and j < 9 then
					return "S" -- clear honey round the dragonfly
				end
			elseif not inside(i + (if dx < 0 then -1 else 1), j, k) then
				if (dz == 0 and j == 4) or (dz == 1 and j == 7) then
					return "H" -- bubbles in the sides
				end
			elseif inside(i, j + 1, k) and inside(i, j - 1, k) then
				return if j > 1 and j < ny and math.abs(dx) <= 1 and math.abs(dz) <= 1 then "G" else nil -- golden heart
			end
			-- honey swirls: tilted bands of lighter and darker amber
			local swirl = math.sin(j * 0.9 - dz * 0.4 + 2)
			return if swirl > 0.4 then "T" elseif swirl < -0.4 then "D" else "S"
		end,
		light = rgb(255, 180, 60),
	}
end

LOST.Uncommon = function() -- Fossil Egg: layered sandstone with a big ammonite on it and fish bones in its sides
	local n, ny = 13, 11
	local inside, surface, c = eggTester(n, ny, 4.1)
	local ammonite = {
		".ABABA.",
		"BDDDDDB",
		"ADABADA",
		"BDBDADB",
		"ADADDDA",
		"BDDABA.",
		"AADDD..",
	}
	local bones = { ".D.", "DDD", ".D.", "DDD", ".D.", "DDD", ".D." }
	return {
		nx = n, ny = ny, nz = n, vox = 0.47,
		palette = { S = rgb(214, 170, 108), T = rgb(190, 138, 84), U = rgb(232, 198, 140), A = rgb(255, 244, 214), B = rgb(236, 206, 160), D = rgb(110, 72, 48) },
		styles = { S = { name = "Shell", material = Enum.Material.Sandstone }, T = { name = "Shell", material = Enum.Material.Sandstone }, U = { name = "Shell", material = Enum.Material.Sandstone }, A = { name = "Detail" }, B = { name = "Detail" }, D = { name = "Shell" } },
		fn = function(i, j, k)
			-- the ammonite sticks out of the front and the back
			local side = if k < c then 1 else -1
			local spiral = pixel(ammonite, (c - i) * side + 4, j - 1)
			if not inside(i, j, k) then
				return if spiral and spiral ~= "D" and k ~= c and inside(i, j, k + side) then spiral else nil
			end
			if not surface(i, j, k) then
				return nil
			elseif spiral and not inside(i, j, k - side) then
				return "D"
			elseif not inside(i + (if i < c then -1 else 1), j, k) and pixel(bones, k - c + 2, j - 1) then
				return "D"
			end
			local layer = math.floor(j + 0.6 * math.sin(i * 0.8) + 0.5) % 5
			return if layer == 0 then "T" elseif layer == 3 then "U" else "S"
		end,
		light = rgb(255, 210, 140),
	}
end

LOST.Rare = function() -- Frost Egg: cut from blue ice, with a dripping snow cap and ice crystals at its foot
	local n, ny = 13, 11
	local inside, surface, c = eggTester(n, ny, 3.9)
	-- crystals at its foot: x, z, height
	local crystals = { { 5, -1, 5 }, { 5, 0, 2 }, { 4, -3, 3 }, { -5, 1, 4 }, { -5, 0, 2 }, { -4, 3, 2 }, { -3, -4, 2 }, { 1, 5, 4 }, { 2, 5, 2 }, { 0, 5, 2 } }
	local cut = { "T", "S", "U", "S" }
	return {
		nx = n, ny = ny + 1, nz = n, vox = 0.46,
		palette = { S = rgb(84, 168, 246), T = rgb(48, 118, 226), U = rgb(140, 210, 255), W = rgb(255, 255, 255), V = rgb(214, 232, 250), N = rgb(60, 210, 255) },
		styles = { S = { name = "Shell", material = Enum.Material.Ice }, T = { name = "Shell", material = Enum.Material.Ice }, U = { name = "Shell", material = Enum.Material.Ice }, W = { name = "Detail" }, V = { name = "Detail" }, N = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local a = math.atan2(dz, dx)
			-- snow: one voxel thicker than the egg, hanging down in tongues
			local edge = 8.2 + 1.6 * math.sin(a * 4 + 0.6)
			if j >= edge then
				if inside(i, j - 1, k) then
					return "W"
				end
				for _, o in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do
					if inside(i + o[1], j, k + o[2]) then
						return if j < edge + 1 then "V" else "W"
					end
				end
			end
			if inside(i, j, k) then
				-- cut like a gem: tall facets that step half a facet to the side in the middle
				return if surface(i, j, k) then cut[math.floor(a / TAU * 8 + (if j > 4 then 0.5 else 0)) % 4 + 1] else nil
			end
			for _, s in crystals do
				if dx == s[1] and dz == s[2] and j <= s[3] then
					return "N"
				end
			end
			return nil
		end,
		light = rgb(130, 220, 255),
		particles = rgb(235, 250, 255),
	}
end

LOST.Epic = function() -- Mosaic Egg: a treasure of the sunken city, tiled in marble, gold and teal on a gold foot
	local n, ny = 11, 10
	local inside, surface, c = eggTester(n, ny, 3.9)
	local wave = { 0, 1, 2, 1 }
	return {
		nx = n, ny = ny + 4, nz = n, vox = 0.47,
		palette = { S = rgb(244, 238, 224), D = rgb(206, 196, 178), G = rgb(255, 196, 50), T = rgb(20, 150, 160), U = rgb(80, 214, 208), R = rgb(214, 92, 60) },
		styles = { S = { name = "Shell", material = Enum.Material.Marble }, D = { name = "Shell", material = Enum.Material.Marble }, G = { name = "Detail", material = Enum.Material.Foil }, T = { name = "Shell" }, U = { name = "Shell" }, R = { name = "Shell" } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local flat = math.abs(dx) + math.abs(dz)
			if j <= 2 then -- foot
				return if (j == 1 and dx * dx + dz * dz <= 8) or (j == 2 and dx * dx + dz * dz <= 2) then "G" else nil
			end
			local e = j - 2
			if e > ny then -- crown
				return if (e == ny + 1 and flat <= 1) or flat == 0 then "G" else nil
			end
			if not surface(i, e, k) then
				return nil
			end
			local tile = math.floor(math.atan2(dz, dx) / TAU * 16 + 0.5)
			if e == 2 or e == 6 or e == 8 then
				return "G"
			elseif e >= 3 and e <= 5 then
				return if e == 3 + wave[tile % 4 + 1] then "S" elseif e > 3 + wave[tile % 4 + 1] then "U" else "T"
			elseif e == 7 then
				return if (i + k) % 2 == 0 then "R" else "S"
			elseif e == 9 then
				return if (i + k) % 2 == 0 then "T" else "U"
			end
			return if hash(i, j, k, 5) == 0 then "D" else "S"
		end,
		light = rgb(255, 215, 120),
		particles = rgb(255, 220, 120),
	}
end

LOST.Legendary = function() -- Cursed Egg: black shell with a glowing skull and runes, held shut by chains and a padlock
	local n, ny = 13, 11
	local inside, surface, c = eggTester(n, ny, 3.9)
	local skull = {
		".NNN.",
		"NNNNN",
		"N.N.N",
		"NN.NN",
		".NNN.",
		".N.N.",
	}
	local rune = { "N.N", ".N.", "...", "...", "...", "NNN", ".N.", "N.N" }
	return {
		nx = n, ny = ny + 3, nz = n, vox = 0.46,
		palette = { S = rgb(26, 26, 34), T = rgb(48, 52, 62), N = rgb(40, 255, 120), C = rgb(170, 178, 192), D = rgb(98, 104, 120), L = rgb(214, 150, 50), K = rgb(40, 26, 16) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, N = { name = "Glow", material = NEON }, C = { name = "Detail", material = Enum.Material.Metal }, D = { name = "Detail", material = Enum.Material.Metal }, L = { name = "Detail", material = Enum.Material.Metal }, K = { name = "Detail" } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local flat = math.abs(dx) + math.abs(dz)
			if j > ny then -- ghost fire
				local up = j - ny
				return if (up == 1 and flat <= 1) or (up == 2 and (flat == 0 or (dx == 1 and dz == 0))) or (up == 3 and dx == 1 and dz == 0) then "N" else nil
			end
			if k == 2 and math.abs(dx) <= 1 and j <= 3 then
				return if dx == 0 and j == 2 then "K" else "L" -- padlock
			end
			if not inside(i, j, k) then
				-- two chains that cross on both sides of the egg
				local near = inside(i + 1, j, k) or inside(i - 1, j, k) or inside(i, j, k + 1) or inside(i, j, k - 1)
				if near then
					local link = math.floor(math.atan2(dz, dx) / TAU * 20 + 0.5) % 2
					if math.abs(j - (6.4 + dz * 0.75)) < 0.55 or math.abs(j - (6.4 - dz * 0.75)) < 0.55 then
						return if link == 0 then "C" else "D"
					end
				end
				return nil
			end
			local side = if k < c then 1 else -1
			if not surface(i, j, k) then
				return nil
			elseif not inside(i, j, k - side) and pixel(skull, dx + 3, j - 3) then
				return "N"
			elseif not inside(i + (if i < c then -1 else 1), j, k) and pixel(rune, dz + 2, j - 1) then
				return "N"
			end
			return if hash(i, j, k, 8) == 0 then "T" else "S"
		end,
		light = rgb(90, 255, 150),
		particles = rgb(110, 255, 160),
	}
end

LOST.Mythic = function() -- Storm Egg: navy egg struck by lightning, with thunder clouds drifting round it
	local n, ny = 15, 11
	local inside, surface, c = eggTester(n, ny, 3.7)
	local bolt = {
		"....Y",
		"...YY",
		"..YY.",
		".YYYY",
		"...YY",
		"..YY.",
		"..Y..",
		".Y...",
	}
	local spark = { "..B", ".BB", "BBB", ".BB", ".B.", "B.." }
	local clouds = {}
	for s = 0, 2 do
		local a = s * TAU / 3 - TAU / 12
		table.insert(clouds, { x = math.cos(a) * 5.6, z = math.sin(a) * 5.6, y = ({ 8, 6, 4 })[s + 1], tx = -math.sin(a), tz = math.cos(a) })
	end
	return {
		nx = n, ny = ny + 2, nz = n, vox = 0.45,
		palette = { S = rgb(34, 46, 108), T = rgb(54, 76, 160), Y = rgb(255, 215, 20), W = rgb(236, 240, 250), G = rgb(150, 162, 196), B = rgb(60, 170, 255) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, Y = { name = "Glow", material = NEON }, B = { name = "Glow", material = NEON }, W = { name = "Detail" }, G = { name = "Detail" } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			if inside(i, j, k) then
				local side = if k < c then 1 else -1
				if not surface(i, j, k) then
					return nil
				elseif not inside(i, j, k - side) and pixel(bolt, dx * side + 3, j - 1) then
					return "Y"
				elseif not inside(i + (if i < c then -1 else 1), j, k) and pixel(spark, dz + 2, j - 2) then
					return "B"
				end
				return if (math.atan2(dz, dx) / TAU * 2 + j * 0.14) % 1 < 0.3 then "T" else "S"
			end
			for _, p in clouds do
				local x, y, z = dx - p.x, j - p.y, dz - p.z
				local along = x * p.tx + z * p.tz
				local out = x * p.tz - z * p.tx
				if y > -0.6 and (along * along + out * out + y * y <= 3.1 or ((math.abs(along) - 1.9) ^ 2 + out * out + y * y <= 1.3)) then
					return if y < 0.5 then "G" else "W"
				end
				if y <= -0.6 and y > -2.6 and math.abs(along - (y + 1.5) * 0.6) < 0.5 and math.abs(out) < 0.5 then
					return "Y"
				end
			end
			return nil
		end,
		light = rgb(255, 230, 90),
		particles = rgb(140, 200, 255),
	}
end

LOST.Secret = function() -- Dragon Egg: overlapping jade and obsidian scales with molten gold between them, horns, and claws that hold it
	local n, ny = 13, 12
	local inside, surface, c = eggTester(n, ny, 3.6)
	return {
		nx = n, ny = ny + 3, nz = n, vox = 0.45,
		palette = { S = rgb(14, 128, 90), T = rgb(90, 224, 150), U = rgb(30, 164, 108), D = rgb(26, 28, 38), E = rgb(70, 76, 98), N = rgb(255, 130, 10), H = rgb(255, 226, 160), G = rgb(236, 160, 40) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, U = { name = "Shell" }, D = { name = "Shell" }, E = { name = "Shell" }, N = { name = "Glow", material = NEON }, H = { name = "Detail" }, G = { name = "Detail", material = Enum.Material.Foil } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local ax, az = math.abs(dx), math.abs(dz)
			-- four claws hold it at the bottom
			if ax == az and ((j == 1 and (ax == 3 or ax == 4)) or (j == 2 and ax == 4)) then
				return "G"
			elseif ax == az and ax == 4 and (j == 3 or j == 4) then
				return "H"
			end
			-- horns: out, up and back in
			if dz == 0 and ((j == ny - 1 and ax == 3) or (j == ny and (ax == 3 or ax == 4)) or (j == ny + 1 and (ax == 4 or ax == 5))) then
				return "H"
			elseif dz == 0 and ((j == ny + 2 and ax == 5) or (j == ny + 3 and ax == 4)) then
				return "G"
			end
			-- Rows of tongue-shaped scales, three voxels high, every other row shifted by half a scale.
			-- They lie one voxel above the glowing egg inside, which shows between their tips.
			local row, v = math.floor((j - 1) / 3), (j - 1) % 3
			local count = if row == 3 then 4 else 8
			local u = math.atan2(dz, dx) / TAU * count + (row % 2) * 0.5
			local off = math.abs(u % 1 - 0.5)
			local covered = v == 2 or off < (if v == 1 then 0.4 else 0.2)
			if inside(i, j, k) then
				if covered then -- under a scale: only needed where it can be seen from above
					return if inside(i, j + 1, k) then nil else "S"
				end
				return if surface(i, j, k) then "N" else nil
			end
			if covered and (inside(i + 1, j, k) or inside(i - 1, j, k) or inside(i, j, k + 1) or inside(i, j, k - 1)) then
				local kind = (math.floor(u) % count + row * 2) % 4 -- neighbours have different colours
				if kind == 1 then
					return if v == 0 then "E" else "D"
				end
				return if v == 0 then "T" elseif kind % 2 == 0 then "U" else "S"
			end
			return nil
		end,
		light = rgb(255, 180, 60),
		particles = rgb(255, 170, 40),
	}
end

GALACTIC.Common = function() -- Slime Egg: alien goo dripping down a violet egg, one big sleepy eye looks out
	local n, ny = 11, 10
	local inside, surface, c = eggTester(n, ny, 3.5)
	local eye = {
		".GGG.",
		"GGGGG",
		"WWMMW",
		"WWKMW",
		".WWW.",
	}
	return {
		nx = n, ny = ny + 3, nz = n, vox = 0.48,
		palette = { S = rgb(92, 50, 150), T = rgb(130, 80, 200), G = rgb(140, 240, 30), H = rgb(205, 255, 110), W = rgb(255, 255, 255), M = rgb(255, 60, 190), K = rgb(20, 12, 30) },
		styles = { S = { name = "Shell" }, T = { name = "Shell" }, G = { name = "Shell" }, H = { name = "Detail", transparency = 0.2 }, W = { name = "Detail" }, M = { name = "Detail" }, K = { name = "Detail" } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local a = math.atan2(dz, dx)
			local d2 = dx * dx + dz * dz
			if j > ny then -- goo on top and a bubble
				if j == ny + 1 and d2 <= 2 then
					return "G"
				end
				return if (j == ny + 3 and dx == -1 and dz == 0) or (j == ny + 2 and dx == 1 and dz == 1) then "H" else nil
			end
			if k == 2 then
				local p = pixel(eye, 3 - dx, j - 3)
				if p then
					return p
				end
			end
			local drip = math.min(7, 5.4 + 2.6 * math.sin(a * 5 + 0.4))
			if inside(i, j, k) then
				return if not surface(i, j, k) then nil elseif hash(i, j, k, 7) == 0 then "T" else "S"
			end
			if j == 1 and d2 <= (4.4 + 0.9 * math.sin(a * 3)) ^ 2 then
				return "G"
			end
			if j >= drip and (inside(i + 1, j, k) or inside(i - 1, j, k) or inside(i, j, k + 1) or inside(i, j, k - 1)) then
				return if hash(i, j, k, 14) == 0 then "H" else "G"
			end
			return nil
		end,
		light = rgb(170, 255, 70),
	}
end

GALACTIC.Uncommon = function() -- Capsule Egg: metal escape pod on three legs, somebody looks out of the porthole
	local n, ny = 13, 11
	local inside, surface, c = eggTester(n, ny, 3.7)
	local port = {
		".PPP.",
		"PCCCP",
		"PKCKP",
		"PCCCP",
		".PPP.",
	}
	local legs = { math.pi / 2, math.pi / 2 + TAU / 3, math.pi / 2 - TAU / 3 }
	return {
		nx = n, ny = ny + 4, nz = n, vox = 0.45,
		palette = { S = rgb(150, 160, 190), D = rgb(86, 92, 122), R = rgb(226, 232, 246), P = rgb(238, 242, 250), C = rgb(20, 220, 255), K = rgb(16, 30, 60), M = rgb(255, 40, 170), L = rgb(60, 62, 86), G = rgb(150, 255, 30) },
		styles = { S = { name = "Shell", material = Enum.Material.Metal }, D = { name = "Shell", material = Enum.Material.Metal }, R = { name = "Shell" }, P = { name = "Detail" }, C = { name = "Glow", material = NEON }, K = { name = "Detail" }, M = { name = "Glow", material = NEON }, L = { name = "Detail", material = Enum.Material.Metal }, G = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local a = math.atan2(dz, dx)
			local d = math.sqrt(dx * dx + dz * dz)
			local e = j - 2
			if e > ny then
				return if d == 0 then (if e == ny + 2 then "M" else "L") else nil -- beacon
			end
			for _, l in legs do
				if turn(a, l) * d < 0.8 and ((j == 1 and d > 4 and d < 6.4) or (j == 2 and d > 3.6 and d < 5) or (j == 3 and d > 2.4 and d < 4.4)) then
					return "L"
				end
			end
			if j <= 2 then
				return if j == 2 and d < 1.5 then "M" else nil -- engine
			end
			if k == 3 then
				local p = pixel(port, dx + 3, e - 3)
				if p then
					return p
				end
			end
			if not surface(i, e, k) then
				return nil
			end
			if dz == 0 and (e == 5 or e == 6) and math.abs(dx) == 4 then
				return "C" -- side windows
			elseif k > c and not inside(i, e, k + 1) and math.abs(dx) <= 1 and e >= 4 and e <= 7 then
				return if e == 6 and dx == -1 then "G" else "D" -- hatch on the back
			elseif e == 2 or e == 9 then
				return "D"
			elseif (e == 3 or e == 8) and dz > -3 then
				return if (if math.abs(dx) > math.abs(dz) then dz else dx) % 2 == 0 then "R" else "S" -- rivets
			elseif e == 11 then
				return "M"
			end
			return "S"
		end,
		light = rgb(90, 230, 255),
	}
end

GALACTIC.Rare = function() -- Saucer Egg: a flying saucer with lights all round, its pilot sits in the egg-shaped dome
	local n, ny = 15, 8
	local inside, surface, c = eggTester(n, ny + 3, 3.7)
	local hull = { 2.3, 4.4, 6.4, 7.3, 5.6 }
	local lights = { "L", "M", "C" }
	local pilot = {
		".GGG.",
		"GKGKG",
		"GKGKG",
		".GGG.",
		"..G..",
	}
	return {
		nx = n, ny = 13, nz = n, vox = 0.43,
		palette = { S = rgb(122, 128, 160), D = rgb(66, 68, 98), T = rgb(176, 184, 212), Q = rgb(120, 225, 255), G = rgb(130, 235, 40), K = rgb(16, 12, 28), L = rgb(130, 255, 20), M = rgb(255, 40, 180), C = rgb(0, 210, 255) },
		styles = { S = { name = "Shell", material = Enum.Material.Metal }, D = { name = "Shell", material = Enum.Material.Metal }, T = { name = "Shell", material = Enum.Material.Metal }, Q = { name = "Detail", transparency = 0.7 }, G = { name = "Body" }, K = { name = "Body" }, L = { name = "Glow", material = NEON }, M = { name = "Glow", material = NEON }, C = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local d = math.sqrt(dx * dx + dz * dz)
			local r = hull[j]
			if r then
				if d > r or (d < 3.5 and (j == 3 or j == 4)) then
					return nil -- (hollow in the middle)
				elseif j == 1 then
					return "L" -- landing light
				elseif j == 4 and d > 6 then
					local s = math.floor(math.atan2(dz, dx) / TAU * 24 + 0.5) % 24
					return if s % 2 == 0 then lights[(s // 2) % 3 + 1] else "D"
				end
				return if j == 5 then "T" elseif j == 4 then "S" else "D"
			end
			local e = j - 2
			if surface(i, e, k) then
				return "Q"
			elseif math.abs(dz) <= 1 and inside(i, e, k) then
				local p = pixel(pilot, dx + 3, j - 5)
				return if p == "K" and dz == 0 then "G" else p
			end
			return nil
		end,
		light = rgb(170, 255, 90),
		particles = rgb(255, 120, 220),
	}
end

GALACTIC.Epic = function() -- Planet Egg: a tiny living planet with a happy face, clouds and its own moon
	local n, ny = 15, 11
	local inside, surface, c = eggTester(n, ny, 4.4)
	-- land: middle (direction) and size
	local lands = { { 0.8, 0.6, -0.45, 0.62 }, { -1, -0.45, -0.25, 0.62 }, { -0.5, 0.75, 0.6, 0.6 }, { 0.7, -0.35, 0.75, 0.75 } }
	-- clouds: direction, height, half width
	local clouds = { { -2.2, 9, 0.75 }, { -0.35, 3, 0.55 }, { 1.3, 7, 0.7 }, { 2.9, 5, 0.5 } }
	local face = {
		".K...K.",
		".K...K.",
		"P.K.K.P",
		"...K...",
	}
	return {
		nx = n, ny = ny + 1, nz = n, vox = 0.44,
		palette = { S = rgb(40, 130, 235), G = rgb(80, 200, 80), W = rgb(255, 255, 255), K = rgb(20, 26, 60), P = rgb(255, 130, 170), M = rgb(220, 212, 236), D = rgb(160, 150, 190) },
		styles = { S = { name = "Shell" }, G = { name = "Shell", material = Enum.Material.Grass }, W = { name = "Detail" }, K = { name = "Detail" }, P = { name = "Detail" }, M = { name = "Detail" }, D = { name = "Detail" } },
		fn = function(i, j, k)
			local dx, dy, dz = i - c, j - 5.5, k - c
			local mx, my, mz = dx - 6, j - 10, dz + 1
			if mx * mx + my * my + mz * mz <= 2 then -- moon
				return if my == 0 and (mx + mz) % 2 == 0 and mz < 0 then "D" else "M"
			end
			if not inside(i, j, k) then
				if inside(i + 1, j, k) or inside(i - 1, j, k) or inside(i, j, k + 1) or inside(i, j, k - 1) then
					local a = math.atan2(dz, dx)
					for _, p in clouds do
						if (j == p[2] and turn(a, p[1]) < p[3]) or (j == p[2] + 1 and turn(a, p[1] + 0.1) < p[3] * 0.5) then
							return "W"
						end
					end
				end
				return nil
			end
			if not surface(i, j, k) then
				return nil
			end
			local p = if k < c and not inside(i, j, k - 1) then pixel(face, dx + 4, j - 3) else nil
			if p then
				return p
			elseif j == ny then
				return "W"
			end
			local m = math.sqrt(dx * dx + dy * dy + dz * dz)
			for _, l in lands do
				local s = math.sqrt(l[1] ^ 2 + l[2] ^ 2 + l[3] ^ 2)
				if (dx / m - l[1] / s) ^ 2 + (dy / m - l[2] / s) ^ 2 + (dz / m - l[3] / s) ^ 2 < l[4] ^ 2 then
					return "G"
				end
			end
			return "S"
		end,
		light = rgb(120, 200, 255),
		particles = rgb(230, 245, 255),
	}
end

GALACTIC.Legendary = function() -- Alien Egg: glowing veins, a flower of petals opening on top, tentacle roots
	local n, ny = 15, 11
	local inside, surface, c = eggTester(n, ny, 4.2)
	local veins = {
		"N...N",
		"N..N.",
		".NN..",
		".N...",
		".N..N",
		"..NN.",
		"..N..",
		"..N..",
	}
	return {
		nx = n, ny = ny + 3, nz = n, vox = 0.43,
		palette = { S = rgb(62, 30, 104), N = rgb(0, 235, 225), P = rgb(255, 60, 190), Q = rgb(150, 40, 150), R = rgb(110, 60, 170), L = rgb(150, 255, 40) },
		styles = { S = { name = "Shell" }, N = { name = "Glow", material = NEON }, P = { name = "Detail" }, Q = { name = "Shell" }, R = { name = "Shell" }, L = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			local dx, dz = i - c, k - c
			local a = math.atan2(dz, dx)
			local d = math.sqrt(dx * dx + dz * dz)
			-- petals: four, curling outwards
			if j >= ny - 1 then
				local up = j - (ny - 1)
				local off = turn(a, math.floor(a / (TAU / 4) + 0.5) * TAU / 4) * d
				local reach = ({ 2, 2.6, 3.4, 4.4, 5 })[up + 1]
				if off <= ({ 1.9, 2.2, 2.2, 1.5, 0.6 })[up + 1] and d >= reach - 0.3 and d < reach + 1.4 then
					return if d < reach + 0.6 then "P" else "Q"
				end
				if up <= 2 and d <= (if up == 2 then 0.5 else 1.5) then
					return "L"
				end
			end
			if inside(i, j, k) then
				if surface(i, j, k) then
					local side = if k < c then 1 else -1
					if not inside(i, j, k - side) and pixel(veins, dx * side + 3, j - 1) or not inside(i + (if i < c then -1 else 1), j, k) and pixel(veins, dz + 3, j - 1) then
						return "N"
					end
					return "S"
				end
				return nil
			end
			-- roots
			local arm = math.floor(a / TAU * 6 + 0.5)
			local wob = turn(a, arm * TAU / 6 + 0.22 * math.sin(d * 1.3 + arm)) * d
			if wob < 0.8 and d < 7.2 then
				if (j == 1 and d > 2) or (j == 2 and (d < 4.2 or d > 6.2)) then
					return if j == 2 and d > 6.2 then "N" else "R"
				end
			end
			return nil
		end,
		light = rgb(80, 255, 230),
		particles = rgb(255, 120, 220),
	}
end

GALACTIC.Mythic = function() -- Galaxy Egg: a two-armed spiral galaxy wrapped round a piece of the night sky
	local n, ny = 13, 13
	local _, surface, c = eggTester(n, ny, 5.1)
	return {
		nx = n, ny = ny, nz = n, vox = 0.41,
		palette = { S = rgb(12, 8, 34), W = rgb(255, 236, 150), M = rgb(255, 50, 190), V = rgb(130, 50, 255), C = rgb(0, 200, 255), Y = rgb(255, 255, 255) },
		styles = { S = { name = "Shell" }, W = { name = "Glow", material = NEON }, M = { name = "Glow", material = NEON }, V = { name = "Glow", material = NEON }, C = { name = "Glow", material = NEON }, Y = { name = "Glow", material = NEON } },
		fn = function(i, j, k)
			if not surface(i, j, k) then
				return nil
			end
			local x, y, z = i - c, j - 6.4, k - c
			local from = math.atan2(math.sqrt(x * x + y * y), math.abs(z)) -- 0 in the middle of the galaxy
			if from < 0.32 then
				return "W"
			end
			local arm = math.abs(math.sin(math.atan2(y, x * (if z < 0 then 1 else -1)) - from * 2.6))
			if arm < 0.5 then
				return if from < 0.75 then "M" elseif from < 1.1 then "V" else "C"
			end
			local h = hash(i, j, k, 19)
			return if h == 0 then "Y" else "S"
		end,
		light = rgb(190, 110, 255),
		particles = rgb(255, 170, 240),
	}
end

GALACTIC.Secret = function() -- Universe Egg: a blazing star with two crossed rings and little planets on them
	local n, ny = 17, 15
	local c, cy = 9, 8
	local tilt = math.rad(38)
	local ca, sa = math.cos(tilt), math.sin(tilt)
	-- planets: ring, place on the ring, colour (the first ones are bigger)
	local planets = {}
	for q, p in { { 1, 0.45, "B" }, { -1, 2.7, "O" }, { 1, 2.4, "P" }, { 1, 3.9, "R" }, { -1, 1.2, "R" }, { -1, 5.5, "G" } } do
		local u, w = math.cos(p[2] :: number) * 7, math.sin(p[2] :: number) * 7
		table.insert(planets, { x = math.floor(u * ca + 0.5), y = math.floor(u * sa * (p[1] :: number) + 0.5), z = math.floor(w + 0.5), big = q <= 2, color = p[3] :: string })
	end
	return {
		nx = n, ny = ny, nz = n, vox = 0.4,
		palette = { S = rgb(255, 110, 10), W = rgb(255, 214, 86), C = rgb(0, 200, 255), M = rgb(255, 40, 190), B = rgb(50, 120, 255), R = rgb(255, 90, 60), G = rgb(80, 220, 110), P = rgb(190, 110, 255), O = rgb(255, 214, 150) },
		styles = { S = { name = "Shell", material = NEON }, W = { name = "Shell", material = NEON }, C = { name = "Glow", material = NEON }, M = { name = "Glow", material = NEON }, B = { name = "Detail" }, R = { name = "Detail" }, G = { name = "Detail" }, P = { name = "Detail" }, O = { name = "Detail" } },
		fn = function(i, j, k)
			local x, y, z = i - c, j - cy, k - c
			for _, p in planets do
				local px, py, pz = x - p.x, y - p.y, z - p.z
				local cube = px >= 0 and px <= 1 and py >= 0 and py <= 1 and pz >= 0 and pz <= 1
				if cube or (p.big and px * px + py * py + pz * pz <= 2) then
					return p.color
				end
			end
			for s = -1, 1, 2 do
				local u, v = x * ca + y * sa * s, -x * sa * s + y * ca
				local d = math.sqrt(u * u + z * z)
				if math.abs(v) < 0.55 and d > 6.45 and d < 7.55 then
					return if s == 1 then "C" else "M"
				end
			end
			local r = eggRadius((y + 4.5) / 9, 3.8)
			local d = math.sqrt(x * x + z * z)
			if d <= r + 0.2 and math.abs(y) <= 4 then
				if d < 2 and math.abs(y) <= 2 then
					return nil -- hollow
				end
				return if (math.atan2(z, x) / TAU * 4 + y * 0.2) % 1 < 0.22 then "S" else "W"
			end
			-- rays
			local reach = math.abs(x) + math.abs(y) + math.abs(z)
			return if (reach == math.abs(x) or reach == math.abs(z) or reach == math.abs(y)) and reach <= (if y ~= 0 then 6 else 4) then "W" else nil
		end,
		light = rgb(255, 225, 130),
		particles = rgb(255, 225, 120),
	}
end

local VARIANT_LOOKS = {
	Shiny = { color = rgb(200, 255, 255), material = Enum.Material.Neon, blend = 0.45 },
	Golden = { color = rgb(255, 200, 40), material = Enum.Material.Foil, blend = 0.75 },
	Diamond = { color = rgb(150, 235, 255), material = Enum.Material.Glass, blend = 0.8 },
}

---------------------------------------------------------------------------
-- Pixel eggs (ReplicatedStorage.EggModels, made by assets/voxel/voxegg.py)
---------------------------------------------------------------------------
-- Every egg has one small effect of its own: { kind, colour }. An egg file can set another one ("fx").
local SIGNATURE: { [number]: { [string]: { any } } } = {
	[1] = {
		Common = { "bubbles", rgb(210, 245, 255) },
		Uncommon = { "drips", rgb(140, 230, 120) },
		Rare = { "bubbles", rgb(255, 190, 220) },
		Epic = { "stardust", rgb(255, 160, 210) },
		Legendary = { "stardust", rgb(255, 240, 190) },
		Mythic = { "embers", rgb(255, 130, 40) },
		Secret = { "sparks", rgb(60, 255, 230) },
	},
	[2] = {
		Common = { "stardust", rgb(255, 255, 255) },
		Uncommon = { "snow", rgb(190, 240, 255) },
		Rare = { "stardust", rgb(255, 240, 160) },
		Epic = { "smoke", rgb(230, 110, 255) },
		Legendary = { "stardust", rgb(255, 210, 120) },
		Mythic = { "sparks", rgb(255, 220, 120) },
		Secret = { "embers", rgb(255, 150, 60) },
	},
	[3] = {
		Common = { "stardust", rgb(255, 190, 225) },
		Uncommon = { "bubbles", rgb(255, 210, 225) },
		Rare = { "stardust", rgb(255, 220, 90) },
		Epic = { "sparks", rgb(60, 255, 150) },
		Legendary = { "bubbles", rgb(150, 220, 255) },
		Mythic = { "stardust", rgb(255, 255, 255) },
		Secret = { "smoke", rgb(190, 150, 255) },
	},
	[4] = {
		Common = { "drips", rgb(255, 180, 50) },
		Uncommon = { "smoke", rgb(225, 205, 165) },
		Rare = { "snow", rgb(225, 245, 255) },
		Epic = { "stardust", rgb(120, 230, 220) },
		Legendary = { "smoke", rgb(120, 255, 130) },
		Mythic = { "sparks", rgb(255, 245, 140) },
		Secret = { "embers", rgb(255, 90, 50) },
	},
	[5] = {
		Common = { "drips", rgb(140, 255, 70) },
		Uncommon = { "bubbles", rgb(150, 240, 255) },
		Rare = { "sparks", rgb(150, 255, 90) },
		Epic = { "snow", rgb(255, 255, 255) },
		Legendary = { "stardust", rgb(90, 255, 230) },
		Mythic = { "stardust", rgb(255, 170, 240) },
		Secret = { "embers", rgb(255, 225, 120) },
	},
}

-- how the effects look: few, small and slow. size = start, middle, end (studs)
local DOT, STAR, CLOUD = "rbxasset://textures/whiteCircle.png", "rbxasset://textures/particles/sparkles_main.dds", "rbxasset://textures/particles/smoke_main.dds"
local EFFECTS: { [string]: any } = {
	bubbles = { texture = DOT, size = { 0.08, 0.2, 0.26 }, clear = { 0.35, 1 }, life = { 1.2, 2.2 }, rate = 2.5, speed = { 0.2, 0.6 }, push = 2.2, glow = 0.4 },
	snow = { texture = DOT, size = { 0.12, 0.12, 0.05 }, clear = { 0.1, 0.8 }, life = { 1.4, 2.4 }, rate = 4, speed = { 0.2, 0.5 }, push = -0.9, glow = 0.5 },
	drips = { texture = DOT, size = { 0.2, 0.16, 0.08 }, clear = { 0.05, 0.6 }, life = { 0.7, 1.1 }, rate = 2.5, speed = { 0, 0.1 }, push = -5, glow = 0.7 },
	sparks = { texture = STAR, size = { 0.35, 0.2, 0 }, clear = { 0, 0.4 }, life = { 0.25, 0.6 }, rate = 5, speed = { 2, 5 }, push = -4, glow = 1 },
	stardust = { texture = STAR, size = { 0, 0.4, 0 }, clear = { 0, 0 }, life = { 0.8, 1.6 }, rate = 4, speed = { 0, 0.4 }, push = 0.3, glow = 1 },
	embers = { texture = DOT, size = { 0.16, 0.1, 0 }, clear = { 0, 0.3 }, life = { 1, 1.8 }, rate = 5, speed = { 0.4, 1.2 }, push = 2.5, glow = 1 },
	smoke = { texture = CLOUD, size = { 0.5, 1.1, 1.5 }, clear = { 0.72, 1 }, life = { 1.2, 2 }, rate = 2.5, speed = { 0.2, 0.6 }, push = 0.8, glow = 0.3 },
}

local function templateOf(set: number, rarity: string): Model?
	local folder = ReplicatedStorage:FindFirstChild("EggModels")
	local template = folder and folder:FindFirstChild(`{set}_{rarity}`)
	local whole, broken = template and template:FindFirstChild("Whole"), template and template:FindFirstChild("Broken")
	if not template or not template:IsA("Model") or not whole or not broken then
		return nil
	end
	-- on a screen that is still joining it may be there without all of its parts: then the old look, never half an egg
	local have, want = #whole:GetChildren(), template:GetAttribute("Parts")
	if have == 0 or (type(want) == "number" and have + #broken:GetChildren() < want) then
		return nil
	end
	return template
end

-- which egg set a world really uses (worlds without eggs of their own have The Ocean's)
local function setOf(rarity: string, world: number?): number
	return if world and WORLD_DESIGNS[world] and WORLD_DESIGNS[world][rarity] then world else 1
end

-- On a client: loads the meshes of the breaking twin before the hatch show needs them. They are used nowhere else, so
-- without this the first egg of a kind would crack open unseen. Doesn't wait; every kind is loaded once.
local loaded: { [Model]: boolean } = {}
function ClamBuilder.preload(rarity: string, world: number?)
	local template = templateOf(setOf(rarity, world), rarity)
	if not template or loaded[template] then
		return
	end
	loaded[template] = true
	task.spawn(function()
		pcall(function()
			ContentProvider:PreloadAsync((template:FindFirstChild("Broken") :: Instance):GetChildren())
		end)
	end)
end

-- The boxes the tool wrote for an egg, in studs at scale 1 from the middle of its base. "Leaks" = where light comes out
-- of the shell before it hatches (client/EggLife); nil for the old voxel eggs.
type Box = { pos: Vector3, size: Vector3, order: number, piece: number }
local function boxes(text: any): { Box }
	local out = {}
	if type(text) == "string" then
		for one in text:gmatch("[^;]+") do
			local n = {}
			for v in one:gmatch("%S+") do
				table.insert(n, tonumber(v) or 0)
			end
			table.insert(out, { pos = Vector3.new(n[1], n[2], n[3]), size = Vector3.new(n[4], n[5], n[6]), order = n[7] or 0, piece = n[8] or 0 })
		end
	end
	return out
end

-- `high` = how high the biggest Shell part of the egg is, to know the size it was built in
function ClamBuilder.leaks(rarity: string, world: number?, high: number): { Box }?
	local template = templateOf(setOf(rarity, world), rarity)
	if not template then
		return nil
	end
	local own = 0
	for _, p in (template:FindFirstChild("Whole") :: Instance):GetChildren() do
		if p:IsA("BasePart") and p.Name == "Shell" then
			own = math.max(own, p.Size.Y)
		end
	end
	local out = boxes(template:GetAttribute("Leaks"))
	if own > 0 and high > 0 then
		for _, b in out do
			b.pos *= high / own
			b.size *= high / own
		end
	end
	return out
end

local function newRoot(model: Model): Part
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.one
	root.Transparency = 1
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.Anchored = true
	root.CFrame = CFrame.identity
	root.Parent = model
	model.PrimaryPart = root
	return root
end

local function copyPart(src: MeshPart): MeshPart
	local p = src:Clone()
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.Massless = true
	return p
end

-- which parts wear the skin of a variant: the shell, and bits of it that turn round the egg. Golden and Diamond go
-- over the leaves and roots too: on some eggs those hide nearly all of the shell. What glows keeps its own light.
local function wears(p: BasePart, variant: string?): boolean
	if p.Name == "Shell" or p:GetAttribute("Skin") == true then
		return true
	end
	return (variant == "Golden" or variant == "Diamond") and p.Name ~= "Glow" and p.Material ~= Enum.Material.Neon
end

-- Golden and Diamond: the same picture trick as the golden fish. Shiny: a thin veil of light over the shell.
local function dress(shell: MeshPart, variant: string, color: Color3): MeshPart?
	if variant == "Golden" or variant == "Diamond" then
		FishSkins.apply(shell, variant)
		shell.Reflectance = if variant == "Golden" then 0.12 else 0.2
		return nil
	elseif shell.Name ~= "Shell" then
		return nil -- (a veil on something that turns would need a joint of its own)
	end
	local veil = shell:Clone()
	veil.Name = "Veil"
	veil:ClearAllChildren()
	veil.TextureContent = Content.none
	veil.Material = Enum.Material.Neon
	veil.Color = color
	veil.Transparency = 0.74
	veil.Size = shell.Size + Vector3.one * 0.05
	return veil
end

local function emitter(kind: string, color: Color3, s: number): ParticleEmitter?
	local e = EFFECTS[kind]
	if not e then
		return nil
	end
	local p = Instance.new("ParticleEmitter")
	p.Name = "Signature"
	p.Texture = e.texture
	p.Color = ColorSequence.new(color)
	p.LightEmission = e.glow
	p.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, e.size[1] * s), NumberSequenceKeypoint.new(0.5, e.size[2] * s), NumberSequenceKeypoint.new(1, e.size[3] * s) })
	p.Transparency = NumberSequence.new(e.clear[1], e.clear[2])
	p.Lifetime = NumberRange.new(e.life[1], e.life[2])
	p.Rate = e.rate
	p.Speed = NumberRange.new(e.speed[1] * s, e.speed[2] * s)
	p.Acceleration = Vector3.new(0, e.push * s, 0)
	p.Rotation = NumberRange.new(0, 360)
	p.SpreadAngle = Vector2.new(25, 25)
	-- from the skin of the egg, not from its middle
	p.Shape = Enum.ParticleEmitterShape.Sphere
	p.ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface
	return p
end

local function buildPixel(template: Model, rarity: string, variant: string?, s: number, set: number): (Model, Part)
	local look = variant and VARIANT_LOOKS[variant]
	local model = Instance.new("Model")
	model.Name = rarity .. "Egg"
	local root = newRoot(model)
	local shell: MeshPart? = nil
	local function add(p: MeshPart)
		p.Size *= s
		local at = p.CFrame
		p.CFrame = at - at.Position + at.Position * s
		p.Anchored = false
		p.Parent = model
		if p.Name == "Orbit" then
			-- a joint the client can turn, for eggs in nests and in your hands (client/EggFx)
			local joint = Instance.new("Weld")
			joint.Name = "OrbitWeld"
			joint.Part0, joint.Part1, joint.C0 = root, p, p.CFrame
			joint.Parent = p
			CollectionService:AddTag(p, "EggOrbit")
		else
			local weld = Instance.new("WeldConstraint")
			weld.Part0, weld.Part1 = root, p
			weld.Parent = p
		end
		if p.Name == "Shell" and (not shell or p.Size.Magnitude > shell.Size.Magnitude) then
			shell = p
		end
	end
	for _, src in (template:FindFirstChild("Whole") :: Instance):GetChildren() do
		if src:IsA("MeshPart") then
			local p = copyPart(src)
			local veil = if look and wears(p, variant) then dress(p, variant :: string, look.color) else nil
			add(p)
			if veil then
				add(veil)
			end
		end
	end

	-- the egg's own effect, and sparkles for the special ones
	local sign = (SIGNATURE[set] or {})[rarity]
	local kind, color = template:GetAttribute("Fx"), template:GetAttribute("FxColor")
	if type(kind) ~= "string" or kind == "" then
		kind = if sign then sign[1] else "none"
	end
	if typeof(color) ~= "Color3" then
		color = if sign then sign[2] else Color3.new(1, 1, 1)
	end
	local own = emitter(kind :: string, if look then look.color:Lerp(color :: Color3, 0.4) else color :: Color3, s)
	if own then
		own.Parent = shell or root
	end
	if look then
		local sparkle = emitter("stardust", look.color, s) :: ParticleEmitter
		sparkle.Name = "VariantSparkles"
		sparkle.Rate = 6
		sparkle.Parent = shell or root
	end
	return model, root
end

-- the breaking twin: the same names, attributes and pieces as the voxel version below
local function crackPixel(template: Model, rarity: string, variant: string?): (Model, Part)
	local model = Instance.new("Model")
	model.Name = rarity .. "Egg"
	local root = newRoot(model)
	local subs: { [number]: Model } = {}
	local function subOf(n: number): Model
		local sub = subs[n]
		if not sub then
			sub = Instance.new("Model")
			sub.Name = "Piece"
			sub.Parent = model
			subs[n] = sub
		end
		return sub
	end
	local broken = template:FindFirstChild("Broken") :: Instance
	for _, src in broken:GetChildren() do
		if src:IsA("MeshPart") then
			local p = copyPart(src)
			p.Anchored = true
			if (variant == "Golden" or variant == "Diamond") and wears(p, variant) then
				dress(p, variant :: string, VARIANT_LOOKS[variant :: string].color)
			end
			p.Parent = subOf(src:GetAttribute("Piece") or 0)
		end
	end
	-- the crack lines lie on the shell, unseen until Roll lights them
	for _, b in boxes(broken:GetAttribute("Cracks")) do
		local part = Instance.new("Part")
		part.Name = "Shell"
		part.Size = b.size
		part.CFrame = CFrame.new(b.pos)
		part.Transparency = 1
		part.Anchored = true
		part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
		part:SetAttribute("Crack", b.order)
		part:SetAttribute("Piece", b.piece) -- 6 = the bowl that stays standing
		part.Parent = subOf(b.piece)
	end
	for _, sub in subs do
		sub.WorldPivot = CFrame.new((sub:GetBoundingBox()).Position)
	end
	return model, root
end

-- the light of a pixel egg: its own colour, or the one of the old design
local function lightOf(template: Model, set: number, rarity: string): Color3
	local own = template:GetAttribute("Light")
	if typeof(own) == "Color3" then
		return own
	end
	local designs = WORLD_DESIGNS[set]
	return ((designs and designs[rarity]) or DESIGNS[rarity] or DESIGNS.Common)().light
end

function ClamBuilder.displayName(rarity: string, variant: string?, world: number?): string
	local name = Config.ClamNames[rarity] or (rarity .. " Egg")
	local own = world and WORLD_NAMES[world] and WORLD_NAMES[world][rarity]
	local w = world and Config.Worlds[world]
	if own then
		name = own -- worlds with their own egg set have their own names
	elseif w and w.eggPrefix then
		name = w.eggPrefix .. " " .. name
	end
	if variant and variant ~= "Normal" then
		return variant .. " " .. name
	end
	return name
end

function ClamBuilder.shellColor(rarity: string, variant: string?): Color3
	local look = variant and VARIANT_LOOKS[variant]
	if look then
		return look.color
	end
	return Config.Rarities[rarity].color
end

-- scale 1 = about 4 studs wide. `ring` adds a glowing pixel plate underneath (for eggs in the world).
-- `world` picks an egg set (2 Cosmic Depths, 3 Dream Rift, 4 / 5 The Lost Dimension: see Config.eggSet);
-- nil or 1 = The Ocean's eggs.
function ClamBuilder.build(rarity: string, variant: string?, scale: number?, ring: boolean?, world: number?): Model
	local s = scale or 1
	local own = setOf(rarity, world)
	local template = templateOf(own, rarity)
	if template then
		local model, root = buildPixel(template, rarity, variant, s, own)
		local look = variant and VARIANT_LOOKS[variant]
		local light = Instance.new("PointLight")
		light.Color = if look then look.color else lightOf(template, own, rarity)
		light.Range = 10 * s
		light.Brightness = 1.8
		light.Parent = root
		if ring then
			Voxel.makePart(model, root, Vector3.new(6.5, 0.2, 6.5) * s, Vector3.new(0, 0.1, 0), Config.Rarities[rarity].color, { name = "Ring", material = Enum.Material.Neon, transparency = 0.6 })
		end
		model:SetAttribute("Rarity", rarity)
		model:SetAttribute("Variant", variant or "Normal")
		model:SetAttribute("World", world or 1)
		model:SetAttribute("Pixel", true)
		return model
	end
	local set = world and WORLD_DESIGNS[world]
	local design = ((set and set[rarity]) or DESIGNS[rarity] or DESIGNS.Common)()
	local rarityColor = Config.Rarities[rarity].color
	local model = Instance.new("Model")
	model.Name = rarity .. "Egg"

	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(1, 1, 1)
	root.Transparency = 1
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.Anchored = true
	root.CFrame = CFrame.new()
	root.Parent = model
	model.PrimaryPart = root

	Voxel.volume(model, root, design.nx, design.ny, design.nz, design.vox * s, design.fn, design.palette, design.styles)

	local look = variant and VARIANT_LOOKS[variant]
	if look then
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") and d.Name == "Shell" then
				d.Color = look.color:Lerp(d.Color, 1 - look.blend)
				d.Material = look.material
				d.Transparency = if look.material == Enum.Material.Glass then 0.2 elseif look.material == Enum.Material.Neon then 0.1 else 0
				if variant == "Diamond" then
					d.Reflectance = 0.3
				end
			end
		end
	end

	local light = Instance.new("PointLight")
	light.Color = if look then look.color else design.light
	light.Range = 10 * s
	light.Brightness = 1.8
	light.Parent = root

	if design.particles or look then
		local p = Instance.new("ParticleEmitter")
		p.Color = ColorSequence.new(if look then look.color else design.particles :: Color3)
		p.LightEmission = 1
		p.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35 * s), NumberSequenceKeypoint.new(1, 0) })
		p.Lifetime = NumberRange.new(0.8, 1.5)
		p.Rate = 10
		p.Speed = NumberRange.new(1, 3)
		p.SpreadAngle = Vector2.new(60, 60)
		p.EmissionDirection = Enum.NormalId.Top
		p.Parent = root
	end

	if ring then
		Voxel.makePart(model, root, Vector3.new(6.5, 0.2, 6.5) * s, Vector3.new(0, 0.1, 0), rarityColor, { name = "Ring", material = Enum.Material.Neon, transparency = 0.6 })
	end
	model:SetAttribute("Rarity", rarity)
	model:SetAttribute("Variant", variant or "Normal")
	model:SetAttribute("World", world or 1)
	return model
end

-- The egg for the hatch animation (Roll): the same voxels as build(), split into a jagged top cap
-- and 5 side pieces that can burst apart. Voxels along the seams are single parts tagged
-- "Crack" (0 = nearest the top) so the crack lines can spread over the shell before it breaks.
-- Anchored, no welds: it is only ever drawn in a ViewportFrame. `variant` gives the shell its golden or diamond skin.
function ClamBuilder.buildCracking(rarity: string, world: number?, variant: string?): Model
	local own = setOf(rarity, world)
	local template = templateOf(own, rarity)
	if template then
		local model, root = crackPixel(template, rarity, variant)
		local light = Instance.new("PointLight")
		light.Color = lightOf(template, own, rarity)
		light.Range = 10
		light.Brightness = 1.8
		light.Parent = root
		return model
	end
	local set = world and WORLD_DESIGNS[world]
	local d = ((set and set[rarity]) or DESIGNS[rarity] or DESIGNS.Common)()
	local nx, ny, nz, vox = d.nx, d.ny, d.nz, d.vox
	local cx, cz = (nx + 1) / 2, (nz + 1) / 2
	local model = Instance.new("Model")
	model.Name = rarity .. "Egg"
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.one
	root.Transparency = 1
	root.CanCollide = false
	root.Anchored = true
	root.CFrame = CFrame.new()
	root.Parent = model
	model.PrimaryPart = root

	local function pieceOf(i: number, j: number, k: number): number
		local a = math.atan2(k - cz, i - cx)
		if j > ny * 0.62 + math.sin(a * 5) * 0.9 then
			return 0 -- jagged top cap
		end
		local zig = if j % 2 == 0 then 0.22 else -0.22
		return math.floor((a + math.pi + zig) / TAU * 5) % 5 + 1
	end
	local vals, pieces = {}, {}
	local function key(i: number, j: number, k: number): number
		return (j * 64 + i) * 64 + k
	end
	for j = 1, ny do
		for i = 1, nx do
			for k = 1, nz do
				local v = d.fn(i, j, k)
				if v then
					vals[key(i, j, k)] = v
					pieces[key(i, j, k)] = pieceOf(i, j, k)
				end
			end
		end
	end
	local function isCrack(i: number, j: number, k: number): boolean
		local p = pieces[key(i, j, k)]
		for _, o in { { 1, 0, 0 }, { -1, 0, 0 }, { 0, 1, 0 }, { 0, -1, 0 }, { 0, 0, 1 }, { 0, 0, -1 } } do
			local q = pieces[key(i + o[1], j + o[2], k + o[3])]
			if q and q ~= p and (q == 0 or (p ~= 0 and q > p)) then -- one voxel wide: only the lower-numbered side
				return true
			end
		end
		return false
	end
	local subs = {}
	for p = 0, 5 do
		local sub = Instance.new("Model")
		sub.Name = "Piece"
		sub.Parent = model
		subs[p] = sub
		Voxel.volume(sub, root, nx, ny, nz, vox, function(i, j, k)
			local kk = key(i, j, k)
			if pieces[kk] == p and not isCrack(i, j, k) then
				return vals[kk]
			end
			return nil
		end, d.palette, d.styles)
	end
	for j = 1, ny do
		for i = 1, nx do
			for k = 1, nz do
				local kk = key(i, j, k)
				local v = vals[kk]
				if v and isCrack(i, j, k) then
					local part = Voxel.makePart(subs[pieces[kk]], root, Vector3.one * vox, Vector3.new(i - cx, j - 0.5, k - cz) * vox, d.palette[v] or Color3.new(1, 0, 1), d.styles[v])
					part:SetAttribute("Crack", (ny - j) + math.sqrt((i - cx) ^ 2 + (k - cz) ^ 2) * 0.5)
				end
			end
		end
	end
	local look = if variant == "Golden" or variant == "Diamond" then VARIANT_LOOKS[variant] else nil
	for _, x in model:GetDescendants() do
		if x:IsA("WeldConstraint") then
			x:Destroy()
		elseif x:IsA("BasePart") then
			x.Anchored = true
			if look and x.Name == "Shell" then
				x.Color = look.color:Lerp(x.Color, 1 - look.blend)
			end
		end
	end
	for _, sub in subs do
		if #sub:GetChildren() == 0 then
			sub:Destroy()
		else
			sub.WorldPivot = CFrame.new((sub:GetBoundingBox()).Position)
		end
	end
	local light = Instance.new("PointLight")
	light.Color = d.light
	light.Range = 10
	light.Brightness = 1.8
	light.Parent = root
	return model
end

return ClamBuilder
