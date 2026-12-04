-- Special-grade effects (all client-side): orbiting voxel auras on rare fish, light beacons on
-- rare eggs in the ocean, hatch bursts in the world, and screen effects for the opening animation.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Debris = game:GetService("Debris")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local ClamBuilder = require(Shared.ClamBuilder)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)

local player = Players.LocalPlayer
local Effects = {}

local fxFolder = Instance.new("Folder")
fxFolder.Name = "LocalEffects"
fxFolder.Parent = workspace

local function cube(size: number, color: Color3, transparency: number?): Part
	local p = Instance.new("Part")
	p.Size = Vector3.new(size, size, size)
	p.Color = color
	p.Material = Enum.Material.Neon
	p.Transparency = transparency or 0
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	return p
end

local function hueColor(t: number): Color3
	return Color3.fromHSV(t % 1, 0.75, 1)
end

---------------------------------------------------------------------------
-- Auras: rings of glowing pixels orbiting special fish (tanks + followers)
---------------------------------------------------------------------------
type Aura = { folder: Folder, cubes: { Part }, radius: number, tier: number, rainbow: boolean, beam: Part? }
local auras: { [Model]: Aura } = {}
local COUNTS = { 4, 6, 9, 14 }

local function addAura(model: Instance)
	if not model:IsA("Model") then
		return
	end
	task.defer(function()
		if not model.Parent or auras[model :: Model] then
			return
		end
		local rarity = model:GetAttribute("Rarity")
		local mutation = model:GetAttribute("Mutation") or "Normal"
		local tier = Config.gradeTier(rarity, mutation)
		if tier < 1 then
			return
		end
		local follower = CollectionService:HasTag(model, "FollowerFish") or CollectionService:HasTag(model, "SwimFish")
		local _, size = (model :: Model):GetBoundingBox()
		local folder = Instance.new("Folder")
		folder.Name = "Aura"
		folder.Parent = fxFolder
		local color = Config.gradeColor(rarity, mutation)
		local cubes = {}
		for _ = 1, COUNTS[tier] do
			local c = cube(if follower then 0.22 else 0.38, color)
			c.Parent = folder
			table.insert(cubes, c)
		end
		local beam: Part? = nil
		if tier >= 3 and not follower then
			-- a pillar of light shooting up out of the tank
			local b = cube(1, color, 0.6)
			b.Size = Vector3.new(1.4, 24, 1.4)
			local light = Instance.new("PointLight")
			light.Color = color
			light.Range = 16
			light.Brightness = 2
			light.Parent = b
			b.Parent = folder
			beam = b
		end
		local radius = if follower then math.max(size.X, size.Z) * 0.55 + 0.6 else 3.1
		auras[model :: Model] = { folder = folder, cubes = cubes, radius = radius, tier = tier, rainbow = mutation == "Rainbow", beam = beam }
	end)
end

for _, tag in { "TankFish", "FollowerFish", "SwimFish" } do
	CollectionService:GetInstanceAddedSignal(tag):Connect(addAura)
	for _, m in CollectionService:GetTagged(tag) do
		addAura(m)
	end
end

local function updateAuras(t: number)
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for model, a in auras do
		if not model.Parent then
			a.folder:Destroy()
			auras[model] = nil
			continue
		end
		local center = model:GetPivot().Position
		if (center - camPos).Magnitude > 220 then
			continue
		end
		local n = #a.cubes
		for i, c in a.cubes do
			local ang = t * (1.2 + a.tier * 0.25) + i * (math.pi * 2 / n)
			local off
			if a.tier >= 4 and i % 2 == 0 then
				-- second, vertical ring spinning the other way
				off = Vector3.new(math.cos(-ang) * a.radius * 0.8, math.sin(-ang) * a.radius * 0.8, 0)
			else
				off = Vector3.new(math.cos(ang) * a.radius, math.sin(ang * 2) * 0.5, math.sin(ang) * a.radius)
			end
			c.CFrame = CFrame.new(center + off) * CFrame.Angles(t * 2 + i, t * 3, 0)
			if a.rainbow then
				c.Color = hueColor(t * 0.3 + i / n)
			end
		end
		local b = a.beam
		if b then
			b.CFrame = CFrame.new(center + Vector3.new(0, 15, 0))
			b.Transparency = 0.55 + math.sin(t * 3) * 0.1
			if a.rainbow then
				b.Color = hueColor(t * 0.3)
			end
		end
	end
end

---------------------------------------------------------------------------
-- Beacons: rare eggs in the ocean shoot a pillar of light up through the water
---------------------------------------------------------------------------
local function addBeacon(model: Instance)
	if not model:IsA("Model") then
		return
	end
	task.defer(function()
		if not model:GetAttribute("Special") then
			return
		end
		local root = (model :: Model).PrimaryPart or model:WaitForChild("Root", 10) :: BasePart?
		if not root or root:FindFirstChild("Beacon") then
			return
		end
		local color = ClamBuilder.shellColor(model:GetAttribute("Rarity"), model:GetAttribute("Variant"))
		local a0 = Instance.new("Attachment")
		a0.Position = Vector3.new(0, 4, 0)
		a0.Parent = root
		local a1 = Instance.new("Attachment")
		a1.Position = Vector3.new(0, 150, 0)
		a1.Parent = root
		local beam = Instance.new("Beam")
		beam.Name = "Beacon"
		beam.Attachment0 = a0
		beam.Attachment1 = a1
		beam.Width0 = 3
		beam.Width1 = 2
		beam.FaceCamera = true
		beam.LightEmission = 1
		beam.LightInfluence = 0
		beam.Segments = 1
		beam.Color = ColorSequence.new(color)
		-- faint near the egg (so it doesn't blind you up close), bright higher up, fading at the top
		beam.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.95),
			NumberSequenceKeypoint.new(0.12, 0.35),
			NumberSequenceKeypoint.new(0.7, 0.55),
			NumberSequenceKeypoint.new(1, 1),
		})
		beam.Parent = root
		local ring = cube(1, color, 0.6)
		ring.Name = "BeaconRing"
		ring.Size = Vector3.new(9, 0.25, 9)
		ring.CFrame = root.CFrame * CFrame.new(0, 0.2, 0)
		ring.Parent = model
	end)
end

task.spawn(function()
	local clams = workspace:WaitForChild("Clams")
	clams.ChildAdded:Connect(addBeacon)
	for _, m in clams:GetChildren() do
		addBeacon(m)
	end
end)

---------------------------------------------------------------------------
-- World hatch burst (someone opened a special egg)
---------------------------------------------------------------------------
function Effects.burst(pos: Vector3, color: Color3, tier: number)
	local pillar = cube(1, color, 0.2)
	pillar.Size = Vector3.new(2, 4, 2)
	pillar.CFrame = CFrame.new(pos)
	local light = Instance.new("PointLight")
	light.Color = color
	light.Range = 30
	light.Brightness = 5
	light.Parent = pillar
	pillar.Parent = fxFolder
	TweenService:Create(pillar, TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = Vector3.new(3, 70, 3), CFrame = CFrame.new(pos + Vector3.new(0, 35, 0)) }):Play()
	task.delay(0.6, function()
		TweenService:Create(pillar, TweenInfo.new(2), { Transparency = 1, Size = Vector3.new(0.5, 80, 0.5) }):Play()
		TweenService:Create(light, TweenInfo.new(2), { Brightness = 0 }):Play()
	end)
	Debris:AddItem(pillar, 3)
	for _ = 1, 10 + tier * 6 do
		local c = cube(0.6, color)
		c.CFrame = CFrame.new(pos)
		c.Parent = fxFolder
		local dir = Vector3.new(math.random() - 0.5, math.random() * 0.8 + 0.2, math.random() - 0.5).Unit
		local goal = CFrame.new(pos + dir * (8 + tier * 3)) * CFrame.Angles(math.random() * 6, math.random() * 6, 0)
		TweenService:Create(c, TweenInfo.new(1.2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { CFrame = goal, Transparency = 1, Size = Vector3.new(0.2, 0.2, 0.2) }):Play()
		Debris:AddItem(c, 1.3)
	end
	if tier >= 4 then
		local wave = cube(1, color, 0.2)
		wave.Size = Vector3.new(2, 0.3, 2)
		wave.CFrame = CFrame.new(pos - Vector3.new(0, 2, 0))
		wave.Parent = fxFolder
		TweenService:Create(wave, TweenInfo.new(1.5), { Size = Vector3.new(60, 0.3, 60), Transparency = 1 }):Play()
		Debris:AddItem(wave, 1.6)
	end
end

-- A Seashell picked up in the sea: a small coral sparkle and "+N" floating up (amount = n).
function Effects.shellPop(pos: Vector3, color: Color3, amount: number)
	for i = 1, 12 do
		local c = cube(0.45, if i % 2 == 0 then color else Color3.fromRGB(255, 240, 225), 0)
		c.Material = Enum.Material.Neon
		c.CFrame = CFrame.new(pos)
		c.Parent = fxFolder
		local a = i / 12 * math.pi * 2
		local goal = CFrame.new(pos + Vector3.new(math.cos(a) * 4, 2 + (i % 3), math.sin(a) * 4)) * CFrame.Angles(a, a, 0)
		TweenService:Create(c, TweenInfo.new(0.8, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { CFrame = goal, Transparency = 1, Size = Vector3.new(0.1, 0.1, 0.1) }):Play()
		Debris:AddItem(c, 0.9)
	end
	local anchor = cube(0.2, color, 1)
	anchor.CFrame = CFrame.new(pos)
	anchor.Parent = fxFolder
	local bb = Ui.new("BillboardGui", { Size = UDim2.fromOffset(160, 50), AlwaysOnTop = true, StudsOffset = Vector3.new(0, 2, 0), Parent = anchor })
	local l = Ui.label({ Size = UDim2.fromScale(1, 1), Text = "+" .. tostring(amount) .. " 🐚", TextColor3 = Color3.fromRGB(255, 220, 205), Parent = bb })
	TweenService:Create(bb, TweenInfo.new(1.4, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { StudsOffset = Vector3.new(0, 7, 0) }):Play()
	TweenService:Create(l, TweenInfo.new(1.4), { TextTransparency = 1 }):Play()
	Debris:AddItem(anchor, 1.5)
end

Store.Remotes:WaitForChild("Fx").OnClientEvent:Connect(function(kind, pos, color, tier)
	if kind == "hatch" then
		Effects.burst(pos, color, tier)
	elseif kind == "shell" then
		Effects.shellPop(pos, color, tier)
	end
end)

---------------------------------------------------------------------------
-- Screen effects for the opening animation
---------------------------------------------------------------------------
function Effects.flash(parent: Instance, color: Color3)
	local f = Ui.new("Frame", { BackgroundColor3 = Color3.new(1, 1, 1), BackgroundTransparency = 0, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = parent })
	local tween = TweenService:Create(f, TweenInfo.new(0.25), { BackgroundColor3 = color, BackgroundTransparency = 0.3 })
	tween:Play()
	tween.Completed:Connect(function()
		TweenService:Create(f, TweenInfo.new(0.6), { BackgroundTransparency = 1 }):Play()
	end)
	Debris:AddItem(f, 1)
end

-- Spinning sunburst of pixel rays behind the fish. Returns a cleanup function.
function Effects.rays(parent: Instance, color: Color3, count: number): () -> ()
	local holder = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.52),
		Size = UDim2.fromScale(1.4, 1.4),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		ZIndex = 0,
		Parent = parent,
	})
	for i = 1, count do
		Ui.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromScale(0.05, 1),
			Rotation = i * (180 / count),
			BackgroundColor3 = color,
			BackgroundTransparency = 0.55,
			BorderSizePixel = 0,
			ZIndex = 0,
			Parent = holder,
		})
	end
	local conn = RunService.RenderStepped:Connect(function(dt)
		holder.Rotation += dt * 25
	end)
	return function()
		conn:Disconnect()
		holder:Destroy()
	end
end

-- Pixel confetti raining down the screen.
function Effects.confetti(parent: Instance, colors: { Color3 }, count: number)
	for _ = 1, count do
		local size = math.random(8, 16)
		local c = Ui.new("Frame", {
			Position = UDim2.new(math.random(), 0, -0.05, 0),
			Size = UDim2.fromOffset(size, size),
			BackgroundColor3 = colors[math.random(1, #colors)],
			BorderSizePixel = 0,
			Rotation = math.random(0, 90),
			ZIndex = 15,
			Parent = parent,
		})
		local dur = 1.6 + math.random() * 1.6
		TweenService:Create(c, TweenInfo.new(dur, Enum.EasingStyle.Quad, Enum.EasingDirection.In), {
			Position = UDim2.new(c.Position.X.Scale + (math.random() - 0.5) * 0.3, 0, 1.05, 0),
			Rotation = c.Rotation + math.random(-360, 360),
		}):Play()
		Debris:AddItem(c, dur)
	end
end

-- Camera shake through the humanoid's CameraOffset.
function Effects.shake(duration: number, magnitude: number)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not humanoid then
		return
	end
	local h = humanoid :: Humanoid
	local t0 = os.clock()
	local conn: RBXScriptConnection
	conn = RunService.RenderStepped:Connect(function()
		local e = os.clock() - t0
		if e > duration or not h.Parent then
			h.CameraOffset = Vector3.zero
			conn:Disconnect()
			return
		end
		local m = magnitude * (1 - e / duration)
		h.CameraOffset = Vector3.new((math.random() - 0.5) * m, (math.random() - 0.5) * m, 0)
	end)
end

function Effects.sound(id: string, volume: number)
	local s = Instance.new("Sound")
	s.SoundId = id
	s.Volume = volume
	s.Parent = workspace.CurrentCamera
	s:Play()
	Debris:AddItem(s, 5)
end

RunService.RenderStepped:Connect(function()
	updateAuras(os.clock())
end)

return Effects
