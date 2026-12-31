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
local Look = require(Shared.Look)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Impact = require(script.Parent.Impact)

local player = Players.LocalPlayer
local Effects = {}
local LOW = Look.isLowEnd()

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

local function hueColor(t: number, value: number?): Color3
	return Color3.fromHSV(t % 1, 0.75, value or 1)
end

---------------------------------------------------------------------------
-- Auras: rings of glowing pixels orbiting special fish (tanks + followers)
---------------------------------------------------------------------------
type Aura = { folder: Folder, cubes: { Part }, radius: number, tier: number, rainbow: boolean, beam: Part?, value: number }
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
		-- in the Big Tank many of them swim together: half the cubes, and dim enough not to bloom into one glare
		local shared = CollectionService:HasTag(model, "SwimFish")
		local value = if shared then 0.6 else 1
		color = Color3.new(color.R * value, color.G * value, color.B * value)
		local cubes = {}
		for _ = 1, if shared then math.ceil(COUNTS[tier] / 2) else COUNTS[tier] do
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
		auras[model :: Model] = { folder = folder, cubes = cubes, radius = radius, tier = tier, rainbow = mutation == "Rainbow", beam = beam, value = value }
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
				c.Color = hueColor(t * 0.3 + i / n, a.value)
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
-- Shock ring of blocks racing outwards, a hard flash of light, a glow disc, flying cubes and
-- sparkles, all in the grade colour. tier 0 (mini-game slams) stays small and cheap.
local MAX_BURST_DISTANCE = 450
function Effects.burst(pos: Vector3, color: Color3, tier: number)
	local cam = workspace.CurrentCamera
	if cam and (cam.CFrame.Position - pos).Magnitude > MAX_BURST_DISTANCE then
		return -- too far away to see
	end
	local grade = math.clamp(tier or 0, 0, 4)
	local calm = Impact.calm()
	local bright = color:Lerp(Color3.new(1, 1, 1), 0.55)
	local out = Enum.EasingDirection.Out

	-- light pillar
	local pillar = cube(1, color, 0.2)
	pillar.Size = Vector3.new(2, 4, 2)
	pillar.CFrame = CFrame.new(pos)
	pillar.Parent = fxFolder
	local height = 40 + grade * 12
	TweenService:Create(pillar, TweenInfo.new(0.45, Enum.EasingStyle.Quint, out), { Size = Vector3.new(3 + grade * 0.5, height, 3 + grade * 0.5), CFrame = CFrame.new(pos + Vector3.new(0, height / 2, 0)) }):Play()
	task.delay(0.6, function()
		if pillar.Parent then
			TweenService:Create(pillar, TweenInfo.new(1.8, Enum.EasingStyle.Quad, out), { Transparency = 1, Size = Vector3.new(0.3, height + 10, 0.3) }):Play()
		end
	end)
	Debris:AddItem(pillar, 2.6)

	-- flash: one hard pop of light that dies fast, then a soft afterglow
	local core = cube(0.2, color, 1)
	core.CFrame = CFrame.new(pos + Vector3.new(0, 1.5, 0))
	local light = Instance.new("PointLight")
	light.Color = bright
	light.Range = 26 + grade * 8
	light.Brightness = if calm then 3 else 9 + grade * 2
	light.Shadows = false
	light.Parent = core
	local sparks = Instance.new("ParticleEmitter")
	sparks.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparks.Color = ColorSequence.new(bright, color)
	sparks.LightEmission = 1
	sparks.LightInfluence = 0
	sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.5), NumberSequenceKeypoint.new(0.2, 1.1), NumberSequenceKeypoint.new(1, 0) })
	sparks.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.6, 0.2), NumberSequenceKeypoint.new(1, 1) })
	sparks.Lifetime = NumberRange.new(0.7, 1.7)
	sparks.Speed = NumberRange.new(8, 18 + grade * 6)
	sparks.Drag = 2.5
	sparks.Acceleration = Vector3.new(0, -7, 0)
	sparks.SpreadAngle = Vector2.new(180, 180)
	sparks.RotSpeed = NumberRange.new(-160, 160)
	sparks.Enabled = false
	sparks.Parent = core
	core.Parent = fxFolder
	sparks:Emit(if LOW then 10 + grade * 5 else 18 + grade * 14)
	TweenService:Create(light, TweenInfo.new(0.35, Enum.EasingStyle.Quad, out), { Brightness = 2, Color = color }):Play()
	task.delay(0.4, function()
		if light.Parent then
			TweenService:Create(light, TweenInfo.new(1.6), { Brightness = 0 }):Play()
		end
	end)
	Debris:AddItem(core, 2.6)

	-- glow disc on the ground
	local reach = 9 + grade * 5
	local floor = pos - Vector3.new(0, 1.2, 0)
	local glow = cube(1, color, 0.35)
	glow.Shape = Enum.PartType.Cylinder
	glow.Size = Vector3.new(0.2, 2, 2)
	glow.CFrame = CFrame.new(floor) * CFrame.Angles(0, 0, math.pi / 2)
	glow.Parent = fxFolder
	TweenService:Create(glow, TweenInfo.new(0.55, Enum.EasingStyle.Quint, out), { Size = Vector3.new(0.05, reach * 1.7, reach * 1.7), Transparency = 1 }):Play()
	Debris:AddItem(glow, 0.7)

	-- shock ring: neon blocks shooting out in a circle, stretched along the ring
	local function shock(radius: number, dur: number, y: number, tilt: CFrame, tint: Color3)
		local n = if LOW then 12 else 14 + grade * 3
		for i = 1, n do
			local turn = tilt * CFrame.Angles(0, i / n * math.pi * 2, 0)
			local c = cube(1, tint)
			c.Size = Vector3.new(0.8, 0.7, 0.7)
			c.CFrame = CFrame.new(floor + Vector3.new(0, y, 0)) * turn * CFrame.new(0, 0, -1)
			c.Parent = fxFolder
			local arc = radius * math.pi * 2 / n
			TweenService:Create(c, TweenInfo.new(dur, Enum.EasingStyle.Quint, out), {
				CFrame = CFrame.new(floor + Vector3.new(0, y, 0)) * turn * CFrame.new(0, 0, -radius),
				Size = Vector3.new(arc * 0.85, 0.12, 0.2),
			}):Play()
			TweenService:Create(c, TweenInfo.new(dur, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Transparency = 1 }):Play()
			Debris:AddItem(c, dur + 0.1)
		end
	end
	shock(reach, 0.7, 0.3, CFrame.identity, bright)
	if grade >= 2 then
		task.delay(0.12, shock, reach * 1.5, 0.9, 2.2, CFrame.Angles(math.rad(14), 0, math.rad(10)), color)
	end
	if grade >= 4 then
		task.delay(0.26, shock, reach * 2.1, 1.2, 0.3, CFrame.identity, color)
	end

	-- chunky cubes
	for _ = 1, if LOW then 6 + grade * 3 else 10 + grade * 6 do
		local c = cube(0.6, if math.random() < 0.35 then bright else color)
		c.CFrame = CFrame.new(pos)
		c.Parent = fxFolder
		local dir = Vector3.new(math.random() - 0.5, math.random() * 0.8 + 0.2, math.random() - 0.5).Unit
		local goal = CFrame.new(pos + dir * (8 + grade * 3)) * CFrame.Angles(math.random() * 6, math.random() * 6, 0)
		TweenService:Create(c, TweenInfo.new(1.2, Enum.EasingStyle.Quad, out), { CFrame = goal, Transparency = 1, Size = Vector3.new(0.2, 0.2, 0.2) }):Play()
		Debris:AddItem(c, 1.3)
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

-- plays a named sound from client/Sfx at a place in the world (silent if that module is missing)
local function worldSound(name: string, at: Vector3)
	task.spawn(function()
		local inst = script.Parent:FindFirstChild("Sfx")
		if inst then
			pcall(function()
				require(inst).play(name, { at = at, volume = 0.6 })
			end)
		end
	end)
end

Store.Remotes:WaitForChild("Fx").OnClientEvent:Connect(function(kind, pos, color, tier)
	if kind == "hatch" then
		Effects.burst(pos, color, tier)
		-- heard from where it happened, but not over your own egg opening
		local pg = player:FindFirstChild("PlayerGui")
		local roll = pg and pg:FindFirstChild("Roll")
		if not (roll and roll:IsA("ScreenGui") and roll.Enabled) then
			worldSound("boom", pos)
		end
	elseif kind == "shell" then
		Effects.shellPop(pos, color, tier)
	end
end)

---------------------------------------------------------------------------
-- Screen effects for the opening animation
---------------------------------------------------------------------------
function Effects.flash(parent: Instance, color: Color3)
	-- comfort mode: start half see-through and in the colour itself, not a white blast
	local calm = Impact.calm()
	local f = Ui.new("Frame", { BackgroundColor3 = if calm then color else Color3.new(1, 1, 1), BackgroundTransparency = if calm then 0.6 else 0, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = parent })
	local tween = TweenService:Create(f, TweenInfo.new(0.25), { BackgroundColor3 = color, BackgroundTransparency = if calm then 0.7 else 0.3 })
	tween:Play()
	tween.Completed:Connect(function()
		TweenService:Create(f, TweenInfo.new(0.6), { BackgroundTransparency = 1 }):Play()
	end)
	Debris:AddItem(f, 1)
end

-- Spinning sunburst of pixel rays behind the fish. Returns a cleanup function.
-- Every other ray is thinner and brighter, and they fade out towards the ends.
function Effects.rays(parent: Instance, color: Color3, count: number): () -> ()
	local n = math.max(1, math.floor(count))
	-- drawn just above the parent's own background, whatever ZIndex the caller uses
	local z = if parent:IsA("GuiObject") then parent.ZIndex else 0
	local holder = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.52),
		Size = UDim2.fromScale(1.4, 1.4),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		ZIndex = z,
		Parent = parent,
	})
	for i = 1, n do
		local thin = i % 2 == 0
		local ray = Ui.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromScale(if thin then 0.03 else 0.06, if thin then 0.85 else 1),
			Rotation = i * (180 / n),
			BackgroundColor3 = if thin then color:Lerp(Color3.new(1, 1, 1), 0.45) else color,
			BackgroundTransparency = 0.45,
			BorderSizePixel = 0,
			ZIndex = z,
			Parent = holder,
		})
		Ui.new("UIGradient", {
			Rotation = 90,
			Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.35, 0.1), NumberSequenceKeypoint.new(0.65, 0.1), NumberSequenceKeypoint.new(1, 1) }),
			Parent = ray,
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
	for _ = 1, if LOW then math.ceil(count * 0.5) else count do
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

-- Camera shake. Runs through client/Impact, so it also works seated in a boat and stays off in
-- comfort mode.
function Effects.shake(duration: number, magnitude: number)
	Impact.shake(magnitude, duration)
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
