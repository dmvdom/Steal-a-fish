-- Keep the Pearl, the show: a temple heist. Warm gold light, a camera that sneaks and then runs.
-- Intro: the giant pearl rises out of its clam; two masked crabs burst out of the temple and one
-- snatches it. While you play: a beam of light over the pearl, a burning glow when it is HOT, a
-- red screen when it is stolen from you and a golden PEARL FEVER at the end. (Rules: Games/Pearl.)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Layout = require(ReplicatedStorage.Shared.MGLayout)

local V = Vector3.new
local rgb = Color3.fromRGB
local PINK, GOLD, HOT, RED = rgb(255, 175, 225), rgb(255, 215, 90), rgb(255, 130, 50), rgb(255, 80, 80)
local L = Layout.pearl
local DAIS = L.daisHeight
local THRONE_TALL, CRAB_WIDE, PEARL_WIDE = 13, 9, 6 -- studs

local Act = {}

-- a model made this big, whatever its own size is
local function sized(fx: any, name: string, cf: CFrame, axis: string, studs: number): (any, number)
	local m = fx.model(name, cf)
	local own = if m.size then (m.size :: any)[axis] else studs
	local k = math.clamp(studs / math.max(own, 0.1), 0.1, 10)
	m.scale(k)
	return m, k
end

local function flatLook(from: Vector3, to: Vector3): CFrame
	local t = V(to.X, from.Y, to.Z)
	return if (t - from).Magnitude < 0.05 then CFrame.new(from) else CFrame.lookAt(from, t)
end

local function find(s: any, id: number?): any
	for _, one in s.players do
		if one.player.UserId == id then
			return one
		end
	end
	return nil
end

-- the way (flat, unit) from somebody to the camera: their front, or the nearest side from where
-- nothing stands in the picture. `eyes` = the camera places to test { out, side, up } from the feet
local function openSide(one: any, eyes: { { number } }): (Vector3, Vector3)
	local face = one.root.CFrame.LookVector * V(1, 0, 1)
	face = if face.Magnitude > 0.05 then face.Unit else V(0, 0, 1)
	local skip = RaycastParams.new()
	skip.FilterType = Enum.RaycastFilterType.Exclude
	skip.FilterDescendantsInstances = { one.char }
	for _, turn in { 0, 30, -30, 60, -60, 95, -95, 130, -130, 180 } do
		local way = CFrame.Angles(0, math.rad(turn), 0):VectorToWorldSpace(face)
		local side = V(-way.Z, 0, way.X)
		local free = true
		for _, e in eyes do
			free = free and workspace:Raycast(one.root.Position, way * (e[1] + 1) + side * e[2] + V(0, e[3] - 3, 0), skip) == nil
		end
		if free then
			return way, side
		end
	end
	return face, V(-face.Z, 0, face.X)
end

-- a crab scuttles along the points: little hops and a side to side rock
local function scuttle(s: any, crab: any, points: { Vector3 }, seconds: number, carry: any?)
	s.over(seconds, function(k)
		local x = k * (#points - 1)
		local i = math.min(math.floor(x) + 1, #points - 1)
		local p = points[i]:Lerp(points[i + 1], x - i + 1)
		local step = k * seconds * 16
		local lift = V(0, math.abs(math.sin(step)) * 0.7, 0)
		crab.place(flatLook(p + lift, points[i + 1] + lift) * CFrame.Angles(0, 0, math.sin(step) * 0.12))
		if carry then
			carry.place(CFrame.new(p + lift + V(0, 6.2, 0)))
		end
	end)
end

local function rise(s: any, seconds: number): any
	local home = s.at(0, DAIS + 5.5, 0)
	local pearl, size = sized(s, "Giant Pearl", CFrame.new(home), "X", PEARL_WIDE)
	pearl.spin(50)
	s.over(seconds, function(k)
		local e = 1 - (1 - k) ^ 3
		pearl.scale(size * (0.25 + 0.75 * e))
		pearl.place(CFrame.new(home - V(0, 5 * (1 - e), 0)))
	end)
	s.column(s.at(0, DAIS, 0), PINK, 60, seconds + 0.6)
	return pearl
end

function Act.intro(s: any)
	local home = s.at(0, DAIS + 5.5, 0)
	s.mood("gold", 0.5)
	-- 1. up over the edge of the dais: the pearl
	s.cam(2, { from = s.at(9, DAIS + 1.5, 24), to = s.at(-5, DAIS + 6, 17), look = home, fov = 52, fovTo = 44, roll = -4, rollTo = 2, ease = "out" })
	local pearl = rise(s, 0.9)
	s.sound("riser", 0.5)
	if not s.beat(0.75) then
		return
	end
	s.title("KEEP THE PEARL", "Hold it as long as you can!", PINK, 1.5)
	s.impact(s.at(0, DAIS, 0), { size = 1.4, color = PINK, frame = true, sound = "reveal" })
	if not s.beat(1.2) then
		return
	end
	-- 2. along the front of the temple: both doors burst open
	s.mood("danger", 0.25)
	s.cam(1.7, { from = s.at(27, 3, -44), to = s.at(20, 5, -38), look = s.at(4, 4, -51), lookTo = s.at(2, 3, -45), fov = 70, fovTo = 60, roll = 5, rollTo = -3, ease = "snap" })
	local crabs = {}
	for i, x in L.doors do
		local from = s.at(x, 1, L.templeZ + 2)
		local crab = sized(s, "Thief Crab", flatLook(from, s.at(0, 1, 0)), "X", CRAB_WIDE)
		crabs[i] = crab
		s.after((i - 1) * 0.22, function()
			s.impact(s.at(x, 0.5, L.templeZ + 6), { size = 0.9, color = rgb(210, 200, 185), debris = 12, ring = false })
			scuttle(s, crab, { from, s.at(x * 0.8, 0.5, -48), s.at(x * 0.45, 0.5, -38) }, 1.2)
		end)
	end
	s.words("Thief crabs! They want it too!", 1.7, rgb(255, 190, 170))
	if not s.beat(1.6) then
		return
	end
	-- 3. the heist: one crab has it, the camera runs along
	local crab = crabs[1]
	if crabs[2] then
		scuttle(s, crabs[2], { s.at(10, 0.5, 26), s.at(-4, 0.5, 34), s.at(-24, 0.5, 30) }, 1.9)
	end
	pearl.spin(260)
	scuttle(s, crab, { s.at(14, 0.5, 16), s.at(2, 0.5, 27), s.at(-14, 0.5, 26), s.at(-30, 0.5, 16) }, 2, pearl)
	s.impact(s.at(14, 1, 16), { size = 1.2, color = GOLD, sound = "whoosh" })
	s.speedLines(0.5, 1.2)
	s.kick(8, 0.5)
	s.cam(2, {
		path = { s.at(26, 9, 16), s.at(13, 11.5, 26), s.at(-4, 13.5, 30), s.at(-12, 16, 32) }, -- inside the pillars: none of them gets in the picture
		look = function()
			return crab.at().Position + V(0, 4, 0)
		end,
		fov = 66,
		fovTo = 54,
		ease = "linear",
	})
	s.words("Tag the thief! Holding it long makes it HOT!", 2, GOLD)
	s.beat(2)
end

function Act.short(s: any)
	s.mood("gold", 0.3)
	s.orbit(2.5, { at = s.at(0, DAIS + 4, 0), radius = 17, radiusTo = 25, height = 3, heightTo = 9, a = -25, b = 30, fov = 50, fovTo = 60 })
	rise(s, 0.5)
	if not s.beat(0.35) then
		return
	end
	s.title("KEEP THE PEARL", "Hold it! HOT pearl = double points", PINK)
	s.impact(s.at(0, DAIS, 0), { size = 1.2, color = PINK, sound = "reveal" })
	s.beat(2.15)
end

function Act.finale(s: any, info: any)
	local home = s.at(0, DAIS + 5.5, 0)
	local one = if info.won == false then nil else find(s, info.winner)
	s.mood("gold", 0.2)
	if not one then
		s.orbit(2.4, { at = home, radius = 24, height = 7, a = -20, b = 35, fov = 54 })
		rise(s, 0.6)
		s.title("TIME'S UP!", "The pearl goes home", PINK)
		s.beat(2.4)
		return
	end
	-- the pearl flies to its keeper, who gets the throne
	local root = one.root
	local look, side = openSide(one, { { 24, 8, 6 }, { 14, -5, 7.5 } })
	local feet = root.Position - V(0, 3, 0)
	s.cam(2.4, { from = feet + look * 24 + side * 8 + V(0, 6, 0), to = feet + look * 14 - side * 5 + V(0, 7.5, 0), look = feet + V(0, 6.5, 0), fov = 60, fovTo = 50, roll = 3, rollTo = -2, ease = "out" })
	local throne, size = sized(s, "Pearl Throne", CFrame.lookAt(feet - look * 6.5, feet), "Y", THRONE_TALL)
	s.over(0.3, function(k)
		throne.scale(size * (0.2 + 0.8 * k))
	end)
	local pearl = sized(s, "Giant Pearl", CFrame.new(home), "X", 3.4)
	local from = if info.pos then info.pos else home
	local over = root.Position + V(0, 5.6, 0)
	s.over(0.6, function(k)
		pearl.place(CFrame.new(from:Lerp(over, k * k) + V(0, math.sin(k * math.pi) * 9, 0)))
	end)
	s.sound("whoosh", 0.6)
	if not s.beat(0.6) then
		return
	end
	pearl.spin(120)
	s.impact(feet, { size = 1.5, color = PINK, frame = true, sound = "jackpot" })
	s.column(feet, GOLD, 60, 1.6)
	s.title(string.upper(one.name), "keeper of the pearl!", GOLD)
	s.confetti({ PINK, GOLD, rgb(255, 255, 255) }, 45)
	s.beat(1.8)
end

---------------------------------------------------------------------------
-- while you play
---------------------------------------------------------------------------
type State = { glow: Highlight?, lamp: any, line: any, pearl: Vector3, holder: number, ten: number, fever: boolean, playing: boolean }
local states: { [any]: State } = setmetatable({}, { __mode = "k" }) :: any
local function stateOf(fx: any): State
	local st = states[fx]
	if not st then
		st = { glow = nil, lamp = nil, line = nil, pearl = fx.at(0, DAIS + 3.5, 0), holder = 0, ten = 0, fever = false, playing = true }
		states[fx] = st
	end
	return st
end

local function me(): number
	return Players.LocalPlayer.UserId
end

-- the outline round whoever has the pearl
local function glow(fx: any, id: number, color: Color3?)
	local st = stateOf(fx)
	if st.glow then
		st.glow:Destroy()
		st.glow = nil
	end
	local p = if id ~= 0 then Players:GetPlayerByUserId(id) else nil
	if color and p and p.Character and fx.alive() then
		local h = Instance.new("Highlight")
		h.Adornee = p.Character
		h.FillColor = color
		h.FillTransparency = 0.65
		h.OutlineColor = color:Lerp(Color3.new(1, 1, 1), 0.4)
		h.DepthMode = Enum.HighlightDepthMode.Occluded
		h.Parent = fx.folder
		st.glow = h
	end
end

Act.events = {
	pearl = function(fx: any, info: any)
		local st = stateOf(fx)
		st.holder = info.id or 0
		local mine = fx.playing and st.holder == me()
		local lost = fx.playing and info.from == me()
		glow(fx, st.holder, PINK)
		if info.stolen then
			fx.impact(info.pos, { size = 1.1, color = if info.crab then RED else GOLD, frame = mine or lost, sound = "bonk" })
		else
			fx.ring(info.pos, 8, PINK, 0.5)
			fx.burst(info.pos, PINK, 10)
		end
		if mine then
			fx.banner(if info.stolen then "STOLEN! RUN!" else "YOU GOT THE PEARL!", GOLD)
			fx.sound("reward", 0.5)
			fx.kick(8, 0.45)
			if info.stolen then
				fx.speedLines(0.6, 1.4)
			end
		elseif lost then
			fx.banner(if info.crab then "A CRAB TOOK IT! TAG IT!" else "STOLEN! GET IT BACK!", RED)
			fx.vignette(RED, 0.8, 1)
			fx.freeze(0.08)
			fx.shake(0.5, 0.4)
			fx.sound("caught", 0.5)
		else
			fx.float(info.pos, info.holder .. " has the pearl!", rgb(255, 245, 200))
		end
	end,
	pearlhot = function(fx: any, info: any)
		glow(fx, info.id, HOT)
		fx.ring(info.pos - V(0, 2, 0), 12, HOT, 0.6)
		fx.burst(info.pos + V(0, 4, 0), HOT, 16)
		if fx.playing and info.id == me() then
			fx.banner("HOT PEARL! EXTRA POINTS!", HOT)
			fx.vignette(HOT, 0.55, 1.6)
			fx.sound("levelUp", 0.5)
			fx.kick(5, 0.4)
		else
			fx.float(info.pos, "HOT PEARL!", HOT)
			fx.sound("chime", 0.35, 1.2, info.pos)
		end
	end,
	pearlfever = function(fx: any, info: any)
		local st = stateOf(fx)
		st.fever = true
		fx.column(fx.at(0, DAIS, 0), GOLD, 80, 1.6)
		fx.fireworks(fx.at(0, DAIS + 6, -30), { GOLD, PINK, HOT }, 4)
		if fx.playing then
			fx.mood("gold", 0.6)
			fx.banner("PEARL FEVER! DOUBLE POINTS!", GOLD)
			fx.flash(GOLD, 0.35, 0.4)
			fx.shake(0.4, 0.5)
			fx.sound("alarm", 0.4)
		end
		fx.impact(info.pos, { size = 1.3, color = GOLD, sound = "impact" })
	end,
}

-- every tenth of a second while you are in the round
function Act.update(fx: any, info: any)
	if not info.pearl then
		return
	end
	local st = stateOf(fx)
	st.pearl = info.pearl
	st.holder = info.holder or 0
	local mine = st.holder == me()
	if not st.lamp then
		-- the lighthouse beam over the pearl, and a thin line that leads you there
		st.lamp = fx.part({ Name = "PearlBeam", Shape = Enum.PartType.Cylinder, Material = Enum.Material.Neon, Color = PINK, Transparency = 0.6, Size = V(60, 1.4, 1.4) })
		st.line = fx.beam(function()
			return if st.playing and st.holder ~= me() then Players.LocalPlayer else nil
		end, function()
			return st.pearl
		end, PINK, nil, 0.22)
		st.line.part.Transparency = 0.6
		local at = st.pearl
		fx.tick(function(dt)
			at = at:Lerp(st.pearl, math.min(1, dt * 12))
			st.lamp.CFrame = CFrame.new(at + V(0, 32, 0)) * CFrame.Angles(0, 0, math.pi / 2)
			return false
		end)
	end
	local heat = info.heat or 0
	st.lamp.Color = if st.fever then GOLD else PINK:Lerp(HOT, heat)
	st.lamp.Transparency = if mine then 0.93 else 0.6 - 0.2 * heat
	local ten = math.floor((info.points or 0) / 10)
	local grew = ten > st.ten
	if ten > st.ten then
		st.ten = ten
	end
	-- (the last ten seconds belong to the big clock)
	if grew and (info.timeLeft or 60) > 10 then
		fx.score(ten * 10 .. " POINTS!", if (info.mult or 1) > 1 then HOT else GOLD)
		fx.sound("coin", 0.45)
	end
end

function Act.stop(fx: any)
	local st = states[fx]
	if st then
		if st.glow then
			st.glow:Destroy()
		end
		if st.line then
			st.line.stop()
		end
		if st.lamp then
			st.lamp:Destroy()
		end
		st.playing = false
		states[fx] = nil
	end
end

return Act
