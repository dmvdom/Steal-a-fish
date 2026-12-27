-- Old Barnacle's Tackle & Trinkets: the fisherman's shop stall in Shell Square (HubLayout.spots.
-- FishermanStall). Models from assets/blender/make_fisherman.py (ServerStorage.FishermanKit:
-- FishermanStall + Fisherman, pivot = bottom centre, front = -Z, which faces the fountain); plain
-- parts stand in when the kit isn't in the place. Talking to him (the ProximityPrompt, attribute
-- Opens = "Fisherman") opens the shop panel (client/FishermanShop.client.luau).
-- Run at every start from Plaza.ensure, so a saved square gets the stall too.
local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local KitColors = require(ReplicatedStorage.Shared.KitColors)
local Util = require(script.Parent.Util)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB
local Stall = {}

local W, DEPTH = 12, 6
local MAN_AT = Vector3.new(0, 0.3, 1.2) -- behind the counter, on the stall floor

local function fromKit(name: string, cf: CFrame, parent: Instance, kit: string?): Model?
	local folder = ServerStorage:FindFirstChild(kit or "FishermanKit")
	local tpl = folder and folder:FindFirstChild(name)
	if not tpl or not tpl:IsA("Model") then
		return nil
	end
	local m = tpl:Clone()
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
		end
	end
	KitColors.paint(m, kit or "FishermanKit")
	m:PivotTo(cf)
	m.Parent = parent
	return m
end

Stall.fromKit = fromKit

-- a talk prompt at `cf` (in front of a counter at chest height); `opens` = the window it opens
function Stall.prompt(m: Instance, cf: CFrame, action: string, object: string, opens: string): ProximityPrompt
	local anchor = D({ Name = "TalkAnchor", Size = Vector3.new(1, 1, 1), CFrame = cf, Transparency = 1, CanCollide = false, Parent = m })
	anchor.CanQuery = false
	anchor.CanTouch = false
	local pp = Instance.new("ProximityPrompt")
	pp.ActionText = action
	pp.ObjectText = object
	pp.MaxActivationDistance = 12
	pp.RequiresLineOfSight = false
	pp.HoldDuration = 0
	pp:SetAttribute("Opens", opens)
	pp.Parent = anchor
	return pp
end

local function signText(part: BasePart, face: Enum.NormalId?)
	local g = Instance.new("SurfaceGui")
	g.Face = face or Enum.NormalId.Front
	g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	g.PixelsPerStud = 40
	g.LightInfluence = 0
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextColor3 = rgb(255, 240, 180)
	t.TextStrokeTransparency = 0.2
	t.Text = "OLD BARNACLE'S\nTackle & Trinkets"
	t.Parent = g
	g.Parent = part
end

-- plain-part stall (no kit): counter, posts, a striped awning and the sign
local function partStall(m: Model, base: CFrame)
	local WOOD, DARK = rgb(190, 140, 90), rgb(130, 90, 55)
	P({ Name = "Floor", Size = Vector3.new(W, 0.3, DEPTH), CFrame = base * CFrame.new(0, 0.15, 0), Color = WOOD, Material = Enum.Material.WoodPlanks, Parent = m })
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			P({ Name = "Post", Size = Vector3.new(0.6, 9, 0.6), CFrame = base * CFrame.new(sx * (W / 2 - 0.4), 4.5, sz * (DEPTH / 2 - 0.4)), Color = DARK, Material = Enum.Material.Wood, Parent = m })
		end
	end
	P({ Name = "Counter", Size = Vector3.new(W - 1.4, 3, 1.2), CFrame = base * CFrame.new(0, 1.8, -DEPTH / 2 + 1), Color = WOOD, Material = Enum.Material.Wood, Parent = m })
	P({ Name = "CounterTop", Size = Vector3.new(W - 1, 0.35, 1.6), CFrame = base * CFrame.new(0, 3.45, -DEPTH / 2 + 1), Color = DARK, Parent = m })
	for k = 0, 7 do
		local x = -W / 2 - 0.5 + (k + 0.5) * (W + 1) / 8
		D({ Name = "Awning", Size = Vector3.new((W + 1) / 8, 0.25, DEPTH + 1.4), CFrame = base * CFrame.new(x, 9.6, -0.3) * CFrame.Angles(math.rad(12), 0, 0), Color = if k % 2 == 0 then rgb(235, 85, 75) else rgb(250, 244, 232), Parent = m })
	end
	P({ Name = "SignFrame", Size = Vector3.new(7.6, 2.6, 0.4), CFrame = base * CFrame.new(0, 11.8, -1.8), Color = DARK, Parent = m })
	return P({ Name = "SignBoard", Size = Vector3.new(7, 2, 0.2), CFrame = base * CFrame.new(0, 11.8, -2.05), Color = rgb(40, 90, 150), Parent = m })
end

-- plain-part fisherman (no kit): boots, yellow coat, beard, rain hat
local function partMan(m: Model, base: CFrame)
	local function box(name, size, pos, color)
		P({ Name = name, Size = size, CFrame = base * CFrame.new(pos), Color = color, Parent = m })
	end
	box("Boots", Vector3.new(2, 1.1, 1.2), Vector3.new(0, 0.55, -0.1), rgb(55, 60, 70))
	box("Overalls", Vector3.new(1.8, 1.6, 0.8), Vector3.new(0, 1.9, 0), rgb(60, 95, 160))
	box("Coat", Vector3.new(2.2, 2.4, 1.3), Vector3.new(0, 3.9, 0), rgb(255, 205, 50))
	box("Skin", Vector3.new(1.7, 1.7, 1.5), Vector3.new(0, 5.95, 0), rgb(240, 190, 150))
	box("Beard", Vector3.new(1.8, 1.0, 0.5), Vector3.new(0, 5.4, -0.7), rgb(235, 235, 230))
	box("Hat", Vector3.new(2.6, 0.9, 2.4), Vector3.new(0, 7.0, 0.1), rgb(255, 205, 50))
end

function Stall.ensure(square: Instance, deckY: number): Model
	local existing = square:FindFirstChild("FishermanStall")
	if existing and existing:IsA("Model") then
		return existing
	end
	local spot: CFrame = HubLayout.spots.FishermanStall
	local base = CFrame.new(spot.Position.X, deckY, spot.Position.Z) * spot.Rotation
	local m = Instance.new("Model")
	m.Name = "FishermanStall"
	-- the uploaded kit faces +Z (counter side), so turn it to face the prompt side (-Z)
	local TURN = CFrame.Angles(0, math.pi, 0)
	local stall = fromKit("FishermanStall", base * TURN, m)
	local sign = if stall then stall:FindFirstChild("SignBoard", true) :: BasePart? else partStall(m, base)
	if sign then
		-- the kit's board faces its own +Z, which is the back once the stall is turned round
		signText(sign, if stall then Enum.NormalId.Back else nil)
	end
	local manAt = base * CFrame.new(MAN_AT)
	-- the sea-captain Old Barnacle (ShopkeepersKit; its keepers face +Z, so turn him round), else the first simple fisherman
	local man = fromKit("Fisherman", manAt * TURN, m, "ShopkeepersKit") or fromKit("Fisherman", manAt * TURN, m)
	if not man then
		man = Instance.new("Model")
		man.Name = "Fisherman";
		(man :: Model).Parent = m
		partMan(man :: Model, manAt)
	end
	-- the prompt: in front of the counter at chest height, so you talk to him across it
	Stall.prompt(m, base * CFrame.new(0, 4, -DEPTH / 2 - 0.5), "Talk", "Old Barnacle", "Fisherman")
	-- his name over his hat
	local bb = Instance.new("BillboardGui")
	bb.Name = "NameTag"
	bb.Size = UDim2.fromScale(8, 1.6)
	bb.StudsOffsetWorldSpace = Vector3.new(0, 8.6, 0)
	bb.MaxDistance = 70
	bb.LightInfluence = 0
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextColor3 = rgb(255, 220, 90)
	t.TextStrokeTransparency = 0
	t.Text = "🎣 Old Barnacle"
	t.Parent = bb
	local head = D({ Name = "HeadTag", Size = Vector3.new(1, 1, 1), CFrame = manAt, Transparency = 1, CanCollide = false, Parent = m })
	head.CanQuery = false
	bb.Adornee = head
	bb.Parent = head
	m.Parent = square
	return m
end

return Stall
