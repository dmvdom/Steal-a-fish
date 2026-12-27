-- Beach, shoreline slope, water surface, biome sea floors, speed gates, egg spots and map bounds.
local Config = require(game.ReplicatedStorage.Shared.Config)
local Format = require(game.ReplicatedStorage.Shared.Format)
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)
local Mobs = require(game.ReplicatedStorage.Shared.Mobs)
local P = Util.P

local FLOOR_LOOK = {
	{ Color3.fromRGB(235, 215, 160), Enum.Material.Sand },
	{ Color3.fromRGB(150, 170, 110), Enum.Material.Sand },
	{ Color3.fromRGB(240, 190, 200), Enum.Material.Sand },
	{ Color3.fromRGB(130, 120, 100), Enum.Material.Sand },
	{ Color3.fromRGB(60, 50, 50), Enum.Material.Basalt },
	{ Color3.fromRGB(55, 50, 70), Enum.Material.Slate },
	{ Color3.fromRGB(25, 25, 45), Enum.Material.Slate },
	-- The Lost Dimension (8-13 are nil: Cosmic Depths and Dream Rift use their floor colour)
	[14] = { Color3.fromRGB(96, 86, 128), Enum.Material.Slate },
	[15] = { Color3.fromRGB(196, 160, 104), Enum.Material.Sand },
	[16] = { Color3.fromRGB(226, 240, 250), Enum.Material.Snow },
	[17] = { Color3.fromRGB(214, 202, 176), Enum.Material.Sandstone },
	[18] = { Color3.fromRGB(86, 98, 94), Enum.Material.Mud },
	[19] = { Color3.fromRGB(66, 74, 112), Enum.Material.Slate },
	[20] = { Color3.fromRGB(70, 48, 50), Enum.Material.Basalt },
	[21] = { Color3.fromRGB(46, 34, 88), Enum.Material.Slate },
}

local LOST_SEA_PORTAL = Vector2.new(-150, 40) -- x, z on the home beach: where the second walk meets the promenade

return function(map: Folder)
	local HALF = Config.MAP_HALF_WIDTH
	local DEPTH = Config.BIOME_DEPTH
	local W = 2 * HALF + 20
	local hub = map:FindFirstChild("Hub") :: Folder
	local water = map:FindFirstChild("Water") :: Folder
	local biomes = map:FindFirstChild("Biomes") :: Folder
	local bounds = map:FindFirstChild("Bounds") :: Folder
	local sandColor = Color3.fromRGB(245, 225, 175)
	-- Blender sand tiles sit on top of the flat collision parts; markers get lifted above them
	local LIFT = Models.groundLift()

	local function sandTiles(parent: Instance, cf: CFrame, sizeX: number, sizeZ: number, color: Color3, mat: Enum.Material)
		Models.tiles("SandTile", cf, sizeX, sizeZ, parent, { Sand = { Color = color, Material = mat } }, Models.SAND_SCALE_Y)
	end

	local function slope(parent: Instance, zTop: number, zLow: number, yTop: number, yLow: number, color: Color3, mat: Enum.Material)
		local len, drop = zTop - zLow, yTop - yLow
		P({ Class = "WedgePart", Name = "Slope", Size = Vector3.new(W, drop, len), Position = Vector3.new(0, yLow + drop / 2, (zTop + zLow) / 2), Color = color, Material = mat, Parent = parent })
		P({ Name = "SlopeBase", Size = Vector3.new(W, 6, len), Position = Vector3.new(0, yLow - 3, (zTop + zLow) / 2), Color = color, Material = mat, Parent = parent })
		local along = math.sqrt(len * len + drop * drop)
		sandTiles(parent, CFrame.new(0, (yTop + yLow) / 2, (zTop + zLow) / 2) * CFrame.Angles(-math.asin(drop / along), 0, 0), W, along, color, mat)
	end

	-- The safe zone line: a swim rope with coral and white floats, lying at the waterline
	local function swimRope(parent: Instance, z: number)
		local y = 0.3 + LIFT
		local quiet = { Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false }
		local function bit(props: { [string]: any })
			for k, v in quiet do
				props[k] = v
			end
			props.Parent = parent
			P(props)
		end
		bit({ Name = "SafeLine", Size = Vector3.new(2 * HALF, 0.4, 0.5), Position = Vector3.new(0, y, z), Color = Color3.fromRGB(255, 120, 96), Material = Enum.Material.Neon })
		local n = 0
		for x = -HALF + 6, HALF - 6, 12 do
			n += 1
			bit({ Name = "SafeFloat", Shape = Enum.PartType.Ball, Size = Vector3.one * 1.7, Position = Vector3.new(x, y + 0.2, z), Color = if n % 2 == 0 then Color3.fromRGB(255, 110, 92) else Color3.fromRGB(255, 246, 228), Material = Enum.Material.SmoothPlastic })
		end
	end

	-- Beach
	P({ Name = "HubSand", Size = Vector3.new(W, 6, 262), Position = Vector3.new(0, -3, 139), Color = sandColor, Material = Enum.Material.Sand, Parent = hub })
	-- two tones: golden by the sea, paler behind the bases (the promenade hides the seam)
	sandTiles(hub, CFrame.new(0, 0, 60), W, 104, Color3.fromRGB(247, 222, 168), Enum.Material.Sand)
	sandTiles(hub, CFrame.new(0, 0, 191), W, 158, Color3.fromRGB(250, 233, 192), Enum.Material.Sand)
	if LIFT == 0 then
		P({ Name = "WetSand", Size = Vector3.new(W, 0.2, 10), Position = Vector3.new(0, 0.05, 13), Color = Color3.fromRGB(215, 190, 140), Material = Enum.Material.Sand, CanCollide = false, Parent = hub })
	end
	P({ Name = "Boardwalk", Size = Vector3.new(24, 0.6 + LIFT, 112), Position = Vector3.new(0, (0.6 + LIFT) / 2, 66), Color = Color3.fromRGB(186, 134, 86), Material = Enum.Material.WoodPlanks, Parent = hub })
	P({ Name = "Promenade", Size = Vector3.new(2 * HALF, 0.3 + LIFT, 14), Position = Vector3.new(0, (0.3 + LIFT) / 2, 112), Color = Color3.fromRGB(186, 134, 86), Material = Enum.Material.WoodPlanks, Parent = hub })
	local spawn = P({ Class = "SpawnLocation", Name = "HubSpawn", Size = Vector3.new(12, 1, 12), Position = Vector3.new(0, 0.5, 70), Color = Color3.fromRGB(80, 200, 255), Material = Enum.Material.Neon, Parent = hub }) :: SpawnLocation
	spawn.Neutral = true
	spawn.Duration = 0
	local decal = spawn:FindFirstChildOfClass("Decal")
	if decal then
		decal:Destroy()
	end
	slope(hub, Config.SAFE_Z, -50, 0, Config.Biomes[1].floorY, FLOOR_LOOK[1][1], FLOOR_LOOK[1][2])

	-- Safe zone line at the waterline
	swimRope(hub, Config.SAFE_Z)
	for x = -HALF + 75, HALF - 75, 140 do
		local plate = P({ Name = "SafeZoneText", Size = Vector3.new(70, 0.1, 14), Position = Vector3.new(x, 0.08 + LIFT, Config.SAFE_Z + 10), Transparency = 1, CanCollide = false, CanQuery = false, Parent = hub })
		Util.surfaceText(plate, Enum.NormalId.Top, "SAFE ZONE", Color3.new(1, 1, 1), 20, 180)
	end

	-- Oceans: a water surface per world; worlds 2+ also get their own small beach with a safe
	-- zone line, a portal home and a back wall.
	local WATER_COLORS = { Color3.fromRGB(40, 160, 215), Color3.fromRGB(130, 80, 220), Color3.fromRGB(255, 160, 215), Color3.fromRGB(46, 176, 150) }
	local SAND_COLORS = { sandColor, Color3.fromRGB(70, 55, 120), Color3.fromRGB(255, 220, 240), Color3.fromRGB(104, 92, 88) } -- the last one: dark volcanic sand
	local portals = map:FindFirstChild("Portals") or Util.folder("Portals", map)
	-- themed Blender palms for the Cosmic Depths and Dream Rift beaches
	local rgb = Color3.fromRGB
	local PALM_LOOKS = {
		[2] = { Trunk = { Color = rgb(85, 60, 140) }, LeavesLight = { Color = rgb(110, 235, 255) }, LeavesDark = { Color = rgb(165, 85, 255) }, Coconuts = { Color = rgb(255, 235, 120), Material = Enum.Material.Neon }, Mound = { Color = SAND_COLORS[2] } },
		[3] = { Trunk = { Color = rgb(255, 240, 248) }, LeavesLight = { Color = rgb(255, 150, 210) }, LeavesDark = { Color = rgb(195, 120, 255) }, Coconuts = { Color = rgb(120, 230, 255) }, Mound = { Color = SAND_COLORS[3] } },
	}
	local PALMS = { "PalmTall", "PalmLean", "PalmTwin", "PalmShort" }
	for wi, w in Config.Worlds do
		local top = w.safeZ - 2
		local len = top - w.zBottom
		local surfaceCF = CFrame.new(0, Config.WATER_Y, top - len / 2)
		-- Roblox draws nothing see-through behind Glass. The Lost Dimension is full of ice, amber and
		-- plasma that sticks out of the sea, so its water is plain.
		local clear = wi == 4
		if not Models.tiles("WaterTile", surfaceCF, W, len, water, { Water = { Color = WATER_COLORS[wi], Transparency = if clear then 0.6 else 0.55, Material = if clear then Enum.Material.SmoothPlastic else nil }, Foam = { Color = WATER_COLORS[wi]:Lerp(Color3.new(1, 1, 1), 0.55), Transparency = 0.72 } }) then
			P({ Name = "Surface", Size = Vector3.new(W, 0.4, len), Position = Vector3.new(0, Config.WATER_Y, top - len / 2), Color = WATER_COLORS[wi], Material = if clear then Enum.Material.SmoothPlastic else Enum.Material.Glass, Transparency = 0.5, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Parent = water })
		end
		if Models.has("ShoreFoam") then
			for x = -W / 2 + 30, W / 2 - 30, 60 do
				Models.place("ShoreFoam", CFrame.new(x, Config.WATER_Y + 0.3, top - 1), water)
			end
		else
			P({ Name = "Foam", Size = Vector3.new(W, 0.3, 3), Position = Vector3.new(0, Config.WATER_Y + 0.05, top - 1), Color = Color3.fromRGB(240, 250, 255), Transparency = 0.2, CanCollide = false, CanQuery = false, CastShadow = false, Parent = water })
		end
		if wi > 1 then
			local beach = Util.folder("Beach" .. wi, hub)
			local depth = w.zTop - w.safeZ + 4
			P({ Name = "Sand", Size = Vector3.new(W, 6, depth), Position = Vector3.new(0, -3, w.safeZ + depth / 2 - 2), Color = SAND_COLORS[wi], Material = Enum.Material.Sand, Parent = beach })
			sandTiles(beach, CFrame.new(0, 0, w.safeZ + depth / 2 - 2), W, depth, SAND_COLORS[wi], Enum.Material.Sand)
			if PALM_LOOKS[wi] and Models.has("PalmTall") then
				local prng = Random.new(wi * 31)
				for k = 1, 10 do
					local side = if k % 2 == 0 then 1 else -1
					local x = side * prng:NextNumber(45, HALF - 20)
					local z = w.safeZ + prng:NextNumber(22, depth - 14)
					Models.place(PALMS[prng:NextInteger(1, #PALMS)], CFrame.new(x, 0, z) * CFrame.Angles(0, prng:NextNumber(0, 2 * math.pi), 0), beach, { scale = prng:NextNumber(0.85, 1.15), parts = PALM_LOOKS[wi] })
				end
			end
			swimRope(beach, w.safeZ)
			for x = -HALF + 75, HALF - 75, 140 do
				local plate = P({ Name = "SafeZoneText", Size = Vector3.new(70, 0.1, 14), Position = Vector3.new(x, 0.08 + LIFT, w.safeZ + 10), Transparency = 1, CanCollide = false, CanQuery = false, Parent = beach })
				Util.surfaceText(plate, Enum.NormalId.Top, "SAFE ZONE", Color3.new(1, 1, 1), 20, 180)
			end
			P({ Name = "BackWall", Size = Vector3.new(2 * HALF, 120, 4), Position = Vector3.new(0, 40, w.zTop + 2), Transparency = 1, Parent = bounds })
			if not w.beach then -- the Lost Dimension has a carved gate instead (Map/LostSea)
				local sign = Util.D({ Name = "WorldSign", Size = Vector3.new(60, 12, 1), Position = Vector3.new(0, 22, w.zTop - 6), Color = Color3.fromRGB(20, 15, 40), Parent = beach })
				Util.surfaceText(sign, Enum.NormalId.Front, string.upper(w.name), w.color, 16)
			end
		end
	end

	-- Portal arch: frame of glowing blocks around a touchable core
	local function portal(pos: Vector3, facing: Vector3, world: number, label: string)
		local w = Config.Worlds[world]
		local model = Instance.new("Model")
		model.Name = "Portal" .. world
		local cf = CFrame.lookAt(pos, pos + facing)
		for _, side in { -1, 1 } do
			for k = 0, 5 do
				Util.D({ Name = "Frame", Size = Vector3.new(2, 2, 2), CFrame = cf * CFrame.new(side * 6, 1 + k * 2, 0), Color = if k % 2 == 0 then w.color else Color3.new(1, 1, 1), Material = Enum.Material.Neon, CanCollide = true, Parent = model })
			end
		end
		for k = -3, 3 do
			Util.D({ Name = "Frame", Size = Vector3.new(2, 2, 2), CFrame = cf * CFrame.new(k * 2, 13, 0), Color = if k % 2 == 0 then w.color else Color3.new(1, 1, 1), Material = Enum.Material.Neon, CanCollide = true, Parent = model })
		end
		local core = P({ Name = "PortalCore", Size = Vector3.new(10, 11, 1), CFrame = cf * CFrame.new(0, 6.5, 0), Color = w.color, Material = Enum.Material.ForceField, Transparency = 0.2, CanCollide = false, CastShadow = false, Parent = model })
		core:SetAttribute("World", world)
		local swirl = Instance.new("ParticleEmitter")
		swirl.Color = ColorSequence.new(w.color, Color3.new(1, 1, 1))
		swirl.LightEmission = 1
		swirl.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.6), NumberSequenceKeypoint.new(1, 0) })
		swirl.Lifetime = NumberRange.new(1, 2)
		swirl.Rate = 20
		swirl.Speed = NumberRange.new(1, 3)
		swirl.SpreadAngle = Vector2.new(180, 180)
		swirl.Parent = core
		local board = Util.D({ Name = "PortalSign", Size = Vector3.new(16, 4, 0.5), CFrame = cf * CFrame.new(0, 16.5, 0), Color = Color3.fromRGB(20, 20, 40), Parent = model })
		Util.surfaceText(board, Enum.NormalId.Front, label, Color3.new(1, 1, 1), 24)
		Util.surfaceText(board, Enum.NormalId.Back, label, Color3.new(1, 1, 1), 24)
		model.Parent = portals
	end
	portal(Vector3.new(-90, 0, 48), Vector3.new(0, 0, -1), 2, "COSMIC DEPTHS\n1 Rebirth")
	portal(Vector3.new(90, 0, 48), Vector3.new(0, 0, -1), 3, "DREAM RIFT\n3 Rebirths")
	-- its sign counts the zones you still need (client LostSeaFx)
	portal(Vector3.new(LOST_SEA_PORTAL.X, 0, LOST_SEA_PORTAL.Y), Vector3.new(0, 0, -1), 4, "THE LOST DIMENSION\n1 Rebirth + every zone")
	for wi = 2, #Config.Worlds do
		-- the Lost Dimension's stands beside the path, so the walk down from the dragon's ribs stays open
		portal(Vector3.new(if wi == 4 then 46 else 0, 0, Config.Worlds[wi].safeZ + 50), Vector3.new(0, 0, 1), 1, "BACK HOME")
	end

	-- Areas
	local rng = Random.new(42)
	local NESTS = Config.NESTS_PER_BIOME
	for i, b in Config.Biomes do
		local f = Util.folder("Biome" .. i, biomes)
		f:SetAttribute("BiomeName", b.name)
		local look = FLOOR_LOOK[i] or { b.floor, Enum.Material.SmoothPlastic }
		local zStart, zEnd = b.zStart, b.zEnd
		local firstInWorld = b.indexInWorld == 1
		local flatStart = if firstInWorld then zStart - 50 else zStart - Config.SLOPE_LENGTH
		if firstInWorld then
			if b.world > 1 then
				slope(f, Config.Worlds[b.world].safeZ, flatStart, 0, b.floorY, look[1], look[2])
			end
		else
			slope(f, zStart, flatStart, Config.Biomes[i - 1].floorY, b.floorY, look[1], look[2])
		end
		P({ Name = "Floor", Size = Vector3.new(W, 6, flatStart - zEnd), Position = Vector3.new(0, b.floorY - 3, (flatStart + zEnd) / 2), Color = look[1], Material = look[2], Parent = f })
		sandTiles(f, CFrame.new(0, b.floorY, (flatStart + zEnd) / 2), W, flatStart - zEnd, look[1], look[2])

		-- "Recommended Speed" signs where each area begins (no hard requirement)
		if not firstInWorld then
			local py = Config.Biomes[i - 1].floorY
			for _, sx in { -220, 0, 220 } do
				for _, px in { -7, 7 } do
					Util.D({ Name = "SignPost", Size = Vector3.new(1, 10, 1), Position = Vector3.new(sx + px, py + 5, zStart + 4), Color = Color3.fromRGB(110, 80, 50), Material = Enum.Material.Wood, Parent = f })
				end
				local board = Util.D({ Name = "AreaSign", Size = Vector3.new(16, 6, 0.6), Position = Vector3.new(sx, py + 11, zStart + 4), Color = Color3.fromRGB(25, 45, 75), Parent = f })
				local text = string.upper(b.name) .. "\nRecommended Speed: " .. Format.short(b.recSpeed)
				Util.surfaceText(board, Enum.NormalId.Back, text, Color3.new(1, 1, 1), 20)
				Util.surfaceText(board, Enum.NormalId.Front, "BACK TO " .. string.upper(Config.Biomes[i - 1].name), Color3.fromRGB(200, 220, 255), 20)
			end
		end

		-- Egg nests: a ring of pebbles, egg spots, and the spot where the guardian sleeps
		local nests = Util.folder("Nests", f)
		local zTop, zBottom = flatStart - 18, zEnd + 25
		local boss = Mobs.Bosses[i]
		if boss then
			zBottom = zEnd + 75 -- leave the deep end clear for the boss lair
		end
		for n = 1, NESTS do
			local nest = Util.folder("Nest" .. n, nests)
			local cx = -HALF + 50 + (n - 0.5) * ((2 * HALF - 100) / NESTS) + rng:NextNumber(-15, 15)
			local cz = rng:NextNumber(zBottom, zTop)
			local y = b.floorY
			for k = 1, Config.EGGS_PER_NEST do
				local ox = (k - (Config.EGGS_PER_NEST + 1) / 2) * 7
				P({ Name = "Spot" .. k, Size = Vector3.new(1, 1, 1), Position = Vector3.new(cx + ox, y + 0.5, cz), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = nest })
			end
			-- the guardian sleeps on the deep side of its nest, facing the eggs
			local home = Vector3.new(cx + rng:NextNumber(-4, 4), y, cz - 13)
			P({ Name = "GuardianHome", Size = Vector3.new(1, 1, 1), CFrame = CFrame.lookAt(home, Vector3.new(cx, y, cz)), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = nest })
			local stone = look[1]:Lerp(Color3.new(0, 0, 0), 0.25)
			for a = 0, 9 do
				local ang = a * math.pi / 5
				Util.D({ Name = "NestStone", Size = Vector3.new(1.4, 1, 1.4), Position = Vector3.new(cx + math.cos(ang) * 11, y + 0.5, cz + math.sin(ang) * 6), Color = stone, Material = Enum.Material.Slate, Parent = nest })
			end
			Util.D({ Name = "NestBed", Size = Vector3.new(20, 0.3, 10), Position = Vector3.new(cx, y + 0.15 + LIFT, cz), Color = look[1]:Lerp(Color3.new(1, 1, 1), 0.15), Material = Enum.Material.Sand, Parent = nest })
		end

		-- Boss lair at the deep end: a ring of glowing pillars round a big nest with the best eggs.
		-- ClamService reads the GuardianHome's Boss attribute and always puts the boss there.
		if boss then
			local nest = Util.folder("BossNest", nests)
			local cx, cz, y = 0, zEnd + 45, b.floorY
			for k = 1, boss.eggs do
				local ox = (k - (boss.eggs + 1) / 2) * 8
				P({ Name = "Spot" .. k, Size = Vector3.new(1, 1, 1), Position = Vector3.new(cx + ox, y + 0.5 + LIFT, cz), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = nest })
			end
			local home = Vector3.new(cx, y, cz - 26)
			local homePart = P({ Name = "GuardianHome", Size = Vector3.new(1, 1, 1), CFrame = CFrame.lookAt(home, Vector3.new(cx, y, cz)), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = nest })
			homePart:SetAttribute("Boss", boss.species)
			Util.D({ Name = "NestBed", Size = Vector3.new(34, 0.6, 16), Position = Vector3.new(cx, y + 0.3 + LIFT, cz), Color = boss.glow:Lerp(Color3.new(0, 0, 0), 0.6), Material = Enum.Material.Slate, Parent = nest })
			for a = 0, 11 do
				local ang = a * math.pi / 6
				local h = 10 + (a % 3) * 4
				local px, pz = cx + math.cos(ang) * 42, cz - 12 + math.sin(ang) * 30
				Util.D({ Name = "LairPillar", Size = Vector3.new(4, h, 4), CFrame = CFrame.new(px, y + h / 2, pz) * CFrame.Angles(0, ang, math.rad(rng:NextNumber(-8, 8))), Color = Color3.fromRGB(35, 30, 50), Material = Enum.Material.Slate, CanCollide = true, Parent = nest })
				local cap = Util.D({ Name = "LairGlow", Size = Vector3.new(2.4, 2.4, 2.4), Position = Vector3.new(px, y + h + 1.2, pz), Color = boss.glow, Material = Enum.Material.Neon, Parent = nest })
				if a % 3 == 0 then
					local l = Instance.new("PointLight")
					l.Color = boss.glow
					l.Range = 30
					l.Brightness = 2
					l.Parent = cap
				end
			end
			local sign = Util.D({ Name = "BossSign", Size = Vector3.new(30, 7, 0.6), Position = Vector3.new(cx, y + 24, cz + 26), Color = Color3.fromRGB(20, 10, 30), Parent = nest })
			Util.surfaceText(sign, Enum.NormalId.Back, "BOSS: " .. string.upper(boss.species), boss.glow, 20)
		end

		-- Crystal Cave: rock ceiling, cave mouths at both ends
		if b.cave then
			local rockColor = Color3.fromRGB(60, 55, 75)
			local ceilingY = b.floorY + Config.CAVE_HEIGHT
			local prevY = Config.Biomes[i - 1].floorY
			P({ Name = "Ceiling", Size = Vector3.new(W, 8, DEPTH), Position = Vector3.new(0, ceilingY + 4, (zStart + zEnd) / 2), Color = rockColor, Material = Enum.Material.Slate, Parent = f })
			local function mouth(z: number, floorAt: number)
				local wallH = ceilingY + 8 - floorAt
				local midY = floorAt + wallH / 2
				for _, side in { -1, 1 } do
					P({ Name = "CaveWall", Size = Vector3.new(HALF - 50, wallH, 8), Position = Vector3.new(side * (50 + (HALF - 50) / 2 + 5), midY, z), Color = rockColor, Material = Enum.Material.Slate, Parent = f })
				end
				for _ = 1, 14 do
					local s = rng:NextNumber(5, 10)
					Util.D({ Name = "MouthRock", Size = Vector3.new(s, s, s), Position = Vector3.new(rng:NextNumber(-70, 70), ceilingY - s / 2 + rng:NextNumber(0, 2), z + rng:NextNumber(-3, 3)), Color = rockColor:Lerp(Color3.new(0, 0, 0), rng:NextNumber(0, 0.3)), Material = Enum.Material.Slate, CanCollide = true, Parent = f })
				end
			end
			mouth(zStart, prevY)
			mouth(zEnd, b.floorY)
			for _ = 1, 20 do
				local s = rng:NextNumber(14, 30)
				Util.D({ Name = "CaveMound", Size = Vector3.new(s, s * 0.6, s), Position = Vector3.new(rng:NextNumber(-HALF + 20, HALF - 20), ceilingY + 8 + s * 0.2, rng:NextNumber(zEnd + 15, zStart - 15)), Color = rockColor:Lerp(Color3.new(0, 0, 0), rng:NextNumber(0, 0.25)), Material = Enum.Material.Slate, Parent = f })
			end
		end
	end

	-- Bounds: side walls along everything, an end wall after each world
	local lastZ = Config.Worlds[#Config.Worlds].zBottom
	local pieces = math.ceil((270 - lastZ) / 1800) -- a part can't be longer than 2048 studs
	local wallLen = (270 - lastZ) / pieces
	for _, side in { -1, 1 } do
		for k = 1, pieces do
			P({ Name = "Wall", Size = Vector3.new(4, 260, wallLen), Position = Vector3.new(side * (HALF + 2), -20, 270 - (k - 0.5) * wallLen), Transparency = 1, Parent = bounds })
		end
	end
	for _, w in Config.Worlds do
		P({ Name = "Wall", Size = Vector3.new(2 * HALF, 260, 4), Position = Vector3.new(0, -20, w.zBottom - 2), Transparency = 1, Parent = bounds })
	end
	-- a rock cliff behind the last area of the first three oceans, so you don't see sky and the next
	-- ocean's beach there. It stops just under the surface. (The Lost Dimension fades into space.)
	local cliffs = Util.folder("Cliffs", map)
	local crng = Random.new(77)
	for wi = 1, 3 do
		local w = Config.Worlds[wi]
		local last
		for _, b in Config.Biomes do
			if b.world == wi and (not last or b.zEnd < last.zEnd) then
				last = b
			end
		end
		local bottom, top = last.floorY - 6, Config.WATER_Y - 0.6
		local function column(x: number, wide: number, high: number, front: number)
			Util.D({ Name = "Cliff", Size = Vector3.new(wide, high, 16), Position = Vector3.new(x, bottom + high / 2, front - 8), Color = last.floor:Lerp(Color3.new(0, 0, 0), crng:NextNumber(0.35, 0.6)), Material = Enum.Material.Slate, CastShadow = false, Parent = cliffs })
		end
		for x = -W / 2, W / 2, 48 do
			column(x, 60, top - bottom, w.zBottom - 6 - crng:NextNumber(0, 9)) -- the solid back row
			column(x + crng:NextNumber(-14, 14), crng:NextNumber(26, 40), (top - bottom) * crng:NextNumber(0.3, 0.75), w.zBottom - crng:NextNumber(0, 5)) -- broken ledges in front
		end
	end
	P({ Name = "Wall", Size = Vector3.new(2 * HALF, 120, 4), Position = Vector3.new(0, 40, 268), Transparency = 1, Parent = bounds })

	-- (The mini-games live on the Mini-Game Island: Map/MiniGameIsland.luau, built at runtime.)
end
