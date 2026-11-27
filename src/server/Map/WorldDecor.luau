-- Decorations for the Cosmic Depths and Dream Rift areas.
local Config = require(game.ReplicatedStorage.Shared.Config)
local Util = require(script.Parent.Util)
local D, cube = Util.D, Util.cube

local HALF = Config.MAP_HALF_WIDTH

local function areaIndex(name: string): number
	for i, b in Config.Biomes do
		if b.name == name then
			return i
		end
	end
	error("no area " .. name)
end

local function setup(map: Folder, name: string, rng: Random)
	local i = areaIndex(name)
	local b = Config.Biomes[i]
	local f = Util.folder("Decor", (map:FindFirstChild("Biomes") :: Folder):FindFirstChild("Biome" .. i) :: Folder)
	local zTop = b.zStart - (if b.indexInWorld == 1 then 55 else Config.SLOPE_LENGTH + 2)
	local function spot(): (number, number)
		return rng:NextNumber(-HALF + 12, HALF - 12), rng:NextNumber(b.zEnd + 8, zTop)
	end
	return f, b.floorY, spot, b
end

local function light(p: Instance, color: Color3, range: number)
	local l = Instance.new("PointLight")
	l.Color = color
	l.Range = range
	l.Brightness = 1.5
	l.Parent = p
end

return function(map: Folder)
	local rng = Random.new(77)

	-- Nebula Shallows: floating star orbs, crystal spires, sparkle dust
	do
		local f, y, spot = setup(map, "Nebula Shallows", rng)
		local cols = { Color3.fromRGB(255, 120, 255), Color3.fromRGB(120, 200, 255), Color3.fromRGB(255, 240, 140) }
		for _ = 1, 60 do
			local x, z = spot()
			local c = cols[rng:NextInteger(1, #cols)]
			local orb = cube(f, x, y + rng:NextNumber(4, 14), z, rng:NextNumber(0.8, 1.8), c, Enum.Material.Neon)
			if rng:NextNumber() < 0.3 then
				light(orb, c, 12)
			end
		end
		for _ = 1, 35 do
			local x, z = spot()
			local c = cols[rng:NextInteger(1, 2)]
			for k = 0, rng:NextInteger(2, 5) do
				cube(f, x, y + k * 1.8, z, 2 - k * 0.3, c:Lerp(Color3.new(1, 1, 1), k * 0.1), Enum.Material.Neon)
			end
		end
	end

	-- Asteroid Reef: floating asteroid clusters and craters
	do
		local f, y, spot = setup(map, "Asteroid Reef", rng)
		for _ = 1, 45 do
			local x, z = spot()
			local s = rng:NextNumber(4, 12)
			local h = y + rng:NextNumber(3, 20)
			local grey = Color3.fromRGB(110, 105, 120):Lerp(Color3.new(0, 0, 0), rng:NextNumber(0, 0.4))
			D({ Size = Vector3.new(s, s * 0.8, s), CFrame = CFrame.new(x, h, z) * CFrame.Angles(rng:NextNumber(0, 6), rng:NextNumber(0, 6), 0), Color = grey, Material = Enum.Material.Slate, CanCollide = h < y + 8, Parent = f })
			D({ Size = Vector3.new(s * 0.5, s * 0.5, s * 0.5), CFrame = CFrame.new(x + s * 0.4, h + s * 0.3, z) * CFrame.Angles(rng:NextNumber(0, 6), 0, 0), Color = grey, Material = Enum.Material.Slate, Parent = f })
		end
		for _ = 1, 20 do
			local x, z = spot()
			D({ Size = Vector3.new(10, 0.3, 10), Position = Vector3.new(x, y + 0.1, z), Color = Color3.fromRGB(40, 40, 55), Parent = f })
			D({ Size = Vector3.new(1, 1, 1), Position = Vector3.new(x, y + 0.6, z), Color = Color3.fromRGB(255, 200, 90), Material = Enum.Material.Neon, Parent = f })
		end
	end

	-- Black Hole Trench: a giant black hole with a glowing ring at the far end, dark spires
	do
		local f, y, spot, b = setup(map, "Black Hole Trench", rng)
		local center = Vector3.new(0, y + 24, b.zEnd + 30) -- kept fully below the water surface
		D({ Shape = Enum.PartType.Ball, Size = Vector3.new(40, 40, 40), Position = center, Color = Color3.new(0, 0, 0), Parent = f })
		for k = 0, 23 do
			local a = k * math.pi / 12
			local c = if k % 2 == 0 then Color3.fromRGB(170, 90, 255) else Color3.fromRGB(255, 150, 60)
			local p = D({ Size = Vector3.new(6, 1, 3), CFrame = CFrame.new(center + Vector3.new(math.cos(a) * 32, math.sin(a) * 4, math.sin(a) * 32)) * CFrame.Angles(0, -a, 0), Color = c, Material = Enum.Material.Neon, Parent = f })
			if k % 6 == 0 then
				light(p, c, 40)
			end
		end
		for _ = 1, 40 do
			local x, z = spot()
			for k = 0, rng:NextInteger(2, 6) do
				cube(f, x, y + k * 2.5, z, 3 - k * 0.35, Color3.fromRGB(25, 15, 40), Enum.Material.Basalt, k == 0)
			end
			cube(f, x, y + 16, z, 0.8, Color3.fromRGB(170, 90, 255), Enum.Material.Neon)
		end
	end

	-- Candy Lagoon: candy canes, lollipops, gumdrops
	do
		local f, y, spot = setup(map, "Candy Lagoon", rng)
		local candy = { Color3.fromRGB(255, 90, 160), Color3.fromRGB(120, 255, 230), Color3.fromRGB(255, 230, 90), Color3.fromRGB(180, 120, 255) }
		for _ = 1, 35 do
			local x, z = spot()
			local s = 2.2
			for k = 0, 6 do
				cube(f, x, y + k * s, z, s, if k % 2 == 0 then Color3.fromRGB(255, 50, 60) else Color3.new(1, 1, 1), nil, k == 0)
			end
			cube(f, x + s, y + 7 * s, z, s, Color3.new(1, 1, 1))
			cube(f, x + 2 * s, y + 7 * s, z, s, Color3.fromRGB(255, 50, 60))
			cube(f, x + 3 * s, y + 6 * s, z, s, Color3.new(1, 1, 1))
		end
		for _ = 1, 30 do
			local x, z = spot()
			D({ Size = Vector3.new(0.8, 12, 0.8), Position = Vector3.new(x, y + 6, z), Color = Color3.new(1, 1, 1), Parent = f })
			local c = candy[rng:NextInteger(1, #candy)]
			D({ Shape = Enum.PartType.Cylinder, Size = Vector3.new(1.2, 9, 9), CFrame = CFrame.new(x, y + 15, z) * CFrame.Angles(0, math.rad(90), 0), Color = c, Parent = f })
			D({ Shape = Enum.PartType.Cylinder, Size = Vector3.new(1.3, 5, 5), CFrame = CFrame.new(x, y + 15, z) * CFrame.Angles(0, math.rad(90), 0), Color = c:Lerp(Color3.new(1, 1, 1), 0.5), Parent = f })
		end
		for _ = 1, 50 do
			local x, z = spot()
			cube(f, x, y, z, rng:NextNumber(1.5, 3), candy[rng:NextInteger(1, #candy)], Enum.Material.Glass, true)
		end
	end

	-- Glitch Fields: flickering checkerboard tiles, floating error cubes
	do
		local f, y, spot = setup(map, "Glitch Fields", rng)
		local cols = { Color3.fromRGB(255, 40, 200), Color3.fromRGB(40, 255, 120), Color3.fromRGB(40, 200, 255), Color3.new(0, 0, 0) }
		for _ = 1, 120 do
			local x, z = spot()
			local c = cols[rng:NextInteger(1, #cols)]
			D({ Size = Vector3.new(6, 0.2, 6), Position = Vector3.new(math.floor(x / 6) * 6, y + 0.1, math.floor(z / 6) * 6), Color = c, Material = if c == Color3.new(0, 0, 0) then Enum.Material.SmoothPlastic else Enum.Material.Neon, Transparency = 0.25, Parent = f })
		end
		for _ = 1, 70 do
			local x, z = spot()
			local p = cube(f, x, y + rng:NextNumber(2, 18), z, rng:NextNumber(1, 4), cols[rng:NextInteger(1, 3)], Enum.Material.Neon)
			p.CFrame *= CFrame.Angles(rng:NextNumber(0, 6), rng:NextNumber(0, 6), 0)
		end
		for _ = 1, 8 do
			local x, z = spot()
			local s = D({ Size = Vector3.new(14, 5, 0.5), Position = Vector3.new(x, y + 8, z), Color = Color3.new(0, 0, 0), Parent = f })
			Util.surfaceText(s, Enum.NormalId.Front, "ERROR 404\nFISH NOT FOUND", Color3.fromRGB(40, 255, 120), 20)
			Util.surfaceText(s, Enum.NormalId.Back, "ERROR 404\nFISH NOT FOUND", Color3.fromRGB(255, 40, 200), 20)
		end
	end

	-- The Void: endless white, floating black cubes, and something watching
	do
		local f, y, spot, b = setup(map, "The Void", rng)
		for _ = 1, 60 do
			local x, z = spot()
			local p = cube(f, x, y + rng:NextNumber(3, 30), z, rng:NextNumber(1, 6), Color3.new(0, 0, 0))
			p.CFrame *= CFrame.Angles(rng:NextNumber(0, 6), rng:NextNumber(0, 6), 0)
		end
		local eye = Vector3.new(0, y + 22, b.zEnd + 25) -- at eye level, below the water surface
		D({ Shape = Enum.PartType.Ball, Size = Vector3.new(36, 36, 36), Position = eye, Color = Color3.new(1, 1, 1), Parent = f })
		D({ Shape = Enum.PartType.Ball, Size = Vector3.new(16, 16, 16), Position = eye + Vector3.new(0, 0, 12), Color = Color3.fromRGB(140, 100, 255), Material = Enum.Material.Neon, Parent = f })
		D({ Shape = Enum.PartType.Ball, Size = Vector3.new(8, 8, 8), Position = eye + Vector3.new(0, 0, 16), Color = Color3.new(0, 0, 0), Parent = f })
	end
end
