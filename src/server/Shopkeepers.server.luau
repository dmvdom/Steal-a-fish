-- Shopkeepers: stands the Blender keepers (ServerStorage.ShopkeepersKit, assets/blender/make_shopkeepers.py;
-- pivot = bottom centre; as uploaded they face +Z) beside their shops once the map is built:
--   GemKeeper "Old Salt" at the Seashell Shop, DecorKeeper "Marina" at the Decor Shop,
--   VipKeeper "Sir Blubberton" at the VIP Cabana, BoatKeeper "Rivet" at every base's Boat Workshop.
-- (Old Barnacle, the Fisherman, is placed by Map/FishermanStall.) Purely decoration: the shops'
-- own prompts stay where they were. Without the kit this does nothing.

local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local KitColors = require(ReplicatedStorage.Shared.KitColors)

local kit = ServerStorage:WaitForChild("ShopkeepersKit", 30)
if not kit then
	return
end

local function place(name: string, cf: CFrame, parent: Instance, label: string?)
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

-- feet on the floor of a shop model, at a spot in its own frame
local function beside(shop: Model, local_: CFrame): CFrame
	local p = shop:GetPivot()
	local _, size = shop:GetBoundingBox()
	local foot = CFrame.new(p.Position.X, p.Position.Y - size.Y / 2, p.Position.Z) * p.Rotation
	return foot * local_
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
	-- huts open toward the fountain, which is +Z in their own frame (the keepers already face that way): stand beside the doorway
	local gem = sq:WaitForChild("GemHut", 15)
	if gem and gem:IsA("Model") then
		place("GemKeeper", beside(gem, CFrame.new(3.5, 0, 6.5)), gem, "💎 Old Salt")
	end
	local decor = sq:WaitForChild("DecorHut", 15)
	if decor and decor:IsA("Model") then
		place("DecorKeeper", beside(decor, CFrame.new(-3.5, 0, 6.5)), decor, "🎨 Marina")
	end
end)

task.spawn(function()
	-- the cabana's front is +Z in its own frame, the way he faces
	local vip = map:WaitForChild("VipCabana", 30)
	if vip and vip:IsA("Model") then
		place("VipKeeper", beside(vip, CFrame.new(6, 0, 10)), vip, "🎩 Sir Blubberton")
	end
end)

task.spawn(function()
	-- each base: Rivet beside the Boat Workshop runway, facing the walkway (toward the beach)
	local plots = map:WaitForChild("Plots", 30)
	if not plots then
		return
	end
	local function onPlot(plot: Instance)
		local tm = plot:WaitForChild("Treadmill", 15)
		if tm and tm:IsA("Model") then
			place("BoatKeeper", beside(tm, CFrame.new(11, 0, 0) * CFrame.Angles(0, math.pi, 0)), tm, "🔧 Rivet")
		end
	end
	for _, plot in plots:GetChildren() do
		task.spawn(onPlot, plot)
	end
	plots.ChildAdded:Connect(onPlot)
end)
