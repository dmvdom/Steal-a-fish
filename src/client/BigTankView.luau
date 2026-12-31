-- Draws the fish living in every base's Big Tank and makes them swim around inside it.
-- The server publishes each plot's tank fish as JSON in the plot's "TankFish" attribute;
-- everything here is local (so hundreds of swimming fish cost the server nothing).
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local FishSize = require(Shared.FishSize)
local Look = require(Shared.Look)
local Animator = require(script.Parent.Animator)

local BigTankView = {}

local MAX_SHOWN = 45 -- per tank
local MAX_GLOWS = 6 -- fish with a light of their own per tank (lights stack into a white glare)
local GLOW, GLOW_RANGE = 0.35, 9 -- a fish's light inside a tank: full strength (up to 3) bleached the others white
local NEON_MAX = 0.62 -- the brightest a glowing piece may be in here: over that it blooms into a white blob
local RANGE = 170

local folder = Instance.new("Folder")
folder.Name = "BigTankFish"
folder.Parent = workspace

-- Download the Blender fish meshes up front, so the first time one is shown (tank, menu,
-- hatch screen) it isn't drawn half-loaded.
task.spawn(function()
	local models = ReplicatedStorage:WaitForChild("FishModels", 30)
	if models then
		pcall(function()
			game:GetService("ContentProvider"):PreloadAsync({ models, ReplicatedStorage:FindFirstChild("FishSkins") })
		end)
	end
end)

-- How each kind of swimmer (Animator's gaits) gets about:
--   way     - "swim" heads where it is going, "drift" floats facing the glass, "crawl" walks the sand
--   speed   - times the normal cruising speed       turn  - how sharply it turns
--   bank    - lean into turns                       pitch - steepest nose-up / nose-down angle
--   show    - flat ones tilt their backs toward the glass
--   on, off - seconds of tail beats, then seconds of gliding (no `on` = never stops beating)
--   room    - swing room each way (sideways, up and down) as a share of the longest side
--   ahead   - (crawl) goes nose first; without it, sideways facing the glass
--   steady  - (drift) floats along evenly, not pushed by its arms
type Style = { way: string, speed: number, turn: number, bank: number, pitch: number, show: number?, on: { number }?, off: { number }?, room: { number }, ahead: boolean?, steady: boolean? }
local STYLES: { [string]: Style } = {
	fish = { way = "swim", speed = 1, turn = 1, bank = 0.22, pitch = 0.28, on = { 0.7, 1.8 }, off = { 0.5, 1.4 }, room = { 0.29, 0 } },
	eel = { way = "swim", speed = 0.9, turn = 0.9, bank = 0.12, pitch = 0.26, room = { 0.24, 0 } },
	whale = { way = "swim", speed = 0.95, turn = 0.75, bank = 0.3, pitch = 0.2, on = { 3, 6 }, off = { 1, 2.2 }, room = { 0.29, 0.27 } },
	stiff = { way = "swim", speed = 0.6, turn = 1.1, bank = 0.06, pitch = 0.14, room = { 0.3, 0 } },
	upright = { way = "swim", speed = 0.32, turn = 0.8, bank = 0, pitch = 0.04, room = { 0.2, 0.56 } },
	ray = { way = "swim", speed = 0.9, turn = 0.75, bank = 0.3, pitch = 0.22, show = 0.38, on = { 3, 6 }, off = { 1.2, 2.4 }, room = { 0.5, 0.18 } },
	turtle = { way = "swim", speed = 0.65, turn = 0.7, bank = 0.25, pitch = 0.22, show = 0.22, on = { 2.5, 5 }, off = { 0.8, 1.6 }, room = { 0.52, 0.2 } },
	shark = { way = "swim", speed = 1.05, turn = 0.7, bank = 0.26, pitch = 0.2, on = { 2.5, 5 }, off = { 1.2, 2.4 }, room = { 0.29, 0 } },
	burst = { way = "swim", speed = 1.35, turn = 0.8, bank = 0.2, pitch = 0.2, on = { 0.5, 1.1 }, off = { 1, 2 }, room = { 0.26, 0 } },
	serpent = { way = "swim", speed = 0.9, turn = 0.8, bank = 0.16, pitch = 0.3, room = { 0.24, 0.12 } },
	drake = { way = "swim", speed = 1, turn = 0.9, bank = 0.28, pitch = 0.3, on = { 1.5, 3 }, off = { 0.6, 1.2 }, room = { 0.3, 0.1 } },
	axolotl = { way = "swim", speed = 0.5, turn = 1, bank = 0.1, pitch = 0.2, on = { 1, 2 }, off = { 1, 2.4 }, room = { 0.28, 0 } },
	ring = { way = "swim", speed = 0.35, turn = 0.6, bank = 0.2, pitch = 0.08, room = { 0.2, 0 } },
	coil = { way = "swim", speed = 0.7, turn = 1, bank = 0.1, pitch = 0.24, room = { 0.22, 0 } },
	coaster = { way = "swim", speed = 0.95, turn = 0.8, bank = 0.3, pitch = 0.34, room = { 0.22, 0 } },
	portal = { way = "swim", speed = 0.6, turn = 0.6, bank = 0.08, pitch = 0.1, room = { 0.2, 0 } },
	plesio = { way = "swim", speed = 0.6, turn = 0.6, bank = 0.12, pitch = 0.14, on = { 3, 6 }, off = { 1, 2 }, room = { 0.25, 0 } },
	flat = { way = "swim", speed = 0.6, turn = 0.9, bank = 0.1, pitch = 0.16, on = { 1, 2 }, off = { 0.8, 1.8 }, room = { 0.2, 0.2 } },
	steed = { way = "swim", speed = 1, turn = 0.85, bank = 0.1, pitch = 0.16, room = { 0.22, 0.2 } },
	seal = { way = "swim", speed = 1.15, turn = 1, bank = 0.35, pitch = 0.3, on = { 1, 2.2 }, off = { 0.8, 1.8 }, room = { 0.26, 0.31 } },
	squid = { way = "swim", speed = 0.85, turn = 0.9, bank = 0.1, pitch = 0.24, on = { 0.5, 1 }, off = { 0.8, 1.6 }, room = { 0.22, 0 } },
	shrimp = { way = "swim", speed = 0.6, turn = 1.3, bank = 0.06, pitch = 0.22, on = { 0.6, 1.4 }, off = { 0.3, 0.8 }, room = { 0.24, 0.1 } },
	saucer = { way = "swim", speed = 0.7, turn = 0.8, bank = 0.4, pitch = 0.08, room = { 0.3, 0.12 } },
	carousel = { way = "swim", speed = 0.32, turn = 0.7, bank = 0, pitch = 0.02, room = { 0.2, 0.56 } },
	dancer = { way = "swim", speed = 0.45, turn = 0.9, bank = 0.1, pitch = 0.08, room = { 0.3, 0 } },
	lobster = { way = "crawl", speed = 0.35, turn = 0.7, bank = 0, pitch = 0, room = { 0.3, 0 }, ahead = true },
	stand = { way = "crawl", speed = 0.3, turn = 0.9, bank = 0, pitch = 0, room = { 0.24, 0 }, ahead = true },
	walker = { way = "crawl", speed = 0.4, turn = 1, bank = 0, pitch = 0, room = { 0.3, 0 }, ahead = true },
	golem = { way = "crawl", speed = 0.22, turn = 0.5, bank = 0, pitch = 0, room = { 0.3, 0 }, ahead = true },
	snail = { way = "crawl", speed = 0.13, turn = 0.5, bank = 0, pitch = 0, room = { 0.24, 0 }, ahead = true },
	roller = { way = "crawl", speed = 0.6, turn = 0.8, bank = 0, pitch = 0, room = { 0.24, 0 }, ahead = true },
	cart = { way = "crawl", speed = 0.5, turn = 0.6, bank = 0, pitch = 0, room = { 0.24, 0 }, ahead = true },
	monster = { way = "crawl", speed = 0.3, turn = 1, bank = 0, pitch = 0, room = { 0.55, 0 } },
	crab = { way = "crawl", speed = 0.4, turn = 1, bank = 0, pitch = 0, room = { 0.52, 0 } },
	star = { way = "crawl", speed = 0.06, turn = 1, bank = 0, pitch = 0, room = { 0.5, 0 } },
	octopus = { way = "drift", speed = 0.6, turn = 1, bank = 0, pitch = 0, room = { 0.52, 0.6 } },
	jelly = { way = "drift", speed = 0.4, turn = 1, bank = 0, pitch = 0, room = { 0.54, 0.58 } },
	cape = { way = "drift", speed = 0.6, turn = 1, bank = 0, pitch = 0, room = { 0.54, 0.58 } },
	penguin = { way = "drift", speed = 0.9, turn = 1, bank = 0, pitch = 0, room = { 0.54, 0.54 } },
	moth = { way = "drift", speed = 0.6, turn = 1, bank = 0, pitch = 0, room = { 0.58, 0.6 }, steady = true },
	keeper = { way = "drift", speed = 0.18, turn = 1, bank = 0, pitch = 0, room = { 0.52, 0.52 }, steady = true },
	otter = { way = "drift", speed = 0.4, turn = 1, bank = 0, pitch = 0, room = { 0.52, 0.52 }, steady = true },
	twin = { way = "drift", speed = 0.35, turn = 1, bank = 0, pitch = 0, room = { 0.68, 0.68 }, steady = true },
	spinner = { way = "drift", speed = 0.35, turn = 1, bank = 0, pitch = 0, room = { 0.62, 0.62 }, steady = true },
	float = { way = "drift", speed = 0.4, turn = 1, bank = 0, pitch = 0, room = { 0.52, 0.52 }, steady = true },
	sit = { way = "drift", speed = 0.15, turn = 1, bank = 0, pitch = 0, room = { 0.52, 0.52 }, steady = true },
	still = { way = "drift", speed = 0.5, turn = 1, bank = 0, pitch = 0, room = { 0.5, 0.5 } },
}

type Swimmer = {
	model: Model,
	rig: any,
	gait: string,
	style: Style,
	species: string,
	schools: boolean, -- small common fish of one species keep together
	leader: Swimmer?,
	offset: Vector3, -- its place in the school
	aim: number, -- counts up every time it picks a new target (its school follows)
	seenAim: number,
	half: Vector3, -- half size with room for the tail swing
	len: number, -- longest side
	chunk: number, -- how far the longest piece reaches from its own middle
	rest: number, -- height of its middle above the sand when it stands there
	pos: Vector3, -- position in the water's local space
	vel: Vector3, -- drifters and crawlers
	yaw: number,
	yawRate: number,
	pitch: number,
	roll: number,
	vy: number,
	speed: number,
	cruise: number, -- normal speed
	turn: number, -- fastest turn, radians a second
	lag: number, -- seconds it takes to get into a turn (big fish are slow)
	target: Vector3,
	mode: string, -- cruise, dash, hover
	left: number, -- seconds until it thinks of something else
	visit: boolean, -- on its way to look out through the glass
	face: number?, -- the way it turns while hovering
	beating: boolean, -- tail beats, or gliding
	beat: number,
	push: Vector3, -- away from fish that are too close
	pushTo: Vector3,
	feel: number, -- seconds until it checks its neighbours again
	t: number,
	drawn: Vector3, -- where it was last drawn (world)
	wait: number,
	skip: number,
}
type Tank = { plot: Model, fish: { [string]: Swimmer }, order: { Swimmer }, raw: string? }
local tanks: { [Model]: Tank } = {}
local rng = Random.new()
local LOW = Look.isLowEnd()

local function waterOf(plot: Model): BasePart?
	local big = plot:FindFirstChild("BigTank")
	return big and big:FindFirstChild("Water") :: BasePart?
end

-- somewhere this fish can be whichever way it is facing
local function randomPoint(room: Vector3, s: Swimmer): Vector3
	local long = math.max(s.half.X, s.half.Z)
	local mx = math.max(0.5, room.X - long - 0.8)
	local my = math.max(0.2, room.Y - s.half.Y - 0.6)
	local mz = math.max(0.2, room.Z - long - 0.5)
	-- of two tries take the longer swim; heights change gently
	local best, far = s.pos, -1
	for _ = 1, 2 do
		local p = Vector3.new(rng:NextNumber(-mx, mx), math.clamp(s.pos.Y + rng:NextNumber(-0.8, 0.8) * my, -my, my), rng:NextNumber(-mz, mz))
		local d = math.abs(p.X - s.pos.X)
		if d > far then
			best, far = p, d
		end
	end
	return best
end

-- A fish is built to shine on its own; in a tank it has neighbours. One soft light at most (`sync` hands those
-- out), sparkles that don't add up to white, and glowing pieces that keep their colour instead of blooming.
local function calmGlow(model: Model)
	local kept: PointLight? = model:FindFirstChild("RarityGlow", true) :: any
	for _, d in model:GetDescendants() do
		if d:IsA("PointLight") then
			kept = kept or d
			if d == kept then
				d.Name = "TankGlow"
				d.Brightness, d.Range = GLOW, GLOW_RANGE
			else
				d.Enabled = false
			end
		elseif d:IsA("ParticleEmitter") then
			d.LightEmission = math.min(d.LightEmission, 0.25)
			d.Rate = math.min(d.Rate, 4)
		elseif d:IsA("BasePart") and d.Material == Enum.Material.Neon then
			local c = d.Color
			local top = math.max(c.R, c.G, c.B)
			if top > NEON_MAX then
				local k = NEON_MAX / top
				d.Color = Color3.new(c.R * k, c.G * k, c.B * k)
			end
		end
	end
end

local function makeSwimmer(water: BasePart, name: string, mutation: string, ratio: number?, look: number?, most: number): Swimmer?
	local spec = Config.FishByName[name]
	if not spec then
		return nil
	end
	local model = FishBuilder.build(name, mutation, nil, { look = look, size = ratio, most = most })
	calmGlow(model)
	local _, size = model:GetBoundingBox()
	-- its kind and its hatched size: the biggest ones fill nearly half the tank
	local want = FishSize.tankStuds(name, ratio, FishSize.roomFor(size, water.Size, model:GetAttribute("TopView") == true, model:GetAttribute("FaceOn") == true))
	local biggest = math.max(size.X, size.Y, size.Z)
	if biggest > 0 then
		model:ScaleTo(model:GetScale() * (want / biggest))
	end
	local _, fitted = model:GetBoundingBox()
	local chunk = 0
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p.Name ~= "Mark" and p.Name ~= "Root" then
			local cf, h = p.CFrame, p.Size / 2
			local x = math.abs(cf.XVector.X) * h.X + math.abs(cf.YVector.X) * h.Y + math.abs(cf.ZVector.X) * h.Z
			local z = math.abs(cf.XVector.Z) * h.X + math.abs(cf.YVector.Z) * h.Y + math.abs(cf.ZVector.Z) * h.Z
			chunk = math.max(chunk, math.sqrt(x * x + z * z))
		end
	end
	CollectionService:AddTag(model, "SwimFish")
	model.Parent = folder
	local rig = Animator.rig(model)

	-- pixel creatures without limbs go by their name, and shrimp swim instead of walking
	local gait = rig.gait
	local low = name:lower()
	if gait == "sway" then
		gait = if low:find("crab") or low:find("lobster") then "crab" elseif low:find("star") then "star" elseif low:find("jelly") then "jelly" else "octopus"
	end
	local style = STYLES[gait] or STYLES.fish
	if gait == "lobster" and (low:find("shrimp") or low:find("krill")) then
		style = STYLES.stiff
	elseif model:GetAttribute("FaceOn") and style.way == "swim" and gait ~= "ray" and gait ~= "turtle" then
		style = STYLES.still
	end
	local half = Vector3.new(math.max(fitted.X / 2, style.room[1] * want), math.max(fitted.Y / 2, style.room[2] * want), fitted.Z / 2 * 1.08)
	local room = water.Size / 2
	-- big fish are slow and heavy, small ones quick
	local heavy = math.clamp((want - 2.5) / 7, 0, 1)
	-- the tiniest don't cross the whole tank in a blink, and their schools keep closer together
	local tiny = math.clamp(0.55 + 0.18 * want, 0.75, 1)
	local close = math.clamp(want / 3.5, 0.45, 1)
	local s: Swimmer = {
		model = model,
		rig = rig,
		gait = gait,
		style = style,
		species = name,
		schools = style.way == "swim" and gait == "fish" and (spec.rarity == "Common" or spec.rarity == "Uncommon"),
		leader = nil,
		offset = Vector3.new(rng:NextNumber(-3, 3), rng:NextNumber(-1.6, 1.6), rng:NextNumber(-2.2, 2.2)) * close,
		aim = 0,
		seenAim = 0,
		half = half,
		len = want,
		chunk = chunk,
		rest = fitted.Y / 2 + 0.23,
		pos = Vector3.zero,
		vel = Vector3.zero,
		yaw = if style.way == "swim" or style.ahead then rng:NextNumber(-math.pi, math.pi) else 0,
		yawRate = 0,
		pitch = 0,
		roll = 0,
		vy = 0,
		speed = 0,
		cruise = rng:NextNumber(2.8, 3.8) * style.speed * (1 - heavy * 0.2) * tiny,
		turn = style.turn * (2.5 - 1.5 * heavy),
		lag = 0.16 + 0.34 * heavy,
		target = Vector3.zero,
		mode = "cruise",
		left = 0,
		visit = false,
		face = nil,
		beating = true,
		beat = rng:NextNumber(0.3, 1.5),
		push = Vector3.zero,
		pushTo = Vector3.zero,
		feel = rng:NextNumber(0, 0.3),
		t = rng:NextNumber(0, 60),
		drawn = water.Position,
		wait = 0,
		skip = 0,
	}
	local long = math.max(half.X, half.Z)
	local my = math.max(0.2, room.Y - half.Y - 0.6)
	s.pos = Vector3.new(rng:NextNumber(-1, 1) * math.max(0.5, room.X - long - 0.8), rng:NextNumber(-my, my), rng:NextNumber(-1, 1) * math.max(0.2, room.Z - long - 0.5))
	if style.way == "crawl" then
		s.pos = Vector3.new(s.pos.X, -room.Y + s.rest, s.pos.Z)
	end
	s.target = randomPoint(room, s)
	s.speed = s.cruise * 0.6
	-- put it in the water now: a tank out of range isn't moved until you come closer
	local at = water.CFrame * CFrame.new(s.pos)
	model:PivotTo(at)
	s.drawn = at.Position
	return s
end

-- the first of each small common species leads, the rest of its kind loosely follow
local function pickLeaders(t: Tank)
	local first: { [string]: Swimmer } = {}
	for _, s in t.order do
		if s.schools then
			s.leader = first[s.species]
			first[s.species] = first[s.species] or s
		end
	end
end

local function sync(t: Tank)
	local raw = t.plot:GetAttribute("TankFish")
	if raw == t.raw then
		return
	end
	local water = waterOf(t.plot)
	if not water then
		return -- not streamed in yet; try again next tick
	end
	t.raw = raw
	local ok, list = pcall(HttpService.JSONDecode, HttpService, raw or "[]")
	if not ok or type(list) ~= "table" then
		list = {}
	end
	local keep = {}
	table.clear(t.order)
	for i, f in list do
		if i > MAX_SHOWN then
			break
		end
		local key = tostring(f.id) .. ":" .. tostring(f.n) .. ":" .. tostring(f.m) .. ":" .. tostring(f.s) .. ":" .. tostring(f.k)
		keep[key] = true
		if not t.fish[key] then
			local s = makeSwimmer(water, f.n, f.m, tonumber(f.s), tonumber(f.k), if LOW then 5 elseif i <= 20 then 15 else 8)
			if s then
				t.fish[key] = s
			end
		end
		-- the list comes richest first: only the top few keep their light and bubbles, so a
		-- tank full of Mythics stays readable instead of blooming into one white glare
		local s = t.fish[key]
		if s then
			table.insert(t.order, s)
			local root = s.model.PrimaryPart
			local glow = root and root:FindFirstChild("TankGlow") :: PointLight?
			local bubbles = root and root:FindFirstChild("RarityBubbles") :: ParticleEmitter?
			if glow then
				glow.Enabled = i <= MAX_GLOWS
			end
			if bubbles then
				bubbles.Enabled = i <= MAX_GLOWS
			end
		end
	end
	for key, s in t.fish do
		if not keep[key] then
			s.model:Destroy()
			t.fish[key] = nil
		end
	end
	pickLeaders(t)
end

local function watch(plot: Instance)
	if not plot:IsA("Model") or tanks[plot] then
		return
	end
	local t: Tank = { plot = plot, fish = {}, order = {}, raw = nil }
	tanks[plot] = t
	plot:GetAttributeChangedSignal("TankFish"):Connect(function()
		sync(t)
	end)
	sync(t)
end

task.spawn(function()
	local plots = workspace:WaitForChild("Map"):WaitForChild("Plots")
	plots.ChildAdded:Connect(watch)
	for _, p in plots:GetChildren() do
		watch(p)
	end
	-- catch tanks that streamed in after their attribute was set
	while true do
		task.wait(1)
		for _, t in tanks do
			sync(t)
		end
	end
end)

---------------------------------------------------------------------------
-- Minds: where each fish wants to go and how it gets there
---------------------------------------------------------------------------
local abs, sin, cos, exp, clamp = math.abs, math.sin, math.cos, math.exp, math.clamp
local TAU = 2 * math.pi

local function wrap(a: number): number
	return (a + math.pi) % TAU - math.pi
end

-- who plays tag with whom, and when each one can be startled again (on its own clock)
local tag: { [Swimmer]: Swimmer } = setmetatable({}, { __mode = "k" }) :: any
local braveUntil: { [Swimmer]: number } = setmetatable({}, { __mode = "k" }) :: any
local around: { Swimmer } = {} -- everybody in the tank that is being moved right now

-- keep clear of fish that are too close (small ones give way to big ones)
local function feel(t: Tank, s: Swimmer)
	local sum = Vector3.zero
	local giant = false
	for _, o in t.order do
		if o ~= s then
			local d = s.pos - o.pos
			local reach = 0.36 * (s.len + o.len)
			if abs(d.X) < reach and abs(d.Z) < reach and abs(d.Y) < reach then
				local dist = d.Magnitude
				if dist < reach then
					local way = if dist > 0.05 then d / dist else Vector3.new(sin(s.t), 0.2, cos(s.t))
					sum += way * ((1 - dist / reach) * clamp(o.len / s.len, 0.4, 2))
					giant = giant or (o.len > s.len * 1.7 and dist < reach * 0.75)
				end
			end
		end
	end
	local m = sum.Magnitude
	s.pushTo = if m > 1 then sum / m else sum
	-- a giant right beside it: puffers puff up, the others flinch and dart off
	if giant and s.t > (braveUntil[s] or 0) then
		braveUntil[s] = s.t + rng:NextNumber(20, 45)
		local low = s.species:lower()
		local puffs = low:find("puff") or low:find("blowfish")
		Animator.act(s.rig, if puffs then "puff" else "flick", true)
		if s.style.way == "swim" and not puffs and s.len < 4.5 then
			s.mode, s.left = "dash", rng:NextNumber(0.4, 0.8)
		end
	end
end

-- how much room it has for its tricks: near the glass, the sand or the surface it makes them smaller
local function elbowRoom(room: Vector3, s: Swimmer)
	local long = math.max(s.half.X, s.half.Z)
	local p = s.pos
	local side = math.min(room.X - abs(p.X), room.Z - abs(p.Z)) - long
	local free = side / (0.15 * s.len)
	local crawls = s.style.way == "crawl"
	if not crawls then
		free = math.min(free, (room.Y - abs(p.Y) - s.half.Y) / (0.3 * s.len))
	end
	s.rig.wantFree = clamp(free, 0.05, 1)
	-- a whole loop needs half its length up and down
	s.rig.room = not crawls and room.Y - abs(p.Y) > 0.85 * s.len and side > 0
end

-- what a swimmer does next
local function think(room: Vector3, s: Swimmer)
	local was = s.mode
	local small = s.len < 4.5
	local r = rng:NextNumber()
	s.face = nil
	if was == "cruise" and s.visit then
		-- it reached the glass: stop and look out for a moment
		s.visit = false
		s.mode, s.left = "hover", rng:NextNumber(1.8, 3.8)
		s.face = rng:NextNumber(-0.5, 0.5)
		return
	elseif was == "cruise" and r < (if small then 0.13 else 0.04) and s.gait ~= "upright" and s.gait ~= "stiff" then
		s.mode, s.left = "dash", rng:NextNumber(0.4, 0.9)
		s.target = randomPoint(room, s)
		s.aim += 1
		return
	elseif was == "cruise" and r < 0.26 then
		s.mode, s.left = "hover", rng:NextNumber(1.2, 2.8)
		return
	elseif was == "cruise" and small and r < 0.36 and not s.leader and #around > 1 then
		-- tag, you're it: the other one darts away first
		local o = around[rng:NextInteger(1, #around)]
		if o ~= s and o.style.way == "swim" and o.len < s.len * 1.4 and o.mode ~= "chase" then
			tag[s] = o
			s.mode, s.left = "chase", rng:NextNumber(2.5, 4.5)
			o.mode, o.left = "dash", rng:NextNumber(0.6, 1)
			o.target = randomPoint(room, o)
			o.aim += 1
			return
		end
	end
	s.mode, s.left = "cruise", rng:NextNumber(6, 11)
	local lead = s.leader
	if lead and r < 0.85 then
		s.seenAim = lead.aim
		s.target = lead.target + s.offset
		return
	end
	s.target = randomPoint(room, s)
	s.aim += 1
	if small and rng:NextNumber() < 0.16 then
		s.visit = true
		s.target = Vector3.new(s.target.X, s.target.Y, -math.max(0.2, room.Z - math.max(s.half.X, s.half.Z) - 0.5))
	end
end

-- keeps the turned box of the fish inside the water, whichever way it leans
local function fence(room: Vector3, s: Swimmer, cf: CFrame)
	local h = s.half
	local x, y, z = cf.XVector * h.X, cf.YVector * h.Y, cf.ZVector * h.Z
	local mx = math.max(0, room.X - 0.25 - abs(x.X) - abs(y.X) - abs(z.X))
	local my = math.max(0, room.Y - 0.25 - abs(x.Y) - abs(y.Y) - abs(z.Y))
	local mz = math.max(0, room.Z - 0.25 - abs(x.Z) - abs(y.Z) - abs(z.Z))
	local p = s.pos
	s.pos = Vector3.new(clamp(p.X, -mx, mx), clamp(p.Y, -my, my), clamp(p.Z, -mz, mz))
end

-- speed for the tail beats (Animator's SwimSpeed units) from body lengths a second
local function beats(s: Swimmer, speed: number): number
	return 1.2 + 4.2 * (1 - exp(-speed / s.len / 0.7)) -- (Animator slows the big ones down itself)
end

local function swim(room: Vector3, s: Swimmer, dt: number): (CFrame, number, number)
	local style = s.style
	local cruise = s.cruise
	s.left -= dt
	local lead = s.leader
	if lead and s.mode == "cruise" and lead.aim ~= s.seenAim then
		-- the school turns one after the other
		s.seenAim = lead.aim
		s.left = math.min(s.left, rng:NextNumber(0.1, 0.9))
	end
	if s.mode == "chase" then
		local o = tag[s]
		if not o or not o.model.Parent then
			s.left = 0
		elseif (o.pos - s.pos).Magnitude < 0.55 * (s.len + o.len) then
			s.left = 0 -- caught it
			Animator.act(s.rig, "wiggle", true)
		else
			s.target = o.pos
		end
	end
	local to = s.target - s.pos
	local flat = math.sqrt(to.X * to.X + to.Z * to.Z)
	if s.left <= 0 or (s.mode == "cruise" and flat < 0.8 + s.len * 0.3) then
		think(room, s)
		to = s.target - s.pos
		flat = math.sqrt(to.X * to.X + to.Z * to.Z)
	end
	local mode = s.mode

	-- beat, beat, glide
	s.beat -= dt
	if s.beat <= 0 then
		s.beating = not s.beating or not style.on
		local range = if s.beating then style.on else style.off
		s.beat = if range then rng:NextNumber(range[1], range[2]) else 5
	end
	local gliding = mode == "cruise" and not s.beating

	-- steer: the turn builds up and dies away, it never snaps
	local toX, toZ = to.X + s.push.X * 5, to.Z + s.push.Z * 5
	local off = 0
	if mode == "hover" then
		off = if s.face then wrap(s.face - s.yaw) else 0.25 * sin(s.t * 0.9)
	elseif abs(toX) + abs(toZ) > 0.05 then
		off = wrap(math.atan2(-toX, -toZ) - s.yaw)
	end
	local most = s.turn * (if mode == "dash" or mode == "chase" then 1.4 elseif mode == "hover" then 0.55 else 1)
	s.yawRate += (clamp(off * 2.2, -most, most) - s.yawRate) * (1 - exp(-dt / s.lag))
	s.yaw = wrap(s.yaw + s.yawRate * dt)
	local fx, fz = -sin(s.yaw), -cos(s.yaw)

	-- speed: slower in sharp turns and before the glass
	local goal = cruise * (if mode == "dash" then 2.5 elseif mode == "chase" then 1.9 elseif mode == "hover" then 0.05 elseif gliding then 0.5 else 1.15)
	goal *= 1 - 0.55 * math.min(abs(off) / 2.2, 1)
	local hx = abs(fz) * s.half.X + abs(fx) * s.half.Z + 0.25
	local hz = math.min(abs(fx) * s.half.X + abs(fz) * s.half.Z + 0.25, room.Z * 0.85) -- (a giant is folded)
	local clear = math.huge
	if abs(fx) > 0.05 then
		clear = (room.X - hx - s.pos.X * math.sign(fx)) / abs(fx)
	end
	if abs(fz) > 0.05 then
		clear = math.min(clear, (room.Z - hz - s.pos.Z * math.sign(fz)) / abs(fz))
	end
	local limit = math.max(clear, 0) * 1.4 + cruise * 0.12
	local pace = if goal > s.speed then 2.2 elseif gliding then 0.8 else 1.6
	if limit < goal then
		goal = limit
		pace = if goal > s.speed then 2.2 else 5
	end
	s.speed += (goal - s.speed) * (1 - exp(-dt * pace))

	-- up and down is a gentle drift of its own; the nose only follows it a little
	local climb = 0.12 + 0.26 * s.speed
	local rise = if mode == "hover" then 0 else clamp(to.Y * 0.5, -climb, climb)
	rise += 0.16 * sin(s.t * 1.1) + s.push.Y * 0.7
	s.vy += (rise - s.vy) * (1 - exp(-dt * 2))
	local steep = style.pitch * (1 - 0.45 * clamp((s.len - 6) / 8, 0, 1)) -- giants stay level: no room to stand on their tails
	local nose = clamp(math.atan2(s.vy, math.max(s.speed, cruise * 0.6)) * 0.85, -steep, steep)
	s.pitch += (nose - s.pitch) * (1 - exp(-dt * 3))
	local lean = clamp(s.yawRate * style.bank, -0.42, 0.42) - (style.show or 0) * sin(s.yaw)
	s.roll += (lean - s.roll) * (1 - exp(-dt * 4))

	-- long fish ease back from the glass, so there is room for the tail to swing round when they turn
	local long = math.max(s.half.X, s.half.Z) + 0.4
	local px, pz = abs(s.pos.X) - math.max(room.X - long, 0), abs(s.pos.Z) - math.max(room.Z - long, 0)
	local ex = if px > 0 then -math.sign(s.pos.X) * math.min(px * 0.9, 1.1) else 0
	local ez = if pz > 0 then -math.sign(s.pos.Z) * math.min(pz * 0.9, 1.1) else 0
	s.pos += Vector3.new(fx * s.speed + s.push.X * 0.7 + ex, s.vy, fz * s.speed + s.push.Z * 0.7 + ez) * dt
	local turned = CFrame.fromOrientation(s.pitch, s.yaw, s.roll)
	fence(room, s, turned)

	-- tail beats follow the real speed and how hard it is working
	local rate = beats(s, s.speed)
	local amp
	if mode == "dash" or mode == "chase" then
		rate *= if mode == "dash" then 1.6 else 1.35
		amp = 1.15
	elseif mode == "hover" then
		amp = 0.3
	elseif gliding then
		rate *= 0.55
		amp = 0.17
	else
		amp = 0.66 + 0.3 * math.min(s.speed / s.len / 0.8, 1)
	end
	return turned + s.pos, rate, math.min(amp + abs(s.yawRate) * 0.12, 1.2)
end

-- octopuses and jellies: float about facing the glass, pushed along by every beat of their arms
local function drift(room: Vector3, s: Swimmer, dt: number): (CFrame, number, number)
	s.left -= dt
	local to = s.target - s.pos
	if s.left <= 0 or to.Magnitude < 1.2 then
		s.left = rng:NextNumber(7, 14)
		s.target = randomPoint(room, s)
		to = s.target - s.pos
	end
	local ph = s.rig.phase
	-- 1 while the arms snap shut; those without arms just float along
	local kick = if s.style.steady then 0.32 + 0.1 * sin(ph) else math.max(0, -sin(ph + 0.5 * cos(ph)))
	local go = if to.Magnitude > 0.05 then to.Unit * (s.cruise * (0.3 + 1.7 * kick)) else Vector3.zero
	go += Vector3.new(s.push.X, s.push.Y + (kick - 0.32) * 0.7, s.push.Z)
	s.vel += (go - s.vel) * (1 - exp(-dt * 2.5))
	s.pos += s.vel * dt
	s.yaw = sin(s.t * 0.5) * 0.35
	-- lean the way it is going
	local cf = CFrame.fromOrientation(clamp(s.vel.Z * 0.07, -0.2, 0.2), s.yaw, clamp(-s.vel.X * 0.09, -0.25, 0.25))
	fence(room, s, cf)
	return cf + s.pos, 2.9, 0.9
end

-- crabs scuttle sideways over the sand facing the glass, lobsters walk ahead, starfish creep
local function crawl(room: Vector3, s: Swimmer, dt: number): (CFrame, number, number)
	s.left -= dt
	local to = s.target - s.pos
	local flat = Vector3.new(to.X, 0, to.Z)
	if s.left <= 0 or (s.mode ~= "hover" and flat.Magnitude < 0.6) then
		if s.mode ~= "hover" and s.gait ~= "star" then
			s.mode, s.left = "hover", rng:NextNumber(0.8, 3)
		else
			s.mode, s.left = "cruise", rng:NextNumber(4, 9)
			local p = randomPoint(room, s)
			s.target = Vector3.new(p.X, 0, s.pos.Z + (p.Z - s.pos.Z) * 0.4)
			to = s.target - s.pos
			flat = Vector3.new(to.X, 0, to.Z)
		end
	end
	local go = Vector3.zero
	if s.mode ~= "hover" and flat.Magnitude > 0.05 then
		if s.style.ahead then
			local off = wrap(math.atan2(-flat.X, -flat.Z) - s.yaw)
			s.yawRate += (clamp(off * 1.5, -s.turn, s.turn) - s.yawRate) * (1 - exp(-dt / s.lag))
			go = Vector3.new(-sin(s.yaw), 0, -cos(s.yaw)) * (s.cruise * math.max(0.15, 1 - abs(off) / 1.5))
		else
			go = flat.Unit * s.cruise
		end
	else
		s.yawRate *= exp(-dt * 5)
	end
	go += Vector3.new(s.push.X, 0, s.push.Z) * math.min(0.6, s.cruise)
	s.vel += (go - s.vel) * (1 - exp(-dt * 5))
	s.pos += s.vel * dt
	if s.style.ahead then
		s.yaw = wrap(s.yaw + s.yawRate * dt)
	else
		s.yaw = 0.2 * sin(s.t * 0.35)
	end
	local cf = CFrame.fromOrientation(0, s.yaw, 0)
	fence(room, s, cf)
	s.pos = Vector3.new(s.pos.X, -room.Y + s.rest, s.pos.Z)
	local v = s.vel.Magnitude
	local busy = clamp(v / 0.8, 0, 1)
	return cf + s.pos, if s.gait == "star" then 1.6 else 0.7 + 3.2 * v / s.len ^ 0.5, if s.gait == "star" then 0.6 else 0.22 + 0.75 * busy
end

RunService.RenderStepped:Connect(function(dt)
	dt = math.min(dt, 0.1)
	Animator.look()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for _, t in tanks do
		local water = waterOf(t.plot)
		if not water or (water.Position - camPos).Magnitude > RANGE + water.Size.X / 2 then
			continue
		end
		local base = water.CFrame
		local room = water.Size / 2
		around = t.order
		local crowded = LOW and #around > 20
		for _, s in around do
			-- fish far away or out of view think and move less often
			s.wait += dt
			s.skip -= 1
			if s.skip > 0 then
				continue
			end
			local step = math.min(s.wait, 0.15)
			s.wait = 0
			s.t += step
			s.feel -= step
			if s.feel <= 0 then
				s.feel = rng:NextNumber(0.2, 0.35)
				feel(t, s)
				elbowRoom(room, s)
			end
			s.push += (s.pushTo - s.push) * (1 - exp(-step * 3))
			local way = s.style.way
			local cf, rate, amp
			if way == "swim" then
				cf, rate, amp = swim(room, s, step)
			elseif way == "drift" then
				cf, rate, amp = drift(room, s, step)
			else
				cf, rate, amp = crawl(room, s, step)
			end
			cf = base * cf
			local reach = s.len * 0.7 + 2
			local dist, seen = Animator.seen(cf.Position, reach)
			if not seen then
				local _, still = Animator.seen(s.drawn, reach) -- its parts are still where it was last drawn
				seen = still
			end
			if seen then
				s.drawn = cf.Position
				-- longer than the tank is deep and turning round: its pieces move closer together, so it stays
				-- inside the glass (from the front you only see a huge head coming at you)
				local h = s.half
				local reachZ = abs(base.ZVector:Dot(cf.XVector)) * h.X + abs(base.ZVector:Dot(cf.YVector)) * h.Y + abs(base.ZVector:Dot(cf.ZVector)) * h.Z
				local fold = 1
				if reachZ > room.Z - 0.6 then
					fold = clamp((room.Z - 0.6 - s.chunk) / math.max(reachZ - s.chunk, 0.1), 0.15, 1)
				end
				Animator.pose(s.rig, step, cf, rate, amp, s.yawRate, base.ZVector, fold)
				s.skip = (if dist < 55 then 1 elseif dist < 90 then 2 elseif dist < 130 then 3 else 4) + (if LOW and (dist > 35 or (crowded and s.len < 3)) then 1 else 0)
			else
				s.skip = 4
			end
		end
	end
	Animator.flush()
end)

return BigTankView
