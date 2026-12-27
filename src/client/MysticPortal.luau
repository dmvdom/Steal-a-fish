-- The magic of the gates to and from The Lost Dimension (client). The stone parts come from the server
-- (Map/LostSea: MysticGate, PortalDais, crystals); everything that moves or glows is made and moved here:
--   * a galaxy whirlpool in the opening: funnel, spiral arms, stars and an eye of light, each turning at
--     its own speed, with stars being drawn in from the rim
--   * two gold astrolabe rings behind the dragons, floating chunks of the ruin, mist and sparks
--   * eight rune tablets: one for each zone of the first ocean + one for the rebirth. A tablet lights up
--     in its zone's colour when that is done, so you can see how close you are. Once all eight burn the
--     gate is open: they circle it, feed the star crystal with light, and a beam stands in the sky.
--   * it notices you: come close and everything turns faster and shines brighter
-- client/Dimension takes over the gate for its cutscene through MysticPortal.get(): sleep, light, power.
-- Models: ReplicatedStorage.LostPortal (assets/blender/make_lostsea_p.py). Without them nothing happens.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Store = require(script.Parent.Store)
local Ui = require(script.Parent.Ui)

local MysticPortal = {}

local WORLD = 4
local world = Config.Worlds[WORLD]
local LOW = Look.isLowEnd()
local NEAR = 420 -- studs from the camera: closer than this it is alive

local V = Vector3.new
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local CYAN, MAGENTA, GOLD, VIOLET = rgb(70, 215, 255), rgb(255, 80, 215), rgb(255, 205, 90), rgb(130, 80, 255)
local GLOW = "rbxasset://textures/particles/explosion01_implosion_main.dds"
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local CHOIR = "rbxassetid://9125603134" -- Heavenly Presence, Eerie Choral Tones (Pro Sound Effects)

local MIDDLE = 9.2 -- height of the opening's middle (at scale 1)
local HEART = V(0, 33, 0) -- the star crystal on top
MysticPortal.HEART = HEART

-- what each tablet stands for: the zones of the first ocean in order, then the rebirth
local SIGNS: { { zone: number?, name: string, hint: string, color: Color3 } } = {}
for i, b in Config.Biomes do
	if b.world == world.needs then
		table.insert(SIGNS, { zone = i, name = string.upper(b.name), hint = "Bring home an egg", color = b.accent:Lerp(WHITE, 0.12) })
	end
end
table.insert(SIGNS, { name = "REBIRTH", hint = "Do your first rebirth", color = GOLD })
MysticPortal.SIGNS = SIGNS

local function templates(): Instance?
	return ReplicatedStorage:FindFirstChild("LostPortal")
end

---------------------------------------------------------------------------
-- One gate
---------------------------------------------------------------------------
type Piece = { parts: { BasePart }, offs: { CFrame }, first: number }
type Gate = {
	folder: Folder,
	core: BasePart,
	cf: CFrame, -- foot of the gate, -Z = the side you come from
	s: number,
	home: boolean, -- the one on the home beach (the other one is always open)
	lit: { boolean },
	glowing: { number }, -- 0..1 for each tablet, follows `lit`
	power: number, -- 0 = asleep, 1 = open, more = surging
	goal: number,
	speed: number, -- how fast power follows goal (per second)
	circle: number, -- 0 = tablets stand in an arc, 1 = they circle the gate
	turn: number,
	near: number,
	scripted: boolean,
	step: (number, Vector3) -> (),
	destroy: () -> (),
	stoneAt: (number) -> Vector3,
	light: (number, boolean) -> (),
	gather: number, -- cutscene: 1 = the tablets are pulled into the opening
}

local function dim(c: Color3, k: number): Color3
	return Color3.new(math.min(c.R * k, 1), math.min(c.G * k, 1), math.min(c.B * k, 1))
end

local function build(portal: Instance, core: BasePart, home: boolean): Gate?
	local kit = templates()
	if not kit then
		return nil
	end
	local s = portal:GetAttribute("GateScale")
	if type(s) ~= "number" then
		return nil -- the plain stone gate
	end
	local folder = Instance.new("Folder")
	folder.Name = "MysticPortal"

	-- every moving part goes through one BulkMoveTo
	local parts: { BasePart }, cfs: { CFrame } = {}, {}
	local function piece(name: string, scale: number, colors: { [string]: Color3 }?): (Piece?, Model?)
		local t = kit:FindFirstChild(name)
		if not t or not t:IsA("Model") then
			return nil, nil
		end
		local m = t:Clone()
		if scale ~= 1 then
			m:ScaleTo(m:GetScale() * scale)
		end
		local base = m:GetPivot()
		local p: Piece = { parts = {}, offs = {}, first = #parts + 1 }
		for _, d in m:GetDescendants() do
			if d:IsA("BasePart") then
				d.Anchored = true
				d.CanCollide = false
				d.CanQuery = false
				d.CanTouch = false
				d.CastShadow = false
				local c = colors and colors[d.Name]
				if c then
					d.Color = c
				end
				table.insert(p.parts, d)
				table.insert(p.offs, base:ToObjectSpace(d.CFrame))
				table.insert(parts, d)
				table.insert(cfs, d.CFrame)
			end
		end
		m.Parent = folder
		return p, m
	end
	local function put(p: Piece?, cf: CFrame)
		if p then
			for i, off in p.offs do
				cfs[p.first + i - 1] = cf * off
			end
		end
	end

	local cf = (core.CFrame * CFrame.new(0, -MIDDLE * s, 0)) * CFrame.Angles(0, math.pi, 0)
	local mid = cf * CFrame.new(0, MIDDLE * s, 0)

	-- glowing parts whose brightness follows the power: { part, full colour }
	local glows: { { BasePart | Color3 } } = {}
	local function shining(p: Piece?)
		for _, d in if p then p.parts else {} do
			if string.sub(d.Name, 1, 4) == "Glow" then
				table.insert(glows, { d, d.Color })
			end
		end
	end

	local funnel = piece("VortexFunnel", s)
	local arms = piece("VortexArms", s)
	local stars = piece("VortexStars", s)
	local heart = piece("VortexHeart", s)
	local heartSize, heartOff, heartScale = {}, {}, 1 -- (scaled by hand: Model:ScaleTo would need its pivot, which stays behind)
	for i, d in if heart then heart.parts else {} do
		heartSize[i], heartOff[i] = d.Size, (heart :: Piece).offs[i]
	end
	local ringBig = piece("RuneRingBig", s * 1.3)
	local ringMid = piece("RuneRingMid", s * 1.3)
	for _, p in { funnel, arms, stars, heart, ringBig, ringMid } do
		shining(p)
	end
	local rocks = {}
	for i = 1, if LOW then 4 else 8 do
		local side = if i % 2 == 0 then 1 else -1
		rocks[i] = {
			p = piece("FloatRock" .. (i % 2 + 1), s * (0.55 + (i * 0.37) % 0.5)),
			at = V(side * (19 + (i * 5.3) % 7), 5 + (i * 7.7) % 27, -4 + (i * 3.1) % 10),
			seed = i * 1.7,
		}
		shining(rocks[i].p)
	end
	-- the stone gate itself (server parts; only their colour on this screen changes)
	local stone = portal:FindFirstChild("MysticGate")
	for _, d in if stone then stone:GetDescendants() else {} do
		if d:IsA("BasePart") and string.sub(d.Name, 1, 4) == "Glow" then
			table.insert(glows, { d, d.Color })
		end
	end
	for _, m in portal:GetChildren() do
		if m.Name == "PortalDais" then
			for _, d in m:GetDescendants() do
				if d:IsA("BasePart") and d.Name == "GlowCircle" then
					table.insert(glows, { d, d.Color })
				end
			end
		end
	end

	local anchor = Instance.new("Part") -- carries everything that isn't a mesh
	anchor.Name = "Magic"
	anchor.Anchored = true
	anchor.CanCollide = false
	anchor.CanQuery = false
	anchor.CanTouch = false
	anchor.Transparency = 1
	anchor.Size = V(15, 15, 0.2) * s
	anchor.CFrame = mid * CFrame.new(0, 0, -0.6 * s)
	anchor.Parent = folder
	local crystal = Ui.new("Attachment", { Name = "Heart", CFrame = anchor.CFrame:ToObjectSpace(cf * CFrame.new(HEART * s)), Parent = anchor })

	local lamp = Ui.new("PointLight", { Color = CYAN, Range = 34 * s, Brightness = 0, Parent = anchor })
	local topLamp = Ui.new("PointLight", { Color = MAGENTA, Range = 22 * s, Brightness = 0, Parent = crystal })

	-- a far-away choir you hear when you come near; "GameSfx" = heard by client/Sfx's listener, so the
	-- Sounds slider covers it
	local choir = Ui.new("AudioPlayer", { Name = "Choir", Asset = CHOIR, Looping = true, Volume = 0, PlaybackSpeed = 0.9, Parent = anchor })
	local mouth = Ui.new("AudioEmitter", { AudioInteractionGroup = "GameSfx", Parent = anchor })
	mouth:SetDistanceAttenuation({ [0] = 1, [18 * s] = 1, [55 * s] = 0.3, [110 * s] = 0 })
	Ui.new("Wire", { SourceInstance = choir, TargetInstance = mouth, Parent = anchor })
	choir:Play()

	local function emitter(parent: Instance, props: { [string]: any }): ParticleEmitter
		props.LightInfluence = props.LightInfluence or 0
		props.Parent = parent
		return Ui.new("ParticleEmitter", props)
	end
	local few = if LOW then 0.4 else 1
	-- stars pulled in from the rim
	local inflow = emitter(anchor, {
		Texture = SPARKLE,
		Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, MAGENTA), ColorSequenceKeypoint.new(0.5, CYAN), ColorSequenceKeypoint.new(1, WHITE) }),
		LightEmission = 1,
		Shape = Enum.ParticleEmitterShape.Cylinder,
		ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface,
		ShapeInOut = Enum.ParticleEmitterShapeInOut.Inward,
		EmissionDirection = Enum.NormalId.Front,
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.25, 0.9 * s), NumberSequenceKeypoint.new(1, 0.1) }),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.3, 0.1), NumberSequenceKeypoint.new(1, 0.4) }),
		Lifetime = NumberRange.new(1.1, 1.6),
		Speed = NumberRange.new(4 * s, 5.5 * s),
		RotSpeed = NumberRange.new(-120, 120),
		Rate = 0,
	})
	-- slow mist that spills over the steps
	local floor = Ui.new("Attachment", { Name = "Floor", CFrame = anchor.CFrame:ToObjectSpace(cf * CFrame.new(0, 1.8 * s, -3 * s) * CFrame.Angles(math.rad(-90), 0, 0)), Parent = anchor })
	local mist = emitter(floor, {
		Texture = SMOKE,
		Color = ColorSequence.new(VIOLET, CYAN),
		LightEmission = 0.45,
		Size = NumberSequence.new(4 * s, 11 * s),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.25, 0.8), NumberSequenceKeypoint.new(1, 1) }),
		Lifetime = NumberRange.new(3.5, 5.5),
		Speed = NumberRange.new(2.5 * s, 4.5 * s),
		SpreadAngle = Vector2.new(75, 0),
		Drag = 0.5,
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-12, 12),
		Rate = 0,
	})
	-- sparks that rise all round the gate
	local cloud = Instance.new("Part")
	cloud.Name = "Sparks"
	cloud.Anchored = true
	cloud.CanCollide = false
	cloud.CanQuery = false
	cloud.CanTouch = false
	cloud.Transparency = 1
	cloud.Size = V(44, 20, 24) * s
	cloud.CFrame = cf * CFrame.new(0, 11 * s, 0)
	cloud.Parent = folder
	local sparks = emitter(cloud, {
		Texture = GLOW,
		Color = ColorSequence.new(CYAN, MAGENTA),
		LightEmission = 1,
		Shape = Enum.ParticleEmitterShape.Box,
		ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume,
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.55), NumberSequenceKeypoint.new(1, 0) }),
		Transparency = NumberSequence.new(0.15),
		Lifetime = NumberRange.new(3, 5),
		Speed = NumberRange.new(1, 2.6),
		SpreadAngle = Vector2.new(25, 25),
		Rate = 0,
	})
	-- the beam over the open gate: a landmark you can see from the whole beach
	local above = Ui.new("Attachment", { Name = "Sky", CFrame = anchor.CFrame:ToObjectSpace(cf * CFrame.new(HEART * s + V(0, 260, 0))), Parent = anchor })
	local skyBeam = Ui.new("Beam", {
		Attachment0 = crystal,
		Attachment1 = above,
		Width0 = 3 * s,
		Width1 = 10 * s,
		FaceCamera = true,
		LightEmission = 1,
		LightInfluence = 0,
		Segments = 1,
		Color = ColorSequence.new(CYAN, VIOLET),
		Transparency = NumberSequence.new(1),
		Parent = anchor,
	})

	-- the tablets
	local tablets = {}
	for i, sign in SIGNS do
		local p = piece("RuneStone" .. i, s * 1.05)
		local glyph: { BasePart } = {}
		for _, d in if p then p.parts else {} do
			if d.Name == "GlowSign" then
				table.insert(glyph, d)
			end
		end
		local hub = Ui.new("Attachment", { Name = "Tablet" .. i, Parent = anchor })
		local ray = Ui.new("Beam", {
			Attachment0 = hub,
			Attachment1 = crystal,
			Width0 = 0.25 * s,
			Width1 = 0.9 * s,
			CurveSize0 = 5 * s,
			CurveSize1 = -4 * s,
			FaceCamera = true,
			LightEmission = 1,
			LightInfluence = 0,
			Segments = 14,
			Color = ColorSequence.new(sign.color, WHITE),
			Transparency = NumberSequence.new(1),
			Parent = anchor,
		})
		local shine = emitter(hub, {
			Texture = GLOW,
			Color = ColorSequence.new(sign.color),
			LightEmission = 1,
			Size = NumberSequence.new(5.5 * s, 7.5 * s),
			Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.72), NumberSequenceKeypoint.new(1, 1) }),
			Lifetime = NumberRange.new(1.2),
			Speed = NumberRange.new(0),
			LockedToPart = true,
			ZOffset = -1.5,
			Rate = 0,
		})
		-- close by, a locked gate tells you what each tablet still wants
		local tag: BillboardGui? = nil
		if home then
			tag = Ui.new("BillboardGui", { Name = "Tag", Adornee = hub, Size = UDim2.fromScale(7.4 * s, 2 * s), StudsOffsetWorldSpace = V(0, -3.7 * s, 0), MaxDistance = 80, LightInfluence = 0, Enabled = false, Parent = anchor })
			Ui.label({ Name = "Zone", Size = UDim2.fromScale(1, 0.56), Text = sign.name, TextScaled = true, StrokeThickness = 2, Parent = tag })
			Ui.label({ Name = "Hint", Position = UDim2.fromScale(0, 0.56), Size = UDim2.fromScale(1, 0.4), Text = sign.hint, TextScaled = true, StrokeThickness = 2, Parent = tag })
		end
		tablets[i] = { tag = tag, p = p, glyph = glyph, hub = hub, ray = ray, shine = shine, color = sign.color, pos = mid.Position }
	end

	local n = #tablets
	local gate = {} :: any
	gate.folder, gate.core, gate.cf, gate.s, gate.home = folder, core, cf, s, home
	gate.lit, gate.glowing = {}, table.create(n, 0)
	gate.power, gate.goal, gate.speed, gate.circle, gate.turn, gate.near, gate.gather = 0, 0, 0.8, 0, 0, 0, 0
	gate.scripted = false

	function gate.stoneAt(i: number): Vector3
		local t = tablets[i]
		return if t then t.pos else mid.Position
	end
	function gate.light(i: number, on: boolean)
		gate.lit[i] = on
	end

	local spin = { funnel = 0, arms = 0, stars = 0, big = 0, mid = 0 }
	local colourAt, wasRay = 0, table.create(n, -1)
	local clock = math.random() * 50

	function gate.step(dt: number, eye: Vector3)
		clock += dt
		local t = clock
		gate.power += (gate.goal - gate.power) * (1 - math.exp(-dt * gate.speed * 3))
		local power: number = gate.power
		local open = math.clamp(power, 0, 1)
		-- it notices you
		local away = ((eye - mid.Position) * V(1, 0, 1)).Magnitude
		gate.near += (math.clamp(1 - (away - 16 * s) / (34 * s), 0, 1) - gate.near) * (1 - math.exp(-dt * 2.5))
		local near: number = gate.near
		local rate = (0.12 + 0.88 * open + math.max(power - 1, 0) * 3) * (1 + near * 0.9)

		-- the whirlpool: deep layers turn slowly, the arms fast
		spin.funnel += dt * 0.55 * rate
		spin.arms += dt * 1.05 * rate
		spin.stars += dt * 0.75 * rate
		local wide = 0.32 + 0.68 * open -- asleep it is only a small ember
		local breath = 1 + math.sin(t * 1.7) * 0.025 * (1 + near)
		put(funnel, mid * CFrame.new(0, 0, 0.5 * s) * CFrame.Angles(0, 0, spin.funnel))
		put(arms, mid * CFrame.new(0, 0, (0.2 + (1 - open) * 2) * s) * CFrame.Angles(math.sin(t * 0.6) * 0.05, math.cos(t * 0.5) * 0.05, spin.arms))
		put(stars, mid * CFrame.new(0, 0, (-0.5 - 0.5 * near) * s) * CFrame.Angles(0, 0, -spin.stars * 0.6))
		put(heart, mid * CFrame.new(0, 0, (1.2 - 1.8 * open - math.sin(t * 2.3) * 0.15) * s) * CFrame.Angles(0, 0, math.sin(t * 0.7) * 0.3))
		local want = wide * breath * (0.8 + 0.35 * near) * (1 + math.max(power - 1, 0) * 0.6)
		if heart and math.abs(want - heartScale) > 0.015 then
			heartScale = want
			for i, d in heart.parts do
				d.Size = heartSize[i] * want
				heart.offs[i] = heartOff[i].Rotation + heartOff[i].Position * want
			end
		end

		-- the astrolabe rings: a halo behind the dragons
		spin.big += dt * 0.16 * rate
		spin.mid += dt * 0.27 * rate
		local halo = cf * CFrame.new(0, 17 * s, 5.5 * s)
		put(ringBig, halo * CFrame.Angles(math.rad(6) * math.sin(t * 0.35), math.rad(9) * math.cos(t * 0.27), spin.big))
		put(ringMid, halo * CFrame.new(0, 0, 1.6 * s) * CFrame.Angles(math.rad(-9) * math.sin(t * 0.3), math.rad(7) * math.cos(t * 0.4), -spin.mid))

		for _, r in rocks do
			local up = 0.35 + 0.65 * open
			local at = r.at * s
			put(r.p, cf * CFrame.new(at.X, at.Y * up + math.sin(t * 0.8 + r.seed) * 0.8 * s, at.Z) * CFrame.Angles(math.sin(t * 0.4 + r.seed) * 0.2, t * 0.12 + r.seed, math.cos(t * 0.5 + r.seed) * 0.2))
		end

		-- tablets: an arc you can read while you still collect, a circle round the gate once it is open
		gate.circle += ((if gate.goal >= 1 then 1 else 0) - gate.circle) * (1 - math.exp(-dt * 0.9))
		gate.turn += dt * (0.16 * gate.circle + gate.gather * 6) * (1 + near * 0.5)
		for i, tab in tablets do
			-- half of them up the left side, half down the right: the dragons' faces stay free
			local a = math.rad(if i <= n / 2 then 196 - 22 * (i - 1) else 50 - 22 * (i - 1 - n / 2))
			local bob = math.sin(t * 1.3 + i * 0.9) * 0.45
			local flat = V(math.cos(a) * 21.5, 13.5 + math.sin(a) * 19 + bob, -8.5) * s
			local b = gate.turn + (i - 1) / n * 2 * math.pi
			local round = V(math.cos(b) * 25, 15 + math.sin(b * 2 + t * 0.5) * 2.2 + bob, math.sin(b) * 19) * s
			local at = flat:Lerp(round, gate.circle)
			if gate.gather > 0 then
				local w = a + gate.turn
				local r = 15 * (1 - gate.gather * 0.93)
				at = at:Lerp(V(math.cos(w) * r, MIDDLE + math.sin(w) * r + 4 * (1 - gate.gather), -5 + 4 * gate.gather) * s, gate.gather)
			end
			local pos = cf:PointToWorldSpace(at)
			tab.pos = pos
			-- it shows its sign to you
			local flatEye = V(eye.X, pos.Y + (eye.Y - pos.Y) * 0.35, eye.Z)
			local face = if (flatEye - pos).Magnitude > 1 then CFrame.lookAt(pos, flatEye) else CFrame.new(pos)
			put(tab.p, face * CFrame.Angles(math.sin(t * 0.9 + i) * 0.06, math.sin(t * 0.7 + i * 2) * 0.12, math.sin(t * 0.8 + i * 1.3) * 0.07))
			tab.hub.WorldPosition = pos
		end
		workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)

		-- colours and rates a dozen times a second
		colourAt += dt
		if colourAt < 0.08 then
			return
		end
		local ct = colourAt
		colourAt = 0
		local beat = 0.82 + 0.18 * math.sin(t * 2.6)
		local strength = (0.13 + 0.87 * open) * beat + near * 0.12 * open + math.max(power - 1, 0) * 0.5
		for _, g in glows do
			(g[1] :: BasePart).Color = dim(g[2] :: Color3, math.max(strength, 0.1))
		end
		for i, tab in tablets do
			local want = if gate.lit[i] then 1 else 0
			gate.glowing[i] += (want - gate.glowing[i]) * (1 - math.exp(-ct * 7))
			local k: number = gate.glowing[i]
			local pulse = 0.85 + 0.15 * math.sin(t * 3 + i)
			for _, d in tab.glyph do
				d.Color = rgb(40, 34, 58):Lerp(tab.color, k * pulse)
			end
			tab.shine.Rate = if k > 0.3 then 2.5 else 0
			local tag = tab.tag
			if tag then
				tag.Enabled = gate.goal < 1 and not gate.scripted
				if tag.Enabled then
					local hint = tag:FindFirstChild("Hint")
					local word = if gate.lit[i] then "DONE ✓" else SIGNS[i].hint
					if hint and hint.Text ~= word then
						hint.Text = word
						hint.TextColor3 = if gate.lit[i] then tab.color:Lerp(WHITE, 0.35) else rgb(214, 206, 236)
					end
				end
			end
			-- once everything burns, their light runs into the crystal
			local ray = math.floor(k * math.clamp(open * 1.2 - 0.2, 0, 1) * (0.5 + 0.2 * math.sin(t * 2 + i * 0.8)) * 20) / 20
			if LOW then
				ray = 0
			end
			if ray ~= wasRay[i] then
				wasRay[i] = ray
				tab.ray.Enabled = ray > 0
				tab.ray.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1 - ray * 0.4), NumberSequenceKeypoint.new(1, 1 - ray) })
			end
		end
		inflow.Rate = 34 * few * open * (1 + near * 0.6)
		mist.Rate = 7 * few * (0.25 + 0.75 * open)
		sparks.Rate = 22 * few * (0.15 + 0.85 * open)
		choir.Volume = 0.1 + 0.5 * open + near * 0.15
		lamp.Brightness = (0.2 + 0.7 * open + math.max(power - 1, 0) * 0.9) * beat
		lamp.Color = CYAN:Lerp(MAGENTA, 0.5 + 0.5 * math.sin(t * 0.9))
		topLamp.Brightness = 0.8 * open * beat
		skyBeam.Enabled = open > 0.6
		if skyBeam.Enabled then
			local k = (open - 0.6) / 0.4 * (0.34 + 0.08 * math.sin(t * 1.4))
			skyBeam.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1 - k), NumberSequenceKeypoint.new(0.5, 1 - k * 0.5), NumberSequenceKeypoint.new(1, 1) })
		end
	end

	function gate.destroy()
		folder:Destroy()
		-- (the stone parts keep their dimmed colour only on this screen; full colour again for the next build)
		for _, g in glows do
			(g[1] :: BasePart).Color = g[2] :: Color3
		end
	end

	folder.Parent = workspace
	return gate
end

---------------------------------------------------------------------------
-- Which gates exist right now (they stream in and out)
---------------------------------------------------------------------------
local gates: { [Instance]: Gate } = {}

-- what this player has earned
local function refresh(g: Gate)
	if g.scripted then
		return
	end
	if not g.home then
		for i in SIGNS do
			g.lit[i] = true
		end
		g.goal = 1
		return
	end
	local state = Store.state
	if not state then
		return
	end
	local done = state.zonesDone or {}
	for i, sign in SIGNS do
		if sign.zone then
			g.lit[i] = (done :: any)[sign.zone] == true or (done :: any)[tostring(sign.zone)] == true
		else
			g.lit[i] = (state.rebirths or 0) >= world.rebirths
		end
	end
	if Config.worldUnlocked(state, WORLD) and (state.dimension or 0) >= 1 then
		for i in SIGNS do
			g.lit[i] = true -- (also for anyone let in another way)
		end
		g.goal = 1
	else
		g.goal = 0
	end
end

local function look(all: boolean?)
	local cam = workspace.CurrentCamera
	local map = workspace:FindFirstChild("Map")
	local portals = map and map:FindFirstChild("Portals")
	if not cam or not portals then
		return
	end
	for portal, g in gates do
		if not portal.Parent or not g.core.Parent or (g.core.Position - cam.CFrame.Position).Magnitude > NEAR * 1.15 then
			gates[portal] = nil
			g.destroy()
		end
	end
	for _, portal in portals:GetChildren() do
		if not gates[portal] and portal:GetAttribute("GateScale") then
			local core = portal:FindFirstChild("PortalCore")
			if core and core:IsA("BasePart") and portal:FindFirstChild("MysticGate") and (all or (core.Position - cam.CFrame.Position).Magnitude < NEAR) then
				local ok, g = pcall(build, portal, core, portal.Name == "Portal" .. WORLD)
				if ok and g then
					gates[portal] = g
					refresh(g)
					g.power = g.goal
				elseif not ok then
					warn("[MysticPortal] " .. tostring(g))
					return
				end
			end
		end
	end
end

-- the gate on the home beach, if it is here (for the cutscene)
function MysticPortal.get(): Gate?
	look(true)
	for _, g in gates do
		if g.home then
			return g
		end
	end
	return nil
end

-- cutscene over: back to what the save says
function MysticPortal.release(g: Gate)
	g.scripted = false
	g.gather = 0
	g.speed = 0.8
	refresh(g)
end

Store.onChanged(function()
	for _, g in gates do
		refresh(g)
	end
end)

task.spawn(function()
	while true do
		look()
		task.wait(1)
	end
end)

RunService.RenderStepped:Connect(function(dt)
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local eye = cam.CFrame.Position
	for _, g in gates do
		g.step(dt, eye)
	end
end)

return MysticPortal
