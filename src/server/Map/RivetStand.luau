-- Rivet's Boat Garage: the boat customizing stand in Shell Square (HubLayout.spots.RivetStand),
-- opposite Old Barnacle's stall. Rivet, the penguin mechanic, stands behind the counter; his prompt
-- (attribute Opens = "Rivet") opens the garage window (client/CaptainLocker: parts, paint, outfits).
-- Models: ServerStorage.RivetKit.RivetGarage (assets/blender/make_rivet_garage.py; pivot = bottom
-- centre, front = -Z); a plain-part stand is built when the kit isn't in the place.
-- Run at every start from Plaza.ensure, so a saved square gets it too.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local FishermanStall = require(script.Parent.FishermanStall)
local Util = require(script.Parent.Util)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB
local Stand = {}

local W, DEPTH = 13, 7
local RIVET_AT = Vector3.new(0, 0.35, 1.15) -- behind the counter, on the stand's floor
local TEAL, CREAM, CORAL = rgb(50, 170, 175), rgb(250, 240, 220), rgb(255, 122, 100)
local WOOD, DARK, STEEL, BRASS = rgb(190, 140, 90), rgb(120, 80, 50), rgb(170, 180, 190), rgb(240, 181, 57)

local function garage(m: Model, base: CFrame): BasePart?
	local folder = ServerStorage:FindFirstChild("RivetKit")
	local tpl = folder and folder:FindFirstChild("RivetGarage")
	if not tpl or not tpl:IsA("Model") then
		return nil
	end
	local c = tpl:Clone()
	for _, p in c:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
		end
	end
	c:PivotTo(base)
	c.Parent = m
	return c:FindFirstChild("SignBoard", true) :: BasePart?
end

-- plain-part garage (no kit)
local function partGarage(m: Model, base: CFrame): BasePart
	local function box(fn, name: string, size: Vector3, pos: Vector3, color: Color3, mat: Enum.Material?, turn: CFrame?)
		return fn({ Name = name, Size = size, CFrame = base * CFrame.new(pos) * (turn or CFrame.identity), Color = color, Material = mat or Enum.Material.SmoothPlastic, Parent = m })
	end
	box(P, "Floor", Vector3.new(W, 0.35, DEPTH), Vector3.new(0, 0.175, 0), WOOD, Enum.Material.WoodPlanks)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			box(P, "Post", Vector3.new(0.6, 9, 0.6), Vector3.new(sx * (W / 2 - 0.4), 4.5, sz * (DEPTH / 2 - 0.4)), DARK, Enum.Material.Wood)
		end
	end
	box(P, "Counter", Vector3.new(W - 1.4, 2.7, 1.2), Vector3.new(0, 1.7, -2.4), TEAL, Enum.Material.WoodPlanks)
	box(P, "CounterTop", Vector3.new(W - 1, 0.3, 1.6), Vector3.new(0, 3.2, -2.4), DARK, Enum.Material.Wood)
	-- the tool wall behind him
	box(P, "ToolWall", Vector3.new(W - 1.2, 7.4, 0.3), Vector3.new(0, 4.2, DEPTH / 2 - 0.4), CREAM, Enum.Material.WoodPlanks)
	for i = -2, 2 do
		if i ~= 0 then
			box(D, "Tool", Vector3.new(0.35, 2, 0.2), Vector3.new(i * 2.2, 5.6, DEPTH / 2 - 0.65), STEEL, Enum.Material.Metal, CFrame.Angles(0, 0, math.rad(i * 12)))
		end
	end
	-- paint cans on the counter
	for i, c in { CORAL, rgb(130, 225, 205), rgb(255, 205, 70) } do
		box(D, "PaintCan", Vector3.new(0.8, 0.8, 0.8), Vector3.new(-5.4 + i * 1, 3.75, -2.4), c)
	end
	for k = 0, 7 do
		local x = -W / 2 - 0.5 + (k + 0.5) * (W + 1) / 8
		box(D, "Awning", Vector3.new((W + 1) / 8, 0.25, DEPTH + 1.4), Vector3.new(x, 9.6, -0.3), if k % 2 == 0 then TEAL else CREAM, nil, CFrame.Angles(math.rad(12), 0, 0))
	end
	-- a propeller by the counter
	box(D, "PropellerPole", Vector3.new(0.4, 2.4, 0.4), Vector3.new(5.4, 1.5, -3.6), STEEL, Enum.Material.Metal)
	for i = 0, 2 do
		box(D, "Propeller", Vector3.new(0.7, 2.6, 0.2), Vector3.new(5.4, 2.9, -3.8), BRASS, Enum.Material.Metal, CFrame.Angles(0, 0, math.rad(i * 60)))
	end
	box(P, "SignFrame", Vector3.new(8, 2.5, 0.4), Vector3.new(0, 11.8, -1.8), DARK, Enum.Material.Wood)
	return box(P, "SignBoard", Vector3.new(7.4, 2, 0.2), Vector3.new(0, 11.8, -2.1), rgb(24, 40, 72)) :: BasePart
end

function Stand.ensure(square: Instance, deckY: number): Model
	local existing = square:FindFirstChild("RivetStand")
	if existing and existing:IsA("Model") then
		return existing
	end
	local spot: CFrame = HubLayout.spots.RivetStand
	local base = CFrame.new(spot.Position.X, deckY, spot.Position.Z) * spot.Rotation
	local m = Instance.new("Model")
	m.Name = "RivetStand"
	m.WorldPivot = base
	local board = garage(m, base) or partGarage(m, base)
	-- live text on the face of the board that looks at the customer
	local out = (base.LookVector):Dot(board.CFrame.LookVector) > 0
	local text = Util.surfaceText(board, if out then Enum.NormalId.Front else Enum.NormalId.Back, "RIVET'S\nBoat Garage", rgb(255, 225, 130), 40)
	text.TextStrokeTransparency = 0.2
	-- Rivet (his kit faces +Z, so turn him round to face the counter)
	local rivet = FishermanStall.fromKit("BoatKeeper", base * CFrame.new(RIVET_AT) * CFrame.Angles(0, math.pi, 0), m, "ShopkeepersKit")
	if rivet then
		for _, p in rivet:GetDescendants() do
			if p:IsA("BasePart") then
				p.CanCollide, p.CanTouch, p.CanQuery = false, false, false
			end
		end
	end
	FishermanStall.prompt(m, base * CFrame.new(0, 4, -DEPTH / 2 - 0.5), "Customize Boat", "Rivet", "Rivet")
	m.Parent = square
	return m
end

return Stand
