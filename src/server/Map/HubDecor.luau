-- Beach decorations: pier into the sea, pixel palms, umbrellas, sandcastles, title board,
-- lighthouse and buoys along the shoreline.
local Config = require(game.ReplicatedStorage.Shared.Config)
local HubLayout = require(game.ReplicatedStorage.Shared.HubLayout) -- keeps props out of Shell Square
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)
local D = Util.D
local PALMS = { "PalmTall", "PalmLean", "PalmTwin", "PalmShort", "PalmTall", "PalmLean" }

return function(hub: Folder)
	local f = Util.folder("Decor", hub)
	local rng = Random.new(3)
	local woodDark = Color3.fromRGB(110, 75, 45)

	-- pier running out over the water
	D({ Name = "Pier", Size = Vector3.new(16, 0.8, 60), Position = Vector3.new(0, 1.2, Config.SAFE_Z - 26), Color = Color3.fromRGB(170, 120, 75), Material = Enum.Material.WoodPlanks, CanCollide = true, Parent = f })
	for z = Config.SAFE_Z + 2, Config.SAFE_Z - 54, -8 do
		for _, sx in { -1, 1 } do
			D({ Name = "PierPost", Size = Vector3.new(1.4, 26, 1.4), Position = Vector3.new(sx * 7.3, -11, z), Color = woodDark, Material = Enum.Material.Wood, CanCollide = true, Parent = f })
		end
	end
	for _, sx in { -1, 1 } do
		D({ Name = "PierRail", Size = Vector3.new(0.6, 0.6, 60), Position = Vector3.new(sx * 7.6, 3.6, Config.SAFE_Z - 26), Color = woodDark, Material = Enum.Material.Wood, Parent = f })
	end

	-- palm trees: Blender palms (random variant, turn and size), pixel palms as the fallback
	local function palm(x: number, z: number, segs: number)
		if Models.has("PalmTall") then
			local cf = CFrame.new(x, 0, z) * CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0)
			Models.place(PALMS[rng:NextInteger(1, #PALMS)], cf, f, { scale = 0.75 + segs * 0.05 + rng:NextNumber(-0.05, 0.1) })
			return
		end
		local lean = rng:NextInteger(-1, 1) * 0.35
		local px = x
		for s = 0, segs - 1 do
			D({ Size = Vector3.new(1.8, 2.2, 1.8), Position = Vector3.new(px, 1.1 + s * 2.2, z), Color = if s % 2 == 0 then Color3.fromRGB(150, 105, 60) else Color3.fromRGB(125, 85, 50), Material = Enum.Material.Wood, CanCollide = true, Parent = f })
			px += lean
		end
		local top = Vector3.new(px, segs * 2.2 + 0.6, z)
		D({ Size = Vector3.new(3, 1.2, 3), Position = top, Color = Color3.fromRGB(60, 170, 70), Material = Enum.Material.Grass, Parent = f })
		for _, d in { Vector3.new(1, 0, 0), Vector3.new(-1, 0, 0), Vector3.new(0, 0, 1), Vector3.new(0, 0, -1) } do
			for s = 1, 3 do
				D({ Size = Vector3.new(2, 0.8, 2), Position = top + d * (s * 2) + Vector3.new(0, -s * 0.7 + 0.4, 0), Color = Color3.fromRGB(60 + s * 10, 175 - s * 5, 70), Material = Enum.Material.Grass, Parent = f })
			end
		end
		D({ Size = Vector3.new(1, 1, 1), Position = top + Vector3.new(0.9, -1, 0.5), Color = Color3.fromRGB(110, 80, 40), Parent = f })
		D({ Size = Vector3.new(1, 1, 1), Position = top + Vector3.new(-0.6, -1, -0.8), Color = Color3.fromRGB(110, 80, 40), Parent = f })
	end
	for _ = 1, 26 do
		local x, z = rng:NextNumber(-335, 335), rng:NextNumber(26, 104)
		if math.abs(x) > 26 and not HubLayout.inPlaza(x, z) then
			palm(x, z, rng:NextInteger(6, 9))
		end
	end
	-- (the sand behind each base is kept free for the build path's landmarks: shared/BuildPath)
	for _, x in { -300, -200, -100, 0, 100, 200, 300 } do
		palm(x, 240 + rng:NextNumber(-8, 8), 9)
	end

	-- umbrellas + towels
	local cols = { Color3.fromRGB(255, 90, 90), Color3.fromRGB(255, 210, 70), Color3.fromRGB(80, 180, 255), Color3.fromRGB(120, 230, 120) }
	for _ = 1, 14 do
		local x, z = rng:NextNumber(-330, 330), rng:NextNumber(28, 100)
		if math.abs(x) > 26 and not HubLayout.inPlaza(x, z) then
			D({ Size = Vector3.new(0.5, 8, 0.5), Position = Vector3.new(x, 4, z), Color = Color3.new(1, 1, 1), Parent = f })
			D({ Size = Vector3.new(9, 0.8, 9), Position = Vector3.new(x, 8.2, z), Color = cols[rng:NextInteger(1, #cols)], Parent = f })
			D({ Size = Vector3.new(5, 0.8, 5), Position = Vector3.new(x, 9, z), Color = Color3.new(1, 1, 1), Parent = f })
			D({ Size = Vector3.new(4, 0.15, 7), Position = Vector3.new(x + 4, 0.08 + Models.groundLift(), z + 1), Color = cols[rng:NextInteger(1, #cols)], Material = Enum.Material.Fabric, Parent = f })
		end
	end

	-- sandcastles
	for _ = 1, 6 do
		local x, z = rng:NextNumber(-320, 320), rng:NextNumber(30, 100)
		if math.abs(x) > 26 and not HubLayout.inPlaza(x, z) then
			local sand = Color3.fromRGB(225, 195, 130)
			D({ Size = Vector3.new(6, 2, 6), Position = Vector3.new(x, 1, z), Color = sand, Material = Enum.Material.Sand, CanCollide = true, Parent = f })
			for _, o in { { -2, -2 }, { 2, -2 }, { -2, 2 }, { 2, 2 } } do
				D({ Size = Vector3.new(1.6, 3, 1.6), Position = Vector3.new(x + o[1], 3, z + o[2]), Color = sand, Material = Enum.Material.Sand, Parent = f })
			end
			D({ Size = Vector3.new(2.4, 4, 2.4), Position = Vector3.new(x, 4, z), Color = sand, Material = Enum.Material.Sand, Parent = f })
			D({ Size = Vector3.new(0.2, 1.5, 0.8), Position = Vector3.new(x, 6.7, z), Color = Color3.fromRGB(255, 60, 60), Parent = f })
		end
	end

	-- starfish and conch shells scattered on the sand (between the shore and the promenade,
	-- and behind the bases)
	if Models.has("Starfish") then
		local starCols = { Color3.fromRGB(255, 120, 80), Color3.fromRGB(255, 110, 170), Color3.fromRGB(170, 110, 255), Color3.fromRGB(255, 200, 60) }
		for k = 1, 70 do
			local x = rng:NextNumber(-340, 340)
			local z = if k % 3 == 0 then rng:NextNumber(222, 262) else rng:NextNumber(18, 104)
			if math.abs(x) > 16 and not HubLayout.inPlaza(x, z, 0) then
				local cf = CFrame.new(x, 0.05, z) * CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0)
				if k % 4 == 0 then
					Models.place("Conch", cf * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-12, 12))), f, { scale = rng:NextNumber(0.8, 1.3) })
				else
					Models.place("Starfish", cf, f, { scale = rng:NextNumber(0.8, 1.5), parts = { Body = { Color = starCols[rng:NextInteger(1, #starCols)] } } })
				end
			end
		end
	end

	-- (the old title board stood where Shell Square's "STEAL A FISH" arch is now: Map/Plaza.luau)

	-- Sunset Lagoon landmarks (Blender kit: arches, lantern lighthouse, lantern strings, tide pools,
	-- sea stacks); the block lighthouse below is the fallback when the kit isn't in the place
	local hasLandmarks = require(script.Parent.Landmarks)(hub)

	-- lighthouse
	local lx, lz = 320, 60
	for s = 0, if hasLandmarks then -1 else 11 do
		local w = 10 - math.floor(s / 3)
		D({ Size = Vector3.new(w, 3, w), Position = Vector3.new(lx, 1.5 + s * 3, lz), Color = if math.floor(s / 2) % 2 == 0 then Color3.fromRGB(240, 240, 240) else Color3.fromRGB(230, 60, 60), CanCollide = true, Parent = f })
	end
	if not hasLandmarks then
		local lamp = D({ Size = Vector3.new(5, 4, 5), Position = Vector3.new(lx, 39, lz), Color = Color3.fromRGB(255, 240, 150), Material = Enum.Material.Neon, Parent = f })
		local l = Instance.new("PointLight")
		l.Range = 40
		l.Brightness = 2
		l.Parent = lamp
		D({ Size = Vector3.new(7, 1, 7), Position = Vector3.new(lx, 41.5, lz), Color = Color3.fromRGB(230, 60, 60), Parent = f })
	end

	-- buoys along the shoreline
	for x = -330, 330, 30 do
		if math.abs(x) > 15 then
			D({ Size = Vector3.new(2.4, 2.4, 2.4), Position = Vector3.new(x, 0.6, Config.SAFE_Z - 12), Color = if (x / 30) % 2 == 0 then Color3.fromRGB(255, 70, 50) else Color3.new(1, 1, 1), Parent = f })
		end
	end
end
