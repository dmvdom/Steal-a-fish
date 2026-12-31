-- Big Tank look tiers (shared/TankTiers.luau): every few Big Tank levels the tank gets a bigger,
-- fancier dressing around it (plinth, frame, coral, lamps, bubble columns, an upper tank, a dome).
-- The dressing is BigTank.TierDress: the Blender template ServerStorage.TankTiers.TankTier<N> when
-- it is in the place, otherwise built from parts here. It never touches the tank box itself, so the
-- fish bounds, decor, skins (BigTank.applySkin keeps TierDress) and themes keep working.
-- Also builds the Upgrade pad by the tank (plot.TankUpgradePad) that buys the next Big Tank level.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local TankTiers = require(ReplicatedStorage.Shared.TankTiers)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local TankSkinService = require(script.Parent.TankSkinService)

local TankTierService = {}

-- tier space = skin space (see assets/blender/make_tank_skins.py): origin is the plot floor top
-- under the tank centre, plot-space (0, 0.8, 34.75). Front glass z -8.25 faces -Z.
local TANK_Z = 34.75
local X1, ZF, ZB = 25, -8.25, 8.25
local SAND, TOP = 3.45, 21.45
-- the dressing stays inside x -32..32 (hatchery rows start at 33) and z >= -15.75 (Workshop ends there)
local PAD_POS = Vector3.new(-17, 0, -12.5) -- tier space: in front of the tank, left of the Workshop

local function rgb(t: { number }): Color3
	return Color3.fromRGB(t[1], t[2], t[3])
end

---------------------------------------------------------------------------
-- part-built dressing (fallback for the Blender templates)
---------------------------------------------------------------------------
local GOLD = Color3.fromRGB(255, 200, 70)
local PLINTH = {
	Color3.fromRGB(225, 205, 160),
	Color3.fromRGB(225, 205, 160),
	Color3.fromRGB(200, 205, 210),
	Color3.fromRGB(240, 238, 230),
	Color3.fromRGB(55, 50, 80),
	Color3.fromRGB(30, 60, 110),
}

local function builder(m: Model)
	local function part(name: string, size: Vector3, cf: CFrame | Vector3, color: Color3, props: { [string]: any }?): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Size = size
		p.CFrame = if typeof(cf) == "Vector3" then CFrame.new(cf) else cf
		p.Color = color
		p.Anchored = true
		p.CanTouch = false
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		for k, v in props or {} do
			(p :: any)[k] = v
		end
		p.Parent = m
		return p
	end
	return part
end

local function buildParts(tier: number, glow: Color3): Model
	local m = Instance.new("Model")
	local part = builder(m)
	local deco = { CanCollide = false, CanQuery = false }

	-- plinth: a platform under the stand that grows each tier
	if tier >= 2 then
		local w, zFront, zBack = 52 + tier * 2, -(9.25 + tier), 9.75
		local d, zc = zBack - zFront, (zBack + zFront) / 2
		local mat = if tier >= 4 then Enum.Material.Marble else Enum.Material.Slate
		part("TierPlinth", Vector3.new(w, 0.6, d), Vector3.new(0, 0.3, zc), PLINTH[tier], { Material = mat })
		part("TierPlinthTrim", Vector3.new(w + 0.8, 0.35, d + 0.8), Vector3.new(0, 0.17, zc), if tier >= 4 then GOLD else glow, { Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
	end

	-- tier 2: rope trim, coral at the front corners, a lantern on top
	if tier >= 2 then
		part("Rope", Vector3.new(51, 0.55, 0.55), CFrame.new(0, TOP + 0.3, ZF - 0.95) * CFrame.Angles(0, 0, math.rad(90)) * CFrame.Angles(0, 0, math.rad(-90)), Color3.fromRGB(205, 170, 110), { Shape = Enum.PartType.Cylinder, Material = Enum.Material.Fabric, CanCollide = false, CanQuery = false })
		local corals = { Color3.fromRGB(255, 110, 150), Color3.fromRGB(255, 160, 70), Color3.fromRGB(180, 110, 255) }
		for _, sx in { -1, 1 } do
			for k = 1, 3 + tier do
				local a = k * 1.9
				local r = 1.6 + (k % 3) * 0.9
				local pos = Vector3.new(sx * (28 + math.cos(a) * 1.8), 0.6 + r * 0.45 + (k % 2) * 1.2, -10 + math.sin(a) * 2)
				part("Coral", Vector3.new(r, r * 1.2, r), pos, corals[(k % 3) + 1], { Shape = Enum.PartType.Ball, Material = Enum.Material.Pebble, CanCollide = false, CanQuery = false })
			end
		end
		-- lantern posts at the front corners
		for _, sx in { -1, 1 } do
			part("LampPost", Vector3.new(0.7, 9, 0.7), Vector3.new(sx * 31, 5.1, -13.5), Color3.fromRGB(90, 70, 50), { Material = Enum.Material.Wood })
			part("LampCage", Vector3.new(2.2, 0.35, 2.2), Vector3.new(sx * 31, 9.6, -13.5), Color3.fromRGB(60, 50, 40), deco)
			part("Lamp", Vector3.new(1.6, 2, 1.6), Vector3.new(sx * 31, 10.8, -13.5), glow, { Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
			part("LampCage", Vector3.new(2.2, 0.35, 2.2), Vector3.new(sx * 31, 12, -13.5), Color3.fromRGB(60, 50, 40), deco)
		end
	end

	-- tier 3: stone corner towers and two bubble columns
	if tier >= 3 then
		local stone = if tier >= 5 then Color3.fromRGB(70, 65, 100) else Color3.fromRGB(150, 150, 160)
		for _, sx in { -1, 1 } do
			for _, z in { ZF, ZB } do
				for s = 0, 3 do
					local h = (TOP + 1.5) / 4
					part("Tower", Vector3.new(3 - (s % 2) * 0.3, h - 0.1, 3 - (s % 2) * 0.3), Vector3.new(sx * X1, 0.4 + h * (s + 0.5), z), stone:Lerp(Color3.new(1, 1, 1), (s % 2) * 0.08), { Material = Enum.Material.Slate })
				end
				part("TowerCap", Vector3.new(3.6, 0.8, 3.6), Vector3.new(sx * X1, TOP + 2.3, z), if tier >= 4 then GOLD else stone, { Material = if tier >= 4 then Enum.Material.Foil else Enum.Material.Slate })
			end
			local colX, colZ = sx * 29, -4
			part("BubbleBase", Vector3.new(3.2, 1, 3.2), Vector3.new(colX, 0.9, colZ), stone, { Material = Enum.Material.Slate })
			part("BubbleTube", Vector3.new(TOP - 1, 2.4, 2.4), CFrame.new(colX, 1.4 + (TOP - 1) / 2, colZ) * CFrame.Angles(0, 0, math.rad(90)), Color3.fromRGB(160, 225, 255), { Shape = Enum.PartType.Cylinder, Material = Enum.Material.Glass, Transparency = 0.55, CastShadow = false, CanQuery = false })
			part("BubbleCap", Vector3.new(3.2, 0.8, 3.2), Vector3.new(colX, TOP + 0.8, colZ), if tier >= 4 then GOLD else stone, deco)
		end
	end

	-- tier 4: gold trim, a second glass tank on top, spotlights
	if tier >= 4 then
		part("GoldTrim", Vector3.new(52, 0.45, 1.7), Vector3.new(0, TOP + 1.1, ZF), GOLD, { Material = Enum.Material.Foil, CanCollide = false, CanQuery = false })
		local ux, uy, uz, uh = 14, TOP + 0.5, 2.5, 7
		part("UpperBase", Vector3.new(ux * 2 + 1.6, 0.6, 10.6), Vector3.new(0, uy + 0.3, uz), GOLD, { Material = Enum.Material.Foil })
		part("Glass", Vector3.new(ux * 2, uh, 9), Vector3.new(0, uy + 0.6 + uh / 2, uz), Color3.fromRGB(160, 225, 255), { Material = Enum.Material.Glass, Transparency = 0.6, CastShadow = false, CanQuery = false })
		part("UpperWater", Vector3.new(ux * 2 - 0.6, uh - 0.8, 8.4), Vector3.new(0, uy + 0.6 + uh / 2 - 0.3, uz), Color3.fromRGB(70, 180, 235), { Transparency = 0.82, CanCollide = false, CanQuery = false })
		for _, sx in { -1, 1 } do
			for _, dz in { -4.5, 4.5 } do
				part("UpperPillar", Vector3.new(0.8, uh + 0.6, 0.8), Vector3.new(sx * ux, uy + 0.6 + uh / 2, uz + dz), GOLD, { Material = Enum.Material.Foil, CanCollide = false })
			end
		end
		part("UpperRim", Vector3.new(ux * 2 + 0.8, 0.6, 9.8), Vector3.new(0, uy + 0.6 + uh + 0.3, uz), GOLD, { Material = Enum.Material.Foil, CanCollide = false })
		for _, sx in { -1, 1 } do
			for _, z in { -6.5 } do
				part("SpotPost", Vector3.new(0.7, 8, 0.7), Vector3.new(sx * 31, 4.4, z), Color3.fromRGB(60, 60, 70), deco)
				local look = CFrame.lookAt(Vector3.new(sx * 31, 8.8, z), Vector3.new(0, 10, 0))
				part("Spot", Vector3.new(1.4, 1.4, 1.8), look, glow, { Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
			end
		end
	end

	-- tier 5: glowing frame strips, jellyfish lamps, light rays
	if tier >= 5 then
		for _, sx in { -1, 1 } do
			part("Glow", Vector3.new(0.35, TOP - SAND + 1, 0.35), Vector3.new(sx * (X1 - 0.9), SAND + (TOP - SAND) / 2, ZF - 0.85), glow, { Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
			for _, z in { -9, 3 } do
				local base = Vector3.new(sx * 31, 0, z)
				part("JellyPost", Vector3.new(0.5, 11, 0.5), base + Vector3.new(0, 5.9, 0), Color3.fromRGB(50, 45, 70), deco)
				part("JellyGlow", Vector3.new(3.2, 2.2, 3.2), base + Vector3.new(0, 12.4, 0), glow, { Shape = Enum.PartType.Ball, Material = Enum.Material.Neon, Transparency = 0.25, CanCollide = false, CanQuery = false })
				for k = 0, 3 do
					local a = k * math.pi / 2
					part("JellyTentacle", Vector3.new(0.25, 2.4, 0.25), base + Vector3.new(math.cos(a) * 0.9, 10.3, math.sin(a) * 0.9), glow, { Material = Enum.Material.Neon, Transparency = 0.4, CanCollide = false, CanQuery = false })
				end
			end
		end
		part("Glow", Vector3.new(51, 0.3, 0.3), Vector3.new(0, SAND - 0.2, ZF - 0.9), glow, { Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
		for k = -1, 1 do
			part("Ray", Vector3.new(4, 26, 0.2), CFrame.new(k * 15, TOP + 6, ZF - 4) * CFrame.Angles(math.rad(-15), 0, math.rad(k * 12)), glow, { Material = Enum.Material.Neon, Transparency = 0.9, CastShadow = false, CanCollide = false, CanQuery = false })
		end
	end

	-- tier 6: glass dome over the upper tank, a glowing ring, a crown arch over the header
	if tier >= 6 then
		local dome = part("Glass", Vector3.new(34, 18, 14), Vector3.new(0, TOP + 5.5, 2.5), Color3.fromRGB(170, 235, 255), { Material = Enum.Material.Glass, Transparency = 0.72, CastShadow = false, CanCollide = false, CanQuery = false })
		local mesh = Instance.new("SpecialMesh")
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = dome
		for k = 0, 23 do
			local a = k / 24 * math.pi * 2
			part("RingGlow", Vector3.new(1.6, 0.5, 0.8), CFrame.new(math.cos(a) * 17.3, TOP + 1.3, 2.5 + math.sin(a) * 7.3) * CFrame.Angles(0, -a, 0), glow, { Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
		end
		-- crown arch above the header sign
		local hy = TOP + 6.2
		for k = 0, 12 do
			local a = math.pi * k / 12
			part("Crown", Vector3.new(1.2, 1.2, 1), CFrame.new(math.cos(a) * 16, hy + math.sin(a) * 6, ZF - 0.6) * CFrame.Angles(0, 0, a), GOLD, { Material = Enum.Material.Foil, CanCollide = false, CanQuery = false })
		end
		for k = -2, 2 do
			part("CrownSpike", Vector3.new(0.8, 2.4, 0.8), Vector3.new(k * 6, hy + 6.8 - math.abs(k) * 1.6, ZF - 0.6), GOLD, { Material = Enum.Material.Foil, CanCollide = false, CanQuery = false })
			part("CrownGem", Vector3.new(1, 1, 1), Vector3.new(k * 6, hy + 8.4 - math.abs(k) * 1.6, ZF - 0.6), glow, { Shape = Enum.PartType.Ball, Material = Enum.Material.Neon, CanCollide = false, CanQuery = false })
		end
	end
	return m
end

---------------------------------------------------------------------------
-- effects added to both the template and the part-built version
---------------------------------------------------------------------------
-- The lamps of one kind are one mesh, so their light shines from the middle of the water, right on the fish:
-- keep them soft (1.6 and 2 burned the whole tank white at night).
local LAMP, SPOT = 0.3, 0.4

local function addEffects(m: Model, glow: Color3)
	local lit = 0
	for _, p in m:GetDescendants() do
		if not p:IsA("BasePart") then
			continue
		end
		p.Anchored = true
		p.CanTouch = false
		if p.Name == "BubbleBase" then
			local e = Instance.new("ParticleEmitter")
			e.Color = ColorSequence.new(Color3.fromRGB(220, 245, 255))
			e.Transparency = NumberSequence.new(0.2, 0.9)
			e.Size = NumberSequence.new(0.35, 0.6)
			e.Lifetime = NumberRange.new(4, 4.6)
			e.Speed = NumberRange.new(4, 5)
			e.SpreadAngle = Vector2.new(4, 4)
			e.Rate = 8
			e.EmissionDirection = Enum.NormalId.Top
			e.Parent = p
		elseif (p.Name == "Lamp" or p.Name == "JellyGlow") and lit < 6 then
			lit += 1
			local l = Instance.new("PointLight")
			l.Color = glow
			l.Range = 14
			l.Brightness = LAMP
			l.Parent = p
		elseif p.Name == "Spot" then
			local l = Instance.new("SpotLight")
			l.Color = glow
			l.Range = 40
			l.Angle = 40
			l.Brightness = SPOT
			l.Face = Enum.NormalId.Front
			l.Parent = p
		elseif p.Name == "CrownGem" and not m:FindFirstChildWhichIsA("Sparkles", true) then
			local s = Instance.new("Sparkles")
			s.SparkleColor = glow
			s.Parent = p
		end
	end
end

local GLOW_NAMES = { Lamp = true, Spot = true, JellyGlow = true, JellyTentacle = true, RingGlow = true, CrownGem = true, Glow = true }

local function makeDress(tier: number, accent: Color3): Model?
	if tier <= 1 then
		return nil
	end
	local glow = rgb(TankTiers.list[tier].color)
	local folder = ServerStorage:FindFirstChild("TankTiers")
	local tpl = folder and folder:FindFirstChild("TankTier" .. tier)
	local m: Model
	if tpl then
		m = (tpl :: Model):Clone()
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				if p:GetAttribute("Accent") then
					p.Color = accent
				elseif p:GetAttribute("Glow") or GLOW_NAMES[p.Name] then
					p.Color = glow
					p.Material = Enum.Material.Neon
				end
			end
		end
	else
		m = buildParts(tier, glow)
		m.WorldPivot = CFrame.new()
	end
	m.Name = "TierDress"
	m:SetAttribute("Tier", tier)
	addEffects(m, glow)
	return m
end

---------------------------------------------------------------------------
-- apply to a plot
---------------------------------------------------------------------------
local function originOf(plot: Model): CFrame?
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return nil
	end
	return CFrame.new(floor.Position.X, floor.Position.Y + floor.Size.Y / 2, floor.Position.Z + TANK_Z)
end

local function accentOf(plot: Model): Color3
	local tanks = plot:FindFirstChild("Tanks")
	local trim = tanks and tanks:FindFirstChild("BaseTrim", true) :: BasePart?
	return if trim then trim.Color else Color3.fromRGB(60, 150, 255)
end

-- the grow-in pop when a player reaches a new tier
local function celebrate(dress: Model, origin: CFrame, glow: Color3)
	task.spawn(function()
		dress:ScaleTo(0.85)
		dress:PivotTo(origin)
		for k = 1, 12 do
			task.wait(0.03)
			if not dress.Parent then
				return
			end
			local t = k / 12
			dress:ScaleTo(0.85 + 0.15 * (1 - (1 - t) ^ 3) + math.sin(t * math.pi) * 0.04)
			dress:PivotTo(origin)
		end
		dress:ScaleTo(1)
		dress:PivotTo(origin)
	end)
	local burst = Instance.new("Part")
	burst.Name = "TierBurst"
	burst.Anchored, burst.CanCollide, burst.CanQuery, burst.CanTouch = true, false, false, false
	burst.Transparency = 1
	burst.Size = Vector3.new(50, 18, 16)
	burst.CFrame = origin * CFrame.new(0, 12, 0)
	local e = Instance.new("ParticleEmitter")
	e.Color = ColorSequence.new(glow, Color3.new(1, 1, 1))
	e.LightEmission = 1
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.6), NumberSequenceKeypoint.new(1, 0) })
	e.Lifetime = NumberRange.new(1, 2)
	e.Speed = NumberRange.new(6, 12)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Rate = 0
	e.Parent = burst
	burst.Parent = workspace
	e:Emit(120)
	game:GetService("Debris"):AddItem(burst, 3)
end

-- Sets the Big Tank look of `plot` to `tier`. Returns true if it changed.
function TankTierService.apply(plot: Model, tier: number, owner: Player?, celebrateIt: boolean?): boolean
	local tank = plot:FindFirstChild("BigTank") :: Model?
	local origin = originOf(plot)
	if not tank or not origin then
		return false
	end
	if (tank:GetAttribute("Tier") or 1) == tier and (tier <= 1 or tank:FindFirstChild("TierDress")) then
		return false
	end
	local old = tank:FindFirstChild("TierDress")
	if old then
		old:Destroy()
	end
	tank:SetAttribute("Tier", tier)
	local dress = makeDress(tier, accentOf(plot))
	if dress then
		dress:PivotTo(origin)
		dress.Parent = tank
		if celebrateIt then
			celebrate(dress, origin, rgb(TankTiers.list[tier].color))
		end
	end
	if owner then
		-- the new panes need the bought skin's glass and the fish theme again
		pcall(TankSkinService.refresh, owner)
	else
		tank:SetAttribute("FishTheme", nil)
	end
	return true
end

---------------------------------------------------------------------------
-- Upgrade pad by the tank
---------------------------------------------------------------------------
local function ensurePad(plot: Model): (BasePart?, TextLabel?)
	local pad = plot:FindFirstChild("TankUpgradePad") :: BasePart?
	if pad then
		local gui = pad:FindFirstChild("PadGui")
		return pad, gui and gui:FindFirstChild("Text", true) :: TextLabel?
	end
	local origin = originOf(plot)
	if not origin then
		return nil, nil
	end
	local p = Instance.new("Part")
	p.Name = "TankUpgradePad"
	p.Shape = Enum.PartType.Cylinder
	p.Size = Vector3.new(0.5, 6, 6)
	p.CFrame = origin * CFrame.new(PAD_POS + Vector3.new(0, 0.65, 0)) * CFrame.Angles(0, 0, math.rad(90))
	p.Color = Color3.fromRGB(80, 200, 255)
	p.Material = Enum.Material.Neon
	p.Anchored, p.CanCollide, p.CanTouch = true, false, false
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	local ring = Instance.new("Part")
	ring.Name = "PadRim"
	ring.Shape = Enum.PartType.Cylinder
	ring.Size = Vector3.new(0.4, 7, 7)
	ring.CFrame = p.CFrame * CFrame.new(-0.1, 0, 0)
	ring.Color = Color3.fromRGB(255, 200, 70)
	ring.Material = Enum.Material.Foil
	ring.Anchored, ring.CanCollide, ring.CanTouch, ring.CanQuery = true, true, false, false
	ring.Parent = p
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "UpgradePrompt"
	prompt.ActionText = "Upgrade Big Tank"
	prompt.ObjectText = "Big Tank"
	prompt.HoldDuration = 0.4
	prompt.MaxActivationDistance = 10
	prompt.RequiresLineOfSight = false
	prompt.Parent = p
	local gui = Instance.new("BillboardGui")
	gui.Name = "PadGui"
	gui.Size = UDim2.fromOffset(230, 92)
	gui.StudsOffsetWorldSpace = Vector3.new(0, 6.5, 0)
	gui.MaxDistance = 70
	local frame = Instance.new("Frame")
	frame.Size = UDim2.fromScale(1, 1)
	frame.BackgroundColor3 = Color3.fromRGB(15, 30, 55)
	frame.BackgroundTransparency = 0.2
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 14)
	corner.Parent = frame
	local stroke = Instance.new("UIStroke")
	stroke.Color = Color3.fromRGB(255, 200, 70)
	stroke.Thickness = 2
	stroke.Parent = frame
	local label = Instance.new("TextLabel")
	label.Name = "Text"
	label.BackgroundTransparency = 1
	label.Size = UDim2.new(1, -16, 1, -10)
	label.Position = UDim2.fromOffset(8, 5)
	label.Font = Enum.Font.FredokaOne
	label.TextScaled = true
	label.RichText = true
	label.TextColor3 = Color3.new(1, 1, 1)
	label.Text = "BIG TANK UPGRADE"
	label.Parent = frame
	frame.Parent = gui
	gui.Parent = p
	p.Parent = plot
	prompt.Triggered:Connect(function(player)
		if PlotService.getPlot(player) == plot then
			PlotService.upgrade(player, "tank")
		else
			Net.notify(player, "That's not your Big Tank!", Color3.fromRGB(255, 120, 90))
		end
	end)
	return p, label
end

local function padText(level: number?): string
	if not level then
		return "<b>BIG TANK UPGRADE</b>\nClaim this base first"
	end
	local cur = TankTiers.list[TankTiers.of(level)]
	if level >= Config.BIG_TANK_MAX_LEVEL then
		return string.format("<b>%s</b>\nLv %d  MAXED", string.upper(cur.name), level)
	end
	local nxt = TankTiers.next(level)
	local goal = if nxt then string.format("\nNext look: %s (Lv %d)", nxt.name, nxt.from) else ""
	return string.format("<b>%s  Lv %d</b>\n+3 slots: <font color=\"#FFD24A\">%s</font>%s", string.upper(cur.name), level, Format.cash(Config.bigTankCost(level)), goal)
end

---------------------------------------------------------------------------
-- keep every plot in step with its owner's level (cheap 1 s poll; upgrades call sync directly)
---------------------------------------------------------------------------
local plotOfPlayer: { [Player]: Model } = {}
local shownLevel: { [Model]: number } = {}

function TankTierService.sync(player: Player, celebrateIt: boolean?)
	local plot = PlotService.getPlot(player)
	local profile = DataService.get(player)
	local prev = plotOfPlayer[player]
	if prev and prev ~= plot then
		TankTierService.apply(prev, 1, nil)
		local _, label = ensurePad(prev)
		if label then
			label.Text = padText(nil)
		end
		shownLevel[prev] = nil
	end
	plotOfPlayer[player] = plot
	if not plot or not profile then
		return
	end
	local level = profile.bigTankLevel
	local wasLevel = shownLevel[plot]
	TankTierService.apply(plot, TankTiers.of(level), player, celebrateIt or (wasLevel ~= nil and TankTiers.of(wasLevel) < TankTiers.of(level)))
	if wasLevel ~= nil and TankTiers.of(wasLevel) < TankTiers.of(level) then
		local def = TankTiers.list[TankTiers.of(level)]
		Net.notify(player, "New Big Tank look: " .. def.name .. "!", rgb(def.color), "big")
	end
	if wasLevel ~= level then
		shownLevel[plot] = level
		local _, label = ensurePad(plot)
		if label then
			label.Text = padText(level)
		end
	end
end

Players.PlayerRemoving:Connect(function(player)
	local plot = plotOfPlayer[player]
	plotOfPlayer[player] = nil
	if plot then
		shownLevel[plot] = nil
		TankTierService.apply(plot, 1, nil)
		local _, label = ensurePad(plot)
		if label then
			label.Text = padText(nil)
		end
	end
end)

task.spawn(function()
	while true do
		task.wait(1)
		for _, player in Players:GetPlayers() do
			local ok, err = pcall(TankTierService.sync, player)
			if not ok then
				warn("[TankTiers]", err)
			end
		end
	end
end)

return TankTierService
