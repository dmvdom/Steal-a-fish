-- Boats (boats chat, 2026-12-04). Everyone sails their own little sub instead of walking the sea
-- floor: it cruises underwater a few studs above the floor (Config.Boats.CRUISE) so you still see
-- the reefs and landmarks. Walk into the sea and your boat appears; sail back to the beach and
-- you hop out. Stop over an egg and press GRAB: a claw drops from the crane and grabs it
-- (ClamService.trySteal, so the guardian wakes and chases you as before).
--   * The hull comes from your Speed (Config.boatTier): Raft ... Storm Cruiser. Speed is boat speed.
--   * Skins (Config.BoatSkins) recolour the Hull / Trim / Accent parts. Cosmetic only.
--   * The client drives (it owns the boat's physics, client/Boats.luau); the server caps the speed,
--     handles boarding / docking / the claw, and shows your boat on the Boat Workshop cradle.
-- Models: ServerStorage.BoatKit (assets/blender/make_boats.py, data in shared/BoatKit.luau); plain
-- parts stand in when the kit is missing.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local RunService = game:GetService("RunService")
local PhysicsService = game:GetService("PhysicsService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local BoatKit = require(Shared.BoatKit)
local BoatPaint = require(Shared.BoatPaint)
local CaptainKit = require(Shared.CaptainKit)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local ClamService = require(script.Parent.ClamService)
local CaptainService = require(script.Parent.CaptainService)

local BoatService = {}

local B = Config.Boats
local GROUP = "Boats"
local GREEN = Color3.fromRGB(120, 255, 140)
local RED = Color3.fromRGB(255, 90, 90)
local GOLD = Color3.fromRGB(255, 200, 80)

pcall(function()
	PhysicsService:RegisterCollisionGroup(GROUP)
end)
PhysicsService:CollisionGroupSetCollidable(GROUP, "Default", false)
PhysicsService:CollisionGroupSetCollidable(GROUP, GROUP, false)

local folder = Instance.new("Folder")
folder.Name = "Boats"
folder.Parent = workspace

type Boat = {
	model: Model,
	root: BasePart,
	seat: Seat,
	tier: number,
	skin: string,
	lastPos: Vector3,
	lastT: number,
	prevRoot: Vector3,
	def: HullDef,
	claw: number,
	grabbing: boolean,
}
local boats: { [Player]: Boat } = {}

---------------------------------------------------------------------------
-- Models
---------------------------------------------------------------------------
local function kit(name: string): Model?
	local f = ServerStorage:FindFirstChild("BoatKit")
	return f and f:FindFirstChild(name) :: Model?
end

local function v3(t: { number }?): Vector3
	return if t then Vector3.new(t[1], t[2], t[3]) else Vector3.zero
end

type HullDef = { size: Vector3, waterline: number, seat: Vector3, crane: Vector3 }

-- Plain-part boat for when the Blender kit isn't in the place.
local function fallbackHull(tier: number): (Model, HullDef)
	local L, W = 7 + tier, 4 + tier * 0.2
	local m = Instance.new("Model")
	local function part(name: string, size: Vector3, pos: Vector3, color: Color3, mat: Enum.Material?)
		local p = Instance.new("Part")
		p.Name = name
		p.Size = size
		p.CFrame = CFrame.new(pos)
		p.Color = color
		p.Material = mat or Enum.Material.SmoothPlastic
		p.Anchored = true
		p.Parent = m
		return p
	end
	part("Hull", Vector3.new(W, 1.3, L), Vector3.new(0, 0.65, 0), Color3.fromRGB(255, 122, 112))
	part("Trim", Vector3.new(W + 0.2, 0.25, L + 0.2), Vector3.new(0, 1.35, 0), Color3.fromRGB(250, 236, 210))
	part("Deck", Vector3.new(W - 0.6, 0.15, L - 1), Vector3.new(0, 1.38, 0), Color3.fromRGB(176, 122, 80), Enum.Material.WoodPlanks)
	part("Accent", Vector3.new(0.15, 1.2, 0.9), Vector3.new(0, 2.1, -L / 2 + 0.6), Color3.fromRGB(255, 196, 92), Enum.Material.Fabric)
	m.WorldPivot = CFrame.new()
	return m, { size = Vector3.new(W, 2.7, L), waterline = 0.6, seat = Vector3.new(0, 1.9, L * 0.15), crane = Vector3.new(W / 2 - 0.4, 1.45, L * 0.32) }
end

local function hullModel(tier: number): (Model, HullDef)
	local id = B.Tiers[tier].id
	local tpl = kit(id)
	local data = BoatKit[id]
	if not tpl or not data then
		return fallbackHull(tier)
	end
	return tpl:Clone(), { size = v3(data.size), waterline = data.waterline or 0.6, seat = v3(data.spots.seat), crane = v3(data.spots.crane) }
end

-- Recolours a boat (or a workshop display) for a skin.
BoatService.applySkin = BoatPaint.apply

-- the garage window paints the player's own boat in its previews, so the client needs the boats too
if ServerStorage:FindFirstChild("BoatKit") then
	local view = Instance.new("Folder")
	view.Name = "BoatKitView"
	for _, tier in B.Tiers do
		local tpl = kit(tier.id)
		if tpl then
			tpl:Clone().Parent = view
		end
	end
	view.Parent = ReplicatedStorage
end

-- The crane on the deck and its claw (client/Boats.luau animates the claw when you grab).
local function addCrane(model: Model, def: HullDef, pivot: CFrame)
	local crane = kit("ClawCrane")
	local head = kit("ClawHead")
	local tipLocal = v3(BoatKit.ClawCrane and BoatKit.ClawCrane.spots.tip)
	local craneCF = pivot * CFrame.new(def.crane)
	local c: Model
	if crane then
		c = crane:Clone()
		c:PivotTo(craneCF)
	else
		c = Instance.new("Model")
		local post = Instance.new("Part")
		post.Name = "Arm"
		post.Size = Vector3.new(0.4, 3, 0.4)
		post.CFrame = craneCF * CFrame.new(0, 1.5, 0)
		post.Color = Color3.fromRGB(255, 196, 92)
		post.Parent = c
		tipLocal = Vector3.new(0, 2.9, 0)
	end
	c.Name = "ClawCrane"
	c.Parent = model
	local anchorPart = c:FindFirstChildWhichIsA("BasePart") :: BasePart
	local tip = Instance.new("Attachment")
	tip.Name = "Tip"
	tip.WorldCFrame = craneCF * CFrame.new(tipLocal)
	tip.Parent = anchorPart
	if head then
		local h = head:Clone()
		h.Name = "ClawHead"
		local hook = v3(BoatKit.ClawHead and BoatKit.ClawHead.spots.hook)
		h:PivotTo(CFrame.new(tip.WorldPosition - Vector3.new(0, 0.35, 0) - hook) * craneCF.Rotation)
		h.Parent = model
	end
end

local function prepParts(model: Model, root: BasePart)
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") and p ~= root and not p:FindFirstAncestor("CreatureParts") then -- (CaptainService.weld joins those)
			p.Anchored = false
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			p.Massless = true
			p.CollisionGroup = GROUP
			local w = Instance.new("WeldConstraint")
			w.Part0 = root
			w.Part1 = p
			w.Parent = p
		end
	end
end

local function setCharacterGroup(character: Model?, group: string)
	if not character then
		return
	end
	for _, p in character:GetDescendants() do
		if p:IsA("BasePart") then
			p.CollisionGroup = group
		end
	end
end

---------------------------------------------------------------------------
-- Boarding + docking
---------------------------------------------------------------------------
local function removeBoat(player: Player)
	local b = boats[player]
	if not b then
		return
	end
	boats[player] = nil
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if humanoid and humanoid.SeatPart == b.seat then
		humanoid.Sit = false
	end
	local weld = b.seat:FindFirstChild("SeatWeld")
	if weld then
		weld:Destroy()
	end
	b.model:Destroy()
	setCharacterGroup(character, "Default")
	player:SetAttribute("Boating", nil)
end
BoatService.remove = removeBoat

local function seat(player: Player, b: Boat)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not character or not humanoid or humanoid.Health <= 0 then
		return
	end
	character:PivotTo(b.seat.CFrame * CFrame.new(0, 2, 0))
	b.seat:Sit(humanoid)
	setCharacterGroup(character, GROUP)
end

-- Sub look in code (no Blender upload): a glass bubble dome over the driver, a headlamp with a
-- spotlight at the bow and a bubble trail at the stern. Skins leave these alone.
local function addSubKit(model: Model, def: HullDef, pivot: CFrame)
	local function part(name: string, shape: Enum.PartType, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material, transparency: number?)
		local p = Instance.new("Part")
		p.Name = name
		p.Shape = shape
		p.Size = size
		p.CFrame = cf
		p.Color = color
		p.Material = mat
		p.Transparency = transparency or 0
		p.CastShadow = false
		p.Anchored = true
		p.Parent = model
		return p
	end
	local seatAt = pivot * CFrame.new(def.seat)
	part("Dome", Enum.PartType.Ball, Vector3.new(3.4, 3.4, 3.4), seatAt * CFrame.new(0, 1.7, 0), Color3.fromRGB(130, 225, 205), Enum.Material.SmoothPlastic, 0.76) -- not Glass: that hides everything see-through behind it
	part("DomeRing", Enum.PartType.Cylinder, Vector3.new(0.25, 3.5, 3.5), seatAt * CFrame.new(0, 0.15, 0) * CFrame.Angles(0, 0, math.pi / 2), Color3.fromRGB(196, 200, 206), Enum.Material.Metal)
	local bow = pivot * CFrame.new(0, def.size.Y * 0.45, -def.size.Z / 2 + 0.5)
	local lamp = part("Lamp", Enum.PartType.Cylinder, Vector3.new(0.35, 0.9, 0.9), bow * CFrame.Angles(0, math.pi / 2, 0), Color3.fromRGB(255, 236, 170), Enum.Material.Neon)
	local light = Instance.new("SpotLight")
	light.Face = Enum.NormalId.Right -- the cylinder's axis (+X) is turned to point forward (-Z)
	light.Range = 45
	light.Angle = 70
	light.Brightness = 2.5
	light.Color = Color3.fromRGB(255, 230, 180)
	light.Parent = lamp
	local glow = Instance.new("PointLight")
	glow.Range = 10
	glow.Brightness = 0.8
	glow.Color = Color3.fromRGB(130, 225, 205)
	glow.Parent = lamp
	local stern = part("Bubbles", Enum.PartType.Block, Vector3.new(0.4, 0.4, 0.4), pivot * CFrame.new(0, def.waterline * 0.6, def.size.Z / 2), Color3.new(1, 1, 1), Enum.Material.SmoothPlastic, 1)
	local bubbles = Instance.new("ParticleEmitter")
	bubbles.Name = "Trail"
	bubbles.Color = ColorSequence.new(Color3.fromRGB(220, 250, 255))
	bubbles.LightEmission = 0.3
	bubbles.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) })
	bubbles.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(1, 0.6) })
	bubbles.Lifetime = NumberRange.new(0.8, 1.6)
	bubbles.Rate = 18
	bubbles.Speed = NumberRange.new(1, 3)
	bubbles.SpreadAngle = Vector2.new(25, 25)
	bubbles.Acceleration = Vector3.new(0, 6, 0)
	bubbles.EmissionDirection = Enum.NormalId.Back
	bubbles.Parent = stern
end

-- Sea floor height at (x, z), looking down from fromY (nil if nothing solid below).
local floorParams = RaycastParams.new()
floorParams.FilterType = Enum.RaycastFilterType.Exclude
floorParams.RespectCanCollide = true
local function floorY(x: number, z: number, fromY: number): number?
	local ignore: { Instance } = { folder }
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(ignore, p.Character)
		end
	end
	floorParams.FilterDescendantsInstances = ignore
	local hit = workspace:Raycast(Vector3.new(x, fromY, z), Vector3.new(0, -250, 0), floorParams)
	return hit and hit.Position.Y
end

-- How high a sub's centre should sit at (x, z): CRUISE above the sea floor, under the surface.
function BoatService.cruiseY(x: number, z: number, fromY: number?): number
	local top = Config.subTopAt(z) -- the surface, or a cave roof
	local fy = floorY(x, z, math.min(fromY or Config.WATER_Y, top + B.SURFACE_GAP) + 2)
	local y = if fy then fy + B.CRUISE else top - 8
	return math.min(y, top)
end

-- `at` = where the boat's centre goes (the hull's waterline height), with its heading.
local function spawnBoat(player: Player, at: CFrame): Boat?
	local profile = DataService.get(player)
	if not profile then
		return nil
	end
	removeBoat(player)
	local tier = Config.boatTier(profile.speed)
	local skin = profile.boatSkin or Config.BoatSkins.DEFAULT
	local model, def = hullModel(tier)
	model.Name = player.Name .. "_Boat"
	local pivot = at * CFrame.new(0, -def.waterline, 0)
	model:PivotTo(pivot)
	addCrane(model, def, pivot)
	addSubKit(model, def, pivot)
	BoatService.applySkin(model, skin)
	CaptainService.dress(model, def, pivot, profile)

	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(def.size.X * 0.8, 1, def.size.Z * 0.8)
	root.CFrame = at
	root.Transparency = 1
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.CollisionGroup = GROUP
	root.Parent = model
	local s = Instance.new("Seat")
	s.Name = "Seat"
	s.Size = Vector3.new(1.6, 0.3, 1.6)
	s.CFrame = pivot * CFrame.new(def.seat + Vector3.new(0, 0.15, 0))
	s.Transparency = 1
	s.Parent = model
	prepParts(model, root)
	CaptainService.weld(model, root, GROUP)
	s.CanCollide = false

	local att = Instance.new("Attachment")
	att.Name = "DriveAttachment"
	att.Parent = root
	local lv = Instance.new("LinearVelocity")
	lv.Name = "Drive"
	lv.Attachment0 = att
	lv.RelativeTo = Enum.ActuatorRelativeTo.World
	lv.VelocityConstraintMode = Enum.VelocityConstraintMode.Vector
	lv.MaxForce = math.huge
	lv.VectorVelocity = Vector3.zero
	lv.Parent = root
	local ao = Instance.new("AlignOrientation")
	ao.Name = "Steer"
	ao.Mode = Enum.OrientationAlignmentMode.OneAttachment
	ao.Attachment0 = att
	ao.MaxTorque = math.huge
	ao.Responsiveness = 25
	ao.CFrame = at.Rotation
	ao.Parent = root

	model.PrimaryPart = root
	model:SetAttribute("Owner", player.UserId)
	model:SetAttribute("Tier", tier)
	model:SetAttribute("TierName", B.Tiers[tier].name)
	model:SetAttribute("ClawSeq", 0)
	model.Parent = folder
	pcall(function()
		root:SetNetworkOwner(player)
	end)
	local b: Boat = { model = model, root = root, seat = s, tier = tier, skin = skin, lastPos = at.Position, lastT = os.clock(), prevRoot = at.Position, def = def, claw = 0, grabbing = false }
	boats[player] = b
	player:SetAttribute("Boating", true)
	seat(player, b)
	return b
end

-- Hop out onto the beach just past the safe line, facing inland.
local beachParams = RaycastParams.new()
beachParams.FilterType = Enum.RaycastFilterType.Exclude
local function dock(player: Player, b: Boat)
	local rp = b.root.Position
	local world = Config.Worlds[Config.worldAtZ(rp.Z)]
	removeBoat(player)
	local character = player.Character
	if not character then
		return
	end
	local x = math.clamp(rp.X, -Config.MAP_HALF_WIDTH + 5, Config.MAP_HALF_WIDTH - 5)
	local z = world.safeZ + 7
	local ignore: { Instance } = { folder }
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(ignore, p.Character)
		end
	end
	beachParams.FilterDescendantsInstances = ignore
	local hit = workspace:Raycast(Vector3.new(x, 40, z), Vector3.new(0, -80, 0), beachParams)
	local y = if hit then hit.Position.Y else 0.5
	character:PivotTo(CFrame.lookAt(Vector3.new(x, y + 3.2, z), Vector3.new(x, y + 3.2, z + 10)))
end

local function inSea(pos: Vector3): boolean
	local world = Config.Worlds[Config.worldAtZ(pos.Z)]
	return pos.Z < world.safeZ - B.EMBARK and pos.Z > world.zBottom - 40 and pos.Y < 30 and math.abs(pos.X) < Config.MAP_HALF_WIDTH + 30
end

function BoatService.get(player: Player): Model?
	local b = boats[player]
	return b and b.model
end

-- "Set Sail" (Rivet's window, the Boat Dock): puts you in your boat just off the beach you're on.
local lastLaunch: { [Player]: number } = {}
Players.PlayerRemoving:Connect(function(player)
	lastLaunch[player] = nil
end)
function BoatService.launch(player: Player): boolean
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not humanoid or not hrp or humanoid.Health <= 0 or boats[player] or player:GetAttribute("InMiniGame") then
		return false
	end
	if ClamService.getCarry(player) then
		Net.notify(player, "Take your egg to a hatchery first!", GOLD)
		return false
	end
	if os.clock() - (lastLaunch[player] or 0) < 2 then
		return false
	end
	lastLaunch[player] = os.clock()
	humanoid.Sit = false -- (a lounger or a bench)
	local world = Config.Worlds[Config.worldAtZ(hrp.Position.Z)]
	local x = math.clamp(hrp.Position.X, -Config.MAP_HALF_WIDTH + 20, Config.MAP_HALF_WIDTH - 20)
	if math.abs(x) < 24 then
		x = if x < 0 then -24 else 24 -- clear of the pier and the boats tied up there
	end
	local z = world.safeZ - B.EMBARK - 22
	return spawnBoat(player, CFrame.new(x, BoatService.cruiseY(x, z), z)) ~= nil
end

---------------------------------------------------------------------------
-- Claw grab
---------------------------------------------------------------------------
local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

function BoatService.grab(player: Player)
	local b = boats[player]
	if not b or b.grabbing then
		return
	end
	if ClamService.getCarry(player) then
		return Net.notify(player, "You already have an egg: sail it home!", GOLD)
	end
	if player:GetAttribute("PlotIndex") == nil then
		return Net.notify(player, "Claim a base first!", GOLD, "big")
	end
	-- Claw Reach perk (followed fish, capped in Shared/FishPerks)
	local profile = DataService.get(player)
	local radius = B.GRAB_RADIUS * (1 + (if profile then Net.perks(profile).claw or 0 else 0) + ((player:GetAttribute("PartsClaw") or 0) :: number))
	local spot, eggPos = ClamService.findGrabbable(b.root.Position, radius)
	if not spot or not eggPos then
		return Net.notify(player, "Sail right over an egg, then GRAB", GOLD)
	end
	if math.abs(eggPos.Y - b.root.Position.Y) > B.GRAB_HEIGHT + 2 then
		return Net.notify(player, "Dive closer to the egg, then GRAB", GOLD)
	end
	b.grabbing = true
	b.claw += 1
	b.model:SetAttribute("ClawTarget", eggPos)
	b.model:SetAttribute("ClawSeq", b.claw)
	local egg = spot.clam
	task.delay(B.CLAW_TIME * 0.5, function()
		if boats[player] ~= b then
			return
		end
		if spot.clam ~= egg or not egg or not egg.Parent then
			return Net.notify(player, "Too slow, someone else got it!", RED)
		end
		if (flat(b.root.Position) - flat(eggPos)).Magnitude > radius + 9 then
			return Net.notify(player, "The claw missed! Hold still over the egg", RED)
		end
		ClamService.trySteal(player, spot)
	end)
	task.delay(B.CLAW_TIME, function()
		b.grabbing = false
	end)
end

---------------------------------------------------------------------------
-- Skins
---------------------------------------------------------------------------
local lastSkin: { [Player]: number } = {}

local function ownsSkin(profile, id: string): boolean
	local def = Config.BoatSkins.Defs[id]
	if not def then
		return false
	end
	if id == Config.BoatSkins.DEFAULT or profile.boatSkinsOwned[id] then
		return true
	end
	return def.pass ~= nil and Net.hasPass(profile, def.pass)
end
BoatService.ownsSkin = ownsSkin

local function showSkin(player: Player, profile)
	local b = boats[player]
	if b then
		b.skin = profile.boatSkin
		BoatService.applySkin(b.model, profile.boatSkin)
	end
end

function BoatService.skin(player: Player, action: any, id: any)
	local profile = DataService.get(player)
	if not profile or type(id) ~= "string" then
		return
	end
	local def = Config.BoatSkins.Defs[id]
	if not def then
		return
	end
	local now = os.clock()
	if now - (lastSkin[player] or 0) < Config.BoatSkins.COOLDOWN then
		return
	end
	lastSkin[player] = now
	if not ownsSkin(profile, id) then
		if action ~= "buy" then
			return
		end
		if def.pass then
			return Net.notify(player, def.name .. " comes with the " .. Config.Store.Passes[def.pass].name .. " in the Lagoon Store", GOLD)
		end
		local price = def.price
		if not price then
			return
		end
		if price.gems then
			if not Net.spendGems(profile, price.gems, true) then
				return Net.notify(player, string.format("You need %d Seashells for the %s boat skin", price.gems, def.name), RED)
			end
		else
			if profile.cash < price.cash then
				return Net.notify(player, "You need " .. Format.cash(price.cash) .. " for the " .. def.name .. " boat skin", RED)
			end
			profile.cash -= price.cash
		end
		profile.boatSkinsOwned[id] = true
		Net.notify(player, def.name .. " boat skin unlocked!", GREEN, "big")
	end
	profile.boatSkin = id
	showSkin(player, profile)
	Net.dirty(player)
end

-- new creature parts go on the boat you're sailing right away
CaptainService.BoatChanged:Connect(function(player: Player)
	local b = boats[player]
	local profile = DataService.get(player)
	if b and profile then
		CaptainService.dress(b.model, b.def, b.root.CFrame * CFrame.new(0, -b.def.waterline, 0), profile)
		CaptainService.weld(b.model, b.root, GROUP)
	end
end)

---------------------------------------------------------------------------
-- Boat Workshop: your current boat on the cradle + the sign above it
---------------------------------------------------------------------------
local shown: { [Model]: string } = {} -- plot -> "tier/skin" on display
local plotOf: { [Player]: Model } = {} -- the base each player's boat is on show at

local function workshopOf(plot: Model): Model?
	return plot:FindFirstChild("Treadmill") :: Model?
end

local function signLabel(tm: Instance): TextLabel?
	local face = tm:FindFirstChild("WorkshopSign") :: BasePart?
	if not face then
		return nil
	end
	local gui = face:FindFirstChild("SignGui")
	if not gui then
		local g = Instance.new("SurfaceGui")
		g.Name = "SignGui"
		g.Face = Enum.NormalId.Front
		g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		g.PixelsPerStud = 50
		g.LightInfluence = 0
		local t = Instance.new("TextLabel")
		t.Name = "Text"
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundTransparency = 1
		t.TextColor3 = Color3.fromRGB(25, 120, 125)
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.Parent = g
		g.Parent = face
		gui = g
	end
	return (gui :: Instance):FindFirstChild("Text") :: TextLabel
end

local function showWorkshop(plot: Model, tier: number?, skin: string?, profile: any?)
	local tm = workshopOf(plot)
	if not tm then
		return
	end
	local key = if tier then tier .. "/" .. tostring(skin) else ""
	for _, slot in if profile and profile.kit then CaptainKit.BoatSlots else {} do
		key ..= "/" .. tostring(profile.kit[slot])
	end
	if shown[plot] == key then
		return
	end
	shown[plot] = key
	local old = tm:FindFirstChild("BoatDisplay")
	if old then
		old:Destroy()
	end
	local label = signLabel(tm)
	if label then
		label.Text = if tier then "BOAT WORKSHOP\n" .. string.upper(B.Tiers[tier].name) else "BOAT WORKSHOP"
	end
	local cradle = tm:FindFirstChild("Cradle") :: BasePart?
	if not tier or not cradle then
		return
	end
	local model, def = hullModel(tier)
	model.Name = "BoatDisplay"
	if profile then
		CaptainService.dress(model, def, model:GetPivot(), profile)
	end
	local fit = math.min(1, 10.5 / def.size.Z)
	if fit < 1 then
		model:ScaleTo(fit)
	end
	model:PivotTo(cradle.CFrame)
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
		end
	end
	BoatService.applySkin(model, skin)
	model.Parent = tm
end

---------------------------------------------------------------------------
-- Main loop: boarding, docking, re-seating, speed cap, tier swaps, workshop display
---------------------------------------------------------------------------
local acc = 0
RunService.Heartbeat:Connect(function(dt)
	acc += dt
	if acc < 0.1 then
		return
	end
	acc = 0
	local now = os.clock()
	for _, player in Players:GetPlayers() do
		local profile = DataService.get(player)
		if not profile then
			continue
		end
		local plot = PlotService.getPlot(player)
		if plot then
			plotOf[player] = plot
			showWorkshop(plot, Config.boatTier(profile.speed), profile.boatSkin, profile)
		end
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local b = boats[player]
		if not humanoid or not hrp or humanoid.Health <= 0 or player:GetAttribute("InMiniGame") then
			if b then
				removeBoat(player)
			end
			continue
		end
		if b then
			if not b.root.Parent then
				removeBoat(player)
				continue
			end
			local rp = b.root.Position
			-- a teleport (Home button, portal) drags the seated character and the boat along: let go
			if (rp - b.prevRoot).Magnitude > 120 then
				removeBoat(player)
				continue
			end
			b.prevRoot = rp
			local world = Config.Worlds[Config.worldAtZ(rp.Z)]
			if rp.Z > world.safeZ - B.DOCK then
				dock(player, b)
				continue
			end
			if humanoid.SeatPart ~= b.seat then
				if inSea(hrp.Position) or (hrp.Position - rp).Magnitude < 30 then
					seat(player, b) -- no swimming off in the open sea
				else
					removeBoat(player)
					continue
				end
			end
			-- new hull (Speed passed a tier, or a rebirth reset it): swap in place
			local tier = Config.boatTier(profile.speed)
			if tier ~= b.tier and not ClamService.getCarry(player) then
				local at = CFrame.new(rp.X, rp.Y, rp.Z) * b.root.CFrame.Rotation
				spawnBoat(player, at)
				continue
			end
			-- speed cap: the client drives, but can't go faster than its Speed allows
			local span = now - b.lastT
			if span >= 0.5 then
				local cap = ((player:GetAttribute("WalkSpeed") or 16) :: number) * ((player:GetAttribute("BoatMult") or 1) :: number) -- x Swimming Gear (GearShop)
					* (1 + ((player:GetAttribute("PartsSpeed") or 0) :: number)) -- creature boat parts (CaptainKit)
				local moved = (flat(rp) - flat(b.lastPos)).Magnitude
				-- and stays in the water: under the surface cap, not sunk into the sea floor
				-- (nothing under it = it slipped below the floor: look down from the surface instead)
				-- (in a cave: under its rock roof, and the roof never counts as the floor)
				local subTop = Config.subTopAt(rp.Z)
				local rayTop = subTop + B.SURFACE_GAP + 2
				local fy = floorY(rp.X, rp.Z, math.min(rp.Y + 3, rayTop)) or floorY(rp.X, rp.Z, rayTop)
				local tooHigh = rp.Y > subTop + 4 -- the client dips under a cave mouth at up to 30 studs/s: some slack
				local tooLow = fy ~= nil and rp.Y < fy + B.MIN_CLEAR - 2.5
				if moved / span > cap * 1.35 + 8 then
					b.model:PivotTo(CFrame.new(b.lastPos) * b.root.CFrame.Rotation)
					b.root.AssemblyLinearVelocity = Vector3.zero
				elseif tooHigh or tooLow then
					local y = if tooHigh then subTop else (fy :: number) + B.MIN_CLEAR
					b.model:PivotTo(CFrame.new(rp.X, y, rp.Z) * b.root.CFrame.Rotation)
					b.root.AssemblyLinearVelocity = Vector3.zero
					b.lastPos = Vector3.new(rp.X, y, rp.Z)
				else
					b.lastPos = rp
				end
				b.lastT = now
			end
		elseif inSea(hrp.Position) then
			local look = hrp.CFrame.LookVector
			local yaw = math.atan2(-look.X, -look.Z)
			if Vector3.new(look.X, 0, look.Z).Magnitude < 0.2 then
				yaw = 0
			end
			local p = hrp.Position
			spawnBoat(player, CFrame.new(p.X, BoatService.cruiseY(p.X, p.Z, p.Y), p.Z) * CFrame.Angles(0, yaw, 0))
		end
	end
end)

local function hook(player: Player)
	player.CharacterAdded:Connect(function(character)
		removeBoat(player)
		local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
		if humanoid then
			humanoid.Died:Connect(function()
				removeBoat(player)
			end)
		end
	end)
	player.CharacterRemoving:Connect(function()
		removeBoat(player)
	end)
end
Players.PlayerAdded:Connect(hook)
for _, p in Players:GetPlayers() do
	hook(p)
end

Players.PlayerRemoving:Connect(function(player)
	local plot = plotOf[player]
	plotOf[player] = nil
	removeBoat(player)
	lastSkin[player] = nil
	if plot then
		showWorkshop(plot, nil, nil)
	end
end)

return BoatService
