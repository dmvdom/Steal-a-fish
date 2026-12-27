-- Living reefs (Living reefs chat): semi-realistic Blender coral reefs, a richer sea floor, bubbles and
-- light shafts per zone. Kit: assets/blender/make_reefs.py -> templates in ServerStorage.ReefKit, laid out
-- in shared/ReefModels (part -> colour role, palettes per zone). Every zone has a recipe (RECIPES below).
-- Nothing here collides or blocks raycasts, and tall pieces keep clear of every nest, its guardian's
-- spot and the run from the nest back to the beach. Without the kit this does nothing (old decor stays).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local ReefModels = require(ReplicatedStorage.Shared.ReefModels)
local LostSea = require(script.Parent.LostSea) -- its scenery stands first: the reefs grow round it
local Util = require(script.Parent.Util)

local Reefs = {}

local HALF = Config.MAP_HALF_WIDTH
local rgb = Color3.fromRGB
local BUBBLE = "rbxassetid://83956471591060"
local SHAFT_IMAGE = "rbxassetid://126711302218684"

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
	Util.breathe()
	local m = tpl:Clone()
	paint(m, name, palette)
	if scale ~= 1 then
		m:ScaleTo(scale)
	end
	m:PivotTo(cf)
	-- far away, streaming swaps the model for a cheap stand-in mesh (big saving on phones)
	pcall(function()
		m.LevelOfDetail = Enum.ModelLevelOfDetail.StreamingMesh
	end)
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
			Util.breathe()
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
	for _, t in zones.props do
		if (p - t.p).Magnitude < t.r + radius + 1.5 then
			return true
		end
	end
	for _, zn in zones.nests do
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

local function shaft(parent: Instance, x: number, z: number, floorY: number, rng: Random, color: ColorSequence)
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
	beam.Color = color
	beam.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.55), NumberSequenceKeypoint.new(0.6, 0.78), NumberSequenceKeypoint.new(1, 1) })
	local w = rng:NextNumber(5, 9)
	beam.Width0, beam.Width1 = w, w * 1.9
	beam.Segments = 2
	beam.Parent = a
	a.Parent = parent
end

local function smoke(parent: Instance, pos: Vector3, color: Color3)
	local a = Instance.new("Part")
	a.Name = "VentSmoke"
	a.Size = Vector3.new(1, 1, 1)
	a.Transparency = 1
	a.Anchored, a.CanCollide, a.CanQuery, a.CanTouch, a.CastShadow = true, false, false, false, false
	a.Position = pos
	local e = Instance.new("ParticleEmitter")
	e.Color = ColorSequence.new(rgb(90, 80, 80))
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1.5), NumberSequenceKeypoint.new(1, 7) })
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.5), NumberSequenceKeypoint.new(1, 1) })
	e.Lifetime = NumberRange.new(3, 5)
	e.Rate = 4
	e.Speed = NumberRange.new(4, 7)
	e.SpreadAngle = Vector2.new(12, 12)
	e.EmissionDirection = Enum.NormalId.Top
	e.Parent = a
	local l = Instance.new("PointLight")
	l.Color = color
	l.Range = 20
	l.Brightness = 2
	l.Parent = a
	a.Parent = parent
end

-- drifting star sparkles (Cosmic Depths and the Void): a big soft box of twinkles
local function sparkles(parent: Instance, pos: Vector3, color: Color3)
	local a = Instance.new("Part")
	a.Name = "StarSparkles"
	a.Size = Vector3.new(60, 14, 60)
	a.Transparency = 1
	a.Anchored, a.CanCollide, a.CanQuery, a.CanTouch, a.CastShadow = true, false, false, false, false
	a.Position = pos
	local e = Instance.new("ParticleEmitter")
	e.Name = "Bubbles" -- the client switches these off on low graphics, same as bubbles
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = ColorSequence.new(color)
	e.LightEmission = 1
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.5, 0.6), NumberSequenceKeypoint.new(1, 0) })
	e.Lifetime = NumberRange.new(2, 4)
	e.Rate = 10
	e.Speed = NumberRange.new(0.2, 0.8)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.Parent = a
	a.Parent = parent
end

-- Zone recipes: what each zone's reef is made of. anchors = the big piece of each reef patch, corals =
-- what grows round it, low = critters and small things scattered over the floor (never tall), landmarks
-- = extra signature pieces { name, count, min scale, max scale }, fixed = landmarks at set spots,
-- ceiling = pieces hanging from a cave roof, glow = add PointLights to some glowing pieces,
-- shafts = light shaft colour (nil = no shafts), keepDecor = keep the zone's old decorations.
type Recipe = {
	anchors: { string },
	corals: { string },
	low: { string },
	landmarks: { { any } }?,
	fixed: { { any } }?,
	ceiling: { { any } }?,
	glow: Color3?,
	vents: Color3?,
	sparkles: Color3?,
	shafts: ColorSequence?,
	keepDecor: boolean?,
	scatter: number?,
}

local SUN = ColorSequence.new(rgb(255, 236, 190), rgb(200, 255, 235))
local RECIPES: { [string]: Recipe } = {
	["Shallow Reef"] = {
		anchors = { "RockSpire", "RockCluster", "BranchCoral" },
		corals = { "FanCoral", "BranchCoral", "TubeCoral", "BrainCoral", "Anemone", "SeaGrass" },
		low = { "BrainCoral", "Anemone", "SeaGrass", "Starfish", "Clam" },
		shafts = SUN,
	},
	["Kelp Forest"] = {
		anchors = { "RockCluster", "RockSpire", "KelpTall" },
		corals = { "KelpTall", "KelpTall", "KelpTall", "SeaGrass", "BranchCoral", "FanCoral", "Anemone" },
		low = { "SeaGrass", "SeaGrass", "Starfish", "BrainCoral", "Clam" },
		landmarks = { { "KelpTall", 70, 0.8, 1.5 } },
		shafts = ColorSequence.new(rgb(240, 240, 170), rgb(170, 255, 200)),
	},
	["Coral Kingdom"] = {
		anchors = { "CoralSpire", "RockCluster", "BranchCoral", "CoralSpire" },
		corals = { "FanCoral", "BranchCoral", "TubeCoral", "BrainCoral", "Anemone", "CoralSpire" },
		low = { "Clam", "BrainCoral", "Starfish", "Anemone" },
		landmarks = { { "CoralArch", 7, 0.9, 1.3 }, { "CoralSpire", 14, 0.9, 1.6 }, { "Clam", 10, 1.8, 2.8 } },
		shafts = ColorSequence.new(rgb(255, 230, 250), rgb(210, 240, 255)),
	},
	["Sunken Ship"] = {
		anchors = { "RockCluster", "RockSpire" },
		corals = { "BranchCoral", "FanCoral", "TubeCoral", "Anemone", "SeaGrass" },
		low = { "Barrel", "Crate", "Cannon", "Starfish", "Barrel", "Crate" },
		fixed = { { "Shipwreck", -120, -770, 23, 1.0 }, { "Shipwreck", 170, -700, -52, 1.0 } },
		landmarks = { { "Anchor", 4, 0.9, 1.3 }, { "Treasure", 6, 0.9, 1.2 }, { "Cannon", 8, 0.9, 1.2 } },
		shafts = ColorSequence.new(rgb(200, 220, 230), rgb(160, 200, 220)),
	},
	["Volcanic Vents"] = {
		anchors = { "VentChimney", "BasaltColumns", "RockSpire" },
		corals = { "TubeCoral", "BasaltColumns", "Anemone", "BranchCoral" },
		low = { "LavaCrack", "LavaCrack", "BrainCoral", "Starfish", "Clam" },
		landmarks = { { "VentChimney", 14, 0.9, 1.6 }, { "LavaCrack", 30, 0.8, 1.4 } },
		vents = rgb(255, 120, 40),
	},
	["Crystal Cave"] = {
		anchors = { "CrystalCluster", "Stalagmite", "RockSpire" },
		corals = { "CrystalCluster", "GlowMushroom", "Anemone", "TubeCoral" },
		low = { "GlowMushroom", "GlowMushroom", "Clam", "Starfish", "BrainCoral" },
		landmarks = { { "CrystalCluster", 20, 1.0, 1.8 } },
		ceiling = { { "Stalagmite", 70, 0.7, 1.6 } },
		glow = rgb(120, 220, 255),
	},
	["Abyssal Trench"] = {
		anchors = { "RockSpire", "CrystalCluster", "RockCluster" },
		corals = { "GlowStalk", "Anemone", "CrystalCluster", "FanCoral", "TubeCoral" },
		low = { "GlowStalk", "Anemone", "Clam", "Starfish" },
		fixed = { { "Ribcage", -150, -1420, 0, 1.0 }, { "WhaleSkull", -150, -1450, 0, 1.2 }, { "Ribcage", 150, -1470, 180, 1.0 }, { "WhaleSkull", 150, -1440, 180, 1.2 } },
		glow = rgb(90, 255, 230),
	},
	["Nebula Shallows"] = {
		anchors = { "CrystalCluster", "RockSpire", "CoralSpire" },
		corals = { "FanCoral", "BranchCoral", "Anemone", "GlowStalk", "CrystalCluster" },
		low = { "GlowStalk", "Starfish", "BrainCoral", "Clam" },
		landmarks = { { "CoralSpire", 10, 0.9, 1.5 }, { "CrystalCluster", 12, 1.0, 1.8 } },
		glow = rgb(255, 140, 255),
		sparkles = rgb(255, 230, 160),
		shafts = ColorSequence.new(rgb(255, 170, 255), rgb(150, 200, 255)),
		keepDecor = true,
		scatter = 90,
	},
	["Asteroid Reef"] = {
		anchors = { "RockCluster", "RockSpire", "CrystalCluster" },
		corals = { "CrystalCluster", "TubeCoral", "BranchCoral", "Anemone" },
		low = { "BrainCoral", "GlowMushroom", "Starfish" },
		landmarks = { { "RockCluster", 18, 1.3, 2.4 }, { "CrystalCluster", 10, 1.0, 1.6 } },
		glow = rgb(120, 220, 255),
		sparkles = rgb(160, 220, 255),
		keepDecor = true,
		scatter = 90,
	},
	["Black Hole Trench"] = {
		anchors = { "RockSpire", "CrystalCluster" },
		corals = { "GlowStalk", "Anemone", "CrystalCluster" },
		low = { "GlowStalk", "GlowMushroom" },
		landmarks = { { "CrystalCluster", 14, 1.2, 2.0 } },
		glow = rgb(190, 90, 255),
		sparkles = rgb(220, 160, 255),
		keepDecor = true,
		scatter = 80,
	},
	["Candy Lagoon"] = {
		anchors = { "Lollipop", "CoralSpire", "BranchCoral" },
		corals = { "Lollipop", "KelpTall", "BrainCoral", "BranchCoral", "FanCoral", "Anemone", "TubeCoral" },
		low = { "Starfish", "BrainCoral", "Clam", "SeaGrass" },
		landmarks = { { "Lollipop", 24, 0.9, 1.8 }, { "KelpTall", 30, 0.7, 1.2 } },
		shafts = ColorSequence.new(rgb(255, 220, 240), rgb(220, 250, 255)),
		keepDecor = true,
		scatter = 90,
	},
	["Glitch Fields"] = {
		anchors = { "GlitchCubes", "CrystalCluster", "BasaltColumns" },
		corals = { "GlitchCubes", "CrystalCluster", "BasaltColumns", "TubeCoral", "GlowStalk" },
		low = { "GlowMushroom", "GlowStalk", "BrainCoral" },
		landmarks = { { "GlitchCubes", 22, 0.9, 1.8 } },
		glow = rgb(60, 255, 120),
		keepDecor = true,
		scatter = 80,
	},
	["The Void"] = {
		anchors = { "RockSpire", "CrystalCluster", "GlitchCubes" },
		corals = { "GlowStalk", "CrystalCluster", "Anemone", "GlitchCubes" },
		low = { "GlowStalk", "GlowMushroom" },
		glow = rgb(230, 230, 255),
		sparkles = rgb(240, 240, 255),
		keepDecor = true,
		scatter = 70,
	},
	-- The Lost Dimension: thinner reefs, its own scenery kits do the talking (Map/LostSea)
	["Starship Graveyard"] = {
		anchors = { "CrystalCluster", "RockSpire", "RockCluster" },
		corals = { "GlowStalk", "TubeCoral", "Anemone", "BrainCoral", "GlowMushroom" },
		low = { "GlowMushroom", "GlowStalk", "BrainCoral", "SeaGrass" },
		landmarks = { { "GlowStalk", 26, 1.2, 2.2 }, { "GlowMushroom", 16, 1.4, 2.6 } },
		glow = rgb(140, 255, 60),
		shafts = ColorSequence.new(rgb(190, 255, 150), rgb(170, 120, 255)),
		scatter = 90,
	},
	["Fossil Lagoon"] = {
		anchors = { "RockSpire", "RockCluster", "KelpTall" },
		corals = { "KelpTall", "SeaGrass", "FanCoral", "TubeCoral", "BrainCoral", "SeaGrass" },
		low = { "SeaGrass", "SeaGrass", "Starfish", "Clam", "BrainCoral" },
		landmarks = { { "KelpTall", 26, 0.6, 1.0 }, { "CrystalCluster", 8, 0.9, 1.4 } },
		shafts = ColorSequence.new(rgb(255, 226, 150), rgb(170, 240, 170)),
		scatter = 90,
	},
	["Frostbite Bay"] = {
		anchors = { "RockCluster", "CrystalCluster", "RockSpire" },
		corals = { "CrystalCluster", "Anemone", "FanCoral", "BranchCoral" },
		low = { "Starfish", "Clam", "BrainCoral" },
		landmarks = { { "CrystalCluster", 12, 1.0, 1.7 } },
		shafts = ColorSequence.new(rgb(225, 245, 255), rgb(150, 215, 255)),
		scatter = 60,
	},
	["Sunken City"] = {
		anchors = { "CoralSpire", "RockCluster", "BranchCoral" },
		corals = { "FanCoral", "BranchCoral", "TubeCoral", "Anemone", "SeaGrass" },
		low = { "Clam", "Starfish", "SeaGrass", "Treasure", "BrainCoral" },
		landmarks = { { "Treasure", 6, 0.9, 1.2 } },
		shafts = ColorSequence.new(rgb(255, 232, 170), rgb(150, 230, 235)),
		scatter = 80,
	},
	["Ghost Harbor"] = {
		anchors = { "RockSpire", "RockCluster" },
		corals = { "BranchCoral", "FanCoral", "GlowStalk", "KelpTall" },
		low = { "Barrel", "Crate", "Cannon", "GlowMushroom", "GlowStalk" },
		landmarks = { { "Anchor", 5, 0.9, 1.3 }, { "Ribcage", 2, 0.8, 1.0 } },
		glow = rgb(70, 240, 150),
		shafts = ColorSequence.new(rgb(120, 220, 170), rgb(60, 150, 120)),
		scatter = 80,
	},
	["Thunder Reef"] = {
		anchors = { "BasaltColumns", "CrystalCluster", "RockSpire" },
		corals = { "CrystalCluster", "BasaltColumns", "TubeCoral", "GlowStalk", "BranchCoral" },
		low = { "GlowStalk", "BrainCoral", "GlowMushroom" },
		landmarks = { { "CrystalCluster", 14, 1.0, 1.8 }, { "BasaltColumns", 12, 0.9, 1.6 } },
		glow = rgb(255, 220, 60),
		scatter = 70,
	},
	["Dragon's Deep"] = {
		anchors = { "RockSpire", "VentChimney", "BasaltColumns", "CrystalCluster" },
		corals = { "BasaltColumns", "TubeCoral", "Anemone", "CrystalCluster" },
		low = { "LavaCrack", "LavaCrack", "Treasure", "Starfish" },
		landmarks = { { "VentChimney", 9, 0.9, 1.5 }, { "LavaCrack", 22, 0.8, 1.4 }, { "Treasure", 7, 0.9, 1.2 } },
		vents = rgb(255, 110, 40),
		glow = rgb(255, 120, 40),
		scatter = 80,
	},
	["Galaxy's Edge"] = {
		anchors = { "CrystalCluster", "RockSpire" },
		corals = { "CrystalCluster", "GlowStalk", "FanCoral", "Anemone" },
		low = { "Starfish", "Starfish", "GlowStalk", "GlowMushroom" },
		landmarks = { { "CrystalCluster", 16, 1.0, 2.0 }, { "GlowStalk", 18, 1.2, 2.0 } },
		glow = rgb(90, 220, 255),
		shafts = ColorSequence.new(rgb(130, 230, 255), rgb(255, 120, 230)),
		scatter = 70,
	},
}

local function pick(list: { string }, rng: Random): string
	return list[rng:NextInteger(1, #list)]
end

-- a PointLight in the model's first Neon part (dark zones), so glowing pieces light their surroundings
local function addGlow(m: Model, color: Color3, range: number)
	for _, p in m:GetChildren() do
		if p:IsA("BasePart") and p.Material == Enum.Material.Neon then
			local l = Instance.new("PointLight")
			l.Color = p.Color:Lerp(color, 0.3)
			l.Range = range
			l.Brightness = 1.6
			l.Parent = p
			return
		end
	end
end

local function buildZone(map: Folder, i: number)
	local b = Config.Biomes[i]
	local recipe = RECIPES[b.name]
	local area = (map:FindFirstChild("Biomes") :: Folder):FindFirstChild("Biome" .. i) :: Folder?
	if not recipe or not area or area:FindFirstChild("Reefs") then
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
	-- the old blocky corals and rocks give way to the reef (Cosmic Depths / Dream Rift keep their floating decor)
	local old = area:FindFirstChild("Decor")
	if old and not recipe.keepDecor then
		old:Destroy()
	end

	-- 2. reefs. Under water from a little past the shoreline / area start to the end of the area.
	local zones = { nests = nestZones(area), props = LostSea.taken[i] or {} }
	local zFrom = if first then w.safeZ - 22 else b.zStart - 6
	local zTo = b.zEnd + 6
	local count, lights = 0, 0
	local function put(name: string, x: number, z: number, scale: number, yaw: number?, palette: any?): Model?
		local info = ReefModels.Models[name]
		if not info then
			return nil
		end
		local radius = math.max(info.size[1], info.size[3]) * scale / 2
		if blocked(zones, x, z, info.tall, radius * 0.7) then
			return nil
		end
		local y = floorAt(i, z) - (if z > flatStart then 0.35 * scale else 0.05)
		local m = place(name, CFrame.new(x, y, z) * CFrame.Angles(0, if yaw then math.rad(yaw) else rng:NextNumber(0, 2 * math.pi), 0), scale, palette or pal(), f)
		if m then
			count += 1
			if recipe.glow and lights < 40 and rng:NextNumber() < 0.3 then
				lights += 1
				addGlow(m, recipe.glow, 16)
			end
			if recipe.vents and name == "VentChimney" then
				smoke(f, Vector3.new(x, y + info.size[2] * scale, z), recipe.vents)
			end
		end
		return m
	end
	local function patch(cx: number, cz: number, big: number, n: number)
		local anchor = pick(recipe.anchors, rng)
		local s = if anchor == "BranchCoral" then big * 1.4 else big
		if put(anchor, cx, cz, s) and rng:NextNumber() < 0.35 then
			bubbles(f, Vector3.new(cx, floorAt(i, cz) + 1, cz), rng:NextNumber(1.5, 3), rng:NextNumber(0.5, 0.9))
		end
		for _ = 1, n do
			local a, d = rng:NextNumber(0, 2 * math.pi), rng:NextNumber(3.5, 9) * big
			local name = pick(recipe.corals, rng)
			local sc = rng:NextNumber(0.75, 1.5) * (if name == "BrainCoral" then 1.3 else 1)
			put(name, cx + math.cos(a) * d, cz + math.sin(a) * d, sc)
		end
		for _ = 1, rng:NextInteger(1, 3) do
			local a, d = rng:NextNumber(0, 2 * math.pi), rng:NextNumber(2, 8) * big
			put(pick(recipe.low, rng), cx + math.cos(a) * d, cz + math.sin(a) * d, rng:NextNumber(0.8, 1.4))
		end
	end

	-- 2a. landmarks at set spots first (shipwrecks, whale bones), then thick reef walls along both edges
	local SHIFTS = { Vector2.zero, Vector2.new(35, 0), Vector2.new(-35, 0), Vector2.new(0, 30), Vector2.new(0, -30), Vector2.new(70, 0), Vector2.new(-70, 0) }
	for _, fx in recipe.fixed or {} do
		for _, s in SHIFTS do -- move off a nest's keep-out if the spot is taken
			if put(fx[1], fx[2] + s.X, math.clamp(fx[3] + s.Y, zTo + 10, flatStart - 10), fx[5], fx[4]) then
				break
			end
		end
	end
	for _, side in { -1, 1 } do
		local z = zFrom
		while z > zTo do
			patch(side * rng:NextNumber(HALF - 36, HALF - 12), z, rng:NextNumber(1.2, 2.1), rng:NextInteger(4, 7))
			if rng:NextNumber() < 0.6 then
				put(pick(recipe.corals, rng), side * rng:NextNumber(HALF - 62, HALF - 40), z + rng:NextNumber(-5, 5), rng:NextNumber(1, 1.8))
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
	-- 2c. signature landmarks anywhere they fit
	for _, lm in recipe.landmarks or {} do
		local placed, tries = 0, 0
		while placed < lm[2] and tries < lm[2] * 6 do
			tries += 1
			if put(lm[1], rng:NextNumber(-HALF + 15, HALF - 15), rng:NextNumber(zTo, zFrom - 4), rng:NextNumber(lm[3], lm[4])) then
				placed += 1
			end
		end
	end
	-- 2d. low life scattered over the floor and the slope (never anything tall on the run to the beach)
	for _ = 1, recipe.scatter or 110 do
		put(pick(recipe.low, rng), rng:NextNumber(-HALF + 10, HALF - 10), rng:NextNumber(zTo, zFrom), rng:NextNumber(0.6, 1.3))
	end
	-- 2e. cave roof: stalactites hang from the ceiling (they never reach head height)
	if recipe.ceiling and b.cave then
		local roof = b.floorY + Config.CAVE_HEIGHT
		for _, c in recipe.ceiling do
			for _ = 1, c[2] do
				local x, z = rng:NextNumber(-HALF + 10, HALF - 10), rng:NextNumber(zTo + 4, zFrom - 4)
				local m = place(c[1], CFrame.new(x, roof, z) * CFrame.Angles(math.pi, rng:NextNumber(0, 2 * math.pi), 0), rng:NextNumber(c[3], c[4]), pal(), f)
				if m then
					count += 1
				end
			end
		end
	end

	-- 3. bubbles from a few clams, light shafts from the surface (not in caves or the deep dark)
	local clams = 0
	for _, m in f:GetChildren() do
		if m:IsA("Model") and m.Name == "ReefClam" and clams < 10 and rng:NextNumber() < 0.5 then
			clams += 1
			bubbles(f, m:GetPivot().Position + Vector3.new(0, 1.5, 0), rng:NextNumber(0.6, 1.4), 0.45)
		end
	end
	if recipe.sparkles then
		for _ = 1, 12 do
			local x, z = rng:NextNumber(-HALF + 20, HALF - 20), rng:NextNumber(zTo + 10, zFrom - 6)
			sparkles(f, Vector3.new(x, floorAt(i, z) + 8, z), recipe.sparkles)
		end
	end
	if recipe.shafts and not b.cave then
		for _ = 1, 14 do
			local x, z = rng:NextNumber(-HALF + 30, HALF - 30), rng:NextNumber(zTo + 10, zFrom - 6)
			shaft(f, x, z, floorAt(i, z), rng, recipe.shafts)
		end
	end
	f:SetAttribute("Pieces", count)
	f.Parent = area
end

-- Worlds whose reefs are switched on (all of them).
local WORLDS_ON = { [1] = true, [2] = true, [3] = true, [4] = true }

-- Builds the reefs for every zone. Safe to call again (skips zones already built).
function Reefs.ensure(map: Folder)
	if not kit() then
		return
	end
	for i, b in Config.Biomes do
		if not WORLDS_ON[b.world] then
			continue
		end
		local ok, err = pcall(buildZone, map, i)
		if not ok then
			warn("[Reefs] " .. b.name .. ": " .. tostring(err))
		end
	end
end

return Reefs
