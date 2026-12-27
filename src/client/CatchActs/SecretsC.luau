-- Films for six Secret fish, made with client/CatchKit (client/RareCatch plays them):
--   The Sleepwalker     the lamps go out, something walks over the water and stops right behind you
--   Endless Serpent     you pull and pull, but its body never ends, until it bites its own tail
--   Ancient One         stone pillars rise, it blinks once, and a thousand years are gone
--   Egg-Keeper Dragon   a tower of glowing eggs, and she lets you hold one while they hatch
--   Cosmic Overlord     things fall up, the planets line up, and then it lets go
--   First Star          the darkest night, one spark, and there is light
-- Each has a `film` and a slower `calm` one. Places: s.at(x = left, y = up, z = toward the beach).
local CatchKit = require(script.Parent.Parent.CatchKit)

type Scene = CatchKit.Scene

local V = Vector3.new
local rgb = Color3.fromRGB
local mix, smooth, ease, tone = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.tone
local NEON = Enum.Material.Neon
local SMOOTH = Enum.Material.SmoothPlastic
local TAU = math.pi * 2

---------------------------------------------------------------------------
-- Shared little things
---------------------------------------------------------------------------
-- the film starts with you standing there; what is queued before this is built behind the cover
local function begin(s: Scene, seconds: number?)
	s.hideFish()
	s.stand()
	s.act("stand", 0)
	s.open(seconds)
end

-- you, held `lift` studs over your spot and turned a bit (calmSea and the end of a film put you back)
local function floatYou(s: Scene, lift: number, turn: number, lean: number)
	s.show.actor.place(s.show.spot * CFrame.new(0, lift, 0) * CFrame.Angles(turn, 0, lean))
end

-- one more thing to put right when the film ends, however it ends
local function undo(s: Scene, fn: () -> ())
	table.insert(s.loose, { release = fn, destroy = fn })
end

---------------------------------------------------------------------------
-- The Sleepwalker
---------------------------------------------------------------------------
local LAMP = rgb(255, 196, 110)

-- the six lanterns of the ring, each with its ten marks: { set(n, on), out(n), all(on) }, n = 1 is the
-- farthest from you, 6 the nearest
local function ringLamps(s: Scene): any
	local ring = s.show.ring
	local list: { any } = {}
	for _, p in ring.model:GetChildren() do
		if p.Name == "Lantern" and p:IsA("BasePart") then
			local at = s.C:PointToObjectSpace(p.Position)
			local a = math.acos(math.clamp(at.Z / math.max((at * V(1, 0, 1)).Magnitude, 0.1), -1, 1))
			local turn = (if at.X > 0 then TAU - a else a) / TAU
			table.insert(list, { p = p, color = p.Color, material = p.Material, far = at.Z + at.X * 0.01, first = math.floor(turn * 6) * 10 })
		end
	end
	table.sort(list, function(a, b)
		return a.far < b.far
	end)
	for _, l in list do
		l.halo = s.rig({ { rel = CFrame.new(), size = V(2.4, 2.4, 2.4), color = tone(LAMP), material = NEON } }, { at = CFrame.new(l.p.Position), alpha = 0.6 })
	end
	local lamps = {}
	local function shine(l: any, on: boolean)
		l.p.Color = if on then l.color else rgb(44, 40, 58)
		l.p.Material = if on then l.material else SMOOTH
	end
	function lamps.set(n: number, on: boolean)
		local l = list[n]
		if not l then
			return
		end
		shine(l, on)
		l.halo.show(on)
		for i = l.first + 1, l.first + 10 do
			if on then
				s.mark(i, LAMP)
			else
				ring.marks[(i - 1) % 60 + 1].Transparency = 1
			end
		end
	end
	function lamps.out(n: number)
		lamps.set(n, false)
		if list[n] then
			s.puff(list[n].p.Position, 12, { kind = "smoke", color = rgb(150, 146, 170), size = 2.2, speed = 3, life = 1.3, pull = -4 })
		end
		s.sound("thud", 0.55, 1.5 - n * 0.09)
	end
	function lamps.all(on: boolean)
		for n = 1, #list do
			lamps.set(n, on)
		end
	end
	undo(s, function()
		for _, l in list do
			shine(l, true)
		end
	end)
	lamps.all(true)
	return lamps
end

-- its sign: footprints of light, one after the other, from the open sea to your feet
local PRINT = { "c.c.c", "mmmmm", ".mmm.", ".mm.." }
local function footprints(g: any, c: any)
	local n = if g.low then 7 else 11
	for i = 0, n - 1 do
		local k = i / (n - 1)
		g.span(i / n, i / n + 0.012)
		local side = if i % 2 == 0 then -1.9 else 1.9
		g.pixels(PRINT, 0.8, { c = c.hot, m = c.main }, math.sin(k * 5.2) * 6 * (1 - k) + side, mix(-16.5, 16, k))
	end
	return {}
end

-- how many steps a walker has done after t seconds, and how high it bobs (it stops after `most`)
local function stride(t: number, gap: number, most: number): (number, number)
	local q = t / gap
	if q >= most then
		return most, 0
	end
	local n = math.floor(q)
	local f = math.min((q - n) * 1.6, 1)
	return n + smooth(f), math.sin(f * math.pi)
end

-- three big sleepy letters that float up from a point
local function snore(s: Scene, zs: { any }, from: Vector3)
	for i, z in zs do
		z.show(true)
		s.over(2.6, function(k, t)
			local q = math.clamp((t - (i - 1) * 0.32) / 1.6, 0, 1)
			z.scale(0.2 + q * (0.5 + i * 0.16))
			z.place(CFrame.new(from + V(2 + q * (3 + i * 1.6) + math.sin(t * 3 + i), q * (3 + i * 2.2), 0)) * CFrame.Angles(0, 0, math.sin(t * 2 + i) * 0.25))
			if k > 0.75 then
				z.fade((k - 0.75) / 0.25)
			end
		end, z.stop)
	end
end

local function sleepProps(s: Scene): (any, { any })
	local lamps = ringLamps(s)
	local zs = {}
	for i = 1, if s.low then 2 else 3 do
		zs[i] = s.voxels({ "pppp", "..pp", ".pp.", "pppp" }, { cell = 0.7, neon = "p", hidden = true })
	end
	s.signAt(s.plane, 1, false) -- (the prints lie on the bare sea)
	return lamps, zs
end

-- it walks in behind you from the right and stops; bow.k = how far it leans over you, 0..1
local BEHIND = 38
local function walkBehind(s: Scene, gap: number, bow: any)
	local lens = s.at(0, 6, 10)
	local high = 2 + s.length * 0.5
	local last = -1
	s.swim(function(t)
		local n, up = stride(t, gap, 4)
		if math.floor(n) > last then
			last = math.floor(n)
			s.sound("thud", 0.75, 0.62)
			s.sound("bubble", 0.35, 0.6)
		end
		local b = smooth(bow.k)
		local pos = s.at(mix(-31, -4.5, n / 4), mix(high + up * 1.1, high + 2, b) + math.sin(t * 1.4) * 0.25, mix(BEHIND, 33.5, b))
		return s.pose(pos, V(0.25 * (1 - n / 4), 0, 0), lens) * CFrame.Angles(-0.16 * b, 0, (if math.floor(n) % 2 == 0 then 0.07 else -0.07) * up), 2, 0
	end)
end

local function sleepwalker(s: Scene)
	local at = s.at
	local lamps, zs = sleepProps(s)
	local others = s.copies(3, { color = rgb(190, 176, 240), alpha = 0.4, parts = 18 })

	-- the lamps go out, the far ones first
	begin(s)
	s.duck(0.02, 14)
	s.sky("night", 1)
	s.cam(2.3, { from = at(-15, 15, -40), to = at(-7, 9, -29), look = at(0, 3.5, 8), fov = 58 })
	for n = 1, 4 do
		s.after(0.35 + n * 0.42, function()
			lamps.out(n)
		end)
	end
	if not s.beat(2.3) then
		return
	end

	-- steps on the water, and nobody makes them
	s.draw(2.1)
	s.cam(2.15, { from = at(7, 15, 36), to = at(5.5, 12, 33), look = at(1.5, 1, 3), fov = 62, sway = 0.6 })
	local many = if s.low then 7 else 11
	for i = 0, many - 1 do
		s.after(i / many * 0.92 * 2.1, function()
			s.sound("thud", 0.3 + i * 0.05, 1.7 - i * 0.05)
			s.sound("bubble", 0.25, 1.3)
			s.show.actor.strain = 0.1 + i * 0.04
		end)
	end
	if not s.beat(2.15) then
		return
	end

	-- the last two lamps; then it is behind you
	local bow = { k = 0 }
	s.lights(0.1, 1.5, 0.75, 0)
	lamps.out(5)
	s.after(0.3, function()
		lamps.out(6)
	end)
	s.beats("heartbeat", 4, 0.5, 0.8, 0.95, 0.05)
	walkBehind(s, 0.42, bow)
	s.cam(2, { from = at(1, 6.2, 8), to = at(0.4, 5.9, 9.5), look = at(-1.5, 9.6, 28), fov = 58, sway = 0.5 })
	if not s.beat(2) then
		return
	end

	-- it bends down over you, and moonlight falls on its face
	s.over(0.9, function(k)
		bow.k = k
	end)
	s.lights(1.25, 1.3, 1, 0.7)
	s.sound("chime", 0.7, 0.5)
	s.sound("whoosh", 0.4, 0.4)
	s.after(0.25, function()
		s.act("shock", 0.5)
		snore(s, zs, at(-4, 18, 27))
	end)
	s.words("DON'T LOOK BACK...", 1.5, { style = "type", y = 540 })
	s.cam(1.6, { from = at(0.4, 5.9, 9.5), to = at(1, 4.4, 5.5), look = at(-1.5, 9.6, 28), lookTo = at(-2.6, 12, 32), fov = 58, fovTo = 62 })
	if not s.beat(1.6) then
		return
	end
	s.swim(nil)
	s.sound("heartbeat", 1.4, 0.8)
	s.eyeShot(0.7)
	if not s.beat(0.7) then
		return
	end

	-- and there is not only one of them
	s.wipe(0.5)
	s.resize(9.5)
	s.lights(1.1, 1.2, 1, 0.2)
	s.act("stand", 0.3)
	s.weather("motes", { much = 1.4, size = 1.6 })
	s.marks(1.7, { quiet = true, colors = { s.colors.hot, s.colors.main, s.colors.cool } })
	s.sound("reveal", 0.5, 0.6)
	s.beats("thud", 4, 0.42, 0.7, 0.6, 0.06)
	local lens = at(0, 12, -36)
	s.swim(function(t)
		local n, up = stride(t, 0.42, 4)
		local mine = CFrame.identity
		for i = 0, 3 do
			local a = 0.55 + n * 0.3 + i * math.pi / 2
			local pos = s.round(a, 13, 5.6 + up * 0.9)
			local cf = s.pose(pos, (s.round(a + 0.05, 13, 5.6) - s.round(a, 13, 5.6)).Unit, lens)
			if i == 0 then
				mine = cf
			elseif not s.low then
				others.place(i, cf)
			elseif i == 2 then -- (there is only one of them on a slow phone: across from it)
				others.place(1, cf)
			end
		end
		return mine, 2, 0
	end)
	s.orbit(2, { at = at(0, 5, 2), radius = 33, height = 17, heightTo = 10, a = -0.55, b = 0.2, fov = 56 })
	if not s.beat(2) then
		return
	end

	-- the alarm clock rings: gone, every lamp is on again
	s.flash(LAMP, 0.5, 0.3)
	s.sound("alarm", 0.7)
	s.after(0.4, function()
		s.quiet("alarm")
		s.sound("click", 1)
	end)
	for i = 0, 3 do
		s.puff(s.round(0.55 + 1.2 + i * math.pi / 2, 13, 5), 20, { kind = "smoke", color = s.paint.pale, size = 3.4, speed = 7, pull = -3 })
	end
	s.hideFish()
	others.stop()
	lamps.all(true)
	s.show.actor.strain = 0
	s.act("shock", 0.12)
	s.cam(0.7, { from = at(-4, 7, 9), to = at(-3, 6.4, 11), look = "you", fov = 54 })
	if not s.beat(0.7) then
		return
	end
	s.calmSea(1.5, "SHHH... LET IT SLEEP")
	s.beat(1.5)
end

local function sleepwalkerCalm(s: Scene)
	local at = s.at
	local lamps, zs = sleepProps(s)
	begin(s, 0.6)
	s.sky("night", 2)
	s.cam(2.8, { from = at(-12, 13, -38), to = at(-8, 10, -33), look = at(0, 3.5, 8), fov = 58 })
	for n = 1, 4 do
		s.after(n * 0.55, function()
			lamps.out(n)
		end)
	end
	if not s.beat(2.8) then
		return
	end
	s.draw(2.4)
	s.beats("bubble", 6, 0.4, 0.35, 1.2)
	s.cam(2.6, { from = at(7, 14.5, 36), to = at(6, 13, 34.5), look = at(1.5, 1, 3), fov = 62 })
	if not s.beat(2.6) then
		return
	end
	local bow = { k = 0 }
	s.lights(0.4, 1.3, 0.8, 0)
	lamps.out(5)
	lamps.out(6)
	walkBehind(s, 0.5, bow)
	s.cam(4.4, { from = at(0.8, 6.2, 6.5), to = at(1, 5, 5.5), look = at(-1.5, 9.6, 28), lookTo = at(-2.6, 11.6, 32), fov = 60 })
	s.after(2.1, function()
		s.lights(1.2, 1.2, 1, 1)
		s.over(1.2, function(k)
			bow.k = k
		end)
		s.sound("chime", 0.6, 0.5)
		snore(s, zs, at(-4, 18, 27))
		s.words("DON'T LOOK BACK...", 2, { y = 540 })
	end)
	if not s.beat(4.4) then
		return
	end
	s.black(1, 0.5)
	if not s.beat(0.55) then
		return
	end
	s.hideFish()
	lamps.all(true)
	s.calmSea(1.7, "SHHH... LET IT SLEEP")
	s.beat(1.7)
end

---------------------------------------------------------------------------
-- Endless Serpent
---------------------------------------------------------------------------
local PEARLY, LILAC, GOLD, VIOLET = rgb(248, 244, 255), rgb(222, 210, 248), rgb(250, 204, 92), rgb(158, 128, 246)

-- A body without an end: links that run along a path for ever. The links only move a few places on and
-- then start again; as the colours repeat, nobody sees it.
-- body.path = fn(q) -> place, direction of its back; body.speed = how fast it runs (1 = the whole path a second)
local function endlessBody(s: Scene): any
	local body: any = { path = nil, speed = 0, at = 0, chains = {} }
	local function add(count: number, width: number, lift: number, colors: { Color3 })
		local chain: any
		chain = s.chain({
			count = count,
			width = width,
			tip = 1,
			grow = 0,
			colors = colors,
			curve = function(k)
				local gap = #colors / chain.n
				local pos, back = body.path(k + body.at % gap - gap)
				return pos + back * lift
			end,
		})
		table.insert(body.chains, chain)
	end
	add(52, 3.5, 0, { PEARLY, LILAC, PEARLY, GOLD, VIOLET, LILAC })
	add(30, 1.5, 2.3, { GOLD, VIOLET, VIOLET })
	s.tick(function(dt)
		body.at += dt * body.speed
	end)
	function body.reach(seconds: number, to: number, how: string?)
		for _, c in body.chains do
			c.reach(seconds, to, how)
		end
	end
	function body.set(grow: number)
		for _, c in body.chains do
			c.grow = grow
		end
	end
	return body
end

-- three humps that run past, half in the water
local function humps(s: Scene): (number) -> (Vector3, Vector3)
	return function(q)
		local w = q * math.pi * 3
		local slope = math.sin(2 * w)
		return s.at(mix(42, -42, q), -4.5 + 13 * math.sin(w) ^ 2, 3 + 3 * math.sin(q * 5)), V(slope * 0.8, 1, 0).Unit
	end
end

-- coils along the picture, wide enough to fly through
local COIL_Y = 11.4
local function coils(s: Scene): (number) -> (Vector3, Vector3)
	return function(q)
		local a = q * 4.5 * TAU
		local out = V(0, math.sin(a), math.cos(a))
		return s.at(mix(44, -30, q), COIL_Y, 0) + out * 8.6, out
	end
end

-- The ring it makes of itself. loop = { mid, tilt (0 flat, 1 upright), r, a (its head), span (of the body) }
local function newLoop(s: Scene): any
	return { mid = s.at(0, 6.5, 0), tilt = 0, r = 19, a = 0, span = 0.6 }
end
local function loopAt(loop: any, a: number): (Vector3, Vector3, Vector3)
	local frame = CFrame.new(loop.mid) * CFrame.Angles(-1.42 * loop.tilt, 0, 0)
	local out = frame:VectorToWorldSpace(V(-math.sin(a), 0, math.cos(a)))
	local ahead = frame:VectorToWorldSpace(V(-math.cos(a), 0, -math.sin(a)))
	return loop.mid + out * loop.r, ahead, frame.UpVector:Lerp(out, loop.tilt).Unit
end
local function halfHead(s: Scene, loop: any): number
	return s.length * 0.4 / loop.r
end
local function loopPath(s: Scene, loop: any): (number) -> (Vector3, Vector3)
	return function(q)
		local pos, _, back = loopAt(loop, loop.a - halfHead(s, loop) - q * loop.span)
		return pos, back
	end
end
local function loopHead(s: Scene, loop: any, speed: any)
	s.swim(function(_, dt)
		loop.a += speed.now * dt
		local pos, ahead, back = loopAt(loop, loop.a)
		if s.kind ~= "side" then
			return s.pose(pos, ahead), 6, 0
		end
		return CFrame.lookAt(pos, pos + ahead, back), 5 + speed.now, -0.5
	end)
end
-- the body when its tail lies in its mouth
local function closed(s: Scene, loop: any): number
	return TAU - halfHead(s, loop) * 2 + 0.06
end

-- its sign: the endless eight, with three pearls that never stop
local function eight(k: number): (number, number)
	local a = k * TAU
	local d = 1 + math.sin(a) ^ 2
	return 12.4 * math.cos(a) / d, 17 * math.cos(a) * math.sin(a) / d
end
local function endlessSign(g: any, c: any)
	g.span(0, 0.5)
	g.circle(14.6, 24, 0.5, c.main)
	g.span(0.2, 0.9)
	g.curve(eight, 30, 1.5, c.hot, { layer = 1 })
	g.span(0.6, 1)
	for i = 1, 3 do
		g.disc(0, 0, 1.25 - i * 0.2, CatchKit.PEARL, { layer = 2 + i, group = "pearl" .. i })
	end
	local move = {}
	for i = 1, 3 do
		move["pearl" .. i] = function(t: number)
			local x, y = eight(t * 0.45 + i / 3)
			return CFrame.new(-x, 0, y)
		end
	end
	return move
end

local function serpentTunnel(s: Scene, body: any): boolean
	local at = s.at
	-- through its coils, faster and faster
	body.path = coils(s)
	body.set(1)
	body.speed = -0.05
	s.letGo()
	s.act("shock", 0)
	s.words("WHERE DOES IT END?", 2, { style = "rise", y = 540 })
	s.sound("starship", 0.7, 1.1)
	s.beats("whoosh", 6, 0.38, 0.7, 0.7, 0.08)
	s.place(s.pose(at(-42, COIL_Y + 0.6, 0), V(1, 0, 0), at(0, COIL_Y, 0)), 2, 0)
	s.hideFish()
	s.shot(2.4, function(t, k)
		local e = mix(k, k * k, 0.7)
		local x = mix(36, -14, e)
		local bob = if s.calm then 0 else math.sin(t * 5) * 0.8
		return CFrame.lookAt(at(x, COIL_Y + bob * 0.5, bob), at(x - 14, COIL_Y, 0)) * CFrame.Angles(0, 0, mix(0, if s.calm then 0.2 else 1.1, e)), mix(74, 92, e)
	end)
	return s.beat(2.4)
end

local function endlessSerpent(s: Scene)
	local at = s.at
	local body = endlessBody(s)
	body.path = humps(s)
	body.speed = 0.16

	-- a normal pull... but it is a rope of scales
	s.hook({ to = at(0, 1, 3) })
	s.sky("dusk", 1.2)
	s.beats("heartbeat", 2, 0.5)
	s.cam(1.1, { from = at(-13, 6.5, -3), to = at(-9.5, 5.4, 4), look = at(0, 4.4, 19), fov = 58, sway = 0.8 })
	s.after(0.7, function()
		s.boil(3)
		s.sound("riser", 0.9, 1.7)
	end)
	if not s.beat(1.1) then
		return
	end
	body.reach(0.7, 1, "out")
	s.lineTo = at(0, 7.4, 3)
	s.sound("splash", 1.2, 0.8)
	s.sound("roar", 0.6, 0.8)
	s.shake(1.4, 0.8)
	for i = 0, 3 do
		s.after(i * 0.17, function()
			s.splash(at(28 - i * 18, 0.6, 2), 6)
		end)
	end
	s.cam(1.4, { from = at(-8, 3.4, -19), to = at(5, 5, -19), look = at(4, 5, 3), lookTo = at(-2, 5, 5), fov = 74 })
	if not s.beat(1.4) then
		return
	end
	if not serpentTunnel(s, body) then
		return
	end

	-- the way out is its mouth: everything holds its breath
	s.quiet("starship")
	s.showFish()
	s.swim(nil)
	s.slow(0.06, 0.05)
	s.grey(0.7, 0.1)
	s.sound("thud", 1, 0.5)
	s.sound("heartbeat", 1.5, 0.85)
	s.cam(0.65, { from = at(-15, COIL_Y, 0), to = at(-21, COIL_Y + 0.6, -1.5), look = at(-42, COIL_Y + 0.6, 0), fov = 62, fovTo = 46, roll = 0.12, fit = false })
	if not s.beat(0.65) then
		return
	end

	-- side by side with it, in full light
	s.slow(1, 0.05)
	s.grey(0, 0.15)
	s.sky("golden", 1.2)
	s.ribbon(true, GOLD, VIOLET)
	s.sound("whoosh", 1, 0.7)
	s.sound("reveal", 0.7)
	s.lights(1.15, 1.2)
	s.fly({ at(30, 9, 8), at(6, 12, 2), at(-14, 10, 2), at(-34, 9, 10) }, 1.5, { ease = "linear", lens = at(0, 9, -30), speed = 6 })
	body.path = function(q)
		local head: CFrame = s.cf
		local back = (head * CFrame.new(0, 0, s.length * 0.36 + (q + 0.1) * 90)).Position
		return back + V(0, math.sin(q * 16 - s.t * 5) * 3.5 * math.min(q * 4, 1), 0), V(0, 1, 0)
	end
	body.speed = 0
	s.ride(1.35, V(0.98, 0.12, 0.05), { to = V(0.92, 0.1, -0.12), ahead = -0.04, fov = 62 })
	if not s.beat(1.35) then
		return
	end

	-- round the ring, after its own tail
	local loop = newLoop(s)
	local speed = { now = 2.6 }
	loop.a = 2.4
	s.ribbon(false)
	loopHead(s, loop, speed)
	body.path = loopPath(s, loop)
	s.sound("riser", 1.1, 0.85)
	s.draw(1.3)
	s.sky("night", 1)
	s.over(1.55, function(k)
		speed.now = mix(2.6, 5, k)
		loop.span = mix(1, closed(s, loop), smooth(k * 1.02))
	end)
	s.beats("tick", 6, 0.25, 0.8, 0.8, 0.1)
	s.fromAbove(2, 0.5)
	s.after(1.55, function()
		-- the bite
		speed.now = 1.4
		s.sound("impact", 1.2)
		s.sound("crack3", 1)
		s.flash(GOLD, 0.6, 0.35)
		s.shake(2.4, 0.6)
		s.wave({ color = s.colors.hot, from = 20, to = 90, seconds = 0.9, width = 3 })
		s.marks(0.35, { both = true, quiet = true, from = math.floor(loop.a / TAU * 60) % 60 + 1 })
		s.puff(s.parts().mid, 40, { color = GOLD, size = 1.4, speed = 24 })
	end)
	if not s.beat(2) then
		return
	end

	-- the ring stands up: a gate with you in it
	s.sound("fanfare", 0.9)
	s.sound("boom", 0.7, 0.8)
	s.over(1, function(k)
		local e = ease("smooth", k)
		loop.tilt = e
		loop.mid = at(0, mix(6.5, 17.5, e), mix(0, 8, e))
		loop.r = mix(19, 17, e)
		loop.span = closed(s, loop)
		speed.now = mix(1.4, 2.6, e)
	end)
	s.weather("stars", { much = 1.3, at = at(0, 20, 12) })
	s.act("stand", 0.4)
	s.cam(1.7, { from = at(-13, 17, -42), to = at(0, 9, -40), look = at(0, 14, 8), lookTo = at(0, 16.5, 8), fov = 60, fovTo = 57 })
	if not s.beat(1.7) then
		return
	end

	-- and it runs back into the sea, still without an end
	s.sound("whoosh", 1, 0.6)
	s.over(0.7, function(k)
		loop.mid = at(0, mix(17.5, -25, k * k), 8)
	end)
	s.after(0.3, function()
		s.splash(at(0, 0.6, 8), 8)
		s.splash(at(14, 0.6, 8), 6)
		s.splash(at(-14, 0.6, 8), 6)
		s.sound("splash", 1.2, 0.7)
		s.wipe(0.35)
	end)
	s.cam(0.75, { from = at(0, 9, -40), to = at(0, 7.5, -36), look = at(0, 16.5, 8), lookTo = at(0, 5, 10), fov = 57 })
	if not s.beat(0.75) then
		return
	end
	body.set(0)
	s.calmSea(1.5, "NO BEGINNING, NO END...")
	s.beat(1.5)
end

local function endlessSerpentCalm(s: Scene)
	local at = s.at
	local body = endlessBody(s)
	body.path = humps(s)
	body.speed = 0.1
	s.hook({ to = at(0, 1, 3), open = 0.6 })
	s.sky("golden", 1.5)
	s.cam(3, { from = at(-10, 8, -26), to = at(-3, 7, -25), look = at(0, 5, 8), fov = 66 })
	s.after(0.9, function()
		body.reach(1.4, 1)
		s.sound("splash", 0.8, 0.8)
		s.words("WHERE DOES IT END?", 2, { y = 540 })
	end)
	if not s.beat(3) then
		return
	end
	s.letGo()
	s.act("stand", 0.4)
	body.set(1)
	body.speed = 0
	s.fly({ at(26, 9, 6), at(6, 11, 3), at(-14, 10, 3), at(-30, 10, 8) }, 3.4, { ease = "linear", lens = at(0, 9, -34), speed = 4 })
	body.path = function(q)
		return (s.cf * CFrame.new(0, 0, s.length * 0.36 + (q + 0.1) * 90)).Position + V(0, math.sin(q * 16 - s.t * 2) * 3 * math.min(q * 4, 1), 0), V(0, 1, 0)
	end
	s.ride(2.9, V(1.05, 0.12, 0), { ahead = -0.04, fov = 60 })
	if not s.beat(2.9) then
		return
	end
	local loop = newLoop(s)
	local speed = { now = 1.4 }
	loop.a = 2.4
	loopHead(s, loop, speed)
	body.path = loopPath(s, loop)
	s.draw(2.2)
	s.sky("dusk", 3)
	s.over(2.2, function(k)
		loop.span = mix(1, closed(s, loop), smooth(k))
	end, function()
		s.sound("chime", 0.9, 0.8)
		s.marks(0.6, { both = true, quiet = true })
	end)
	s.fromAbove(2.9, 0)
	if not s.beat(2.9) then
		return
	end
	s.black(1, 0.5)
	if not s.beat(0.55) then
		return
	end
	s.wipe(0.1)
	body.set(0)
	s.calmSea(1.7, "NO BEGINNING, NO END...")
	s.beat(1.7)
end

---------------------------------------------------------------------------
-- Ancient One
---------------------------------------------------------------------------
local STONE = { rgb(104, 96, 88), rgb(150, 138, 120), rgb(182, 168, 144) }
local MOSS = { rgb(62, 88, 56), rgb(98, 126, 70), rgb(140, 158, 96) }
local RUNE = rgb(255, 176, 62)

-- the signs on the pillars, { x, y, wide, tall } each: sun, wave, eye, egg, fish, trident
local RUNES = {
	{ { 0, 0, 1.2, 1.2 }, { 0, 1.3, 0.5, 0.7 }, { 0, -1.3, 0.5, 0.7 }, { 1.15, 0, 0.6, 0.5 }, { -1.15, 0, 0.6, 0.5 } },
	{ { 1, -0.3, 0.7, 0.7 }, { 0.35, 0.4, 0.7, 0.7 }, { -0.35, -0.3, 0.7, 0.7 }, { -1, 0.4, 0.7, 0.7 }, { 0, -1.3, 2.3, 0.45 } },
	{ { 0, 0.9, 1.7, 0.45 }, { 0, -0.9, 1.7, 0.45 }, { 1.05, 0, 0.45, 1.3 }, { -1.05, 0, 0.45, 1.3 }, { 0, 0, 0.7, 0.7 } },
	{ { 0, 1.1, 0.9, 0.45 }, { 0.75, 0.2, 0.45, 1.4 }, { -0.75, 0.2, 0.45, 1.4 }, { 0, -1, 1.2, 0.45 }, { 0, 0, 0.45, 0.8 } },
	{ { 0.3, 0, 1.3, 1.1 }, { -0.75, 0, 0.6, 0.5 }, { -1.2, 0.6, 0.45, 0.6 }, { -1.2, -0.6, 0.45, 0.6 }, { 0.3, 1, 0.5, 0.45 } },
	{ { 0, -0.2, 0.45, 2.8 }, { 0, 0, 2.3, 0.45 }, { 1, 0.7, 0.45, 1 }, { -1, 0.7, 0.45, 1 }, { 0, -1.5, 0.9, 0.45 } },
}
local PILLAR = { { 0.7, 1.4, 4.4, 1 }, { 5.5, 8.2, 3.1, 2 }, { 10, 0.9, 3.7, 3 }, { 11.9, 2.9, 2.7, 2 }, { 13.9, 1.1, 4, 1 } } -- y, tall, wide, tone

-- six pillars in a circle, deep in the water until p.rise(n, seconds)
local function pillars(s: Scene): any
	local set: any = { list = {} }
	local turns = if s.low then { -0.8, 0.8, -1.62, 1.62 } else { -0.8, 0.8, -1.62, 1.62, -2.5, 2.5 }
	for n, a in turns do
		local art = {}
		for _, b in PILLAR do
			table.insert(art, { 0, b[1], 0, b[3], b[2], b[3], STONE[b[4]] })
		end
		for _, r in RUNES[n] do
			table.insert(art, { r[1], 6 + r[2], -1.6, r[3], r[4], 0.25, RUNE:Lerp(STONE[1], 0.75) })
		end
		local at = s.round(a, 15.6, 0)
		set.list[n] = { rig = s.voxels(art, { at = CFrame.new(at - V(0, 16, 0)), hidden = true }), at = at }
	end
	local function paint(p: any, tones: { Color3 }, lit: boolean)
		p.rig.color(function(i)
			local b = PILLAR[i]
			return if b then tones[b[4]] elseif lit then tone(RUNE) else tones[1]
		end)
		for i, l in p.rig.links do
			l.p.Material = if i > #PILLAR and lit then NEON else SMOOTH
		end
	end
	function set.rise(n: number, seconds: number)
		local p = set.list[n]
		if not p then
			return
		end
		p.rig.show(true)
		p.rig.move(seconds, CFrame.new(p.at), "out", function()
			paint(p, STONE, true)
			s.sound("spinStart", 0.5, 0.6 + n * 0.08)
		end)
		s.sound("thud", 1, 0.5 + n * 0.05)
		s.puff(p.at + V(0, 1.5, 0), 26, { kind = "smoke", color = rgb(190, 176, 152), size = 4, speed = 9, life = 1.4, pull = 3, reach = 4 })
		s.splash(p.at + V(0, 0.6, 0), 4)
	end
	-- a thousand years later: sunk, crooked, green, the signs dark
	function set.ruin()
		for n, p in set.list do
			p.rig.show(true)
			p.rig.place(CFrame.new(p.at - V(0, 3 + (n * 1.7) % 4, 0)) * CFrame.Angles(0.1 * (n % 3 - 1), n, 0.2 * (if n % 2 == 0 then 1 else -1)))
			paint(p, MOSS, false)
		end
	end
	function set.sink(seconds: number)
		for _, p in set.list do
			p.rig.move(seconds, p.rig.cf - V(0, 17, 0), "in", p.rig.stop)
		end
	end
	return set
end

-- its eyelids, right before the lens: lids(cf of the camera, 0 open .. 1 shut)
local function eyelids(s: Scene): (CFrame, number) -> ()
	local skin, edge = rgb(46, 92, 70), rgb(84, 140, 100)
	local function lid(way: number): any
		local art = { { 0, 1.35 * way, 0, 9, 2.4, 0.3, skin } }
		local n = if s.low then 1 else 3 -- (lashes to each side)
		local wide = 4.34 / (n * 2 + 1)
		for i = -n, n do
			local tall = 0.42 * (1 - (i * wide / 2.48) ^ 2)
			table.insert(art, { i * wide, (0.16 - tall / 2) * way, 0, wide, tall, 0.34, if i % 2 == 0 then edge else skin })
		end
		return s.voxels(art, { hidden = true })
	end
	local top, low = lid(1), lid(-1)
	return function(cf: CFrame, k: number)
		local gap = mix(1.5, 0, k)
		top.show(k > 0)
		low.show(k > 0)
		top.place(cf * CFrame.new(0, gap, -2))
		low.place(cf * CFrame.new(0, -gap, -2))
	end
end

-- a beard that took a thousand years
local function beard(s: Scene): any
	local white, grey = rgb(238, 238, 232), rgb(204, 206, 210)
	return s.voxels({ { 0, -0.5, -0.7, 1.4, 0.6, 0.6, white }, { 0, -1.2, -1.05, 1.2, 1, 0.6, grey }, { 0, -2.1, -1.4, 0.9, 1.1, 0.6, white }, { 0, -3, -1.65, 0.5, 0.9, 0.5, grey } }, { hidden = true })
end

-- its sign: the plates of an old shell, from the middle outwards
local function shellSign(g: any, c: any)
	local function plate(x: number, y: number, r: number, wide: number, color: Color3)
		for i = 0, 5 do
			local a, b = i / 6 * TAU, (i + 1) / 6 * TAU
			g.line(x + math.sin(a) * r, y + math.cos(a) * r, x + math.sin(b) * r, y + math.cos(b) * r, wide, color, { layer = 1 })
		end
	end
	g.span(0, 0.25)
	plate(0, 0, 4.6, 0.8, c.hot)
	for i = 0, 5 do
		local a = (i + 0.5) / 6 * TAU
		g.span(0.2 + i * 0.08, 0.36 + i * 0.08)
		plate(math.sin(a) * 8.7, math.cos(a) * 8.7, 4.3, 0.55, c.main)
	end
	g.span(0.6, 1)
	g.circle(18, 18, 0.8, c.hot)
	return {}
end

local PEAK = 9 -- how high it floats
local function rising(s: Scene, seconds: number)
	local lens = s.at(3, 4, -20)
	local way = V(-0.86, 0.06, -0.5).Unit
	s.swim(function(t)
		local k = ease("out", t / seconds)
		return s.pose(s.at(0, mix(-12, PEAK, k) + math.sin(t * 1.2) * 0.3 * k, 0), way, lens), 1.6, 0
	end)
end

-- What it sees: you, small, between the pillars. Its eye shuts slowly; when it opens again, long ago is long ago.
local function oneBlink(s: Scene, lids: (CFrame, number) -> (), stones: any, hair: any, slow: number): boolean
	local at = s.at
	local see = CFrame.lookAt(at(-1.5, 12, -7), at(0, 4.6, 24))
	s.hideFish()
	s.act("stand", 0)
	local shut = 0.02
	s.shot(3 * slow, function(t)
		lids(see, shut)
		return see, mix(46, 27, smooth((t - 1.35 * slow) / (0.8 * slow)))
	end)
	s.over(0.95 * slow, function(k)
		shut = math.max(ease("in", k), 0.02)
	end)
	s.sound("rumble", 0.4, 0.6)
	s.after(0.7 * slow, function()
		s.black(1, 0.25 * slow)
	end)
	if not s.beat(1 * slow) then
		return false
	end
	s.sound("thud", 1.1, 0.4)
	s.sky("night", 0.3)
	s.wipe(0.1)
	stones.ruin()
	s.marksOff()
	hair.show(true)
	s.tick(function()
		hair.place(s.show.actor.at.Rotation + s.head())
	end)
	s.weather("stars", { much = 1.2, at = at(0, 24, 24) })
	if not s.beat(0.35) then
		return false
	end
	s.black(0, 0.3 * slow)
	s.sound("chime", 0.8, 0.5)
	s.over(0.6 * slow, function(k)
		shut = math.max(1 - smooth(k), 0.02)
	end, function()
		shut = 0
	end)
	s.after(0.6 * slow, function()
		s.act("shock", 0.3)
		s.sound("caught", 0.6, 1.1)
	end)
	return s.beat(1.25 * slow)
end

local function ancientOne(s: Scene)
	local at = s.at
	local lids = eyelids(s)
	local stones = pillars(s)
	local hair = beard(s)

	-- a calm golden evening, and the ground hums
	begin(s)
	s.sky("golden", 1)
	s.sound("rumble", 0.7, 0.7)
	s.weather("ash", { much = 0.8, color = rgb(196, 178, 140) })
	s.cam(0.9, { from = at(-4, 4.2, 10), to = at(-3.4, 4.6, 12), look = at(0, 4.9, 24), fov = 46, sway = 0.6 })
	s.shake(0.5, 1.4)
	if not s.beat(0.9) then
		return
	end

	-- the pillars come up, two by two
	for n = 1, 6 do
		s.after((n - 1) // 2 * 0.52, function()
			stones.rise(n, 0.75)
			s.shake(1.3, 0.4)
		end)
	end
	s.act("shock", 0.4)
	s.cam(1.95, { from = at(-4, 7.5, -30), to = at(-6, 11.5, -32), look = at(0, 4, 8), lookTo = at(0, 6, 4), fov = 64, fovTo = 58 })
	if not s.beat(1.95) then
		return
	end

	-- an old shell glows on the water between them
	s.draw(0.95)
	s.sound("riser", 1)
	s.marks(1, { from = 31, both = true, colors = { s.colors.pale, s.colors.hot, s.colors.main } })
	s.fromAbove(1.25, -0.3)
	if not s.beat(1.25) then
		return
	end

	-- it rises as slowly as an island
	s.act("stand", 0.4)
	rising(s, 1.9)
	s.sound("boom", 0.9, 0.7)
	s.sound("roar", 0.5, 0.5)
	s.shake(1.6, 1.6)
	s.splash(at(0, 0.6, 0), 9)
	s.wave({ from = 6, to = 70, seconds = 1.2 })
	s.after(0.4, function()
		s.splash(at(7, 0.6, -3), 6)
		s.splash(at(-8, 0.6, -2), 6)
		s.sound("splash", 1, 0.6)
	end)
	s.cam(1.6, { from = at(3, 2.4, -18.5), to = at(1, 2.8, -19), look = at(0, 4, 0), lookTo = at(0, PEAK + 0.5, 0), fov = 72 })
	if not s.beat(1.6) then
		return
	end

	-- a good look at it
	s.lights(1.2, 1.1)
	s.sound("reveal", 0.7, 0.7)
	s.cam(1.3, { from = at(3.5, 18.5, -21), to = at(-1, 16.5, -21.5), look = "fish", fov = 56, fovTo = 52 }) -- (over the front pillars)
	if not s.beat(1.3) then
		return
	end
	s.duck(0.01, 6)
	s.swim(nil)
	s.eyeShot(0.75)
	s.sound("heartbeat", 1.2, 0.6)
	if not s.beat(0.75) then
		return
	end

	-- one blink
	if not oneBlink(s, lids, stones, hair, 1) then
		return
	end
	lids(CFrame.new(at(0, -200, 0)), 0)
	s.words("ONE BLINK... 1,000 YEARS", 1.6, { y = 540 })
	s.float(s.pose(at(0, PEAK, 0), V(-0.9, 0, 0.1), at(-9, 9, -30)), 1.4, 0.3)
	s.cam(1.3, { from = at(-13, 9, -31), to = at(-7, 7.5, -28), look = at(0, 7.5, 5), fov = 56 })
	if not s.beat(1.3) then
		return
	end

	-- and it goes back to sleep; the next blink puts everything right
	local from: CFrame = s.cf
	stones.sink(0.9)
	s.sound("rumble", 0.7, 0.6)
	s.swim(function(t)
		return from - V(0, 24 * smooth(t / 1) ^ 1.3, 0), 1.5, 0
	end)
	s.after(0.35, function()
		s.splash(at(0, 0.6, 0), 6)
		s.sound("splash", 0.9, 0.6)
		s.black(1, 0.3)
	end)
	s.cam(0.8, { from = at(-7, 7.5, -28), to = at(-6, 8, -27), look = at(0, 7.5, 5), lookTo = at(0, 3, 5), fov = 56 })
	if not s.beat(0.75) then
		return
	end
	hair.stop()
	s.calmSea(1.4, false)
	s.beat(1.4)
end

local function ancientOneCalm(s: Scene)
	local at = s.at
	local lids = eyelids(s)
	local stones = pillars(s)
	local hair = beard(s)
	begin(s, 0.6)
	s.sky("golden", 1.5)
	s.sound("rumble", 0.4, 0.7)
	for n = 1, 6 do
		s.after(0.4 + (n - 1) // 2 * 0.6, function()
			stones.rise(n, 1.2)
		end)
	end
	s.cam(2.8, { from = at(-10, 11, -34), to = at(-5, 12, -32), look = at(0, 5, 5), fov = 58 })
	if not s.beat(2.8) then
		return
	end
	rising(s, 2.6)
	s.draw(1.4)
	s.sound("splash", 0.8, 0.6)
	s.splash(at(0, 0.6, 0), 5)
	s.cam(3.2, { from = at(4, 14, -29), to = at(1, 18, -23), look = at(0, 6, 0), lookTo = at(0, PEAK, 0), fov = 54 })
	if not s.beat(3.2) then
		return
	end
	if not oneBlink(s, lids, stones, hair, 1.35) then
		return
	end
	lids(CFrame.new(at(0, -200, 0)), 0)
	s.words("ONE BLINK... 1,000 YEARS", 1.8, { y = 540 })
	s.showFish()
	s.cam(1.8, { from = at(-11, 9, -31), to = at(-9, 8.6, -30), look = at(0, 7.5, 5), fov = 56 })
	s.after(1.3, function()
		s.black(1, 0.45)
	end)
	if not s.beat(1.8) then
		return
	end
	hair.stop()
	for _, p in stones.list do
		p.rig.stop()
	end
	s.calmSea(1.5, false)
	s.beat(1.5)
end

---------------------------------------------------------------------------
-- Egg-Keeper Dragon
---------------------------------------------------------------------------
local JADE = { rgb(52, 166, 118), rgb(36, 128, 98), rgb(92, 196, 138), rgb(36, 128, 98) }
local EGG, YOLK = rgb(255, 206, 104), rgb(255, 160, 64)

-- the eggs: one of them bigger, the others in three wreaths that turn and rise
local function nest(s: Scene): any
	local set: any = { wreaths = {}, spin = 1 }
	set.hero = s.voxels({ { 0, -0.35, 0, 1.9, 1.1, 1.9, YOLK, true }, { 0, 0.1, 0, 2.3, 0.9, 1.5, EGG, true }, { 0, 0.1, 0, 1.5, 0.9, 2.3, EGG, true }, { 0, 0.9, 0, 1.5, 0.8, 1.5, EGG, true }, { 0, 1.5, 0, 0.8, 0.5, 0.8, rgb(255, 232, 170), true } }, { at = CFrame.new(s.at(0, 1.6, 0)) })
	for w = 1, if s.low then 2 else 3 do
		local art = {}
		local n = if s.low then 5 else 8
		for i = 1, n do
			local a = i / n * TAU + w * 0.4
			local r = 6 + (i * 1.7) % 2.6
			local x, y, z = math.sin(a) * r, (i * 2.3) % 4 - 2, math.cos(a) * r
			local big = 0.8 + (i * 0.37) % 0.5
			table.insert(art, { x, y, z, 1.5 * big, 1.2 * big, 1.5 * big, if i % 3 == 0 then YOLK else EGG, true })
			table.insert(art, { x, y + 0.9 * big, z, big, 0.7 * big, big, rgb(255, 226, 150), true })
		end
		set.wreaths[w] = { rig = s.voxels(art, { hidden = true }), y = -5, to = 2 + w * 3.4, a = 0 }
	end
	s.tick(function(dt, t)
		for i, w in set.wreaths do
			w.a += dt * (0.5 + 0.15 * i) * set.spin * (if i % 2 == 0 then -1 else 1)
			w.rig.place(CFrame.new(s.at(0, w.y + math.sin(t * 1.3 + i * 2) * 0.5, 0)) * CFrame.Angles(0, w.a, 0))
		end
	end)
	function set.rise(seconds: number)
		for i, w in set.wreaths do
			s.after((3 - i) * seconds * 0.18, function()
				w.rig.show(true)
				local y0 = w.y
				s.over(seconds * 0.64, function(k)
					w.y = mix(y0, w.to, ease("out", k))
				end)
			end)
		end
	end
	return set
end

-- her long body: up out of the water and twice round the eggs
local function coilUp(s: Scene, k: number): Vector3
	local a = 2.6 + k * 2.1 * TAU
	return s.round(a, mix(12, 8.4, k), -1 + 15.5 * k)
end
-- bend.k: 0 = her neck ends on top of the tower, 1 = it follows her head down to you
local function keeperBody(s: Scene, bend: any): { any }
	local function neck(k: number): Vector3
		local pos, b = coilUp(s, k), smooth(bend.k) * smooth((k - 0.62) / 0.38)
		return if b > 0 and s.cf then pos:Lerp(s.cf.Position - V(0, s.length * 0.22, 0), b) else pos
	end
	local crest = { YOLK, rgb(222, 112, 48) }
	local body = {
		s.chain({ count = 33, width = 3.4, tip = 0.62, grow = 0, colors = JADE, curve = function(k, t)
			return neck(k) + V(0, math.sin(t * 1.6 + k * 9) * 0.4, 0)
		end }),
	}
	if not s.low then
		body[2] = s.chain({ count = 12, width = 1.3, tip = 0.7, grow = 0, colors = crest, curve = function(k, t)
			return neck(k) + V(0, 2 - k * 0.6 + math.sin(t * 1.6 + k * 9) * 0.4, 0)
		end })
	end
	return body
end

-- its sign: a great egg of light that stands behind her, with a crack through it
local function eggEdge(a: number): (number, number)
	return math.sin(a) * 12.4, math.cos(a) * (if math.cos(a) > 0 then 17.4 else 13.6) - 2
end
local function eggSign(g: any, c: any)
	for half = 1, 2 do
		local o = { group = if half == 1 then "top" else "low" }
		g.span(0, 0.7)
		-- the upper half goes over the top, the lower one round the bottom
		g.curve(function(k)
			return eggEdge(if half == 1 then mix(-math.pi / 2, math.pi / 2, k) else mix(math.pi * 1.5, math.pi / 2, k))
		end, if half == 1 then 16 else 14, 1.1, c.hot, o)
		g.span(0.65, 1)
		local x0, y0 = -12.4, -2
		for i = 1, 7 do
			local x, y = -12.4 + i * 24.8 / 7, if i == 7 then -2 elseif i % 2 == 0 then -3.8 else 0.2
			g.line(x0, y0, x, y, 0.8, c.main, o)
			x0, y0 = x, y
		end
	end
	return {}
end
local function splitEgg(s: Scene, seconds: number)
	local open = 0
	s.over(seconds, function(k)
		open = ease("out", k)
	end)
	s.moves.top = function()
		return CFrame.new(-open * 2, 0, open * 12) * CatchKit.turned(open * 0.35)
	end
	s.moves.low = function()
		return CFrame.new(0, 0, -open * 6)
	end
end

local function eggKeeper(s: Scene)
	local at = s.at
	local eggs = nest(s)
	local bend = { k = 0 } -- 0 = on top of the tower, 1 = down in front of you
	local body = keeperBody(s, bend)
	s.signAt(s.upright(at(0, 18, 14)), 0.95)
	local hero = eggs.hero

	-- one small egg on black water, and something knocks inside
	begin(s, 0.5)
	s.sky("night", 0.8)
	s.lights(0.5, 0.6, 0.35, 0)
	s.duck(0.02, 8)
	local bob = s.tick(function(_, t)
		hero.place(CFrame.new(at(0, 2 + math.sin(t * 2) * 0.2, 0)) * CFrame.Angles(0, 0, math.sin(t * 9) * 0.1 * math.max(math.sin(t * 3.1), 0)))
	end)
	s.beats("crack1", 2, 0.8, 0.35, 1.5)
	s.beats("heartbeat", 3, 0.6, 0.7, 1.2, 0.08)
	s.cam(1.7, { from = at(-4, 3.4, -13), to = at(-1.6, 2.6, -7.5), look = at(0, 2.6, 0), fov = 46 })
	if not s.beat(1.7) then
		return
	end

	-- then more, and more, and hundreds
	eggs.rise(2)
	bob()
	hero.move(1.9, CFrame.new(at(0, 9, 0)), "smooth")
	s.weather("embers", { much = 2.2, color = EGG, color2 = YOLK, size = 1.5, box = V(26, 1, 26), at = at(0, 1, 0) })
	s.sound("bubble", 0.8, 1.2)
	s.sound("reveal", 0.6, 1.1)
	s.beats("chime", 5, 0.33, 0.5, 0.8, 0.14)
	s.cam(1.9, { from = at(-1.6, 2.4, -13.5), to = at(1, 2, -17), look = at(0, 2.6, 0), lookTo = at(0, 15, 0), fov = 60, fovTo = 74 })
	if not s.beat(1.9) then
		return
	end

	-- she comes up round them
	for _, c in body do
		c.reach(1.6, 1, "smooth")
	end
	s.sound("roar", 0.6, 1.15)
	s.sound("splash", 0.9, 0.8)
	s.splash(coilUp(s, 0.08), 6)
	s.shake(0.8, 1)
	s.lights(1.1, 1.2, 0.8, 1)
	s.draw(2)
	local lens = at(0, 8, -36)
	s.swim(function(t)
		local k = smooth(t / 1.6)
		local top = coilUp(s, k):Lerp(at(0, 14.5 + s.length * 0.36, -1), smooth((k - 0.7) / 0.3))
		local b = smooth(bend.k)
		local pos = top:Lerp(at(5, 10.5, 13.5), b) + V(0, math.sin(t * 1.7) * 0.3, 0)
		return s.pose(pos, V(math.cos(t * 3) * (1 - k), 0, 0), lens:Lerp(s.head(), smooth((bend.k - 0.4) * 5))), 3, 0
	end)
	s.orbit(2.1, { at = at(0, 11, 0), radius = 36, radiusTo = 33, height = -6, heightTo = 3, a = -0.95, b = 0.15, fov = 60 })
	if not s.beat(2.1) then
		return
	end
	s.sound("chime", 0.6, 0.8)
	s.cam(1.25, { from = at(6.5, 22, -23), to = at(2, 21, -21), look = "fish", fov = 50 })
	if not s.beat(1.25) then
		return
	end

	-- all is quiet: she bends down and gives you one
	s.duck(0.01, 4)
	eggs.spin = 0.25
	s.act("hold", 0.7)
	bend.k = 0.4
	s.over(0.9, function(k)
		bend.k = mix(0.4, 1, k)
	end)
	local palm: Vector3 = at(0, s.top + 6.9, 24)
	hero.place(CFrame.new(at(0, 15, 14)))
	hero.grow(1, 0.62)
	hero.move(1, CFrame.new(palm), "smooth", function()
		s.sound("chime", 0.9, 1.3)
		s.twinkle(palm, 5)
	end)
	s.beats("heartbeat", 3, 0.5, 0.9, 1, 0.05)
	s.cam(1.7, { from = at(5.5, 7.8, 37), to = at(4, 7, 34.5), look = at(2.4, 9.4, 14), fov = 56 })
	if not s.beat(1.7) then
		return
	end

	-- crack, crack, CRACK: they all hatch at once and the sun comes up
	s.sound("crack1", 1)
	s.after(0.17, function()
		s.sound("crack2", 1.1)
	end)
	s.over(0.5, function(k)
		bend.k = 1 - k
	end)
	s.cam(1.75, { from = at(-3, 8, -31), to = at(0, 10, -38), look = at(0, 13, 2), lookTo = at(0, 15, 4), fov = 64 })
	s.after(0.36, function()
		eggs.spin = 1
		s.sound("crack3", 1.2)
		s.sound("impact", 1)
		s.sound("fanfare", 0.9)
		s.flash(EGG, 0.7, 0.45)
		s.shake(2, 0.7)
		s.sky("sunrise", 1)
		splitEgg(s, 0.9)
		for i, w in eggs.wreaths do
			w.rig.burst(1.1, 16)
			s.puff(at(0, w.y, 0), 60, { kind = "spark", color = EGG, size = 2.4, speed = 34, life = 1.4, pull = -10, reach = 14 })
			s.after(i * 0.12, function()
				s.puff(at(0, w.y + 2, 0), 40, { color = JADE[3], color2 = EGG, size = 1, speed = 26, life = 1.3, pull = -14, reach = 10 })
			end)
		end
		hero.burst(0.8, 5)
		s.wave({ color = s.colors.hot, from = 10, to = 100, seconds = 1.1, width = 3 })
	end)
	if not s.beat(1.75) then
		return
	end

	-- she slips back into the sea
	for _, c in body do
		c.reach(0.7, 0, "in")
	end
	s.dive(0.8)
	s.act("stand", 0.4)
	s.cam(0.95, { from = at(-4, 9, -36), to = at(-5, 7.5, -32), look = at(0, 13, 0), lookTo = at(0, 4, 4), fov = 62 })
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.5)
	s.beat(1.5)
end

local function eggKeeperCalm(s: Scene)
	local at = s.at
	local eggs = nest(s)
	local body = keeperBody(s, { k = 0 })
	s.signAt(s.upright(at(0, 18, 14)), 0.95)
	begin(s, 0.6)
	s.sky("night", 1.5)
	s.cam(1.9, { from = at(-4, 3.6, -13), to = at(-3, 3.2, -11), look = at(0, 2.4, 0), fov = 46 })
	s.beats("heartbeat", 3, 0.6, 0.6, 1.1)
	if not s.beat(1.9) then
		return
	end
	eggs.rise(2.6)
	eggs.hero.move(2.4, CFrame.new(at(0, 9, 0)))
	s.weather("embers", { much = 1.6, color = EGG, color2 = YOLK, size = 1.4, box = V(26, 1, 26), at = at(0, 1, 0) })
	s.sound("reveal", 0.5, 1.1)
	for _, c in body do
		c.reach(3, 1, "smooth")
	end
	local lens = at(0, 8, -36)
	s.swim(function(t)
		local k = smooth(t / 3)
		return s.pose(coilUp(s, k):Lerp(at(0, 14.5 + s.length * 0.36, -1), smooth((k - 0.7) / 0.3)), V(0, 0, 0), lens), 2, 0
	end)
	s.draw(3)
	s.orbit(4, { at = at(0, 11, 0), radius = 37, height = 2, a = -0.4, b = 0.05, fov = 60 })
	if not s.beat(4) then
		return
	end
	s.cam(1.9, { from = at(4, 19, -25), to = at(2, 18.6, -23), look = "fish", fov = 50 })
	if not s.beat(1.9) then
		return
	end
	s.sky("sunrise", 2)
	s.sound("crack3", 0.7)
	s.sound("fanfare", 0.6)
	splitEgg(s, 1.6)
	for _, w in eggs.wreaths do
		w.rig.burst(1.8, 10)
	end
	s.puff(at(0, 11, 0), 60, { kind = "spark", color = EGG, size = 2, speed = 16, life = 1.8, pull = -8, reach = 16 })
	s.cam(2.1, { from = at(0, 9, -38), to = at(0, 10, -40), look = at(0, 13, 2), fov = 62 })
	if not s.beat(2.1) then
		return
	end
	s.black(1, 0.45)
	if not s.beat(0.5) then
		return
	end
	s.wipe(0.1)
	eggs.hero.stop()
	for _, c in body do
		c.stop()
	end
	s.calmSea(1.7)
	s.beat(1.7)
end

---------------------------------------------------------------------------
-- Cosmic Overlord
---------------------------------------------------------------------------
local EYE_AT = V(0, 3, -17) -- where you look up from; the planets line up for exactly this place
local AXIS = V(0, 0.62, 0.785).Unit

-- a stepped ball of three boxes, 7 cells wide, and what makes it special
local WORLDS = {
	{ color = rgb(222, 120, 74), dark = rgb(160, 76, 58), far = 78, k = 3.1, extra = { { 0, 1, 0, 7.3, 0.9, 5.3 }, { 0, -1.6, 0, 7.2, 0.7, 5.2 } } },
	{ color = rgb(64, 146, 200), dark = rgb(90, 176, 104), far = 60, k = 1.65, extra = { { 1.2, 1, -2, 3, 2.4, 3.4 }, { -1.6, -1.2, -2, 2.4, 1.8, 3.4 } } },
	{ color = rgb(236, 206, 128), dark = rgb(196, 150, 96), far = 46, k = 0.8, extra = { { 0, 0, 0, 11, 0.6, 11 }, { 0, 1.8, 0, 5.2, 0.8, 5.2 } } },
	{ color = rgb(212, 208, 222), dark = rgb(148, 144, 166), far = 34, k = 0.34, extra = { { 1, 1, -2.2, 1.6, 1.6, 2.8 }, { -1, -1.2, -2.2, 1.2, 1.2, 2.8 } } },
}
local function planets(s: Scene): any
	local set: any = { list = {}, crown = 0 }
	local eye = s.at(EYE_AT.X, EYE_AT.Y, EYE_AT.Z)
	for i, w in WORLDS do
		local art: { any } = { { 0, 0, 0, 7, 4.6, 4.6, w.color }, { 0, 0, 0, 4.6, 7, 4.6, w.color }, { 0, 0, 0, 4.6, 4.6, 7, w.color } }
		for _, b in w.extra do
			table.insert(art, { b[1], b[2], b[3], b[4], b[5], b[6], w.dark })
		end
		set.list[i] = { rig = s.voxels(art, { hidden = true, scale = w.k }), home = eye + AXIS * w.far, k = w.k, side = 1, turn = 0 }
	end
	s.tick(function(dt, t)
		for i, p in set.list do
			p.turn += dt * (0.3 + i * 0.1)
			local pos: Vector3 = p.home + V(p.side * 90, p.side * p.side * 12, 0)
			-- later they are his crown: small, round his head
			local b = smooth(set.crown)
			if b > 0 and s.cf then
				local a = t * 0.9 + i * TAU / #set.list
				local r = s.length * 0.86
				pos = pos:Lerp(s.cf.Position + V(math.sin(a) * r, s.length * 0.3 + math.sin(a + 0.6) * r * 0.22, math.cos(a) * r * 0.75), b)
				p.rig.scale(mix(p.k, 0.34 + i * 0.05, b))
			end
			p.rig.place(CFrame.new(pos) * CFrame.Angles(0.35, p.turn, 0.2))
		end
	end)
	function set.come(i: number, seconds: number)
		local p = set.list[i]
		p.rig.show(true)
		local way = if i % 2 == 0 then -1 else 1
		s.over(seconds, function(k)
			p.side = way * (1 - ease(if s.calm then "smooth" else "back", k))
		end)
	end
	return set
end

-- things that forget how to fall: boats, a barrel, drops. lift.k = 0 on the water .. 1 up in the air
local function floaters(s: Scene): any
	local wood, light, red, cloth = rgb(122, 80, 52), rgb(166, 114, 70), rgb(206, 84, 72), rgb(238, 230, 210)
	local set: any = { k = 0, list = {} }
	local function add(rig: any, x: number, z: number, high: number)
		table.insert(set.list, { rig = rig, x = x, z = z, high = high })
	end
	local boat = { { 0, 0.5, 0, 6, 1, 3, wood }, { 0, 1.4, 0, 8, 0.8, 3.4, light }, { 0, 4, 0, 0.5, 4.6, 0.5, wood }, { -1.3, 4.6, 0, 2.2, 2.6, 0.3, cloth }, { -0.8, 6.2, 0, 1.2, 0.8, 0.3, red } }
	add(s.voxels(boat, { at = CFrame.new(s.at(11, 0.6, 9)) }), 11, 9, 12)
	if not s.low then
		add(s.voxels(boat, { at = CFrame.new(s.at(-13, 0.6, 4)), scale = 0.8 }), -13, 4, 17)
	end
	add(s.voxels({ { 0, 1.2, 0, 1.8, 2.4, 1.8, wood }, { 0, 1.2, 0, 2.1, 0.4, 2.1, STONE[2] }, { 0, 2.1, 0, 2, 0.3, 2, STONE[2] } }, { at = CFrame.new(s.at(-6, 0.6, 12)) }), -6, 12, 9)
	local drops = {}
	for i = 1, if s.low then 8 else 20 do
		local a, r = i * 2.39996, 2 + (i * 2.9) % 12
		local size = 0.4 + (i * 0.31) % 0.7
		table.insert(drops, { rel = CFrame.new(math.sin(a) * r, (i * 1.7) % 7, math.cos(a) * r), size = V(size, size * 1.4, size), color = if i % 3 == 0 then rgb(238, 248, 250) else rgb(170, 212, 232) })
	end
	set.drops = s.rig(drops, { at = CFrame.new(s.at(0, -7.5, -4)) })
	s.tick(function(_, t)
		local k: number = set.k
		for i, f in set.list do
			local sway = math.sin(t * 0.9 + i * 2)
			f.rig.place(CFrame.new(s.at(f.x, 0.6 + f.high * k + sway * (0.15 + k * 0.7), f.z)) * CFrame.Angles(sway * 0.35 * k, i + t * 0.3 * k, 0.12 * sway + 0.5 * k))
		end
		floatYou(s, 5.5 * k + math.sin(t * 1.4) * 0.4 * k, 0.3 * k * math.sin(t * 0.8), 0.35 * k * math.sin(t * 1.1))
	end)
	return set
end

-- its sign: the ring of fire round a dark sun
local function coronaSign(g: any, c: any)
	g.span(0, 0.6)
	g.circle(12.4, 24, 1.5, c.hot, { layer = 1 })
	g.span(0.45, 1)
	for i = 0, 15 do
		local a = i / 16 * TAU
		local long = if i % 2 == 0 then 18.4 else 16
		g.tri(math.sin(a - 0.09) * 13.4, math.cos(a - 0.09) * 13.4, math.sin(a + 0.09) * 13.4, math.cos(a + 0.09) * 13.4, math.sin(a) * long, math.cos(a) * long, if i % 2 == 0 then c.main else c.hot, { group = "rays" })
	end
	return {
		rays = function(t: number)
			return CatchKit.turned(t * 0.25)
		end,
	}
end
local function hangSun(s: Scene)
	local mid = s.at(EYE_AT.X, EYE_AT.Y, EYE_AT.Z) + AXIS * 96
	local right = V(1, 0, 0)
	s.signAt(CFrame.fromMatrix(mid, right, -AXIS, right:Cross(-AXIS)), 2.2, false)
end

-- its arms: four, out of the water, tips curling in
local function arms(s: Scene): { any }
	local list = {}
	local skin, sucker = rgb(110, 62, 186), rgb(108, 226, 204)
	for i, p in if s.low then { { 13, 5 }, { -13, 5 } } else { { 13, 5 }, { -13, 5 }, { 9, -5 }, { -9, -5 } } do
		list[i] = s.chain({ count = 9, width = 2.6, tip = 0.3, grow = 0, colors = { skin, CatchKit.shade(skin, -0.3), skin, sucker }, curve = function(k, t)
			local curl = math.sin(t * 1.5 + k * 4 + i * 1.7) * 2.2 * k
			return s.at(p[1] * (1 + 0.5 * k - 0.9 * k ^ 4) + curl, -1 + (19 - i) * k, p[2] + curl * 0.5)
		end })
	end
	return list
end

local function cosmicOverlord(s: Scene)
	local at = s.at
	local sky = planets(s)
	local loose = floaters(s)
	local limbs = arms(s)
	hangSun(s)

	-- a drop falls... up
	begin(s)
	s.sky("sunset", 1)
	s.sound("starship", 0.45, 0.6)
	s.beats("bubble", 4, 0.3, 0.6, 0.7, 0.2)
	loose.drops.move(4, CFrame.new(at(0, 13, 0)), "smooth")
	s.cam(1.4, { from = at(-4, 2, -13), to = at(-2, 2.6, -10), look = at(0, 4, 16), lookTo = at(0, 6, 16), fov = 56 })
	if not s.beat(1.4) then
		return
	end

	-- then the boats, and you
	s.over(2.4, function(k)
		loose.k = smooth(k)
	end)
	s.after(0.25, function()
		s.act("shock", 0.5)
	end)
	s.sound("whoosh", 0.8, 0.4)
	s.sound("riser", 0.7, 0.75)
	s.cam(1.7, { from = at(-13, 5, -7), to = at(-8, 3, -9), look = at(0, 5, 18), lookTo = at(1, 9.5, 16), fov = 62, fovTo = 68, roll = 0, rollTo = 0.2 })
	if not s.beat(1.7) then
		return
	end

	-- look up: the planets move into one line, for you
	local eye = at(EYE_AT.X, EYE_AT.Y, EYE_AT.Z)
	s.sky("dusk", 1.4)
	loose.drops.move(1.2, CFrame.new(at(0, 30, -6)), "in") -- (out of the picture)
	for i = 1, 4 do
		s.after((i - 1) * 0.42, function()
			sky.come(i, 0.55)
			s.after(0.3, function()
				s.sound("impact", 0.6 + i * 0.12, 0.6 + i * 0.13)
				s.shake(0.8 + i * 0.3, 0.35)
			end)
		end)
	end
	s.shot(2.1, function(_, k)
		return CFrame.lookAt(eye, eye + AXIS) * CFrame.Angles(0, 0, mix(-0.18, 0, smooth(k))), mix(66, 58, smooth(k))
	end)
	if not s.beat(2.1) then
		return
	end

	-- total eclipse: no light, no sound
	s.quiet("starship")
	s.duck(0, 3)
	s.sky("night", 0.35)
	s.lights(0, 0.3, 0.1, 0.2)
	s.tint(rgb(60, 50, 110), 0.5, 0.25)
	s.draw(0.7)
	s.sound("thud", 0.9, 0.4)
	s.shot(0.95, function(_, k)
		return CFrame.lookAt(eye, eye + AXIS), mix(58, 55, k)
	end)
	s.after(0.45, function()
		s.sound("heartbeat", 1.5, 0.7)
	end)
	if not s.beat(0.95) then
		return
	end

	-- it rises in front of the dark sun and takes the planets for a crown
	local seat = eye + AXIS * 29
	s.tint(nil, 0, 0.5)
	s.lights(1.2, 1.5, 0.8, 0.5)
	s.sound("roar", 1, 0.7)
	s.sound("boom", 0.8, 0.7)
	s.sound("fanfare", 0.8, 0.85)
	s.shake(1.8, 1.2)
	for i, c in limbs do
		s.after(i * 0.08, function()
			c.reach(0.8, 1, "back")
		end)
	end
	s.swim(function(t)
		local k = ease("out", t / 0.95)
		return s.pose(at(0, -9, 6):Lerp(seat, k) + V(0, math.sin(t * 1.6) * 0.4, 0), V(0, 1, 0), eye), 3, 0
	end)
	s.over(1.2, function(k)
		sky.crown = k
	end)
	s.shot(1.9, function(_, k)
		return CFrame.lookAt(eye, eye + AXIS), mix(55, 60, smooth(k))
	end)
	if not s.beat(1.9) then
		return
	end
	s.swim(nil)
	s.slow(0.15, 0.05)
	s.sound("heartbeat", 1.5, 0.8)
	s.eyeShot(0.75)
	if not s.beat(0.75) then
		return
	end

	-- and then it lets go
	s.slow(1, 0.05)
	s.float(s.pose(seat, V(0, 1, 0), at(-6, 11, -40)), 4, 0.4)
	s.sky("sunset", 0.8)
	s.wipe(0.4)
	s.cam(1.5, { from = at(-9, 12, -38), to = at(-5, 11, -42), look = at(0, 10, 6), fov = 64 })
	s.after(0.25, function()
		s.sound("whoosh", 1.2, 0.7)
		s.over(0.35, function(k)
			loose.k = 1 - k * k
		end, function()
			s.act("brace", 0.08)
			s.flash(nil, 0.6, 0.35)
			s.sound("impact", 1.3)
			s.sound("boom", 1.1)
			s.sound("splash", 1.3, 0.7)
			s.shake(3.4, 0.9)
			for _, f in loose.list do
				s.splash(at(f.x, 0.6, f.z), 8)
			end
			s.wave({ color = s.colors.hot, from = 6, to = 120, seconds = 1.1, width = 3, height = 1.4 })
			s.marks(0.3, { both = true, quiet = true })
		end)
		loose.drops.move(0.35, CFrame.new(at(0, -9, 0)), "in")
	end)
	if not s.beat(1.5) then
		return
	end
	for _, c in limbs do
		c.reach(0.6, 0, "in")
	end
	s.act("stand", 0.4)
	s.dive(0.75)
	s.over(0.7, function(k)
		for _, p in sky.list do
			p.rig.fade(k)
		end
	end)
	s.cam(0.95, { from = at(-5, 11, -42), to = at(-6, 8, -33), look = at(0, 14, 4), lookTo = at(0, 4, 2), fov = 64 })
	if not s.beat(0.95) then
		return
	end
	for _, f in loose.list do
		f.rig.hide()
	end
	s.calmSea(1.5)
	s.beat(1.5)
end

local function cosmicOverlordCalm(s: Scene)
	local at = s.at
	local sky = planets(s)
	local loose = floaters(s)
	hangSun(s)
	local eye = at(EYE_AT.X, EYE_AT.Y, EYE_AT.Z)
	begin(s, 0.6)
	s.sky("sunset", 1.5)
	s.sound("starship", 0.3, 0.6)
	loose.drops.move(4, CFrame.new(at(0, 13, 0)))
	s.over(2.8, function(k)
		loose.k = 0.8 * smooth(k)
	end)
	s.cam(2.8, { from = at(-12, 7, -20), to = at(-9, 6, -20), look = at(0, 6, 14), lookTo = at(0, 8, 14), fov = 60 })
	if not s.beat(2.8) then
		return
	end
	s.sky("night", 2.5)
	for i = 1, 4 do
		s.after((i - 1) * 0.45, function()
			sky.come(i, 1.1)
			s.sound("chime", 0.5, 0.5 + i * 0.1)
		end)
	end
	s.after(1.6, function()
		s.draw(1.2)
	end)
	loose.drops.move(1.5, CFrame.new(at(0, 30, -6)))
	s.shot(6, function(_, k)
		return CFrame.lookAt(eye, eye + AXIS), mix(62, 58, k)
	end)
	if not s.beat(3) then
		return
	end
	local seat = eye + AXIS * 29
	s.swim(function(t)
		return s.pose(at(0, -9, 6):Lerp(seat, smooth(t / 1.7)), V(0, 1, 0), eye), 2, 0
	end)
	s.over(1.9, function(k)
		sky.crown = k
	end)
	s.sound("reveal", 0.7, 0.7)
	s.lights(1.2, 1.3, 1, 0.6)
	if not s.beat(3) then
		return
	end
	s.over(1.2, function(k)
		loose.k = 0.8 * (1 - smooth(k))
	end)
	loose.drops.move(1.2, CFrame.new(at(0, -9, 0)))
	s.cam(1.6, { from = at(-8, 11, -40), to = at(-6, 11, -40), look = at(0, 10, 6), fov = 62 })
	s.after(1.1, function()
		s.black(1, 0.45)
	end)
	if not s.beat(1.6) then
		return
	end
	s.wipe(0.1)
	for _, p in sky.list do
		p.rig.stop()
	end
	for _, f in loose.list do
		f.rig.hide()
	end
	s.calmSea(1.6)
	s.beat(1.6)
end

---------------------------------------------------------------------------
-- First Star
---------------------------------------------------------------------------
local SUN, FIRE = rgb(255, 214, 112), rgb(255, 142, 66)

-- its sign: light that runs out over the water in steps, like a pixel sun
local function sunSign(g: any, c: any)
	g.span(0, 0.25)
	g.circle(5.4, 16, 1.2, c.hot, { layer = 1 })
	for i = 0, 15 do
		local a = i / 16 * TAU
		local s, k = math.sin(a), math.cos(a)
		local long = if i % 2 == 0 then 3 else 2
		for j = 1, long do -- every ray gets thinner towards its end
			g.span(0.2 + j * 0.18, 0.4 + j * 0.18)
			local r0 = 3.2 + j * 3.6
			g.line(s * r0, k * r0, s * (r0 + 3), k * (r0 + 3), 2.3 - j * 0.6, if j == 1 then c.hot else c.main, { group = if i % 2 == 0 then "long" else "short" })
		end
	end
	g.span(0.8, 1)
	g.dashes(17.6, 16, 1.6, 0.8, c.pale)
	return {
		long = function(t: number)
			return CatchKit.turned(t * 0.12)
		end,
		short = function(t: number)
			return CatchKit.turned(-t * 0.12)
		end,
	}
end

-- all the other stars: two clouds of cubes, folded up in one point until it lets them out
local function firstStars(s: Scene): { any }
	local list = {}
	for n = 1, if s.low then 1 else 2 do
		local items = {}
		for i = 1, 24 do
			local a = (i * 0.7549 + n * 0.31) % 1 * 2.6 - 1.3 -- in front of you, not behind the lens
			local up = 0.12 + (i * 0.5698 + n * 0.17) % 1 * 0.95
			local far = 62 + (i * 7) % 26
			local size = 0.9 + (i * 0.43) % 1.3
			table.insert(items, { rel = CFrame.new(V(math.sin(a) * math.cos(up), math.sin(up), math.cos(a) * math.cos(up)) * far) * CFrame.Angles(0.6, 0.8, 0.6), size = V(size, size, size), color = tone(if i % 4 == 0 then SUN elseif i % 4 == 1 then rgb(190, 214, 255) else rgb(255, 250, 235)), material = NEON })
		end
		list[n] = s.rig(items, { hidden = true, scale = 0.02 })
	end
	return list
end

-- eight beams that turn round it
local function sunbeams(s: Scene): any
	local set: any = { long = 0, rays = {} }
	local n = if s.low then 5 else 8
	for i = 1, n do
		set.rays[i] = s.ray(s.at(0, 1, 0), s.at(0, 1.1, 0), { color = if i % 2 == 0 then SUN else FIRE, width = 1.6, width2 = 9, alpha = 0.5 })
	end
	s.tick(function(_, t)
		local mid: Vector3 = if s.cf then s.cf.Position else s.at(0, 1, 0)
		for i, ray in set.rays do
			local a = i / n * TAU + t * 0.25
			local way = V(math.sin(a), math.cos(a), 0.25)
			ray.set(mid + way * 3, mid + way * (3 + set.long * (if i % 2 == 0 then 1 else 0.7)))
		end
	end)
	function set.fade(seconds: number)
		for _, ray in set.rays do
			ray.fade(1, seconds)
		end
	end
	return set
end

-- as dark as it gets, and back
local function noLight(s: Scene)
	s.sky("night", 0)
	s.grey(0.9, 0)
	s.tint(rgb(8, 10, 30), 0.6, 0)
	s.lights(0, 0, 0.12, 0)
end

-- a spark comes down from very far; it keeps nearly the same size in the picture
local function spark(s: Scene, seconds: number)
	local at = s.at
	s.fly({ at(70, 170, 200), at(34, 96, 120), at(8, 34, 38), at(0, 3.4, 0) }, seconds, { ease = "smooth", lens = at(-4, 2, -16), speed = 1 })
	s.over(seconds, function(k)
		s.resize(mix(9, 1.7, smooth(k) ^ 0.7))
	end)
	s.ribbon(true, SUN, FIRE)
	for i = 0, 5 do
		s.after(seconds * i / 6, function()
			s.twinkle(s.cf.Position, mix(10, 4, i / 5))
		end)
	end
end

local HIGH = 13.5 -- where it shines

local function firstStar(s: Scene)
	local at = s.at
	local others = firstStars(s)
	local beams = sunbeams(s)
	s.signAt(s.plane, 1, false)

	-- nothing at all
	noLight(s)
	begin(s, 0.8)
	s.duck(0, 6)
	s.words("FIRST, THERE WAS NOTHING...", 1.7, { style = "type", y = 330, color = rgb(150, 160, 200) })
	s.cam(1.8, { from = at(-3, 9, -44), to = at(-2, 7, -36), look = at(0, 7, 14), fov = 58 })
	if not s.beat(1.8) then
		return
	end

	-- one spark, very far away
	spark(s, 2)
	s.sound("chime", 0.6, 1.6)
	s.sound("whoosh", 0.35, 0.35)
	s.after(0.9, function()
		s.sound("whoosh", 0.7, 0.55)
		s.sound("chime", 0.6, 1.3)
	end)
	s.shot(2.05, function(_, k)
		local eye = at(mix(-3, -4, k), 2.2, mix(-15, -13, k))
		return CFrame.lookAt(eye, s.dry(s.cf.Position)), mix(48, 58, smooth(k))
	end)
	if not s.beat(2.05) then
		return
	end

	-- it hangs over the black water, as big as your hand
	s.ribbon(false)
	local low: CFrame = s.cf
	s.swim(function(t)
		return low - V(0, 1.55 * smooth(t / 0.85), 0), 1, 0
	end)
	s.lights(0.5, 0.3, 0.5, 0.8)
	s.cam(1.1, { from = at(-2.6, 3, -8.5), to = at(-1.4, 2.4, -6), look = at(0, 2.6, 0), lookTo = at(0, 2.1, 0), fov = 44 })
	s.after(0.8, function()
		s.sound("tick", 1, 1.6)
		s.wave({ color = SUN, from = 0.6, to = 7, seconds = 0.5, height = 0.15, width = 0.3 })
	end)
	if not s.beat(1.1) then
		return
	end

	-- LIGHT
	s.flash(rgb(255, 244, 214), 0.9, 0.6)
	s.grey(0, 0.15)
	s.tint(SUN, 0.12, 0.3)
	s.lights(1.2, 1.2, 1.1, 0.2)
	s.sky("dawn", 0.3)
	s.after(0.4, function()
		s.sky("morning", 1.2)
	end)
	s.sound("impact", 1.2)
	s.sound("boom", 1)
	s.sound("bigReward", 0.6)
	s.sound("fanfare", 1)
	s.shake(2.6, 0.8)
	s.kick(14, 0.8)
	s.act("shock", 0.2)
	s.draw(0.8)
	s.marks(0.5, { from = 31, both = true, quiet = true })
	for i = 0, 2 do
		s.after(i * 0.22, function()
			s.wave({ color = if i == 1 then FIRE else SUN, from = 3, to = 130, seconds = 1.2, width = 3, height = 0.9 })
		end)
	end
	s.puff(at(0, 3, 0), 80, { color = SUN, color2 = FIRE, size = 1.5, speed = 46, life = 1.3, pull = 4 })
	local size: number = s.studs
	s.over(0.7, function(k)
		s.resize(mix(1.7, size, math.max(ease("back", k), 0)))
	end)
	local lens = at(0, 12, -44)
	s.swim(function(t)
		return s.pose(at(0, mix(1.9, HIGH, ease("out", t / 0.8)) + math.sin(t * 1.8) * 0.3, 0), V(0, 0, 0), lens), 3, 0
	end)
	s.over(1, function(k)
		beams.long = 60 * ease("out", k)
	end)
	s.cam(2, { from = at(0, 4, -15), to = at(0, 16, -43), look = at(0, 5, 0), lookTo = at(0, 9, 2), fov = 74, fovTo = 60, ease = "out" })
	if not s.beat(2) then
		return
	end

	-- a good look at it
	s.sound("chime", 0.7, 1)
	s.orbit(1.4, { at = "fish", radius = 24, radiusTo = 21, height = 1, heightTo = 0, a = -0.42, b = 0.12, fov = 50 })
	if not s.beat(1.4) then
		return
	end

	-- the first day ends, and it makes all the others
	s.sky("night", 1)
	beams.fade(0.7)
	s.tint(nil, 0, 0.5)
	s.act("stand", 0.4)
	s.cam(1.9, { from = at(0, 3.5, -24), to = at(0, 3, -29), look = at(0, 14, 0), lookTo = at(0, 24, 4), fov = 66, fovTo = 78 })
	s.after(0.6, function()
		s.sound("reveal", 1)
		s.beats("chime", 6, 0.12, 0.6, 1, 0.14)
		s.flash(SUN, 0.35, 0.3)
		s.puff(s.cf.Position, 60, { kind = "spark", color = SUN, size = 2.4, speed = 50, life = 1, pull = 0 })
		for i, sky in others do
			sky.place(CFrame.new(s.cf.Position))
			sky.show(true)
			sky.grow(0.9 + i * 0.25, 1, "out")
		end
	end)
	if not s.beat(1.9) then
		return
	end

	-- and takes its own place between them
	local from: Vector3 = s.cf.Position
	s.ribbon(true, SUN, FIRE)
	s.sound("whoosh", 0.8, 1.2)
	s.wipe(0.6)
	s.fly({ from, at(-6, 24, 10), at(-16, 62, 52) }, 0.95, { ease = "in", lens = at(0, 3, -29) })
	s.over(0.95, function(k)
		s.resize(mix(size, 3.4, smooth(k)))
	end, function()
		s.twinkle(s.cf.Position, 10)
		s.sound("chime", 0.9, 1.7)
	end)
	s.cam(1.25, { from = at(0, 3, -29), look = at(0, 24, 4), lookTo = at(-8, 32, 20), fov = 78, fovTo = 70 })
	if not s.beat(1.25) then
		return
	end
	for _, sky in others do
		sky.fade(1, 1.4)
	end
	s.calmSea(1.5, "...THEN THERE WAS LIGHT")
	s.beat(1.5)
end

local function firstStarCalm(s: Scene)
	local at = s.at
	local others = firstStars(s)
	s.signAt(s.plane, 1, false)
	noLight(s)
	begin(s, 1)
	s.words("FIRST, THERE WAS NOTHING...", 2, { y = 330, color = rgb(150, 160, 200) })
	s.cam(2.1, { from = at(-3, 8, -40), to = at(-2, 7, -37), look = at(0, 7, 14), fov = 58 })
	if not s.beat(2.1) then
		return
	end
	spark(s, 2.6)
	s.sound("chime", 0.6, 1.5)
	s.shot(2.7, function(_, k)
		return CFrame.lookAt(at(-4, 2.4, -16), s.dry(s.cf.Position)), mix(50, 56, smooth(k))
	end)
	if not s.beat(2.7) then
		return
	end
	-- the light comes slowly, like a morning
	s.ribbon(false)
	s.grey(0, 1.6)
	s.tint(nil, 0, 1.6)
	s.lights(1.15, 1.1, 1, 1.2)
	s.sky("morning", 2.4)
	s.sound("reveal", 0.7)
	s.sound("fanfare", 0.6)
	s.draw(1.8)
	s.wave({ color = SUN, from = 2, to = 60, seconds = 2.4 })
	local size: number = s.studs
	local low: Vector3 = s.cf.Position
	s.over(2, function(k)
		s.resize(mix(1.7, size, smooth(k)))
	end)
	s.swim(function(t)
		return s.pose(low:Lerp(at(0, HIGH, 0), smooth(t / 2)), V(0, 0, 0), at(0, 12, -40)), 2, 0
	end)
	s.cam(3.4, { from = at(-2, 9, -34), to = at(0, 13, -34), look = at(0, 6, 0), lookTo = at(0, 10, 0), fov = 58 })
	if not s.beat(3.4) then
		return
	end
	s.sky("night", 2)
	s.cam(2.6, { from = at(0, 5, -31), to = at(0, 4, -31), look = at(0, 14, 0), lookTo = at(0, 19, 2), fov = 68 })
	s.after(0.7, function()
		s.sound("chime", 0.7, 1)
		for _, sky in others do
			sky.place(CFrame.new(s.cf.Position))
			sky.show(true)
			sky.grow(1.7, 1, "smooth")
		end
	end)
	if not s.beat(2.6) then
		return
	end
	s.black(1, 0.45)
	if not s.beat(0.5) then
		return
	end
	s.wipe(0.1)
	for _, sky in others do
		sky.stop()
	end
	s.calmSea(1.7, "...THEN THERE WAS LIGHT")
	s.beat(1.7)
end

---------------------------------------------------------------------------
return {
	["The Sleepwalker"] = {
		words = "SHHH... LET IT SLEEP",
		colors = { main = rgb(150, 122, 250), hot = rgb(255, 216, 120), cool = rgb(110, 140, 224), pale = rgb(224, 214, 250) },
		length = 19,
		sigil = footprints,
		film = sleepwalker,
		calm = sleepwalkerCalm,
	},
	["Endless Serpent"] = {
		words = "NO BEGINNING, NO END...",
		colors = { main = VIOLET, hot = GOLD, cool = rgb(190, 176, 250) },
		length = 21,
		sigil = endlessSign,
		film = endlessSerpent,
		calm = endlessSerpentCalm,
	},
	["Ancient One"] = {
		words = "ONE BLINK... 1,000 YEARS",
		sky = "golden",
		colors = { main = rgb(96, 176, 118), hot = RUNE },
		length = 19,
		sigil = shellSign,
		film = ancientOne,
		calm = ancientOneCalm,
	},
	["Egg-Keeper Dragon"] = {
		words = "SHE CHOSE YOU...",
		colors = { main = rgb(82, 190, 132), hot = EGG, cool = YOLK },
		length = 13,
		sigil = eggSign,
		film = eggKeeper,
		calm = eggKeeperCalm,
	},
	["Cosmic Overlord"] = {
		words = "EVEN PLANETS OBEY IT...",
		sky = "sunset",
		colors = { main = rgb(150, 92, 232), hot = rgb(255, 200, 92), cool = rgb(108, 226, 204) },
		length = 14.5,
		sigil = coronaSign,
		film = cosmicOverlord,
		calm = cosmicOverlordCalm,
	},
	["First Star"] = {
		words = "...THEN THERE WAS LIGHT",
		sky = "night",
		colors = { main = FIRE, hot = SUN, cool = rgb(255, 176, 120) },
		length = 14,
		sigil = sunSign,
		film = firstStar,
		calm = firstStarCalm,
	},
}
