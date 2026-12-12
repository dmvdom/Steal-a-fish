-- Builds the pixelated eggs / shells / clams players steal. Every rarity has its own design:
-- Bubble Egg, Kelp Egg, Conch Shell, Coral Egg, Pearl Clam, Magma Egg, Abyss Egg.
-- PrimaryPart "Root" sits at the base; parts are welded to Root.
local Config = require(script.Parent.Config)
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
-- World egg sets: Cosmic Depths (world 2) and Dream Rift (world 3) have their own egg for every
-- rarity, themed to their areas. World 1 uses DESIGNS above.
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
}

local WORLD_DESIGNS: { [number]: { [string]: () -> Design } } = { [2] = {}, [3] = {} }
local COSMIC, DREAM = WORLD_DESIGNS[2], WORLD_DESIGNS[3]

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

local VARIANT_LOOKS = {
	Shiny = { color = rgb(200, 255, 255), material = Enum.Material.Neon, blend = 0.45 },
	Golden = { color = rgb(255, 200, 40), material = Enum.Material.Foil, blend = 0.75 },
	Diamond = { color = rgb(150, 235, 255), material = Enum.Material.Glass, blend = 0.8 },
}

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
-- `world` picks that world's egg set (Cosmic Depths / Dream Rift); nil or 1 = The Ocean's eggs.
function ClamBuilder.build(rarity: string, variant: string?, scale: number?, ring: boolean?, world: number?): Model
	local s = scale or 1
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
-- Anchored, no welds: it is only ever drawn in a ViewportFrame.
function ClamBuilder.buildCracking(rarity: string, world: number?): Model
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
	for _, x in model:GetDescendants() do
		if x:IsA("WeldConstraint") then
			x:Destroy()
		elseif x:IsA("BasePart") then
			x.Anchored = true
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
