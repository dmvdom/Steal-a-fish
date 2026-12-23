-- Tycoon base visuals (server/BuildService): new pieces drop in and bounce part by part, pads glow
-- green when you can afford them, floating pieces bob and the Sky Whale circles the palace.
-- Everything here is local decoration; the server only places the finished pieces.
local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Store = require(script.Parent.Store)
local World = require(script.Parent.World)

local BuildView = {}
local player = Players.LocalPlayer

---------------------------------------------------------------------------
-- New piece: every child falls from above, one after another
---------------------------------------------------------------------------
local FALL, HEIGHT = 0.55, 16

local function bounceOut(t: number): number
	if t < 1 / 2.75 then
		return 7.5625 * t * t
	elseif t < 2 / 2.75 then
		t -= 1.5 / 2.75
		return 7.5625 * t * t + 0.75
	elseif t < 2.5 / 2.75 then
		t -= 2.25 / 2.75
		return 7.5625 * t * t + 0.9375
	end
	t -= 2.625 / 2.75
	return 7.5625 * t * t + 0.984375
end

local function burst(cf: CFrame, size: Vector3, big: boolean)
	local p = Instance.new("Part")
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
	p.Transparency = 1
	p.Size = Vector3.new(math.min(size.X, 90), 2, math.min(size.Z, 90))
	p.CFrame = CFrame.new(cf.Position - Vector3.new(0, size.Y / 2 - 1, 0))
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = ColorSequence.new(Color3.fromRGB(255, 240, 170), Color3.fromRGB(120, 230, 255))
	e.LightEmission = 1
	e.Size = NumberSequence.new(if big then 2.4 else 1.2, 0)
	e.Lifetime = NumberRange.new(0.8, 1.6)
	e.Speed = NumberRange.new(10, if big then 34 else 20)
	e.SpreadAngle = Vector2.new(50, 50)
	e.Acceleration = Vector3.new(0, -18, 0)
	e.Rate = 0
	e.Parent = p
	p.Parent = workspace
	e:Emit(if big then 160 else 60)
	Debris:AddItem(p, 3)
end

local animating: { [Model]: boolean } = {}

local function dropIn(model: Model)
	local cf, size = model:GetBoundingBox()
	local cam = workspace.CurrentCamera
	if not cam or (cam.CFrame.Position - cf.Position).Magnitude > 400 then
		return
	end
	local big = model:GetAttribute("Big") == true
	local items = {}
	for _, c in model:GetChildren() do
		if c:IsA("BasePart") then
			table.insert(items, { inst = c, home = c.CFrame })
		elseif c:IsA("Model") and not CollectionService:HasTag(c, "BuildOrbit") then
			table.insert(items, { inst = c, home = c:GetPivot() })
		end
	end
	if #items == 0 then
		burst(cf, size, big)
		return
	end
	-- front to back, so a fence or roof runs away from you as it builds
	table.sort(items, function(a, b)
		return a.home.Z < b.home.Z
	end)
	local fall = if big then 1.1 else FALL
	local height = if big then 60 else HEIGHT
	local spread = math.min(0.9, #items * 0.05)
	local function put(item, y: number)
		local target = item.home + Vector3.new(0, y, 0)
		if item.inst:IsA("Model") then
			item.inst:PivotTo(target)
		else
			item.inst.CFrame = target
		end
	end
	animating[model] = true
	for _, item in items do
		put(item, height)
	end
	local t0 = os.clock()
	local landed = false
	while model.Parent do
		local t = os.clock() - t0
		for i, item in items do
			if not item.done then
				local k = math.clamp((t - spread * (i - 1) / #items) / fall, 0, 1)
				put(item, height * (1 - bounceOut(k)))
				item.done = k >= 1
			end
		end
		if not landed and t >= fall * 0.36 then
			landed = true
			burst(cf, size, big)
			World.playSound("rbxasset://sounds/impact_water.mp3", if big then 0.9 else 0.5)
		end
		if t >= fall + spread then
			break
		end
		RunService.Heartbeat:Wait()
	end
	animating[model] = nil
end

local function onPiece(inst: Instance)
	local at = inst:GetAttribute("BuiltAt")
	if inst:IsA("Model") and type(at) == "number" and workspace:GetServerTimeNow() - at < 4 then
		task.spawn(dropIn, inst)
	end
end
CollectionService:GetInstanceAddedSignal("BuildPiece"):Connect(onPiece)

---------------------------------------------------------------------------
-- Pads: green = you can afford it, red = keep saving (your own pads only)
---------------------------------------------------------------------------
local GREEN, RED, GREY = Color3.fromRGB(70, 235, 110), Color3.fromRGB(235, 70, 70), Color3.fromRGB(130, 135, 160)

local function paintPads()
	local cash = if Store.state then Store.state.cash else 0
	for _, pad in CollectionService:GetTagged("BuildPad") do
		local top = pad:FindFirstChild("Top") :: BasePart?
		if top then
			local mine = pad:GetAttribute("Owner") == player.UserId
			top.Color = if not mine then GREY elseif cash >= (pad:GetAttribute("Cost") or math.huge) then GREEN else RED
			local gui = top:FindFirstChild("PadGui") :: BillboardGui?
			if gui then
				gui.Enabled = mine -- other players' prices would only clutter your view
			end
		end
	end
end
Store.onChanged(paintPads)
CollectionService:GetInstanceAddedSignal("BuildPad"):Connect(function()
	task.defer(paintPads)
end)

---------------------------------------------------------------------------
-- Floating pieces and the Sky Whale
---------------------------------------------------------------------------
local home: { [Instance]: CFrame } = {}
CollectionService:GetInstanceRemovedSignal("BuildBob"):Connect(function(m)
	home[m] = nil
end)

local VIEW = 450
RunService.Heartbeat:Connect(function()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local eye = cam.CFrame.Position
	local t = workspace:GetServerTimeNow()
	for _, m in CollectionService:GetTagged("BuildBob") do
		local parent = m.Parent
		if m:IsA("Model") and parent and not animating[parent :: Model] then
			local h = home[m]
			if not h then
				-- a piece that was just built starts high up: wait for dropIn to finish first
				local at = parent:GetAttribute("BuiltAt")
				if type(at) ~= "number" or t - at > 3 then
					h = m:GetPivot()
					home[m] = h
				end
			end
			if h and (h.Position - eye).Magnitude < VIEW then
				local p = h.X * 0.37 + h.Z * 0.21
				m:PivotTo(h * CFrame.new(0, math.sin(t * 0.8 + p) * 1.1, 0) * CFrame.Angles(math.sin(t * 0.5 + p) * 0.035, 0, math.cos(t * 0.6 + p) * 0.035))
			end
		end
	end
	for _, m in CollectionService:GetTagged("BuildOrbit") do
		local c, r = m:GetAttribute("Centre"), m:GetAttribute("Radius")
		if m:IsA("Model") and typeof(c) == "Vector3" and type(r) == "number" and (c - eye).Magnitude < VIEW * 1.5 then
			local a = t * 0.22
			local function at(k: number): Vector3
				return c + Vector3.new(math.cos(k) * r, math.sin(k * 2) * 4, math.sin(k) * r)
			end
			m:PivotTo(CFrame.lookAt(at(a), at(a + 0.05)) * CFrame.Angles(0, 0, math.rad(-10)))
		end
	end
end)

return BuildView
