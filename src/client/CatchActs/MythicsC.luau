-- Films for the six newest Mythic fish. Every one has its own little story, told with the tools of
-- client/CatchKit (read its head first). RareCatch picks them by name.
--   Planet Juggler        a circus in the night: five worlds, bigger and bigger, and one is thrown to you
--   Shortcut Eel          a tail taps your shoulder, a head grins on the other side, and then the floor opens
--   Sabertooth Sea Lion   one roar freezes a whole storm where it stands, and then the king wants a cuddle
--   Nine-Comet Fox Shark  nine little flames dance round you, race up to the stars and come back as nine tails
--   Rollercoaster Eel     click, click, click, up the hill; the track down there has a face
--   Surf Stallion         eight horses of foam leap over you, and the last one lets you ride
--
-- One function tells each story. In calm mode it takes the `calm` branches: fewer cuts, wide and slow
-- pictures; the kit itself leaves out flashes and shaking. Props are queued at the start and wait hidden.
local CatchKit = require(script.Parent.Parent.CatchKit)

type Scene = CatchKit.Scene

local V = Vector3.new
local rgb = Color3.fromRGB
local A = CFrame.Angles
local TAU = math.pi * 2
local UP = Vector3.yAxis

local mix, smooth, ease, along, bezier = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.along, CatchKit.bezier

---------------------------------------------------------------------------
-- Tools these films share
---------------------------------------------------------------------------
-- how far away a camera has to stand so that this many studs fit in the picture, on any screen
local function far(w: number, h: number, fov: number): number
	local cam = workspace.CurrentCamera
	local view = if cam then cam.ViewportSize else Vector2.new(16, 9)
	local t = math.tan(math.rad(fov / 2))
	return math.max(h / (1.6 * t), w / (1.86 * t * view.X / math.max(view.Y, 1)))
end

-- not under water, and high enough to look over the stones of the ring
local function clear(s: Scene, pos: Vector3): Vector3
	local p: Vector3 = s.C:PointToObjectSpace(pos)
	local floor = mix(1.5, 7.5, smooth((math.sqrt(p.X * p.X + p.Z * p.Z) - 14) / 9))
	return s.at(p.X, math.max(p.Y, floor), p.Z)
end

local function spot(what: any, k: number): Vector3
	return if type(what) == "function" then what(k) else what
end

-- The camera that keeps something whole in the picture. o:
--   aim (Vector3 or fn(k)), way (from there to the camera, any length), wayTo
--   w, h = how many studs have to fit, wTo, hTo; fov (50), fovTo; roll, rollTo; ease
local function frame(s: Scene, seconds: number, o: any)
	s.shot(seconds, function(_, q: number)
		local k = ease(o.ease, q)
		local aim = spot(o.aim, k)
		local fov = mix(o.fov or 50, o.fovTo or o.fov or 50, k)
		local way: Vector3 = o.way:Lerp(o.wayTo or o.way, k).Unit
		local d = far(mix(o.w, o.wTo or o.w, k), mix(o.h, o.hTo or o.h, k), fov)
		return CFrame.lookAt(clear(s, aim + way * d), aim) * A(0, 0, mix(o.roll or 0, o.rollTo or o.roll or 0, k)), fov
	end)
end

-- a curve through four points (CatchKit.bezier takes three)
local function cubic(p: { Vector3 }, k: number): Vector3
	local a, b, c = p[1]:Lerp(p[2], k), p[2]:Lerp(p[3], k), p[3]:Lerp(p[4], k)
	return a:Lerp(b, k):Lerp(b:Lerp(c, k), k)
end

local function onFish(s: Scene): () -> Vector3
	return function()
		return if s.cf then s.cf.Position else s.at(0, 9, 0)
	end
end

-- the first few boxes of a prop; slow phones get fewer
local function some(art: { any }, s: Scene, low: number): { any }
	return if s.low then table.move(art, 1, math.min(low, #art), 1, {}) else art
end

-- a prop pops up at a place: from nothing to its size, with a little too much at the end
local function pop(rig: any, seconds: number, cf: CFrame, size: number)
	rig.place(cf)
	rig.scale(0.02)
	rig.show(true)
	rig.grow(seconds, size, "back")
end

local function shut(rig: any, seconds: number)
	rig.grow(seconds, 0.02, "in", rig.hide)
end

-- you, somewhere else than on your spot (calmSea and the end of a film put you back)
local function put(s: Scene, cf: CFrame)
	s.show.actor.place(cf)
end

---------------------------------------------------------------------------
-- Planet Juggler: one spotlight, a drum roll, and five little worlds pop out of the sea like balls. The seal
-- throws them round and round until they are as big as houses. Then it throws you one... and one more.
---------------------------------------------------------------------------
-- a ball in steps, seven cells wide; what is after the sixth box are its lands
local BALL: { any } = {
	{ 0, 0, 0, 5.4, 5.4, 3, "a" }, { 0, 0, 0, 5.4, 3, 5.4, "b" }, { 0, 0, 0, 3, 5.4, 5.4, "a" },
	{ 0, 0, 0, 7, 3, 3, "a" }, { 0, 0, 0, 3, 7, 3, "b" }, { 0, 0, 0, 3, 3, 7, "a" },
	{ 1.2, 1.7, -2.2, 2.6, 1.3, 1.6, "c" }, { -1.6, -1.6, -1.9, 1.8, 1.4, 2.1, "c" }, { -1.2, 1.3, 2.3, 2.4, 1.5, 1.5, "c" },
}
local HOOPS: { any } = { -- the ring of the last one
	{ 0, 0, 5, 6, 0.6, 1.3, "r" }, { 0, 0, -5, 6, 0.6, 1.3, "r" }, { 5, 0, 0, 1.3, 0.6, 6, "r" }, { -5, 0, 0, 1.3, 0.6, 6, "r" },
	{ 3.7, 0, 3.7, 1.9, 0.5, 1.9, "r" }, { -3.7, 0, 3.7, 1.9, 0.5, 1.9, "r" }, { 3.7, 0, -3.7, 1.9, 0.5, 1.9, "r" }, { -3.7, 0, -3.7, 1.9, 0.5, 1.9, "r" },
}
local WORLDS = {
	{ a = rgb(218, 104, 62), b = rgb(240, 152, 94), c = rgb(158, 66, 48) }, -- desert
	{ a = rgb(70, 146, 236), b = rgb(52, 116, 214), c = rgb(92, 196, 104) }, -- sea
	{ a = rgb(178, 122, 236), b = rgb(206, 162, 250), c = rgb(144, 90, 208), r = rgb(255, 214, 96) }, -- the one with the ring
	{ a = rgb(250, 134, 184), b = rgb(255, 188, 214), c = rgb(255, 244, 236) }, -- candy
	{ a = rgb(178, 226, 246), b = rgb(238, 250, 255), c = rgb(122, 186, 232) }, -- ice
}

local function planetJuggler(s: Scene)
	local at, calm = s.at, s.calm
	local count = if s.low then 4 else 5
	local worlds = {}
	for i = 1, count do
		local art = some(BALL, s, 7)
		if WORLDS[i].r then
			art = table.clone(art)
			for n, b in HOOPS do
				if not s.low or n <= 4 then
					table.insert(art, b)
				end
			end
		end
		worlds[i] = s.voxels(art, { cell = 0.4, key = WORLDS[i], hidden = true })
	end
	-- they fly in a circle: o.r wide, o.y high, o.tilt = 1 stands up like a wheel, 0 lies flat; o.k = how big
	local o = { on = false, r = 7, y = 16, tilt = 1, k = 0.9, a = 0, speed = 4 }
	s.tick(function(dt, t)
		o.a += o.speed * dt
		if not o.on then
			return
		end
		for i, world in worlds do
			local a = o.a + i / count * TAU
			local up = math.sin(a) * o.r
			world.place(CFrame.new(at(math.cos(a) * o.r, o.y + up * o.tilt + math.sin(a * 2 + i) * 1.4 * (1 - o.tilt), up * (1 - o.tilt))) * A(0.35, t * 0.9 + i, 0))
			world.scale(o.k)
		end
	end)
	local spotlight = s.ray(at(0, 60, 4), at(0, 0.7, 0), { color = rgb(255, 240, 200), width = 2, width2 = 17, alpha = 0.6 })

	-- 1  a drum roll in the dark, and something pops up: one, two, three...
	s.stand()
	s.open(0.35)
	s.lights(0.8, 0.8, 1, 0)
	s.weather("stars", { much = 0.7 })
	s.beats("click", if calm then 8 else 16, if calm then 0.19 else 0.095, 0.3, 0.55)
	for i, world in worlds do
		s.after(0.2 + i * 0.2, function()
			local x = (i - (count + 1) / 2) * -4.6
			pop(world, 0.3, CFrame.new(at(x, 1.9, 0)) * A(0.3, i, 0), 1.15)
			s.splash(at(x, 0.6, 0), 3)
			s.sound("bubble", 1, 0.8 + i * 0.17)
			s.sound("click", 0.8, 0.7 + i * 0.15)
		end)
	end
	s.cam(1.55, { from = at(-9, 2.6, -13), to = at(-2, 4, -17), look = at(1, 2.4, 0), fov = 56, fovTo = 60 })
	if not s.beat(1.5) then
		return
	end

	-- 2  the star of the show comes up right under them
	local nose = V(0.93, 0, -0.38)
	s.sound("splash", 1.1, 0.9)
	s.sound("fanfare", 0.7, 1.15)
	s.splash(at(0, 0.6, 0), 8)
	s.lights(1.3, 1.3, 1.1, 0.15)
	s.shake(1.2, 0.4)
	s.swim(function(t)
		local hop = math.sin(math.min(t / 0.7, 1) * math.pi) * 3
		return s.pose(at(0, mix(-9, 8.4, ease("out", t / 0.45)) + hop, 0), nose, at(0, 9, -40), math.sin(t * 5) * 0.05), 3
	end)
	for i, world in worlds do
		local from, a = world.cf, o.a + 4 * 0.5 + i / count * TAU
		s.over(0.5, function(k)
			local to = at(math.cos(a) * o.r, o.y + math.sin(a) * o.r, 0)
			world.place(CFrame.new(from.Position:Lerp(to, k) + V(0, math.sin(k * math.pi) * 6, 0)) * A(0.35, k * 4, 0))
			world.scale(mix(1.15, o.k, k))
		end, function()
			o.on = true
		end)
	end
	for i = 0, 4 do
		s.after(0.5 + i * 0.22, function()
			s.sound("coin", 0.35, 0.9 + i * 0.12)
		end)
	end
	frame(s, 1.5, { aim = at(0, 12.5, 0), way = V(-0.25, -0.05, -1), wayTo = V(0.2, 0, -1), w = 24, h = 25, fov = 50 })
	if not s.beat(1.35) then
		return
	end

	-- 3  bigger, and bigger, and round the whole ring
	s.sound("riser", 0.8, 1.2)
	s.sound("starship", 0.7, 0.8)
	s.over(1.1, function(k)
		local e = smooth(k)
		o.tilt = 1 - smooth(k * 1.6)
		o.r, o.y, o.k = mix(7, 37, e), mix(16, 21, e), mix(0.9, 6.4, e)
		o.speed = mix(4, if calm then 0.7 else 1.25, e)
	end)
	s.ribbon(false)
	if calm then
		s.cam(2.4, { from = at(-10, 26, -88), to = at(8, 24, -92), look = at(0, 14, 0), fov = 60 })
		if not s.beat(2.1) then
			return
		end
	else
		s.cam(1.25, { from = at(-6, 14, -46), to = at(6, 25, -74), look = at(0, 15, 0), fov = 62, ease = "out" })
		if not s.beat(1.15) then
			return
		end
		-- and you, tiny, under a sky full of rolling worlds
		s.act("shock", 0.2)
		s.sound("boom", 0.7, 0.6)
		s.shake(0.5, 1)
		s.cam(1.15, { from = at(4.5, 3.2, 31.5), to = at(2.5, 3.4, 32), look = at(0, 14, 0), lookTo = at(-2, 17, 0), fov = 84, sway = 0.8 })
		if not s.beat(1.1) then
			return
		end
	end

	-- 4  silence. It throws you the sea.
	o.on = false
	s.quiet("starship")
	s.quiet("fanfare")
	s.duck(0, 2)
	for _, world in worlds do
		world.hide()
	end
	s.hideFish()
	s.act("hold", 0.12)
	local ball = worlds[2]
	local hold = s.head() + V(0, 3.4, -0.2)
	ball.scale(0.75)
	ball.show(true)
	s.over(0.3, function(k)
		ball.place(CFrame.new(hold + V(1 - k, 9 * (1 - k) * (1 + k), -7 * (1 - k))) * A(0.3, k * 3, 0))
	end, function()
		s.sound("thud", 0.6, 1.7)
		s.sound("chime", 0.7, 1.3)
		s.act("brace", 0.12)
		s.over(1.6, function(k, t) -- don't drop it!
			ball.place(CFrame.new(s.show.actor.hands() + V(math.sin(t * 9) * 0.35 * (1 - k * 0.5), 1.15, 0)) * A(0.3, 3 + t, math.sin(t * 9) * 0.3))
		end)
	end)
	s.cam(1.9, { from = s.head() + V(-3.4, 0.2, -10.5), to = s.head() + V(-1.6, 0.4, -9.4), look = s.head() + V(0, 0.9, 0), fov = 48 })
	if not s.beat(if calm then 1.05 else 0.95) then
		return
	end
	-- boink: a hat with a ring
	local hat = worlds[3]
	hat.scale(0.72)
	hat.show(true)
	s.over(0.22, function(k)
		hat.place(CFrame.new(s.head() + V(0, 1.1 + 7 * (1 - k), 0)) * A(0.16, 0, 0.14))
	end, function()
		s.sound("impact", 0.4, 1.8)
		s.sound("bubble", 1.1, 0.7)
		s.act("shock", 0.12)
		s.shake(0.8, 0.2)
		local here = s.head()
		ball.move(0.8, CFrame.new(here + V(-7, -9, -3)) * A(2, 0, 1), "in")
		s.puff(here + V(0, 1.5, 0), 24, { kind = "spark", color = rgb(255, 220, 110), size = 0.9, speed = 9 })
		s.over(0.9, function(_, t)
			hat.place(CFrame.new(s.head() + V(0, 1.1 + math.abs(math.sin(t * 9)) * 0.7 * math.exp(-t * 5), 0)) * A(0.16, t * 2.4, 0.14 + math.sin(t * 13) * 0.1 * math.exp(-t * 3)))
		end)
	end)
	if not s.beat(if calm then 1 else 0.9) then
		return
	end

	-- 5  and the seal? It claps
	hat.hide()
	ball.hide()
	s.swim(function(t)
		local clap = math.abs(math.sin(t * 9))
		return s.pose(at(0, 8.6 + clap * 0.7, 0), nose, at(0, 9, -40), math.sin(t * 9) * 0.07), 6
	end)
	spotlight.fade(0.7, 0.2)
	s.sound("levelUp", 0.8)
	s.beats("thud", 5, 0.17, 0.6, 2, 0.05)
	s.weather("petals", { much = 2.4, color = rgb(255, 214, 96), color2 = rgb(242, 108, 167), at = at(0, 24, -4), box = V(34, 1, 24) })
	frame(s, 1.3, { aim = at(0, 9, 0), way = V(0.1, 0.02, -1), wayTo = V(-0.12, 0.02, -1), w = 17, h = 17.5, wTo = 16, hTo = 16.5, fov = 42 })
	if not s.beat(1.2) then
		return
	end
	spotlight.stop()
	s.calmSea(1.2)
	s.beat(1.2)
end

---------------------------------------------------------------------------
-- Shortcut Eel: a gate opens behind you and a tail taps your shoulder. You turn round; a head grins on the
-- other side. Gates everywhere, one eel sewn through all of them. And then one opens under your feet.
---------------------------------------------------------------------------
local GATE: { any } = {
	{ 0, 3.2, 0, 3.4, 1.2, 1.3, "s" }, { 0, -3.2, 0, 3.4, 1.2, 1.3, "s" }, { 3.2, 0, 0, 1.2, 3.4, 1.3, "s" }, { -3.2, 0, 0, 1.2, 3.4, 1.3, "s" },
	{ 2.35, 2.35, 0, 1.5, 1.5, 1.1, "r", true }, { -2.35, 2.35, 0, 1.5, 1.5, 1.1, "r", true }, { 2.35, -2.35, 0, 1.5, 1.5, 1.1, "r", true }, { -2.35, -2.35, 0, 1.5, 1.5, 1.1, "r", true },
	{ 0, 0, 0, 5.2, 5.2, 0.5, "d" }, { 0.5, 0.4, 0, 2.6, 0.7, 0.7, "v", true }, { -0.7, -0.8, 0, 2, 0.7, 0.7, "v", true },
}
local GRIN: { any } = {
	{ 0, 0, 0, 3, 2.4, 2.8, "g" }, { 1.35, 0.55, -0.7, 0.7, 1.1, 1.1, "w" }, { -1.35, 0.55, -0.7, 0.7, 1.1, 1.1, "w" }, { 0, 1.35, 0.2, 2.6, 0.7, 2.5, "n" },
	{ 1.6, 0.5, -0.95, 0.4, 0.7, 0.7, "k" }, { -1.6, 0.5, -0.95, 0.4, 0.7, 0.7, "k" }, { 0, -0.95, -0.3, 2.7, 0.7, 2.6, "l" }, { 0, -0.5, -1.4, 2.1, 0.3, 0.2, "k" },
	{ 1.1, -0.2, -2, 0.3, 0.3, 1.5, "p", true }, { -1.1, -0.2, -2, 0.3, 0.3, 1.5, "p", true },
}
local EEL = { s = rgb(214, 216, 234), d = rgb(26, 20, 52), v = rgb(136, 84, 216), g = rgb(74, 226, 132), l = rgb(204, 244, 178), n = rgb(38, 42, 92), p = rgb(250, 92, 196) }
-- where they hang: 1 to 2, 3 to 4, 5 to 6 are joined by a piece of eel
local GATES_AT = { V(19, 8, 5), V(11.5, 19, 6), V(3.5, 8.5, 0), V(-4, 20, 4), V(-11, 8.5, 0), V(-19, 17.5, 6) }

local function shortcutEel(s: Scene)
	local at, calm = s.at, s.calm
	local head = s.voxels(some(GRIN, s, 8), { cell = 0.72, key = EEL, hidden = true })
	local count = if s.low then 4 else 6
	local gates = {}
	for i = 1, count do
		local key = table.clone(EEL) :: any
		key.r = if i % 2 == 1 then rgb(92, 240, 138) else rgb(255, 92, 200)
		gates[i] = s.voxels(some(GATE, s, 9), { cell = 1, key = key, hidden = true })
	end
	-- pieces of eel; the links run along the curve for ever (they step back by two, and look the same)
	local links = if s.low then 6 else 10
	local arcs = {}
	for i = 1, count / 2 do
		local a, b = GATES_AT[i * 2 - 1], GATES_AT[i * 2]
		local way = { at(a.X, a.Y, a.Z), at(a.X - 1, a.Y - 4, a.Z - 9), at(b.X + 1, b.Y + 5, b.Z - 9), at(b.X, b.Y, b.Z) }
		arcs[i] = s.chain({ count = 10, width = 1.9, tip = 1, grow = 0, colors = { EEL.g, rgb(46, 176, 104) }, curve = function(k, t)
			return cubic(way, math.clamp(k + (t * 1.1) % (2 / links), 0, 1))
		end })
	end
	local sew = arcs[1].curve

	-- 1  a tail... tap, tap
	local back = at(-7.4, 8.4, 26.5)
	local tapping = 0
	arcs[1].curve = function(k, t)
		local tip = s.head() + V(-1.8, mix(1.4, -0.4, tapping), 0)
		local root = back
		local p = root:Lerp(tip, k) + V(0, math.sin(k * math.pi) * 2.2, 0)
		return p + V(math.sin(t * 5 + k * 5) * 0.25 * k, 0, 0)
	end
	s.stand()
	s.open(0.35)
	pop(gates[2], 0.3, CFrame.new(back) * A(0, -0.6, 0), 0.8)
	s.sound("starship", 0.35, 2)
	s.sound("bubble", 0.8, 0.7)
	s.after(0.3, function()
		arcs[1].reach(0.35, 1)
	end)
	for i = 0, 1 do
		s.after(0.75 + i * 0.27, function()
			s.over(0.2, function(k)
				tapping = math.sin(k * math.pi)
			end)
			s.after(0.1, function()
				s.sound("click", 1.3, 0.8 + i * 0.2)
			end)
		end)
	end
	s.cam(1.45, { from = at(2.5, 6.2, 11), to = at(1.5, 6.6, 12.5), look = at(-3, 6.4, 24.5), fov = 54 })
	if not s.beat(1.32) then
		return
	end
	-- you turn round: nothing. But on the other side...
	s.face(at(-1, 0, 60))
	arcs[1].reach(0.12, 0, "in")
	shut(gates[2], 0.2)
	s.sound("whoosh", 0.7, 1.7)
	s.after(0.3, function()
		pop(gates[1], 0.25, CFrame.new(at(4, 6.2, 20)) * A(0, -0.25, 0), 0.72)
		s.sound("bubble", 0.9, 1.2)
		pop(head, 0.35, CFrame.new(at(3.8, 6.1, 18.8)) * A(0, -0.25, 0), 1)
		s.sound("coin", 0.6, 1.6)
		s.over(0.9, function(_, t)
			head.place(CFrame.new(at(3.8, 6.1 + math.abs(math.sin(t * 11)) * 0.35, 18.6)) * A(0, -0.25, math.sin(t * 11) * 0.12))
		end)
	end)
	s.cam(1.25, { from = at(0.8, 6.6, 8.5), to = at(1, 6.6, 9.5), look = at(1.4, 5.9, 22), fov = 54 })
	if not s.beat(1.2) then
		return
	end

	-- 2  gates, gates, gates, and one eel in all of them
	shut(head, 0.12)
	s.act("shock", 0.2)
	s.stand()
	arcs[1].curve = sew
	s.sound("riser", 0.7, 1.5)
	for i, gate in gates do
		s.after((i - 1) * 0.11, function()
			local p = GATES_AT[i]
			pop(gate, 0.28, CFrame.new(at(p.X, p.Y, p.Z)), 1.15)
			s.sound("bubble", 0.9, 0.7 + i * 0.13)
			if i % 2 == 0 then
				arcs[i / 2].reach(0.45, 1)
				s.sound("whoosh", 0.7, 0.9 + i * 0.12)
			end
		end)
	end
	s.lights(1.3, 1.2, 1, 0.2)
	frame(s, 2, { aim = at(0, 13.5, 3), way = V(-0.35, -0.02, -1), wayTo = V(0.35, 0.05, -1), w = 46, h = 27, wTo = 43, hTo = 25, fov = 58 })
	if not s.beat(1.65) then
		return
	end

	-- 3  all shut. Quiet. One little gate, and it opens right under your nose
	s.quiet("riser")
	for i, gate in gates do
		shut(gate, 0.12 + i * 0.03)
	end
	for _, arc in arcs do
		arc.reach(0.15, 0, "in")
	end
	s.sound("whoosh", 0.8, 1.9)
	s.duck(0, 1)
	s.act("stand", 0.3)
	s.after(0.42, function()
		pop(gates[1], 0.2, CFrame.new(s.head() + V(-0.4, 0.2, -3.6)) * A(0, 0.35, 0), 0.42)
		s.sound("bubble", 0.6, 1.8)
		s.after(0.2, function()
			head.place(CFrame.lookAt(s.head() + V(-0.3, 0.1, -3.2), s.head()))
			head.scale(0.5)
			head.show(true)
			head.move(0.18, CFrame.lookAt(s.head() + V(0, 0.05, -1.75), s.head()), "out", function()
				s.sound("coin", 0.9, 2) -- boop
				s.puff(s.head() + V(0, 0.2, -0.8), 8, { kind = "spark", color = EEL.p, size = 0.6, speed = 4 })
				head.move(0.25, CFrame.lookAt(s.head() + V(-0.2, 0.1, -2.7), s.head()), "in")
			end)
		end)
	end)
	s.shot(1.2, function(_, k: number)
		local you: Vector3 = s.head()
		return CFrame.lookAt(you + V(mix(-7.6, -6.6, k) * s.fit(1.5), 0.7, -3.4), you + V(0, 0.1, -1.3)), 44
	end)
	if not s.beat(1.05) then
		return
	end

	-- 4  and here is all of it: half here, half there
	head.hide()
	gates[1].hide()
	s.sound("impact", 1)
	s.sound("reveal", 0.9)
	s.sound("splash", 0.8, 1.2)
	s.flash(EEL.g, 0.55, 0.3)
	s.shake(1.8, 0.4)
	s.act("shock", 0.1)
	s.lights(1.35, 1.4, 1, 0.1)
	s.wave({ color = s.colors.hot, from = 4, to = 60 })
	s.puff(at(0, 10, 0), 60, { kind = "spark", color = EEL.g, color2 = EEL.p, size = 1.6, speed = 26, reach = 8, pull = 4 })
	s.swim(function(t)
		local e = ease("out", t / 0.4)
		return s.pose(at(mix(-16, 0, e), 10.5 + math.sin(t * 2) * 0.4, mix(8, 0, e)), V(0.95, 0, mix(-0.9, -0.35, e)), at(0, 10, -40), math.sin(t * 2.2) * 0.05), 4
	end)
	frame(s, 1.7, { aim = at(0, 10.6, 0), way = V(0.3, 0.02, -1), wayTo = V(-0.15, 0.06, -1), w = 21, h = 14.5, wTo = 19, hTo = 13, fov = 44, ease = "out" })
	if not s.beat(1.5) then
		return
	end

	-- 5  a shortcut for you too: in at the bottom, out at the top, in at the bottom...
	s.hideFish()
	local low, high = s.top + 0.35, s.top + 17
	local flat = A(math.pi / 2, 0, 0)
	pop(gates[1], 0.16, CFrame.new(at(0, low, s.R)) * flat, 0.86)
	pop(gates[2], 0.16, CFrame.new(at(0, high, s.R)) * flat, 0.86)
	s.sound("bubble", 1.1, 0.5)
	local fall, laps = 0, if calm then 2.2 else 4
	local whole = 0
	s.over(1.3, function(k, t)
		fall = laps * k ^ 1.35
		if math.floor(fall) > whole then
			whole = math.floor(fall)
			s.sound("bubble", 0.8, 0.8 + whole * 0.2)
			s.sound("whoosh", 0.6, 1 + whole * 0.2)
		end
		local part = fall % 1
		local y = if fall < 1 then mix(low, low - 6, part * 1.1) else mix(high - 1, low - 5.6, part)
		put(s, CFrame.lookAt(at(0, y, s.R), at(0, y, 0)) * A(0, if calm then 0 else math.sin(t * 9) * 0.5, 0))
	end, function()
		s.stand()
		s.act("brace", 0)
		s.sound("thud", 1, 0.9)
		s.shake(0.8, 0.25)
		s.puff(at(0, s.top + 0.4, s.R), 20, { color = rgb(220, 206, 170), size = 0.6, speed = 7 })
		shut(gates[1], 0.15)
		shut(gates[2], 0.15)
	end)
	s.after(0.3, function()
		-- somebody finds this very funny
		pop(gates[3], 0.2, CFrame.new(at(6.4, 9, 22.6)) * A(0, -0.3, 0), 0.8)
		pop(head, 0.25, CFrame.new(at(6.2, 9, 21.4)) * A(0, -0.3, 0), 1.1)
		s.over(1.2, function(_, t)
			head.place(CFrame.new(at(6.2, 9 + math.abs(math.sin(t * 12)) * 0.4, 21.2)) * A(0, -0.3, math.sin(t * 12) * 0.14))
		end)
	end)
	frame(s, 1.6, { aim = at(1.2, s.top + 7.6, s.R), way = V(0.12, -0.12, -1), w = 18, h = 16.5, fov = 52 })
	if not s.beat(1.45) then
		return
	end
	for _, gate in gates do
		gate.hide()
	end
	head.hide()
	s.calmSea(1.2)
	s.beat(1.2)
end

---------------------------------------------------------------------------
-- Sabertooth Sea Lion: a storm all round the ring. It jumps up its rock, breathes in, and ROARS: the waves
-- freeze where they stand, a crown of ice. In the silence it lies down next to you and purrs, and the ice cracks.
---------------------------------------------------------------------------
local ROCK: { any } = {
	{ 0, 1.6, 0, 13, 3.2, 9, "d" }, { 0.6, 4, 0.4, 9, 2.4, 7, "m" }, { -0.3, 6.2, 0, 7, 2.2, 5.6, "h" },
	{ -0.3, 7.5, 0, 7.3, 0.5, 5.9, "w" }, { 7, 1.2, -2.4, 4.4, 2.4, 4.6, "m" }, { -6.6, 1.8, 1.6, 4, 3.6, 4.6, "m" },
	{ 7, 2.6, -2.4, 4.6, 0.5, 4.8, "w" }, { -6.6, 3.8, 1.6, 4.2, 0.5, 4.8, "w" },
}
local BREAKER: { any } = { -- its lip hangs toward -Z
	{ 0, 1, 2, 11, 6, 6, "d" }, { 0, 5.4, 1, 9.6, 4.4, 4.6, "m" }, { 0, 8.8, -1, 8.6, 3, 4.6, "h" }, { 0, 10, -4, 7.4, 1.8, 2.6, "w" },
}
local SPIKES: { any } = { { 2.4, 7.4, -4.4, 1.2, 4, 1.2, "w" }, { -2, 7.9, -4.6, 1, 3, 1, "h" }, { 0.4, 12, -1.4, 1.6, 4.4, 1.6, "w" } }
local WATER = { d = rgb(28, 84, 122), m = rgb(44, 122, 158), h = rgb(92, 178, 200), w = rgb(238, 248, 250) }
local ICE = { rgb(104, 168, 218), rgb(146, 206, 240), rgb(190, 230, 250), rgb(244, 252, 255) }

local function seaLion(s: Scene)
	local at, calm = s.at, s.calm
	local rock = s.voxels(some(ROCK, s, 4), { key = { d = rgb(70, 78, 98), m = rgb(98, 108, 130), h = rgb(130, 142, 162) }, foot = true, at = CFrame.new(at(0, 0.2, 0)) })
	-- waves from side to side round the sea half of the ring
	local count = if s.low then 6 else 11
	local storm = {}
	-- on a tall phone the camera stands further back: the waves too, or they would hide the lion
	local back = s.fit(2)
	for i = 1, count do
		local a = mix(1.15, TAU - 1.15, (i - 1) / (count - 1))
		local p = s.round(a, (36 + (i % 2) * 5) * back, 0)
		local home = CFrame.lookAt(p, at(0, 0, 0))
		storm[i] = {
			home = home, angle = a, ice = false, high = 0,
			wave = s.voxels(BREAKER, { key = WATER, at = home, scale = (1.2 + (i * 5 % 3) * 0.16) * math.min(back, 1.25) }),
			spikes = if s.low then nil else s.voxels(SPIKES, { key = { w = ICE[4], h = ICE[2] }, hidden = true, at = home }),
		}
	end
	s.tick(function(_, t)
		for i, w in storm do
			if not w.ice then
				w.high = math.sin(t * 3.1 + i * 2.1) * 4.6 - 2.6
				w.wave.place(w.home * CFrame.new(math.sin(t * 1.3 + i) * 1.5, w.high, math.cos(t * 3.1 + i * 2.1) * 3))
			end
		end
	end)
	local function freeze(w: any)
		w.ice = true
		local from = w.wave.cf
		w.wave.move(0.16, w.home * CFrame.new(0, math.max(w.high, -0.5) + 1.4, 0) * A(0.05, 0, 0), "snap")
		w.wave.color(function(i)
			return ICE[(i - 1) % 4 + 1]
		end)
		if w.spikes then
			w.spikes.place(w.home * CFrame.new(0, math.max(w.high, -0.5) + 1.4, 0))
			w.spikes.scale(0.05)
			w.spikes.show(true)
			w.spikes.grow(0.3, w.wave.k, "back")
		end
		s.puff(from.Position + V(0, 10, 0), 14, { color = ICE[4], color2 = ICE[2], size = 0.9, speed = 12, reach = 6 })
	end

	-- 1  the storm, and somebody who is not afraid of it: up the rock in three jumps
	s.stand()
	s.act("brace", 0)
	s.open(0.35)
	local rain = s.weather("rain", { much = 0.9 })
	s.sound("rumble", 0.9, 0.8)
	s.sound("thunder", 0.5, 0.8)
	local top = 8 + 6.1 -- where its middle is when it stands on the top
	local hops = { V(19, -7, -9), V(8.2, 8.4, -3.4), V(-5.4, 9.8, 0.6), V(0, top, 0) }
	local nose = V(0.62, 0, -0.78)
	s.swim(function(t)
		local n = math.clamp(math.floor(t / 0.46), 0, 2)
		local k = math.clamp(t / 0.46 - n, 0, 1)
		local a, b = hops[n + 1], hops[n + 2]
		local p = a:Lerp(b, k)
		local way = if n == 1 then V(-0.35, 0, -0.93) else V(-0.6, 0, -0.8):Lerp(nose, if n == 2 then smooth(k) else 0)
		return s.pose(at(p.X, p.Y + math.sin(k * math.pi) * 4.4, p.Z), way.Unit, nil) * A((0.5 - k) * 0.5 * math.sin(k * math.pi), 0, 0), 6
	end)
	for i = 1, 3 do
		s.after(i * 0.46, function()
			s.sound("thud", 0.8 + i * 0.2, 1 - i * 0.12)
			s.shake(0.4 + i * 0.35, 0.25)
			s.puff(at(hops[i + 1].X, hops[i + 1].Y - 5.6, hops[i + 1].Z), 16, { color = rgb(238, 248, 250), size = 0.7, speed = 10, reach = 4 })
		end)
	end
	frame(s, 1.6, { aim = function(k)
		return at(1.5, mix(8, s.cf.Position.Y - s.C.Y, 0.35 + 0.4 * k), 0)
	end, way = V(-0.5, 0.1, -1), wayTo = V(-0.2, -0.05, -1), w = 27, h = 21, wTo = 24, hTo = 20, fov = 58 })
	if not s.beat(1.55) then
		return
	end

	-- 2  it breathes in... and the rain stops to listen
	local lift = 0
	s.swim(function(t)
		return s.pose(at(0, top + math.sin(t * 2) * 0.15, 0), nose, nil) * A(lift, 0, 0), 2
	end)
	rain.stop()
	s.quiet("rumble")
	s.quiet("thunder")
	s.duck(0, 1.2)
	s.sound("whoosh", 0.7, 0.35)
	s.over(0.75, function(k)
		lift = -0.2 * smooth(k)
	end)
	frame(s, 0.85, { aim = at(2.6, top + 1.6, -3.4), way = V(0.35, 0.02, -1), w = 13, h = 11, wTo = 11, hTo = 9.5, fov = 40 })
	if not s.beat(0.8) then
		return
	end

	-- 3  ROAR
	s.over(0.18, function(k)
		lift = mix(-0.2, 0.42, ease("out", k))
	end)
	s.sound("roar", 1.4, 0.8)
	s.sound("impact", 1)
	s.flash(ICE[4], 0.6, 0.3)
	s.shake(2.6, 1.1)
	s.kick(12, 0.8)
	s.tint(rgb(176, 216, 255), 0.42, 0.8)
	for i = 0, 2 do
		s.after(i * 0.17, function()
			s.wave({ at = at(0, 1.2 + i * 4, 0), color = CatchKit.tone(ICE[3]), from = 6, to = 90, seconds = 1, height = 1.2 })
		end)
	end
	for _, w in storm do
		s.after(0.3 + math.abs(w.angle - math.pi) * 0.26, function()
			freeze(w)
			s.sound("crack" .. (1 + math.floor(w.angle * 3) % 3), 0.6, 1.5)
		end)
	end
	local snow = s.weather("snow", { much = 1.4 })
	s.lights(1.3, 1.5, 1.1, 0.2)
	if calm then
		s.cam(2.4, { from = at(-9, 25, 47), to = at(9, 24, 47), look = at(0, 9, -6), fov = 62 })
		if not s.beat(2.3) then
			return
		end
	else
		frame(s, 0.7, { aim = at(1.6, top + 0.6, -2), way = V(0.4, -0.12, -1), w = 17, h = 13, wTo = 21, hTo = 16, fov = 62, ease = "out" })
		if not s.beat(0.6) then
			return
		end
		-- the whole storm stands still
		s.orbit(1.6, { at = at(0, 9, -4), radius = 47, radiusTo = 43, height = 17, heightTo = 13, a = math.pi - 0.55, b = math.pi + 0.35, fov = 64, ease = "out" })
		if not s.beat(1.45) then
			return
		end
	end

	-- 4  silence. The king on his rock
	s.over(0.5, function(k)
		lift = mix(0.42, 0, smooth(k))
	end)
	s.sound("chime", 0.6, 0.7)
	snow.much(0.8)
	frame(s, 1.3, { aim = at(0, top + 0.3, 0), way = V(0.12, 0.03, -1), wayTo = V(-0.12, 0.03, -1), w = 19, h = 14.5, wTo = 18, hTo = 13.5, fov = 42 })
	if not s.beat(1.15) then
		return
	end

	-- 5  prrrr. And with every prrr the ice cracks
	rock.stop()
	s.act("stand", 0)
	put(s, CFrame.lookAt(at(-3.2, s.top + 0.05, s.R), at(-1, s.top + 0.05, 0)))
	local purr = 0
	s.swim(function(t)
		local down = smooth(t / 0.5)
		return CFrame.lookAt(at(5.4, s.top + mix(6.2, 4.6, down) + math.sin(t * 60) * 0.07 * purr, s.R - 0.6), at(-6, s.top + mix(6.2, 5.2, down), s.R - 5)) * A(0, 0, -0.16 * down), 1
	end)
	s.sound("thud", 0.8, 0.7)
	s.puff(at(5, s.top + 0.5, s.R), 24, { color = ICE[4], size = 0.7, speed = 8, reach = 6 })
	local third = math.ceil(count / 3)
	for n = 0, 2 do
		s.after(0.42 + n * 0.42, function()
			s.sound("rumble", 0.7, 1.7)
			s.over(0.34, function(k)
				purr = math.sin(k * math.pi)
			end)
			s.sound("crack" .. n + 1, 0.9, 1.1)
			for i = n * third + 1, math.min((n + 1) * third, count) do
				storm[i].wave.burst(0.8, 9)
				if storm[i].spikes then
					storm[i].spikes.burst(0.8, 13)
				end
			end
			s.puff(at(-2, s.top + 7.5, s.R - 2), 5, { kind = "spark", color = rgb(255, 150, 170), size = 1.1, speed = 3, pull = -5, life = 1.1 })
		end)
	end
	s.after(1.35, function()
		s.tint(nil, 0, 0.4)
	end)
	s.shot(2, function(_, k: number)
		-- (from the side: behind the two of them the ice falls down)
		local aim = at(1.8, s.top + 5, s.R - 2)
		return CFrame.lookAt(clear(s, aim + V(-1, 0.22, mix(0.05, 0.3, smooth(k))).Unit * far(21, 14.5, 50)), aim), 50
	end)
	if not s.beat(1.85) then
		return
	end
	s.quiet("rumble")
	s.calmSea(1.2)
	s.beat(1.2)
end

---------------------------------------------------------------------------
-- Nine-Comet Fox Shark: in the dark one little flame lights up, then nine. They dance round you, race up to the
-- stars and are gone. Without a sound something lands behind it all, lights its nine tails, and winks.
---------------------------------------------------------------------------
local ORANGE, CREAM, BLUE = rgb(255, 122, 53), rgb(255, 236, 206), rgb(88, 204, 250)

local function foxShark(s: Scene)
	local at, calm = s.at, s.calm
	local lid = s.voxels({ { 0, 0, 0, 0.5, 1.5, 1.5, "o" } }, { key = { o = rgb(236, 104, 40) }, hidden = true })
	-- Nine flames that are nine comets that are nine tails: every shape is a fn(i, k, t), k = 0 root .. 1 tip,
	-- and the picture glides from one shape to the next
	local links = if s.low then 6 else 8
	local colors = {}
	for i = 1, links do
		local k = (i - 0.5) / links
		colors[i] = if k < 0.26 then ORANGE elseif k < 0.52 then CREAM else BLUE
	end
	local before: any, now: any, blend = nil, nil, 1
	local tails = {}
	for i = 1, 9 do
		tails[i] = s.chain({ count = 8, neon = true, colors = colors, grow = 0, width = function(k)
			return 0.45 + 0.75 * math.sin(math.pi * math.min(k * 0.8 + 0.2, 1))
		end, curve = function(k, t)
			local p = now(i, k, t)
			return if blend < 1 then before(i, k, t):Lerp(p, smooth(blend)) else p
		end })
	end
	local function become(shape: any, seconds: number)
		before, now, blend = now or shape, shape, 0
		s.over(seconds, function(k)
			blend = k
		end)
	end

	-- flames in a ring round you
	local spin, wide = 0, 5.6
	local function flames(i: number, k: number, t: number): Vector3
		local a = spin + i / 9 * TAU
		local r = wide + math.sin(t * 2 + i) * 0.4
		return at(math.sin(a) * r, s.top + 2.4 + math.sin(t * 3 + i * 1.9) * 0.6 + k * 2.6, s.R - math.cos(a) * r) + V(math.sin(t * 9 + i + k * 4) * 0.35 * k, 0, math.cos(t * 7 + i * 2 + k * 4) * 0.3 * k)
	end
	-- comets, one behind the other, up out of the ring and round in the sky
	local flying = 0
	local function comets(i: number, k: number, _: number): Vector3
		local q = flying - k * 0.3 - (i % 3) * 0.035
		local a = i / 9 * TAU + q * 4.4
		local r = mix(5, 21, smooth(q * 1.5)) * (1 - 0.95 * smooth((q - 0.72) / 0.5))
		return at(math.sin(a) * r, s.top + 3 + math.max(q, -0.05) ^ 1.3 * 42, mix(s.R, 6, smooth(q * 1.4)) - math.cos(a) * r)
	end
	-- the great fan behind the fox
	local open = 0
	local function fan(i: number, k: number, t: number): Vector3
		local cf: CFrame = s.cf or CFrame.new(at(0, 9, 0))
		local u = s.length / 7
		local a = mix(0.9, mix(-0.75, 2.05, (i - 1) / 8), open) + math.sin(t * 1.7 + i * 0.7) * 0.05
		local bend = a + (k * k * 0.5) * (if i > 5 then 1 else -0.6)
		local out = (0.9 + k * 4.6 * (0.35 + 0.65 * open)) * u
		return cf * V((i % 2 - 0.5) * 0.7 * u, math.sin(bend) * out - 0.1 * u, 0.9 * u + math.cos(bend) * out)
	end
	-- a blanket: they come from the fox and lie round and round you
	local function blanket(i: number, k: number, t: number): Vector3
		local you: Vector3 = at(0, s.top, s.R)
		local a = 1.9 + i * 0.16 + k * 4.9
		local r = 1.95 + (i % 3) * 0.22
		return you + V(math.sin(a) * r, 0.5 + (i - 1) * 0.36 + math.sin(t * 2 + i) * 0.06, -math.cos(a) * r)
	end

	-- 1  dark. One little light. Two. Nine.
	become(flames, 0)
	s.stand()
	s.lights(0.3, 0.35, 0.75, 0)
	s.open(0.6)
	s.duck(0, 1.2)
	spin = -4 / 9 * TAU - 0.35
	for i = 1, 9 do
		-- the first one right before your eyes, then its neighbours to both sides
		local n = (4 + (if i % 2 == 0 then 1 else -1) * (i // 2) - 1) % 9 + 1
		s.after(if i == 1 then 0.35 elseif i == 2 then 0.85 else 0.95 + i * 0.07, function()
			tails[n].reach(0.25, 1)
			s.sound("chime", if i < 3 then 0.8 else 0.45, 0.6 + i * 0.13)
			if i < 3 then
				s.sound("whoosh", 0.4, 2)
			end
		end)
	end
	s.after(0.35, function()
		s.act("shock", 0.5)
	end)
	s.shot(1.75, function(_, q: number)
		local k = smooth(q)
		local aim = s.head():Lerp(at(0, s.top + 3.4, s.R), k)
		return CFrame.lookAt(clear(s, aim + V(mix(-0.5, -0.3, k), mix(0, 0.35, k), -1).Unit * mix(7.5, far(17, 11, 52), k) * s.fit(1.2)), aim), 52
	end)
	if not s.beat(1.7) then
		return
	end

	-- 2  they dance, always the other way than you look
	s.act("stand", 0.3)
	s.beats("tick", 5, 0.2, 0.6, 0.9, 0.12)
	s.sound("hover", 0.5, 1.4)
	local spun = spin
	s.over(1.2, function(k)
		spin = spun + (if calm then 2 else 5.4) * k * k
		wide = mix(5.6, 4.2, smooth(k))
		if not calm then
			s.face(at(math.sin(k * 7) * 30, 0, s.R - math.cos(k * 7) * 30))
		end
	end)
	s.shot(1.25, function(_, q: number)
		local a = mix(-0.35, if calm then 0.1 else 0.9, q)
		local aim = at(0, s.top + 3.2, s.R)
		return CFrame.lookAt(clear(s, aim + V(math.sin(a), 0.4, -math.cos(a)).Unit * far(15, 10, 52)), aim), 52
	end)
	if not s.beat(1.15) then
		return
	end

	-- 3  up! Nine comets over the dark sea
	flying = 0
	become(comets, 0.35)
	s.sound("starship", 0.9, 1.5)
	s.sound("riser", 0.8, 1.5)
	s.act("shock", 0.2)
	s.over(1.25, function(k)
		flying = 1.3 * k ^ 1.15
	end)
	s.weather("stars", { much = 1, at = at(0, 36, 20), box = V(120, 40, 20) })
	s.cam(1.3, { from = at(-6, 9, -6), to = at(-4, 7, -27), look = at(0, 9, 22), lookTo = at(0, 27, 8), fov = 66, fovTo = 76 })
	if not s.beat(1.2) then
		return
	end
	for _, tail in tails do
		tail.reach(0.12, 0, "in")
	end
	s.twinkle(at(0, 55, 6), 9)
	s.sound("chime", 0.7, 1.9)
	s.quiet("starship")
	s.quiet("riser")

	-- 4  gone. Dark. Is there something behind... no
	s.duck(0, 1.2)
	s.act("stand", 0.3)
	s.cam(0.8, { from = at(5, 8, 9), to = at(3.6, 7.6, 10.5), look = at(0, 5.4, s.R), fov = 50 })
	-- (it lands without a sound: only a black shape at first)
	s.swim(function(t)
		return s.pose(at(0, 9.2 + 9 * (1 - ease("out", t / 0.55)) + math.sin(t * 1.8) * 0.25, 0), V(0.93, 0, -0.36), at(0, 9, -40)), 3
	end)
	if not s.beat(0.7) then
		return
	end

	-- 5  nine tails
	s.lights(1.35, 1.5, 1.1, 0.3)
	become(fan, 0)
	s.sound("reveal", 0.9)
	s.sound("impact", 0.7, 1.3)
	s.flash(BLUE, 0.45, 0.35)
	s.wave({ color = s.colors.cool, from = 5, to = 60 })
	for i = 1, 9 do
		tails[i].reach(0.3 + i * 0.05, 1)
		s.after(i * 0.07, function()
			s.sound("chime", 0.45, 0.7 + i * 0.12)
		end)
	end
	s.over(0.8, function(k)
		open = ease("back", k)
	end)
	s.puff(at(0, 10, 0), 60, { kind = "spark", color = BLUE, color2 = ORANGE, size = 1.4, speed = 24, reach = 9, pull = 3, life = 1.4 })
	frame(s, 1.6, { aim = at(-3.4, 11.4, 0), way = V(0.35, -0.02, -1), wayTo = V(-0.05, 0.02, -1), w = 28, h = 20, wTo = 26, hTo = 18.5, fov = 48, ease = "out" })
	if not s.beat(1.6) then
		return
	end

	-- 6  a wink
	s.swim(nil)
	local near: any = s.parts()
	frame(s, 0.75, { aim = near.eye, way = V(0.45, 0.05, -1), w = 6, h = 4, wTo = 5, hTo = 3.4, fov = 34 })
	s.after(0.28, function()
		lid.place(CFrame.new(s.parts().eye) * s.cf.Rotation)
		lid.show(true)
		s.sound("coin", 0.7, 1.5)
		s.twinkle(s.parts().eye + V(1.2, 1, -1.2), 2.4)
		s.after(if calm then 0.3 else 0.2, lid.hide)
	end)
	if not s.beat(0.7) then
		return
	end

	-- 7  and a blanket of tails
	s.act("stand", 0)
	s.float(CFrame.lookAt(at(9.4, s.top + 4.6, s.R - 1), at(-6, s.top + 4.8, s.R - 5)), 2, 0.12)
	become(blanket, if calm then 0.9 else 0.55)
	s.sound("whoosh", 0.7, 0.6)
	s.sound("levelUp", 0.5, 0.8)
	s.puff(at(0, s.top + 3, s.R), 24, { kind = "spark", color = CREAM, color2 = BLUE, size = 0.8, speed = 5, reach = 4, pull = -2, life = 1.2 })
	s.shot(1.3, function(_, k: number)
		local aim = at(4.6, s.top + 4.2, s.R - 1)
		return CFrame.lookAt(clear(s, aim + V(mix(-0.5, -0.25, smooth(k)), 0.1, -1).Unit * far(21, 12, 46)), aim), 46
	end)
	if not s.beat(1.15) then
		return
	end
	for _, tail in tails do
		tail.stop()
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

---------------------------------------------------------------------------
-- Rollercoaster Eel: click, click, click, you are pulled up a hill in a little train. At the very top it is
-- quiet, and you see that the track down there has goggles. Down, through the loop, off the tail, and SMILE!
---------------------------------------------------------------------------
local COASTER = 84 -- how long it is while you ride on it
local TRACK_Z = -52
local PINK, RAIL, TURQUOISE = rgb(255, 92, 162), rgb(255, 212, 74), rgb(56, 200, 214)
local TRAIN: { any } = {
	{ 0, 0.3, 0, 4, 0.6, 6.4, "t" }, { 1.8, 1.3, 0, 0.5, 1.8, 6.4, "t" }, { -1.8, 1.3, 0, 0.5, 1.8, 6.4, "t" }, { 0, 1.4, -3.3, 4.2, 2.2, 0.8, "t" }, { 0, 2, 3.1, 4.2, 3.2, 0.7, "t" },
	{ 0, 1.2, -4, 2.6, 1.2, 0.8, "y" }, { 2.1, 1.3, 0, 0.2, 0.5, 6.5, "w" }, { -2.1, 1.3, 0, 0.2, 0.5, 6.5, "w" }, { 0, 2.4, -3.75, 1, 0.8, 0.3, "w" },
	-- somebody small sits behind you
	{ 0, 2.2, 2, 1.4, 1.4, 1.1, "o" }, { 0.75, 2.5, 1.7, 0.2, 0.5, 0.5, "k" }, { -0.75, 2.5, 1.7, 0.2, 0.5, 0.5, "k" }, { 0, 3.2, 2.1, 0.4, 0.7, 0.8, "o" },
}
-- The ride on its back, seen from its right side: { toward its nose, up, to its right } in sevenths of its length,
-- and the way your head points there
local LOOP_AT, LOOP_R = V(0.3, 0.42, 0), 0.93
local RIDE: { { Vector3 } } = { { V(4.3, 3.15, 0.5), V(0, 1, 0) }, { V(3.7, 2.75, 0.5), V(0.4, 1, 0) }, { V(2.7, 1.5, 0.5), V(0.9, 1, 0) }, { V(1.75, 0.25, 0.5), V(0.7, 1, 0) }, { V(1.05, -0.34, 0.42), V(0.25, 1, 0) } }
for i = 0, 10 do
	local a = i / 10 * TAU
	table.insert(RIDE, { LOOP_AT + V(-math.sin(a) * LOOP_R, -math.cos(a) * LOOP_R, mix(0.3, -0.56, smooth(i / 2.2))), V(math.sin(a), math.cos(a), 0) })
end
for _, p in { { V(-0.55, -0.25, -0.56), V(0.2, 1, 0) }, { V(-1.25, 0.22, -0.5), V(0, 1, 0) }, { V(-2, -0.4, -0.25), V(-0.5, 1, 0) }, { V(-2.9, -1, -0.1), V(-0.2, 1, 0) }, { V(-4, -1.1, 0), V(0.15, 1, 0) }, { V(-5.6, -0.4, 0), V(0.3, 1, 0) } } do
	table.insert(RIDE, p)
end

local function rollercoasterEel(s: Scene)
	local at, calm = s.at, s.calm
	local train = s.voxels(some(TRAIN, s, 9), { key = { t = TURQUOISE, y = RAIL, o = rgb(255, 160, 70) }, cell = 0.9, hidden = true })
	local u = COASTER / 7
	local body = CFrame.lookAt(at(0, 26, TRACK_Z), at(10, 26, TRACK_Z)) -- its nose to the left of the picture
	local ways, ups = {}, {}
	for i, p in RIDE do
		ways[i] = body * (V(p[1].Z, p[1].Y, -p[1].X) * u)
		ups[i] = body:VectorToWorldSpace(V(p[2].Z, p[2].Y, -p[2].X))
	end
	-- the hill it pulls you up
	local peak: Vector3 = ways[1]
	local foot = V(peak.X + 50, s.C.Y + 5, peak.Z)
	local long = (peak - foot).Magnitude
	local slope = CFrame.lookAt(foot, peak)
	local hill: { any } = {
		{ rel = CFrame.new(1.4, -0.3, -long / 2), size = V(0.5, 0.5, long), color = RAIL },
		{ rel = CFrame.new(-1.4, -0.3, -long / 2), size = V(0.5, 0.5, long), color = RAIL },
		{ rel = CFrame.new(0, -1.7, -long / 2), size = V(2.2, 1.6, long), color = PINK },
	}
	local ties = if s.low then 18 else 34
	for i = 1, ties do
		table.insert(hill, { rel = CFrame.new(0, -0.55, -(i - 0.5) / ties * long), size = V(4, 0.4, 0.7), color = if i % 2 == 0 then rgb(255, 240, 196) else RAIL })
	end
	for i = 1, if s.low then 1 else 3 do -- striped posts
		local p = foot:Lerp(peak, i / 3 - 0.06)
		for n = 0, 5 do
			local high = (p.Y - 3 - s.C.Y) / 6
			table.insert(hill, { rel = slope:ToObjectSpace(CFrame.new(p.X, s.C.Y + high * (n + 0.5), p.Z)), size = V(1.8, high, 1.8), color = if n % 2 == 0 then rgb(72, 120, 226) else rgb(240, 242, 250) })
		end
	end
	local track = s.rig(hill, { at = slope })

	-- the train is where the ride is; you stand in it
	local ride: any = { cf = slope }
	local function go(cf: CFrame)
		if s.home then
			return -- (you are back on your spot)
		end
		ride.cf = cf
		train.place(cf * CFrame.new(0, 0.2, 0))
		put(s, cf * CFrame.new(0, 0.8, -0.6))
	end
	local function climb(k: number)
		local p = foot:Lerp(peak, k)
		go(CFrame.lookAt(p, p + (peak - foot)))
	end

	-- 1  click, click, click
	climb(0.42)
	train.show(true)
	s.act("stand", 0)
	s.open(0.35)
	s.resize(COASTER)
	s.place(body, 0, 0)
	local clicks = if calm then 7 else 10
	s.over(2, function(k)
		-- (it goes up in little jerks)
		local step = k * clicks
		climb(mix(0.42, 0.985, (math.floor(step) + smooth((step % 1) * 1.7)) / clicks))
	end)
	s.beats("click", clicks, 2 / clicks, 0.9, 0.75, 0.05)
	s.beats("tick", clicks, 2 / clicks, 0.6, 0.6, 0.04)
	s.shot(2.05, function(_, q: number)
		local k = smooth(q)
		local cf: CFrame = ride.cf
		local aim = cf * V(0, 3, -1)
		-- beside you, looking a bit down: the sea gets smaller and smaller
		local pos = aim + (V(mix(-0.75, -0.95, k), mix(0.1, 0.5, k), mix(-1, -0.75, k)).Unit * far(15, 10, 58))
		return CFrame.lookAt(pos, aim), 58
	end)
	if not s.beat(2) then
		return
	end

	-- 2  the top. Wind. And the track down there looks back at you
	s.duck(0, 1)
	s.sound("hover", 0.5, 0.5)
	local tip0 = ride.cf
	local tip1 = CFrame.lookAt(peak, peak + body.LookVector * -10 + V(0, -3, 0))
	s.over(0.85, function(k)
		go(tip0:Lerp(tip1, smooth(k)))
	end)
	s.shot(1, function(_, q: number)
		local k = smooth(q)
		local cf: CFrame = ride.cf
		local pos = peak + V(mix(13, 11, k) * s.fit(1.3), mix(9, 10.5, k), mix(-6, -3.5, k))
		return CFrame.lookAt(pos, (cf * V(0, 2, -2)):Lerp(body * V(0, -4, -10), 0.35 + 0.15 * k)), 66
	end)
	s.after(0.45, function()
		s.sound("bubble", 0.8, 0.6)
		s.act("hold", 0.3)
	end)
	if not s.beat(0.95) then
		return
	end

	-- 3  aaaaaah!
	local length = if calm then 2.6 else 2.05
	s.sound("roar", 0.8, 1.6)
	s.sound("whoosh", 1.2, 0.6)
	s.sound("starship", 0.6, 1.7)
	s.kick(14, 0.8)
	s.over(length, function(k, t)
		local e = mix(k, k ^ 1.7, 0.75)
		local pos, dir = along(ways, e)
		local up = along(ups, e)
		if t < 0.15 then
			dir = tip1.LookVector:Lerp(dir, t / 0.15).Unit
		end
		go(CFrame.lookAt(pos, pos + dir, up))
	end)
	s.after(length * 0.55, function()
		s.sound("whoosh", 1.2, 0.9)
	end)
	s.lights(1.2, 1.2, 1, 0.2)
	if calm then
		s.cam(2.7, { from = at(-8, 26, TRACK_Z - 74), to = at(4, 25, TRACK_Z - 72), look = at(0, 24, TRACK_Z), fov = 58 })
		if not s.beat(2.6) then
			return
		end
	else
		local eye: CFrame? = nil
		s.shot(1, function()
			local cf: CFrame = ride.cf
			local want = CFrame.lookAt(cf * V(-6, 6, 9), cf * V(0, 2.4, -6), cf.UpVector)
			eye = if eye then eye:Lerp(want, 0.3) else want
			return eye, 84
		end)
		s.shake(0.6, 1.4)
		if not s.beat(0.46) then
			return
		end
		-- through the loop and off the tail
		frame(s, 2.35, { aim = function(k)
			return at(mix(5, -14, k), 24, TRACK_Z)
		end, way = V(-0.1, -0.02, -1), wayTo = V(-0.4, 0.02, -1), w = 78, h = 50, wTo = 92, hTo = 54, fov = 56 })
		if not s.beat(1.59) then
			return
		end
	end
	s.splash(V(ride.cf.Position.X, s.C.Y + 0.6, ride.cf.Position.Z), 9)
	s.sound("splash", 1.1, 0.9)
	s.sound("fanfare", 0.6, 1.2)
	if not s.beat(if calm then 0.35 else 0.75) then
		return
	end

	-- 4  smile! Everybody makes a silly face
	track.stop()
	local fov = 44
	local stop = at(-3.4, 9.5, -6)
	s.resize(27)
	s.swim(function(t)
		return CFrame.lookAt(at(9, 17 + math.sin(t * 5) * 0.3, 13), at(-5, 16.6, -9)) * A(0, 0, 0.08), 5
	end)
	s.act("hold", 0)
	local cart = CFrame.lookAt(stop, stop + V(-0.35, 0.05, -1))
	s.over(2, function(_, t)
		go(cart * CFrame.new(0, math.sin(t * 7) * 0.25, 0) * A(0.12, 0, math.sin(t * 6) * 0.05))
	end)
	local aim = at(1.4, 15.2, 0)
	local d = far(25, 17, fov)
	local lens = CFrame.lookAt(aim + V(-0.08, 0.05, -1).Unit * d, aim)
	s.shot(0.5, function(_, k: number)
		return lens * CFrame.new(0, 0, 1.5 * (1 - k)), fov
	end)
	s.words("SMILE!", 0.5, { style = "slam", color = RAIL })
	if not s.beat(if calm then 0.6 else 0.45) then
		return
	end
	-- click: the picture stops, and it has a frame
	s.slow(0)
	s.flash(rgb(255, 255, 255), 0.85, 0.35)
	s.sound("click", 1.4, 1.3)
	s.sound("crack1", 0.4, 2)
	local view = workspace.CurrentCamera.ViewportSize
	local tall = 2 * 6 * math.tan(math.rad(fov / 2))
	local broad = tall * view.X / math.max(view.Y, 1)
	local rim = math.min(tall, broad) * 0.09
	local bars = {
		{ V(0, tall * 0.4, 0), V(broad * 1.2, rim, 0.1), PINK }, { V(0, -tall * 0.4, 0), V(broad * 1.2, rim, 0.1), PINK },
		{ V(broad / 2 - rim * 0.4, 0, 0), V(rim, tall * 1.2, 0.1), PINK }, { V(-broad / 2 + rim * 0.4, 0, 0), V(rim, tall * 1.2, 0.1), PINK },
	}
	for i = -4, 4 do -- lamps on the frame
		if not s.low or i % 2 == 0 then
			for _, y in { 0.4, -0.4 } do
				table.insert(bars, { V(broad * i * 0.115, tall * y, 0.06), V(rim * 0.42, rim * 0.42, 0.06), if i % 2 == 0 then RAIL else TURQUOISE })
			end
		end
	end
	local rims = {}
	for _, b in bars do
		local p = s.take(b[2], b[3])
		if p then
			table.insert(rims, p)
			p.CFrame = lens * CFrame.new(b[1] - V(0, 0, 6))
		end
	end
	s.shot(1.3, function()
		return lens, fov
	end)
	if not s.beat(1.2) then
		return
	end
	for _, p in rims do
		s.give(p)
	end
	train.stop()
	s.calmSea(1.2, "AGAIN! AGAIN!")
	s.beat(1.2)
end

---------------------------------------------------------------------------
-- Surf Stallion: the sea draws back and holds its breath. Out of the next wave gallop horses of foam and leap
-- right over your head. One is left. It bows, and takes you for a ride.
---------------------------------------------------------------------------
local HORSE: { any } = { -- runs toward -Z
	{ 0, 0, 0, 2.2, 2.3, 5, "w" }, { 0, 2, -2.7, 1.4, 3.2, 1.7, "w" }, { 0, 3.4, -4, 1.3, 1.4, 2.8, "w" }, { 0, 2.9, -1.6, 0.8, 3.2, 1, "c" },
	{ 0, -1.4, -3, 1.7, 1, 2.8, "p" }, { 0, -1.5, 2.6, 1.7, 1, 2.6, "p" }, { 0, 0.9, 3.4, 0.8, 1.1, 2.4, "c" },
}
local SURF = { w = rgb(246, 252, 255), c = rgb(150, 232, 228), p = rgb(198, 232, 246), d = rgb(38, 118, 196), m = rgb(62, 158, 224) }

local function surfStallion(s: Scene)
	local at, calm = s.at, s.calm
	local count = if s.low then 5 else 8
	local horses = {}
	for i = 1, count do
		horses[i] = s.voxels(some(HORSE, s, 6), { cell = 1.1, key = SURF, hidden = true, at = CFrame.new(at(0, 3, -60)) })
	end
	-- the wave: columns with a white top; its front looks to the beach
	local wall: { any } = {}
	local columns = if s.low then 7 else 13
	for i = 1, columns do
		local w = 78 / columns
		local x = (i - 0.5 - columns / 2) * w
		local high = 15 - math.abs(x) * 0.13 + (i * 7 % 3) * 1.1
		table.insert(wall, { rel = CFrame.new(x, high / 2 - 1, (i % 2) * 0.8), size = V(w * 1.02, high, 5), color = if i % 2 == 0 then SURF.d else SURF.m })
		table.insert(wall, { rel = CFrame.new(x, high - 0.4, 1.8 + (i % 2) * 0.8), size = V(w * 1.05, 2, 6), color = SURF.w })
	end
	-- lines of foam that the sea leaves behind when it goes
	local foam = {}
	for i = 1, if s.low then 6 else 14 do
		table.insert(foam, { rel = CFrame.new(((i * 5) % 14 - 6.5) * 3.4, 0, (i % 4) * 3.2), size = V(4 + i % 3 * 2, 0.5, 1.2), color = SURF.w })
	end
	local wave = s.rig(wall, { at = CFrame.new(at(0, -16, -95)), hidden = true })
	local lines = s.rig(foam, { at = CFrame.new(at(0, 0.75, 4)) })

	-- 1  the water runs away from you...
	s.stand()
	s.open(0.4)
	s.sound("whoosh", 0.8, 0.4)
	s.sound("bubble", 0.5, 0.6)
	s.over(1.15, function(k)
		lines.place(CFrame.new(at(0, 0.75, mix(6, -60, k * k))))
	end)
	s.duck(0, 1.3)
	s.cam(1.2, { from = at(-4.5, 7.4, 34), to = at(-4, 6.6, 33), look = at(0, 4, 0), lookTo = at(0, 7, -30), fov = 60 })
	if not s.beat(1.1) then
		return
	end

	-- 2  ...and comes back, with hooves
	lines.stop()
	wave.show(true)
	s.sound("rumble", 1, 1.1)
	s.act("shock", 0.4)
	s.shake(0.7, 1.4)
	s.over(1.25, function(k)
		wave.place(CFrame.new(at(0, mix(-16, 0, smooth(k * 1.8)), mix(-95, -40, k))))
	end)
	-- each horse: out of the crest, over the ring and over you. run = 0 in the wave .. 1 behind you
	local runs = table.create(count, -1)
	local function horseAt(i: number, k: number): (Vector3, Vector3)
		local x = ((i * 3) % count - (count - 1) / 2) * (24 / count)
		local far0, near = 12 + (i % 3) * 2, 12 + (i % 3) * 3.5
		return along({ at(x * 2.3, far0, -40), at(x * 1.5, near + 4, -12), at(x, near + 2, 18), at(x * 0.8, 6, 52) }, k)
	end
	s.tick(function(_, t)
		for i, horse in horses do
			local k = runs[i]
			if k >= 0 and k <= 1 then
				local pos, dir = horseAt(i, k)
				horse.place(CFrame.lookAt(pos, pos + dir) * A(math.sin(t * 13 + i * 2) * 0.2, 0, 0))
			end
		end
	end)
	s.beats("thud", 9, 0.13, 0.6, 1.3, 0.03)
	s.cam(1.3, { from = at(3, 7, 33), to = at(2, 6, 32.5), look = at(0, 7, -30), lookTo = at(0, 11, -30), fov = 60, fovTo = 66, sway = 1 })
	for i, horse in horses do
		s.after(0.75 + i * 0.07, function()
			horse.scale(0.3)
			horse.show(true)
			horse.grow(0.3, 1, "back")
			local p = horseAt(i, 0)
			s.puff(p, 12, { color = SURF.w, color2 = SURF.c, size = 1.2, speed = 14, reach = 4 })
			s.over(if calm then 2.4 else 1.5, function(k)
				runs[i] = k * 1.02
				if k >= 1 then
					horse.hide()
				end
			end)
			s.sound("splash", 0.5, 1 + i * 0.05)
		end)
	end
	if not s.beat(1.25) then
		return
	end

	-- 3  right over your head
	wave.burst(1, 8)
	s.sound("splash", 1.2, 0.7)
	s.sound("impact", 0.8, 1.1)
	s.wave({ at = at(0, 0.8, -30), color = s.colors.hot, from = 10, to = 80, height = 1 })
	s.act("brace", 0.2)
	s.lights(1.3, 1.5, 1.1, 0.2)
	if not calm then
		s.slow(0.6, 0.15)
	end
	s.shot(1.65, function(_, q: number)
		local k = smooth(q)
		return CFrame.lookAt(at(mix(6.5, 4.5, k), 3.4, mix(31, 33.5, k)), at(0, mix(12, 14, k), mix(0, 9, k))) * A(0, 0, mix(-0.05, 0.05, k)), 80
	end)
	s.beats("thud", 6, 0.22, 0.7, 1, 0.04)
	if not s.beat(1.6) then
		return
	end

	-- 4  spray falls. One of them did not run on
	s.slow(1, 0.1)
	for i, horse in horses do
		runs[i] = -1
		horse.stop()
	end
	wave.stop()
	s.quiet("rumble")
	s.sound("chime", 0.6, 0.8)
	s.weather("motes", { much = 1, color = SURF.w, color2 = SURF.c })
	s.stand()
	s.act("stand", 0)
	local bow = 0
	s.swim(function(t)
		local e = ease("out", t / 0.6)
		return CFrame.lookAt(at(0, mix(4, 8.2, e) - bow * 1.4, mix(2, 13.2, e)), at(0, 8.2, 40)) * A(-0.42 * bow, 0, 0), 2
	end)
	s.after(0.62, function()
		s.sound("whoosh", 0.4, 0.5)
		s.over(0.5, function(k)
			bow = smooth(k)
		end)
	end)
	frame(s, 1.45, { aim = at(0, 7.4, 15.5), way = V(-1, 0.12, -0.55), wayTo = V(-1, 0.1, -0.3), w = 24, h = 15.5, wTo = 21, hTo = 13.5, fov = 46 })
	if not s.beat(1.35) then
		return
	end

	-- 5  hold on!
	local u = s.length / 7
	s.sound("splash", 1, 1)
	s.sound("levelUp", 0.8)
	s.sound("fanfare", 0.7, 1.1)
	s.ribbon(true, SURF.w, SURF.c)
	s.act("reel", 0)
	s.tick(function()
		if s.path and s.cf and not s.home then
			put(s, s.cf * CFrame.new(0, -1.62 * u, 0.3 * u))
		end
	end)
	local from, to = if calm then -0.5 else -0.95, if calm then 0.35 else 0.75
	local time = if calm then 2.4 else 1.2
	s.swim(function(t)
		local a = math.pi + mix(from, to, t / time)
		local p, q = s.round(a, 33, 0), s.round(a + 0.05, 33, 0)
		local y = 7.4 + math.sin(t * 7) * 0.8
		return CFrame.lookAt(V(p.X, s.C.Y + y, p.Z), V(q.X, s.C.Y + y + math.cos(t * 7) * 0.35, q.Z)), 7
	end)
	local wet = 0
	s.tick(function(_, t)
		if s.path and t > wet and not s.home then
			wet = t + 0.09
			local p: Vector3 = s.cf.Position
			s.puff(V(p.X, s.C.Y + 1, p.Z), 7, { color = SURF.w, color2 = SURF.c, size = 0.9, speed = 13, reach = 3 })
		end
	end)
	frame(s, time, { aim = onFish(s), way = V(-0.3, 0.05, -1), wayTo = V(0.25, 0.02, -1), w = 23, h = 15.5, fov = 52 })
	if not s.beat(time) then
		return
	end
	if not calm then
		-- one great leap over the whole ring
		local lens = at(0, 9, -44)
		s.sound("splash", 1.1, 0.8)
		s.splash(at(-20, 0.6, -12), 7)
		s.swim(function(t)
			local pos, dir = bezier({ at(-22, 2, -12), at(-4, 27, -2), at(18, 9, 6) }, math.clamp(t / 1.05, 0, 1))
			return s.pose(pos, dir, lens, 0.06), 6
		end)
		s.after(0.32, function()
			s.slow(0.3, 0.12)
			s.sound("reveal", 0.8)
			s.puff(s.cf.Position, 60, { color = SURF.w, color2 = SURF.c, size = 0.9, speed = 18, reach = 8, life = 1.3, pull = 14 })
		end)
		frame(s, 1.4, { aim = onFish(s), way = V(-0.2, -0.18, -1), wayTo = V(0.1, -0.1, -1), w = 22, h = 16, wTo = 21, hTo = 15, fov = 48 })
		if not s.beat(1.35) then
			return
		end
	end
	s.ribbon(false)
	s.calmSea(1.2)
	s.beat(1.2)
end

return {
	["Planet Juggler"] = {
		words = "YOU CAUGHT A WHOLE WORLD...", sky = "night", length = 17, film = planetJuggler, calm = planetJuggler,
		colors = { main = rgb(96, 124, 236), hot = rgb(255, 206, 92), cool = rgb(242, 108, 167) },
	},
	["Shortcut Eel"] = {
		words = "WHO NEEDS DOORS?...", sky = "day", length = 18, film = shortcutEel, calm = shortcutEel,
		colors = { main = rgb(92, 232, 138), hot = rgb(250, 96, 200), cool = rgb(136, 84, 216) },
	},
	["Sabertooth Sea Lion"] = {
		words = "THE KING IS PURRING...", sky = "golden", length = 15, film = seaLion, calm = seaLion,
		colors = { main = rgb(224, 169, 78), hot = rgb(160, 216, 246), cool = rgb(95, 180, 235) },
	},
	["Nine-Comet Fox Shark"] = {
		words = "IT TUCKED YOU IN...", sky = "night", length = 16, film = foxShark, calm = foxShark,
		colors = { main = ORANGE, hot = rgb(255, 214, 160), cool = BLUE },
	},
	["Rollercoaster Eel"] = {
		words = "AGAIN! AGAIN!", sky = "day", length = 27, film = rollercoasterEel, calm = rollercoasterEel,
		colors = { main = PINK, hot = RAIL, cool = TURQUOISE },
	},
	["Surf Stallion"] = {
		words = "HOLD ON TO THE WAVE...", sky = "sunrise", length = 17, film = surfStallion, calm = surfStallion,
		colors = { main = rgb(62, 158, 224), hot = rgb(214, 246, 250), cool = rgb(127, 226, 220) },
	},
}
