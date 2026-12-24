-- The big Daily Spin wheel on the beach (shared/DailySpin.WHEEL_POS says where and why there).
-- Everything is plain parts in the game's chunky style, readable from both sides: a boardwalk
-- stand with corals, two striped posts, a rim of light bulbs, ten real pie slices with their
-- prize icons, a pearl hub, a shell pointer and a "DAILY SPIN" sign.
--
-- The turning half (the "Turn" part and everything welded to it) is one anchored assembly, so
-- client/SpinWheel turns it by moving a single part; "Mount" marks where it belongs. The bulbs are
-- parts named "Bulb" with the attribute N (1..BULBS), which the client makes chase. The
-- ProximityPrompt (attribute Opens = "Spin") opens the spin window.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local DailySpin = require(ReplicatedStorage.Shared.DailySpin)
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB

local Prop = {}

local R = 6 -- slice radius
local THICK = 0.7 -- how thick the slices are (they show on both sides)
local HUB_Y = 10 -- wheel centre above the stand's foot
local BULBS = 20
local POST_X = 8.2

local INK = rgb(72, 32, 58)
local CREAM = rgb(255, 242, 220)
local CORAL = rgb(255, 132, 112)
local GOLD = rgb(255, 205, 95)
local WOOD = rgb(190, 140, 90)
local WOOD_D = rgb(130, 90, 55)
local STONE = rgb(230, 215, 180)

-- local frame of the wheel: front = -Z. Angles go clockwise from the top as seen from the front.
local function radial(deg: number): Vector3
	local a = math.rad(deg)
	return Vector3.new(-math.sin(a), math.cos(a), 0)
end
local function tangent(deg: number): Vector3
	local a = math.rad(deg)
	return Vector3.new(-math.cos(a), -math.sin(a), 0)
end

-- a flat cylinder standing on the ground, its top at height `top`
local function disc(m: Instance, base: CFrame, top: number, radius: number, thick: number, color: Color3, mat: Enum.Material)
	P({
		Name = "Stand",
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(thick, radius * 2, radius * 2),
		CFrame = base * CFrame.new(0, top - thick / 2, 0) * CFrame.Angles(0, 0, math.rad(90)),
		Color = color,
		Material = mat,
		Parent = m,
	})
end

-- the prize icons on one face. The back face sees the wheel mirrored, so its angles are flipped.
local function face(part: BasePart, side: Enum.NormalId)
	local g = Instance.new("SurfaceGui")
	g.Name = "Icons"
	g.Face = side
	g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	g.PixelsPerStud = 30
	g.LightInfluence = 0.3
	g.MaxDistance = 160
	local flip = if side == Enum.NormalId.Back then -1 else 1
	for i, s in DailySpin.SLICES do
		local deg = (i - 1) * DailySpin.STEP * flip
		local a = math.rad(deg)
		local t = Instance.new("TextLabel")
		t.AnchorPoint = Vector2.new(0.5, 0.5)
		t.Position = UDim2.fromScale(0.5 + math.sin(a) * 0.345, 0.5 - math.cos(a) * 0.345)
		t.Size = UDim2.fromScale(0.17, 0.17)
		t.Rotation = deg
		t.BackgroundTransparency = 1
		t.Font = Enum.Font.GothamBold
		t.TextScaled = true
		t.Text = s.icon
		t.Parent = g
	end
	g.Parent = part
end

-- Beach props that were scattered on this spot (palms, umbrellas, starfish) make room for the wheel.
local function clearSpot(map: Instance, at: Vector3)
	local hub = map:FindFirstChild("Hub")
	local decor = hub and hub:FindFirstChild("Decor")
	if not decor then
		return
	end
	for _, c in decor:GetChildren() do
		local pos: Vector3? = nil
		if c:IsA("Model") then
			pos = c:GetPivot().Position
		elseif c:IsA("BasePart") and c.Size.X <= 14 and c.Size.Z <= 14 then
			pos = c.Position
		end
		if pos and Vector2.new(pos.X - at.X, pos.Z - at.Z).Magnitude < 12.5 then
			c:Destroy()
		end
	end
end

function Prop.ensure(map: Instance): Model
	local existing = map:FindFirstChild("DailySpinWheel")
	if existing and existing:IsA("Model") then
		return existing
	end
	local at, look = DailySpin.WHEEL_POS, DailySpin.WHEEL_LOOK
	local y = Models.groundLift()
	clearSpot(map, at)

	local base = CFrame.lookAt(Vector3.new(at.X, y, at.Z), Vector3.new(look.X, y, look.Z))
	local center = base * CFrame.new(0, HUB_Y, 0)
	local m = Instance.new("Model")
	m.Name = "DailySpinWheel"
	-- all of it streams in together, so the turning part never arrives without its slices
	m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic

	-- the stand: two low round steps you can walk up
	disc(m, base, 0.45, 9.4, 1.2, STONE, Enum.Material.Slate)
	disc(m, base, 0.95, 8.7, 1.2, WOOD, Enum.Material.WoodPlanks)
	D({ Name = "StandRing", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.1, 13, 13), CFrame = base * CFrame.new(0, 0.97, 0) * CFrame.Angles(0, 0, math.rad(90)), Color = WOOD_D, Material = Enum.Material.WoodPlanks, Parent = m })
	D({ Name = "StandRing", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.1, 12, 12), CFrame = base * CFrame.new(0, 1.0, 0) * CFrame.Angles(0, 0, math.rad(90)), Color = WOOD, Material = Enum.Material.WoodPlanks, Parent = m })

	-- striped posts with pearl caps, joined to the rim
	for _, sx in { -1, 1 } do
		for k = 0, 5 do
			P({ Name = "Post", Size = Vector3.new(1.5, 3, 1.5), CFrame = base * CFrame.new(sx * POST_X, 2.4 + k * 3, 0), Color = if k % 2 == 0 then CREAM else CORAL, Parent = m })
		end
		P({ Name = "PostFoot", Size = Vector3.new(2.4, 1.2, 2.4), CFrame = base * CFrame.new(sx * POST_X, 1.5, 0), Color = INK, Parent = m })
		D({ Name = "PostCap", Size = Vector3.new(2.1, 0.7, 2.1), CFrame = base * CFrame.new(sx * POST_X, 19.2, 0), Color = GOLD, Parent = m })
		D({ Name = "PostPearl", Shape = Enum.PartType.Ball, Size = Vector3.new(1.9, 1.9, 1.9), CFrame = base * CFrame.new(sx * POST_X, 20.3, 0), Color = rgb(255, 236, 244), Reflectance = 0.15, Parent = m })
		D({ Name = "Arm", Size = Vector3.new(1.2, 1.2, 1), CFrame = center * CFrame.new(sx * (R + 1.35), 0, 0), Color = WOOD_D, Material = Enum.Material.Wood, Parent = m })
		-- corals growing at the foot of the stand
		for k, c in { rgb(255, 110, 130), rgb(255, 170, 70), rgb(90, 220, 200) } do
			for _, sz in { -1, 1 } do
				local x, z = sx * (6.2 + k * 0.75), sz * (4.6 - k * 1.05)
				D({ Name = "Coral", Size = Vector3.new(0.6, 1.2 + (k % 2) * 0.9, 0.6), CFrame = base * CFrame.new(x, 1.5 + (k % 2) * 0.4, z) * CFrame.Angles(math.rad(sz * 10), k, math.rad(-sx * 12)), Color = c, Parent = m })
			end
		end
	end

	-- the rim: chunky plum blocks with a bulb on both sides of each (it stays still)
	local step = 360 / BULBS
	local rimR = R + 0.45 -- (it overlaps the slices' corners, so no sky shows between them)
	for k = 1, BULBS do
		local deg = (k - 1) * step
		local r = radial(deg)
		local cf = center * CFrame.fromMatrix(r * rimR, tangent(deg), r)
		D({ Name = "Rim", Size = Vector3.new(2 * (rimR + 0.75) * math.tan(math.rad(step / 2)) + 0.04, 1.5, 1.5), CFrame = cf, Color = if k % 2 == 0 then INK else rgb(104, 46, 78), CastShadow = true, Parent = m })
		for _, sz in { -1, 1 } do
			local bulb = D({ Name = "Bulb", Shape = Enum.PartType.Ball, Size = Vector3.new(0.72, 0.72, 0.72), CFrame = center * CFrame.new(r * rimR) * CFrame.new(0, 0, sz * 0.85), Color = if k % 2 == 0 then rgb(255, 236, 160) else rgb(255, 150, 120), Material = Enum.Material.Neon, Parent = m })
			bulb:SetAttribute("N", k)
		end
	end

	-- the turning half
	D({ Name = "Mount", Size = Vector3.new(0.4, 0.4, 0.4), CFrame = center, Transparency = 1, CanQuery = false, CanTouch = false, Parent = m })
	local turn = D({ Name = "Turn", Size = Vector3.new(1, 1, 1.4), CFrame = center, Color = GOLD, CanQuery = false, CanTouch = false, Parent = m })
	local wheel = Instance.new("Model")
	wheel.Name = "Wheel"
	local function spinPart(props: { [string]: any }): BasePart
		props.Parent = wheel
		props.CanQuery = false
		props.CanTouch = false
		return D(props)
	end
	local half = math.rad(DailySpin.STEP / 2)
	local h, b = R * math.cos(half), R * math.sin(half)
	for i, s in DailySpin.SLICES do
		local deg = (i - 1) * DailySpin.STEP
		-- two right-angled wedges, mirrored along the slice's middle line, make one real pie slice
		for _, side in { -1, 1 } do
			local out, along = radial(deg), tangent(deg) * side
			spinPart({
				Class = "WedgePart",
				Name = "Slice",
				Size = Vector3.new(THICK, b, h),
				CFrame = center * CFrame.fromMatrix(out * (h / 2) + along * (b / 2), along:Cross(out), along, out),
				Color = if side == 1 then s.color else s.color:Lerp(Color3.new(1, 1, 1), 0.1),
				CastShadow = true,
			})
		end
		-- the line between two slices, and its peg at the rim
		local edge = deg + DailySpin.STEP / 2
		local out = radial(edge)
		spinPart({ Name = "Spoke", Size = Vector3.new(0.16, R, THICK + 0.12), CFrame = center * CFrame.fromMatrix(out * (R / 2), tangent(edge), out), Color = CREAM })
		spinPart({ Name = "Peg", Size = Vector3.new(0.3, 0.3, THICK + 0.9), CFrame = center * CFrame.fromMatrix(out * (R - 0.55), tangent(edge), out), Color = GOLD })
	end
	for _, sz in { -1, 1 } do
		spinPart({ Name = "HubRing", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.4, 2.9, 2.9), CFrame = center * CFrame.new(0, 0, sz * (THICK / 2 + 0.15)) * CFrame.Angles(0, math.rad(90), 0), Color = GOLD })
		spinPart({ Name = "Pearl", Shape = Enum.PartType.Ball, Size = Vector3.new(2.2, 2.2, 2.2), CFrame = center * CFrame.new(0, 0, sz * 0.45), Color = rgb(255, 236, 244), Reflectance = 0.15 })
	end
	local icons = spinPart({ Name = "Face", Size = Vector3.new(R * 2, R * 2, THICK + 0.14), CFrame = center, Transparency = 1 })
	face(icons, Enum.NormalId.Front)
	face(icons, Enum.NormalId.Back)
	for _, p in wheel:GetChildren() do
		if p:IsA("BasePart") then
			local w = Instance.new("WeldConstraint")
			w.Part0 = turn
			w.Part1 = p
			w.Parent = p
			p.Massless = true
			p.Anchored = false -- held by the weld to "Turn", which stays anchored
		end
	end
	wheel.Parent = m

	-- the shell pointer over the top of the rim, both sides
	for _, sz in { -1, 1 } do
		local z = sz * 1.15
		D({ Name = "Pointer", Size = Vector3.new(1.5, 1.5, 0.5), CFrame = center * CFrame.new(0, R + 0.35, z) * CFrame.Angles(0, 0, math.rad(45)), Color = CORAL, Parent = m })
		for k = -2, 2 do
			D({ Name = "PointerShell", Size = Vector3.new(0.6, 1.9 - math.abs(k) * 0.25, 0.6), CFrame = center * CFrame.new(k * 0.42, R + 1.75 - math.abs(k) * 0.16, z) * CFrame.Angles(0, 0, math.rad(-k * 16)), Color = if k % 2 == 0 then CREAM else CORAL, Parent = m })
		end
	end

	-- the sign between the posts, over the wheel
	local boardCf = base * CFrame.new(0, 20.4, 0)
	D({ Name = "SignFrame", Size = Vector3.new(14.6, 3.7, 0.9), CFrame = boardCf, Color = CORAL, CastShadow = true, Parent = m })
	local board = D({ Name = "SignBoard", Size = Vector3.new(13.8, 2.9, 1.1), CFrame = boardCf, Color = rgb(24, 92, 116), Parent = m })
	for _, side in { Enum.NormalId.Front, Enum.NormalId.Back } do
		local t = Util.surfaceText(board, side, "DAILY SPIN", GOLD, 30)
		t.Font = Enum.Font.DenkOne
		t.TextStrokeColor3 = INK
	end
	-- a little gold crown on top
	for k = -1, 1 do
		D({ Name = "Crown", Size = Vector3.new(0.9, if k == 0 then 2 else 1.4, 0.8), CFrame = boardCf * CFrame.new(k * 1.05, if k == 0 then 2.8 else 2.5, 0) * CFrame.Angles(0, 0, math.rad(-k * 10)), Color = GOLD, Parent = m })
	end
	D({ Name = "CrownPearl", Shape = Enum.PartType.Ball, Size = Vector3.new(1, 1, 1), CFrame = boardCf * CFrame.new(0, 4.2, 0), Color = rgb(255, 236, 244), Parent = m })

	-- warm light on both faces
	for _, sz in { -1, 1 } do
		local lamp = D({ Name = "Lamp", Size = Vector3.new(0.4, 0.4, 0.4), CFrame = center * CFrame.new(0, 0, sz * 5), Transparency = 1, CanQuery = false, Parent = m })
		local l = Instance.new("PointLight")
		l.Color = rgb(255, 214, 140)
		l.Range = 16
		l.Brightness = 1.1
		l.Shadows = false
		l.Parent = lamp
	end

	-- the prompt sits in the middle of the wheel, low down, so it works from the front and the back
	local anchor = D({ Name = "PromptAnchor", Size = Vector3.new(1, 1, 1), CFrame = base * CFrame.new(0, 4, 0), Transparency = 1, CanQuery = false, CanTouch = false, Parent = m })
	local pp = Instance.new("ProximityPrompt")
	pp.ActionText = "Spin"
	pp.ObjectText = "Daily Spin"
	pp.MaxActivationDistance = 13
	pp.RequiresLineOfSight = false
	pp.HoldDuration = 0
	pp:SetAttribute("Opens", "Spin")
	pp.Parent = anchor

	m.Parent = map
	return m
end

return Prop
