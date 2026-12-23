-- Base decorating: the decor items, where they may go, and the placement rules.
-- Shared by the server (which checks every change) and the client (which previews it),
-- so both always agree. Decor is cosmetic only: it never changes income or Speed.
--
-- Coordinates are plot-local studs: x/z relative to the plot's Floor centre.
-- A placed item is saved as { k = key, id = itemId, zone = "deck" | "tank", x, z, rot }.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Decor = {}

local BuildPath = require(script.Parent.BuildPath)

Decor.CAPS = { deck = 40, tank = 20 }

-- The items are the Blender decor kit (src/shared/DecorModels.luau, made by the assets chat).
-- size = footprint in studs (x by z at rotation 0).
local Kit = table.clone(require(script.Parent.DecorModels))
local Config0 = require(script.Parent.Config)
for id, k in require(script.Parent.DecorModels2) do -- Decor Kit 2 (zone sets), once it's on sale
	if Config0.Decor.Prices[id] then
		Kit[id] = k
	end
end
local Config = require(script.Parent.Config)

Decor.Items = {}
for id, k in Kit do
	Decor.Items[id] = { name = k.display, zone = k.zone, size = Vector2.new(k.footprint[1], k.footprint[2]), model = k.model, set = k.set }
end

-- Decor sets (Kit 2): placing every item of a set shows its banner on the base sign.
Decor.Sets = {}
for id, k in Kit do
	if k.set then
		Decor.Sets[k.set] = Decor.Sets[k.set] or {}
		table.insert(Decor.Sets[k.set], id)
	end
end

-- Sets this player has complete among their placed decor (sorted names).
function Decor.completeSets(placed: { any }): { string }
	local have = {}
	for _, e in placed do
		have[e.id] = true
	end
	local done = {}
	for set, ids in Decor.Sets do
		local all = true
		for _, id in ids do
			all = all and have[id] == true
		end
		if all then
			table.insert(done, set)
		end
	end
	table.sort(done)
	return done
end
-- Old ids from before the kit, renamed in saved data (DecorService.migrate).
Decor.Alias = { BeachUmbrella = "UmbrellaChair" }

-- Listing order: deck then Big Tank, cheapest first (cash before gems).
Decor.Order = {}
for id in Decor.Items do
	table.insert(Decor.Order, id)
end
local function sortKey(id: string): number
	local p = Config.Decor.Prices[id] or {}
	local zone = if Decor.Items[id].zone == "deck" then 0 else 1e9
	return zone + (p.cash or (p.gems or 0) * 1e6)
end
table.sort(Decor.Order, function(a, b)
	return sortKey(a) < sortKey(b)
end)

-- y = height of the surface items stand on (world y; all plots sit at y 0)
Decor.Zones = {
	deck = { x0 = -43, x1 = 43, z0 = -43, z1 = 43, y = 0.8 },
	tank = { x0 = -24.4, x1 = 24.4, z0 = 27.2, z1 = 42.4, y = 4.25 },
}

-- Parts of the deck that must stay clear: {x0, x1, z0, z1}. The real list is measured from
-- what actually stands in the base (Decor.computeBlocked), so it follows layout changes;
-- these fixed areas are always added (walkways the player needs).
Decor.AlwaysClear = {
	{ -5, 5, -45, -12 }, -- entrance walkway past the spawn point
	{ -20, 20, -45, -41 }, -- entrance arch
}
local PAD = 3.5 -- half a build pad: the tycoon's buy pads need their spots
for _, s in BuildPath.PadSpots do
	table.insert(Decor.AlwaysClear, { s[1] - PAD, s[1] + PAD, s[2] - PAD, s[2] + PAD })
end
-- Fallback if a plot hasn't been measured yet (the layout as of 2026-11-27)
Decor.Blocked = {
	deck = {
		{ 30, 45, -36, 40 }, -- hatcheries, right
		{ -45, -30, -36, 40 }, -- hatcheries, left
		{ -28, 28, 23, 45 }, -- Big Tank and its stand
		{ -27, -17, -2, 21 }, -- treadmill, ramp and upgrade board
		{ -8, 8, -40, -24 }, -- collect pad
		{ 19, 29, -37, -23 }, -- sell stand
		{ -5, 5, -45, -12 },
		{ -20, 20, -45, -41 },
	},
	tank = {},
}
for i = 3, #Decor.AlwaysClear do -- (the first two are in the list above)
	table.insert(Decor.Blocked.deck, Decor.AlwaysClear[i])
end

-- Things on a plot that don't block decor: the floor itself, edge decoration, the owner sign,
-- walls along the fence, and the decor that players placed.
local NOT_BLOCKING = { Floor = true, Decor = true, PlacedDecor = true, Wall = true, Sign = true, Spawn = true }

-- Measures every structure on the plot (with a 1-stud margin) and stores the result on the
-- plot as the "DecorBlocked" attribute, so clients preview with the same areas. Server only.
function Decor.computeBlocked(plot: Model): { { number } }
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return Decor.Blocked.deck
	end
	local fp = floor.Position
	local rects = {}
	local function add(cf: CFrame, size: Vector3)
		-- world-space footprint of a (possibly rotated) box
		local hx, hz = size.X / 2, size.Z / 2
		local minX, maxX, minZ, maxZ = math.huge, -math.huge, math.huge, -math.huge
		for _, c in { Vector3.new(hx, 0, hz), Vector3.new(-hx, 0, hz), Vector3.new(hx, 0, -hz), Vector3.new(-hx, 0, -hz) } do
			local w = cf:PointToWorldSpace(c) - fp
			minX, maxX = math.min(minX, w.X), math.max(maxX, w.X)
			minZ, maxZ = math.min(minZ, w.Z), math.max(maxZ, w.Z)
		end
		if maxX - minX < 80 and maxZ - minZ < 80 then -- skip anything as big as the base itself
			table.insert(rects, { minX - 1, maxX + 1, minZ - 1, maxZ + 1 })
		end
	end
	local function visit(inst: Instance)
		if NOT_BLOCKING[inst.Name] then
			return
		end
		if inst:IsA("Model") then
			local cf, size = inst:GetBoundingBox()
			add(cf, size)
		elseif inst:IsA("BasePart") then
			if inst.Transparency < 1 or inst.CanCollide then
				add(inst.CFrame, inst.Size)
			end
		elseif inst:IsA("Folder") then
			for _, c in inst:GetChildren() do
				visit(c)
			end
		end
	end
	for _, c in plot:GetChildren() do
		visit(c)
	end
	for _, r in Decor.AlwaysClear do
		table.insert(rects, r)
	end
	plot:SetAttribute("DecorBlocked", game:GetService("HttpService"):JSONEncode(rects))
	return rects
end

-- The deck areas to keep clear on a plot (measured list, or the fallback).
function Decor.blockedOf(plot: Model?): { { number } }
	local raw = plot and plot:GetAttribute("DecorBlocked")
	if type(raw) == "string" then
		local ok, rects = pcall(function()
			return game:GetService("HttpService"):JSONDecode(raw)
		end)
		if ok and type(rects) == "table" and #rects > 0 then
			return rects
		end
	end
	return Decor.Blocked.deck
end

local VALID_ROT = { [0] = true, [90] = true, [180] = true, [270] = true }

-- Footprint (width along x, depth along z) after rotating.
function Decor.footprint(id: string, rot: number): (number, number)
	local item = Decor.Items[id]
	local s = item and item.size or Vector2.new(2, 2)
	if rot == 90 or rot == 270 then
		return s.Y, s.X
	end
	return s.X, s.Y
end

local function overlaps(a0, a1, b0, b1, c0, c1, d0, d1): boolean
	-- touching edges are fine; only real overlaps count
	return a0 < b1 - 1e-3 and b0 < a1 - 1e-3 and c0 < d1 - 1e-3 and d0 < c1 - 1e-3
end

local function finite(n: any): boolean
	return type(n) == "number" and n == n and n > -1e6 and n < 1e6
end

-- Checks a placement against the rules and the already-placed list.
-- `ignoreKey` skips one existing entry (the item being moved); `blocked` is the plot's
-- deck areas to keep clear (Decor.blockedOf). Returns ok, reason.
function Decor.check(placed: { any }, e: any, ignoreKey: number?, blocked: { { number } }?): (boolean, string?)
	if type(e) ~= "table" then
		return false, "Bad request"
	end
	local item = Decor.Items[e.id]
	if not item then
		return false, "Unknown item"
	end
	if e.zone ~= item.zone then
		return false, if item.zone == "tank" then "This goes in your Big Tank" else "This goes on your deck"
	end
	if not (finite(e.x) and finite(e.z)) or e.x % 1 ~= 0 or e.z % 1 ~= 0 then
		return false, "Bad position"
	end
	if not VALID_ROT[e.rot] then
		return false, "Bad rotation"
	end
	local zone = Decor.Zones[e.zone]
	local w, d = Decor.footprint(e.id, e.rot)
	local x0, x1, z0, z1 = e.x - w / 2, e.x + w / 2, e.z - d / 2, e.z + d / 2
	if x0 < zone.x0 or x1 > zone.x1 or z0 < zone.z0 or z1 > zone.z1 then
		return false, "Outside your base"
	end
	local clear = if e.zone == "deck" then (blocked or Decor.Blocked.deck) else Decor.Blocked.tank
	for _, r in clear do
		if overlaps(x0, x1, r[1], r[2], z0, z1, r[3], r[4]) then
			return false, "That spot has to stay clear"
		end
	end
	local count = 0
	for _, o in placed do
		if o.zone == e.zone and o.k ~= ignoreKey then
			count += 1
			local ow, od = Decor.footprint(o.id, o.rot)
			if overlaps(x0, x1, o.x - ow / 2, o.x + ow / 2, z0, z1, o.z - od / 2, o.z + od / 2) then
				return false, "Something is already there"
			end
		end
	end
	if ignoreKey == nil and count >= Decor.CAPS[e.zone] then
		return false, string.format("Your %s is full (%d items)", if e.zone == "tank" then "Big Tank" else "deck", Decor.CAPS[e.zone])
	end
	return true
end

-- How many of an item are placed, and how many are left to place.
function Decor.placedCount(placed: { any }, id: string): number
	local n = 0
	for _, o in placed do
		if o.id == id then
			n += 1
		end
	end
	return n
end

---------------------------------------------------------------------------
-- Models. Each model's pivot is the bottom-centre of its footprint, facing -Z.
---------------------------------------------------------------------------
local function part(m: Model, size: Vector3, pos: Vector3, color: Color3, mat: Enum.Material?, shape: Enum.PartType?): Part
	local p = Instance.new("Part")
	p.Size = size
	p.Position = pos
	p.Color = color
	p.Material = mat or Enum.Material.SmoothPlastic
	p.Shape = shape or Enum.PartType.Block
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Anchored = true
	p.CanCollide = false
	p.CanTouch = false
	p.CastShadow = true
	p.Parent = m
	return p
end

local rgb = Color3.fromRGB
local GREYBOX: { [string]: (Model) -> () } = {
	TreasureChest = function(m)
		part(m, Vector3.new(3.6, 1.6, 2.4), Vector3.new(0, 0.8, 0), rgb(140, 85, 40), Enum.Material.WoodPlanks)
		part(m, Vector3.new(3.7, 0.8, 2.5), Vector3.new(0, 2, 0.05), rgb(255, 200, 50), Enum.Material.Foil)
		part(m, Vector3.new(0.5, 0.6, 0.2), Vector3.new(0, 1.5, -1.25), rgb(255, 200, 50), Enum.Material.Foil)
	end,
	CoralCastle = function(m)
		part(m, Vector3.new(4.4, 2.4, 4.4), Vector3.new(0, 1.2, 0), rgb(255, 130, 160))
		for _, c in { Vector3.new(-1.7, 0, -1.7), Vector3.new(1.7, 0, -1.7), Vector3.new(-1.7, 0, 1.7), Vector3.new(1.7, 0, 1.7) } do
			part(m, Vector3.new(1.2, 4, 1.2), c + Vector3.new(0, 2, 0), rgb(255, 160, 90))
			part(m, Vector3.new(1.4, 0.6, 1.4), c + Vector3.new(0, 4.3, 0), rgb(255, 110, 140))
		end
		part(m, Vector3.new(1.6, 1.6, 0.4), Vector3.new(0, 0.8, -2.25), rgb(60, 30, 50))
	end,
	KelpBunch = function(m)
		for i, c in { Vector3.new(-0.7, 0, -0.5), Vector3.new(0.6, 0, -0.3), Vector3.new(0, 0, 0.7) } do
			local h = 4 + i * 1.2
			for s = 0, h - 1 do
				part(m, Vector3.new(0.7, 1, 0.7), c + Vector3.new(math.sin(s * 0.8 + i) * 0.25, s + 0.5, 0), rgb(50, 150 + (s * 9) % 60, 70))
			end
		end
	end,
	TikiTorch = function(m)
		part(m, Vector3.new(0.5, 5, 0.5), Vector3.new(0, 2.5, 0), rgb(130, 90, 55), Enum.Material.Wood)
		part(m, Vector3.new(1, 1, 1), Vector3.new(0, 5.3, 0), rgb(215, 185, 110), Enum.Material.Wood)
		local flame = part(m, Vector3.new(0.7, 0.9, 0.7), Vector3.new(0, 6.2, 0), rgb(255, 150, 40), Enum.Material.Neon)
		local light = Instance.new("PointLight")
		light.Color = rgb(255, 170, 80)
		light.Range = 12
		light.Brightness = 1.5
		light.Parent = flame
	end,
	PalmTree = function(m)
		for s = 0, 7 do
			part(m, Vector3.new(1.1, 1.2, 1.1), Vector3.new(s * 0.12, s * 1.2 + 0.6, 0), rgb(150, 105, 60), Enum.Material.Wood)
		end
		local top = Vector3.new(0.9, 10, 0)
		for k = 0, 5 do
			local a = k * math.pi / 3
			local leaf = part(m, Vector3.new(0.9, 0.3, 4), top, rgb(70, 170, 70), Enum.Material.Grass)
			leaf.CFrame = CFrame.new(top) * CFrame.Angles(0, a, 0) * CFrame.Angles(math.rad(-20), 0, 0) * CFrame.new(0, 0, -2)
		end
	end,
	BeachUmbrella = function(m)
		part(m, Vector3.new(0.3, 6, 0.3), Vector3.new(-1, 3, 0), rgb(240, 240, 240))
		for k = 0, 7 do
			local seg = part(m, Vector3.new(2, 0.3, 1.6), Vector3.new(-1, 6, 0), if k % 2 == 0 then rgb(255, 80, 80) else rgb(255, 255, 255))
			seg.CFrame = CFrame.new(-1, 6, 0) * CFrame.Angles(0, k * math.pi / 4, 0) * CFrame.Angles(0, 0, math.rad(-15)) * CFrame.new(1.2, 0, 0)
		end
		part(m, Vector3.new(1.8, 0.3, 3.6), Vector3.new(1.4, 0.9, 0), rgb(60, 160, 255))
		part(m, Vector3.new(1.8, 1.6, 0.3), Vector3.new(1.4, 1.6, 1.8), rgb(60, 160, 255))
		for _, c in { Vector3.new(0.6, 0, -1.6), Vector3.new(2.2, 0, -1.6), Vector3.new(0.6, 0, 1.6), Vector3.new(2.2, 0, 1.6) } do
			part(m, Vector3.new(0.2, 0.8, 0.2), c + Vector3.new(0, 0.4, 0), rgb(200, 200, 200))
		end
	end,
}

GREYBOX.UmbrellaChair = GREYBOX.BeachUmbrella

-- The Blender template (ReplicatedStorage.DecorTemplates, saved in the place). Its pivot is the
-- bottom centre, front -Z; parts with the Accent attribute take the base's colour.
local function kitModel(id: string, accent: Color3?): Model?
	local item = Decor.Items[id]
	local folder = ReplicatedStorage:FindFirstChild("DecorTemplates")
	local tpl = item and folder and folder:FindFirstChild(item.model)
	if not tpl then
		return nil
	end
	local m = tpl:Clone() :: Model
	m.Name = id
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanTouch = false
			if accent and p:GetAttribute("Accent") then
				p.Color = accent
			end
		end
	end
	return m
end

-- Builds an item's model (Blender kit, or a greybox if the template is missing).
-- `accent` colours the kit's Accent parts (the base's trim colour).
function Decor.build(id: string, accent: Color3?): Model
	local m = kitModel(id, accent)
	if m then
		return m
	end
	m = Instance.new("Model")
	m.Name = id
	local base = Instance.new("Part")
	base.Name = "Base"
	base.Size = Vector3.new(1, 0.2, 1)
	base.Position = Vector3.new(0, 0.1, 0)
	base.Transparency = 1
	base.Anchored = true
	base.CanCollide = false
	base.CanTouch = false
	base.Parent = m
	m.PrimaryPart = base
	local fn = GREYBOX[id]
	if fn then
		fn(m)
	end
	m.WorldPivot = CFrame.new()
	return m
end

-- World CFrame for an entry on a plot (plotFloor = the plot's Floor part).
function Decor.cframe(plotFloor: BasePart, e: any): CFrame
	local zone = Decor.Zones[e.zone]
	local p = plotFloor.Position
	return CFrame.new(p.X + e.x, zone.y, p.Z + e.z) * CFrame.Angles(0, math.rad(e.rot), 0)
end

return Decor
