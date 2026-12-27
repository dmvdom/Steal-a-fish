-- World dressing: everything that makes the home beach and the sea floors worth exploring.
--   Beach: curved boardwalk, lantern strings, tiki torches, bunting gates, beach bar + dance floor,
--          koi garden, hammock groves, surf cove, fishing pier, campfire cove, dunes behind it all.
--   Sea:   two to six big set pieces per area (ruins, castles, wrecks, vents, crystal and mushroom
--          groves...), sand ripples, seaweed, and rock silhouettes past the side walls.
--   Hero:  the giant lighthouse on its rock out at sea (client/DressingFx turns its beam at night).
-- Rules: nothing here collides, answers raycasts or touches, except the few low decks you stand on
-- (`solid`), so boats, claws, dropped eggs and docking never notice it. Set pieces keep clear of
-- every nest, its guardian and the lane from the nest towards the beach (same rule as Map/Reefs).
-- Kits come from ServerStorage / ReplicatedStorage; a missing template is simply left out.
-- Moving things carry a CollectionService tag and are animated by client/DressingFx.
-- Lights carry "NightLight" + attribute Night (their brightness at night), bulbs carry "NightGlow".
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local ReefModels = require(ReplicatedStorage.Shared.ReefModels)
local Util = require(script.Parent.Util)
local FishermanStall = require(script.Parent.FishermanStall)
local Models = require(script.Parent.Models)
local ShopHut = require(script.Parent.ShopHut)

local Dressing = {}
Dressing.spots = {} :: { { name: string, pos: Vector3 } } -- where every set piece ended up (for playtests)

local rgb = Color3.fromRGB
local M = Enum.Material
local HALF = Config.MAP_HALF_WIDTH
local WHITE, BLACK = Color3.new(1, 1, 1), Color3.new(0, 0, 0)

local WOOD, WOOD_D, WOOD_L = rgb(186, 134, 86), rgb(116, 78, 50), rgb(214, 166, 112)
local SAND, SAND_L, SAND_W = rgb(245, 225, 175), rgb(253, 238, 200), rgb(219, 188, 136)
local CORAL, TEAL, GOLD, CREAM = rgb(255, 116, 104), rgb(56, 190, 184), rgb(255, 204, 84), rgb(255, 246, 226)
local WARM = rgb(255, 190, 110)
local ACCENTS = { rgb(60, 150, 255), rgb(40, 200, 180), rgb(160, 90, 240), rgb(255, 150, 50), rgb(255, 100, 170), rgb(110, 210, 80) }
local PARTY = { rgb(255, 96, 110), rgb(255, 196, 64), rgb(70, 205, 190), rgb(90, 150, 255), rgb(190, 110, 255) }

local REEF, DECOR, LAND, PLAZA, BOAT = "ReefKit", "DecorTemplates", "LandmarksKit", "PlazaKit", "BoatKit"

local made, lit = 0, 0 -- parts and lights built (shown as attributes on the Dressing folder)
local ground = 0 -- how high props stand on the beach (set in ensure: the sand tiles ripple a little)

---------------------------------------------------------------------------
-- Builders
---------------------------------------------------------------------------
local function group(name: string, parent: Instance): Model
	local m = Instance.new("Model")
	m.Name = name
	m.Parent = parent
	return m
end

local function part(parent: Instance, name: string, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material?, props: { [string]: any }?): BasePart
	local p = Instance.new(if props and props.Class then props.Class else "Part") :: BasePart
	p.Name = name
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = mat or M.SmoothPlastic
	if props then
		for k, v in props do
			if k ~= "Class" then
				(p :: any)[k] = v
			end
		end
	end
	p.Parent = parent
	made += 1
	return p
end

-- something players may stand on
local SOLID = { CanCollide = true, CanQuery = true }

local function ellipsoid(parent: Instance, name: string, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material?): BasePart
	local p = part(parent, name, size, cf, color, mat)
	local mesh = Instance.new("SpecialMesh")
	mesh.MeshType = Enum.MeshType.Sphere
	mesh.Parent = p
	return p
end

-- upright cylinder standing on `cf`
local function post(parent: Instance, name: string, cf: CFrame, radius: number, height: number, color: Color3, mat: Enum.Material?, props: { [string]: any }?): BasePart
	local all = { Shape = Enum.PartType.Cylinder } :: { [string]: any }
	for k, v in props or {} do
		all[k] = v
	end
	return part(parent, name, Vector3.new(height, radius * 2, radius * 2), cf * CFrame.new(0, height / 2, 0) * CFrame.Angles(0, 0, math.pi / 2), color, mat, all)
end

type KitOpts = {
	s: number?, -- scale
	paint: { [string]: Color3 }?,
	neon: { string }?,
	drop: { string }?,
	shadow: boolean?,
}

local function template(kit: string, model: string): Model?
	local f = ServerStorage:FindFirstChild(kit) or ReplicatedStorage:FindFirstChild(kit)
	local t = f and f:FindFirstChild(model)
	return if t and t:IsA("Model") then t else nil
end

local function kit(parent: Instance, kitName: string, model: string, cf: CFrame, opts: KitOpts?): Model?
	local tpl = template(kitName, model)
	if not tpl then
		return nil
	end
	local o = opts or {} :: KitOpts
	local m = tpl:Clone()
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			if o.drop and table.find(o.drop, d.Name) then
				d:Destroy()
				continue
			end
			d.Anchored = true
			d.CanCollide, d.CanQuery, d.CanTouch = false, false, false
			d.CastShadow = o.shadow == true
			local c = o.paint and o.paint[d.Name]
			if c then
				d.Color = c
			end
			if o.neon and table.find(o.neon, d.Name) then
				d.Material = M.Neon
			end
			made += 1
		end
	end
	if o.s and o.s ~= 1 then
		m:ScaleTo(o.s)
	end
	m:PivotTo(cf)
	m.Parent = parent
	return m
end

-- a reef kit piece painted from an area's palette (part -> role -> colour)
local function reef(parent: Instance, name: string, cf: CFrame, s: number, palette: any, over: { [string]: Color3 }?, neon: { string }?): Model?
	local info = ReefModels.Models[name]
	if not info then
		return nil
	end
	local paint: { [string]: Color3 } = {}
	local glow = if neon then table.clone(neon) else {}
	for partName, role in info.parts do
		local c = palette and palette[role]
		if c then
			paint[partName] = rgb(c[1], c[2], c[3])
		end
		if palette and palette.neon and table.find(palette.neon, role) then
			table.insert(glow, partName)
		end
	end
	for k, c in over or {} do
		paint[k] = c
	end
	return kit(parent, REEF, info.model, cf, { s = s, paint = paint, neon = glow })
end

local function light(p: Instance, color: Color3, range: number, night: number, always: boolean?)
	local l = Instance.new("PointLight")
	l.Color = color
	l.Range = range
	l.Shadows = false
	l.Brightness = if always then night else night * 0.5
	if not always then
		l:SetAttribute("Night", night)
		CollectionService:AddTag(l, "NightLight")
	end
	l.Parent = p
	lit += 1
	return l
end

-- a neon part that is a little dull by day and shines at night. GlowColor says DressingFx may tint it.
local function glow(p: BasePart)
	p:SetAttribute("GlowColor", p.Color)
	CollectionService:AddTag(p, "NightGlow")
end

-- an invisible anchor for lights and particles
local function marker(parent: Instance, name: string, pos: Vector3, size: Vector3?): BasePart
	return part(parent, name, size or Vector3.new(0.5, 0.5, 0.5), CFrame.new(pos), WHITE, nil, { Transparency = 1 })
end

local function firstNamed(m: Instance?, names: { string }): BasePart?
	if m then
		for _, n in names do
			local p = m:FindFirstChild(n, true)
			if p and p:IsA("BasePart") then
				return p
			end
		end
	end
	return nil
end

-- A sagging rope (one Beam) from a to b. Returns a function giving the point at t (0..1).
local function rope(parent: Instance, a: Vector3, b: Vector3, sag: number, color: Color3, width: number?): (number) -> Vector3
	local holder = marker(parent, "Rope", a)
	local drop = Vector3.new(0, sag, 0)
	local c0, c1 = a:Lerp(b, 1 / 3) - drop, a:Lerp(b, 2 / 3) - drop
	-- a Beam bends along its attachments' X axes: aim them at the curve's control points
	local function aim(at: Vector3, dir: Vector3): Attachment
		local att = Instance.new("Attachment")
		att.Parent = holder
		att.WorldCFrame = CFrame.lookAt(at, at + dir) * CFrame.Angles(0, math.pi / 2, 0)
		return att
	end
	local beam = Instance.new("Beam")
	beam.Attachment0 = aim(a, c0 - a)
	beam.Attachment1 = aim(b, b - c1)
	beam.CurveSize0 = (c0 - a).Magnitude
	beam.CurveSize1 = (b - c1).Magnitude
	beam.Segments = 10
	beam.FaceCamera = true
	beam.Width0, beam.Width1 = width or 0.16, width or 0.16
	beam.Color = ColorSequence.new(color)
	beam.Transparency = NumberSequence.new(0)
	beam.LightInfluence = 1
	beam.Parent = holder
	return function(t: number): Vector3
		return a:Lerp(b, t) - Vector3.new(0, 3 * sag * t * (1 - t), 0)
	end
end

local function bulbs(parent: Instance, a: Vector3, b: Vector3, sag: number, n: number)
	local at = rope(parent, a, b, sag, rgb(60, 48, 56), 0.12)
	for k = 1, n do
		local p = part(parent, "Bulb", Vector3.new(0.6, 0.6, 0.6), CFrame.new(at(k / (n + 1)) - Vector3.new(0, 0.35, 0)), PARTY[(k - 1) % #PARTY + 1]:Lerp(WARM, 0.45), M.Neon, { Shape = Enum.PartType.Ball })
		glow(p)
		CollectionService:AddTag(p, "DressBulb")
	end
end

-- cloth that flutters: hinge = "side" (a flag on a pole at its -X edge) or "top" (a pennant)
local function flag(p: BasePart, hinge: string)
	p:SetAttribute("Hinge", hinge)
	p:SetAttribute("Home", p.CFrame) -- where it hangs at rest, whatever the client did to it since
	CollectionService:AddTag(p, "DressFlag")
end

-- models that rock or bob arrive in one piece, so the client can move them whole
local function mover(m: Model?, tag: string, amp: number?)
	if m then
		m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
		m:SetAttribute("Amp", amp or 1)
		m:SetAttribute("Home", m:GetPivot())
		CollectionService:AddTag(m, tag)
	end
end

local function bubbles(parent: Instance, pos: Vector3, rate: number, size: number)
	local a = marker(parent, "BubbleVent", pos)
	local e = Instance.new("ParticleEmitter")
	e.Name = "Bubbles"
	e.Texture = "rbxassetid://83956471591060"
	e.Color = ColorSequence.new(rgb(235, 255, 250))
	e.LightEmission = 0.35
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, size * 0.5), NumberSequenceKeypoint.new(1, size) })
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(0.85, 0.3), NumberSequenceKeypoint.new(1, 1) })
	e.Lifetime = NumberRange.new(2.5, 4)
	e.Speed = NumberRange.new(3, 4.5)
	e.SpreadAngle = Vector2.new(9, 9)
	e.Rate = rate
	e.EmissionDirection = Enum.NormalId.Top
	CollectionService:AddTag(e, "DressEmitter")
	e.Parent = a
end

local function yaw(deg: number): CFrame
	return CFrame.Angles(0, math.rad(deg), 0)
end

-- a spot on the beach: (x, z), front (-Z) facing the sea unless turned
local function beachAt(x: number, z: number, deg: number?): CFrame
	return CFrame.new(x, ground, z) * yaw(deg or 0)
end

local function note(name: string, pos: Vector3)
	table.insert(Dressing.spots, { name = name, pos = pos })
end

---------------------------------------------------------------------------
-- Beach: ground
---------------------------------------------------------------------------
local LANES = Config.PLOT_XS -- the walks from the six bases to the sea

local function sands(f: Instance)
	local rng = Random.new(501)
	local m = group("Sands", f)
	local base = Models.groundLift() -- top of the rippled sand tiles
	-- wet sand along the shore with a wavy edge (all of it stays below the SAFE ZONE lettering)
	part(m, "WetBand", Vector3.new(2 * HALF + 18, 0.1, 7), CFrame.new(0, base - 0.01, 12.8), SAND_W, M.Sand)
	for x = -HALF + 6, HALF - 6, 25 do
		ellipsoid(m, "WetLobe", Vector3.new(rng:NextNumber(26, 40), 0.3, rng:NextNumber(6, 13)), CFrame.new(x + rng:NextNumber(-5, 5), base - 0.09, 16.2), SAND_W, M.Sand)
	end
	for x = -HALF + 20, HALF - 20, 44 do
		ellipsoid(m, "DampLobe", Vector3.new(rng:NextNumber(40, 60), 0.3, rng:NextNumber(10, 17)), CFrame.new(x + rng:NextNumber(-8, 8), base - 0.12, 20.5), SAND:Lerp(SAND_W, 0.45), M.Sand)
	end
	-- wind-blown patches, so the sand is never one flat colour
	for k = 1, 24 do
		local back = k > 17
		local x = rng:NextNumber(-HALF + 20, HALF - 20)
		local z = if back then rng:NextNumber(228, 258) else rng:NextNumber(40, 92)
		local c = if k % 3 == 0 then rgb(238, 206, 158) else SAND_L
		ellipsoid(m, "SandPatch", Vector3.new(rng:NextNumber(26, 54), 0.6, rng:NextNumber(12, 26)), CFrame.new(x, base - 0.17, z) * yaw(rng:NextNumber(-25, 25)), c, M.Sand)
	end
	-- low dunes with beach grass, off every walk
	for _, d in { { 340, 80, 26, 3, 40 }, { 338, 30, 22, 2.4, 26 }, { 118, 72, 34, 2.2, 24 }, { 228, 96, 20, 2.2, 12 }, { -340, 86, 24, 3, 34 }, { -343, 26, 20, 2.6, 28 }, { -118, 74, 34, 2.2, 24 }, { -230, 96, 18, 2.2, 12 }, { 300, 97, 40, 2.2, 12 }, { -290, 96, 34, 2.4, 14 } } do
		ellipsoid(m, "Dune", Vector3.new(d[3], d[4], d[5]), CFrame.new(d[1], base - 0.25, d[2]), SAND_L, M.Sand)
		do
			local x, z = d[1] + rng:NextNumber(-0.3, 0.3) * d[3], d[2] + rng:NextNumber(-0.3, 0.3) * d[5]
			reef(m, "SeaGrass", CFrame.new(math.clamp(x, -345, 345), base + 0.2, math.min(z, 102)) * yaw(rng:NextNumber(0, 360)), rng:NextNumber(0.9, 1.4), nil, { Blades = rgb(160, 178, 92) })
		end
	end
	return m
end

-- big dunes and palms past the invisible walls: the beach ends in a skyline instead of empty air
local function skyline(f: Instance)
	local rng = Random.new(502)
	local m = group("DuneSkyline", f)
	local PALMS = { "PalmTall", "PalmLean", "PalmTwin" }
	for x = -340, 340, 68 do
		local h = rng:NextNumber(24, 36)
		ellipsoid(m, "BackDune", Vector3.new(116, h, 46), CFrame.new(x, -2, 295), SAND, M.Sand)
		ellipsoid(m, "FarDune", Vector3.new(130, h + 24, 60), CFrame.new(x + 30, -4, 330), rgb(232, 190, 160), M.Sand)
		local palm = PALMS[rng:NextInteger(1, #PALMS)]
		kit(m, "BlenderModels", palm, CFrame.new(x + rng:NextNumber(-20, 20), h / 2 - 5, rng:NextNumber(288, 300)) * yaw(rng:NextNumber(0, 360)), { s = rng:NextNumber(1.5, 2.1), drop = { "Mound", "Coconuts" } })
	end
	for _, side in { -1, 1 } do
		for z = 20, 260, 60 do
			ellipsoid(m, "SideDune", Vector3.new(46, rng:NextNumber(20, 32), 96), CFrame.new(side * 377, -2, z), SAND:Lerp(rgb(232, 190, 160), 0.35), M.Sand)
		end
	end
	return m
end

---------------------------------------------------------------------------
-- Beach: boardwalk
---------------------------------------------------------------------------
-- The right-hand half of the curved promenade, from the main boardwalk to the lookout. The left
-- half is its mirror image, cut short at the campfire. Threads between the tide pools (z < 31),
-- the lantern strings (z = 42) and the portals (z = 47). The Daily Spin wheel stands on its route:
-- the eastern half leads up to the wheel's round stand and goes on behind it.
local WAY = { { 11, 30 }, { 35, 32 }, { 62, 36.2 }, { 90, 36.2 }, { 112, 40 }, { 135, 50 }, { 160, 57 }, { 185, 55.5 }, { 212, 51.5 }, { 235, 47 }, { 250, 46 }, { 275, 49 }, { 298, 57 }, { 318, 64 } }

local STEP = 15 -- studs per plank section
local function curve(): { Vector3 }
	local fine = {}
	local function at(i: number): Vector3
		local w = WAY[math.clamp(i, 1, #WAY)]
		return Vector3.new(w[1], 0, w[2])
	end
	for i = 1, #WAY - 1 do
		local p0, p1, p2, p3 = at(i - 1), at(i), at(i + 1), at(i + 2)
		for k = 0, 15 do
			local t = k / 16
			table.insert(fine, 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
		end
	end
	table.insert(fine, at(#WAY))
	-- even steps along it
	local out, left = { fine[1] }, STEP
	for i = 2, #fine do
		local a, b = fine[i - 1], fine[i]
		local len = (b - a).Magnitude
		while len >= left do
			a = a:Lerp(b, left / len)
			table.insert(out, a)
			len = (b - a).Magnitude
			left = STEP
		end
		left -= len
	end
	table.insert(out, fine[#fine])
	return out
end

local PATH = curve()

-- z of the promenade's middle at x, and its direction there
local function pathAt(x: number): (number, Vector3)
	local ax = math.abs(x)
	for i = 2, #PATH do
		local a, b = PATH[i - 1], PATH[i]
		if ax <= b.X then
			local z = a.Z + (b.Z - a.Z) * math.clamp((ax - a.X) / math.max(b.X - a.X, 0.01), 0, 1)
			local dir = (b - a).Unit
			return z, Vector3.new(if x < 0 then -dir.X else dir.X, 0, dir.Z)
		end
	end
	return PATH[#PATH].Z, Vector3.xAxis
end

local function plank(m: Instance, cf: CFrame, width: number, len: number, top: number)
	part(m, "Deck", Vector3.new(width, 0.5, len), cf * CFrame.new(0, top - 0.25, 0), WOOD, M.WoodPlanks, SOLID)
	part(m, "DeckEdge", Vector3.new(width + 1, 0.5, len), cf * CFrame.new(0, top - 0.45, 0), WOOD_D, M.WoodPlanks)
end

-- where the Daily Spin wheel stands (Map/SpinWheelProp), if it's built
local function wheelSpot(f: Instance): Vector3?
	local map = f.Parent and f.Parent.Parent
	local wheel = map and map:FindFirstChild("DailySpinWheel")
	return if wheel and wheel:IsA("Model") then wheel:GetBoundingBox().Position else nil
end
local STAND = 9 -- radius of the wheel's stand, a little under its rim

local function boardwalk(f: Instance)
	local wheel = wheelSpot(f)
	for _, side in { 1, -1 } do
		local m = group(if side > 0 then "BoardwalkEast" else "BoardwalkWest", f)
		for i = 2, #PATH do
			local a, b = PATH[i - 1], PATH[i]
			if side < 0 and b.X > 306 then
				break -- the campfire is here
			end
			if side > 0 and wheel then
				local x0, x1 = wheel.X - STAND, wheel.X + STAND
				if a.X >= x0 and b.X <= x1 then
					continue
				elseif a.X < x0 and b.X > x0 then
					b = Vector3.new(x0, 0, (pathAt(x0)))
				elseif a.X < x1 and b.X > x1 then
					a = Vector3.new(x1, 0, (pathAt(x1)))
				end
			end
			a, b = Vector3.new(a.X * side, 0, a.Z), Vector3.new(b.X * side, 0, b.Z)
			-- neighbours overlap a little at slightly different heights, so faces never share a plane
			plank(m, CFrame.lookAt((a + b) / 2, b), 8, (b - a).Magnitude + 0.9, if i % 2 == 0 then 0.9 else 0.93)
		end
	end
	-- straight planks: each base's walk, from the base promenade down to the curve and on to the sea
	local m = group("BaseWalks", f)
	for _, x in LANES do
		local z = pathAt(x)
		plank(m, CFrame.new(x, 0, (z + 105.5) / 2), 7, 105.5 - z, 0.86)
		if z > 40 then
			plank(m, CFrame.new(x, 0, (z + 25.5) / 2), 7, z - 25.5, 0.86)
		end
	end
end

local function torch(m: Instance, x: number, z: number, lamp: boolean?)
	local t = kit(m, DECOR, "DecorTikiTorch", beachAt(x, z), { s = 1.3, paint = { Accent = CORAL } })
	local flame = firstNamed(t, { "Flame" })
	if flame then
		flame.Material = M.Neon
		glow(flame)
		if lamp then
			light(flame, WARM, 22, 1.6)
		end
	end
end

-- per-walk dressing: torches where it meets the promenade, a bunting gate at the base end and a
-- pair of tall flags in the base's colour at the sea end
local function walks(f: Instance)
	local wheel = wheelSpot(f)
	for i, x in LANES do
		local m = group("Walk" .. i, f)
		local color = ACCENTS[i]
		local z = pathAt(x)
		for _, sx in { -1, 1 } do
			local at = Vector3.new(x + sx * 6.5, 0, z + 6.8)
			if not wheel or ((at - wheel) * Vector3.new(1, 0, 1)).Magnitude > 13 then
				torch(m, at.X, at.Z, sx > 0)
			end
		end
		local tops = {}
		for _, sx in { -1, 1 } do
			post(m, "GatePole", CFrame.new(x + sx * 9, 0, 98), 0.4, 12.5, WOOD_L, M.Wood)
			ellipsoid(m, "GateKnob", Vector3.new(1.3, 1.3, 1.3), CFrame.new(x + sx * 9, 12.8, 98), color)
			table.insert(tops, Vector3.new(x + sx * 9, 12.2, 98))
			post(m, "FlagPole", CFrame.new(x + sx * 7.5, 0, 14), 0.2, 13, CREAM, M.Metal)
			-- the cloth points away from the walk, so nobody sails through it
			flag(part(m, "SeaFlag", Vector3.new(2.6, 7, 0.12), CFrame.new(x + sx * 8.95, 9.2, 14) * yaw(if sx < 0 then 180 else 0), if sx < 0 then color else color:Lerp(WHITE, 0.55), M.Fabric), "side")
		end
		local at = rope(m, tops[1], tops[2], 2.6, CREAM)
		for k = 1, 6 do
			local p = at(k / 7)
			flag(part(m, "Pennant", Vector3.new(1.3, 1.3, 0.1), CFrame.new(p - Vector3.new(0, 0.75, 0)) * CFrame.Angles(0, 0, math.pi / 4), if k % 2 == 0 then color else PARTY[(k + i) % #PARTY + 1], M.Fabric), "top")
		end
	end
end

local function lanterns(f: Instance)
	local m = group("PromenadeLanterns", f)
	for _, x in { 176, 226, 278, -176, -226, -278 } do
		local z, dir = pathAt(x)
		local cf = CFrame.lookAt(Vector3.new(x, ground, z + 6.6), Vector3.new(x, ground, z + 6.6) + dir) * yaw(90)
		local s = kit(m, LAND, "LandmarkLanternString", cf)
		for _, n in { "GlowOrange", "GlowPink", "GlowCream" } do
			local g = firstNamed(s, { n })
			if g then
				glow(g)
				if n == "GlowOrange" then
					light(g, WARM, 24, 1.5)
				end
			end
		end
	end
end

---------------------------------------------------------------------------
-- Beach: places to visit
---------------------------------------------------------------------------
local function sign(m: Instance, cf: CFrame, size: Vector3, text: string, bg: Color3, fg: Color3)
	local board = part(m, "Sign", size, cf, bg)
	local t = Util.surfaceText(board, Enum.NormalId.Front, text, fg, 30)
	t.Font = Enum.Font.DenkOne
	t.TextStrokeTransparency = 0.6
	return board
end

local function hammock(m: Model, cf: CFrame, color: Color3)
	for _, sx in { -1, 1 } do
		post(m, "HammockPost", cf * CFrame.new(sx * 6.4, 0, 0) * CFrame.Angles(0, 0, math.rad(-6 * sx)), 0.35, 6.4, WOOD_D, M.Wood)
	end
	local net = group("Hammock", m)
	local line = cf * CFrame.new(0, 5.6, 0)
	net.WorldPivot = line -- swings about the line between the posts
	part(net, "Cloth", Vector3.new(4.6, 0.25, 3), line * CFrame.new(0, -2.9, 0), color, M.Fabric)
	for _, sx in { -1, 1 } do
		part(net, "ClothEnd", Vector3.new(3, 0.25, 2.8), line * CFrame.new(sx * 3.5, -2.2, 0) * CFrame.Angles(0, 0, math.rad(30 * sx)), color:Lerp(WHITE, 0.45), M.Fabric)
		part(net, "Cord", Vector3.new(2.1, 0.16, 0.16), line * CFrame.new(sx * 5.5, -0.75, 0) * CFrame.Angles(0, 0, math.rad(42 * sx)), CREAM, M.Fabric)
	end
	ellipsoid(net, "Pillow", Vector3.new(1.6, 0.8, 2.2), line * CFrame.new(-2.9, -2.1, 0) * CFrame.Angles(0, 0, math.rad(-24)), GOLD, M.Fabric)
	mover(net, "DressSway", 1)
end

local function groves(f: Instance)
	for _, side in { 1, -1 } do
		local m = group(if side > 0 then "HammockGroveEast" else "HammockGroveWest", f)
		hammock(m, beachAt(side * 119, 65, side * -8), if side > 0 then CORAL else TEAL)
		hammock(m, beachAt(side * 122, 79, side * 14), if side > 0 then TEAL else GOLD)
		kit(m, DECOR, "DecorSurfboardRack", beachAt(side * 104, 88, side * -20), { s = 1.5 })
		kit(m, DECOR, "DecorBarrelStack", beachAt(side * 123, 91, 30), { s = 1.6 })
		for _, p in { { 112, 71 }, { 127, 72 }, { 131, 63 } } do
			reef(m, "SeaGrass", beachAt(side * p[1], p[2], p[1] * 7), 1.2, nil, { Blades = rgb(96, 170, 96) })
			ellipsoid(m, "Bush", Vector3.new(4.4, 3, 4), beachAt(side * (p[1] + 2.6), p[2] + 1.6), rgb(74, 158, 88), M.Grass)
		end
		note("Hammock grove", Vector3.new(side * 119, 3, 72))
	end
end

local function koiGarden(f: Instance)
	local m = group("KoiGarden", f)
	kit(m, DECOR, "DecorKoiPond", beachAt(71, 80, 20), { s = 2.1, paint = { Accent = TEAL } })
	for _, p in { { 63.5, 72, 200 }, { 79, 88, 20 } } do
		local lamp = kit(m, DECOR, "DecorPearlLamp", beachAt(p[1], p[2], p[3]), { s = 1.6, paint = { Accent = GOLD } })
		local pearl = firstNamed(lamp, { "Pearl" })
		if pearl then
			pearl.Material = M.Neon
			glow(pearl)
			light(pearl, rgb(255, 236, 214), 18, 1.3)
		end
	end
	kit(m, DECOR, "DecorGlowShellBench", beachAt(71, 91.5, 0), { s = 1.5, paint = { Accent = CORAL } })
	kit(m, DECOR, "DecorSunsetGate", beachAt(71, 65, 0), { s = 1.7, paint = { Accent = CORAL } })
	note("Koi garden", Vector3.new(71, 3, 66))
end

local function sandcastle(f: Instance)
	local m = group("GiantSandcastle", f)
	local paint = { Sand = rgb(246, 214, 150), SandDark = rgb(222, 180, 116), Accent = CORAL }
	kit(m, DECOR, "DecorSandcastleKeep", beachAt(131, 27), { s = 3.2, paint = paint, shadow = true })
	kit(m, DECOR, "DecorSandcastleKeep", beachAt(122.5, 32, 40), { s = 1.4, paint = paint })
	kit(m, DECOR, "DecorSandcastleKeep", beachAt(138, 34, -30), { s = 1.2, paint = paint })
	for k, p in { { 127, 23 }, { 135, 23 } } do
		post(m, "CastlePole", CFrame.new(p[1], 9, p[2]), 0.14, 8, CREAM)
		flag(part(m, "CastleFlag", Vector3.new(3.4, 2, 0.1), CFrame.new(p[1] + 1.8, 15.8, p[2]), PARTY[k * 2], M.Fabric), "side")
	end
	post(m, "Bucket", beachAt(124, 23.5), 1.1, 2, TEAL)
	post(m, "Spade", beachAt(126.4, 34) * CFrame.Angles(0, 0, 0.35), 0.2, 3.6, GOLD)
	note("Giant sandcastle", Vector3.new(131, 3, 40))
end

local function hut(m: Model, model: string, cf: CFrame, s: number, paint: { [string]: Color3 }, title: string, bg: Color3, talk: { string })
	local h = kit(m, PLAZA, model, cf, { s = s, paint = paint, shadow = true })
	if h then
		ShopHut.roomy(h, 1.15, 2.4) -- room for the keeper behind the counter (Shopkeepers.server)
		for _, name in { "Counter", "Walls", "Floor" } do
			local p = firstNamed(h, { name })
			if p then
				p.CanCollide = true
			end
		end
		local at, board = ShopHut.signSpot(h)
		if at then
			sign(m, at, board, title, bg, CREAM)
		end
	end
	FishermanStall.prompt(m, cf * CFrame.new(0, 4.2, -7), talk[1], talk[2], talk[3])
end

local function cabana(m: Model, cf: CFrame, color: Color3)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			post(m, "CabanaPost", cf * CFrame.new(sx * 4.6, 0, sz * 3.4), 0.3, 8, WOOD_L, M.Wood)
		end
		part(m, "Curtain", Vector3.new(0.2, 6.6, 1.8), cf * CFrame.new(sx * 4.6, 4.4, -2.4), CREAM, M.Fabric)
		-- two sloping halves of the canopy
		part(m, "Canopy", Vector3.new(5.7, 0.3, 8.4), cf * CFrame.new(sx * 2.7, 8.8, 0) * CFrame.Angles(0, 0, math.rad(-20 * sx)), if sx < 0 then color else CREAM, M.Fabric)
	end
	part(m, "DayBed", Vector3.new(7, 1.2, 4.6), cf * CFrame.new(0, 0.9, 0.8), WOOD, M.WoodPlanks)
	part(m, "Mattress", Vector3.new(6.6, 0.6, 4.2), cf * CFrame.new(0, 1.75, 0.8), CREAM, M.Fabric)
	for k = -1, 1 do
		ellipsoid(m, "Cushion", Vector3.new(1.9, 1.5, 0.9), cf * CFrame.new(k * 2, 2.6, 2.4), if k == 0 then GOLD else color, M.Fabric)
	end
end

local function beachBar(f: Instance)
	local m = group("SaltySeahorseBar", f)
	local cf = beachAt(205, 84)
	hut(m, "PlazaGemHut", cf, 1.3, { Thatch = rgb(226, 184, 104) }, "SALTY SEAHORSE", rgb(40, 120, 130), { "Smoothies", "Sandy", "Smoothies" })
	for k = -2, 1 do
		local at = cf * CFrame.new(k * 2.7 + 1.35, 0, -8.6)
		post(m, "StoolLeg", at, 0.25, 2.2, WOOD_D, M.Wood)
		post(m, "Stool", at * CFrame.new(0, 2.2, 0), 0.95, 0.45, PARTY[k + 3], M.Fabric)
	end
	-- a giant smoothie on the roof, seen from the whole beach
	local cup = cf * CFrame.new(0, 13.4, 0)
	post(m, "Smoothie", cup, 1.9, 4.6, rgb(255, 140, 120), M.Glass)
	post(m, "SmoothieTop", cup * CFrame.new(0, 4.6, 0), 2, 0.7, CREAM)
	post(m, "Straw", cup * CFrame.new(0.7, 3.4, 0) * CFrame.Angles(0, 0, -0.25), 0.22, 5, TEAL)
	ellipsoid(m, "Orange", Vector3.new(2.6, 2.6, 0.6), cup * CFrame.new(-1.9, 5, 0), rgb(255, 176, 60))
	light(marker(m, "BarLight", (cf * CFrame.new(0, 7, -7)).Position), WARM, 24, 1.8)
	-- umbrella tables
	for _, p in { { 194.5, 71, 0 }, { 216, 71, 40 } } do
		reef(m, "Barrel", beachAt(p[1], p[2], p[3]), 1.5, nil)
	end
	cabana(m, beachAt(231, 86), CORAL)
	note("Salty Seahorse bar", Vector3.new(205, 3, 70))
end

local function danceFloor(f: Instance)
	local m = group("DanceFloor", f)
	local cx, cz, top = 177, 84, 1
	part(m, "Stage", Vector3.new(17, 1, 17), CFrame.new(cx, top - 0.5, cz), rgb(66, 46, 82), M.WoodPlanks, SOLID)
	for ix = 0, 3 do
		for iz = 0, 3 do
			local t = part(m, "DanceTile", Vector3.new(3.7, 0.12, 3.7), CFrame.new(cx + (ix - 1.5) * 4, top + 0.05, cz + (iz - 1.5) * 4), PARTY[(ix + iz) % #PARTY + 1], M.Neon, { Transparency = 0.25 })
			t:SetAttribute("Phase", ((ix + iz * 2) % 5) / 5)
			CollectionService:AddTag(t, "DressTile")
		end
	end
	local corners = { Vector3.new(cx - 9, 9.5, cz - 9), Vector3.new(cx + 9, 9.5, cz - 9), Vector3.new(cx + 9, 9.5, cz + 9), Vector3.new(cx - 9, 9.5, cz + 9) }
	for k, c in corners do
		post(m, "LightPole", CFrame.new(c.X, 0, c.Z), 0.3, 9.8, WOOD_L, M.Wood)
		bulbs(m, c, corners[k % 4 + 1], 1.8, 5)
	end
	-- the DJ clam: a shell booth between two speakers
	kit(m, REEF, "ReefClam", CFrame.new(cx, top, cz + 11.5), { s = 2.6, paint = { Shell = rgb(255, 170, 190), Mantle = rgb(120, 80, 220), Pearl = CREAM }, neon = { "Pearl" } })
	for _, sx in { -1, 1 } do
		part(m, "Speaker", Vector3.new(3, 5.4, 2.6), CFrame.new(cx + sx * 6.6, 3, cz + 11.5), rgb(46, 38, 58))
		for _, h in { 1.7, 4.1 } do
			part(m, "SpeakerCone", Vector3.new(0.3, 2, 2), CFrame.new(cx + sx * 6.6, h, cz + 10.15) * yaw(90), rgb(255, 120, 160), nil, { Shape = Enum.PartType.Cylinder })
		end
	end
	light(marker(m, "DanceLight", Vector3.new(cx, 6, cz)), rgb(255, 130, 210), 26, 1.8)
	note("Dance floor", Vector3.new(cx, 4, cz))
end

local function umbrellas(f: Instance)
	local m = group("Umbrellas", f)
	for k, p in { { 170, 26 }, { 214, 32 }, { 263, 24 }, { 291, 39 }, { 331, 22 }, { -197, 31 }, { -235, 34 }, { -267, 30 }, { -326, 30 } } do
		local c = PARTY[(k - 1) % #PARTY + 1]
		kit(m, DECOR, "DecorUmbrellaChair", beachAt(p[1], p[2], (k * 37) % 50 - 25), { s = 1.15, paint = { Accent = c } })
		part(m, "Towel", Vector3.new(3, 0.12, 6), CFrame.new(p[1] - 3.8, Models.groundLift() + 0.12, p[2] - 1) * yaw((k * 53) % 40 - 20), c:Lerp(WHITE, 0.25), M.Fabric)
	end
	for k, p in { { 188, 28 }, { 296, 72 }, { -238, 24 } } do
		ellipsoid(m, "BeachBall", Vector3.new(2.6, 2.6, 2.6), CFrame.new(p[1], 1.6, p[2]) * CFrame.Angles(k, k, 0), PARTY[k])
		ellipsoid(m, "BeachBallBand", Vector3.new(2.64, 1, 2.64), CFrame.new(p[1], 1.6, p[2]) * CFrame.Angles(k, k, 0), WHITE)
	end
end

local function rowboat(m: Instance, cf: CFrame, hull: Color3, bob: boolean?)
	local b = kit(m, BOAT, "Dinghy", cf, { s = 1.15, paint = { Hull = hull, Trim = CREAM, Accent = GOLD }, drop = { "Motor", "MotorMetal", "EyeWhite", "Pupil", "Metal" } })
	if bob then
		mover(b, "DressBob", 0.4)
	end
end

local function surfCove(f: Instance)
	local m = group("LifeguardTower", f)
	local cf = CFrame.new(276, 0, 29)
	local top = 9
	-- the platform and its ramp are the only solid parts
	part(m, "TowerDeck", Vector3.new(9, 0.6, 9), cf * CFrame.new(0, top - 0.3, 0), WOOD_L, M.WoodPlanks, SOLID)
	local run, rise = 11.5, top - 0.6
	part(m, "TowerRamp", Vector3.new(3.4, 0.5, math.sqrt(run * run + rise * rise) + 0.8), cf * CFrame.new(0, 0.5 + rise / 2, 4.3 + run / 2) * CFrame.Angles(math.atan2(rise, run), 0, 0), WOOD, M.WoodPlanks, SOLID)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			post(m, "TowerLeg", cf * CFrame.new(sx * 4.3, 0, sz * 4.1) * CFrame.Angles(math.rad(-4 * sz), 0, math.rad(4 * sx)), 0.45, top, CREAM, M.Wood)
			post(m, "RoofPost", cf * CFrame.new(sx * 3.9, top, sz * 3.9), 0.25, 6, CREAM, M.Wood)
		end
		part(m, "TowerRail", Vector3.new(0.3, 0.4, 8.4), cf * CFrame.new(sx * 4.2, top + 2.8, 0), CORAL, M.Wood)
		part(m, "TowerRoof", Vector3.new(5.8, 0.4, 10.6), cf * CFrame.new(sx * 2.6, top + 6.9, 0) * CFrame.Angles(0, 0, math.rad(-22 * sx)), if sx < 0 then CORAL else CREAM, M.WoodPlanks)
	end
	part(m, "TowerRail", Vector3.new(8.4, 0.4, 0.3), cf * CFrame.new(0, top + 2.8, -4.2), CORAL, M.Wood)
	sign(m, cf * CFrame.new(0, top + 1.3, -4.4), Vector3.new(8, 1.9, 0.3), "LIFEGUARD", CORAL, CREAM)
	kit(m, DECOR, "DecorRescuePost", beachAt(283.5, 27, 0), { s = 1.7 })
	post(m, "TowerFlagPole", cf * CFrame.new(0, top + 7.4, 0), 0.16, 7, CREAM)
	flag(part(m, "TowerFlag", Vector3.new(4, 2.4, 0.1), cf * CFrame.new(2.1, top + 13, 0), GOLD, M.Fabric), "side")
	note("Lifeguard tower", Vector3.new(276, 12, 46))

	local s = group("SurfCove", f)
	kit(s, DECOR, "DecorSurfboardRack", beachAt(315, 41), { s = 1.8 })
	kit(s, DECOR, "DecorSurfboardRack", beachAt(326, 41), { s = 1.8 })
	for k = 1, 4 do -- boards planted in the sand
		local at = beachAt(333 + k * 3, 32 + k * 2, -20) * CFrame.Angles(math.rad(6), 0, math.rad(k * 5 - 12))
		ellipsoid(s, "Surfboard", Vector3.new(2.8, 11, 0.5), at * CFrame.new(0, 4.8, 0), PARTY[k])
		ellipsoid(s, "BoardStripe", Vector3.new(0.8, 9.6, 0.56), at * CFrame.new(0, 4.8, 0), CREAM)
	end
	-- volleyball
	for _, sx in { -1, 1 } do
		post(s, "NetPole", CFrame.new(300 + sx * 10, 0, 85), 0.3, 8, CREAM)
	end
	part(s, "Net", Vector3.new(20, 3, 0.1), CFrame.new(300, 6.2, 85), WHITE, M.Fabric, { Transparency = 0.5 })
	part(s, "NetTape", Vector3.new(20, 0.35, 0.2), CFrame.new(300, 7.8, 85), CORAL, M.Fabric)
	ellipsoid(s, "Volleyball", Vector3.new(1.8, 1.8, 1.8), CFrame.new(306, 1.3, 79), CREAM)
	note("Surf cove", Vector3.new(322, 3, 50))

	-- the round lookout deck at the end of the promenade
	local d = group("SunsetLookout", f)
	local c = Vector3.new(328, 0, 68)
	post(d, "LookoutDeck", CFrame.new(c), 11, 1.05, WOOD_L, M.WoodPlanks, SOLID)
	post(d, "LookoutRim", CFrame.new(c), 11.6, 0.8, WOOD_D, M.WoodPlanks)
	kit(d, DECOR, "DecorGlowShellBench", CFrame.new(c + Vector3.new(4, 1.05, 6)) * yaw(-20), { s = 1.6, paint = { Accent = TEAL } })
	-- a brass telescope pointed at the lighthouse
	post(d, "ScopeLeg", CFrame.new(c + Vector3.new(4, 1.05, -7)), 0.35, 4, rgb(70, 62, 84), M.Metal)
	local aim = CFrame.lookAt(c + Vector3.new(4, 5.4, -7), Vector3.new(398, 60, -440))
	part(d, "Scope", Vector3.new(4.6, 1.1, 1.1), aim * yaw(90), GOLD, M.Metal, { Shape = Enum.PartType.Cylinder })
	part(d, "ScopeEnd", Vector3.new(1, 1.5, 1.5), aim * CFrame.new(0, 0, -2.4) * yaw(90), rgb(70, 62, 84), M.Metal, { Shape = Enum.PartType.Cylinder })
	torch(d, 319, 77, true)
	torch(d, 337, 59)
	note("Sunset lookout", c + Vector3.new(0, 4, 0))
	rowboat(d, beachAt(227, 17, 65), rgb(90, 170, 220))
end

local function fishingPier(f: Instance)
	local m = group("FishingPier", f)
	local x, top = -185, 1.7
	-- you only stand on the beach end: past z = 4 your boat appears anyway (BoatService.inSea)
	part(m, "PierStep", Vector3.new(7.4, 0.9, 3), CFrame.new(x, 0.45, 26.4), WOOD_L, M.WoodPlanks, SOLID)
	part(m, "PierDeck", Vector3.new(7.4, 0.6, 22), CFrame.new(x, top - 0.3, 14), WOOD, M.WoodPlanks, SOLID)
	part(m, "PierDeckSea", Vector3.new(7.4, 0.6, 49), CFrame.new(x, top - 0.3, -21.5), WOOD, M.WoodPlanks)
	part(m, "PierHead", Vector3.new(18, 0.6, 14), CFrame.new(x, top - 0.28, -51), WOOD_L, M.WoodPlanks)
	local last: { [number]: Vector3 } = {}
	for k = 0, 5 do
		local z = 22 - k * 13
		for _, sx in { -1, 1 } do
			post(m, "PierPost", CFrame.new(x + sx * 3.9, if z > 5 then 0 else -17, z), 0.5, if z > 5 then 5 else 22, WOOD_D, M.Wood)
			local tip = Vector3.new(x + sx * 3.9, 4.7, z)
			if last[sx] then
				rope(m, last[sx], tip, 1, CREAM, 0.22)
			end
			last[sx] = tip
		end
		if k % 2 == 1 then
			local l = kit(m, DECOR, "DecorTideLantern", CFrame.new(x + 2.9, top, z + 6), { s = 1.35, paint = { Accent = TEAL } })
			local g = firstNamed(l, { "Glow" })
			if g then
				glow(g)
				light(g, WARM, 24, 1.7)
			end
		end
	end
	for _, sx in { -1, 1 } do
		for _, z in { -45, -57 } do
			post(m, "PierPost", CFrame.new(x + sx * 8.4, -17, z), 0.55, 22, WOOD_D, M.Wood)
		end
		-- fishing rods over the edge
		part(m, "Rod", Vector3.new(0.16, 0.16, 9), CFrame.new(x + sx * 5, top + 3.4, -60) * CFrame.Angles(math.rad(35), math.rad(-12 * sx), 0), rgb(96, 60, 40), M.Wood)
		rope(m, Vector3.new(x + sx * 5.8, top + 6, -63.6), Vector3.new(x + sx * 6.4, 0.4, -67), 0.2, WHITE, 0.06)
	end
	kit(m, DECOR, "DecorGlowShellBench", CFrame.new(x + 4.5, top, -51) * yaw(90), { s = 1.4, paint = { Accent = CORAL } })
	kit(m, DECOR, "DecorBarrelStack", CFrame.new(x - 5.8, top, -55), { s = 1.5 })
	reef(m, "Crate", CFrame.new(x - 5.6, top, -47.5) * yaw(12), 1, nil)
	kit(m, DECOR, "DecorRescuePost", CFrame.new(x - 2.9, top, 4) * yaw(180), { s = 1.4 })
	rowboat(m, CFrame.new(x - 9, -0.3, -20) * yaw(8), CORAL, true)
	rowboat(m, CFrame.new(x + 9.4, -0.3, -33) * yaw(188), TEAL, true)
	note("Fishing pier", Vector3.new(x, 5, 24))

	-- Bait & Bubbles shack with its nets and catch
	local s = group("BaitShack", f)
	hut(s, "PlazaDecorHut", beachAt(-208, 84), 1.3, { Accent = TEAL }, "BAIT & BUBBLES", rgb(40, 84, 130), { "Sell Fish", "Captain Gulp", "SellFish" })
	for _, sx in { -1, 1 } do
		post(s, "RackPole", beachAt(-222 + sx * 4, 76), 0.28, 6.4, WOOD_D, M.Wood)
	end
	local line = rope(s, Vector3.new(-226, 6.4, 76), Vector3.new(-218, 6.4, 76), 0.6, CREAM)
	for k = 1, 4 do
		local fish = ellipsoid(s, "DryFish", Vector3.new(0.5, 2.6, 1.1), CFrame.new(line(k / 5) - Vector3.new(0, 1.5, 0)), PARTY[k]:Lerp(rgb(200, 190, 180), 0.35))
		fish.Name = "DryFish"
	end
	reef(s, "Crate", beachAt(-197.5, 78, 20), 1.3, nil)
	reef(s, "Crate", beachAt(-197.6, 78) * CFrame.new(0, 3.35, 0) * yaw(50), 0.9, nil)
	reef(s, "Anchor", beachAt(-219, 90, 200), 1.2, nil, { Metal = rgb(84, 92, 112) })
	light(marker(s, "ShackLight", Vector3.new(-208, 7, 76)), WARM, 22, 1.5)
	cabana(s, beachAt(-173, 86), TEAL)
	rowboat(s, beachAt(-168, 20, -50), GOLD)
	note("Bait & Bubbles shack", Vector3.new(-208, 3, 70))
end

local function treasureDig(f: Instance)
	local m = group("TreasureDig", f)
	local X = -119 -- (left of it stands the dragon gate, Map/LostSea)
	ellipsoid(m, "DugSand", Vector3.new(15, 2.2, 12), CFrame.new(X - 1, 0.2, 29), rgb(226, 190, 132), M.Sand)
	ellipsoid(m, "DugHole", Vector3.new(8, 1.2, 6), CFrame.new(X, 1, 28), rgb(150, 112, 76), M.Sand)
	local chest = kit(m, DECOR, "DecorTreasureChest", CFrame.new(X, 0.8, 28) * CFrame.Angles(0.12, 0.5, -0.1), { s = 1.6, paint = { Accent = CORAL } })
	local gold = firstNamed(chest, { "Gold" })
	if gold then
		light(gold, GOLD, 12, 1.2)
	end
	for _, a in { 45, -45 } do
		part(m, "XMark", Vector3.new(6, 0.14, 1.1), CFrame.new(X + 6, Models.groundLift() + 0.12 + a / 3000, 36) * yaw(a), rgb(230, 60, 60), M.Fabric)
	end
	post(m, "Shovel", beachAt(X - 6, 27) * CFrame.Angles(0.2, 0, 0.3), 0.18, 4.6, WOOD_D, M.Wood)
	part(m, "ShovelGrip", Vector3.new(1.4, 0.3, 0.3), beachAt(X - 6, 27) * CFrame.Angles(0.2, 0, 0.3) * CFrame.new(0, 4.6, 0), CORAL)
	kit(m, DECOR, "DecorPalmTree", beachAt(X - 4, 38), { s = 0.8, paint = { Accent = TEAL } })
	note("Treasure dig", Vector3.new(X + 6, 3, 38))
end

local function campfire(f: Instance)
	local m = group("CampfireCove", f)
	local c = Vector3.new(-319, ground, 68)
	ellipsoid(m, "FirePit", Vector3.new(11, 0.7, 11), CFrame.new(c), rgb(178, 142, 104), M.Sand)
	for k = 0, 8 do
		local a = k / 9 * 2 * math.pi
		ellipsoid(m, "FireStone", Vector3.new(1.8, 1.4, 1.5), CFrame.new(c + Vector3.new(math.cos(a) * 3.1, 0.4, math.sin(a) * 3.1)) * CFrame.Angles(0, a, 0), rgb(132, 122, 134), M.Slate)
	end
	for k = 0, 2 do
		part(m, "FireLog", Vector3.new(4.2, 0.8, 0.8), CFrame.new(c + Vector3.new(0, 0.8 + k * 0.25, 0)) * CFrame.Angles(0, k * 1.05, 0.12), rgb(92, 60, 42), M.Wood, { Shape = Enum.PartType.Cylinder })
	end
	local flame = part(m, "Fire", Vector3.new(1.6, 0.6, 1.6), CFrame.new(c + Vector3.new(0, 1.3, 0)), rgb(255, 140, 50), M.Neon, { Shape = Enum.PartType.Ball })
	local function emitter(name: string, texture: string, color: ColorSequence, size: NumberSequence, life: NumberRange, rate: number, speed: NumberRange, spread: number)
		local e = Instance.new("ParticleEmitter")
		e.Name = name
		e.Texture = texture
		e.Color = color
		e.Size = size
		e.Lifetime = life
		e.Rate = rate
		e.Speed = speed
		e.SpreadAngle = Vector2.new(spread, spread)
		e.LightEmission = 0.9
		e.LightInfluence = 0
		e.EmissionDirection = Enum.NormalId.Top
		e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) })
		e.Parent = flame
	end
	emitter("Flames", "rbxasset://textures/particles/fire_main.dds", ColorSequence.new(rgb(255, 210, 90), rgb(255, 80, 40)), NumberSequence.new({ NumberSequenceKeypoint.new(0, 2.6), NumberSequenceKeypoint.new(1, 0.6) }), NumberRange.new(0.5, 0.9), 26, NumberRange.new(4, 6), 10)
	emitter("Sparks", "rbxasset://textures/particles/sparkles_main.dds", ColorSequence.new(rgb(255, 190, 90)), NumberSequence.new(0.22), NumberRange.new(1.4, 2.4), 5, NumberRange.new(5, 9), 24)
	light(flame, rgb(255, 150, 70), 34, 3)
	-- solid tongues of flame, like the torches: the particles above fade out on low graphics
	for k, t in { { 0, 0, 1.5, 4.6 }, { 0.75, 0.3, 1.1, 3.2 }, { -0.7, 0.35, 1.05, 2.9 }, { 0.05, -0.8, 1, 2.5 } } do
		local at = c + Vector3.new(t[1], 1.2 + t[4] * 0.42, t[2])
		local tilt = CFrame.Angles(t[2] * -0.25, k * 0.8, t[1] * -0.25)
		ellipsoid(m, "Flame", Vector3.new(t[3] * 1.3, t[4], t[3] * 1.3), CFrame.new(at) * tilt, rgb(255, 122, 44), M.Neon)
		ellipsoid(m, "FlameCore", Vector3.new(t[3] * 0.85, t[4] * 0.68, t[3] * 1.36), CFrame.new(at - Vector3.new(0, t[4] * 0.12, 0)) * tilt, rgb(255, 214, 84), M.Neon)
	end
	CollectionService:AddTag(flame, "DressFire")
	-- log seats round the fire (open to the promenade side)
	for k = 0, 4 do
		local a = math.rad(60 + k * 60)
		local at = CFrame.lookAt(c + Vector3.new(math.cos(a) * 8, 0.75, math.sin(a) * 8), c + Vector3.new(0, 0.75, 0))
		part(m, "LogSeat", Vector3.new(5, 1.7, 1.7), at, rgb(136, 94, 62), M.Wood, { Shape = Enum.PartType.Cylinder })
		-- its top end sits above the log; get up with a jump like any other seat
		part(m, "Seat", Vector3.new(2.4, 0.4, 1.6), at * CFrame.new(0, 0.95, 0), WHITE, nil, { Class = "Seat", Transparency = 1, CanTouch = true })
	end
	for k, p in { { -336, 86, 150 }, { -337, 50, 40 } } do -- tents
		local at = beachAt(p[1], p[2], p[3])
		local color = if k == 1 then CORAL else TEAL
		for _, sx in { -1, 1 } do
			part(m, "TentSide", Vector3.new(0.25, 8.4, 9), at * CFrame.new(sx * 2.15, 3.55, 0) * CFrame.Angles(0, 0, math.rad(30 * sx)), if sx < 0 then color else color:Lerp(WHITE, 0.5), M.Fabric)
		end
		part(m, "TentMat", Vector3.new(7, 0.2, 9), at * CFrame.new(0, 0.35, 0), CREAM, M.Fabric)
	end
	torch(m, -306, 74)
	torch(m, -330, 62, true)
	reef(m, "Barrel", beachAt(-310, 82, 30), 1.4, nil)
	note("Campfire cove", c + Vector3.new(8, 4, -6))
end

-- lanterns on the old middle pier (built by HubDecor)
local function mainPier(f: Instance)
	local m = group("MainPierLanterns", f)
	for k, z in { -4, -34 } do
		for _, sx in { -1, 1 } do
			local l = kit(m, DECOR, "DecorTideLantern", CFrame.new(sx * 6.4, 1.6, z), { s = 1.3, paint = { Accent = if sx < 0 then CORAL else TEAL } })
			local g = firstNamed(l, { "Glow" })
			if g then
				glow(g)
				if (k == 1) == (sx > 0) then
					light(g, WARM, 22, 1.4)
				end
			end
		end
	end
end

-- The hero landmark: the kit's lighthouse, three and a half times bigger, on a rock out at sea to
-- the right of the view from spawn. Persistent, so it is there from anywhere in the home world.
local function lighthouse(map: Instance, f: Instance)
	local pos = Vector3.new(398, 4, -440)
	local SCALE = 3.4
	local m = group("GiantLighthouse", f)
	m.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
	local rock = rgb(120, 92, 112)
	ellipsoid(m, "IslandRock", Vector3.new(86, 100, 86), CFrame.new(pos - Vector3.new(0, 38, 0)), rock, M.Slate)
	for k = 0, 4 do
		local a = k / 5 * 2 * math.pi + 0.4
		kit(m, REEF, "ReefRockCluster", CFrame.new(pos + Vector3.new(math.cos(a) * 33, -9, math.sin(a) * 33)) * yaw(k * 70), { s = 3.6, paint = { Rock = rock:Lerp(WHITE, 0.12), RockDark = rock:Lerp(BLACK, 0.3) }, drop = { "Crust", "Moss" } })
	end
	-- take over the small lighthouse Map/Landmarks put on the beach (or make one from the kit)
	local hub = map:FindFirstChild("Hub")
	local marks = hub and hub:FindFirstChild("Landmarks")
	local small = marks and marks:FindFirstChild("Lighthouse")
	if small then
		small:Destroy()
	end
	local facing = CFrame.lookAt(pos, Vector3.new(0, pos.Y, 60))
	local tower = kit(m, LAND, "LandmarkLighthouse", facing, { s = SCALE, neon = { "Lamp", "Windows" } })
	if not tower then -- no kit: a plain striped tower
		for k = 0, 7 do
			post(m, "Tower", facing * CFrame.new(0, k * 14, 0), 15 - k * 0.9, 14, if k % 2 == 0 then CREAM else CORAL)
		end
		post(m, "Lamp", facing * CFrame.new(0, 112, 0), 6, 10, WARM, M.Neon)
		post(m, "TowerRoof", facing * CFrame.new(0, 122, 0), 9, 4, TEAL)
	end
	local lampPos = (facing * CFrame.new(0, 34.96 * SCALE, 0)).Position
	local lamp = marker(m, "LighthouseLamp", lampPos)
	light(lamp, WARM, 60, 3)
	CollectionService:AddTag(lamp, "DressBeam")
	local windows = firstNamed(tower, { "Windows" })
	if windows then
		glow(windows)
	end
	note("Giant lighthouse (look at it from the lookout)", pos)
end

-- the lantern strings and lamp posts that were already there join the night cycle
local function adoptLights(map: Instance)
	local hub = map:FindFirstChild("Hub")
	for _, root in { hub and hub:FindFirstChild("Landmarks"), map:FindFirstChild("ShellSquare") } do
		for _, d in root:GetDescendants() do
			if d:IsA("PointLight") and d.Parent and not d:GetAttribute("Night") then
				local n = d.Parent.Name
				if n:match("^Glow%u") or n == "Bulb" or n == "Lamp" then
					d:SetAttribute("Night", d.Brightness * 1.5)
					CollectionService:AddTag(d, "NightLight")
					CollectionService:AddTag(d.Parent, "NightGlow")
				end
			end
		end
	end
end

---------------------------------------------------------------------------
-- Sea floor: where things may stand
---------------------------------------------------------------------------
type Zone = { c: Vector2, h: Vector2, r: number }

local function flat(v: Vector3): Vector2
	return Vector2.new(v.X, v.Z)
end

local function nestZones(area: Instance): { Zone }
	local zones = {}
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
		if n > 0 then
			local c = flat(sum / n)
			table.insert(zones, { c = c, h = if home and home:IsA("BasePart") then flat(home.Position) else c, r = if nest.Name == "BossNest" then 46 else 0 })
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

-- too close to a nest, or (anything tall) in the lane from a nest towards the beach
local function blocked(zones: { Zone }, x: number, z: number, radius: number, tall: boolean): boolean
	if math.abs(x) > HALF - 4 - radius then
		return true
	end
	for _, zn in zones do
		if segDist(Vector2.new(x, z), zn.c, zn.h) < (if tall then 20 else 14) + radius + zn.r then
			return true
		end
		if tall and z > zn.c.Y and math.abs(x - zn.c.X) < 13 + radius then
			return true
		end
	end
	return false
end

---------------------------------------------------------------------------
-- Sea floor: set pieces. Each gets its model, the CFrame of its middle on the floor, the area's
-- palette, a Random and the tallest it may be. Lights here are always on (the deep never sees day).
---------------------------------------------------------------------------
type Ctx = { m: Model, cf: CFrame, pal: any, rng: Random, h: number, b: any }

-- biggest scale that keeps a piece `tall` studs high under the surface (or cave roof)
local function fit(ctx: Ctx, s: number, tall: number): number
	return math.min(s, ctx.h / tall)
end

local function around(ctx: Ctx, deg: number, r: number, turn: number?): CFrame
	local a = math.rad(deg)
	return ctx.cf * CFrame.new(math.cos(a) * r, 0, math.sin(a) * r) * yaw(turn or deg * 3)
end

local P: { [string]: (Ctx) -> () } = {}

function P.bommie(ctx) -- a coral-crusted boulder
	local m, pal = ctx.m, ctx.pal
	reef(m, "RockCluster", ctx.cf, fit(ctx, 2.3, 4.2), pal)
	local up = CFrame.new(0, fit(ctx, 2.3, 4.2) * 2.3, 0)
	reef(m, "BrainCoral", around(ctx, 20, 3) * up, 1.7, pal)
	reef(m, "FanCoral", around(ctx, 100, 6.5, 15), fit(ctx, 1.9, 6), pal)
	reef(m, "BranchCoral", around(ctx, 190, 3) * up, fit(ctx, 1.7, 7), pal)
	reef(m, "TubeCoral", around(ctx, 250, 8.5), fit(ctx, 2.2, 4), pal)
	reef(m, "Anemone", around(ctx, 320, 9), 1.8, pal)
end

function P.arch(ctx) -- one big swim-through arch with a garden at its feet
	local s = fit(ctx, 2.2, 12.6)
	reef(ctx.m, "CoralArch", ctx.cf, s, ctx.pal)
	for _, sx in { -1, 1 } do
		reef(ctx.m, "TubeCoral", ctx.cf * CFrame.new(sx * 10 * s, 0, -4) * yaw(sx * 50), 1.6, ctx.pal)
	end
end

function P.stoneArch(ctx) -- mossy cut-stone arch, half buried
	kit(ctx.m, DECOR, "DecorStoneArch", ctx.cf * CFrame.new(0, -1, 0), { s = fit(ctx, 5, 3.9), paint = { Accent = rgb(90, 230, 190), Stone = ctx.pal and rgb(142, 150, 134) or nil }, neon = { "Accent" } })
	reef(ctx.m, "SeaGrass", around(ctx, 60, 8), 1.6, ctx.pal)
	reef(ctx.m, "SeaGrass", around(ctx, 230, 9), 1.8, ctx.pal)
end

function P.giantClam(ctx) -- a clam as big as a house with a glowing pearl
	local s = fit(ctx, 4.8, 3)
	local clam = reef(ctx.m, "Clam", ctx.cf, s, ctx.pal, nil, { "Pearl" })
	local pearl = firstNamed(clam, { "Pearl" })
	if pearl then
		light(pearl, rgb(255, 240, 220), 26, 1.8, true)
	end
	bubbles(ctx.m, ctx.cf.Position + Vector3.new(0, 1.6 * s, 0), 3, 0.8)
	for k = 0, 3 do
		reef(ctx.m, if k % 2 == 0 then "BrainCoral" else "Starfish", around(ctx, 40 + k * 85, 3 * s), 2, ctx.pal)
	end
end

function P.helmet(ctx) -- a diver's helmet nobody could have worn
	kit(ctx.m, DECOR, "DecorDiverHelmet", ctx.cf * CFrame.new(0, -1.5, 0) * CFrame.Angles(math.rad(-8), 0, math.rad(12)), { s = fit(ctx, 5, 2.7), paint = { Accent = rgb(120, 96, 72) } })
	bubbles(ctx.m, ctx.cf.Position + Vector3.new(0, 9, 0), 4, 0.9)
	reef(ctx.m, "Anemone", around(ctx, 70, 8.5), 2, ctx.pal)
	reef(ctx.m, "FanCoral", around(ctx, 200, 8), fit(ctx, 1.6, 6), ctx.pal)
end

-- columns round a floor slab, some broken, with a statue in the middle
local function temple(ctx: Ctx, stone: Color3, glow: Color3?)
	local m, rng = ctx.m, ctx.rng
	local tall = math.min(ctx.h - 3, 17)
	local dark = stone:Lerp(BLACK, 0.25)
	part(m, "TempleFloor", Vector3.new(30, 1.4, 22), ctx.cf * CFrame.new(0, 0.2, 0), dark, M.Slate)
	part(m, "TempleStep", Vector3.new(25, 1.2, 17), ctx.cf * CFrame.new(0, 1.2, 0), stone, M.Slate)
	local whole = {}
	for k = 0, 7 do
		local side = if k % 2 == 0 then -1 else 1
		local x, z = (k // 2 - 1.5) * 7.4, side * 7.6
		local broken = rng:NextNumber() < 0.4
		local h = if broken then rng:NextNumber(3.5, tall * 0.6) else tall - 2
		local at = ctx.cf * CFrame.new(x, 1.2, z)
		post(m, "Column", at, 1.15, h, stone, M.Marble)
		if not broken then
			part(m, "ColumnCap", Vector3.new(3.4, 1.1, 3.4), at * CFrame.new(0, h + 0.5, 0), dark, M.Marble)
			whole[k] = h
		end
		if glow then
			part(m, "Rune", Vector3.new(0.3, 2.4, 0.3), at * CFrame.new(0, math.min(h - 1.4, 5), -1.15), glow, M.Neon)
		end
	end
	for k = 0, 5 do -- roof beams where both neighbours still stand
		if whole[k] and whole[k + 2] then
			local side = if k % 2 == 0 then -1 else 1
			part(m, "Lintel", Vector3.new(10.4, 1.4, 2.8), ctx.cf * CFrame.new((k // 2 - 1) * 7.4, tall + 0.9, side * 7.6), stone, M.Marble)
		end
	end
	part(m, "FallenColumn", Vector3.new(11, 2.3, 2.3), ctx.cf * CFrame.new(14, 1, -13) * CFrame.Angles(0, 0.5, 0.06), stone, M.Marble, { Shape = Enum.PartType.Cylinder })
	kit(m, PLAZA, "PlazaRebirthStatue", ctx.cf * CFrame.new(0, 1.8, 0), { s = fit(ctx, 1.25, 11.6), paint = { Plinth = dark, Fish = stone, Gold = glow or rgb(196, 170, 96), Accent = dark }, neon = if glow then { "Gold" } else nil })
	if glow then
		light(marker(m, "TempleLight", ctx.cf.Position + Vector3.new(0, 9, 0)), glow, 38, 2, true)
	end
end

function P.temple(ctx)
	temple(ctx, rgb(150, 160, 138))
	for k = 0, 3 do
		reef(ctx.m, "SeaGrass", around(ctx, 45 + k * 90, 16), 1.7, ctx.pal)
	end
end

function P.darkTemple(ctx)
	temple(ctx, rgb(74, 68, 100), rgb(90, 255, 230))
end

function P.cosmicTemple(ctx)
	temple(ctx, rgb(150, 120, 200), rgb(255, 170, 255))
end

function P.kelpRing(ctx) -- a clearing walled by giant kelp, with something shiny inside
	for k = 0, 5 do
		reef(ctx.m, "KelpTall", around(ctx, k * 60 + 15, 12), fit(ctx, 1.5, 17.6), ctx.pal)
	end
	kit(ctx.m, DECOR, "DecorTurtleIdol", ctx.cf, { s = 3.2, paint = { Stone = rgb(120, 134, 112), StoneDark = rgb(82, 94, 78), Glow = rgb(170, 255, 120) }, neon = { "Glow" } })
	light(marker(ctx.m, "IdolLight", ctx.cf.Position + Vector3.new(0, 8, 0)), rgb(170, 255, 140), 24, 1.4, true)
end

function P.coralCastle(ctx)
	kit(ctx.m, DECOR, "DecorCoralCastle", ctx.cf * CFrame.new(0, -0.5, 0), { s = fit(ctx, 5.2, 5.2), paint = { Accent = rgb(70, 190, 230), Coral = rgb(255, 128, 150) } })
	for k = 0, 4 do
		reef(ctx.m, if k % 2 == 0 then "TubeCoral" else "BranchCoral", around(ctx, 30 + k * 72, 14.5), 2.1, ctx.pal)
	end
	light(marker(ctx.m, "CastleLight", ctx.cf.Position + Vector3.new(0, 14, 0)), rgb(255, 170, 220), 40, 1.6, true)
	bubbles(ctx.m, (ctx.cf * CFrame.new(0, 2, -11)).Position, 3, 0.8)
end

function P.spires(ctx) -- a cluster of coral towers
	for k, s in { 2, 1.5, 1.3 } do
		reef(ctx.m, "CoralSpire", around(ctx, k * 120, 5.5), fit(ctx, s, 16), ctx.pal)
	end
	reef(ctx.m, "FanCoral", around(ctx, 60, 10, 30), 2, ctx.pal)
	reef(ctx.m, "Clam", around(ctx, 180, 10, 90), 2.4, ctx.pal)
end

function P.shipRibs(ctx) -- the bare ribs of a galleon, bow still standing
	local wood = rgb(112, 82, 58)
	reef(ctx.m, "Ribcage", ctx.cf * CFrame.new(0, -1, 0), 1.15, ctx.pal, { Bone = wood })
	kit(ctx.m, DECOR, "DecorShipwreckBow", ctx.cf * CFrame.new(0, -0.6, -23) * yaw(90) * CFrame.Angles(0.1, 0, 0), { s = 3.4, paint = { Accent = rgb(96, 60, 48) } })
	part(ctx.m, "FallenMast", Vector3.new(34, 1.6, 1.6), ctx.cf * CFrame.new(10, 1.6, 4) * CFrame.Angles(0, 1.2, 0.05), wood, M.Wood, { Shape = Enum.PartType.Cylinder })
	kit(ctx.m, DECOR, "DecorTreasureChest", ctx.cf * CFrame.new(0, 0, 6) * yaw(200), { s = 1.8 })
	local lamp = kit(ctx.m, DECOR, "DecorWreckLantern", ctx.cf * CFrame.new(-4, 0, -4), { s = 2.4, neon = { "Glow" } })
	local g = firstNamed(lamp, { "Glow" })
	if g then
		light(g, rgb(120, 255, 200), 30, 1.8, true)
	end
end

function P.hoard(ctx) -- a dragon's worth of gold
	kit(ctx.m, DECOR, "DecorGoldHeap", ctx.cf * CFrame.new(0, -0.4, 0), { s = 4 })
	kit(ctx.m, DECOR, "DecorSunkenHoard", around(ctx, 40, 9), { s = 2.2, neon = { "Glow" } })
	kit(ctx.m, DECOR, "DecorTreasureChest", around(ctx, 170, 9, 60), { s = 2.4 })
	kit(ctx.m, DECOR, "DecorSunkenCannon", around(ctx, 285, 9.5), { s = 2.4 })
	light(marker(ctx.m, "GoldLight", ctx.cf.Position + Vector3.new(0, 8, 0)), rgb(255, 205, 100), 30, 1.8, true)
end

function P.anchor(ctx) -- a ship's anchor bigger than your sub
	kit(ctx.m, DECOR, "DecorAnchorStatue", ctx.cf * CFrame.new(0, -3, 0) * CFrame.Angles(0.12, 0, math.rad(14)), { s = fit(ctx, 6.4, 4.4), paint = { Iron = rgb(82, 92, 104), Rust = rgb(168, 92, 58) } })
	reef(ctx.m, "RockCluster", around(ctx, 200, 4), 1.4, ctx.pal)
	kit(ctx.m, DECOR, "DecorBarrelStack", around(ctx, 20, 10), { s = 2.4 })
	reef(ctx.m, "Crate", around(ctx, 60, 11), 1.6, ctx.pal)
end

function P.volcano(ctx)
	local s = fit(ctx, 8, 2.9)
	kit(ctx.m, DECOR, "DecorBubbleVolcano", ctx.cf * CFrame.new(0, -1, 0), { s = s, paint = { Rock = rgb(62, 50, 54), Accent = rgb(255, 176, 60), Lava = rgb(255, 104, 30) }, neon = { "Lava" } })
	light(marker(ctx.m, "LavaLight", ctx.cf.Position + Vector3.new(0, 2.8 * s, 0)), rgb(255, 120, 40), 48, 2.4, true)
	bubbles(ctx.m, ctx.cf.Position + Vector3.new(0, 2.4 * s, 0), 7, 1.8)
	for k = 0, 2 do
		reef(ctx.m, "LavaCrack", around(ctx, k * 120 + 30, 19, k * 120 + 30), 1.3, ctx.pal)
	end
end

function P.vents(ctx) -- a black-smoker field
	for k, s in { 2.3, 1.7, 1.4 } do
		local at = around(ctx, k * 125, if k == 1 then 3 else 8)
		reef(ctx.m, "VentChimney", at, fit(ctx, s, 11.8), ctx.pal)
		bubbles(ctx.m, at.Position + Vector3.new(0, 11.3 * s, 0), 5, 1.2)
	end
	reef(ctx.m, "BasaltColumns", around(ctx, 60, 9), 1.7, ctx.pal)
	light(marker(ctx.m, "VentLight", ctx.cf.Position + Vector3.new(0, 7, 0)), rgb(255, 120, 50), 32, 2, true)
end

function P.causeway(ctx) -- giant's-causeway steps of basalt
	for k = 0, 4 do
		reef(ctx.m, "BasaltColumns", ctx.cf * CFrame.new((k - 2) * 6.5, -0.4, math.sin(k * 1.7) * 4) * yaw(k * 60), 1.1 + k * 0.38, ctx.pal)
	end
	reef(ctx.m, "LavaCrack", ctx.cf * CFrame.new(0, 0, -9), 1.5, ctx.pal)
end

function P.crystals(ctx)
	for k, s in { 2.9, 2, 1.7, 1.5 } do
		reef(ctx.m, "CrystalCluster", around(ctx, k * 95, if k == 1 then 1 else 9.5), fit(ctx, s, 7.4), ctx.pal)
	end
	light(marker(ctx.m, "CrystalLight", ctx.cf.Position + Vector3.new(0, 10, 0)), if ctx.b.world == 1 then rgb(120, 220, 255) else ctx.b.accent, 40, 2, true)
end

function P.mushrooms(ctx) -- walk-under glowing mushrooms
	for k, s in { 4, 2.8, 2.2, 1.8 } do
		reef(ctx.m, "GlowMushroom", around(ctx, k * 100, if k == 1 then 0 else 9), fit(ctx, s, 3.4), ctx.pal, nil, { "Caps", "Spots" })
	end
	light(marker(ctx.m, "ShroomLight", ctx.cf.Position + Vector3.new(0, 7, 0)), if ctx.b.world == 1 then rgb(150, 160, 255) else ctx.b.accent, 34, 2, true)
end

function P.idol(ctx) -- a colossal stone turtle, still glowing
	kit(ctx.m, DECOR, "DecorTurtleIdol", ctx.cf * CFrame.new(0, -1, 0), { s = fit(ctx, 7, 2.1), paint = { Stone = rgb(88, 92, 120), StoneDark = rgb(54, 56, 84), Glow = rgb(90, 255, 220) }, neon = { "Glow" } })
	for k = 0, 3 do
		local lamp = kit(ctx.m, DECOR, "DecorAnglerLamp", around(ctx, 45 + k * 90, 15), { s = 2.8, neon = { "Glow" } })
		local g = firstNamed(lamp, { "Glow" })
		if g and k % 2 == 0 then
			light(g, rgb(255, 230, 140), 26, 1.7, true)
		end
	end
end

function P.jellies(ctx) -- a slow lantern-parade of giant jellyfish
	for k, s in { 3.4, 2.6, 2.2 } do
		s = fit(ctx, s, 7)
		local y = math.min(5 + k * 3.5, math.max(ctx.h - 5.2 * s, 1))
		local j = kit(ctx.m, DECOR, "DecorGlowJellies", around(ctx, k * 120, 8) * CFrame.new(0, y, 0), { s = s, drop = { "Rock" }, neon = { "Glow", "Glow2" } })
		if j then
			mover(j, "DressBob", 1.6)
			local g = firstNamed(j, { "Glow" })
			if g and k == 1 then
				light(g, rgb(220, 150, 255), 34, 2, true)
			end
		end
	end
end

function P.asteroid(ctx) -- a crashed star rock with crystals growing out of it
	reef(ctx.m, "RockCluster", ctx.cf * CFrame.new(0, -2, 0) * CFrame.Angles(0.2, 0, 0.15), 3.4, ctx.pal)
	for k = 0, 2 do
		reef(ctx.m, "CrystalCluster", around(ctx, 50 + k * 110, 8), 1.9, ctx.pal)
	end
	light(marker(ctx.m, "StarLight", ctx.cf.Position + Vector3.new(0, 9, 0)), ctx.b.accent, 34, 2, true)
end

function P.lollipops(ctx)
	for k, s in { 1.7, 1.4, 1.2, 1 } do
		reef(ctx.m, "Lollipop", around(ctx, k * 90, 6), fit(ctx, s, 8.6), ctx.pal)
	end
	for k = 0, 3 do
		ellipsoid(ctx.m, "Gumdrop", Vector3.new(6, 7, 6), around(ctx, k * 90 + 45, 9.5), PARTY[k + 1]:Lerp(WHITE, 0.25), M.Glass)
	end
end

function P.glitch(ctx)
	for k, s in { 2.4, 1.6, 1.3 } do
		reef(ctx.m, "GlitchCubes", around(ctx, k * 120, 6.5), fit(ctx, s, 9.7), ctx.pal)
	end
	light(marker(ctx.m, "GlitchLight", ctx.cf.Position + Vector3.new(0, 9, 0)), ctx.b.accent, 32, 2, true)
end

-- what stands where: { builder, name shown in the test list, radius it needs }
local SEA: { [string]: { { any } } } = {
	["Shallow Reef"] = { { "giantClam", "Giant pearl clam", 14 }, { "helmet", "Giant diver's helmet", 11 }, { "arch", "Coral arch", 14 }, { "bommie", "Coral boulder", 12 }, { "stoneArch", "Old stone arch", 13 }, { "bommie", "Coral boulder", 12 } },
	["Kelp Forest"] = { { "temple", "Sunken temple", 19 }, { "kelpRing", "Turtle idol in the kelp", 15 }, { "stoneArch", "Mossy stone arch", 15 }, { "bommie", "Mossy boulder", 12 }, { "stoneArch", "Mossy stone arch", 15 } },
	["Coral Kingdom"] = { { "coralCastle", "Coral castle", 18 }, { "arch", "Great coral arch", 23 }, { "spires", "Coral towers", 14 }, { "giantClam", "Giant pearl clam", 15 }, { "bommie", "Coral boulder", 12 }, { "arch", "Great coral arch", 23 } },
	["Sunken Ship"] = { { "shipRibs", "Galleon ribs", 22 }, { "hoard", "Gold hoard", 13 }, { "anchor", "Giant anchor", 13 }, { "hoard", "Gold hoard", 13 }, { "bommie", "Barnacle boulder", 12 } },
	["Volcanic Vents"] = { { "volcano", "Bubbling volcano", 20 }, { "vents", "Vent field", 13 }, { "causeway", "Basalt causeway", 18 }, { "vents", "Vent field", 13 }, { "causeway", "Basalt causeway", 18 } },
	["Crystal Cave"] = { { "crystals", "Giant crystals", 14 }, { "mushrooms", "Mushroom grove", 13 }, { "crystals", "Giant crystals", 14 }, { "mushrooms", "Mushroom grove", 13 }, { "jellies", "Cave jellyfish", 12 } },
	["Abyssal Trench"] = { { "darkTemple", "Temple of the deep", 19 }, { "idol", "Colossal turtle idol", 17 }, { "jellies", "Giant jellyfish", 13 }, { "mushrooms", "Mushroom grove", 13 }, { "jellies", "Giant jellyfish", 13 }, { "crystals", "Giant crystals", 14 } },
	["Nebula Shallows"] = { { "cosmicTemple", "Star temple", 19 }, { "jellies", "Nebula jellyfish", 12 }, { "crystals", "Giant crystals", 14 } },
	["Asteroid Reef"] = { { "asteroid", "Fallen star rock", 14 }, { "arch", "Star rock arch", 22 }, { "asteroid", "Fallen star rock", 14 } },
	["Black Hole Trench"] = { { "crystals", "Void crystals", 14 }, { "mushrooms", "Mushroom grove", 13 }, { "jellies", "Void jellyfish", 13 } },
	["Candy Lagoon"] = { { "lollipops", "Lollipop grove", 13 }, { "giantClam", "Giant pearl clam", 14 }, { "lollipops", "Lollipop grove", 13 } },
	["Glitch Fields"] = { { "glitch", "Glitch stack", 13 }, { "arch", "Glitched arch", 20 }, { "glitch", "Glitch stack", 13 } },
	["The Void"] = { { "crystals", "White crystals", 14 }, { "glitch", "Broken blocks", 13 }, { "jellies", "Void jellyfish", 13 } },
	-- The Lost Dimension's big pieces come from Map/LostSea; here only its sand banks, ripples and silhouettes
	["Starship Graveyard"] = {},
	["Fossil Lagoon"] = {},
	["Frostbite Bay"] = {},
	["Sunken City"] = {},
	["Ghost Harbor"] = {},
	["Thunder Reef"] = {},
	["Dragon's Deep"] = {},
	["Galaxy's Edge"] = {},
}
-- big pieces Map/Reefs already stands on the floor: keep set pieces off them
local BIG = { ReefShipwreck = 26, ReefRibcage = 19, ReefWhaleSkull = 9, ReefCoralArch = 10 }

local function seaArea(map: Instance, f: Instance, i: number)
	local b = Config.Biomes[i]
	local biomes = map:FindFirstChild("Biomes")
	local area = biomes and biomes:FindFirstChild("Biome" .. i)
	local recipe = SEA[b.name]
	if not area or not recipe then
		return
	end
	local rng = Random.new(5200 + i)
	local pals = {}
	for _, s in ReefModels.Zones[b.name] or {} do
		table.insert(pals, ReefModels.Palettes[s])
	end
	local home = b.world == 1
	local y = b.floorY
	local zones = nestZones(area)
	local zTop = (if b.indexInWorld == 1 then b.zStart - 50 else b.zStart - Config.SLOPE_LENGTH) - 4
	local zLow = b.zEnd + 8
	local sf = Instance.new("Folder")
	sf.Name = "Sea" .. i
	sf.Parent = f
	local height = if b.cave then Config.CAVE_HEIGHT - 4 else Config.WATER_Y - y - 1.5

	-- 1. set pieces, spread out: of many free spots take the one furthest from what's there already
	local taken: { { x: number, z: number, r: number } } = {}
	local reefs = area:FindFirstChild("Reefs")
	for _, r in reefs and reefs:GetChildren() or {} do
		if r:IsA("Model") and BIG[r.Name] then
			local p = r:GetPivot().Position
			table.insert(taken, { x = p.X, z = p.Z, r = BIG[r.Name] * r:GetScale() })
		end
	end
	for k, item in recipe do
		local radius = item[3]
		local bestX, bestZ, best = nil, nil, 0
		for _ = 1, 90 do
			local x, z = rng:NextNumber(-HALF + 40, HALF - 40), rng:NextNumber(zLow + radius, zTop - radius)
			if blocked(zones, x, z, radius, true) then
				continue
			end
			local gap = math.min(120, 40 + HALF - math.abs(x))
			for _, t in taken do
				gap = math.min(gap, (Vector2.new(x, z) - Vector2.new(t.x, t.z)).Magnitude - t.r - radius)
			end
			if gap > best then
				bestX, bestZ, best = x, z, gap
			end
		end
		if bestX and bestZ then
			table.insert(taken, { x = bestX, z = bestZ, r = radius })
			local m = group(string.gsub(item[2], "[^%w]", "") .. k, sf)
			-- faces the beach, so you meet its good side on the way out
			local ctx: Ctx = { m = m, cf = CFrame.new(bestX, y - 0.1, bestZ) * yaw(180 + rng:NextNumber(-35, 35)), pal = pals[(k - 1) % math.max(#pals, 1) + 1], rng = rng, h = height, b = b }
			P[item[1]](ctx)
			note(b.name .. ": " .. item[2], Vector3.new(bestX, y + 6, bestZ))
		end
	end

	-- 2. the floor itself: soft colour patches, combed sand ripples and seaweed. All of it is low, so
	-- it may lie in the lanes too, just never inside a nest clearing.
	local pal = pals[1] or {}
	local sand = if pal.Sand then rgb(pal.Sand[1], pal.Sand[2], pal.Sand[3]) else b.floor
	local floor = group("Floor", sf)
	local function low(radius: number): (number?, number?)
		for _ = 1, 12 do
			local x, z = rng:NextNumber(-HALF + 20, HALF - 20), rng:NextNumber(zLow, zTop)
			if not blocked(zones, x, z, radius, false) then
				return x, z
			end
		end
		return nil, nil
	end
	for k = 1, if home then 7 else 3 do
		local x, z = low(14)
		if x and z then
			ellipsoid(floor, "SandBank", Vector3.new(rng:NextNumber(34, 62), 1.8, rng:NextNumber(22, 34)), CFrame.new(x, y, z) * yaw(rng:NextNumber(0, 180)), sand:Lerp(if k % 2 == 0 then WHITE else BLACK, if k % 2 == 0 then 0.16 else 0.12), M.Sand)
		end
	end
	for _ = 1, if home then 3 else 2 do
		local x, z = low(10)
		if x and z then
			local cf = CFrame.new(x, y + 0.2, z) * yaw(rng:NextNumber(-30, 30))
			for r = -1, 1 do
				ellipsoid(floor, "Ripple", Vector3.new(27 - math.abs(r) * 6 + rng:NextNumber(-3, 3), 1.7, 2.6), cf * CFrame.new(rng:NextNumber(-2, 2), 0, r * 4.2), sand:Lerp(WHITE, 0.1), M.Sand)
			end
		end
	end
	for _ = 1, if home then 3 else 1 do
		local x, z = low(5)
		if x and z then
			for g = 0, 2 do
				local a = g * 1.3
				reef(floor, "SeaGrass", CFrame.new(x + math.cos(a) * g * 1.3, y, z + math.sin(a) * g * 1.3) * yaw(g * 80), rng:NextNumber(0.8, 1.3), pal)
			end
		end
	end

	-- 3. rock silhouettes just past the side walls, fading into the water
	local walls = group("Silhouettes", sf)
	for _, side in { -1, 1 } do
		for k = 1, 2 do
			local tall = math.clamp(height * rng:NextNumber(0.7, 0.95), 10, 64)
			local s = tall / 6.6
			local z = b.zStart - (k - rng:NextNumber(0.3, 0.7)) * Config.BIOME_DEPTH / 2
			kit(walls, REEF, "ReefRockSpire", CFrame.new(side * (HALF + 12 + 2.5 * s), y - 1, z) * yaw(rng:NextNumber(0, 360)), {
				s = s,
				drop = { "Crust", "Moss" },
				paint = { Rock = sand:Lerp(b.water, 0.55):Lerp(BLACK, 0.35), RockDark = sand:Lerp(b.water, 0.55):Lerp(BLACK, 0.5) },
			})
		end
	end
end

---------------------------------------------------------------------------
-- Entry
---------------------------------------------------------------------------
-- Builds everything once (safe to call again). Yields a frame between sections; one broken section
-- never stops the rest. Call it after Map.build() and Plaza.ensure().
function Dressing.ensure(map: Instance): Folder
	local existing = map:FindFirstChild("Dressing")
	if existing then
		return existing :: Folder
	end
	local t0, busy = os.clock(), 0
	made, lit = 0, 0
	table.clear(Dressing.spots)
	ground = Models.groundLift() * 0.6
	local f = Instance.new("Folder")
	f.Name = "Dressing"
	f.Parent = map
	local beach = Instance.new("Folder")
	beach.Name = "Beach"
	beach.Parent = f

	local steps: { { any } } = {
		{ "boardwalk", boardwalk }, { "sands", sands }, { "skyline", skyline }, { "walks", walks }, { "lanterns", lanterns },
		{ "groves", groves }, { "koi garden", koiGarden }, { "sandcastle", sandcastle }, { "bar", beachBar }, { "dance floor", danceFloor },
		{ "umbrellas", umbrellas }, { "surf cove", surfCove }, { "fishing pier", fishingPier }, { "treasure dig", treasureDig },
		{ "campfire", campfire }, { "main pier", mainPier },
		{ "lighthouse", function() lighthouse(map, f) end },
		{ "old lights", function() adoptLights(map) end },
	}
	for i, b in Config.Biomes do
		table.insert(steps, { b.name, function() seaArea(map, f, i) end })
	end
	for _, step in steps do
		local s0 = os.clock()
		local ok, err = pcall(step[2], beach)
		if not ok then
			warn("[Dressing] " .. step[1] .. ": " .. tostring(err))
		end
		busy += os.clock() - s0
		task.wait()
	end
	f:SetAttribute("Parts", made)
	f:SetAttribute("Lights", lit)
	f:SetAttribute("BuildMs", math.round(busy * 1000))
	f:SetAttribute("TotalMs", math.round((os.clock() - t0) * 1000))
	return f
end

-- Command bar / playtest helper: prints every set piece with its position.
function Dressing.list()
	for _, s in Dressing.spots do
		print(string.format("%-46s %6.0f %6.0f %6.0f", s.name, s.pos.X, s.pos.Y, s.pos.Z))
	end
end

return Dressing
