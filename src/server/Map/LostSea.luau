-- The Lost Dimension (world 4): Dragonbone Beach and the big scenery of its eight zones.
-- Kits: assets/blender/make_lostsea_a / _b / _c / _d.py -> templates in ServerStorage.LostSeaKit (saved in
-- the place, not synced by Rojo). A model that is missing is simply skipped.
-- Runs before Map/Reefs, which keeps its corals off everything listed in LostSea.taken.
-- Tall pieces stay clear of the nests, the guardians' beds and the run from each nest to the beach.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Models = require(script.Parent.Models)
local Util = require(script.Parent.Util)

local LostSea = {}

local WORLD = 4
local HALF = Config.MAP_HALF_WIDTH
local rgb = Color3.fromRGB
local AMBER = rgb(255, 170, 60)

-- [area index] = what already stands there: { p = Vector2(x, z), r = radius }
LostSea.taken = {} :: { [number]: { { p: Vector2, r: number } } }

---------------------------------------------------------------------------
-- Placing one model
---------------------------------------------------------------------------
local function template(name: string): Model?
	local kit = ServerStorage:FindFirstChild("LostSeaKit")
	local t = kit and kit:FindFirstChild(name)
	return if t and t:IsA("Model") then t else nil
end

local sizes: { [string]: Vector3 } = {}
local function sizeOf(name: string): Vector3?
	local t = template(name)
	if not t then
		return nil
	end
	sizes[name] = sizes[name] or t:GetExtentsSize()
	return sizes[name]
end

-- lamp = range of a PointLight in the model's glowing part (its own colour)
local function place(parent: Instance, name: string, cf: CFrame, scale: number, lamp: number?): Model?
	local t = template(name)
	if not t then
		return nil
	end
	Util.breathe()
	local m = t:Clone()
	if scale ~= 1 then
		m:ScaleTo(scale)
	end
	m:PivotTo(cf)
	local glowPart: BasePart? = nil
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanTouch = false
			if not p.CanCollide then
				p.CanQuery = false
			end
			if not glowPart and p.Material == Enum.Material.Neon then
				glowPart = p
			end
		end
	end
	if lamp and glowPart then
		local l = Instance.new("PointLight")
		l.Color = glowPart.Color
		l.Range = lamp
		l.Brightness = 1.4
		l.Shadows = false
		l.Parent = glowPart
	end
	pcall(function()
		m.LevelOfDetail = Enum.ModelLevelOfDetail.StreamingMesh -- far away it becomes one cheap mesh
	end)
	m.Parent = parent
	return m
end

---------------------------------------------------------------------------
-- Dragonbone Beach. x = along the beach, d = studs behind the safe line (0 = waterline, 172 = back).
-- You arrive at d = 146 and walk to the sea through the dragon's ribs (WorldService.spawnFor).
---------------------------------------------------------------------------
local BEACH = {
	-- the dragon: ribs over the path, its skull resting beside it, looking out to sea
	{ "DragonRibs", 0, 96, 0, 1 },
	{ "DragonSkull", -78, 52, 24, 1.05, lamp = 26 },
	{ "RuinGate", 0, 26, 0, 1.25, lamp = 22 }, -- the last thing between you and the water
	{ "TikiHead", -34, 20, 12, 1, lamp = 18 },
	{ "TikiHead", 34, 20, -12, 1, lamp = 18 },
	{ "TikiHead", -190, 24, 14, 1.25, lamp = 18 },
	{ "TikiHead", 196, 26, -14, 1.25, lamp = 18 },
	{ "ExplorerCamp", 104, 66, -28, 1, lamp = 20 },
	{ "RuinGate", -262, 84, 48, 1.1, lamp = 18 },
	{ "RuinGate", 268, 92, -40, 1.1, lamp = 18 },
	-- cliffs and waterfalls all along the back, and round the corners
	{ "JungleFall", 0, 170, 0, 1.45 },
	{ "JungleFall", -98, 172, 5, 1.35 },
	{ "JungleFall", 100, 172, -6, 1.4 },
	{ "JungleFall", -196, 168, 10, 1.5 },
	{ "JungleFall", 200, 168, -9, 1.35 },
	{ "JungleFall", -296, 158, 24, 1.5 },
	{ "JungleFall", 298, 158, -24, 1.45 },
	{ "JungleFall", -342, 74, 84, 1.25 },
	{ "JungleFall", 342, 76, -84, 1.25 },
}
-- what grows between them: { model, how many, smallest, biggest scale, lamp range }
local BEACH_SCATTER = {
	{ "TreeFern", 22, 0.85, 1.35 },
	{ "Horsetail", 10, 0.7, 1.1 },
	{ "AmberCluster", 12, 0.8, 1.4, 18 },
	{ "FernBush", 46, 0.7, 1.3 },
}

local function groundY(): number
	return Models.groundLift() * 0.6 -- the sand tiles ripple a little above the flat sand
end

local function title(parent: Instance, w: any)
	-- carved stone name board, high on the waterfall cliff behind the arrival spot (you see it when you look back)
	-- and the same words over the gate by the water, facing the beach
	local z = w.safeZ + 26
	for _, side in { { z - 1.4, Enum.NormalId.Front }, { z + 1.4, Enum.NormalId.Back } } do
		local slab = Util.D({ Name = "GateName", Size = Vector3.new(26, 4.4, 0.5), Position = Vector3.new(0, 35.5, side[1]), Color = rgb(74, 68, 62), Material = Enum.Material.Slate, Parent = parent })
		Util.surfaceText(slab, side[2], string.upper(w.name), AMBER, 30)
	end
	for _, x in { -11, 11 } do
		Util.D({ Name = "GatePost", Size = Vector3.new(1.2, 6, 1.2), Position = Vector3.new(x, 32, z), Color = rgb(60, 55, 50), Material = Enum.Material.Slate, Parent = parent })
	end
end

local function beach(map: Instance)
	local w = Config.Worlds[WORLD]
	local hub = map:FindFirstChild("Hub")
	local home = hub and hub:FindFirstChild("Beach" .. WORLD)
	if not home then
		return
	end
	local f = Instance.new("Folder")
	f.Name = "Dragonbone"
	local y = groundY()
	local taken = { { p = Vector2.new(46, 50), r = 18 } } -- the portal home
	for _, s in BEACH do
		local size = sizeOf(s[1])
		if size then
			local x, z = s[2], w.safeZ + s[3]
			place(f, s[1], CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(s[4]), 0), s[5], s.lamp)
			local r = math.rad(s[4])
			local reach = math.abs(math.sin(r)) * size.Z + math.abs(math.cos(r)) * size.X
			table.insert(taken, { p = Vector2.new(x, s[3]), r = reach * s[5] / 2 })
		end
	end
	if template("RuinGate") then
		title(f, w)
	end
	-- nobody squeezes in behind the waterfall cliffs (the pool's steps stay in front of it)
	Util.P({ Name = "CliffStop", Size = Vector3.new(2 * HALF, 70, 2), Position = Vector3.new(0, 34, w.safeZ + 161), Transparency = 1, CanQuery = false, CastShadow = false, Parent = f })
	-- torches down both sides of the path
	for d = 14, 142, 18 do
		for _, side in { -1, 1 } do
			if not (d > 56 and d < 136) then -- the ribs line that stretch
				place(f, "StoneTorch", CFrame.new(side * 17, y, w.safeZ + d), 1, 20)
			end
		end
	end
	local rng = Random.new(4004)
	for _, s in BEACH_SCATTER do
		local size = sizeOf(s[1])
		if size then
			local left, tries = s[2], 0
			while left > 0 and tries < s[2] * 14 do
				tries += 1
				local scale = rng:NextNumber(s[3], s[4])
				local r = math.max(size.X, size.Z) * scale * 0.36
				-- most of it towards the back and the sides, the open sand stays open
				local x = rng:NextNumber(-HALF + 10, HALF - 10)
				local d = if rng:NextNumber() < 0.7 then rng:NextNumber(110, 160) else rng:NextNumber(18, 110)
				local ok = math.abs(x) > 24 + r and d - r > 13
				for _, t in taken do
					ok = ok and (t.p - Vector2.new(x, d)).Magnitude > t.r + r
				end
				if ok then
					left -= 1
					table.insert(taken, { p = Vector2.new(x, d), r = r })
					place(f, s[1], CFrame.new(x, y, w.safeZ + d) * CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0), scale, s[5])
				end
			end
		end
	end
	f.Parent = home
end

-- The way in on the home beach and the way back: two stone dragons round a ring of runes, on a stepped
-- platform. Everything that floats, turns or glows is added by client/MysticPortal (attribute GateScale).
local function mysticGate(portal: Instance, scale: number): boolean
	local core = portal:FindFirstChild("PortalCore")
	local board = portal:FindFirstChild("PortalSign")
	if not (core and core:IsA("BasePart") and board and board:IsA("BasePart") and template("MysticGate")) then
		return false
	end
	local foot = core.CFrame * CFrame.new(0, groundY() - core.Position.Y, 0)
	local front = foot * CFrame.Angles(0, math.pi, 0) -- the dragons look at where you come from
	place(portal, "PortalDais", front, scale)
	place(portal, "MysticGate", front, scale)
	for _, side in { -1, 1 } do
		place(portal, "PortalCrystals", front * CFrame.new(side * 23 * scale, 0, -5 * scale) * CFrame.Angles(0, side * 0.7, 0), scale * 0.9, 12)
	end
	for _, p in portal:GetChildren() do
		if p.Name == "Frame" then
			p:Destroy()
		end
	end
	for _, d in core:GetChildren() do
		if d:IsA("ParticleEmitter") then
			d:Destroy()
		end
	end
	core.Transparency = 1
	core.Size = Vector3.new(12.4, 14, 1.2) * scale
	core.CFrame = foot * CFrame.new(0, 9.2 * scale, 0)
	-- the name burns in the air above the crystal
	board.Transparency = 1
	board.Size = Vector3.new(34, 9, 0.5) * scale
	board.CFrame = foot * CFrame.new(0, 44 * scale, 0)
	for _, g in board:GetChildren() do
		if g:IsA("SurfaceGui") then
			g.LightInfluence = 0
			g.Brightness = 1.4
		end
	end
	portal:SetAttribute("GateScale", scale)
	return true
end

-- the same without the dragons' models: an old stone gate instead of the plain striped frame
local function stoneGate(portal: Instance)
	local core = portal:FindFirstChild("PortalCore")
	local board = portal:FindFirstChild("PortalSign")
	local size = sizeOf("RuinGate")
	if not (core and core:IsA("BasePart") and board and board:IsA("BasePart") and size) then
		return
	end
	local foot = core.CFrame * CFrame.new(0, -core.Position.Y, 0)
	-- its good side looks at where you come from: the plaza, or the sea
	if place(portal, "RuinGate", foot * CFrame.Angles(0, math.pi, 0), 1.05, 24) then
		for _, p in portal:GetChildren() do
			if p.Name == "Frame" then
				p:Destroy()
			end
		end
		board.CFrame = foot * CFrame.new(0, size.Y * 1.05 + 3, 0)
	end
end

---------------------------------------------------------------------------
-- The zones. Each line: { model, how many, smallest, biggest scale, ... }
--   lamp    = light range in its glowing part
--   at      = { x, t }: the first one goes as near as possible to this spot (t: 0 = the beach side of
--             the zone, 1 = its deep end); the others spread out
--   gate    = something you sail through: always square to the lanes
--   breach  = may stick out of the water (otherwise it is shrunk to stay under)
--   low     = flat or tiny: may lie in the lanes
--   edge    = along the two side walls
--   up      = floats this many studs above the floor
--   sink    = pushed this deep into the floor (times its scale)
---------------------------------------------------------------------------
local ZONES: { [string]: { { [any]: any } } } = {
	["Starship Graveyard"] = {
		{ "StarFreighter", 1, 1, 1, at = { -30, 0.6 }, gate = true, breach = true, lamp = 40 },
		{ "CrashedSaucer", 3, 0.75, 1.05, at = { 150, 0.12 }, breach = true, lamp = 36 },
		{ "EngineRing", 3, 0.75, 0.95, gate = true, breach = true, lamp = 34 },
		{ "RobotHead", 2, 0.8, 1.05, breach = true, lamp = 26 },
		{ "EscapePod", 6, 0.8, 1.2, lamp = 18 },
		{ "AlienPods", 8, 0.7, 1.1, lamp = 20 },
		{ "AntennaPlant", 14, 0.6, 0.9, lamp = 18 },
		{ "PowerCells", 10, 0.7, 1.2, lamp = 18 },
		{ "GooPool", 12, 0.6, 1.2, low = true },
	},
	["Fossil Lagoon"] = {
		{ "SeaDinoSkeleton", 3, 0.95, 1.1, at = { 0, 0.55 } },
		{ "AmmoniteFossil", 6, 0.9, 1.5 },
		{ "AmberPillar", 9, 0.8, 1.15, lamp = 22, breach = true },
		{ "TreeFern", 12, 0.95, 1.3, breach = true, edge = true },
		{ "Horsetail", 16, 0.7, 1.05, breach = true },
		{ "DinoNest", 5, 0.8, 1.1, low = true },
		{ "AmberCluster", 14, 0.6, 1.3, lamp = 16 },
		{ "FernBush", 26, 0.6, 1.1, low = true },
	},
	["Frostbite Bay"] = {
		{ "FrozenShip", 1, 1.15, 1.15, at = { 130, 0.5 }, breach = true },
		{ "Iceberg", 5, 0.8, 1.15, breach = true },
		{ "IceArch", 4, 0.85, 1.05, gate = true, breach = true },
		{ "Iceberg", 6, 0.45, 0.7, breach = true, edge = true },
		{ "IceSpikes", 16, 0.7, 1.4, lamp = 18 },
		{ "SnowMound", 18, 0.8, 1.6, low = true, sink = 0.6 },
	},
	["Sunken City"] = {
		{ "Temple", 1, 1.05, 1.05, at = { 0, 0.6 }, gate = true, lamp = 34 },
		{ "SeaKingStatue", 1, 0.98, 0.98, at = { -150, 0.35 } },
		{ "CityGate", 2, 0.95, 1, at = { 40, 0.02 }, gate = true },
		{ "Aqueduct", 3, 0.95, 1.1, gate = true },
		{ "GoldDome", 4, 0.8, 1.3 },
		{ "RuneObelisk", 7, 0.9, 1.3, lamp = 20 },
		{ "Column", 16, 0.85, 1.2 },
		{ "BrokenColumn", 14, 0.8, 1.2 },
		{ "FallenColumn", 10, 0.8, 1.1, low = true },
		{ "Mosaic", 5, 0.8, 1.15, low = true },
		{ "Amphoras", 14, 0.7, 1.2, low = true },
	},
	["Ghost Harbor"] = {
		{ "GhostShip", 2, 0.95, 1.05, at = { -120, 0.45 }, lamp = 34 },
		{ "LeaningLighthouse", 1, 1.05, 1.05, at = { 190, 0.3 }, lamp = 60 },
		{ "SkullRock", 2, 0.95, 1.2, lamp = 30 },
		{ "ChainArch", 4, 0.9, 1.05, gate = true },
		{ "BrokenPier", 4, 0.8, 1.05 },
		{ "GiantAnchor", 5, 0.8, 1.2 },
		{ "GhostLantern", 12, 0.85, 1.15, lamp = 26 },
		{ "DeadCoral", 16, 0.7, 1.3 },
		{ "Gravestones", 12, 0.8, 1.2, low = true },
		{ "CannonPile", 8, 0.8, 1.1, low = true },
	},
	["Thunder Reef"] = {
		{ "ThunderArch", 4, 0.95, 1.15, gate = true, lamp = 30 },
		{ "StormSpire", 9, 0.8, 1.35, lamp = 28 },
		{ "StormBuoy", 3, 0.9, 1.1 },
		{ "LightningRod", 8, 0.85, 1.2, lamp = 26 },
		{ "PlasmaOrb", 6, 0.9, 1.4, lamp = 26 },
		{ "TeslaCoral", 14, 0.7, 1.25, lamp = 20 },
		{ "BoltCrystals", 14, 0.7, 1.3, lamp = 20 },
		{ "StormCloud", 14, 0.8, 1.5, up = 40, low = true },
		{ "BoltPatch", 16, 0.7, 1.2, low = true },
	},
	["Dragon's Deep"] = {
		{ "DragonGate", 2, 1.1, 1.2, at = { 0, 0.04 }, gate = true, lamp = 34 },
		{ "MagmaFall", 4, 1, 1.4, lamp = 44 },
		{ "DragonStatue", 4, 0.95, 1.25, lamp = 26 },
		{ "DragonHoard", 4, 0.8, 1.1, lamp = 24 },
		{ "DragonEggNest", 4, 0.8, 1.15, lamp = 24 },
		{ "BoneGiant", 4, 0.9, 1.2 },
		{ "ObsidianSpire", 14, 0.8, 1.6, lamp = 24 },
		{ "ChainPillar", 8, 0.9, 1.3 },
		{ "MagmaCrack", 18, 0.7, 1.2, low = true },
	},
	["Galaxy's Edge"] = {
		{ "StarGate", 3, 1, 1.4, at = { 0, 0.05 }, gate = true, lamp = 44 },
		{ "GalaxyFountain", 3, 0.95, 1.3, lamp = 36 },
		{ "CosmicTree", 9, 0.85, 1.5, lamp = 34 },
		{ "CometRock", 5, 0.8, 1.2, lamp = 24 },
		{ "ZodiacPillar", 9, 0.9, 1.4, lamp = 20 },
		{ "StarCrystal", 14, 0.7, 1.6, lamp = 24 },
		{ "RingPlanet", 6, 0.6, 1.25, up = 62, low = true },
		{ "LivingPlanet", 5, 0.6, 1.2, up = 56, low = true },
		{ "StarPatch", 16, 0.8, 1.5, low = true },
	},
}

type Nest = { c: Vector2, h: Vector2, r: number }
local function nestsOf(area: Instance): { Nest }
	local list = {}
	local nests = area:FindFirstChild("Nests")
	for _, nest in nests and nests:GetChildren() or {} do
		local sum, n = Vector3.zero, 0
		for _, s in nest:GetChildren() do
			if s:IsA("BasePart") and s.Name:match("^Spot") then
				sum += s.Position
				n += 1
			end
		end
		local home = nest:FindFirstChild("GuardianHome")
		if n > 0 and home and home:IsA("BasePart") then
			table.insert(list, {
				c = Vector2.new(sum.X / n, sum.Z / n),
				h = Vector2.new(home.Position.X, home.Position.Z),
				r = if nest.Name == "BossNest" then 46 else 0,
			})
		end
	end
	return list
end

local function segDist(p: Vector2, a: Vector2, b: Vector2): number
	local ab = b - a
	local len2 = ab:Dot(ab)
	local t = if len2 > 0 then math.clamp((p - a):Dot(ab) / len2, 0, 1) else 0
	return (p - (a + ab * t)).Magnitude
end

-- hw, hd = half width and half depth of the thing
local function blocked(nests: { Nest }, p: Vector2, hw: number, hd: number, low: boolean): boolean
	if math.abs(p.X) > HALF - 3 - hw then
		return true
	end
	local r = math.max(hw, hd)
	for _, n in nests do
		if segDist(p, n.c, n.h) < (if low then 13 else 18) + r + n.r then
			return true
		end
		-- the run home stays open
		if not low and p.Y > n.c.Y and math.abs(p.X - n.c.X) < 11 + hw then
			return true
		end
	end
	return false
end

-- The end of the ocean, right behind the last boss: the sea simply stops and there is only space.
-- A dark wall full of stars, with planets hanging in front of it.
local function starWall(parent: Instance, b: any)
	local rng = Random.new(77)
	local depth = Config.WATER_Y - b.floorY
	local z = b.zEnd - 14
	Util.D({ Name = "SpaceWall", Size = Vector3.new(2 * HALF, depth + 26, 3), Position = Vector3.new(0, b.floorY + (depth + 26) / 2 - 6, z), Color = rgb(10, 6, 30), Material = Enum.Material.SmoothPlastic, Parent = parent })
	local COLORS = { rgb(255, 255, 255), rgb(150, 215, 255), rgb(255, 150, 225), rgb(255, 214, 140) }
	for _ = 1, 130 do
		local s = rng:NextNumber(0.5, 1) ^ 3 * 3.4
		Util.D({
			Name = "Star",
			Shape = Enum.PartType.Ball,
			Size = Vector3.one * s,
			Position = Vector3.new(rng:NextNumber(-HALF, HALF), b.floorY + rng:NextNumber(4, depth + 14), z + 1.6),
			Color = COLORS[rng:NextInteger(1, #COLORS)],
			Material = Enum.Material.Neon,
			Parent = parent,
		})
	end
	for k, s in { { "RingPlanet", -205, 0.62, 2.5 }, { "LivingPlanet", 200, 0.56, 2.4 }, { "RingPlanet", 62, 0.8, 1.1 }, { "LivingPlanet", -70, 0.8, 1 } } do
		local size = sizeOf(s[1])
		if size then
			place(parent, s[1], CFrame.new(s[2], b.floorY + depth * s[3] - size.Y * s[4] / 2, z + 4 + size.Z * s[4] / 2) * CFrame.Angles(0, k * 0.9, math.rad(k * 7 - 14)), s[4])
		end
	end
end

local function zone(map: Instance, i: number)
	local b = Config.Biomes[i]
	local biomes = map:FindFirstChild("Biomes")
	local area = biomes and biomes:FindFirstChild("Biome" .. i)
	local recipe = ZONES[b.name]
	if not area or not recipe then
		return
	end
	local rng = Random.new(9000 + i)
	local nests = nestsOf(area)
	local taken = {}
	local floats = {} -- what hangs in the water: these only keep clear of each other and of tall things
	LostSea.taken[i] = taken
	local f = Instance.new("Folder")
	f.Name = "Scenery"
	local zTop = (if b.indexInWorld == 1 then b.zStart - 50 else b.zStart - Config.SLOPE_LENGTH) - 2
	local zLow = b.zEnd + 4
	local room = Config.WATER_Y - b.floorY - 2 -- how tall a thing may be under water
	local count = 0

	for _, s in recipe do
		local size = sizeOf(s[1])
		if not size then
			continue
		end
		for k = 1, s[2] do
			local scale = rng:NextNumber(s[3], s[4])
			if not s.breach and not s.up then
				scale = math.min(scale, room / size.Y)
			end
			local up = if s.up then math.min(s.up * rng:NextNumber(0.75, 1.05), room - size.Y * scale) else 0
			local yaw = if s.gate then math.rad(rng:NextNumber(-7, 7)) + (if rng:NextNumber() < 0.5 then math.pi else 0)
				elseif s.at and k == 1 then math.rad(rng:NextNumber(-12, 12) + 180)
				else rng:NextNumber(0, 2 * math.pi)
			-- models face -Z: turned by 180 degrees they look at the beach, so you meet their good side
			local sin, cos = math.abs(math.sin(yaw)), math.abs(math.cos(yaw))
			local hw = (cos * size.X + sin * size.Z) * scale / 2
			local hd = (cos * size.Z + sin * size.X) * scale / 2
			local r = math.max(hw, hd)
			local low = s.low == true
			local want = if s.at and k == 1 then Vector2.new(s.at[1], zTop - s.at[2] * (zTop - zLow)) else nil

			local best: Vector2?, score = nil, -math.huge
			for _ = 1, if low then 50 else 110 do
				local x = if s.edge
					then (if rng:NextNumber() < 0.5 then -1 else 1) * (HALF - 4 - hw - rng:NextNumber(0, 26))
					else rng:NextNumber(-HALF + 6 + hw, HALF - 6 - hw)
				local p = Vector2.new(x, rng:NextNumber(math.min(zLow + hd, zTop - hd), zTop - hd))
				if want then
					p = want + Vector2.new(rng:NextNumber(-90, 90), rng:NextNumber(-70, 50))
					p = Vector2.new(p.X, math.clamp(p.Y, zLow + hd, math.max(zLow + hd, zTop - hd)))
				end
				if s.up then
					local gap = 70
					for _, t in floats do
						gap = math.min(gap, (p - t.p).Magnitude - t.r - r)
					end
					for _, t in taken do
						if t.top > up - 2 then
							gap = math.min(gap, (p - t.p).Magnitude - t.r - r)
						end
					end
					local sc = gap + rng:NextNumber(0, 25)
					if sc > score then
						best, score = p, sc
					end
					continue
				end
				if blocked(nests, p, hw, hd, low) then
					continue
				end
				local gap = math.huge
				for _, t in taken do
					gap = math.min(gap, (p - t.p).Magnitude - t.r - r)
				end
				if gap < 1.5 then
					continue
				end
				local sc = if want then -(p - want).Magnitude else math.min(gap, 70) + rng:NextNumber(0, 25)
				if sc > score then
					best, score = p, sc
				end
			end
			if best then
				if s.up then
					table.insert(floats, { p = best, r = r * 0.92 })
				else
					table.insert(taken, { p = best, r = if low then r * 0.6 else r * 0.92, top = size.Y * scale })
				end
				local y = b.floorY - (s.sink or 0) * scale + up
				if place(f, s[1], CFrame.new(best.X, y, best.Y) * CFrame.Angles(0, yaw, 0), scale, s.lamp) then
					count += 1
				end
			end
		end
	end
	if b.zEnd <= Config.Worlds[WORLD].zBottom then
		starWall(f, b)
	end
	f:SetAttribute("Pieces", count)
	f.Parent = area
end

-- Builds everything once (safe to call again). One broken zone never stops the rest.
function LostSea.build(map: Instance)
	if not ServerStorage:FindFirstChild("LostSeaKit") then
		return
	end
	local ok, err = pcall(beach, map)
	if not ok then
		warn("[LostSea] beach: " .. tostring(err))
	end
	local w = Config.Worlds[WORLD]
	local portals = map:FindFirstChild("Portals")
	for _, portal in portals and portals:GetChildren() or {} do
		local core = portal:FindFirstChild("PortalCore")
		local z = if core and core:IsA("BasePart") then core.Position.Z else math.huge
		if portal.Name == "Portal" .. WORLD or (z < w.zTop and z > w.safeZ) then
			ok, err = pcall(function()
				if not mysticGate(portal, if portal.Name == "Portal" .. WORLD then 0.9 else 0.6) then
					stoneGate(portal)
				end
			end)
			if not ok then
				warn("[LostSea] portal: " .. tostring(err))
			end
		end
	end
	for i, b in Config.Biomes do
		if b.world == WORLD then
			local fine, why = pcall(zone, map, i)
			if not fine then
				warn("[LostSea] " .. b.name .. ": " .. tostring(why))
			end
		end
	end
end

return LostSea
