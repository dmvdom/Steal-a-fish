-- Living reefs (Living reefs chat): semi-realistic Blender coral reefs, a richer sea floor, bubbles and
-- light shafts per zone. Kit: assets/blender/make_reefs.py -> templates in ServerStorage.ReefKit, laid out
-- in shared/ReefModels (part -> colour role, palettes per zone). Step 1 = the Shallow Reef look test.
-- Nothing here collides or blocks raycasts, and tall pieces keep clear of every nest, its guardian's
-- spot and the run from the nest back to the beach. Without the kit this does nothing (old decor stays).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local ReefModels = require(ReplicatedStorage.Shared.ReefModels)

local Reefs = {}

local HALF = Config.MAP_HALF_WIDTH
local rgb = Color3.fromRGB
local BUBBLE = "rbxassetid://83956471591060"
local SHAFT_IMAGE = "rbxassetid://126711302218684"

-- zones done so far (by Config.Biomes name); later steps add the rest
local ZONES = { ["Shallow Reef"] = true }

local function kit(): Folder?
	return ServerStorage:FindFirstChild("ReefKit") :: Folder?
end

local function template(name: string): Model?
	local f = kit()
	local info = ReefModels.Models[name]
	return f and info and f:FindFirstChild(info.model) :: Model?
end

local function color(c: { number }): Color3
	return rgb(c[1], c[2], c[3])
end

-- Recolours a clone's parts from a palette (part name -> role -> colour).
local function paint(m: Model, name: string, palette: any)
	local roles = ReefModels.Models[name].parts
	local neon = {}
	for _, r in palette.neon or {} do
		neon[r] = true
	end
	for _, p in m:GetChildren() do
		if p:IsA("BasePart") then
			local role = roles[p.Name]
			local c = role and palette[role]
			if c then
				p.Color = color(c)
				if neon[role] then
					p.Material = Enum.Material.Neon
				end
			end
		end
	end
end

local function place(name: string, cf: CFrame, scale: number, palette: any, parent: Instance): Model?
	local tpl = template(name)
	if not tpl then
		return nil
	end
	local m = tpl:Clone()
	paint(m, name, palette)
	if scale ~= 1 then
		m:ScaleTo(scale)
	end
	m:PivotTo(cf)
	m.Parent = parent
	return m
end

-- Floor tiles over a sizeX x sizeZ rectangle centred on `cf` (stretched a little so whole tiles fit).
local function floorTiles(cf: CFrame, sizeX: number, sizeZ: number, palette: any, parent: Instance)
	local tpl = template("Floor")
	if not tpl then
		return
	end
	local tile = ReefModels.Models.Floor.tile
	local nx, nz = math.max(1, math.round(sizeX / tile)), math.max(1, math.round(sizeZ / tile))
	local sx, sz = sizeX / nx / tile, sizeZ / nz / tile
	local src = tpl:Clone()
	paint(src, "Floor", palette)
	local pivot = src:GetPivot()
	for i = 0, nx - 1 do
		for k = 0, nz - 1 do
			local center = cf * CFrame.new(-sizeX / 2 + (i + 0.5) * sizeX / nx, 0, -sizeZ / 2 + (k + 0.5) * sizeZ / nz)
			for _, part in src:GetChildren() do
				if part:IsA("BasePart") then
					local rel = pivot:ToObjectSpace(part.CFrame)
					local p = part:Clone()
					-- template parts are only yawed by 0/180 degrees, so local X/Z stay along X/Z
					p.Size = Vector3.new(part.Size.X * sx, part.Size.Y, part.Size.Z * sz)
					p.CFrame = center * CFrame.new(rel.X * sx, rel.Y, rel.Z * sz) * rel.Rotation
					p.Name = "ReefFloor" .. part.Name
					p.Parent = parent
				end
			end
		end
	end
	src:Destroy()
end

-- Sea floor height at z inside area i (its entry slope, then flat).
local function floorAt(i: number, z: number): number
	local b = Config.Biomes[i]
	local w = Config.Worlds[b.world]
	local topZ, topY, lowZ
	if b.indexInWorld == 1 then
		topZ, topY, lowZ = w.safeZ, 0, b.zStart - 50
	else
		topZ, topY, lowZ = b.zStart, Config.Biomes[i - 1].floorY, b.zStart - Config.SLOPE_LENGTH
	end
	if z <= lowZ then
		return b.floorY
	end
	local t = math.clamp((topZ - z) / (topZ - lowZ), 0, 1)
	return topY + (b.floorY - topY) * t
end

-- Keep-out zones round each nest: the eggs, the guardian's sleeping spot, and the run to the beach (+Z).
local function nestZones(area: Folder): { { c: Vector3, h: Vector3, r: number } }
	local zones = {}
	local nests = area:FindFirstChild("Nests")
	for _, nest in (nests and nests:GetChildren() or {}) do
		local sum, n = Vector3.zero, 0
		for _, s in nest:GetChildren() do
			if s:IsA("BasePart") and s.Name:match("^Spot") then
				sum += s.Position
				n += 1
			end
		end
		local home = nest:FindFirstChild("GuardianHome") :: BasePart?
		if n > 0 then
			local c = sum / n
			table.insert(zones, { c = c, h = if home then home.Position else c, r = if nest.Name == "BossNest" then 46 else 0 })
		end
	end
	return zones
end

local function segDist(p: Vector2, a: Vector2, b: Vector2): number
	local ab = b - a
	local len2 = ab:Dot(ab)
	local t = if len2 > 0 then math.clamp((p - a):Dot(ab) / len2, 0, 1) else 0
	return (p - (a + ab * t)).Magnitude
end

local function blocked(zones: any, x: number, z: number, tall: boolean, radius: number): boolean
	if math.abs(x) > HALF - 2 - radius then
		return true
	end
	local p = Vector2.new(x, z)
	for _, zn in zones do
		local c, h = Vector2.new(zn.c.X, zn.c.Z), Vector2.new(zn.h.X, zn.h.Z)
		local need = (if tall then 19 else 12) + radius + zn.r
		if segDist(p, c, h) < need then
			return true
		end
		-- the run home: a lane from the nest towards the beach stays clear of anything tall
		if tall and z > zn.c.Z and math.abs(x - zn.c.X) < 13 + radius then
			return true
		end
	end
	return false
end

local function bubbles(parent: Instance, pos: Vector3, rate: number, size: number)
	local a = Instance.new("Part")
	a.Name = "BubbleVent"
	a.Size = Vector3.new(0.5, 0.5, 0.5)
	a.Transparency = 1
	a.Anchored, a.CanCollide, a.CanQuery, a.CanTouch, a.CastShadow = true, false, false, false, false
	a.Position = pos
	local e = Instance.new("ParticleEmitter")
	e.Name = "Bubbles"
	e.Texture = BUBBLE
	e.Color = ColorSequence.new(rgb(235, 255, 250))
	e.LightEmission = 0.35
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, size * 0.5), NumberSequenceKeypoint.new(1, size) })
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(0.85, 0.3), NumberSequenceKeypoint.new(1, 1) })
	e.Lifetime = NumberRange.new(3.5, 5)
	e.Speed = NumberRange.new(3, 4.5)
	e.SpreadAngle = Vector2.new(9, 9)
	e.Acceleration = Vector3.new(0, 0.4, 0)
	e.RotSpeed = NumberRange.new(-40, 40)
	e.Rate = rate
	e.EmissionDirection = Enum.NormalId.Top
	e.Parent = a
	a.Parent = parent
end

local function shaft(parent: Instance, x: number, z: number, floorY: number, rng: Random)
	local top = Vector3.new(x, Config.WATER_Y - 0.6, z)
	local bottom = Vector3.new(x + 7, floorY + 1, z - 3)
	local a = Instance.new("Part")
	a.Name = "LightShaft"
	a.Size = Vector3.new(1, 1, 1)
	a.Transparency = 1
	a.Anchored, a.CanCollide, a.CanQuery, a.CanTouch, a.CastShadow = true, false, false, false, false
	a.Position = top
	local a0, a1 = Instance.new("Attachment"), Instance.new("Attachment")
	a0.Parent, a1.Parent = a, a
	a1.WorldPosition = bottom
	local beam = Instance.new("Beam")
	beam.Attachment0, beam.Attachment1 = a0, a1
	beam.Texture = SHAFT_IMAGE
	beam.TextureMode = Enum.TextureMode.Stretch
	beam.FaceCamera = true
	beam.LightEmission = 1
	beam.LightInfluence = 0
	beam.Color = ColorSequence.new(rgb(255, 236, 190), rgb(200, 255, 235))
	beam.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.55), NumberSequenceKeypoint.new(0.6, 0.78), NumberSequenceKeypoint.new(1, 1) })
	local w = rng:NextNumber(5, 9)
	beam.Width0, beam.Width1 = w, w * 1.9
	beam.Segments = 2
	beam.Parent = a
	a.Parent = parent
end

local LOW = { "BrainCoral", "Anemone", "SeaGrass", "Starfish", "Clam" }
local CORALS = { "FanCoral", "BranchCoral", "TubeCoral", "BrainCoral", "Anemone", "SeaGrass" }

local function buildZone(map: Folder, i: number)
	local b = Config.Biomes[i]
	local area = (map:FindFirstChild("Biomes") :: Folder):FindFirstChild("Biome" .. i) :: Folder?
	if not area or area:FindFirstChild("Reefs") then
		return
	end
	local sets = ReefModels.Zones[b.name]
	if not sets then
		return
	end
	local palettes = {}
	for _, s in sets do
		table.insert(palettes, ReefModels.Palettes[s])
	end
	local rng = Random.new(1200 + i)
	local f = Instance.new("Folder")
	f.Name = "Reefs"
	local function pal(): any
		return palettes[rng:NextInteger(1, #palettes)]
	end

	-- 1. sea floor: swap the plain sand tiles for the reef floor (the flat part, plus the entry slope)
	local W = 2 * HALF + 20
	local w = Config.Worlds[b.world]
	local first = b.indexInWorld == 1
	local flatStart = if first then b.zStart - 50 else b.zStart - Config.SLOPE_LENGTH
	for _, p in area:GetChildren() do
		if p:IsA("MeshPart") and p.Name == "Sand" then
			p:Destroy()
		end
	end
	floorTiles(CFrame.new(0, b.floorY, (flatStart + b.zEnd) / 2), W, flatStart - b.zEnd, palettes[1], f)
	if first and b.world == 1 then
		-- the home beach's slope into the sea lives in Map.Hub (Terrain.slope)
		local hub = map:FindFirstChild("Hub")
		for _, p in (hub and hub:GetChildren() or {}) do
			if p:IsA("MeshPart") and p.Name == "Sand" and p.Position.Z < w.safeZ - 1 and p.Position.Z > flatStart - 5 then
				p:Destroy()
			end
		end
	end
	do
		local zTop, zLow = if first then w.safeZ else b.zStart, flatStart
		local yTop = if first then 0 else Config.Biomes[i - 1].floorY
		local len, drop = zTop - zLow, yTop - b.floorY
		local along = math.sqrt(len * len + drop * drop)
		local cf = CFrame.new(0, (yTop + b.floorY) / 2, (zTop + zLow) / 2) * CFrame.Angles(-math.asin(drop / along), 0, 0)
		floorTiles(cf, W, along, palettes[1], f)
	end
	-- the old blocky corals and rocks give way to the reef
	local old = area:FindFirstChild("Decor")
	if old then
		old:Destroy()
	end

	-- 2. reefs. Under water from a little past the shoreline to the end of the area.
	local zones = nestZones(area)
	local zFrom = if first then w.safeZ - 22 else b.zStart - 6
	local zTo = b.zEnd + 6
	local count = 0
	local function put(name: string, x: number, z: number, scale: number, palette: any?): Model?
		local info = ReefModels.Models[name]
		local radius = math.max(info.size[1], info.size[3]) * scale / 2
		if blocked(zones, x, z, info.tall, radius * 0.7) then
			return nil
		end
		local y = floorAt(i, z) - (if z > flatStart then 0.35 * scale else 0.05)
		local m = place(name, CFrame.new(x, y, z) * CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0), scale, palette or pal(), f)
		if m then
			count += 1
		end
		return m
	end
	-- a reef patch: an anchor (rock or big coral) with corals, grass and critters round it
	local function patch(cx: number, cz: number, big: number, n: number)
		local anchor = if rng:NextNumber() < 0.45 then "RockSpire" elseif rng:NextNumber() < 0.6 then "RockCluster" else "BranchCoral"
		local s = if anchor == "BranchCoral" then big * 1.4 else big
		if put(anchor, cx, cz, s) and rng:NextNumber() < 0.35 then
			bubbles(f, Vector3.new(cx, floorAt(i, cz) + 1, cz), rng:NextNumber(1.5, 3), rng:NextNumber(0.5, 0.9))
		end
		for _ = 1, n do
			local a, d = rng:NextNumber(0, 2 * math.pi), rng:NextNumber(3.5, 9) * big
			local name = CORALS[rng:NextInteger(1, #CORALS)]
			local sc = rng:NextNumber(0.75, 1.5) * (if name == "BrainCoral" then 1.3 else 1)
			put(name, cx + math.cos(a) * d, cz + math.sin(a) * d, sc)
		end
		for _ = 1, rng:NextInteger(1, 3) do
			local a, d = rng:NextNumber(0, 2 * math.pi), rng:NextNumber(2, 8) * big
			put(if rng:NextNumber() < 0.6 then "Starfish" else "Clam", cx + math.cos(a) * d, cz + math.sin(a) * d, rng:NextNumber(0.8, 1.4))
		end
	end

	-- 2a. thick reef walls along both side edges
	for _, side in { -1, 1 } do
		local z = zFrom
		while z > zTo do
			patch(side * rng:NextNumber(HALF - 36, HALF - 12), z, rng:NextNumber(1.2, 2.1), rng:NextInteger(4, 7))
			if rng:NextNumber() < 0.6 then
				put(CORALS[rng:NextInteger(1, 3)], side * rng:NextNumber(HALF - 62, HALF - 40), z + rng:NextNumber(-5, 5), rng:NextNumber(1, 1.8))
			end
			z -= rng:NextNumber(10, 17)
		end
	end
	-- 2b. reef patches between the nests (the nest columns are evenly spread across the area)
	local NESTS = Config.NESTS_PER_BIOME
	local step = (2 * HALF - 100) / NESTS
	for k = 1, NESTS - 1 do
		local mid = -HALF + 50 + k * step
		for _ = 1, 4 do
			patch(mid + rng:NextNumber(-10, 10), rng:NextNumber(zTo + 8, flatStart - 4), rng:NextNumber(0.8, 1.3), rng:NextInteger(3, 5))
		end
	end
	-- 2c. low life scattered over the floor and the slope (never anything tall on the run to the beach)
	for _ = 1, 140 do
		local name = LOW[rng:NextInteger(1, #LOW)]
		put(name, rng:NextNumber(-HALF + 10, HALF - 10), rng:NextNumber(zTo, zFrom), rng:NextNumber(0.6, 1.3))
	end

	-- 3. bubbles from a few clams and vents, light shafts from the surface
	local clams = 0
	for _, m in f:GetChildren() do
		if m:IsA("Model") and m.Name == "ReefClam" and clams < 10 and rng:NextNumber() < 0.5 then
			clams += 1
			bubbles(f, m:GetPivot().Position + Vector3.new(0, 1.5, 0), rng:NextNumber(0.6, 1.4), 0.45)
		end
	end
	for _ = 1, 14 do
		local x, z = rng:NextNumber(-HALF + 30, HALF - 30), rng:NextNumber(zTo + 10, zFrom - 6)
		shaft(f, x, z, floorAt(i, z), rng)
	end
	f:SetAttribute("Pieces", count)
	f.Parent = area
end

-- Builds the reefs for every zone done so far. Safe to call again (skips zones already built).
function Reefs.ensure(map: Folder)
	if not kit() then
		return
	end
	for i, b in Config.Biomes do
		if ZONES[b.name] then
			local ok, err = pcall(buildZone, map, i)
			if not ok then
				warn("[Reefs] " .. b.name .. ": " .. tostring(err))
			end
		end
	end
end

return Reefs
