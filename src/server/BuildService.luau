-- Tycoon base building (shared/BuildPath): glowing pads on the deck sell the next pieces of the
-- aquarium; stepping on one buys it and the piece builds itself in (client/BuildView animates it).
-- Pieces go in plot.Build.<id>, pads in plot.BuildPads. The server decides everything: only the
-- owner can buy, only pieces on offer, and only with enough cash. Kept through rebirths.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local BuildPath = require(ReplicatedStorage.Shared.BuildPath)
local FishBuilder = require(ReplicatedStorage.Shared.FishBuilder)
local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local Util = require(script.Parent.Map.Util)
local P, D = Util.P, Util.D

local BuildService = {}

local rgb = Color3.fromRGB
local WOOD, DARKWOOD = rgb(190, 140, 90), rgb(130, 90, 55)
local BAMBOO, THATCH = rgb(215, 185, 110), rgb(205, 170, 95)
local GOLD, PEARL = rgb(255, 200, 70), rgb(250, 240, 230)
local WALLS = { { -45, 45, 45, 45 }, { -45, -45, -45, 45 }, { 45, -45, 45, 45 }, { -45, -45, -15, -45 }, { 15, -45, 45, -45 } }

local shown: { [Player]: Model } = {} -- the plot each player's build stands on
local lastBuy: { [Player]: number } = {}
local lastPoor: { [Player]: number } = {}

local function deckOf(plot: Model): CFrame
	local floor = plot:FindFirstChild("Floor") :: BasePart
	return CFrame.new(floor.Position + Vector3.new(0, floor.Size.Y / 2, 0))
end

local function accentOf(plot: Model): Color3
	local tanks = plot:FindFirstChild("Tanks")
	local trim = tanks and tanks:FindFirstChild("BaseTrim", true) :: BasePart?
	return if trim then trim.Color else rgb(60, 150, 255)
end

local function folderOf(plot: Model, name: string): Folder
	return (plot:FindFirstChild(name) or Util.folder(name, plot)) :: Folder
end

---------------------------------------------------------------------------
-- Kit models
---------------------------------------------------------------------------
local function template(kit: string, model: string): Model?
	local f = ServerStorage:FindFirstChild(kit) or ReplicatedStorage:FindFirstChild(kit)
	return f and f:FindFirstChild(model) :: Model?
end

local function biggestPart(m: Model): BasePart?
	local best, size = nil, 0
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") and p.Size.Magnitude > size then
			best, size = p, p.Size.Magnitude
		end
	end
	return best
end

local function placeKit(parent: Instance, deck: CFrame, e: any, accent: Color3)
	local tpl = template(e.kit, e.model)
	if not tpl then
		warn("[BuildService] missing model", e.kit, e.model)
		return
	end
	local m = tpl:Clone()
	for _, name in e.drop or {} do
		local part = m:FindFirstChild(name)
		if part then
			part:Destroy()
		end
	end
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide, p.CanTouch, p.CanQuery = false, false, false
			if p:GetAttribute("Accent") then
				p.Color = accent
			end
			local c = e.c and e.c[p.Name]
			if c then
				p.Color = rgb(c[1], c[2], c[3])
			end
			if e.neon and table.find(e.neon, p.Name) then
				p.Material = Enum.Material.Neon
			end
		end
	end
	if e.s and e.s ~= 1 then
		m:ScaleTo(m:GetScale() * e.s)
	end
	m:PivotTo(deck * CFrame.new(e.x, e.y, e.z) * CFrame.Angles(0, math.rad(e.yaw or 0), 0) * CFrame.Angles(math.rad(e.pitch or 0), 0, math.rad(e.roll or 0)))
	local body = biggestPart(m)
	if body and e.glow then
		local l = Instance.new("PointLight")
		l.Color = rgb(e.glow[1], e.glow[2], e.glow[3])
		l.Range = math.clamp(8 * (e.s or 1) + 6, 10, 40)
		l.Brightness = e.bright or 0.35 -- soft: about 30 of them overlap, and client/Sky nearly doubles them at night
		l.Shadows = false
		l.Parent = body
	end
	if e.fx == "smoke" then
		local cf, size = m:GetBoundingBox()
		local top = D({ Name = "Smoke", Size = Vector3.new(size.X * 0.15, 0.4, size.Z * 0.15), Position = cf.Position + Vector3.new(0, size.Y / 2 - 0.5, 0), Transparency = 1, CanQuery = false, CanTouch = false, Parent = m })
		local s = Instance.new("ParticleEmitter")
		s.Texture = "rbxasset://textures/particles/smoke_main.dds"
		s.Color = ColorSequence.new(rgb(255, 130, 60), rgb(90, 80, 95))
		s.Size = NumberSequence.new(1.2 * (e.s or 1), 3.4 * (e.s or 1))
		s.Transparency = NumberSequence.new(0.35, 1)
		s.Lifetime = NumberRange.new(3, 5)
		s.Speed = NumberRange.new(3 + (e.s or 1), 5 + (e.s or 1))
		s.SpreadAngle = Vector2.new(12, 12)
		s.LightEmission = 0.3
		s.Rate = 5
		s.Parent = top
	end
	if e.bob then
		CollectionService:AddTag(m, "BuildBob")
	end
	m.Parent = parent
end

---------------------------------------------------------------------------
-- Pieces built from parts. Each gets (model, deck CFrame, accent, what's owned).
---------------------------------------------------------------------------
local Make: { [string]: (Model, CFrame, Color3, any, Model) -> () } = {}

Make.none = function() end -- only restyles other pieces (BuildPath `redo`)

Make.fence = function(m, deck, accent, own)
	local gold, crystal = own.GoldFence, own.CrystalPosts
	for _, w in WALLS do
		local x0, z0, x1, z1 = w[1], w[2], w[3], w[4]
		local len = math.max(math.abs(x1 - x0), math.abs(z1 - z0))
		local alongX = x1 ~= x0
		local mid = Vector3.new((x0 + x1) / 2, 0, (z0 + z1) / 2)
		for _, ry in { 1.4, 3.4 } do
			D({ Name = "Rail", Size = if alongX then Vector3.new(len, 0.6, 0.6) else Vector3.new(0.6, 0.6, len), CFrame = deck * CFrame.new(mid + Vector3.new(0, ry, 0)), Color = if gold then GOLD else BAMBOO, Material = if gold then Enum.Material.Foil else Enum.Material.Wood, Parent = m })
		end
		local n = math.floor(len / 6)
		for k = 0, n do
			local at = deck * CFrame.new(x0 + (x1 - x0) * k / n, 0, z0 + (z1 - z0) * k / n)
			D({ Name = "Post", Size = Vector3.new(1.2, 5.6, 1.2), CFrame = at * CFrame.new(0, 2, 0), Color = if gold then PEARL else DARKWOOD, Material = if gold then Enum.Material.Marble else Enum.Material.Wood, Parent = m })
			if crystal then
				D({ Name = "PostCrystal", Size = Vector3.new(1, 2.2, 1), CFrame = at * CFrame.new(0, 5.9, 0) * CFrame.Angles(0, math.rad(45), 0), Color = if k % 2 == 0 then rgb(120, 220, 255) else rgb(185, 130, 255), Material = Enum.Material.Neon, Parent = m })
				D({ Name = "CrystalFoot", Size = Vector3.new(1.5, 0.4, 1.5), CFrame = at * CFrame.new(0, 4.9, 0), Color = if gold then GOLD else accent, Parent = m })
			else
				D({ Name = "PostCap", Size = Vector3.new(1.4, 0.6, 1.4), CFrame = at * CFrame.new(0, 5.1, 0), Color = if gold then GOLD else accent, Parent = m })
			end
		end
		P({ Name = "Wall", Size = if alongX then Vector3.new(len, 6, 0.4) else Vector3.new(0.4, 6, len), CFrame = deck * CFrame.new(mid + Vector3.new(0, 2.2, 0)), Transparency = 1, Parent = m })
	end
end

Make.gate = function(m, deck, accent)
	for _, sx in { -1, 1 } do
		for s = 0, 5 do
			P({ Name = "Pillar", Size = Vector3.new(3, 3.6, 3), CFrame = deck * CFrame.new(sx * 16.5, 1 + s * 3.6, -45), Color = if s % 2 == 0 then BAMBOO else accent, Material = Enum.Material.Wood, Parent = m })
		end
		local flame = D({ Name = "Torch", Size = Vector3.new(1.6, 1.6, 1.6), CFrame = deck * CFrame.new(sx * 16.5, 22.2, -45), Color = rgb(255, 150, 40), Material = Enum.Material.Neon, Parent = m })
		local fire = Instance.new("Fire")
		fire.Size, fire.Heat = 3, 6
		fire.Parent = flame
	end
	P({ Name = "ArchBeam", Size = Vector3.new(38, 3, 3.5), CFrame = deck * CFrame.new(0, 21.2, -45), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = m })
	for k = -3, 3 do
		D({ Class = "WedgePart", Name = "Thatch", Size = Vector3.new(5.4, 2.5, 3), CFrame = deck * CFrame.new(k * 5.4, 23.9, -46), Color = THATCH, Material = Enum.Material.Grass, Parent = m })
	end
end

-- striped roof over one hatchery row (tanks at x +-37, z -28..32; the tallest reach y 14)
local function awning(m: Model, deck: CFrame, accent: Color3, own: any, side: number)
	local gold = own.GoldRoofs
	local X, Z0, Z1 = side * 37.2, -34.5, 38.5
	for k = 0, 3 do
		local z = Z0 + 1 + (Z1 - Z0 - 2) * k / 3
		for _, dx in { -6.7, 6.7 } do
			D({ Name = "AwningPost", Size = Vector3.new(0.8, 16.5, 0.8), CFrame = deck * CFrame.new(X + dx, 8.25, z), Color = if gold then GOLD else DARKWOOD, Material = if gold then Enum.Material.Foil else Enum.Material.Wood, Parent = m })
		end
	end
	local n = 12
	local step = (Z1 - Z0) / n
	for k = 0, n - 1 do
		local z = Z0 + (k + 0.5) * step
		local col = if k % 2 == 0 then (if gold then GOLD else accent) else PEARL
		for _, dx in { -1, 1 } do
			local cf = deck * CFrame.new(X + dx * 3.8, 17.6, z) * CFrame.Angles(0, 0, math.rad(-dx * 16))
			D({ Name = "Awning", Size = Vector3.new(8.2, 0.4, step), CFrame = cf, Color = col, Material = if gold then Enum.Material.Foil else Enum.Material.Fabric, CanQuery = false, CastShadow = true, Parent = m })
			D({ Name = "Valance", Size = Vector3.new(0.3, 1.3, step * 0.86), CFrame = deck * CFrame.new(X + dx * 7.7, 15.9, z), Color = col, Material = if gold then Enum.Material.Foil else Enum.Material.Fabric, CanQuery = false, Parent = m })
		end
	end
	D({ Name = "Ridge", Size = Vector3.new(0.9, 0.9, Z1 - Z0 + 1), CFrame = deck * CFrame.new(X, 18.8, (Z0 + Z1) / 2), Color = if gold then PEARL else DARKWOOD, Material = if gold then Enum.Material.Marble else Enum.Material.Wood, Parent = m })
end
Make.awningL = function(m, deck, accent, own)
	awning(m, deck, accent, own, -1)
end
Make.awningR = function(m, deck, accent, own)
	awning(m, deck, accent, own, 1)
end

Make.path = function(m, deck, accent)
	-- pearl slabs from the gate to the spawn (the collect pad sits on them), lamps along the edge
	for k = 0, 8 do
		local z = -43.5 + k * 3.6
		D({ Name = "Slab", Size = Vector3.new(10 - (k % 2) * 1.6, 0.16, 3.2), CFrame = deck * CFrame.new(0, 0.08, z), Color = if k % 2 == 0 then PEARL else rgb(255, 205, 190), Material = Enum.Material.Marble, Parent = m })
	end
	for _, z in { -42, -22, -13 } do
		for _, sx in { -1, 1 } do
			placeKit(m, deck, { kit = "DecorTemplates", model = "DecorPearlLamp", x = sx * 6.4, y = 0, z = z, s = 1.2, glow = { 255, 235, 220 } }, accent)
		end
	end
end

-- glowing inlay lines on the deck; CrystalFloor and PearlFloor also restyle plot.Floor (see floorLook)
local function inlay(m: Model, deck: CFrame, color: Color3, mat: Enum.Material)
	for _, x in { -31.5, 31.5 } do
		D({ Name = "Inlay", Size = Vector3.new(0.5, 0.12, 80), CFrame = deck * CFrame.new(x, 0.06, -4), Color = color, Material = mat, Parent = m })
	end
	for _, z in { -43.6, 25 } do
		D({ Name = "Inlay", Size = Vector3.new(63, 0.12, 0.5), CFrame = deck * CFrame.new(0, 0.06, z), Color = color, Material = mat, Parent = m })
	end
	for _, x in { -18.5, 18.5 } do
		D({ Name = "Inlay", Size = Vector3.new(0.35, 0.12, 40), CFrame = deck * CFrame.new(x, 0.06, -3), Color = color, Material = mat, Parent = m })
	end
end
Make.crystalFloor = function(m, deck)
	inlay(m, deck, rgb(120, 225, 255), Enum.Material.Neon)
end
Make.pearlFloor = function(m, deck)
	inlay(m, deck * CFrame.new(0, 0.03, 0), GOLD, Enum.Material.Foil)
end

Make.beams = function(m, deck, accent)
	for _, c in { { -45, -45 }, { 45, -45 }, { -45, 45 }, { 45, 45 } } do
		D({ Name = "Beam", Shape = Enum.PartType.Cylinder, Size = Vector3.new(170, 1.6, 1.6), CFrame = deck * CFrame.new(c[1], 91, c[2]) * CFrame.Angles(0, 0, math.pi / 2), Color = accent:Lerp(Color3.new(1, 1, 1), 0.35), Material = Enum.Material.Neon, Transparency = 0.62, CanQuery = false, CanTouch = false, Parent = m })
	end
end

Make.whale = function(m, deck)
	-- a giant star whale that circles over the palace (client/BuildView flies it)
	local spec = Config.FishByName["Big Bang Whale"]
	local whale = FishBuilder.build(spec.name, "Normal")
	local _, size = whale:GetBoundingBox()
	whale:ScaleTo(whale:GetScale() * 34 / math.max(size.X, size.Y, size.Z))
	whale.Name = "Whale"
	local centre = deck * CFrame.new(0, 66, 18)
	whale:SetAttribute("Centre", centre.Position)
	whale:SetAttribute("Radius", 40)
	whale:PivotTo(centre * CFrame.new(40, 0, 0))
	CollectionService:AddTag(whale, "BuildOrbit")
	whale.Parent = m
end

---------------------------------------------------------------------------
-- A plot's build
---------------------------------------------------------------------------
local function floorLook(plot: Model, own: any)
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return
	end
	if own.PearlFloor then
		-- (not whiter: at sunset the lamps bleached it into a glare)
		floor.Color, floor.Material = rgb(216, 200, 192), Enum.Material.Marble
	elseif own.CrystalFloor then
		floor.Color, floor.Material = rgb(74, 92, 150), Enum.Material.Glacier
	else
		floor.Color, floor.Material = WOOD, Enum.Material.WoodPlanks
	end
end

local function buildPiece(plot: Model, piece: any, own: any, fresh: boolean)
	local folder = folderOf(plot, "Build")
	local old = folder:FindFirstChild(piece.id)
	if old then
		old:Destroy()
	end
	if piece.make == "none" then
		return
	end
	local m = Instance.new("Model")
	m.Name = piece.id
	m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	local deck, accent = deckOf(plot), accentOf(plot)
	for _, e in piece.place or {} do
		placeKit(m, deck, e, accent)
	end
	if piece.make then
		Make[piece.make](m, deck, accent, own, plot)
	end
	m:SetAttribute("Big", piece.big == true)
	if fresh then
		m:SetAttribute("BuiltAt", workspace:GetServerTimeNow())
	end
	CollectionService:AddTag(m, "BuildPiece")
	m.Parent = folder
end

local function tryBuild(plot: Model, piece: any, own: any, fresh: boolean)
	-- one broken piece can't stop the rest of the base
	local ok, err = pcall(buildPiece, plot, piece, own, fresh)
	if not ok then
		warn("[BuildService] couldn't build", piece.id, err)
	end
end

---------------------------------------------------------------------------
-- Pads
---------------------------------------------------------------------------
local buy: (Player, Model, any) -> ()

local function makePad(plot: Model, piece: any, at: number)
	local spot = BuildPath.PadSpots[at]
	local stage = BuildPath.Stages[piece.stage]
	local col = rgb(stage.color[1], stage.color[2], stage.color[3])
	local flat = deckOf(plot) * CFrame.new(spot[1], 0, spot[2]) * CFrame.Angles(0, 0, math.pi / 2)
	local m = Instance.new("Model")
	m.Name = "Pad_" .. piece.id
	m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic -- whole, so the client can always colour it
	m:SetAttribute("Cost", piece.cost)
	m:SetAttribute("Spot", at)
	m:SetAttribute("Owner", plot:GetAttribute("Owner"))
	D({ Name = "Rim", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.3, 7, 7), CFrame = flat * CFrame.new(0.15, 0, 0), Color = rgb(40, 45, 70), Material = Enum.Material.Metal, CanTouch = false, Parent = m })
	local top = D({ Name = "Top", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.4, 6, 6), CFrame = flat * CFrame.new(0.25, 0, 0), Color = rgb(235, 60, 60), Material = Enum.Material.Neon, Parent = m })
	local zone = P({ Name = "Zone", Size = Vector3.new(5, 5, 5), CFrame = deckOf(plot) * CFrame.new(spot[1], 2.5, spot[2]), Transparency = 1, CanCollide = false, CanQuery = false, Parent = m })
	local gui = Instance.new("BillboardGui")
	gui.Name = "PadGui"
	gui.Size = UDim2.fromScale(12, 5.6)
	gui.StudsOffsetWorldSpace = Vector3.new(0, 4, 0)
	gui.Adornee = zone -- the pad itself lies on its side, which would turn the offset sideways
	gui.MaxDistance = 90
	gui.LightInfluence = 0
	gui.Enabled = false -- client/BuildView shows it to the owner
	local function line(y: number, h: number, text: string, color: Color3)
		local t = Instance.new("TextLabel")
		t.BackgroundTransparency = 1
		t.Position, t.Size = UDim2.fromScale(0, y), UDim2.fromScale(1, h)
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextColor3 = color
		t.TextStrokeTransparency = 0
		t.TextStrokeColor3 = rgb(20, 25, 50)
		t.Text = text
		t.Parent = gui
	end
	line(0, 0.36, piece.name, col)
	line(0.36, 0.4, Format.cash(piece.cost), Color3.new(1, 1, 1))
	line(0.76, 0.24, string.format("+%d%% fish cash", math.floor(BuildPath.INCOME_EACH * 100 + 0.5)), rgb(140, 255, 160))
	gui.Parent = top
	CollectionService:AddTag(m, "BuildPad")
	m.Parent = folderOf(plot, "BuildPads")
	zone.Touched:Connect(function(hit)
		local player = Players:GetPlayerFromCharacter(hit.Parent)
		if player and PlotService.getPlot(player) == plot then
			buy(player, plot, piece)
		end
	end)
end

local function refreshPads(plot: Model, build: any)
	local folder = folderOf(plot, "BuildPads")
	local offered = BuildPath.nextPieces(build)
	local want = {}
	for _, piece in offered do
		want["Pad_" .. piece.id] = true
	end
	-- spots in use, and the one you just bought from: no new pad should appear under your feet
	local taken = {}
	for _, c in folder:GetChildren() do
		taken[c:GetAttribute("Spot") or 0] = true
		if want[c.Name] then
			want[c.Name] = nil
		else
			c:Destroy()
		end
	end
	local n = #BuildPath.PadSpots
	for _, piece in offered do
		if want["Pad_" .. piece.id] then
			local at = (piece.index - 1) % n + 1
			while taken[at] do -- 8 spots and at most 6 taken: there is always a free one
				at = at % n + 1
			end
			taken[at] = true
			makePad(plot, piece, at)
		end
	end
end

buy = function(player: Player, plot: Model, piece: any)
	local profile = DataService.get(player)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not profile or not profile.build or profile.build[piece.id] or not humanoid or humanoid.Health <= 0 then
		return
	end
	if not table.find(BuildPath.nextPieces(profile.build), piece) then
		return
	end
	local now = os.clock()
	if now - (lastBuy[player] or 0) < 0.6 then
		return
	end
	if profile.cash < piece.cost then
		if now - (lastPoor[player] or 0) > 2.5 then
			lastPoor[player] = now
			Net.notify(player, "You need " .. Format.cash(piece.cost) .. " for the " .. piece.name, rgb(255, 110, 90))
		end
		return
	end
	lastBuy[player] = now
	profile.cash -= piece.cost
	profile.build[piece.id] = true
	tryBuild(plot, piece, profile.build, true)
	for _, id in piece.redo or {} do
		if profile.build[id] then
			tryBuild(plot, BuildPath.ById[id], profile.build, true)
		end
	end
	floorLook(plot, profile.build)
	refreshPads(plot, profile.build)
	local stage = BuildPath.Stages[piece.stage]
	local col = rgb(stage.color[1], stage.color[2], stage.color[3])
	Net.notify(player, piece.name .. " built!", col, "big")
	if BuildPath.stageDone(profile.build, piece.stage) then
		Net.notify(player, string.format("%s complete! +%d%% fish cash", string.upper(stage.name), math.floor(BuildPath.STAGE_BONUS * 100 + 0.5)), col, "banner")
		Net.notifyAll(player.DisplayName .. " finished their " .. stage.name .. "!", col, "global")
	end
	Net.dirty(player)
end

-- Touched only fires when you step on. This buys for someone already standing on a pad when the
-- money comes in (selling from the menu, Auto-Collect).
task.spawn(function()
	while true do
		task.wait(0.5)
		for player, plot in shown do
			local profile = DataService.get(player)
			local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
			local pads = plot:FindFirstChild("BuildPads")
			if not profile or not root or not pads or PlotService.getPlot(player) ~= plot then
				continue
			end
			for _, pad in pads:GetChildren() do
				local zone = pad:FindFirstChild("Zone") :: BasePart?
				local piece = BuildPath.ById[string.sub(pad.Name, 5)] -- "Pad_<id>"
				if zone and piece and profile.cash >= piece.cost then
					local off = root.Position - zone.Position
					if math.abs(off.X) < 2.5 and math.abs(off.Z) < 2.5 and math.abs(off.Y) < 5 then
						buy(player, plot, piece)
						break
					end
				end
			end
		end
	end
end)

---------------------------------------------------------------------------
-- Claiming and leaving
---------------------------------------------------------------------------
-- First time on the build path: bases from before it keep what every base used to have.
local function start(profile)
	if profile.build then
		return
	end
	profile.build = {}
	if (profile.tutorial or 1) > 1 or next(profile.fish) ~= nil then
		for _, id in BuildPath.Legacy do
			profile.build[id] = true
		end
	end
end

local function clear(plot: Model)
	folderOf(plot, "Build"):ClearAllChildren()
	folderOf(plot, "BuildPads"):ClearAllChildren()
	floorLook(plot, {})
end

function BuildService.render(player: Player)
	local plot = PlotService.getPlot(player)
	local profile = DataService.get(player)
	if not plot or not profile then
		return
	end
	start(profile)
	clear(plot)
	shown[player] = plot
	for _, piece in BuildPath.Pieces do
		if profile.build[piece.id] then
			tryBuild(plot, piece, profile.build, false)
		end
	end
	floorLook(plot, profile.build)
	refreshPads(plot, profile.build)
	Net.dirty(player)
end

-- Studio testing: own the first n pieces (0 = start again).
function BuildService.debugSet(player: Player, n: number)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	profile.build = {}
	for i, piece in BuildPath.Pieces do
		if i <= n then
			profile.build[piece.id] = true
		end
	end
	BuildService.render(player)
end

DataService.onLoaded(function(player, profile)
	start(profile)
	Net.dirty(player)
end)
PlotService.Claimed:Connect(BuildService.render)
for _, player in Players:GetPlayers() do
	task.spawn(BuildService.render, player)
end
Players.PlayerRemoving:Connect(function(player)
	lastBuy[player], lastPoor[player] = nil, nil
	local plot = shown[player]
	shown[player] = nil
	if plot then
		clear(plot)
	end
end)

return BuildService
