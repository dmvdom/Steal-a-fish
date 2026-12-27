-- Films for the special Secrets, first half: Megalodon, Crystal Whale, Eye of the Void, The Dreamer, Abyssal
-- Titan, Rainbow Leviathan and Chronosail. Each one is its own little story with its own shots; the tools
-- (`s`) are explained at the top of client/CatchKit. client/RareCatch plays them.
--   Megalodon          you on a raft, a fin round you, a shadow under you, the jaws close over the camera
--   Crystal Whale      the sea freezes, cracks, and the whale hangs in the air in three rings of ice bells
--   Eye of the Void    you blink, and every time you open your eyes something is closer
--   The Dreamer        three sheep, you nod off, and the world turns upside down
--   Abyssal Titan      two small lights in the deep... and it was under the whole ring all the time
--   Rainbow Leviathan  a grey day, seven ribbons bring the colours back and become one dragon
--   Chronosail         time stops, the moon-tide clock runs backwards, a day goes by, and it never happened
local CatchKit = require(script.Parent.Parent.CatchKit)

type Scene = CatchKit.Scene

local V = Vector3.new
local rgb = Color3.fromRGB
local mix, smooth, ease, shade = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.shade
local UP = Vector3.yAxis
local LEFT = Vector3.xAxis -- (of the picture)
local TAU = math.pi * 2
local NEON = Enum.Material.Neon

---------------------------------------------------------------------------
-- Helpers for more than one film
---------------------------------------------------------------------------
-- a field of view that shows as much from side to side on a tall phone; for cameras that can't step back
local function lens(s: Scene, fov: number, most: number?): number
	return math.deg(2 * math.atan(math.tan(math.rad(fov / 2)) * s.fit(most or 1.5)))
end

-- lies flat, its picture side up: `ahead` = where the left of the picture points
local function lying(pos: Vector3, ahead: Vector3?): CFrame
	local x = ahead or LEFT
	return CFrame.fromMatrix(pos, x, -UP:Cross(x), -UP)
end

-- stands upright, the left of the picture towards `ahead`
local function heading(pos: Vector3, ahead: Vector3): CFrame
	return CFrame.fromMatrix(pos, ahead, UP, ahead:Cross(UP))
end

-- where something points that goes clockwise round the ring, at this angle
local function roundway(a: number): Vector3
	return V(-math.cos(a), 0, -math.sin(a))
end

-- you, anywhere, looking at the camera side
local function putYou(s: Scene, pos: Vector3)
	s.show.actor.place(CFrame.new(pos))
end

-- the start of a film without the line of light: you just stand there
local function begin(s: Scene, seconds: number?)
	s.hideFish()
	s.stand()
	s.act("stand", 0)
	s.open(seconds)
end

-- The whole fish from beside it, well lit. o: a, b = angle from straight beside it (+ = towards its nose, or
-- its right for ones with a face), far, farTo = distance in fish lengths, up, upTo = height in lengths, fov, ease
local function portrait(s: Scene, seconds: number, o: any)
	local f = s.parts()
	local function level(v: Vector3): Vector3
		local flat = v * V(1, 0, 1)
		return if flat.Magnitude > 0.05 then flat.Unit else -Vector3.zAxis
	end
	local out, ahead = level(f.out), level(f.flank)
	local fit = s.fit(if s.kind == "front" then 1.5 else 2)
	s.shot(seconds, function(_, k)
		local e = ease(o.ease, k)
		local mid: Vector3 = if s.cf then s.cf.Position else f.mid
		local a = mix(o.a or 0, o.b or o.a or 0, e)
		local d = s.length * mix(o.far or 1, o.farTo or o.far or 1, e)
		local pos = mid + (out * math.cos(a) + ahead * math.sin(a)) * d * fit + UP * d * mix(o.up or 0.1, o.upTo or o.up or 0.1, e)
		return CFrame.lookAt(s.dry(pos), mid) * CFrame.Angles(0, 0, mix(o.roll or 0, o.rollTo or o.roll or 0, e)), o.fov or 52
	end)
end

-- straight down on the ring from `from` to `to` studs high (that much higher on tall phones)
local function bird(s: Scene, seconds: number, from: number, to: number, o: any?)
	local opts = o or {}
	local fit = s.fit(opts.fit or 1.9)
	s.shot(seconds, function(_, k)
		local e = ease(opts.ease, k)
		local a = mix(opts.a or 0, opts.b or opts.a or 0, e)
		local x, z = opts.x or 0, opts.z or 0
		return CFrame.lookAt(s.at(x, mix(from, to, e) * fit, z), s.at(x, 0, z), V(math.sin(a), 0, math.cos(a))), opts.fov or 55
	end)
end

---------------------------------------------------------------------------
-- MEGALODON: a sunny day on a raft
---------------------------------------------------------------------------
local FIN_KEY = { m = rgb(78, 86, 108), d = rgb(52, 58, 78), h = rgb(255, 92, 54) }
local FIN = {
	".....md.",
	"....mmd.",
	"...mmhd.",
	"..mmhmd.",
	".mmmmhd.",
	".mmmmmmd",
	"mmmmmmmd",
}
local TAIL = { "..md", ".mmd", "mmmd" }
local SHADOW = {
	".......mm.........",
	"......mmm......m..",
	"..mmmmmmmmmm..mm..",
	"mmmmmmmmmmmmmmmm..",
	"mmmmmmmmmmmmmmmm..",
	"..mmmmmmmmmm..mm..",
	"......mmm......m..",
	".......mm.........",
}
local RAFT = {
	{ -2.4, 1, 0, 1.5, 0.6, 7.4, rgb(184, 132, 84) },
	{ -0.8, 1, 0, 1.5, 0.6, 7, rgb(152, 104, 64) },
	{ 0.8, 1, 0, 1.5, 0.6, 7.6, rgb(184, 132, 84) },
	{ 2.4, 1, 0, 1.5, 0.6, 7.1, rgb(164, 114, 72) },
	{ 0, 0.4, -2.4, 7, 0.6, 0.9, rgb(116, 76, 48) },
	{ 0, 0.4, 2.4, 7, 0.6, 0.9, rgb(116, 76, 48) },
	{ 2.6, 2, 2.8, 0.5, 1.4, 0.5, rgb(116, 76, 48) },
	{ 2.6, 3, 2.8, 0.9, 0.7, 0.9, rgb(240, 176, 84), true },
}
local DECK = 1.7 -- how high you stand on it

-- the sign: a mouth full of teeth round the raft, that closes
local function mouthSign(g: any, c: any)
	local n = if g.low then 10 else 14
	g.span(0, 0.5)
	g.circle(18, 26, 1.5, c.hot)
	g.span(0.2, 0.9)
	local move = {}
	for i = 0, n - 1 do
		local a = (i + 0.5) / n * TAU
		local x, y = math.sin(a), math.cos(a)
		local o = { group = "tooth" .. i, layer = 1 }
		for step = 0, 2 do -- three steps to a point
			local r = 17.2 - step * 2
			g.line(x * r, y * r, x * (r - 2.1), y * (r - 2.1), 4.6 - step * 1.6, if step == 0 then CatchKit.PEARL:Lerp(c.hot, 0.3) else CatchKit.PEARL, o)
		end
		move[o.group] = function(t: number)
			local shut = 7 * ease("in", (t - 1) / 0.8)
			return CFrame.new(x * shut, 0, -y * shut)
		end
	end
	return move
end

-- one row of teeth on its gum, a bit bent like a mouth
local function jaw(s: Scene, upper: boolean): any
	local way = if upper then -1 else 1
	local bone, old, gum, lip = rgb(244, 236, 214), rgb(214, 200, 168), rgb(168, 44, 52), rgb(58, 62, 80)
	local list: { any } = {}
	for i = -3, 3 do
		local x = i * 2.5 + (if upper then 1.25 else 0)
		local z = -(x / 8) ^ 2 * 2.6
		local long = 3.6 - math.abs(i) * 0.3
		table.insert(list, { x, way * long * 0.3, z, 2, long * 0.6, 1.5, if i % 2 == 0 then bone else old })
		table.insert(list, { x, way * long * 0.78, z, 1, long * 0.44, 0.9, bone })
	end
	table.insert(list, { 0, -way * 0.9, 0.2, 10, 1.8, 2.4, gum })
	table.insert(list, { 7.4, -way * 0.9, -1.8, 5, 1.8, 2.4, gum })
	table.insert(list, { -7.4, -way * 0.9, -1.8, 5, 1.8, 2.4, gum })
	table.insert(list, { 0, -way * 3.6, 0, 22, 3.6, 3.4, lip })
	return s.voxels(list, { hidden = true })
end

-- the raft with you on it, and what swims round it: fin.a = where, fin.r = how far, fin.w = how fast
local function megStage(s: Scene): any
	local at = s.at
	local p: any = { a = math.pi - 1.6, r = 11, w = 1.6, down = 0 }
	p.raft = s.voxels(RAFT, { foot = true, at = CFrame.new(at(0, 0.45, 0)) })
	p.fin = s.voxels(FIN, { key = FIN_KEY, neon = "h", cell = 0.75, foot = true })
	p.tail = s.voxels(TAIL, { key = FIN_KEY, cell = 0.7, foot = true })
	p.shadow = s.voxels(SHADOW, { key = { m = rgb(20, 44, 66) }, cell = 1.4, depth = 0.1, hidden = true })
	local wakeAt = 0
	p.stop = s.tick(function(dt, t)
		p.a += p.w * dt
		p.fin.place(heading(s.round(p.a, p.r, 0.2 - p.down), roundway(p.a)))
		p.tail.place(heading(s.round(p.a - 11 / p.r, p.r, 0.1 - p.down), roundway(p.a - 11 / p.r)))
		p.shadow.place(lying(s.round(p.a - 3 / p.r, p.r, 0.12), roundway(p.a - 3 / p.r)))
		if t > wakeAt and p.down < 1 then
			wakeAt = t + 0.12
			s.puff(s.round(p.a + 0.1, p.r, 0.9), 5, { color = rgb(236, 246, 250), size = 0.7, speed = 6, life = 0.6 })
		end
	end)
	s.hideFish()
	putYou(s, at(0, DECK, 0))
	s.act("stand", 0)
	s.signAt(s.plane, 1, false)
	return p
end

-- the last picture: it is still there, right behind you
local function finBehind(s: Scene, seconds: number)
	local fin = s.voxels(FIN, { key = FIN_KEY, neon = "h", cell = 0.75, foot = true })
	s.over(seconds, function(k)
		fin.place(heading(s.at(mix(13, -9, k), 0.3 - 3 * (1 - smooth(k * 4)), 32), -LEFT))
	end)
end

local MEG_LEAP = { V(11, -11, 5), V(7, 20, 3), V(-5, 14, -3) }
local function megLeap(s: Scene): { Vector3 }
	local list = {}
	for i, p in MEG_LEAP do
		list[i] = s.at(p.X, p.Y, p.Z)
	end
	return list
end

local function megalodonHunt(s: Scene): any
	local at = s.at
	local p = megStage(s)
	s.open(0.4)
	-- a quiet sunny day, you on your raft, and something passes the lens
	s.cam(1.8, { from = at(-6, 3.4, -17), to = at(-4.5, 3, -16.4), look = at(0, 3.6, 0), fov = lens(s, 56), fit = false, sway = 0.7 })
	-- two notes, faster and faster
	for i, t in { 0.25, 0.85, 1.35, 1.8, 2.2, 2.55, 2.85, 3.1, 3.32, 3.5 } do
		s.after(t, function()
			s.sound("thud", 0.7 + i * 0.05, if i % 2 == 0 then 0.62 else 0.5)
		end)
	end
	s.after(0.8, function()
		s.sound("whoosh", 0.7, 0.55)
	end)
	if not s.beat(1.8) then
		return nil
	end
	-- from above: how long it really is, and the mouth in the water
	p.shadow.show(true)
	p.a = 0.4
	s.over(1.9, function(k)
		p.w = mix(1.7, 3.8, k)
		p.r = mix(13, 8.5, smooth(k))
	end)
	s.draw(1.1)
	s.sound("rumble", 0.8)
	bird(s, 1.9, 45, 38, { a = -0.15, b = 0.25 })
	if not s.beat(1.9) then
		return nil
	end
	-- it is gone. Nothing moves... only the shadow under you gets bigger
	s.wipe(0.12)
	s.quiet("rumble")
	p.stop()
	p.fin.stop()
	p.tail.stop()
	p.upper, p.lower = jaw(s, true), jaw(s, false)
	s.sky("sunset", 1)
	p.shadow.scale(0.12)
	p.shadow.place(lying(at(0, 0.12, 0)))
	s.after(0.25, function()
		p.shadow.grow(0.95, 1.9, "in")
	end)
	s.sound("bubble", 0.5, 0.6)
	s.cam(1.25, { from = at(7, 19, -15), to = at(5, 17, -13), look = at(0, 1.5, 0), fov = lens(s, 50), fit = false })
	return if s.beat(1.25) then p else nil
end

local function megalodonFilm(s: Scene)
	local at = s.at
	local p = megalodonHunt(s)
	if not p then
		return
	end
	-- the gates: you see yourself between its teeth
	local low, high = CFrame.new(at(0, -8, -5)), CFrame.new(at(0, 20, -5))
	p.lower.place(low)
	p.upper.place(high)
	p.lower.show(true)
	p.upper.show(true)
	p.lower.move(0.45, CFrame.new(at(0, -0.8, -5)), "out")
	p.upper.move(0.45, CFrame.new(at(0, 9.8, -5)), "out")
	s.act("shock", 0.15)
	s.sound("splash", 1.2, 0.7)
	s.sound("roar", 0.8, 0.8)
	s.tint(rgb(255, 130, 120), 0.35, 0.2)
	s.shake(0.8, 1)
	s.cam(1.15, { from = at(0, 4.6, -13.5), to = at(0, 4.5, -11.4), look = at(0, 4.2, 0), fov = 74, fit = false })
	s.after(0.92, function()
		p.lower.move(0.14, CFrame.new(at(0, 1.5, -5)), "in")
		p.upper.move(0.14, CFrame.new(at(0, 7, -5)), "in")
	end)
	s.after(1.06, function()
		s.sound("impact", 1.2)
		s.sound("crack3", 1, 0.7)
		s.black(1, 0.05)
	end)
	if not s.beat(1.5) then
		return
	end
	-- out of the dark: the raft flies to pieces and up it comes
	p.lower.stop()
	p.upper.stop()
	p.shadow.stop()
	s.stand()
	s.act("shock", 0)
	s.sky("golden", 0)
	s.tint(nil, 0, 0)
	s.black(0, 0.08)
	p.raft.place(CFrame.new(at(2, 4, 1)) * CFrame.Angles(0.5, 0.4, 0.6))
	p.raft.burst(1.1, 17)
	s.leap(0.75, megLeap(s))
	s.splash(at(9, 0.6, 5), 9)
	s.wave({ from = 3, to = 80, seconds = 0.9, width = 3 })
	s.sound("boom", 1.1)
	s.sound("splash", 1.3, 0.8)
	s.shake(3, 0.8)
	s.kick(12, 0.6)
	s.shot(0.7, function(_, k)
		return CFrame.lookAt(at(-11, 3, -13), at(6, 5, 2):Lerp(s.cf.Position, smooth(k * 1.8))) * CFrame.Angles(0, 0, 0.1), lens(s, 80, 1.3)
	end)
	s.after(0.5, function()
		s.slow(0.1, 0.15)
	end)
	if not s.beat(0.7) then
		return
	end
	-- the king himself, slow, in the last sun
	s.lights(1.35, 1.5, nil, 0.2)
	s.sound("whoosh", 0.8, 0.45)
	s.beats("heartbeat", 3, 0.55, 1.1, 0.8)
	portrait(s, 1.6, { a = -0.55, b = 0.45, far = 1.15, farTo = 0.98, up = -0.05, upTo = 0.12 })
	if not s.beat(1.6) then
		return
	end
	s.swim(nil)
	s.slow(0)
	s.eyeShot(0.85)
	if not s.beat(0.85) then
		return
	end
	-- and now it wants the camera
	s.slow(1, 0.05)
	s.lights(1, 1, nil, 0.3)
	s.fly({ s.cf.Position, at(1, 12.5, 4), at(-2, 9, -11), at(-2.5, 10, -36) }, 0.95, { ease = "in", speed = 9 })
	s.sound("roar", 1.2)
	s.shake(1.2, 1)
	s.cam(0.95, { from = at(-2, 3.4, -17.5), look = at(-0.5, 9.5, 0), fov = lens(s, 74), fit = false, sway = 1.5 })
	s.after(0.78, function()
		s.sound("whoosh", 1.4, 0.6)
		s.shake(3.5, 0.5)
		s.splash(at(-3, 0.6, -10), 6)
	end)
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.8)
	finBehind(s, 1.8)
	s.beat(1.8)
end

local function megalodonCalm(s: Scene)
	local at = s.at
	local p = megStage(s)
	s.open(0.6)
	p.w = 0.9
	p.a = math.pi - 1.4
	s.cam(2.6, { from = at(-6, 3.6, -17), look = at(0, 3.6, 0), fov = lens(s, 60), fit = false })
	s.beats("heartbeat", 4, 0.8, 0.8, 0.8)
	if not s.beat(2.6) then
		return
	end
	p.shadow.show(true)
	s.draw(1.6)
	bird(s, 2.4, 46, 42)
	if not s.beat(2.4) then
		return
	end
	s.wipe(0.5)
	p.stop()
	p.fin.stop()
	p.tail.stop()
	p.raft.stop()
	s.stand()
	s.act("shock", 0.4)
	s.sky("golden", 1.5)
	p.shadow.fade(1, 0.4)
	s.leap(1.6, megLeap(s))
	s.splash(at(9, 0.6, 5), 5)
	s.sound("splash", 0.9, 0.8)
	s.cam(1.7, { from = at(-6, 10, -40), look = at(0, 9, 0), fov = 62 })
	if not s.beat(1.7) then
		return
	end
	s.float(s.cf, 2)
	s.lights(1.25, 1.3, nil, 0.6)
	s.sound("reveal", 0.7, 0.8)
	portrait(s, 2.8, { a = -0.25, b = 0.25, far = 1.1, up = 0.05 })
	if not s.beat(2.8) then
		return
	end
	s.dive(1)
	s.cam(1.1, { from = at(-6, 10, -40), look = at(0, 7, 0), fov = 62 })
	if not s.beat(1.1) then
		return
	end
	s.calmSea(2)
	finBehind(s, 2)
	s.beat(2)
end

---------------------------------------------------------------------------
-- CRYSTAL WHALE: the frozen sea and its bells
---------------------------------------------------------------------------
local ICE = { rgb(224, 244, 250), rgb(160, 212, 240), rgb(104, 164, 224) }
local SPIKE = {
	{ 0, 2.2, 0, 1.3, 4.4, 1.3, ICE[2] },
	{ 1.1, 1.3, 0.2, 1, 2.6, 1, ICE[1] },
	{ -0.9, 0.9, -0.5, 0.9, 1.8, 0.9, ICE[3] },
}
local BELLS = { 1, 1.125, 1.25, 1.5, 1.667, 2, 1.667, 2.25 } -- a small tune

-- the sign: one snowflake as big as the ring, drawn on a sheet of ice (the plate is ice blue in this film)
local function snowflake(g: any, c: any)
	local white, deep = CatchKit.PEARL, c.cool
	g.span(0, 0.3)
	g.circle(18.3, 26, 0.7, white)
	for arm = 0, 5 do
		local a = arm / 6 * TAU
		local x, y = math.sin(a), math.cos(a)
		g.span(0.2 + arm * 0.05, 0.75 + arm * 0.05)
		g.line(x * 2, y * 2, x * 16.6, y * 16.6, 0.9, white, { layer = 1 })
		for i, r in { 6, 10, 13.6 } do
			local long = 4.4 - i * 0.8
			for side = -1, 1, 2 do
				local b = a + side * 0.95
				g.line(x * r, y * r, x * r + math.sin(b) * long, y * r + math.cos(b) * long, 0.7, if i == 2 then deep else white, { layer = 1 })
			end
		end
	end
	g.span(0.5, 0.9)
	g.circle(3.4, 6, 0.7, deep, { layer = 2 })
	return {}
end

-- The pieces of the frozen sea: flat on the water first (k = 0), then three turning rings round the whale
-- (k = 1), then they fly off (out > 0).
local function iceBells(s: Scene, mid: Vector3, axis: Vector3): any
	local bells: any = { k = -1, out = 0, list = {}, spin = 0.45 }
	local e1 = axis:Cross(UP).Unit
	local e2 = e1:Cross(axis)
	local n = if s.low then 21 else 48
	local OFF, WIDE = { -6.5, 0.5, 7.5 }, { 9.5, 12.5, 8.5 }
	for i = 1, n do
		table.insert(s.jobs, function()
			local big = 0.9 + (i * 0.37) % 0.9
			local p = s.take(V(big, big * (1.2 + (i * 0.61) % 0.9), big * 0.8), ICE[i % 3 + 1], nil, if i % 4 == 0 then 0.25 else 0)
			if p then
				table.insert(bells.list, { p = p, i = i, a0 = i * 2.39996, r0 = 2.5 + (i * 5.3) % 15, ring = i % 3 + 1, b = (i // 3) / math.floor(n / 3) * TAU, late = (i * 0.29) % 0.35 })
			end
		end)
	end
	local parts: { BasePart }, places: { CFrame } = {}, {}
	s.tick(function(_, t)
		if bells.k < 0 then
			return
		end
		for n2, q in bells.list do
			local flat = s.round(q.a0, q.r0, 0.6)
			local way = if q.ring == 2 then -1 else 1
			local b = q.b + t * bells.spin * way
			local home = mid + axis * OFF[q.ring] + (e1 * math.cos(b) + e2 * math.sin(b)) * WIDE[q.ring]
			local k = ease("out", (bells.k - q.late) / (1 - q.late))
			local pos = flat:Lerp(home, k)
			-- the camera is close: what is in front of the whale waits somewhere else
			if bells.clear and (home - mid):Dot(bells.clear) > 3.5 then
				parts[n2], places[n2] = q.p, CFrame.new(0, -260, -62)
				continue
			end
			if bells.out > 0 then
				pos += (home - mid).Unit * 60 * bells.out ^ 2 + UP * 14 * bells.out
			end
			parts[n2] = q.p
			places[n2] = CFrame.new(s.dry(pos)) * CFrame.Angles(b * 2 + t * 0.6 * way, q.b * 3, (1 - k) * 6)
		end
		workspace:BulkMoveTo(parts, places, Enum.BulkMoveMode.FireCFrameChanged)
	end)
	-- one of them rings: a note, a glint, and it glows for a moment
	function bells.ring(i: number, note: number)
		local q = bells.list[i]
		if not q then
			return
		end
		local was = q.p.Color
		q.p.Material, q.p.Color = NEON, CatchKit.PEARL
		s.twinkle(q.p.Position, 5)
		s.sound("chime", 0.8, note)
		s.after(0.45, function()
			q.p.Material, q.p.Color = Enum.Material.SmoothPlastic, was
		end)
	end
	function bells.off()
		s.over(1.2, function(k)
			bells.out = k
		end)
		s.over(1.2, function(k)
			for _, q in bells.list do
				q.p.Transparency = math.max(q.p.Transparency, k ^ 3)
			end
		end)
	end
	return bells
end

local function whaleStage(s: Scene): any
	local at = s.at
	local p: any = { mid = at(1, 15.5, 3), way = V(0.5, 0.84, -0.2).Unit, spikes = {}, cracks = {} }
	begin(s, 0.6)
	for i, a in if s.low then { 0.6, -0.6, 1.3, -1.3 } else { 0.55, -0.55, 1.15, -1.15, 1.9, -1.9, 3.1 } do
		p.spikes[i] = s.voxels(SPIKE, { foot = true, scale = 0.02, cell = 0.8 + (i * 0.37) % 0.5, at = CFrame.new(s.round(a, 17.2, 0.5)) * CFrame.Angles(0.12, a * 2, 0.1) })
	end
	-- cracks that run over the ice, the first one straight to your feet
	for i = 0, if s.low then 2 else 4 do
		p.cracks[i + 1] = s.chain({ count = if i == 0 then 9 else 7, width = 0.45, tip = 0.5, grow = 0, colors = { rgb(38, 78, 128), rgb(52, 98, 150) }, curve = function(k)
			local a = i * 1.27 + (math.noise(k * 6 + i * 9, 0.5) * 0.5) * math.min(1, (1 - k) * 4)
			return s.round(a, 1 + k * 17.5, 1)
		end })
	end
	p.bells = iceBells(s, p.mid, p.way)
	-- it comes up slanting, and then it simply stays up there
	function p.breach(seconds: number)
		local eye = at(0, 9, -30)
		s.swim(function(t)
			local k = ease("out", t / seconds)
			local pos = p.mid - p.way * 30 * (1 - k) + V(0, math.sin(t * 1.3) * 0.4 * k, 0)
			return s.pose(pos, p.way, eye), mix(8, 2.2, k)
		end)
		p.bells.k = 0
		s.over(seconds * 1.3, function(k)
			p.bells.k = k
		end)
	end
	-- curtains of light in the sky behind it
	function p.aurora()
		for i, c in { rgb(110, 230, 170), rgb(96, 190, 235), rgb(170, 130, 240), rgb(110, 230, 190), rgb(120, 160, 240) } do
			local x = (i - 3) * 24
			local ray = s.ray(at(x, 16, 70), at(x + 12, 74, 74), { color = c, width = 14, width2 = 26, alpha = 1 })
			ray.fade(0.62, 0.8)
			s.tick(function(_, t)
				local w = math.sin(t * 0.5 + i) * 7
				ray.set(at(x + w, 16, 70), at(x + 12 - w, 74, 74))
			end)
		end
	end
	return p
end

local function whaleFilm(s: Scene)
	local at = s.at
	local p = whaleStage(s)
	-- it starts to snow, and the sea freezes towards you
	s.weather("snow", { much = 1.4 })
	s.draw(3.6)
	s.sound("whoosh", 0.4, 0.5)
	for i, spike in p.spikes do
		s.after(0.35 + i * 0.2, function()
			spike.grow(0.5, 1, "back")
			s.sound("chime", 0.45, 0.7 + i * 0.13)
		end)
	end
	s.cam(1.9, { path = { at(9, 3.4, -17), at(4, 3, -8), at(-3.5, 4.6, 7) }, look = at(0, 2.5, 8), lookTo = "you", fov = lens(s, 66), fit = false })
	if not s.beat(1.9) then
		return
	end
	s.orbit(1.7, { at = at(0, 0, 0), radius = 24, radiusTo = 15, height = 27, heightTo = 32, a = -0.9, b = 0.3, fov = lens(s, 60, 1.35) })
	s.sky("night", 1.6)
	if not s.beat(1.7) then
		return
	end
	-- quiet. One crack... another... they come to you
	s.quiet("chime")
	s.cam(1.6, { from = at(2.5, 2.4, -7), to = at(1.6, 2.2, -5), look = at(0, 3.2, 24), fov = lens(s, 48), fovTo = lens(s, 40), fit = false })
	for i, t in { 0.3, 0.8, 1.2 } do
		s.after(t, function()
			s.sound("crack" .. i, 0.7 + i * 0.15)
			s.shake(0.3 * i, 0.25)
			p.cracks[1].reach(0.12, i / 3)
			if i > 1 then
				p.cracks[i].reach(0.16, 1)
			end
			if i == 3 then
				s.act("shock", 0.15)
				for n = 4, #p.cracks do
					p.cracks[n].reach(0.12, 1)
				end
			end
		end)
	end
	if not s.beat(1.6) then
		return
	end
	-- the breach
	s.wipe(0.06)
	for _, crack in p.cracks do
		crack.stop()
	end
	for _, spike in p.spikes do
		spike.burst(1, 10)
	end
	p.breach(0.85)
	s.sound("impact", 1.1)
	s.sound("crack3", 1.2, 0.6)
	s.sound("splash", 1.2, 0.8)
	s.flash(s.paint.hot, 0.6, 0.3)
	s.shake(3, 0.8)
	s.splash(at(-5, 0.6, 4), 9)
	s.wave({ color = s.colors.hot, to = 90, seconds = 1, width = 3 })
	p.aurora()
	s.shot(0.9, function(_, k)
		return CFrame.lookAt(at(-9, 3, -15), at(-3, 5, 4):Lerp(p.mid, smooth(k * 1.6))) * CFrame.Angles(0, 0, -0.08), lens(s, 82, 1.35)
	end)
	if not s.beat(0.9) then
		return
	end
	-- it hangs there, and the ice rings round it
	s.duck(0, 6)
	s.lights(1.3, 1.6, nil, 0.3)
	for i, note in BELLS do
		s.after(0.1 + i * 0.27, function()
			p.bells.ring((i * 5) % math.max(#p.bells.list, 1) + 1, note)
		end)
	end
	s.orbit(2.6, { at = p.mid, radius = 31, radiusTo = 27, height = -6, heightTo = -1, a = -0.75, b = 0.4, fov = 60 })
	if not s.beat(2.6) then
		return
	end
	-- along its side to its eye
	p.bells.clear = s.parts().out
	portrait(s, 1.3, { a = -0.5, b = 0.25, far = 1.18, farTo = 1.05, up = 0, upTo = 0.05 })
	s.sound("chime", 0.8, 1.5)
	if not s.beat(1.3) then
		return
	end
	s.swim(nil)
	s.eyeShot(0.85)
	if not s.beat(0.85) then
		return
	end
	-- the last note is the biggest; it swims up into the lights
	p.bells.clear = nil
	p.bells.off()
	s.sound("reveal", 1.1)
	s.sound("levelUp", 0.7)
	s.wave({ at = p.mid, color = s.colors.hot, from = 4, to = 70, seconds = 0.9 })
	s.puff(p.mid, 80, { kind = "spark", size = 2.4, speed = 34, life = 1.4, pull = 4, reach = 14, color = s.paint.hot })
	s.fly({ s.cf.Position, p.mid + p.way * 8, at(12, 44, 10), at(8, 90, 34) }, 1.35, { ease = "in", speed = 8 })
	s.ribbon(true)
	s.cam(1.35, { from = at(-4, 3.4, -16), to = at(-3, 3.2, -14), look = p.mid, lookTo = at(9, 40, 14), fov = lens(s, 72), fit = false })
	if not s.beat(1.35) then
		return
	end
	s.calmSea(1.6)
	s.beat(1.6)
end

local function whaleCalm(s: Scene)
	local at = s.at
	local p = whaleStage(s)
	s.weather("snow")
	s.draw(3)
	s.sky("night", 3)
	for i, spike in p.spikes do
		s.after(0.4 + i * 0.25, function()
			spike.grow(1, 1)
		end)
	end
	s.cam(2.6, { from = at(5, 4, -16), to = at(3, 4.4, -12), look = "you", fov = lens(s, 60), fit = false })
	if not s.beat(2.6) then
		return
	end
	s.wipe(1)
	for _, spike in p.spikes do
		spike.fade(1, 0.8)
	end
	p.breach(1.8)
	p.aurora()
	s.act("shock", 0.5)
	s.sound("splash", 0.7, 0.8)
	s.sound("reveal", 0.7)
	s.cam(2.2, { from = at(-3, 9.5, -34), look = p.mid, fov = 64 })
	if not s.beat(2.2) then
		return
	end
	for i, note in BELLS do
		s.after(0.1 + i * 0.36, function()
			p.bells.ring((i * 5) % math.max(#p.bells.list, 1) + 1, note)
		end)
	end
	s.orbit(3.3, { at = p.mid, radius = 31, height = -4, a = -0.25, b = 0.2, fov = 62 })
	if not s.beat(3.3) then
		return
	end
	p.bells.clear = s.parts().out
	portrait(s, 2, { a = -0.1, b = 0.15, far = 1.1 })
	if not s.beat(2) then
		return
	end
	p.bells.clear = nil
	p.bells.off()
	s.fly({ s.cf.Position, p.mid + p.way * 8, at(12, 44, 10), at(8, 90, 34) }, 1.8, { ease = "in" })
	s.cam(1.6, { from = at(-3, 9.5, -36), look = p.mid, lookTo = at(3, 24, 6), fov = 66 })
	if not s.beat(1.6) then
		return
	end
	s.calmSea(1.8)
	s.beat(1.8)
end

---------------------------------------------------------------------------
-- EYE OF THE VOID: every blink it is closer
---------------------------------------------------------------------------
local MOON = {
	"..ppp..",
	".ppppd.",
	"pppdppp",
	"ppppppp",
	"pdppppd",
	".ppppd.",
	"..ppd..",
}
local BOAT = {
	{ 0, 0.5, 0, 6.4, 1, 2, rgb(170, 96, 72) },
	{ 0, 1.3, -1.2, 7.6, 0.8, 0.6, rgb(206, 128, 90) },
	{ 0, 1.3, 1.2, 7.6, 0.8, 0.6, rgb(206, 128, 90) },
	{ 3.7, 1.4, 0, 0.7, 1, 1.8, rgb(206, 128, 90) },
	{ -3.7, 1.4, 0, 0.7, 1, 1.8, rgb(206, 128, 90) },
	{ -0.6, 1.4, 0, 1, 0.3, 2, rgb(240, 214, 160) },
}

-- the sign: five arms of light that turn into the pupil. It stands behind the eye in the sky.
local function voidSign(g: any, c: any)
	local tones = { c.main, c.hot, c.cool, c.main, c.cool }
	for arm = 0, 4 do
		g.span(arm * 0.06, 0.7 + arm * 0.06)
		g.curve(function(k)
			local a = arm / 5 * TAU + k * 2.3
			local r = 18.2 - 8.4 * k
			return math.sin(a) * r, math.cos(a) * r
		end, 12, function(k)
			return 0.35 + 1.5 * k
		end, tones[arm + 1], { group = "arms" })
	end
	g.span(0.7, 1)
	g.dashes(18, 12, 1.6, 0.5, c.hot, { group = "rim" })
	return {
		arms = function(t, spin)
			return CatchKit.turned(-t * 0.5 - spin * 0.9)
		end,
		rim = function(t)
			return CatchKit.turned(t * 0.3)
		end,
	}
end

local function voidStage(s: Scene): any
	local at = s.at
	local p: any = { eye = at(0, 25, 47), size = 42, u = -1, things = {} }
	p.boat = s.voxels(BOAT, { foot = true, at = CFrame.new(at(12, 0.4, -6)) * CFrame.Angles(0, 0.35, 0) })
	-- a closed eye: two dark lids in steps, a golden seam, and lashes
	local function lid(way: number): any
		local list: { any } = {}
		for i = 0, 4 do
			local y = (i + 0.5) * 4.7
			local wide = 2 * math.sqrt(math.max(24.5 ^ 2 - (y + 1.4) ^ 2, 9))
			table.insert(list, { 0, way * y, 0, wide, 4.7, 3 - i * 0.3, if i % 2 == 0 then rgb(52, 30, 84) else rgb(40, 22, 66) })
		end
		table.insert(list, { 0, way * 0.45, -1.7, 44, 0.8, 0.8, rgb(255, 204, 96), true })
		if way < 0 then
			for i = -2, 2 do
				table.insert(list, { i * 7.6, -5.4 + math.abs(i) * 1.1, -2, 1.3, 7, 1.3, rgb(255, 104, 206), true })
			end
		end
		return s.voxels(list, { hidden = true, at = CFrame.new(p.eye - V(0, 0, 11)) })
	end
	p.upper, p.lower = lid(1), lid(-1)
	p.moon = s.voxels(MOON, { cell = 1.5, depth = 2, hidden = true, key = { p = rgb(238, 232, 214), d = rgb(188, 178, 176) }, at = CFrame.new(at(-31, 33, 34)) })
	for i = 1, if s.low then 9 else 30 do
		table.insert(s.jobs, function()
			local big = 0.5 + (i * 0.31) % 0.7
			local star = s.take(V(big, big, big), CatchKit.tone(if i % 3 == 0 then s.paint.hot elseif i % 3 == 1 then s.paint.pale else s.paint.main), NEON)
			if star then
				local x = ((i * 23.7) % 100) - 50
				local from = at(x, 9 + (i * 13.1) % 34, 4 + (i * 7.7) % 34)
				table.insert(p.things, { p = star, from = from, big = big, late = (i * 0.137) % 0.5 })
			end
		end)
	end
	-- a place on the way into the pupil: k = 0 where it was .. 1 inside
	function p.way(from: Vector3, k: number): Vector3
		local rel = from - p.eye
		local a, near = 3.4 * k * k, 1 - k
		return p.eye + V((rel.X * math.cos(a) - rel.Y * math.sin(a)) * near, (rel.X * math.sin(a) + rel.Y * math.cos(a)) * near, rel.Z * near - 7 * k)
	end
	function p.stars() -- they are there, behind the first blink
		for _, q in p.things do
			q.p.CFrame = CFrame.new(q.from)
		end
		p.moon.show(true)
	end
	-- everything that is not tied down flies in
	function p.drink(seconds: number)
		local boatAt, moonAt = p.boat.cf, p.moon.cf
		s.over(seconds, function(u)
			for _, q in p.things do
				local k = math.clamp((u * 1.45 - q.late) / 0.95, 0, 1) ^ 1.6
				q.p.CFrame = CFrame.new(p.way(q.from, k)) * CFrame.Angles(k * 9, k * 7, 0)
				q.p.Transparency = if k >= 1 then 1 else 0
			end
			local b = math.clamp((u - 0.12) / 0.8, 0, 1) ^ 2
			p.boat.place(CFrame.new(p.way(boatAt.Position, b)) * boatAt.Rotation * CFrame.Angles(b * 7, b * 3, b * 9))
			p.boat.scale(1 - 0.9 * b)
			local m = math.clamp((u - 0.3) / 0.68, 0, 1) ^ 2.4
			p.moon.place(CFrame.new(p.way(moonAt.Position, m)) * CFrame.Angles(0, 0, m * 5))
			p.moon.scale(1 - 0.9 * m)
		end, function()
			p.boat.hide()
			p.moon.hide()
		end)
	end
	-- it opens
	function p.open(seconds: number)
		s.resize(p.size)
		s.float(CFrame.lookAt(p.eye, at(0, 12, -36)), 1.5, 0.5)
		p.upper.move(seconds, p.upper.cf + V(0, 26, 6), "in")
		p.lower.move(seconds, p.lower.cf - V(0, 26, -6), "in", function()
			p.upper.stop()
			p.lower.stop()
		end)
	end
	begin(s, 0)
	s.black(1, 0)
	s.signAt(s.upright(at(0, 25, 57)), 1.75)
	return p
end

local function voidFilm(s: Scene)
	local at = s.at
	local p = voidStage(s)
	-- your eyes are shut
	s.words("DON'T BLINK...", 1.15, { style = "type", y = 320, size = 76 })
	s.beats("heartbeat", 2, 0.55, 1.1, 0.8)
	local function wide(seconds: number, near: number)
		s.cam(seconds, { from = at(0, 11.5, -40 + near), to = at(0, 11.5, -39 + near), look = at(0, 15, 20), fov = lens(s, 60, 1.6), fit = false })
	end
	wide(0.1, 0)
	if not s.beat(1.25) then
		return
	end
	local function blink(seconds: number): boolean
		s.black(1, 0.06)
		s.sound("click", 0.5, 0.5)
		return s.beat(seconds)
	end
	-- you open them: a nice day, nothing there
	s.show.bars(true)
	s.black(0, 0.12)
	wide(0.95, 0)
	if not s.beat(0.95) or not blink(0.2) then
		return
	end
	-- the same picture at night. Something is standing behind you
	s.sky("night", 0)
	p.stars()
	p.upper.show(true)
	p.lower.show(true)
	s.black(0, 0.1)
	s.sound("rumble", 0.9)
	s.sound("heartbeat", 1.3, 0.7)
	wide(1.05, 2)
	if not s.beat(1.05) or not blink(0.2) then
		return
	end
	-- and now it looks at you
	s.black(0, 0.08)
	p.open(0.42)
	s.sound("boom", 1.2, 0.7)
	s.sound("reveal", 0.8, 0.6)
	s.shake(1.6, 0.6)
	s.draw(0.9)
	s.marks(1.1, { from = 31, both = true, quiet = true })
	wide(1.35, 9)
	s.after(0.5, function()
		s.act("shock", 0.2)
	end)
	if not s.beat(1.35) then
		return
	end
	-- quiet: only you and it
	s.quiet("rumble")
	s.cam(0.85, { from = at(5, 6, 13), to = at(4, 6.4, 14.5), look = at(0, 11, 34), fov = lens(s, 68), fit = false })
	s.sound("heartbeat", 1.4, 0.65)
	if not s.beat(0.85) then
		return
	end
	-- it drinks the stars, a boat, and the moon
	s.face(at(0, 5, 47))
	s.act("brace", 0.15)
	p.drink(1.9)
	s.sound("starship", 1.1, 0.7)
	s.sound("riser", 1, 0.72)
	s.weather("motes", { much = 3, at = at(0, 14, 20) })
	s.shake(1, 2)
	s.tint(s.paint.main, 0.25, 1.6)
	s.cam(1.95, { from = at(-10, 5.4, 1), to = at(-6, 4.6, 8), look = at(0, 17, 42), lookTo = p.eye, fov = lens(s, 78, 1.3), fit = false, sway = 2, roll = 0.05, rollTo = -0.16 })
	if not s.beat(1.95) then
		return
	end
	s.quiet("starship")
	s.sound("impact", 1.1, 0.7)
	s.black(1, 0.05)
	s.wipe(0.01)
	s.marksOff()
	if not s.beat(0.45) then
		return
	end
	-- it floats right in front of you
	s.tint(nil, 0, 0)
	s.act("shock", 0)
	s.stand()
	s.resize(s.studs)
	s.float(CFrame.lookAt(at(0, 9.5, 3), at(0, 8.5, -30)), 2)
	s.lights(1.35, 1.6, nil, 0)
	s.weather("embers", { much = 0.7 })
	s.black(0, 0.25)
	s.sound("chime", 0.7, 0.5)
	portrait(s, 1.6, { a = -0.5, b = 0.3, far = 1.7, farTo = 1.45, up = -0.04, upTo = 0.04 })
	if not s.beat(1.6) then
		return
	end
	s.swim(nil)
	s.sound("heartbeat", 1.4, 0.65)
	s.eyeShot(0.9)
	if not s.beat(0.9) then
		return
	end
	-- you blinked
	if not blink(0.3) then
		return
	end
	s.calmSea(1.6, "YOU BLINKED...")
	s.beat(1.6)
end

local function voidCalm(s: Scene)
	local at = s.at
	local p = voidStage(s)
	s.words("DON'T BLINK...", 1.2, { y = 320, size = 76 })
	s.shot(3.6, function(_, k)
		return CFrame.lookAt(at(0, 11.5, mix(-40, -37, smooth(k))), at(0, 15, 20)), lens(s, 62, 1.6)
	end)
	if not s.beat(1.2) then
		return
	end
	p.stars()
	p.upper.show(true)
	p.lower.show(true)
	s.sky("night", 0)
	s.black(0, 0.8)
	if not s.beat(1.8) then
		return
	end
	p.open(1.4)
	s.draw(1.6)
	s.sound("reveal", 0.7, 0.6)
	s.act("shock", 0.8)
	s.shot(2.4, function(_, k)
		return CFrame.lookAt(at(0, 11.5, mix(-37, -33, smooth(k))), at(0, 15, 20)), lens(s, 62, 1.6)
	end)
	if not s.beat(2.4) then
		return
	end
	p.drink(2.2)
	s.sound("starship", 0.6, 0.6)
	if not s.beat(2.2) then
		return
	end
	s.black(1, 0.5)
	if not s.beat(0.6) then
		return
	end
	s.wipe(0.01)
	s.resize(s.studs)
	s.float(CFrame.lookAt(at(0, 9.5, 3), at(0, 8.5, -30)), 2)
	s.black(0, 0.5)
	portrait(s, 2.6, { a = -0.25, b = 0.2, far = 1.45 })
	if not s.beat(2.6) then
		return
	end
	s.black(1, 0.5)
	if not s.beat(0.6) then
		return
	end
	s.calmSea(1.8, "YOU BLINKED...")
	s.beat(1.8)
end

---------------------------------------------------------------------------
-- THE DREAMER: one sheep, two sheep, three sheep...
---------------------------------------------------------------------------
local LILAC, NIGHTY = rgb(206, 190, 250), rgb(142, 112, 232)
local SHEEP = {
	{ 0, 1.6, 0, 3.2, 1.8, 2, rgb(250, 246, 250) },
	{ 0.2, 2.6, 0, 2.4, 0.6, 1.5, rgb(228, 220, 244) },
	{ -2, 2.1, 0, 1.1, 1.2, 1.1, rgb(74, 62, 98) },
	{ -1.7, 2.9, 0, 0.8, 0.5, 1.4, rgb(250, 246, 250) },
	{ 0.9, 0.4, 0, 0.5, 0.8, 1.3, rgb(74, 62, 98) },
	{ -0.9, 0.4, 0, 0.5, 0.8, 1.3, rgb(74, 62, 98) },
	{ 1.8, 1.8, 0, 0.5, 0.6, 0.6, rgb(228, 220, 244) },
}
local ZED = { "ppp", "..p", ".p.", "p..", "ppp" }
-- a little town on a cloud (upright here; it is hung up the other way round)
local WHITE1, WHITE2 = rgb(250, 246, 252), rgb(218, 208, 246)
local TOWN = {
	{ 0, 0, 0, 26, 2.4, 9, WHITE1 },
	{ 0, -1.8, 0, 19, 1.6, 7, WHITE2 },
	{ 12, 0.7, 0, 9, 3, 6, WHITE1 },
	{ -12, 0.7, 0, 9, 3, 6, WHITE1 },
	{ -6, -2.9, 0, 7, 1.4, 5, rgb(196, 182, 236) },
	{ -7.5, 2.7, 1, 3.4, 3.2, 3, rgb(255, 224, 190) },
	{ -7.5, 4.8, 1, 4.2, 1, 3.8, rgb(236, 120, 150) },
	{ -7.5, 5.8, 1, 2.4, 1, 2.4, rgb(214, 98, 134) },
	{ -7.5, 2.7, -0.6, 1, 1.2, 0.3, rgb(255, 214, 110), true },
	{ 7, 3.1, 1, 3, 4, 3, rgb(190, 226, 240) },
	{ 7, 5.6, 1, 3.8, 1, 3.6, rgb(120, 104, 214) },
	{ 7, 6.6, 1, 2.2, 1, 2.2, rgb(98, 84, 190) },
	{ 7, 3.3, -0.6, 1, 1.2, 0.3, rgb(255, 214, 110), true },
	{ 12.5, 4.2, 1, 2, 4.4, 2, rgb(250, 240, 236) },
	{ 12.5, 5, 1, 2.2, 1, 2.2, rgb(236, 120, 150) },
	{ 12.5, 7, 1, 1.4, 1.2, 1.4, rgb(255, 214, 110), true },
	{ 12.5, 8, 1, 2.2, 0.6, 2.2, rgb(98, 84, 190) },
	{ -12.6, 3.2, 1, 0.8, 2.2, 0.8, rgb(140, 100, 90) },
	{ -12.6, 5.2, 1, 2.8, 2.4, 2.8, rgb(134, 208, 176) },
}
local PUFF = { { 0, 0, 0, 9, 2.6, 4.6, WHITE1 }, { 1.2, 1.7, 0, 5, 1.4, 3.4, WHITE1 }, { -1, -1.6, 0, 6, 1, 3.6, WHITE2 } }

-- the sign: the moon and stars that hang over a cradle, turning slowly behind her
local function cradle(g: any, c: any)
	local gold = c.hot
	g.span(0, 0.45)
	g.pixels({ "...mmmm..", "..mmm....", ".mmm.....", ".mm......", ".mm......", ".mm......", ".mmm.....", "..mmm..m.", "...mmmm.." }, 2.3, { m = gold }, -7, 1, { group = "moon" })
	g.span(0.2, 0.8)
	g.dashes(17.4, 22, 2.6, 0.6, c.main, { group = "rim" })
	g.span(0.4, 1)
	for i = 0, 4 do
		local a = i / 5 * TAU + 0.3
		g.star(math.sin(a) * 14, math.cos(a) * 14, 2.6, if i % 2 == 0 then CatchKit.PEARL else gold, { group = "stars", layer = 1 })
	end
	return {
		rim = function(t)
			return CatchKit.turned(t * 0.12)
		end,
		stars = function(t)
			return CatchKit.turned(-t * 0.22)
		end,
		moon = function(t)
			return CatchKit.turned(math.sin(t * 1.1) * 0.12)
		end,
	}
end

local OVER = CFrame.Angles(0, 0, math.pi) -- turned upside down

local function dreamStage(s: Scene): any
	local at = s.at
	local p: any = { sheep = {}, zeds = {}, home = at(0, 15.5, 3) }
	for i = 1, 3 do
		p.sheep[i] = s.voxels(SHEEP, { foot = true, hidden = true, scale = 1.25 })
	end
	p.town = s.voxels(TOWN, { hidden = true, at = CFrame.new(at(0, 29, 8)) * OVER, neon = "" })
	for i = 1, if s.low then 1 else 3 do
		p.zeds[i] = s.voxels(ZED, { cell = 0.26 + i * 0.1, key = { p = LILAC }, neon = "p", hidden = true })
	end
	p.puffs = {}
	for i, x in if s.low then {} else { 23, -24 } do
		p.puffs[i] = s.voxels(PUFF, { hidden = true, at = CFrame.new(at(x, 21 + i * 2, 16)) * OVER })
	end
	-- a sheep jumps over your head, from the left of the picture to the right
	function p.hop(i: number, seconds: number)
		local sheep = p.sheep[i]
		sheep.show(true)
		s.over(seconds, function(k)
			local lift = math.sin(k * math.pi)
			local a = mix(-0.8, 0.8, k)
			sheep.place(CFrame.new(s.round(a, 24, s.top + lift * 8.4)) * CFrame.Angles(0, 0, math.cos(k * math.pi) * 0.5))
		end, sheep.stop)
	end
	-- you nod off
	function p.snore(seconds: number)
		local head = s.head()
		for i, z in p.zeds do
			s.over(seconds, function(_, t)
				local k = math.clamp((t - i * 0.36 + 0.3) / (seconds * 0.8), 0, 1)
				z.show(k > 0 and k < 1)
				z.place(CFrame.new(head + V(-1 - k * 2.6 + math.sin(t * 4 + i) * 0.3, 0.8 + k * 4, -0.6)) * CFrame.Angles(0, 0, math.sin(t * 3 + i) * 0.25))
			end, z.stop)
		end
	end
	-- the other world comes down out of the sky, roof first
	function p.dream(seconds: number)
		p.town.gather(seconds, 16)
		for i, puff in p.puffs do
			puff.show(true)
			local cf: CFrame = puff.cf
			s.tick(function(_, t)
				puff.place(cf + V(math.sin(t * 0.5 + i * 2) * 2, 0, 0))
			end)
		end
	end
	-- she unfolds, upside down like everything there
	function p.wake(seconds: number)
		s.resize(1.4)
		local base = CFrame.lookAt(p.home, at(0, 14.5, -30)) * OVER
		s.float(base, 2.4, 0.5)
		s.over(seconds, function(k)
			s.resize(mix(1.4, s.studs, ease("back", k)))
		end)
	end
	begin(s, 0.5)
	s.signAt(s.upright(at(0, 16, 12)) * CatchKit.turned(math.pi), 0.78)
	s.weather("motes", { much = 0.8, color = rgb(255, 230, 170), color2 = LILAC })
	return p
end

-- the camera looks at `mid` from the sea side, turned upside down
local function overShot(s: Scene, seconds: number, o: any)
	s.shot(seconds, function(_, k)
		local e = ease(o.ease, k)
		local mid: Vector3 = o.mid
		local a = mix(o.a or 0, o.b or 0, e)
		local r = mix(o.r, o.rTo or o.r, e) * s.fit(o.fit or 1.35)
		local pos = mid + V(math.sin(a) * r, mix(o.up or 0, o.upTo or 0, e), -math.cos(a) * r)
		return CFrame.lookAt(s.dry(pos), mid) * OVER, o.fov or 56
	end)
end

local function dreamFilm(s: Scene)
	local at = s.at
	local p = dreamStage(s)
	local head = s.head()
	-- you can't sleep, so you count
	s.cam(2.45, { from = at(0, 7.5, 1.5), to = at(0, 7, 4), look = at(0, 7.2, 24), fov = lens(s, 60), fit = false })
	for i, word in { "ONE...", "TWO...", "THREE..." } do
		s.after(0.1 + (i - 1) * 0.72, function()
			p.hop(i, 1)
			s.sound("hover", 1, 0.6)
			s.words(word, 0.7, { style = "rise", y = 545, size = 58 })
			s.after(0.45, function()
				s.sound("chime", 0.6, 1.25 - i * 0.2)
			end)
		end)
	end
	if not s.beat(2.45) then
		return
	end
	-- your head gets heavy, and so does the picture
	p.snore(1.7)
	s.tint(LILAC, 0.35, 0.9)
	s.sound("bubble", 0.5, 0.5)
	s.cam(1.1, { from = at(2.4, 6.6, 12), to = at(1.4, 6.8, 13.4), look = head + V(0, 1, 0), fov = lens(s, 48), fit = false, roll = 0, rollTo = 0.4, ease = "in" })
	if not s.beat(1.1) then
		return
	end
	-- the world turns over
	s.sky("dawn", 1.2)
	p.dream(1.4)
	s.sound("whoosh", 0.8, 0.4)
	s.sound("starship", 0.4, 0.6)
	s.shot(1.75, function(_, k)
		local e = smooth(k)
		local fit = s.fit(1.7)
		local pos = at(0, mix(8.5, 14, e), mix(-19, -36 * fit, e))
		return CFrame.lookAt(pos, at(0, mix(9, 14.5, e), 6)) * CFrame.Angles(0, 0, mix(0.4, math.pi, smooth(k * 1.08))), mix(62, 58, e)
	end)
	if not s.beat(1.75) then
		return
	end
	-- so quiet up here... down here
	s.quiet("starship")
	overShot(s, 0.75, { mid = at(0, 14.5, 6), r = 42, rTo = 41, up = -0.5, upTo = -0.5, fov = 58, fit = 1.65 })
	s.after(0.3, function()
		s.sound("chime", 0.5, 0.5)
	end)
	if not s.beat(0.75) then
		return
	end
	-- the one who dreams it all opens her wings
	s.sky("sunrise", 1.5)
	s.tint(rgb(255, 214, 226), 0.25, 1)
	p.wake(1.1)
	s.ribbon(true, rgb(255, 214, 120), NIGHTY)
	s.draw(1.1)
	s.sound("reveal", 1, 0.8)
	s.sound("levelUp", 0.5, 0.7)
	s.weather("petals", { color = LILAC, color2 = rgb(255, 214, 150), much = 1.3 })
	s.puff(p.home, 60, { kind = "spark", size = 2, speed = 24, life = 1.6, pull = -3, reach = 3, color = rgb(255, 224, 150) })
	overShot(s, 1.4, { mid = at(0, 16, 4), r = 37, rTo = 26, up = -1, upTo = 0, fov = 58, fit = 1.65, ease = "out" })
	if not s.beat(1.4) then
		return
	end
	s.lights(1.35, 1.5, nil, 0.3)
	s.sound("chime", 0.6, 1.12)
	overShot(s, 1.7, { mid = p.home, r = 21, rTo = 19, a = -0.55, b = 0.35, up = 1.5, upTo = -0.5, fov = 54 })
	if not s.beat(1.7) then
		return
	end
	-- her face
	s.swim(nil)
	local f = s.parts()
	s.sound("chime", 0.6, 1.5)
	s.after(0.4, function()
		s.twinkle(f.eye + f.out, 4)
	end)
	s.shot(1, function(_, k)
		local way = (f.out + V(0.22, 0, 0)).Unit
		return CFrame.lookAt(f.eye + way * s.length * mix(0.95, 0.72, smooth(k)) * s.fit(1.3), f.eye) * OVER * CFrame.Angles(0, 0, mix(0.1, -0.04, k)), 36
	end)
	if not s.beat(1) then
		return
	end
	-- and you fall out of the dream
	s.ribbon(false)
	s.wipe(0.25)
	s.puff(s.cf.Position, 80, { size = 1.2, speed = 26, life = 1, pull = -8, reach = 9, color = LILAC, color2 = rgb(255, 224, 170) })
	s.hideFish()
	p.town.burst(0.8, 16)
	s.act("shock", 0)
	s.sound("whoosh", 1.2, 0.5)
	s.sound("whoosh", 1, 0.8)
	s.tint(nil, 0, 0.6)
	s.shot(0.9, function(_, k)
		local e = ease("in", k)
		local pos = at(0, mix(15, 6.4, k ^ 1.5), mix(-26, 14, e))
		return CFrame.lookAt(pos, at(0, mix(14, 5.4, k), 24)) * CFrame.Angles(0, 0, mix(math.pi, TAU, smooth(k))), mix(62, 96, e)
	end)
	s.after(0.8, function()
		s.sound("thud", 1, 0.7)
		s.black(1, 0.08)
	end)
	if not s.beat(1) then
		return
	end
	s.calmSea(1.7, "WAS THAT A DREAM?")
	s.beat(1.7)
end

local function dreamCalm(s: Scene)
	local at = s.at
	local p = dreamStage(s)
	s.cam(3, { from = at(0, 7.4, 2), look = at(0, 7.2, 24), fov = lens(s, 60), fit = false })
	for i, word in { "ONE...", "TWO..." } do
		s.after(0.2 + (i - 1) * 1.3, function()
			p.hop(i, 1.6)
			s.words(word, 1.2, { y = 545, size = 58 })
			s.sound("chime", 0.5, 1.25 - i * 0.2)
		end)
	end
	if not s.beat(3) then
		return
	end
	-- no rolling over: the dark in between turns the picture
	s.black(1, 0.5)
	if not s.beat(0.6) then
		return
	end
	s.sky("sunrise", 0)
	s.tint(rgb(255, 214, 226), 0.25, 0)
	p.dream(1.6)
	s.black(0, 0.6)
	overShot(s, 4, { mid = at(0, 15, 6), r = 40, rTo = 34, fov = 58, fit = 1.65 })
	if not s.beat(1.5) then
		return
	end
	p.wake(1.6)
	s.draw(1.6)
	s.sound("reveal", 0.7, 0.8)
	s.weather("petals", { color = LILAC, color2 = rgb(255, 214, 150) })
	if not s.beat(2.5) then
		return
	end
	s.lights(1.25, 1.3, nil, 0.5)
	overShot(s, 2.6, { mid = p.home, r = 20, a = -0.2, b = 0.15, fov = 54 })
	if not s.beat(2.6) then
		return
	end
	s.black(1, 0.5)
	if not s.beat(0.6) then
		return
	end
	s.wipe(0.01)
	s.calmSea(1.8, "WAS THAT A DREAM?")
	s.beat(1.8)
end

---------------------------------------------------------------------------
-- ABYSSAL TITAN: it was under you all the time
---------------------------------------------------------------------------
local BIG = 122 -- how long it is in this film
local GIANT_EYE = {
	"....mmmmm....",
	"..mmhhhhhmm..",
	".mhhhhhhhhhm.",
	"mhhhhhhhhhhhm",
	".mhhhhhhhhhm.",
	"..mmhhhhhmm..",
	"....mmmmm....",
}
local SPIRE = {
	{ 0, 3, 0, 5.4, 6, 5.4, rgb(54, 42, 84) },
	{ 0, 8.4, 0, 4.2, 4.8, 4.2, rgb(72, 56, 116) },
	{ 0, 11.4, 0, 5, 1.2, 5, rgb(54, 42, 84) },
	{ 0, 13.4, 0, 2.8, 2.8, 2.8, rgb(136, 84, 240) },
	{ 0, 16, 0, 1.4, 2.6, 1.4, rgb(170, 120, 250) },
	{ 0, 8.4, -2.2, 1.2, 2.4, 0.3, rgb(255, 92, 200), true },
}

-- one eye as wide as a house, flat on the water. set(open 0..1, look = studs the pupil slides to the left)
local function seaEye(s: Scene, x: number, z: number, cell: number): any
	local list: { any } = {}
	local function add(mx: number, my: number, w: number, h: number, high: number, color: Color3, pupil: boolean)
		local p = s.take(V(1, 0.2, 1), color, NEON)
		if p then
			p.CFrame = CFrame.new(0, -260, -62)
			table.insert(list, { p = p, x = mx, y = my, w = w, h = h, high = high, pupil = pupil })
		end
	end
	local rim, gold = CatchKit.tone(rgb(236, 110, 40)), CatchKit.tone(rgb(255, 206, 70))
	for row, text in GIANT_EYE do
		local c = 1
		while c <= #text do
			local letter, last = text:sub(c, c), c
			while text:sub(last + 1, last + 1) == letter do
				last += 1
			end
			if letter ~= "." then
				add(7 - (c + last) / 2, 4 - row, last - c + 1, 1, 0.7, if letter == "m" then rim else gold, false)
			end
			c = last + 1
		end
	end
	add(0, 0, 1.4, 5, 0.9, rgb(24, 12, 30), true)
	add(0, 0, 2.6, 3, 0.95, rgb(24, 12, 30), true)
	add(0.8, 1.2, 0.8, 0.8, 1.1, CatchKit.PEARL, true)
	local eye = {}
	function eye.set(open: number, look: number)
		for _, q in list do
			local o = math.max(open, 0.02)
			q.p.Size = V(q.w * cell, 0.2, q.h * cell * o)
			q.p.CFrame = CFrame.new(s.at(x + q.x * cell + (if q.pupil then look else 0), if open > 0 then q.high else -200, z + q.y * cell * o))
		end
	end
	function eye.stop()
		for _, q in list do
			s.give(q.p)
		end
		table.clear(list)
	end
	return eye
end

local function titanStage(s: Scene): any
	local at = s.at
	local p: any = { spires = {}, lights = {}, top = 17 }
	s.warm(if s.low then 40 else 50)
	for i, spot in { V(31, 0, -8), V(-32, 0, -4), V(38, 0, 16), V(-39, 0, 20) } do
		if i <= 2 or not s.low then
			p.spires[i] = s.voxels(SPIRE, { foot = true, hidden = true, scale = 0.9 + (i % 3) * 0.2, at = CFrame.new(at(spot.X, -24, spot.Z)) * CFrame.Angles(0, i * 0.4, 0) })
		end
	end
	s.hook({ sound = false, open = 0.5 })
	p.rain = s.weather("rain", { much = 1 })
	-- two small lights, right under your line
	for i, x in { 2.4, -2.4 } do
		p.lights[i] = s.take(V(1.6, 0.2, 1), CatchKit.tone(rgb(255, 206, 70)), NEON, 1)
		if p.lights[i] then
			p.lights[i].CFrame = CFrame.new(at(x, 0.7, 0))
		end
	end
	function p.glow(on: boolean)
		for _, q in p.lights do
			q.Transparency = if on then 0 else 1
		end
	end
	-- the sea goes up: first the towers on its back, then all of it
	function p.rise(seconds: number)
		local tall = s.fit() > 1.2 -- (a tall phone has no room for all of it from the side)
		s.resize(if tall then BIG * 0.72 else BIG)
		local way = if tall then V(0.84, 0, -0.54).Unit else V(0.95, 0, -0.31).Unit
		local lens2 = at(0, 12, -40)
		s.swim(function(t)
			local k = ease("out", t / seconds)
			return s.pose(at(2, mix(-52, p.top, k) + math.sin(t * 0.9) * 0.8 * k, 60), way, lens2), 1.6
		end)
		for i, spire in p.spires do
			s.after((i - 1) * 0.13, function()
				spire.show(true)
				spire.move(seconds * 0.7, spire.cf + V(0, 24, 0), "back")
				s.splash(at(if i % 2 == 1 then 33 else -33, 0.6, i * 5 - 10), 7)
				s.sound("thud", 0.9, 0.5 + i * 0.06)
			end)
		end
		p.falls = {}
		for i, x in if s.low then { -14 } else { 13, -14, -44 } do
			p.falls[i] = s.column(at(x, 0, 40), 26 - i * 3, 9, seconds * 0.55)
		end
		s.wave({ at = at(0, 0.5, 58), from = 30, to = 190, seconds = 1.6, width = 6, height = 3 })
	end
	function p.sink(seconds: number)
		local from: CFrame = s.cf
		s.swim(function(t)
			return from - V(0, 78 * ease("in", t / seconds), 0), 2
		end)
		for _, spire in p.spires do
			spire.show(true)
			spire.move(seconds, spire.cf - V(0, 26, 0), "in", spire.stop)
		end
	end
	return p
end

-- from high up, so far that both eyes fit; on tall phones the picture lies on its side
local function titanBird(s: Scene, seconds: number, from: number, to: number, how: string?)
	local tall = s.fit() > 1.2
	s.shot(seconds, function(_, k)
		local high = mix(from, to * (if tall then 1.35 else 1), ease(how, k))
		return CFrame.lookAt(s.at(0, high, 0), s.at(0, 0, 0), if tall then LEFT else Vector3.zAxis), 58
	end)
end

local function titanFilm(s: Scene)
	local at = s.at
	local p = titanStage(s)
	-- a black night, rain, your line, and something blinks down there
	s.beats("chime", 3, 1, 0.5, 0.42)
	s.cam(1.7, { from = at(-10, 6, -13), to = at(-6, 3.6, -7), look = at(0, 2.6, 13), lookTo = at(0, 1.4, 3), fov = lens(s, 60), fit = false, sway = 0.6 })
	s.after(0.9, function()
		p.glow(true)
	end)
	if not s.beat(1.7) then
		return
	end
	-- over your shoulder, down into the deep
	s.cam(1.25, { from = at(3, 9, 30.5), to = at(2.2, 8.4, 29), look = at(0, 0, 2), fov = lens(s, 54), fovTo = lens(s, 42), fit = false })
	s.sound("bubble", 0.8, 0.5)
	s.after(0.35, function()
		p.glow(false)
	end)
	s.after(0.5, function()
		p.glow(true)
	end)
	if not s.beat(1.25) then
		return
	end
	-- they go out. The line is slack, the rain stops, nothing
	p.glow(false)
	p.rain.stop()
	s.letGo()
	s.act("stand", 0.5)
	s.cam(0.9, { from = at(1.6, 5.2, 15), to = at(1.2, 5.6, 16.4), look = "you", fov = lens(s, 42), fit = false })
	if not s.beat(0.9) then
		return
	end
	-- straight up, and up, and up
	for _, q in p.lights do
		s.give(q)
	end
	local left, right = seaEye(s, 47, 4, 2.6), seaEye(s, -47, 4, 2.6)
	left.set(0, 0)
	right.set(0, 0)
	s.sound("starship", 0.7, 0.55)
	titanBird(s, 2.35, 26, 106, "out")
	s.after(0.95, function()
		s.sound("boom", 1.2, 0.55)
		s.sound("rumble", 1)
		s.over(0.45, function(k)
			local o = ease("back", k)
			left.set(o, 0)
			right.set(o, 0)
		end)
	end)
	s.after(1.72, function() -- and they both look at you
		s.sound("heartbeat", 1.6, 0.6)
		s.over(0.16, function(k)
			left.set(1, -7.5 * smooth(k))
			right.set(1, 7.5 * smooth(k))
		end)
	end)
	if not s.beat(2.35) then
		return
	end
	-- the stone under your feet moves
	left.stop()
	right.stop()
	s.act("shock", 0.2)
	s.sound("riser", 1, 1.6)
	s.shake(1.4, 1)
	s.cam(0.8, { from = at(-4, 3, 13), to = at(-3, 3.2, 14.5), look = "you", fov = lens(s, 56), fit = false, roll = 0.06, rollTo = -0.1 })
	for i = 1, 4 do
		s.after(i * 0.15, function()
			s.splash(s.round(i * 1.7, 15, 0.6), 2 + i * 0.6)
		end)
	end
	if not s.beat(0.8) then
		return
	end
	-- the whole sea goes up
	p.rise(1.35)
	s.sound("impact", 1.2, 0.7)
	s.sound("thunder", 1.1)
	s.sound("splash", 1.2, 0.6)
	s.sound("roar", 1, 0.6)
	s.shake(2.6, 1.8)
	s.lights(1.7, 2.2, nil, 0.2)
	for _, t in { 0.15, 1.05 } do
		s.after(t, function()
			local x = if t < 1 then 30 else -34
			s.bolt(at(x, 96, 92), at(x - 8, 14, 86), { width = 1.6, color = rgb(200, 180, 255), seconds = 0.4 })
			s.flash(rgb(206, 190, 255), 0.35, 0.3)
		end)
	end
	s.cam(2, { path = { at(-3, 11, -40), at(-6, 9.5, -24), at(-8, 6, -4) }, look = at(0, 9, 40), lookTo = at(4, 22, 56), fov = lens(s, 70, 1.6), fit = false, sway = 1 })
	if not s.beat(2) then
		return
	end
	-- along it, from the tail to the head
	for i = 1, 2 do
		p.spires[i].hide() -- (the lens would fly right through these two)
	end
	s.sound("whoosh", 0.9, 0.35)
	s.shot(1.35, function(_, k)
		local x = mix(-50, 26, smooth(k))
		local pos = at(x, 13, mix(-2, -8, k) * s.fit(1.5))
		return CFrame.lookAt(pos, at(x + 9, 21, 56)), lens(s, 62, 1.2)
	end)
	if not s.beat(1.35) then
		return
	end
	s.swim(nil)
	for _, spire in p.spires do
		spire.hide() -- (one would stand before its eye)
	end
	s.sound("heartbeat", 1.6, 0.55)
	s.eyeShot(0.9)
	if not s.beat(0.9) then
		return
	end
	-- down again, and the sea closes over it
	p.sink(1)
	s.sound("splash", 1.3, 0.5)
	s.sound("rumble", 1)
	s.shake(1.6, 1.1)
	s.cam(1.05, { from = at(3, 10.5, -36), to = at(2, 9.5, -33), look = at(0, 14, 40), lookTo = at(0, 5, 34), fov = 66 })
	s.after(0.72, function()
		for i = -1, 1 do
			s.splash(at(i * 30, 0.6, 46), 16)
		end
		s.wave({ at = at(0, 0.5, 52), from = 10, to = 170, seconds = 1.2, width = 5, height = 2.6 })
	end)
	if not s.beat(1.05) then
		return
	end
	s.calmSea(1.7)
	s.beat(1.7)
end

local function titanCalm(s: Scene)
	local at = s.at
	local p = titanStage(s)
	p.glow(true)
	s.beats("chime", 2, 1.1, 0.4, 0.42)
	s.cam(2.4, { from = at(-8, 6, -12), to = at(-6, 5, -9), look = at(0, 2, 8), fov = lens(s, 60), fit = false })
	if not s.beat(2.4) then
		return
	end
	p.rain.stop()
	s.letGo()
	s.act("stand", 0.6)
	for _, q in p.lights do
		s.give(q)
	end
	local left, right = seaEye(s, 47, 4, 2.6), seaEye(s, -47, 4, 2.6)
	left.set(0, 0)
	right.set(0, 0)
	titanBird(s, 3, 84, 106)
	s.sound("reveal", 0.6, 0.5)
	s.over(1.6, function(k)
		left.set(smooth(k), 0)
		right.set(smooth(k), 0)
	end, function()
		s.over(0.6, function(k)
			left.set(1, -7.5 * smooth(k))
			right.set(1, 7.5 * smooth(k))
		end)
	end)
	if not s.beat(3) then
		return
	end
	left.stop()
	right.stop()
	s.act("shock", 0.5)
	p.rise(2.4)
	s.sound("rumble", 0.7)
	s.sound("splash", 0.7, 0.5)
	s.lights(1.6, 2, nil, 0.6)
	s.cam(4.2, { from = at(-3, 11, -40), to = at(-2, 9.5, -33), look = at(0, 14, 48), fov = lens(s, 70, 1.6), fit = false })
	if not s.beat(4.2) then
		return
	end
	s.black(1, 0.5)
	if not s.beat(0.6) then
		return
	end
	s.calmSea(1.9)
	s.beat(1.9)
end

---------------------------------------------------------------------------
-- RAINBOW LEVIATHAN: seven ribbons, one dragon
---------------------------------------------------------------------------
local SEVEN = { rgb(236, 72, 72), rgb(246, 146, 52), rgb(246, 214, 72), rgb(92, 204, 104), rgb(72, 160, 242), rgb(104, 98, 232), rgb(192, 92, 226) }
local SCALE = { 1, 9 / 8, 5 / 4, 4 / 3, 3 / 2, 5 / 3, 15 / 8 } -- do re mi...
local ARCH_R, ARCH_Z = 23, 34 -- the rainbow stands behind you, its feet left and right in the sea

local function rainbowStage(s: Scene): any
	local at = s.at
	local p: any = { ribbons = {}, born = {}, braid = 0, arch = nil }
	for i, color in SEVEN do
		p.ribbons[i] = s.chain({
			count = 13,
			width = 1.7,
			tip = 0.85,
			grow = 0,
			neon = true,
			colors = { color, shade(color, 0.22), color },
			curve = function(k: number, t: number): Vector3
				if p.arch then
					-- its lane of the rainbow, from the left foot to where the dragon is
					local a, r = p.arch * k, ARCH_R + (4 - i) * 1.75
					return at(math.cos(a) * r, math.sin(a) * r - 1, ARCH_Z)
				end
				-- in from far away, then round and round, over and under the others
				local u = (t - (p.born[i] or t)) * 2.3 - 1 - k * 1.3
				local far = math.max(-u, 0)
				local turn = 3 * u + i / 7 * TAU
				local pos = s.round(i * 2.76 + u, 13 + 2.8 * math.cos(turn) + 60 * far ^ 1.6, 9.5 + 3.2 * math.sin(turn) + 14 * far)
				if p.braid > 0 then
					-- one thick rope that stands on the water and spins
					local q = i / 7 * TAU + k * 3.6 + t * 8
					local r = 2.5 - 1.2 * k
					pos = pos:Lerp(at(math.cos(q) * r, 1.4 + k * 19, math.sin(q) * r), smooth(p.braid * 1.3 - k * 0.3))
				end
				return pos
			end,
		})
	end
	-- a ribbon arrives: its note, its part of the ring, and a bit more colour everywhere
	function p.arrive(i: number)
		p.born[i] = s.t
		p.ribbons[i].grow = 1
		s.sound("chime", 0.9, SCALE[i])
		s.sound("whoosh", 0.35, 0.7 + i * 0.08)
		s.grey(1 - i * 0.1, 0.25)
		for m = math.floor((i - 1) * 60 / 7) + 1, math.floor(i * 60 / 7) do
			s.mark(m, SEVEN[i])
		end
	end
	-- the dragon paints the rainbow: how far along it is, 0..1
	function p.paint(k: number)
		p.arch = math.max(k, 0.01) * math.pi
	end
	function p.follow(seconds: number, how: string)
		local eye = at(0, 9, -30)
		s.swim(function(t)
			local k = ease(how, t / seconds)
			p.paint(k)
			-- (at the end it goes on down into the sea)
			local a = k * math.pi * 1.16 + 0.14
			local r = ARCH_R + 1.5
			local pos = at(math.cos(a) * r, math.sin(a) * r - 1, ARCH_Z - 2)
			return s.pose(pos, V(-math.sin(a), math.cos(a), 0), eye), 6
		end)
		for _, ribbon in p.ribbons do
			ribbon.grow = 1
			ribbon.fade(0)
		end
	end
	begin(s, 0.6)
	s.grey(1, 0)
	return p
end

local function rainbowFilm(s: Scene)
	local at = s.at
	local p = rainbowStage(s)
	-- a day without any colour
	local rain = s.weather("rain", { much = 0.7 })
	s.cam(1.2, { from = at(-3, 8.4, -36), to = at(-2, 8, -32), look = at(0, 7, 12), fov = 58 })
	for i = 1, 7 do
		s.after(0.75 + (i - 1) * 0.42, function()
			p.arrive(i)
		end)
	end
	if not s.beat(1.2) then
		return
	end
	rain.much(0.3)
	-- red, orange, yellow... and you in the middle of it
	s.orbit(1.25, { at = at(0, 7, 0), radius = 34, radiusTo = 31, height = 4, heightTo = 9, a = -0.5, b = 0.15, fov = 60 })
	if not s.beat(1.25) then
		return
	end
	s.act("shock", 0.4)
	s.cam(1.45, { from = at(-4.5, 2.6, -16), to = at(-2, 2.4, -11), look = at(0, 8.4, 16), fov = lens(s, 76), fit = false, sway = 1 })
	if not s.beat(1.45) then
		return
	end
	rain.stop()
	-- they weave together, faster and faster
	s.sound("riser", 1, 1.25)
	s.sound("starship", 0.6, 1.1)
	s.over(0.95, function(k)
		p.braid = k
	end)
	s.orbit(1.25, { at = at(0, 8, 0), radius = 19 / s.fit(1.6), radiusTo = 15 / s.fit(1.6), height = -5, heightTo = 1.5, a = 0.9, b = -1.1, fov = lens(s, 74, 1.3), ease = "in" })
	s.after(1.05, function()
		for _, ribbon in p.ribbons do
			ribbon.reach(0.16, 0, "in") -- and into the water with them
		end
	end)
	if not s.beat(1.25) then
		return
	end
	-- quiet. All of it is grey again. One drop of colour falls
	s.quiet("starship")
	s.grey(1, 0.08)
	s.marksOff()
	s.sky("day", 0.8)
	local drop = s.take(V(0.9, 0.9, 0.9), CatchKit.tone(SEVEN[1]), NEON)
	s.over(0.42, function(k)
		if drop then
			drop.CFrame = CFrame.new(at(0, mix(11, 0.4, k * k), -2)) * CFrame.Angles(k * 5, k * 3, 0)
		end
	end, function()
		if drop then
			s.give(drop)
		end
		s.sound("bubble", 1, 1.2)
		s.wave({ at = at(0, 0.6, -2), color = SEVEN[1], from = 0.5, to = 9, seconds = 0.5, width = 0.5, height = 0.25 })
	end)
	s.cam(0.85, { from = at(-3, 3.4, -13), to = at(-2.6, 3.2, -11.5), look = at(0, 2.4, 0), fov = lens(s, 48), fit = false })
	if not s.beat(0.85) then
		return
	end
	-- the dragon! and every colour there is
	s.grey(0, 0.05)
	s.flash(nil, 0.75, 0.35)
	s.sound("impact", 1.1)
	s.sound("splash", 1.2, 0.9)
	s.sound("fanfare", 1)
	s.shake(2.4, 0.7)
	s.kick(10, 0.6)
	s.splash(at(23, 0.6, ARCH_Z - 2), 11)
	for i = 1, 60 do
		s.mark(i, SEVEN[(i - 1) % 7 + 1])
	end
	s.wave({ color = SEVEN[3], from = 20, to = 100, seconds = 1, width = 3 })
	p.follow(2.3, "linear")
	s.cam(1.1, { from = at(-1, 4, -14), to = at(-1, 4.6, -16), look = at(4, 11, 34), lookTo = at(0, 13, 34), fov = lens(s, 68, 1.7), fit = false })
	if not s.beat(1.1) then
		return
	end
	-- beside it, at the very top
	s.slow(0.22, 0.08)
	s.lights(1.25, 1.4, nil, 0.2)
	s.sound("whoosh", 0.8, 0.5)
	s.ride(1.3, V(0.95, 0.16, 0.15), { to = V(0.86, -0.02, -0.12), ahead = 0.02, fov = 60, fovTo = 54, roll = 0.05 })
	if not s.beat(1.3) then
		return
	end
	-- down the other side: the rainbow is finished
	s.slow(1, 0.05)
	s.cam(1.1, { from = at(2, 3.6, -11), to = at(1, 4.2, -15), look = at(-7, 11, 34), lookTo = at(0, 12, 34), fov = lens(s, 70, 1.7), fit = false })
	s.after(0.72, function()
		s.splash(at(-23, 0.6, ARCH_Z - 2), 11)
		s.sound("splash", 1.1, 0.8)
		s.sound("thud", 0.8)
	end)
	if not s.beat(1.1) then
		return
	end
	-- and it comes to look at you
	p.paint(1)
	s.splash(at(0, 0.6, -1), 6)
	s.sound("splash", 0.7, 1.1)
	local way = V(0.93, 0.12, -0.32).Unit
	s.swim(function(t)
		local k = ease("out", t / 0.6)
		return s.pose(at(0, mix(-6, 10.5, k) + math.sin(t * 1.8) * 0.3, 2), way, at(0, 9, -30)), 3
	end)
	portrait(s, 1.35, { a = 0.4, b = -0.3, far = 1, farTo = 0.92, up = 0, upTo = 0.06 })
	if not s.beat(1.35) then
		return
	end
	s.swim(nil)
	s.eyeShot(0.8)
	if not s.beat(0.8) then
		return
	end
	s.ribbon(true, SEVEN[1], SEVEN[5])
	s.dive(0.7)
	s.cam(0.9, { from = at(-5, 8, -37), look = at(0, 9, 6), fov = 64 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.45)
	s.after(1, function()
		for _, ribbon in p.ribbons do
			ribbon.fade(1, 0.4)
		end
	end)
	s.beat(1.45)
end

local function rainbowCalm(s: Scene)
	local at = s.at
	local p = rainbowStage(s)
	for i = 1, 7 do
		s.after(0.6 + (i - 1) * 0.55, function()
			p.arrive(i)
		end)
	end
	s.cam(4.6, { from = at(-3, 11, -40), to = at(-1, 10, -35), look = at(0, 7, 4), fov = 60 })
	if not s.beat(4.6) then
		return
	end
	s.over(1, function(k)
		p.braid = k
	end)
	if not s.beat(1.2) then
		return
	end
	for _, ribbon in p.ribbons do
		ribbon.reach(0.4, 0)
	end
	s.grey(0, 1)
	s.sky("day", 1)
	if not s.beat(0.5) then
		return
	end
	s.sound("fanfare", 0.7)
	s.act("shock", 0.6)
	p.follow(3, "smooth")
	s.cam(3, { from = at(0, 9, -34), look = at(0, 13, 34), fov = 62 })
	if not s.beat(3) then
		return
	end
	p.paint(1)
	s.float(s.pose(at(0, 10.5, 2), V(0.95, 0.1, -0.2).Unit, at(0, 9, -30)), 2.5)
	portrait(s, 2.4, { a = 0.2, b = -0.15, far = 1 })
	if not s.beat(2.4) then
		return
	end
	s.calmSea(2)
	s.after(1.5, function()
		for _, ribbon in p.ribbons do
			ribbon.fade(1, 0.45)
		end
	end)
	s.beat(2)
end

---------------------------------------------------------------------------
-- CHRONOSAIL: time stands still, runs backwards, and none of it happened
---------------------------------------------------------------------------
local SUN = { "...h...", ".hhhhh.", ".hwwwh.", "hhwwwhh", ".hwwwh.", ".hhhhh.", "...h..." }
local NEWMOON = { "..ppp..", ".ppd...", "pppd...", "ppd....", "pppd...", ".ppd...", "..ppp.." }

local function chronoStage(s: Scene): any
	local at = s.at
	local p: any = { wheel = 0, speed = 2.55, turning = false }
	-- the sun and the moon on one big wheel over the sea
	p.sun = s.voxels(SUN, { cell = 1.9, depth = 1, hidden = true, neon = "h", key = { h = rgb(255, 186, 92), w = rgb(255, 236, 190) } })
	p.moon = s.voxels(NEWMOON, { cell = 1.9, depth = 1, hidden = true, key = { p = rgb(240, 236, 222), d = rgb(166, 172, 190) } })
	-- the water that goes back into the sea at the end
	local drops: { any } = {}
	for i = 1, if s.low then 10 else 20 do
		local a, big = i * 2.39996, 0.5 + (i * 0.37) % 0.8
		table.insert(drops, { rel = CFrame.new(math.sin(a) * 2.2, 0.2 + (i * 0.31) % 1.6, math.cos(a) * 2.2), size = V(big, big, big), color = if i % 3 == 0 then rgb(238, 248, 250) else rgb(150, 198, 218) })
	end
	p.drops = s.rig(drops, { hidden = true, at = CFrame.new(s.LEAP_AT) })
	s.tick(function(dt)
		if not p.turning then
			return
		end
		p.wheel += dt * p.speed
		for i, light in { p.sun, p.moon } do
			local a = p.wheel - (i - 1) * math.pi
			light.show(math.sin(a) > -0.1)
			light.place(CFrame.new(at(math.cos(a) * 46, math.sin(a) * 33 + 1, 66)))
		end
	end)
	return p
end

-- One long walk of the camera through the moment that stands still: your face, under the fish, its eye, and
-- on to the clock on its side, where it stops.
local function frozenWalk(s: Scene, seconds: number)
	local f, head = s.parts(), s.head()
	local fit = s.fit(1.45)
	local cam = workspace.CurrentCamera
	local start: Vector3 = if cam then cam.CFrame.Position else s.at(-4, 3, -31)
	local face = head + V(-2.2, 0.1, -4.6 * fit)
	local away = s.length * 0.62 * fit
	local eyeAt = f.eye + (f.out + f.nose * 0.6 + V(0, 0.06, 0)).Unit * away * 0.75
	local dialAt = f.badge + (f.out + V(0, -0.05, 0)).Unit * away
	local closeAt = f.badge + (f.out + V(0, -0.02, 0)).Unit * away * 0.62
	local low = s.at(-2, 3, -11)
	-- { until (0..1), from, by way of, to, look from, look to, field of view from, to, roll from, to }
	local LEGS = {
		{ 0.27, start, s.at(-9, 4, 2), face, f.mid, head, 74, 50, 0, 0.1 },
		{ 0.36, face, face, face + V(-0.7, 0.15, -0.3), head, head + V(0, 0.4, 0), 50, 48, 0.1, 0.12 },
		{ 0.62, face + V(-0.7, 0.15, -0.3), low, eyeAt, head + V(0, 0.4, 0), f.eye, 48, 40, 0.12, -0.12 },
		{ 0.74, eyeAt, eyeAt, eyeAt + f.out * -0.8, f.eye, f.eye, 40, 34, -0.12, -0.08 },
		{ 0.88, eyeAt + f.out * -0.8, (eyeAt + dialAt) / 2 + f.out * 2, dialAt, f.eye, f.badge, 34, 44, -0.08, 0 },
		{ 1, dialAt, dialAt, closeAt, f.badge, f.badge, 44, 36, 0, 0 },
	}
	s.shot(seconds, function(_, k)
		local leg, from = LEGS[#LEGS], 0
		for i, l in LEGS do
			if k <= l[1] then
				leg, from = l, if i > 1 then LEGS[i - 1][1] else 0
				break
			end
		end
		local e = smooth((k - from) / math.max(leg[1] - from, 0.01))
		local pos = CatchKit.bezier({ leg[2], leg[3], leg[4] }, e)
		local look = leg[5]:Lerp(leg[6], e)
		return CFrame.lookAt(s.dry(pos), look) * CFrame.Angles(0, 0, mix(leg[9], leg[10], e)), mix(leg[7], leg[8], e)
	end)
	-- the only sounds there are
	s.after(seconds * 0.27, function()
		s.sound("heartbeat", 1.5, 0.85)
	end)
	s.after(seconds * 0.66, function()
		s.twinkle(f.eye + f.out * 0.5, 4)
		s.sound("chime", 0.8, 1.5)
	end)
	s.after(seconds * 0.89, function()
		s.sound("spinStart", 1, 0.8)
	end)
end

local function chronoLeapShot(s: Scene, seconds: number)
	s.shot(seconds, function(_, k)
		local eye = s.at(-4, 2.8, -s.R - 6 * s.fit())
		local aim = s.at(7, 5, 3):Lerp(s.cf.Position, smooth(k * 1.7))
		return CFrame.lookAt(eye, aim) * CFrame.Angles(0, 0, -0.1 * k), 80 - 6 * k
	end)
end

-- the first half: tick, tock, a leap, and everything stops
local function chronoStop(s: Scene): any
	local at = s.at
	local p = chronoStage(s)
	s.hook({ sound = false })
	-- tick, tock... it is very regular
	for i, t in { 0, 0.5, 1, 1.5, 1.72, 1.92, 2.08, 2.2 } do
		s.after(t, function()
			s.sound("tick", 1.3, if i % 2 == 1 then 0.9 else 0.68)
		end)
	end
	s.after(0.12, function()
		s.remember(if s.low then {} else { 2.1, 4.2 })
	end)
	s.cam(1.5, { path = { at(-2.6, 5.4, 17), at(-7, 5, 10), at(-10.5, 6.4, -4) }, look = s.show.actor.hands(), lookTo = at(0, 3, 9), fov = lens(s, 52), fovTo = lens(s, 60), fit = false })
	if not s.beat(1.5) then
		return nil
	end
	s.boil(3)
	s.sound("riser", 1, 1.7)
	s.shake(0.6, 0.9)
	s.cam(0.8, { from = at(-6, 2.6, -13), to = at(-3.6, 2.4, -9), look = at(1, 1.6, 2), lookTo = at(3, 2.4, 3), fov = lens(s, 58), fovTo = lens(s, 46), fit = false })
	for i = 0, 2 do
		s.after(0.1 + i * 0.22, function()
			s.splash(at(4 + i * 1.2, 0.6, 3 + i * 0.7), 1.6 + i * 0.9)
		end)
	end
	if not s.beat(0.8) then
		return nil
	end
	-- up, right over the lens
	s.letGo()
	s.sound("impact", 1.1)
	s.sound("splash", 1.3, 0.85)
	s.flash(nil, 0.6, 0.3)
	s.shake(2.6, 0.6)
	s.wave({ color = s.colors.cool, to = 60, seconds = 0.8 })
	s.kick(14, 0.6)
	s.leap(0.72)
	s.act("shock", 0.25)
	s.splash(s.LEAP_AT, 7)
	chronoLeapShot(s, 0.72)
	if not s.beat(0.72) then
		return nil
	end
	-- STOP
	s.swim(nil)
	s.slow(0)
	s.duck(0, 4)
	s.grey(1, 0.08)
	p.crown = s.splash(s.LEAP_AT, 7, true)
	s.hang(s.cf.Position, s.head())
	s.sound("thud", 1.2, 0.5)
	s.sound("whoosh", 1, 0.4)
	s.kick(-8, 0.3)
	s.lights(1.35, 1.7, nil, 0.1)
	s.words("TIME STANDS STILL...", 1.7, { style = "type", y = 520 })
	frozenWalk(s, 3.4)
	return if s.beat(3.4) then p else nil
end

local function chronoFilm(s: Scene)
	local at = s.at
	local p = chronoStop(s)
	if not p then
		return
	end
	-- from its clock to the big one: the same circle, as wide as the ring, and it runs backwards
	s.slow(1)
	s.hover()
	s.sky("night", 0.3)
	s.grey(0.2, 0.35)
	s.sound("impact", 0.7, 0.6)
	s.marks(1.6, { back = true })
	s.draw(1.75)
	s.haunt(2.25)
	s.fromAbove(2.25, -0.35)
	s.beats("tick", 6, 0.3, 1, 0.7, 0.05)
	s.after(0.95, function()
		s.sound("riser", 1.1)
	end)
	if not s.beat(2.25) then
		return
	end
	-- a day in three seconds
	s.duck(0.06, 12)
	s.flash(nil, 0.8, 0.4)
	s.grey(0, 0.05)
	s.lights(1.15, 1.3, nil, 0.2)
	s.sound("impact", 1.2)
	s.sound("reveal", 0.9)
	s.sound("fanfare", 1)
	s.shake(2.6, 0.8)
	s.kick(14, 0.7)
	s.wave({ color = s.colors.hot, from = 19, to = 110, seconds = 1, width = 3 })
	p.crown.destroy()
	s.letFall()
	s.resize(s.studs)
	p.wheel, p.turning = 0.25, true
	s.skies({ { 0, "morning", 0.2 }, { 0.25, "day", 0.45 }, { 0.85, "sunset", 0.3 }, { 1.25, "night", 0.35 }, { 2.25, "dawn", 0.3 } })
	local passEye = at(-3, s.top + 2.6, -s.R - 6.5 * s.fit(1.8))
	s.race({ lens = passEye, fromMiddle = true, speed = 5.2, angle = math.pi - 5.2 * 1.42 })
	s.ribbon(true)
	s.shot(1, function(_, k) -- wide: the sun goes over it all
		local e = smooth(k)
		return CFrame.lookAt(at(0, mix(15, 9, e), mix(-46, -40, e) * s.fit(1.5)), at(0, mix(9, 14, e), 20)), 72
	end)
	if not s.beat(1) then
		return
	end
	local follow = if s.fit() > 1.2 then 0.8 else 0.3 -- (a tall phone sees less to the sides)
	s.shot(0.8, function(t)
		local aim = at(0, s.top + 5, 2):Lerp(s.cf.Position, follow)
		return CFrame.lookAt(passEye, aim) * CFrame.new(0, 0, -t * 1.5) * CFrame.Angles(0, 0, 0.05), 72
	end)
	s.after(0.3, function()
		s.sound("whoosh", 1.3, 0.75)
		s.shake(1.4, 0.35)
	end)
	if not s.beat(0.8) then
		return
	end
	-- side by side with it, by moonlight
	s.sound("whoosh", 0.8, 0.5)
	s.shot(1, function(t, k)
		s.speed = mix(5.2, 1.2, smooth(t / 0.2)) + 2 * smooth((k - 0.8) / 0.2)
		local pos = s.round(s.angle + mix(0.6, 0.15, smooth(k)), 1.5, s.cf.Position.Y - s.C.Y + mix(-1, 1.2, k))
		return CFrame.lookAt(s.dry(pos), s.cf.Position), lens(s, 66, 1.4)
	end)
	if not s.beat(1) then
		return
	end
	-- and back: the leap the wrong way round, every drop goes home
	p.turning = false
	p.sun.hide()
	p.moon.hide()
	s.ribbon(false)
	s.wipe(0.3)
	s.quiet("fanfare")
	s.sky("golden", 0)
	s.grey(0.45, 0.1)
	s.sound("whoosh", 1.2, 0.4)
	s.sound("riser", 1, 1.4)
	local lensAt = at(-3, 5, -s.R - 6)
	local way = { at(9, -8, 6), at(5, 18, 1), at(-7, 13.5, -9) }
	s.swim(function(t)
		local k = 1 - ease("in", t / 0.8)
		local pos, dir = CatchKit.bezier(way, k)
		return s.pose(pos, dir, lensAt, 0.15), 6
	end)
	p.drops.gather(0.85, 13, "in")
	chronoLeapShot(s, 0.95)
	s.after(0.35, function()
		s.act("reel", 0.45)
	end)
	s.after(0.85, function()
		p.drops.hide()
		s.sound("bubble", 1, 0.8)
		s.wave({ at = at(7.5, 0.6, 4.8), from = 16, to = 0.5, seconds = 0.5, width = 0.9, height = 0.3 })
	end)
	if not s.beat(1) then
		return
	end
	s.sound("tick", 1.4, 0.68)
	s.calmSea(1.5, "...AND STARTS AGAIN")
	s.beat(1.5)
end

local function chronoCalm(s: Scene)
	local at = s.at
	local p = chronoStage(s)
	s.hook({ sound = false })
	s.beats("tick", 4, 0.5, 1, 0.8)
	s.cam(2, { from = at(-9, 6, -9), to = at(-8, 6, -5), look = at(0, 3.4, 14), fov = lens(s, 60), fit = false })
	if not s.beat(2) then
		return
	end
	s.letGo()
	s.leap(1.4)
	s.act("shock", 0.5)
	s.splash(s.LEAP_AT, 5)
	s.sound("splash", 0.9, 0.9)
	s.cam(1.4, { from = at(-2, 9, -40), look = at(0, 9, 0), fov = 62 })
	if not s.beat(1.4) then
		return
	end
	s.swim(nil)
	s.slow(0, 0.3)
	s.grey(0.8, 0.6)
	s.hang(s.cf.Position)
	s.words("TIME STANDS STILL...", 2.2, { y = 520 })
	s.lights(1.25, 1.5, nil, 0.5)
	portrait(s, 2.4, { a = 0.25, b = 0, far = 1.1, farTo = 0.9 })
	if not s.beat(2.4) then
		return
	end
	s.slow(1)
	s.hover()
	s.grey(0.3, 0.8)
	s.marks(2, { back = true })
	s.draw(2.2)
	s.fromAbove(2.6, 0)
	if not s.beat(2.6) then
		return
	end
	s.grey(0, 0.8)
	s.letFall()
	s.resize(s.studs)
	s.sound("reveal", 0.7)
	p.wheel, p.speed, p.turning = 0.7, 0.95, true
	s.sky("dusk", 2.4)
	local eye = at(0, 12, -48)
	s.race({ lens = eye, speed = 1.5, angle = math.pi - 1.9 })
	s.cam(2.4, { from = eye, look = at(0, 12, 20), fov = 66 })
	if not s.beat(2.4) then
		return
	end
	p.turning = false
	p.sun.hide()
	p.moon.hide()
	s.calmSea(1.9, "...AND STARTS AGAIN")
	s.beat(1.9)
end

return {
	["Megalodon"] = {
		words = "IT NEVER LEFT...",
		sky = "day",
		length = 20,
		colors = { main = rgb(96, 108, 136), hot = rgb(255, 92, 54), cool = rgb(120, 150, 190), dark = rgb(16, 22, 38), pale = rgb(240, 230, 206) },
		sigil = mouthSign,
		film = megalodonFilm,
		calm = megalodonCalm,
	},
	["Crystal Whale"] = {
		words = "THE ICE IS SINGING...",
		sky = "dawn",
		length = 19,
		colors = { main = rgb(120, 200, 250), hot = rgb(206, 238, 252), cool = rgb(84, 128, 232), dark = rgb(118, 178, 210), pale = rgb(230, 242, 248) },
		sigil = snowflake,
		film = whaleFilm,
		calm = whaleCalm,
	},
	["Eye of the Void"] = {
		words = "YOU BLINKED...",
		sky = "day",
		length = 13,
		colors = { main = rgb(255, 96, 206), hot = rgb(255, 206, 96), cool = rgb(144, 84, 236), dark = rgb(18, 10, 34), pale = rgb(244, 228, 246) },
		sigil = voidSign,
		film = voidFilm,
		calm = voidCalm,
	},
	["The Dreamer"] = {
		words = "WAS THAT A DREAM?",
		sky = "night",
		length = 14,
		colors = { main = rgb(158, 126, 246), hot = rgb(255, 212, 104), cool = rgb(206, 190, 250), dark = rgb(38, 28, 70), pale = rgb(250, 244, 252) },
		sigil = cradle,
		film = dreamFilm,
		calm = dreamCalm,
	},
	["Abyssal Titan"] = {
		words = "YOU WERE STANDING ON IT...",
		sky = "night",
		colors = { main = rgb(136, 84, 240), hot = rgb(255, 92, 200), cool = rgb(100, 90, 170), dark = rgb(16, 10, 32), pale = rgb(226, 214, 250) },
		film = titanFilm,
		calm = titanCalm,
	},
	["Rainbow Leviathan"] = {
		words = "SEVEN RIBBONS. ONE DRAGON...",
		sky = "morning",
		length = 21,
		colors = { main = rgb(240, 96, 170), hot = rgb(250, 214, 84), cool = rgb(84, 190, 240), dark = rgb(26, 24, 58), pale = rgb(250, 240, 232) },
		film = rainbowFilm,
		calm = rainbowCalm,
	},
	["Chronosail"] = {
		words = "TIME STANDS STILL...",
		sky = "golden",
		sigil = "clock",
		film = chronoFilm,
		calm = chronoCalm,
	},
}
