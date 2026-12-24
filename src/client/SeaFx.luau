-- Feel of moving through the lagoon: boat wakes (foam and a V on the surface, bubble jets below it),
-- the speed feeling while you sail (wider view, a slight camera lean, speed streaks), a headlight that
-- works harder in the dark, and sand puffs / splashes on foot. Local decoration only: nothing here
-- touches how a boat drives.
--   * client/Boats writes what your boat is doing into SeaFx.sail every frame; client/Moments sets
--     SeaFx.danger(0..1) while a guardian hunts you. Both also use the small pooled world effects below
--     (puff, spark, chunks, ring, splash, fireworks), so nothing new is built during a chase.
--   * Field of view: this file is the only one that holds a different view for long. The resting view
--     is kept in the camera attribute "BaseFov" and given back whenever you are not sailing. Impact's
--     kicks are added after ours in the same frame and taken off again before the next one.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Ui = require(script.Parent.Ui)
local Impact = require(script.Parent.Impact)

local player = Players.LocalPlayer
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local LOW = Look.isLowEnd()
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local SQUARE = "rbxasset://textures/particles/SquareParticle.png"
local BUBBLE = "rbxasset://textures/whiteCircle.png"
local FOAM = rgb(236, 252, 255)
local SAND = rgb(240, 216, 164)
local WATER_Y = Config.WATER_Y

local SeaFx = {}
-- your boat right now (nil boat = not sailing). turn = radians per second, + = left
SeaFx.sail = { boat = nil :: Model?, root = nil :: BasePart?, speed = 0, cap = 16, turn = 0 }

-- Other new modules are looked up on first use: if one is missing, that part is simply silent.
local loaded: { [string]: any } = {}
function SeaFx.module(name: string): any
	if loaded[name] == nil then
		local m = script.Parent:FindFirstChild(name)
		if not m then
			return nil
		end
		local ok, mod = pcall(require, m)
		loaded[name] = if ok and type(mod) == "table" then mod else false
	end
	return loaded[name] or nil
end
function SeaFx.sound(name: string, opts: { [string]: any }?)
	local sfx = SeaFx.module("Sfx")
	if sfx and sfx.play then
		pcall(sfx.play, name, opts or {})
	end
end

local folder = Instance.new("Folder")
folder.Name = "SeaFx"
folder.Parent = workspace

local function ghost(name: string): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Transparency = 1
	p.Size = Vector3.one
	return p
end

local function emitter(parent: Instance, props: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Rate = 0
	e.LightInfluence = 0.4
	for k, v in props do
		(e :: any)[k] = v
	end
	e.Parent = parent
	return e
end

local function seq(...: number): NumberSequence
	local t = { ... }
	local points = {}
	for i = 1, #t, 2 do
		table.insert(points, NumberSequenceKeypoint.new(t[i], t[i + 1]))
	end
	return NumberSequence.new(points)
end

local function eye(): Vector3
	local cam = workspace.CurrentCamera
	return if cam then cam.CFrame.Position else Vector3.zero
end

---------------------------------------------------------------------------
-- Pooled one-shot effects
---------------------------------------------------------------------------
local FX_RANGE = 320
type Slot = { part: Part, dust: ParticleEmitter, spark: ParticleEmitter, chunk: ParticleEmitter, light: PointLight, glow: number }
local slots: { Slot } = {}
local nextSlot = 0

local function buildSlot(): Slot
	local part = ghost("Burst")
	local dust = emitter(part, {
		Texture = SMOKE,
		Size = seq(0, 0.8, 0.4, 2.4, 1, 3.4),
		Transparency = seq(0, 0.35, 0.5, 0.6, 1, 1),
		Lifetime = NumberRange.new(0.6, 1.2),
		Drag = 3,
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-50, 50),
		Acceleration = Vector3.new(0, 1.5, 0),
		LightInfluence = 0.7,
	})
	local spark = emitter(part, {
		Texture = SPARKLE,
		LightEmission = 1,
		LightInfluence = 0,
		Size = seq(0, 0.4, 0.2, 1.1, 1, 0),
		Transparency = seq(0, 0, 0.6, 0.2, 1, 1),
		Lifetime = NumberRange.new(0.6, 1.4),
		Drag = 2.5,
		SpreadAngle = Vector2.new(180, 180),
		RotSpeed = NumberRange.new(-160, 160),
		Acceleration = Vector3.new(0, -8, 0),
	})
	local chunk = emitter(part, {
		Texture = SQUARE,
		Size = seq(0, 0.55, 0.7, 0.45, 1, 0),
		Transparency = NumberSequence.new(0),
		Lifetime = NumberRange.new(0.8, 1.6),
		Drag = 1.2,
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-320, 320),
		SpreadAngle = Vector2.new(55, 55),
		Acceleration = Vector3.new(0, -34, 0),
		LightEmission = 0.3,
		LightInfluence = 0,
	})
	local light = Instance.new("PointLight")
	light.Shadows = false
	light.Brightness = 0
	light.Enabled = false
	light.Parent = part
	part.Parent = folder
	return { part = part, dust = dust, spark = spark, chunk = chunk, light = light, glow = 0 }
end

local function take(pos: Vector3): Slot?
	if (eye() - pos).Magnitude > FX_RANGE then
		return nil
	end
	local n = if LOW then 5 else 9
	nextSlot = nextSlot % n + 1
	local s = slots[nextSlot]
	if not s then
		s = buildSlot()
		slots[nextSlot] = s
	end
	s.part.CFrame = CFrame.new(pos)
	return s
end

local function amount(n: number): number
	return math.max(1, math.floor(if LOW then n * 0.5 else n))
end

-- a cloud of sand (or foam) rolling outwards along the ground
function SeaFx.puff(pos: Vector3, color: Color3?, count: number, power: number?)
	local s = take(pos)
	if s then
		local p = power or 7
		s.dust.Color = ColorSequence.new(color or SAND)
		s.dust.Speed = NumberRange.new(p * 0.4, p)
		s.dust.SpreadAngle = Vector2.new(85, 85)
		s.dust:Emit(amount(count))
	end
end

-- bright sparks flying every way, with a glow that fades
function SeaFx.spark(pos: Vector3, color: Color3, count: number, power: number?)
	local s = take(pos)
	if s then
		local p = power or 14
		s.spark.Color = ColorSequence.new(color:Lerp(WHITE, 0.55), color)
		s.spark.Speed = NumberRange.new(p * 0.45, p)
		s.spark:Emit(amount(count))
		s.light.Color = color
		s.light.Range = math.clamp(p * 1.6, 12, 45)
		s.glow = if Impact.calm() then 1.5 else 4
		s.light.Brightness = s.glow
		s.light.Enabled = true
	end
end

-- tumbling square confetti thrown up out of a spot
function SeaFx.chunks(pos: Vector3, colors: { Color3 }, count: number, power: number?)
	for _, color in colors do
		local s = take(pos)
		if not s then
			return
		end
		local p = power or 22
		s.chunk.Color = ColorSequence.new(color)
		s.chunk.Speed = NumberRange.new(p * 0.55, p)
		s.chunk:Emit(amount(count / #colors))
	end
end

-- a flat ring racing outwards
type Ring = { part: Part, art: CylinderHandleAdornment, t0: number, dur: number, radius: number, wide: number, alpha: number }
local rings: { Ring } = {}
local nextRing = 0
function SeaFx.ring(pos: Vector3, color: Color3, radius: number, seconds: number, wide: number?, alpha: number?)
	if (eye() - pos).Magnitude > FX_RANGE then
		return
	end
	nextRing = nextRing % 8 + 1
	local r = rings[nextRing]
	if not r then
		local part = ghost("Ring")
		local art = Instance.new("CylinderHandleAdornment")
		art.Adornee = part
		art.Height = 0.12
		art.CFrame = CFrame.Angles(math.pi / 2, 0, 0) -- the adornment's axis is Z: lay it flat
		art.Parent = part
		part.Parent = folder
		r = { part = part, art = art, t0 = 0, dur = 1, radius = 1, wide = 1, alpha = 0 }
		rings[nextRing] = r
	end
	r.part.CFrame = CFrame.new(pos)
	r.art.Color3 = color
	r.art.Radius, r.art.InnerRadius = 0.4, 0.1
	r.art.Transparency = alpha or 0.1
	r.art.Visible = true
	r.t0, r.dur, r.radius, r.wide, r.alpha = os.clock(), math.max(seconds, 0.05), radius, wide or 1.2, alpha or 0.1
end

-- breaking the surface: rings on the water, a ring of foam and drops thrown up
function SeaFx.splash(pos: Vector3, size: number)
	local at = Vector3.new(pos.X, WATER_Y + 0.12, pos.Z)
	SeaFx.ring(at, FOAM, 5 * size, 0.7, 1.1 * size, 0.2)
	task.delay(0.14, SeaFx.ring, at, FOAM, 8 * size, 0.95, 0.6 * size, 0.45)
	SeaFx.puff(at, FOAM, 12 * size, 10 * size)
	SeaFx.chunks(at, { FOAM, rgb(170, 232, 245) }, 16 * size, 20 * math.sqrt(size))
	SeaFx.sound("splash", { at = at, volume = math.clamp(0.35 * size, 0.2, 0.7), pitchVary = 0.1 })
end

-- a small firework show over a spot (escapes, rebirths)
local SHOW = { rgb(255, 205, 95), rgb(255, 120, 150), rgb(110, 230, 255), rgb(140, 240, 150), rgb(200, 140, 255) }
function SeaFx.fireworks(pos: Vector3, shells: number)
	task.spawn(function()
		local calm = Impact.calm()
		for i = 1, math.min(shells, 9) do
			local side = if i % 2 == 0 then 1 else -1
			local at = pos + Vector3.new(side * (6 + math.random() * 12), 14 + math.random() * 9, (math.random() - 0.5) * 16)
			local color = SHOW[(i - 1) % #SHOW + 1]
			SeaFx.spark(at, color, if calm then 26 else 48, 26)
			SeaFx.sound("boom", { at = at, volume = 0.3, pitch = 1.5, pitchVary = 0.2 })
			task.wait(0.16 + math.random() * 0.16)
		end
	end)
end

---------------------------------------------------------------------------
-- Wakes: every boat close enough gets a rig on its hull (it goes away with the boat)
---------------------------------------------------------------------------
type Rig = {
	boat: Model,
	root: BasePart,
	base: Attachment,
	jet: ParticleEmitter,
	streak: ParticleEmitter,
	foam: ParticleEmitter,
	spray: ParticleEmitter,
	top: Attachment,
	bow: Attachment,
	left: Attachment,
	right: Attachment,
	ribbon: Trail,
	len: number,
	wide: number,
	blockAt: number,
	shallow: boolean,
	trail: ParticleEmitter?,
}
local rigs: { [Model]: Rig } = {}
local WAKE_RANGE = 170
local MAX_RIGS = if LOW then 2 else 6

local function attach(root: BasePart, name: string, at: Vector3): Attachment
	local a = Instance.new("Attachment")
	a.Name = name
	a.Position = at
	a.Parent = root
	return a
end

local function buildRig(boat: Model, root: BasePart): Rig
	-- the server makes Root 0.8 x the hull's size
	local len, wide = root.Size.Z / 0.8, root.Size.X / 0.8
	local base = attach(root, "WakeStern", Vector3.new(0, -0.3, len / 2))
	base.CFrame = CFrame.new(base.Position) * CFrame.Angles(0, math.pi, 0) -- front = backwards
	local jet = emitter(base, {
		Texture = BUBBLE,
		Color = ColorSequence.new(rgb(225, 250, 255), rgb(150, 230, 245)),
		Size = seq(0, 0.18, 0.5, 0.42, 1, 0.12),
		Transparency = seq(0, 0.35, 0.7, 0.55, 1, 1),
		Lifetime = NumberRange.new(0.5, 1.3),
		SpreadAngle = Vector2.new(16, 16),
		EmissionDirection = Enum.NormalId.Front,
		Acceleration = Vector3.new(0, 5, 0),
		Drag = 1.6,
		LightEmission = 0.4,
	})
	local streak = emitter(base, {
		Texture = SMOKE,
		Color = ColorSequence.new(rgb(210, 246, 255)),
		Size = seq(0, wide * 0.18, 1, wide * 0.5),
		Transparency = seq(0, 0.75, 0.4, 0.85, 1, 1),
		Lifetime = NumberRange.new(0.35, 0.7),
		SpreadAngle = Vector2.new(8, 8),
		EmissionDirection = Enum.NormalId.Front,
		Rotation = NumberRange.new(0, 360),
		Drag = 2,
	})
	local top = attach(root, "WakeTop", Vector3.new(0, 2, len / 2))
	local foam = emitter(top, {
		Texture = SMOKE,
		Color = ColorSequence.new(FOAM),
		Size = seq(0, wide * 0.25, 1, wide * 0.7),
		Transparency = seq(0, 0.35, 0.5, 0.65, 1, 1),
		Lifetime = NumberRange.new(0.7, 1.4),
		Speed = NumberRange.new(0.5, 2),
		SpreadAngle = Vector2.new(80, 80),
		Rotation = NumberRange.new(0, 360),
		Drag = 2,
	})
	local bow = attach(root, "WakeBow", Vector3.new(0, 2, -len * 0.42))
	local spray = emitter(bow, {
		Texture = SQUARE,
		Color = ColorSequence.new(FOAM, rgb(170, 232, 245)),
		Size = seq(0, 0.32, 1, 0.08),
		Transparency = seq(0, 0.1, 0.7, 0.3, 1, 1),
		Lifetime = NumberRange.new(0.35, 0.7),
		SpreadAngle = Vector2.new(65, 40),
		EmissionDirection = Enum.NormalId.Top,
		Acceleration = Vector3.new(0, -36, 0),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-200, 200),
	})
	local left = attach(root, "WakeLeft", Vector3.new(-wide * 0.42, 2, len * 0.45))
	local right = attach(root, "WakeRight", Vector3.new(wide * 0.42, 2, len * 0.45))
	local ribbon = Instance.new("Trail")
	ribbon.Name = "WakeRibbon"
	ribbon.Attachment0, ribbon.Attachment1 = left, right -- side by side, so the ribbon lies flat on the water
	ribbon.Color = ColorSequence.new(FOAM, rgb(190, 238, 246))
	ribbon.Transparency = seq(0, 0.55, 0.4, 0.75, 1, 1)
	ribbon.WidthScale = seq(0, 0.8, 1, 2.2)
	ribbon.Lifetime = 1.5
	ribbon.MinLength = 0.4
	ribbon.LightEmission = 0.1
	ribbon.LightInfluence = 0.6
	ribbon.Enabled = false
	ribbon.Parent = root
	local bubbles = boat:FindFirstChild("Bubbles")
	return {
		boat = boat, root = root, base = base, jet = jet, streak = streak, foam = foam, spray = spray, top = top, bow = bow,
		left = left, right = right, ribbon = ribbon, len = len, wide = wide, blockAt = 0, shallow = false,
		trail = if bubbles then bubbles:FindFirstChildOfClass("ParticleEmitter") else nil,
	}
end

local function dropRig(boat: Model)
	local rig = rigs[boat]
	if rig then
		rigs[boat] = nil
		for _, i in { rig.base, rig.top, rig.bow, rig.left, rig.right, rig.ribbon } do
			(i :: Instance):Destroy()
		end
	end
end

-- The V behind a boat: chunky foam blocks that drift out sideways, spread and melt away.
local BLOCKS = if LOW then 20 else 44
type Block = { part: Part, t0: number, dur: number, from: CFrame, out: Vector3, size: number }
local blocks: { Block } = {}
local nextBlock = 0
local function foamBlock(cf: CFrame, out: Vector3, size: number)
	nextBlock = nextBlock % BLOCKS + 1
	local b = blocks[nextBlock]
	if not b then
		local part = ghost("Foam")
		part.Color = FOAM
		part.Material = Enum.Material.SmoothPlastic
		part.Parent = folder
		b = { part = part, t0 = 0, dur = 1, from = cf, out = out, size = size }
		blocks[nextBlock] = b
	end
	b.t0, b.dur, b.from, b.out, b.size = os.clock(), 1.1 + math.random() * 0.4, cf, out, size
end

local function flatDir(v: Vector3): Vector3
	local f = Vector3.new(v.X, 0, v.Z)
	return if f.Magnitude > 0.01 then f.Unit else Vector3.zAxis
end

local splashAt = 0
local function updateRig(rig: Rig, now: number)
	local root = rig.root
	local vel = root.AssemblyLinearVelocity
	local speed = Vector3.new(vel.X, 0, vel.Z).Magnitude
	local pos = root.Position
	local go = math.clamp((speed - 4) / 55, 0, 1) -- 0 = drifting, 1 = flat out in a fast boat
	local moving = speed > 4
	local subTop = Config.subTopAt(pos.Z)
	local open = subTop > WATER_Y - Config.Boats.SURFACE_GAP - 0.1 -- not under a cave roof
	-- a sub always keeps its middle a little under the surface: this close to the top the hull breaks it
	local shallow = open and pos.Y > subTop - (if rig.shallow then 2.4 else 1.2)
	if shallow ~= rig.shallow then
		rig.shallow = shallow
		if now - splashAt > 1.2 and moving then
			splashAt = now
			SeaFx.splash(pos, if shallow then 1.2 else 0.8)
		end
	end

	rig.jet.Rate = if moving then (if LOW then 14 else 30) + go * (if LOW then 20 else 70) else 0
	rig.jet.Speed = NumberRange.new(6 + go * 14, 10 + go * 26)
	rig.streak.Rate = if go > 0.25 then (if LOW then 6 else 16) * go else 0
	rig.streak.Speed = NumberRange.new(4 + go * 10, 8 + go * 16)
	if rig.trail then
		rig.trail.Rate = if moving then 18 + go * 22 else 5 -- the hull's own trickle of bubbles
	end

	rig.ribbon.Enabled = shallow and moving
	rig.foam.Rate = if shallow and moving then (if LOW then 6 else 12) + go * 22 else 0
	rig.spray.Rate = if shallow and speed > 14 then (if LOW then 10 else 22) + go * 45 else 0
	if shallow then
		rig.spray.Speed = NumberRange.new(7 + go * 6, 12 + go * 12)
		-- keep the wake on the water while the hull leans and bobs under it
		local look = flatDir(root.CFrame.LookVector)
		local side = Vector3.new(-look.Z, 0, look.X)
		local flat = Vector3.new(pos.X, WATER_Y + 0.08, pos.Z)
		local back = flat - look * rig.len * 0.45
		rig.top.WorldPosition = back
		rig.bow.WorldPosition = flat + look * rig.len * 0.42
		rig.left.WorldPosition = back - side * rig.wide * 0.42
		rig.right.WorldPosition = back + side * rig.wide * 0.42
		if speed > 8 and now >= rig.blockAt then
			rig.blockAt = now + math.clamp(3.2 / speed, 0.05, 0.25)
			for _, s in { -1, 1 } do
				local from = CFrame.lookAt(flat + look * rig.len * 0.3 + side * s * rig.wide * 0.45, flat + look * (rig.len * 0.3 + 5) + side * s * rig.wide * 0.45)
				foamBlock(from, side * s * (4 + speed * 0.13) - look * 0.5, 0.5 + go * 0.7)
			end
		end
	end
end

local scanAt = 0
local function scanBoats()
	local boats = workspace:FindFirstChild("Boats")
	local from = eye()
	local near: { { boat: Model, root: BasePart, d: number } } = {}
	if boats then
		for _, m in boats:GetChildren() do
			local root = m:IsA("Model") and m:FindFirstChild("Root")
			if root and root:IsA("BasePart") then
				local d = if m:GetAttribute("Owner") == player.UserId then -1 else (root.Position - from).Magnitude
				if d < WAKE_RANGE then
					table.insert(near, { boat = m :: Model, root = root, d = d })
				end
			end
		end
	end
	table.sort(near, function(a, b)
		return a.d < b.d
	end)
	local keep: { [Model]: boolean } = {}
	for i = 1, math.min(#near, MAX_RIGS) do
		local n = near[i]
		keep[n.boat] = true
		local rig = rigs[n.boat]
		if rig and rig.root ~= n.root then -- it streamed out and in again
			dropRig(n.boat)
			rig = nil
		end
		if not rig then
			rigs[n.boat] = buildRig(n.boat, n.root)
		end
	end
	for boat in rigs do
		if not keep[boat] then
			dropRig(boat)
		end
	end
end

---------------------------------------------------------------------------
-- Headlight: brighter and longer in the dark, with a soft beam you can see in the water
---------------------------------------------------------------------------
local lamp: { boat: Model, light: SpotLight, bright: number, range: number, beam: Beam, a0: Attachment, a1: Attachment, shown: number }? = nil
local function dropLamp()
	if lamp then
		if lamp.light.Parent then
			lamp.light.Brightness, lamp.light.Range = lamp.bright, lamp.range
		end
		lamp.a0:Destroy()
		lamp.a1:Destroy()
		lamp.beam:Destroy()
		lamp = nil
	end
end

local function darkness(pos: Vector3): number
	local dark = 0
	local sky = SeaFx.module("Sky")
	if sky and sky.night then
		local ok, n = pcall(sky.night)
		if ok and type(n) == "number" then
			dark = n * 0.8
		end
	end
	local zone = Config.biomeAtZ(pos.Z)
	local b = zone and Config.Biomes[zone]
	if b then
		dark = math.max(dark, if b.cave then 1 else math.clamp(((b.indexInWorld or 1) - 3) / 3, 0, 1))
	end
	return dark
end

local darkNow = 0
local function updateLamp(dt: number)
	local boat, root = SeaFx.sail.boat, SeaFx.sail.root
	if lamp and (lamp.boat ~= boat or not lamp.light.Parent) then
		dropLamp()
	end
	if not boat or not root or not root.Parent then
		return
	end
	if not lamp then
		local part = boat:FindFirstChild("Lamp")
		local light = part and part:FindFirstChildOfClass("SpotLight")
		if not light then
			return
		end
		local len = root.Size.Z / 0.8
		local a0 = attach(root, "BeamFrom", Vector3.new(0, 0.6, -len / 2))
		local a1 = attach(root, "BeamTo", Vector3.new(0, -2.5, -len / 2 - 26))
		local beam = Instance.new("Beam")
		beam.Name = "Headlight"
		beam.Attachment0, beam.Attachment1 = a0, a1
		beam.FaceCamera = true
		beam.Segments = 4
		beam.Width0, beam.Width1 = 0.8, 13
		beam.LightEmission = 1
		beam.LightInfluence = 0
		beam.Color = ColorSequence.new(rgb(255, 236, 180), rgb(190, 240, 235))
		beam.Transparency = NumberSequence.new(1)
		beam.Enabled = false
		beam.Parent = root
		lamp = { boat = boat, light = light, bright = light.Brightness, range = light.Range, beam = beam, a0 = a0, a1 = a1, shown = -1 }
		darkNow = 0
	end
	local l = lamp :: any
	darkNow += (darkness(root.Position) - darkNow) * math.min(1, dt * 1.5)
	if math.abs(darkNow - l.shown) < 0.02 then
		return
	end
	l.shown = darkNow
	l.light.Brightness = l.bright * (1 + 1.6 * darkNow)
	l.light.Range = math.min(60, l.range + 15 * darkNow)
	l.beam.Enabled = darkNow > 0.05
	l.beam.Transparency = seq(0, 1 - 0.34 * darkNow, 0.35, 1 - 0.16 * darkNow, 1, 1)
end

---------------------------------------------------------------------------
-- The speed feeling: wider view, a small lean into turns, streaks at the edges of the screen
---------------------------------------------------------------------------
local streakGui = Ui.new("ScreenGui", { Name = "SeaStreaks", ResetOnSpawn = false, DisplayOrder = -2, ScreenInsets = Enum.ScreenInsets.None, Parent = player:WaitForChild("PlayerGui") })
local streakFrame = Ui.new("Frame", { Name = "Streaks", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = streakGui })
local stopStreaks: (() -> ())? = nil
local changeStreaks: any = nil
local dangerWant, danger = 0, 0

-- how close the hunter is: 0 = no chase, 1 = right behind you
function SeaFx.danger(level: number)
	dangerWant = math.clamp(if level == level then level else 0, 0, 1)
end

local function updateStreaks(fast: number)
	local level = math.max(danger, if LOW then 0 else fast * 0.45)
	if level > 0.12 and not stopStreaks and streakGui.Enabled then
		local ok, stop, change = pcall(Impact.speedLines, streakFrame, { color = WHITE, density = if LOW then 0.5 else 0.8, inner = 1.5, transparency = 0.9 })
		if ok and stop then
			stopStreaks, changeStreaks = stop :: any, change
		end
	elseif level < 0.06 and stopStreaks then
		stopStreaks()
		stopStreaks, changeStreaks = nil, nil
	end
	if stopStreaks and type(changeStreaks) == "function" then
		-- further in and stronger the closer it gets, but never over the middle where you steer
		changeStreaks(1.5 - 0.62 * level, 0.92 - 0.47 * level, WHITE:Lerp(rgb(255, 120, 120), danger * 0.8))
	end
end

local widen, tilt, fastNow = 0, 0, 0
local fovCam: Camera? = nil -- the camera whose view we are holding
local function giveBackFov()
	local cam = fovCam
	fovCam = nil
	if cam and cam.Parent then
		cam.FieldOfView = cam:GetAttribute("BaseFov") or 70
	end
end

-- runs just after the camera scripts (Impact adds its kicks and shakes at the very end)
RunService:BindToRenderStep("SeaFxCamera", Enum.RenderPriority.Camera.Value + 5, function(dt)
	dt = math.min(dt, 0.1)
	local sail = SeaFx.sail
	local calm = Impact.calm()
	local busy = player:GetAttribute("InTitle") or player:GetAttribute("InMiniGame")
	local speed = if sail.boat and not busy then sail.speed else 0
	-- half of it is how hard you push your own boat, half is real speed: slow first boats feel it too
	local k = if speed > 1 then math.clamp(speed / math.max(sail.cap, 16), 0, 1) * (0.4 + 0.6 * math.clamp((speed - 14) / 65, 0, 1)) else 0
	fastNow += (k - fastNow) * (1 - math.exp(-dt * 3))
	danger += ((if busy then 0 else dangerWant) - danger) * (1 - math.exp(-dt * 4))
	local want = if calm then 0 else fastNow * 11 + danger * 3
	widen += (want - widen) * (1 - math.exp(-dt * 5))
	local lean = if calm or not sail.boat then 0 else math.clamp(sail.turn * fastNow, -2.6, 2.6) * math.rad(1.5)
	tilt += (lean - tilt) * (1 - math.exp(-dt * 4))

	local cam = workspace.CurrentCamera
	if cam then
		local ours = cam.CameraType == Enum.CameraType.Custom
		if fovCam and (fovCam ~= cam or not ours) then
			giveBackFov() -- a cutscene (or a new camera) took over
		end
		if ours and widen > 0.05 then
			if not fovCam then
				fovCam = cam
				cam:SetAttribute("BaseFov", cam.FieldOfView)
			end
			cam.FieldOfView = math.clamp(((cam:GetAttribute("BaseFov") or 70) :: number) + widen, 20, 110)
		elseif fovCam then
			widen = 0
			giveBackFov()
		end
		if ours and math.abs(tilt) > 0.001 then
			cam.CFrame *= CFrame.Angles(0, 0, tilt) -- only a roll: where you look and steer stays the same
		end
	end
	updateStreaks(math.clamp((fastNow - 0.6) / 0.4, 0, 1))
end)

---------------------------------------------------------------------------
-- On foot: sand puffs behind running feet, a splash when you wade in
---------------------------------------------------------------------------
local feet = ghost("Feet")
feet.Size = Vector3.new(1.4, 0.2, 1)
feet.Parent = folder
local feetDust = emitter(feet, {
	Texture = SMOKE,
	Color = ColorSequence.new(rgb(246, 226, 180)),
	Size = seq(0, 0.35, 1, 1.3),
	Transparency = seq(0, 0.5, 0.5, 0.75, 1, 1),
	Lifetime = NumberRange.new(0.35, 0.7),
	Speed = NumberRange.new(1, 3),
	SpreadAngle = Vector2.new(60, 60),
	Rotation = NumberRange.new(0, 360),
	Acceleration = Vector3.new(0, 1, 0),
	Drag = 2,
	LightInfluence = 0.8,
})
local wasAir, wet, wetAt, fallSpeed = false, false, 0, 0

local function updateFeet()
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") or humanoid.Health <= 0 or humanoid.Sit or player:GetAttribute("Boating") then
		feetDust.Rate = 0
		wasAir = false
		wet = player:GetAttribute("Boating") == true -- hopping out of a boat is not wading in
		return
	end
	local vel = root.AssemblyLinearVelocity
	local speed = Vector3.new(vel.X, 0, vel.Z).Magnitude
	local floor = humanoid.FloorMaterial
	local down = root.Size.Y / 2 + (if humanoid.RigType == Enum.HumanoidRigType.R6 then 2 else humanoid.HipHeight)
	local sole = root.Position - Vector3.new(0, down, 0)
	local sandy = floor == Enum.Material.Sand
	feet.CFrame = CFrame.new(sole + Vector3.new(0, 0.2, 0))
	feetDust.Rate = if sandy and speed > 9 then math.clamp(speed * 0.55, 5, if LOW then 10 else 24) else 0
	if floor == Enum.Material.Air then
		wasAir = true
		fallSpeed = math.max(fallSpeed, -vel.Y)
	elseif wasAir then
		wasAir = false
		if sandy and fallSpeed > 18 then
			SeaFx.puff(sole + Vector3.new(0, 0.3, 0), nil, math.clamp(fallSpeed * 0.2, 5, 14), 8)
		end
		fallSpeed = 0
	end
	-- the sea begins at the safe line; wading in (or jumping off the dock) makes a ring
	local now = os.clock()
	local inSea = sole.Y < WATER_Y + 0.4 and root.Position.Z < Config.safeZAt(root.Position.Z) + 1
	if inSea and not wet and now - wetAt > 1 then
		wetAt = now
		SeaFx.splash(root.Position, math.clamp(0.7 + math.max(fallSpeed, -vel.Y) * 0.01, 0.7, 1.4))
	end
	wet = inSea
end

---------------------------------------------------------------------------
-- The loop
---------------------------------------------------------------------------
player.CharacterAdded:Connect(function()
	SeaFx.sail.boat, SeaFx.sail.root = nil, nil
	SeaFx.sail.speed, SeaFx.sail.turn = 0, 0
	SeaFx.danger(0)
	wasAir, fallSpeed = false, 0
end)

local slowAt = 0
RunService.Heartbeat:Connect(function(dt)
	local now = os.clock()
	-- running effects: only what is alive costs anything
	for _, s in slots do
		if s.glow > 0 then
			s.glow = math.max(0, s.glow - dt * 5)
			s.light.Brightness = s.glow
			if s.glow == 0 then
				s.light.Enabled = false
			end
		end
	end
	for _, r in rings do
		if r.art.Visible then
			local k = (now - r.t0) / r.dur
			if k >= 1 then
				r.art.Visible = false
			else
				local e = 1 - (1 - k) ^ 3
				local radius = 0.4 + r.radius * e
				r.art.Radius = radius
				r.art.InnerRadius = math.max(0.05, radius - r.wide * (1 - k * 0.75))
				r.art.Transparency = r.alpha + (1 - r.alpha) * k * k
			end
		end
	end
	for _, b in blocks do
		if b.part.Transparency < 1 or b.t0 > 0 then
			local k = (now - b.t0) / b.dur
			if k >= 1 then
				b.part.Transparency = 1
				b.t0 = 0
			else
				local s = b.size * (1 + k * 0.8)
				b.part.Size = Vector3.new(s, 0.12, s * 1.9)
				b.part.CFrame = b.from + b.out * (k * b.dur * (1 - 0.35 * k))
				b.part.Transparency = 0.25 + 0.75 * k
			end
		end
	end
	-- the slower work: 15 times a second is plenty for emitters
	slowAt += dt
	if slowAt < 1 / 15 then
		return
	end
	local step = slowAt
	slowAt = 0
	if now >= scanAt then
		scanAt = now + 0.5
		scanBoats()
	end
	for boat, rig in rigs do
		if boat.Parent and rig.root.Parent then
			updateRig(rig, now)
		else
			dropRig(boat)
		end
	end
	updateLamp(step)
	updateFeet()
end)

return SeaFx
