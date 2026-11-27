-- Blocky (pixel style) decorations for the six ocean biomes.
local Config = require(game.ReplicatedStorage.Shared.Config)
local Util = require(script.Parent.Util)
local D, cube, rock = Util.D, Util.cube, Util.rock

local Decor = {}

local HALF = Config.MAP_HALF_WIDTH
local DEPTH = Config.BIOME_DEPTH

local function floorY(i: number): number
	return Config.Biomes[i].floorY
end

local function spotter(rng: Random)
	return function(i: number): (number, number)
		local zStart = if i == 1 then -55 else -(i - 1) * DEPTH - Config.SLOPE_LENGTH - 2
		return rng:NextNumber(-HALF + 12, HALF - 12), rng:NextNumber(-i * DEPTH + 8, zStart)
	end
end

local function decorFolder(map: Folder, i: number): Folder
	local biome = (map:FindFirstChild("Biomes") :: Folder):FindFirstChild("Biome" .. i) :: Folder
	return Util.folder("Decor", biome)
end

-- stacked-cube coral that branches as it grows
local function coral(rng: Random, f: Instance, x: number, y: number, z: number, color: Color3, height: number, size: number)
	local cy, cx = y, x
	for s = 1, height do
		cube(f, cx, cy, z, size, color)
		if s > 1 and s % 2 == 0 then
			local dx = (if rng:NextNumber() < 0.5 then -1 else 1) * size
			cube(f, cx + dx, cy, z, size, color)
			cube(f, cx + dx, cy + size, z, size, color:Lerp(Color3.new(1, 1, 1), 0.3))
		end
		cy += size
		cx += rng:NextInteger(-1, 1) * size * 0.5
	end
	cube(f, cx, cy, z, size, color:Lerp(Color3.new(1, 1, 1), 0.4))
end

function Decor.reefKelpCoral(map: Folder)
	local rng = Random.new(7)
	local spot = spotter(rng)

	-- 1 Shallow Reef: small coral, rocks, sea grass, starfish
	do
		local f = decorFolder(map, 1)
		local y = floorY(1)
		local cols = { Color3.fromRGB(255, 120, 100), Color3.fromRGB(255, 185, 60), Color3.fromRGB(250, 110, 200), Color3.fromRGB(110, 220, 230) }
		for _ = 1, 55 do
			local x, z = spot(1)
			coral(rng, f, x, y, z, cols[rng:NextInteger(1, #cols)], rng:NextInteger(2, 4), 1.2)
		end
		for _ = 1, 30 do
			local x, z = spot(1)
			rock(f, x, y, z, rng:NextNumber(3, 7), Color3.fromRGB(160, 150, 135))
		end
		for _ = 1, 90 do
			local x, z = spot(1)
			for s = 0, rng:NextInteger(2, 4) - 1 do
				cube(f, x + (s % 2) * 0.3, y + s * 0.7, z, 0.7, Color3.fromRGB(80, 190 - s * 10, 90), Enum.Material.Grass)
			end
		end
		for _ = 1, 20 do
			local x, z = spot(1)
			D({ Size = Vector3.new(1.6, 0.3, 0.5), Position = Vector3.new(x, y + 0.15, z), Color = Color3.fromRGB(255, 110, 90), Parent = f })
			D({ Size = Vector3.new(0.5, 0.3, 1.6), Position = Vector3.new(x, y + 0.15, z), Color = Color3.fromRGB(255, 110, 90), Parent = f })
		end
	end

	-- 2 Kelp Forest: towering pixel kelp
	do
		local f = decorFolder(map, 2)
		local y = floorY(2)
		for _ = 1, 120 do
			local x, z = spot(2)
			local segs = rng:NextInteger(8, 18)
			local ox = 0
			for s = 0, segs - 1 do
				ox = math.floor(math.sin(s * 0.6 + x) * 1.5 + 0.5) * 0.8
				cube(f, x + ox, y + s * 1.6, z, 1.6, Color3.fromRGB(40 + s * 3, 120 + s * 5, 45), Enum.Material.Grass)
				if s % 3 == 1 then
					D({ Size = Vector3.new(2.4, 0.4, 1.2), Position = Vector3.new(x + ox + 1.8, y + s * 1.6 + 1, z), Color = Color3.fromRGB(90, 180, 60), Parent = f })
				end
			end
			D({ Size = Vector3.new(1, 1, 1), Position = Vector3.new(x + ox, y + segs * 1.6 + 0.5, z), Color = Color3.fromRGB(230, 200, 60), Material = Enum.Material.Neon, Parent = f })
		end
		for _ = 1, 22 do
			local x, z = spot(2)
			rock(f, x, y, z, rng:NextNumber(5, 10), Color3.fromRGB(95, 105, 95))
		end
	end

	-- 3 Coral Kingdom: giant coral towers + glowing anemones
	do
		local f = decorFolder(map, 3)
		local y = floorY(3)
		local cols = { Color3.fromRGB(255, 80, 150), Color3.fromRGB(255, 140, 60), Color3.fromRGB(170, 90, 255), Color3.fromRGB(255, 220, 80), Color3.fromRGB(80, 230, 200) }
		for _ = 1, 45 do
			local x, z = spot(3)
			coral(rng, f, x, y, z, cols[rng:NextInteger(1, #cols)], rng:NextInteger(5, 9), 2)
		end
		for _ = 1, 40 do
			local x, z = spot(3)
			local c = cols[rng:NextInteger(1, #cols)]
			cube(f, x, y, z, 2, c)
			for k = 0, 3 do
				local a = k * math.pi / 2
				D({ Size = Vector3.new(0.5, 1.8, 0.5), Position = Vector3.new(x + math.cos(a) * 0.7, y + 2.9, z + math.sin(a) * 0.7), Color = c:Lerp(Color3.new(1, 1, 1), 0.4), Material = Enum.Material.Neon, Parent = f })
			end
		end
		for _ = 1, 14 do
			local x, z = spot(3)
			rock(f, x, y, z, rng:NextNumber(5, 9), Color3.fromRGB(230, 170, 190))
		end
	end
end

function Decor.shipVentsAbyss(map: Folder)
	local rng = Random.new(11)
	local spot = spotter(rng)

	-- 4 Sunken Ship: two blocky wrecks, crates, barrels, treasure chests
	do
		local f = decorFolder(map, 4)
		local y = floorY(4)
		local wood, dark = Color3.fromRGB(120, 80, 45), Color3.fromRGB(80, 55, 35)
		local function ship(cx: number, cz: number, yaw: number, tilt: number)
			local base = CFrame.new(cx, y, cz) * CFrame.Angles(0, yaw, 0) * CFrame.Angles(0, 0, tilt)
			local function b(size: Vector3, off: Vector3, color: Color3, mat: Enum.Material?, collide: boolean?)
				return D({ Size = size, CFrame = base * CFrame.new(off), Color = color, Material = mat or Enum.Material.WoodPlanks, CanCollide = collide ~= false, Parent = f })
			end
			b(Vector3.new(16, 4, 56), Vector3.new(0, 2, 0), dark)
			b(Vector3.new(12, 3, 48), Vector3.new(0, -0.5, 0), dark)
			b(Vector3.new(2, 9, 54), Vector3.new(-8, 7, 0), wood)
			b(Vector3.new(2, 9, 36), Vector3.new(8, 7, -9), wood)
			b(Vector3.new(14, 2, 40), Vector3.new(0, 10, 4), wood)
			b(Vector3.new(12, 8, 12), Vector3.new(0, 15, 20), dark)
			b(Vector3.new(10, 6, 8), Vector3.new(0, 6, -31), dark)
			b(Vector3.new(6, 4, 6), Vector3.new(0, 10, -36), dark)
			b(Vector3.new(2, 38, 2), Vector3.new(0, 30, -4), wood, Enum.Material.Wood)
			b(Vector3.new(18, 1.5, 1.5), Vector3.new(0, 40, -4), wood, Enum.Material.Wood)
			b(Vector3.new(16, 14, 0.3), Vector3.new(0, 32, -3.3), Color3.fromRGB(225, 215, 185), Enum.Material.Fabric, false)
			b(Vector3.new(4, 3, 0.2), Vector3.new(2, 47, -4), Color3.fromRGB(25, 25, 25), Enum.Material.Fabric, false)
			for k = -2, 2 do
				b(Vector3.new(0.4, 1.6, 1.6), Vector3.new(-9.1, 6, k * 8), Color3.fromRGB(30, 30, 35), Enum.Material.Metal)
			end
		end
		ship(-120, -770, 0.4, 0.22)
		ship(170, -700, -0.9, -0.28)
		for _ = 1, 40 do
			local x, z = spot(4)
			if rng:NextNumber() < 0.5 then
				cube(f, x, y, z, 4, Color3.fromRGB(160, 115, 70), Enum.Material.WoodPlanks, true)
			else
				D({ Size = Vector3.new(3, 4, 3), Position = Vector3.new(x, y + 2, z), Color = Color3.fromRGB(120, 80, 50), Material = Enum.Material.Wood, CanCollide = true, Parent = f })
				D({ Size = Vector3.new(3.2, 0.4, 3.2), Position = Vector3.new(x, y + 3, z), Color = Color3.fromRGB(70, 70, 75), Material = Enum.Material.Metal, Parent = f })
			end
		end
		for _ = 1, 8 do
			local x, z = spot(4)
			D({ Size = Vector3.new(4, 2.4, 2.6), Position = Vector3.new(x, y + 1.2, z), Color = Color3.fromRGB(130, 75, 40), Material = Enum.Material.Wood, CanCollide = true, Parent = f })
			D({ Size = Vector3.new(4.2, 0.6, 2.8), Position = Vector3.new(x, y + 2.7, z), Color = Color3.fromRGB(255, 200, 50), Material = Enum.Material.Foil, Parent = f })
			for _ = 1, 4 do
				cube(f, x + rng:NextNumber(-1.4, 1.4), y + 2.8, z + rng:NextNumber(-0.6, 0.6), 0.6, Color3.fromRGB(255, 215, 60), Enum.Material.Neon)
			end
		end
		for _ = 1, 26 do
			local x, z = spot(4)
			rock(f, x, y, z, rng:NextNumber(4, 10), Color3.fromRGB(100, 95, 88))
		end
	end

	-- 5 Volcanic Vents: chimneys spitting smoke, lava cracks, obsidian
	do
		local f = decorFolder(map, 5)
		local y = floorY(5)
		for _ = 1, 30 do
			local x, z = spot(5)
			local h = rng:NextInteger(2, 5)
			for s = 0, h - 1 do
				cube(f, x, y + s * 3, z, 6 - s * 0.8, Color3.fromRGB(50 - s * 4, 42, 42), Enum.Material.Basalt, true)
			end
			local top = D({ Size = Vector3.new(3, 0.6, 3), Position = Vector3.new(x, y + h * 3 + 1.8, z), Color = Color3.fromRGB(255, 100, 20), Material = Enum.Material.Neon, Parent = f })
			local smoke = Instance.new("ParticleEmitter")
			smoke.Color = ColorSequence.new(Color3.fromRGB(90, 80, 80))
			smoke.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 2), NumberSequenceKeypoint.new(1, 8) })
			smoke.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.5), NumberSequenceKeypoint.new(1, 1) })
			smoke.Lifetime = NumberRange.new(3, 5)
			smoke.Rate = 4
			smoke.Speed = NumberRange.new(4, 8)
			smoke.Parent = top
			local light = Instance.new("PointLight")
			light.Color = Color3.fromRGB(255, 120, 40)
			light.Range = 18
			light.Brightness = 2
			light.Parent = top
		end
		for _ = 1, 45 do
			local x, z = spot(5)
			local len = rng:NextInteger(3, 8) * 2
			local size = if rng:NextNumber() < 0.5 then Vector3.new(len, 0.2, 1.2) else Vector3.new(1.2, 0.2, len)
			D({ Size = size, Position = Vector3.new(x, y + 0.08, z), Color = Color3.fromRGB(255, 90, 20), Material = Enum.Material.Neon, Parent = f })
		end
		for _ = 1, 28 do
			local x, z = spot(5)
			rock(f, x, y, z, rng:NextNumber(5, 12), Color3.fromRGB(35, 30, 32), Enum.Material.Basalt)
		end
	end

	-- 7 Abyssal Trench: glowing crystals, bioluminescent stalks, giant whale bones
	do
		local f = decorFolder(map, 7)
		local y = floorY(7)
		local glow = { Color3.fromRGB(140, 80, 255), Color3.fromRGB(40, 230, 255), Color3.fromRGB(255, 80, 220) }
		for _ = 1, 45 do
			local x, z = spot(7)
			local c = glow[rng:NextInteger(1, #glow)]
			for s = 0, rng:NextInteger(3, 7) - 1 do
				local size = 2.2 - s * 0.25
				local p = cube(f, x + (s % 2) * 0.4, y + s * size * 0.9, z, size, c, Enum.Material.Neon)
				p.Transparency = 0.1
				if s == 0 then
					local l = Instance.new("PointLight")
					l.Color = c
					l.Range = 16
					l.Brightness = 1.5
					l.Parent = p
				end
			end
		end
		for _ = 1, 70 do
			local x, z = spot(7)
			local c = glow[rng:NextInteger(1, #glow)]
			D({ Size = Vector3.new(0.4, 3, 0.4), Position = Vector3.new(x, y + 1.5, z), Color = c:Lerp(Color3.new(0, 0, 0), 0.5), Parent = f })
			cube(f, x, y + 3, z, 0.9, c, Enum.Material.Neon)
		end
		local bone = Color3.fromRGB(225, 220, 200)
		for w = 1, 2 do
			local bx, bz = if w == 1 then -150 else 140, if w == 1 then -1120 else -1240
			D({ Size = Vector3.new(4, 4, 60), Position = Vector3.new(bx, y + 2, bz), Color = bone, Material = Enum.Material.Marble, CanCollide = true, Parent = f })
			D({ Size = Vector3.new(14, 10, 16), Position = Vector3.new(bx, y + 5, bz - 36), Color = bone, Material = Enum.Material.Marble, CanCollide = true, Parent = f })
			for _, side in { -1, 1 } do
				cube(f, bx + side * 4, y + 7, bz - 40, 3, Color3.fromRGB(20, 20, 25))
			end
			for r = -4, 4 do
				for _, side in { -1, 1 } do
					D({ Size = Vector3.new(2, 2, 2), Position = Vector3.new(bx + side * 4, y + 3, bz + r * 6), Color = bone, Material = Enum.Material.Marble, Parent = f })
					D({ Size = Vector3.new(2, 10, 2), Position = Vector3.new(bx + side * 7, y + 8, bz + r * 6), Color = bone, Material = Enum.Material.Marble, Parent = f })
					D({ Size = Vector3.new(5, 2, 2), Position = Vector3.new(bx + side * 5, y + 14, bz + r * 6), Color = bone, Material = Enum.Material.Marble, Parent = f })
				end
			end
		end
	end
end


-- 6 Crystal Cave: hanging stalactites, stalagmites, glowing crystal clusters and mushrooms
function Decor.cave(map: Folder)
	local rng = Random.new(23)
	local spot = spotter(rng)
	local f = decorFolder(map, 6)
	local y = floorY(6)
	local ceiling = y + 30
	local rock = Color3.fromRGB(70, 65, 88)
	local crystals = { Color3.fromRGB(110, 220, 255), Color3.fromRGB(170, 120, 255), Color3.fromRGB(90, 255, 200) }
	for _ = 1, 70 do -- stalactites (stacked shrinking cubes hanging down)
		local x, z = spot(6)
		local s = rng:NextNumber(3, 6)
		for k = 0, rng:NextInteger(2, 4) do
			local size = s * (1 - k * 0.22)
			D({ Size = Vector3.new(size, size, size), Position = Vector3.new(x, ceiling - (k + 0.5) * size * 0.9, z), Color = rock:Lerp(Color3.new(0, 0, 0), k * 0.08), Material = Enum.Material.Slate, Parent = f })
		end
	end
	for _ = 1, 40 do -- stalagmites
		local x, z = spot(6)
		local s = rng:NextNumber(3, 5)
		for k = 0, rng:NextInteger(1, 3) do
			cube(f, x, y + k * s * 0.85, z, s * (1 - k * 0.25), rock, Enum.Material.Slate, k == 0)
		end
	end
	for _ = 1, 45 do -- crystal clusters
		local x, z = spot(6)
		local c = crystals[rng:NextInteger(1, #crystals)]
		for k = 1, 3 do
			local h = rng:NextNumber(3, 8)
			local p = D({ Size = Vector3.new(1.3, h, 1.3), CFrame = CFrame.new(x + rng:NextNumber(-2, 2), y + h / 2 - 0.3, z + rng:NextNumber(-2, 2)) * CFrame.Angles(rng:NextNumber(-0.35, 0.35), rng:NextNumber(0, 6), rng:NextNumber(-0.35, 0.35)), Color = c, Material = Enum.Material.Neon, Transparency = 0.1, Parent = f })
			if k == 1 then
				local l = Instance.new("PointLight")
				l.Color = c
				l.Range = 18
				l.Brightness = 1.6
				l.Parent = p
			end
		end
	end
	for _ = 1, 40 do -- glowing mushrooms
		local x, z = spot(6)
		local c = crystals[rng:NextInteger(1, #crystals)]
		D({ Size = Vector3.new(0.6, 2, 0.6), Position = Vector3.new(x, y + 1, z), Color = Color3.fromRGB(220, 220, 230), Parent = f })
		D({ Size = Vector3.new(2.4, 0.8, 2.4), Position = Vector3.new(x, y + 2.3, z), Color = c, Material = Enum.Material.Neon, Parent = f })
	end
end

return Decor
