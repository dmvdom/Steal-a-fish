-- Shopkeepers: stands the Blender keepers (ServerStorage.ShopkeepersKit, assets/blender/make_shopkeepers.py;
-- pivot = bottom centre; as uploaded they face +Z) behind their counters once the map is built:
--   GemKeeper "Old Salt" in the Seashell Shop hut, DecorKeeper "Marina" in the Decor Shop hut,
--   SmoothieKeeper "Sandy" and MarketKeeper "Captain Gulp" in the two beach shops (Map/Dressing),
--   VipKeeper "Sir Blubberton" at a guest-list desk by the VIP Cabana (all decoration: the shops have
--   their own prompts), BoatKeeper "Rivet" at a work bench by every base's Boat Workshop: his prompt
--   opens his Boat Garage window (client/CaptainLocker).
-- (Old Barnacle and Rivet's stand in Shell Square: Map/FishermanStall, Map/RivetStand.) Without the
-- kit this does nothing.

local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local KitColors = require(ReplicatedStorage.Shared.KitColors)
local Map = script.Parent:WaitForChild("Map")
local FishermanStall = require(Map:WaitForChild("FishermanStall"))
local Util = require(Map:WaitForChild("Util"))
local P, D = Util.P, Util.D
local rgb = Color3.fromRGB

local kit = ServerStorage:WaitForChild("ShopkeepersKit", 30)
if not kit then
	return
end

-- `hide` = parts to leave out, by the end of their name ("Rod" for GemKeeper_Rod)
local function place(name: string, cf: CFrame, parent: Instance, label: string?, hide: { string }?)
	local tpl = kit:FindFirstChild(name)
	if not tpl or not tpl:IsA("Model") or parent:FindFirstChild(name) then
		return
	end
	local m = tpl:Clone()
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
		end
	end
	for _, part in hide or {} do
		local p = m:FindFirstChild(name .. "_" .. part, true)
		if p then
			p:Destroy()
		end
	end
	KitColors.paint(m, "ShopkeepersKit")
	m:PivotTo(cf)
	if label then
		local _, size = m:GetBoundingBox()
		local root = m.PrimaryPart or m:FindFirstChildWhichIsA("BasePart", true)
		if root then
			local bb = Instance.new("BillboardGui")
			bb.Size = UDim2.fromOffset(160, 32)
			bb.MaxDistance = 60
			bb.AlwaysOnTop = false
			bb.Adornee = root
			local t = Instance.new("TextLabel")
			t.Size = UDim2.fromScale(1, 1)
			t.BackgroundTransparency = 1
			t.Font = Enum.Font.FredokaOne
			t.TextScaled = true
			t.TextColor3 = Color3.new(1, 1, 1)
			t.TextStrokeTransparency = 0.3
			t.Text = label
			t.Parent = bb
			bb.Parent = m
			-- the offset is from the part's centre: lift it from the model's foot instead
			bb.StudsOffsetWorldSpace = Vector3.new(0, cf.Position.Y + size.Y + 0.8 - root.Position.Y, 0)
		end
	end
	m.Parent = parent
end

-- feet on the floor of a model, at a spot in its own frame
local function beside(shop: Model, local_: CFrame): CFrame
	local p = shop:GetPivot()
	local _, size = shop:GetBoundingBox()
	local foot = CFrame.new(p.Position.X, p.Position.Y - size.Y / 2, p.Position.Z) * p.Rotation
	return foot * local_
end

-- a hut in Shell Square: its pivot is the foot of the hut with the counter toward -Z (Map/Plaza).
-- The keeper stands on the hut's floor behind the counter, with a name plate on the front of it.
local function behindCounter(hut: Model, name: string, title: string, color: Color3, hide: { string }?)
	local base = hut:GetPivot()
	local counter, floor = hut:FindFirstChild("Counter", true), hut:FindFirstChild("Floor", true)
	if not (counter and floor and counter:IsA("BasePart") and floor:IsA("BasePart")) then
		return
	end
	local c, f = base:ToObjectSpace(counter.CFrame).Position, base:ToObjectSpace(floor.CFrame).Position
	local stand = Vector3.new(0, f.Y + floor.Size.Y / 2, c.Z + counter.Size.Z / 2 + 2)
	place(name, base * CFrame.new(stand) * CFrame.Angles(0, math.pi, 0), hut, nil, hide)
	local plate = D({ Name = "NamePlate", Size = Vector3.new(4.6, 0.95, 0.12), CFrame = base * CFrame.new(0, c.Y + 0.25, c.Z - counter.Size.Z / 2 - 0.1), Color = color, Material = Enum.Material.Wood, Parent = hut })
	Util.surfaceText(plate, Enum.NormalId.Front, title, rgb(255, 245, 215), 50)
end

-- a small desk in front of a keeper; `cf` = where the keeper stands, facing +Z
local function desk(cf: CFrame, parent: Instance, w: number, z: number, h: number, body: Color3, top: Color3, text: string): Model
	local m = Instance.new("Model")
	m.Name = "Desk"
	P({ Name = "DeskBody", Size = Vector3.new(w, h - 0.3, 1.1), CFrame = cf * CFrame.new(0, (h - 0.3) / 2, z), Color = body, Material = Enum.Material.WoodPlanks, Parent = m })
	P({ Name = "DeskTop", Size = Vector3.new(w + 0.5, 0.3, 1.6), CFrame = cf * CFrame.new(0, h - 0.15, z), Color = top, Material = Enum.Material.Wood, Parent = m })
	local plate = D({ Name = "NamePlate", Size = Vector3.new(w - 0.5, 0.9, 0.12), CFrame = cf * CFrame.new(0, h * 0.55, z + 0.62) * CFrame.Angles(0, math.pi, 0), Color = top, Material = Enum.Material.Wood, Parent = m })
	Util.surfaceText(plate, Enum.NormalId.Front, text, rgb(255, 245, 215), 50)
	m.Parent = parent
	return m
end

local map = workspace:WaitForChild("Map", 60)
if not map then
	return
end

task.spawn(function()
	local sq = map:WaitForChild("ShellSquare", 30)
	if not sq then
		return
	end
	local gem = sq:WaitForChild("GemHut", 15)
	if gem and gem:IsA("Model") then
		-- his fishing rod would go through the roof
		behindCounter(gem, "GemKeeper", "💎 Old Salt", rgb(40, 110, 170), { "Rod", "Line", "Catch" })
	end
	local decor = sq:WaitForChild("DecorHut", 15)
	if decor and decor:IsA("Model") then
		behindCounter(decor, "DecorKeeper", "🎨 Marina", rgb(200, 90, 110))
	end
end)

task.spawn(function()
	-- the two beach shops (Map/Dressing); their keepers came later (make_shopkeepers2.py)
	local dressing = map:WaitForChild("Dressing", 90)
	local beach = dressing and dressing:WaitForChild("Beach", 30)
	for _, shop in {
		{ group = "SaltySeahorseBar", hut = "PlazaGemHut", keeper = "SmoothieKeeper", title = "🍹 Sandy", color = rgb(230, 110, 90) },
		{ group = "BaitShack", hut = "PlazaDecorHut", keeper = "MarketKeeper", title = "🐟 Captain Gulp", color = rgb(40, 84, 130) },
	} do
		task.spawn(function()
			local g = beach and beach:WaitForChild(shop.group, 90)
			local hut = g and g:WaitForChild(shop.hut, 15)
			if hut and hut:IsA("Model") then
				task.wait(0.5) -- the hut is still being fitted out this frame
				behindCounter(hut, shop.keeper, shop.title, shop.color)
			end
		end)
	end
end)

task.spawn(function()
	-- beside the open front (the spot's -Z looks at Shell Square)
	local vip = map:WaitForChild("VipCabana", 30)
	if vip and vip:IsA("Model") then
		local at = HubLayout.spots.VipCabana * CFrame.new(11.5, 0, -6) * CFrame.Angles(0, math.pi, 0)
		place("VipKeeper", at, vip, "🎩 Sir Blubberton")
		desk(at, vip, 4.4, 2.5, 3.2, rgb(90, 40, 70), rgb(225, 165, 50), "VIP GUEST LIST")
	end
end)

task.spawn(function()
	-- each base: Rivet at his bench beside the Boat Workshop runway, facing the walkway (toward the beach)
	local plots = map:WaitForChild("Plots", 30)
	if not plots then
		return
	end
	local function onPlot(plot: Instance)
		local tm = plot:WaitForChild("Treadmill", 15)
		if tm and tm:IsA("Model") then
			local at = beside(tm, CFrame.new(11, 0, 0) * CFrame.Angles(0, math.pi, 0))
			place("BoatKeeper", at, tm, "🔧 Rivet")
			local bench = desk(at, tm, 5, 2.7, 2.7, rgb(50, 170, 175), rgb(120, 80, 50), "BOAT GARAGE")
			for i, c in { rgb(255, 122, 100), rgb(130, 225, 205), rgb(255, 205, 70) } do
				D({ Name = "PaintCan", Size = Vector3.new(0.65, 0.65, 0.65), CFrame = at * CFrame.new(-2.6 + i * 0.85, 3.02, 2.6), Color = c, Parent = bench })
			end
			FishermanStall.prompt(bench, at * CFrame.new(0, 3.6, 3.8), "Customize Boat", "Rivet", "Rivet")
		end
	end
	for _, plot in plots:GetChildren() do
		task.spawn(onPlot, plot)
	end
	plots.ChildAdded:Connect(onPlot)
end)
