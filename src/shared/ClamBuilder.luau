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
	local nx, ny = 7, 9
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
	local nx, ny = 7, 9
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
	local nx, ny = 7, 10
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

local VARIANT_LOOKS = {
	Shiny = { color = rgb(200, 255, 255), material = Enum.Material.Neon, blend = 0.45 },
	Golden = { color = rgb(255, 200, 40), material = Enum.Material.Foil, blend = 0.75 },
	Diamond = { color = rgb(150, 235, 255), material = Enum.Material.Glass, blend = 0.8 },
}

function ClamBuilder.displayName(rarity: string, variant: string?, world: number?): string
	local name = Config.ClamNames[rarity] or (rarity .. " Egg")
	local w = world and Config.Worlds[world]
	if w and w.eggPrefix then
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
function ClamBuilder.build(rarity: string, variant: string?, scale: number?, ring: boolean?): Model
	local s = scale or 1
	local design = (DESIGNS[rarity] or DESIGNS.Common)()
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
	return model
end

return ClamBuilder
