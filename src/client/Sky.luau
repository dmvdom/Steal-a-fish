-- Living sky (client): moves the sun, moon, colours and haze round the day cycle in shared/Look.luau,
-- the same for everyone in the server (server/SkyClock.luau says when the cycle began).
--   * this is the ONLY script that writes the day lighting. World.luau tells it which water the camera
--     is in (Sky.setWater) and the two looks are blended here, so nothing fights over a property.
--     BossMob.luau's dark trench borrows four Lighting values: Sky lets go of them until it's over.
--   * night extras: an aurora and shooting stars over the deep sea, glowing plankton on the water and
--     along the shore foam, a glowing trail behind you in the water, lamps that brighten at dusk
--   * day extras: sun glints on the sea, soft light shafts under water
--   * phones / low graphics get all the colours and the lamps, none of the other extras
-- Cost: about 40 properties five times a second (every frame only while diving or surfacing), and a
-- few dozen beams whose see-through value changes ten times a second.
--
-- Sky.night() -> 0 = full day, 1 = full night, smooth in between.
-- Sky.hold(phase, seconds) = a cutscene's own time of day, on this screen only; Sky.hold(nil, seconds)
-- lets the clock take over again.
-- Studio only: set the attribute SkyDebug (0..1) on Workspace to hold the sky at one moment:
--   0 sunrise, 0.065 morning, 0.3 day, 0.575 golden hour, 0.62 sunset, 0.655 dusk, 0.82 night, 0.975 dawn.
--   Remove the attribute (or set it to nil) and the clock takes over again.
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local Look = require(ReplicatedStorage.Shared.Look)

local player = Players.LocalPlayer
local STUDIO = RunService:IsStudio()
local WATER_Y = Config.WATER_Y
local HALF = Config.MAP_HALF_WIDTH

local GLOW_IMAGE = "rbxasset://textures/particles/explosion01_implosion_main.dds" -- a soft round glow
local STAR_IMAGE = "rbxasset://textures/particles/sparkles_main.dds"

local STEP = 0.2 -- seconds between lighting updates
local FX_STEP = 0.1 -- seconds between updates of the extras
local LAMP_STEP = 0.25
local LAMP_SCAN = 4 -- seconds between looks for new lamps (parts stream in and out)
local LAMP_NEAR = 260 -- studs: only lamps this close brighten
local LAMP_GAIN, LAMP_REACH = 0.9, 0.3 -- how much brighter / further at night

local Sky = {}

local low = Look.isLowEnd()
pcall(function()
	UserSettings():GetService("UserGameSettings"):GetPropertyChangedSignal("SavedQualityLevel"):Connect(function()
		low = Look.isLowEnd()
	end)
end)

local mix = Look.mix

local function ease(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

---------------------------------------------------------------------------
-- The clock
---------------------------------------------------------------------------
local held: number? = nil -- the phase a cutscene wants
local heldFrom, heldAt, heldFor = 0, 0, 0 -- where it began, when, and how long the change takes
local shifting = false -- between the clock and `held`, either way

local function clockPhase(): number
	if STUDIO then
		local forced = workspace:GetAttribute("SkyDebug")
		if type(forced) == "number" and forced == forced then
			return math.clamp(forced, 0, 0.9999)
		end
	end
	return Look.phase(workspace:GetServerTimeNow())
end

local function phaseNow(): number
	if not held and not shifting then
		return clockPhase()
	end
	local goal = held or clockPhase()
	local k = if heldFor <= 0 then 1 else math.clamp((os.clock() - heldAt) / heldFor, 0, 1)
	if k >= 1 then
		shifting = false
		return goal
	end
	-- always forwards, like a day in fast motion (unless that would be nearly a whole day)
	local d = (goal - heldFrom) % 1
	if d > 0.85 then
		d -= 1
	end
	return (heldFrom + d * ease(k)) % 1
end

function Sky.hold(phase: number?, seconds: number?)
	if phase == nil and held == nil then
		return
	end
	heldFrom = phaseNow()
	held = phase
	heldAt, heldFor = os.clock(), seconds or 0
	shifting = true
end

local now: Look.Values = Look.sample(phaseNow()) -- the look above water, filled again every step

-- 0 = full day, 1 = full night
function Sky.night(): number
	return now.Night
end

-- where the day is, 0..1 (see the list at the top)
function Sky.phase(): number
	return phaseNow()
end

---------------------------------------------------------------------------
-- Water: how far the camera is into the underwater look, and which water it is
---------------------------------------------------------------------------
local WATER_KEYS = { "color", "depth", "fog", "cave", "home" }
local target: Look.Water? = nil -- nil = above water
local water: Look.Water = { color = Color3.fromRGB(60, 200, 220), depth = 0, fog = 0.25, cave = 0, home = 1 }
local wet = 0 -- 0 = above water, 1 = under
local settling = false -- still gliding to `target`

function Sky.setWater(info: Look.Water?)
	target = info
	settling = true
	if info and wet < 0.01 then
		water = table.clone(info) -- just diving in: nothing to glide from
	end
end

local function glide(dt: number)
	if not settling then
		return
	end
	local k = 1 - math.exp(-dt * 5)
	local goal = if target then 1 else 0
	wet += (goal - wet) * k
	local close = math.abs(goal - wet) < 0.004
	if target then
		for _, key in WATER_KEYS do
			(water :: any)[key] = mix((water :: any)[key], (target :: any)[key], k)
		end
		local c, g = water.color, target.color
		close = close and math.abs(c.R - g.R) + math.abs(c.G - g.G) + math.abs(c.B - g.B) < 0.01
		close = close and math.abs(water.depth - target.depth) < 0.004 and math.abs(water.cave - target.cave) < 0.004 and math.abs(water.fog - target.fog) < 0.002
	end
	if close then
		wet = goal
		if target then
			water = table.clone(target)
		end
		settling = false
	end
end

---------------------------------------------------------------------------
-- Lighting
---------------------------------------------------------------------------
-- the colour effect for being under water; the above-water grade is the server's "SunsetGrade"
local waterFx = Instance.new("ColorCorrectionEffect")
waterFx.Name = "Underwater"
waterFx.Parent = Lighting

local under: Look.Values = {}
local borrowed = false -- BossMob has the lights
local boss = 0 -- 0..1: how far Brightness and exposure have eased to the values its fights expect
local giveBack: { [string]: any }? = nil -- what BossMob left behind when it let go...
local giveBackT = 0 -- ...and how far we've eased from there back to now (0..1)

-- the shorter way round the clock (23h -> 1h goes over midnight, not back through the day)
local function mixClock(a: number, b: number, t: number): number
	local d = (b - a + 12) % 24 - 12
	return (a + d * t) % 24
end

local function light(dt: number)
	Look.sample(phaseNow(), now)
	local v = table.clone(now)
	for k, dry in Look.DRY :: any do
		v[k] = dry
	end
	if wet > 0 then
		Look.under(water, now.Night, now.Warm, under)
		for k, u in under do
			v[k] = mix(v[k], u, wet)
		end
	end
	v.ClockTime %= 24
	if not Lighting.GlobalShadows then
		-- low graphics: without shadows Roblox uses Ambient for everything and ignores OutdoorAmbient
		v.Ambient = v.Ambient:Lerp(v.OutdoorAmbient, 0.65)
	end

	-- BossMob switches its BossDark effect on before it borrows, and off once it has put things back
	local dark = Lighting:FindFirstChild("BossDark")
	local held = dark ~= nil and (dark :: ColorCorrectionEffect).Enabled
	if held then
		borrowed = true
		giveBack = nil
	elseif borrowed then
		borrowed = false
		giveBackT = 0
		local left = {}
		for _, k in Look.BORROWED do
			left[k] = (Lighting :: any)[k]
		end
		giveBack = left
	end
	boss = math.clamp(boss + (if held then dt else -dt), 0, 1)
	if boss > 0 then
		for k, b in Look.BOSS do
			v[k] = mix(v[k], b, ease(boss))
		end
	end

	Look.write(v)
	if not held then
		if giveBack then
			giveBackT += dt / 1.5
			if giveBackT >= 1 then
				giveBack = nil
			end
		end
		for _, k in Look.BORROWED do
			local want = v[k]
			if giveBack then
				local s = ease(giveBackT)
				want = if k == "ClockTime" then mixClock(giveBack[k], want, s) else mix(giveBack[k], want, s)
			end
			(Lighting :: any)[k] = want
		end
	end
	waterFx.TintColor = v.WaterTint
	waterFx.Saturation = v.WaterSaturation
	waterFx.Contrast = v.WaterContrast
	waterFx.Brightness = v.WaterBrightness
end

---------------------------------------------------------------------------
-- Extras: made the first time they're needed, so a phone never builds them
---------------------------------------------------------------------------
local rgb = Color3.fromRGB
local rng = Random.new()

local function seq(...: any): NumberSequence
	local keys = {}
	for _, k in { ... } do
		table.insert(keys, NumberSequenceKeypoint.new(k[1], k[2]))
	end
	return NumberSequence.new(keys)
end

local function carrier(name: string, size: Vector3, parent: Instance): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Transparency = 1
	p.Size = size
	p.Parent = parent
	return p
end

-- a soft-edged glowing strip between two points of `part` (positions in the part's own space)
local function glowBeam(part: Part, from: Vector3, to: Vector3, width: number, color: ColorSequence, transparency: number): (Beam, Attachment, Attachment)
	local a0, a1 = Instance.new("Attachment"), Instance.new("Attachment")
	a0.Position, a1.Position = from, to
	a0.Parent, a1.Parent = part, part
	local b = Instance.new("Beam")
	b.Attachment0, b.Attachment1 = a0, a1
	b.Texture = GLOW_IMAGE
	b.TextureMode = Enum.TextureMode.Stretch
	b.TextureLength = 1
	b.TextureSpeed = 0
	b.FaceCamera = true
	b.LightEmission = 1
	b.LightInfluence = 0
	b.Segments = 6
	b.Width0, b.Width1 = width, width
	b.Color = color
	b.Transparency = NumberSequence.new(transparency)
	b.LocalTransparencyModifier = 1
	b.Enabled = false
	b.Parent = part
	return b, a0, a1
end

-- `amount` 0..1 of a beam's own brightness
local function showBeam(b: Beam, amount: number)
	local on = amount > 0.01
	if b.Enabled ~= on then
		b.Enabled = on
	end
	if on then
		b.LocalTransparencyModifier = 1 - math.min(1, amount)
	end
end

local function emitter(part: Part, props: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.LightEmission = 1
	e.LightInfluence = 0
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.Texture = STAR_IMAGE
	e.Rate = 0
	for k, v in props do
		(e :: any)[k] = v
	end
	e.Parent = part
	return e
end

local TEAL = rgb(70, 255, 225)
local AQUA = rgb(90, 190, 255)
local TWINKLE = seq({ 0, 1 }, { 0.3, 0.1 }, { 0.7, 0.2 }, { 1, 1 })

type Ray = { beam: Beam, x: number, seed: number }
type Shaft = { beam: Beam, a0: Attachment, a1: Attachment, age: number, life: number, power: number }
type Fx = {
	folder: Folder,
	sky: Part,
	rays: { Ray },
	star: Beam,
	star0: Attachment,
	star1: Attachment,
	sea: Part,
	glints: ParticleEmitter,
	shore: Part,
	foam: ParticleEmitter,
	foamBeams: { Beam },
	foamLights: { PointLight },
	wake: Part,
	trail: ParticleEmitter,
	still: Part,
	shafts: { Shaft },
}
local fx: Fx? = nil

local function build(): Fx
	local folder = Instance.new("Folder")
	folder.Name = "SkyFx"

	-- aurora: two curtains of tall soft rays far out toward the deep sea (-Z). They hang on one part
	-- that follows the camera, so they never get closer, like something really in the sky.
	local sky = carrier("AuroraAnchor", Vector3.one, folder)
	local rays: { Ray } = {}
	local colors = {
		ColorSequence.new({
			ColorSequenceKeypoint.new(0, rgb(60, 255, 170)),
			ColorSequenceKeypoint.new(0.45, rgb(70, 240, 225)),
			ColorSequenceKeypoint.new(0.75, rgb(140, 110, 255)),
			ColorSequenceKeypoint.new(1, rgb(225, 90, 230)),
		}),
		ColorSequence.new({
			ColorSequenceKeypoint.new(0, rgb(70, 220, 255)),
			ColorSequenceKeypoint.new(0.5, rgb(110, 130, 255)),
			ColorSequenceKeypoint.new(1, rgb(235, 100, 215)),
		}),
	}
	for curtain, n in { 14, 9 } do
		local span = if curtain == 1 then 1300 else 1000
		for i = 1, n do
			local x = -span / 2 + span * (i - 0.5) / n
			local z = -(700 + 110 * curtain) + 90 * math.sin(x * 0.007 + curtain * 2)
			local y = 70 + 70 * curtain + 28 * math.sin(x * 0.011 + curtain)
			local tall = rng:NextNumber(400, 560)
			local lean = rng:NextNumber(-25, 25)
			-- the glow picture fades out near its ends, so start each ray lower than it looks
			local b = glowBeam(sky, Vector3.new(x, y - tall * 0.2, z), Vector3.new(x + lean, y + tall * 0.8, z), span / n * 3, colors[curtain], 0.25)
			table.insert(rays, { beam = b, x = x, seed = curtain * 7.3 })
		end
	end
	local star, star0, star1 = glowBeam(sky, Vector3.zero, Vector3.yAxis, 9, ColorSequence.new(rgb(225, 245, 255)), 0)
	star.Segments = 1

	-- sparkles on the sea round the camera: sun glints by day, glowing plankton at night
	local sea = carrier("SeaSparkle", Vector3.new(170, 0.2, 120), folder)
	local glints = emitter(sea, {
		Size = seq({ 0, 0 }, { 0.5, 1.2 }, { 1, 0 }),
		Transparency = TWINKLE,
		Lifetime = NumberRange.new(0.7, 1.5),
		Speed = NumberRange.new(0, 0),
		Rotation = NumberRange.new(0, 45),
	})

	-- the shoreline: sparkles in the foam, a soft glowing line and two teal lights on the wet sand
	local shore = carrier("ShoreGlow", Vector3.new(150, 0.4, 9), folder)
	local foam = emitter(shore, {
		Color = ColorSequence.new(TEAL, AQUA),
		Size = seq({ 0, 0 }, { 0.4, 0.55 }, { 1, 0 }),
		Transparency = TWINKLE,
		Lifetime = NumberRange.new(0.8, 1.8),
		Speed = NumberRange.new(0.1, 0.6),
		Brightness = 2.5,
	})
	local foamBeams = {}
	for i = 1, 11 do
		local x = (i - 6) * 20
		local b = glowBeam(shore, Vector3.new(x - 25, 0.2, 0), Vector3.new(x + 25, 0.2, 0), 7, ColorSequence.new(TEAL), 0.35)
		table.insert(foamBeams, b)
	end
	local foamLights = {}
	for _, x in { -38, 38 } do
		local at = Instance.new("Attachment")
		at.Position = Vector3.new(x, 3, -2)
		at.Parent = shore
		local l = Instance.new("PointLight")
		l.Color = TEAL
		l.Range = 38
		l.Brightness = 0
		l.Shadows = false
		l.Enabled = false
		l.Parent = at
		table.insert(foamLights, l)
	end

	-- the glowing trail behind you
	local wake = carrier("WakeGlow", Vector3.new(4, 0.5, 4), folder)
	local trail = emitter(wake, {
		Color = ColorSequence.new(TEAL, AQUA),
		Size = seq({ 0, 0.15 }, { 0.25, 0.5 }, { 1, 0 }),
		Transparency = seq({ 0, 0.1 }, { 0.6, 0.3 }, { 1, 1 }),
		Lifetime = NumberRange.new(0.9, 2),
		Speed = NumberRange.new(0.3, 1.4),
		SpreadAngle = Vector2.new(180, 180),
		Brightness = 2.5,
	})

	-- light shafts under water
	local still = carrier("ShaftAnchor", Vector3.one, folder)
	still.CFrame = CFrame.identity
	local shafts: { Shaft } = {}
	for _ = 1, 7 do
		local b, a0, a1 = glowBeam(still, Vector3.zero, -Vector3.yAxis, 18, ColorSequence.new(Color3.new(1, 1, 1)), 0.62)
		b.Segments = 2
		table.insert(shafts, { beam = b, a0 = a0, a1 = a1, age = 0, life = 0, power = 0 })
	end

	folder.Parent = workspace
	return {
		folder = folder,
		sky = sky,
		rays = rays,
		star = star,
		star0 = star0,
		star1 = star1,
		sea = sea,
		glints = glints,
		shore = shore,
		foam = foam,
		foamBeams = foamBeams,
		foamLights = foamLights,
		wake = wake,
		trail = trail,
		still = still,
		shafts = shafts,
	}
end

local function setRate(e: ParticleEmitter, rate: number)
	rate = math.floor(rate + 0.5)
	if e.Rate ~= rate then
		e.Rate = rate
	end
end

-- a new spot for a light shaft: ahead of the camera, slanting away from the sun (or the moon)
local function placeShaft(s: Shaft, cam: CFrame)
	local look = cam.LookVector * Vector3.new(1, 0, 1)
	look = if look.Magnitude > 0.1 then look.Unit else -Vector3.zAxis
	local a = rng:NextNumber(0, 2 * math.pi)
	local r = rng:NextNumber(14, 48)
	local spot = cam.Position + look * 26 + Vector3.new(math.cos(a) * r, 0, math.sin(a) * r)
	local zone = Config.biomeAtZ(spot.Z)
	local floorY = if zone then Config.Biomes[zone].floorY else -16
	local deep = WATER_Y - floorY
	local sun = if now.Night > 0.5 then Lighting:GetMoonDirection() else Lighting:GetSunDirection()
	local slant = Vector3.new(sun.X, 0, sun.Z) * 0.35 * deep
	-- brightest a little under the surface, gone before the floor
	s.a0.Position = Vector3.new(spot.X, WATER_Y + deep * 0.3, spot.Z) + slant * 0.3
	s.a1.Position = Vector3.new(spot.X, floorY, spot.Z) - slant
	local w = rng:NextNumber(14, 26)
	s.beam.Width0, s.beam.Width1 = w, w * 1.7
	local color = rgb(190, 255, 240):Lerp(rgb(255, 212, 175), now.Warm):Lerp(rgb(110, 195, 255), now.Night)
	s.beam.Color = ColorSequence.new(color)
	s.age, s.life, s.power = 0, rng:NextNumber(5, 10), rng:NextNumber(0.55, 1)
end

local starIn = 8 -- seconds until the next shooting star
local starT = 0 -- 0 = none, else seconds since it started
local starFrom, starDir = Vector3.zero, Vector3.xAxis
local fxOn = false

local function hideFx(f: Fx)
	for _, r in f.rays do
		showBeam(r.beam, 0)
	end
	for _, b in f.foamBeams do
		showBeam(b, 0)
	end
	for _, l in f.foamLights do
		l.Enabled = false
	end
	for _, s in f.shafts do
		showBeam(s.beam, 0)
		s.life = 0
	end
	showBeam(f.star, 0)
	starT = 0
	setRate(f.glints, 0)
	setRate(f.foam, 0)
	setRate(f.trail, 0)
end

-- slow part, ten times a second
local function extras(dt: number, cam: CFrame)
	if low then
		if fxOn and fx then
			hideFx(fx)
		end
		fxOn = false
		return
	end
	fx = fx or build()
	fxOn = true
	local f = fx :: Fx
	local t = os.clock()
	local night = now.Night
	local dry = 1 - wet
	local cp = cam.Position

	-- aurora: two waves of light drift along each curtain at different speeds
	local glow = if dry < 0.05 then 0 else ease((night - 0.45) / 0.55) * dry
	for _, r in f.rays do
		local wave = 0.5 + 0.3 * math.sin(r.x * 0.008 + t * 0.22 + r.seed) + 0.2 * math.sin(r.x * 0.021 - t * 0.37 + r.seed * 2)
		showBeam(r.beam, glow * (0.3 + 0.7 * wave))
	end

	-- sea sparkles
	local safeZ = Config.safeZAt(cp.Z)
	local world = Config.Worlds[Config.worldAtZ(cp.Z)]
	local shoreZ = safeZ - 2
	local seaside = cp.Y > WATER_Y and cp.Y < 220 and cp.Z < safeZ + 230 and dry > 0.5
	if seaside then
		local look = cam.LookVector * Vector3.new(1, 0, 1)
		look = if look.Magnitude > 0.1 then look.Unit else -Vector3.zAxis
		local c = cp + look * 55
		local x = math.clamp(c.X, -HALF + 85, HALF - 85)
		local z = math.clamp(c.Z, math.min(world.zBottom + 60, shoreZ - 60), shoreZ - 60)
		f.sea.CFrame = CFrame.new(x, WATER_Y + 0.5, z)
		local color = rgb(255, 252, 232):Lerp(rgb(255, 205, 160), now.Warm):Lerp(TEAL, night)
		f.glints.Color = ColorSequence.new(color)
		f.glints.Brightness = 1.6 + 1.4 * night
		setRate(f.glints, 80 + 50 * night)
	else
		setRate(f.glints, 0)
	end

	-- shoreline glow
	local shoreGlow = if seaside and math.abs(cp.Z - shoreZ) < 170 then ease((night - 0.3) / 0.7) else 0
	if shoreGlow > 0.01 then
		local x = math.clamp(math.round(cp.X / 20) * 20, -HALF + 75, HALF - 75)
		f.shore.CFrame = CFrame.new(x, WATER_Y + 0.5, shoreZ - 1)
	end
	setRate(f.foam, 70 * shoreGlow)
	for i, b in f.foamBeams do
		local wave = 0.55 + 0.45 * math.sin(t * 0.7 + (f.shore.Position.X + i * 20) * 0.09)
		showBeam(b, shoreGlow * (0.25 + 0.6 * wave))
	end
	for i, l in f.foamLights do
		local on = shoreGlow > 0.02
		if l.Enabled ~= on then
			l.Enabled = on
		end
		if on then
			l.Brightness = shoreGlow * (1.1 + 0.3 * math.sin(t * 0.9 + i * 2))
		end
	end

	-- your trail
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	local rate = 0
	if root and night > 0.2 then
		local p = root.Position
		local inSea = Config.biomeAtZ(p.Z) ~= nil and p.Y < WATER_Y + 8 and p.Y > -130
		local speed = root.AssemblyLinearVelocity.Magnitude
		if inSea and speed > 4 then
			rate = math.min(90, 12 + speed * 1.2) * night
		end
	end
	setRate(f.trail, rate)

	-- light shafts
	local beamy = wet * (1 - water.cave) * (1 - 0.8 * water.depth) * (1 - 0.5 * night)
	for _, s in f.shafts do
		if beamy < 0.05 then
			showBeam(s.beam, 0)
			s.life = 0
		else
			s.age += dt
			if s.age >= s.life or (Vector3.new(s.a1.Position.X, 0, s.a1.Position.Z) - Vector3.new(cp.X, 0, cp.Z)).Magnitude > 150 then
				local first = s.life == 0
				placeShaft(s, cam)
				if first then
					s.age = rng:NextNumber(0, s.life * 0.5) -- so they don't all pulse together
				end
			end
			showBeam(s.beam, beamy * s.power * math.sin(math.pi * math.clamp(s.age / s.life, 0, 1)))
		end
	end

	-- now and then a shooting star
	if starT == 0 then
		if night > 0.9 and dry > 0.95 then
			starIn -= dt
			if starIn <= 0 then
				starIn = rng:NextNumber(14, 30)
				starT = 0.001
				starFrom = Vector3.new(rng:NextNumber(-420, 420), rng:NextNumber(330, 470), -760)
				starDir = Vector3.new(if rng:NextNumber() < 0.5 then -1 else 1, -0.35, 0).Unit
			end
		end
	end
end

-- the parts of the extras that have to move every frame
local function follow(dt: number, cam: CFrame)
	local f = fx
	if not f or not fxOn then
		return
	end
	if now.Night > 0.4 then
		f.sky.CFrame = CFrame.new(cam.Position)
	end
	if f.trail.Rate > 0 then
		local char = player.Character
		local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
		if root then
			local p = root.Position
			f.wake.CFrame = CFrame.new(p.X, math.min(p.Y - 1, WATER_Y + 0.4), p.Z)
		end
	end
	if starT > 0 then
		starT += dt
		local k = starT / 0.9
		if k >= 1 then
			starT = 0
			showBeam(f.star, 0)
		else
			local head = starFrom + starDir * 420 * k
			f.star0.Position = head - starDir * 150
			f.star1.Position = head
			showBeam(f.star, math.sin(math.pi * k) * (1 - wet))
		end
	end
end

---------------------------------------------------------------------------
-- Lamps: lights on the land brighten from dusk to dawn. The sea areas are left alone (Reefs.luau
-- pulses those). If something else keeps changing a light, it wins and we never touch it again.
---------------------------------------------------------------------------
type Lamp = { base: number, range: number, wrote: number, k: number, strikes: number }
local lamps: { [Light]: Lamp } = {}
local handsOff: { [Light]: boolean } = setmetatable({}, { __mode = "k" }) :: any
local SKIP = { Biomes = true, Water = true, Bounds = true }

local function lampPos(l: Light): Vector3?
	local p = l.Parent
	if p and p:IsA("BasePart") then
		return p.Position
	elseif p and p:IsA("Attachment") then
		return p.WorldPosition
	end
	return nil
end

local function findLamps(cp: Vector3)
	local map = workspace:FindFirstChild("Map")
	if not map then
		return
	end
	for _, area in map:GetChildren() do
		if not SKIP[area.Name] then
			for _, d in area:QueryDescendants("PointLight, SpotLight, SurfaceLight") do
				local l = d :: Light
				-- (a Big Tank's own lights stay as they are: brighter, they burn the fish out)
				local p = if lamps[l] or handsOff[l] or l:FindFirstAncestor("BigTank") then nil else lampPos(l)
				if p and (p - cp).Magnitude < LAMP_NEAR then
					lamps[l] = { base = l.Brightness, range = (l :: any).Range, wrote = l.Brightness, k = 0, strikes = 0 }
				end
			end
		end
	end
end

local function updateLamps(cp: Vector3)
	local level = now.Lamps
	for l, e in lamps do
		if not l:IsDescendantOf(workspace) then
			l.Brightness = e.base
			;(l :: any).Range = e.range
			lamps[l] = nil
			continue
		end
		if math.abs(l.Brightness - e.wrote) > 0.01 then
			-- someone else set it (e.g. the fountain's glow for a rarer egg): that's the new normal
			e.base, e.wrote = l.Brightness, l.Brightness
			e.k = 0
			e.strikes += 1
			if e.strikes >= 4 then
				(l :: any).Range = e.range
				handsOff[l] = true
				lamps[l] = nil
				continue
			end
		end
		local p = lampPos(l)
		local want = if p and (p - cp).Magnitude < LAMP_NEAR then level else 0
		local k = e.k + math.clamp(want - e.k, -0.12, 0.12)
		if k ~= e.k then
			e.k = k
			l.Brightness = e.base * (1 + LAMP_GAIN * k)
			e.wrote = l.Brightness
			if not low then
				(l :: any).Range = math.min(60, e.range * (1 + LAMP_REACH * k))
			end
		end
		if k <= 0 and want <= 0 then
			l.Brightness = e.base
			;(l :: any).Range = e.range
			lamps[l] = nil
		end
	end
end

---------------------------------------------------------------------------
-- The loop
---------------------------------------------------------------------------
local lightAcc, fxAcc, lampAcc, scanAcc = STEP, 0, 0, LAMP_SCAN

RunService.RenderStepped:Connect(function(dt)
	glide(dt)
	lightAcc += dt
	-- every frame while something is blending, five times a second otherwise
	if lightAcc >= STEP or settling or shifting or giveBack ~= nil or (boss > 0 and boss < 1) then
		light(lightAcc)
		lightAcc = 0
	end
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local cf = cam.CFrame
	fxAcc += dt
	if fxAcc >= FX_STEP then
		extras(fxAcc, cf)
		fxAcc = 0
	end
	follow(dt, cf)
	scanAcc += dt
	if scanAcc >= LAMP_SCAN then
		scanAcc = 0
		if now.Lamps > 0.02 then
			findLamps(cf.Position)
		end
	end
	lampAcc += dt
	if lampAcc >= LAMP_STEP then
		lampAcc = 0
		updateLamps(cf.Position)
	end
end)

return Sky
