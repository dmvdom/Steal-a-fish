-- The films of the first thirteen Mythic fish, one scene each (see client/CatchKit for the tools).
-- Every film runs 7-9 seconds and has a quiet moment before its big picture. In calm mode the same story
-- is told with fewer cuts, slow cameras and no flash or shake (the `calm` branches).
local CatchKit = require(script.Parent.Parent.CatchKit)

type Scene = CatchKit.Scene

local V = Vector3.new
local rgb = Color3.fromRGB
local TAU = math.pi * 2
local UP = Vector3.yAxis
local mix, smooth, ease, shade = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.shade

---------------------------------------------------------------------------
-- Shared helpers
---------------------------------------------------------------------------
-- How far the camera has to stand to have the whole fish in the picture. `way` = from the fish to the camera,
-- fill = how much of the picture it may take (0..1). Works for every fish, wide screens and tall phones.
local function roomFor(s: Scene, way: Vector3, fov: number, fill: number): number
	local cam = workspace.CurrentCamera
	local view = if cam then cam.ViewportSize else Vector2.new(16, 9)
	local cf: CFrame = s.cf or CFrame.new(s.at(0, 8, 0))
	local right = way:Cross(UP)
	right = if right.Magnitude > 0.05 then right.Unit else Vector3.xAxis
	local up = right:Cross(way).Unit
	local half: Vector3 = s.shape * s.length / 2
	local function reach(dir: Vector3): number
		return math.abs(cf.XVector:Dot(dir)) * half.X + math.abs(cf.YVector:Dot(dir)) * half.Y + math.abs(cf.ZVector:Dot(dir)) * half.Z
	end
	-- (the black bars take a sixth of the height)
	local tall = math.max(reach(up) / 0.83, reach(right) / (view.X / math.max(view.Y, 1)))
	return tall / math.tan(math.rad(fov) / 2) / fill + reach(way) * 0.6
end

-- The whole fish, wherever it swims. o: a, aTo = the side the camera looks from (0 = the sea, growing to the
-- left of the picture), up, upTo = from how high (radians), fov, fovTo, fill, fillTo, roll, rollTo,
-- off = how far the middle of the picture lies beside the fish, ease
local function whole(s: Scene, seconds: number, o: any)
	s.shot(seconds, function(_, q)
		local k = ease(o.ease, q)
		local a, u = mix(o.a or 0, o.aTo or o.a or 0, k), mix(o.up or 0.1, o.upTo or o.up or 0.1, k)
		local way = V(math.sin(a) * math.cos(u), math.sin(u), -math.cos(a) * math.cos(u))
		local fov = mix(o.fov or 50, o.fovTo or o.fov or 50, k)
		local mid: Vector3 = (if s.cf then s.cf.Position else s.at(0, 8, 0)) + (o.off or Vector3.zero)
		local pos = s.dry(mid + way * roomFor(s, way, fov, mix(o.fill or 0.78, o.fillTo or o.fill or 0.78, k)))
		-- (over the stone ring, not in it)
		local out = ((pos - s.C.Position) * V(1, 0, 1)).Magnitude
		pos = V(pos.X, math.max(pos.Y, s.C.Y + mix(1.3, 6.5, smooth((out - 14) / 5))), pos.Z)
		return CFrame.lookAt(pos, mid) * CFrame.Angles(0, 0, mix(o.roll or 0, o.rollTo or o.roll or 0, k)), fov
	end)
end

-- things that happen one after the other: fn(i) for i = 1..count, `gap` seconds apart
local function oneByOne(s: Scene, count: number, gap: number, fn: (number) -> ())
	for i = 1, count do
		s.after((i - 1) * gap, function()
			fn(i)
		end)
	end
end

---------------------------------------------------------------------------
-- Kraken: arms rise behind you, grab the ring, and one of them pulls the camera under
---------------------------------------------------------------------------
local function kraken(s: Scene)
	local at, calm = s.at, s.calm
	local skin = { rgb(112, 58, 160), rgb(82, 38, 124), rgb(66, 196, 136) }
	local roots = { 0.52, -0.52, 1.25, -1.25, 2.25, -2.25 }
	local hold = { 0, 0, 0, 0, 0, 0 } -- 1 = this arm lies over the stone
	local lens = 0 -- 1 = the fifth arm has the camera
	local arms = {}
	for i, a in roots do
		arms[i] = s.chain({
			count = 13,
			width = 2.9,
			tip = 0.3,
			grow = 0,
			colors = skin,
			curve = function(k, t)
				local swing = math.sin(t * 1.5 + i * 2 + k * 3) * 0.1 * k
				local free = s.round(a + swing * (1 - hold[i]), 33 - 9 * k ^ 3, 18 * math.sin(k * 1.8))
				local grip = s.round(a, 33 - 14.5 * k, 0.6 + 9 * math.sin(math.pi * k ^ 0.8))
				local pos = free:Lerp(grip, hold[i])
				local cam = workspace.CurrentCamera
				if i == 5 and lens > 0 and cam then
					local wrap = cam.CFrame * V(mix(13, -2.5, k), math.sin(k * 3) * 2.4 - 2.6, mix(-13, -3.4, k))
					pos = pos:Lerp(wrap, lens * smooth(k * 2))
				end
				return pos
			end,
		})
	end

	-- 1  you see nothing. The picture does.
	s.open(0.5)
	s.stand()
	s.weather("motes", { much = 0.7, color = rgb(120, 230, 180) })
	s.sound("rumble", 0.5)
	s.beats("heartbeat", 2, 0.65, 1, 0.85, 0)
	arms[1].reach(1.5, 1, "smooth")
	arms[2].reach(1.9, 1, "smooth")
	s.after(0.4, function()
		arms[3].reach(1.4, 1, "smooth")
		arms[4].reach(1.6, 1, "smooth")
	end)
	s.cam(if calm then 2.8 else 1.6, { from = at(-2, 4.2, 2), to = at(-1, 5, if calm then -1 else 6), look = at(0, 6.6, 24), fov = 62 })
	if not s.beat(1.5) then
		return
	end

	-- 2  one, two, three, four... they grab the ring
	s.after(0.1, function()
		s.act("shock", 0.2)
	end)
	arms[5].reach(0.5, 1)
	arms[6].reach(0.6, 1)
	for i, a in roots do
		s.after(0.1 + i * 0.13, function()
			s.over(0.2, function(k)
				hold[i] = ease("in", k)
			end)
		end)
		s.after(0.3 + i * 0.13, function()
			s.sound("thud", 1, 1.1 - i * 0.07)
			s.shake(1.1, 0.25)
			local mark = math.floor((a % TAU) / TAU * 60) + 1
			for d = -2, 2 do
				s.mark(mark + d, rgb(60, 200, 130))
			end
			s.puff(s.round(a, 23, s.top + 0.5), 14, { color = rgb(214, 202, 186), speed = 12 })
		end)
	end
	if not calm then
		s.cam(1.2, { from = at(-10, 17, -36), to = at(-8, 15, -33), look = at(0, 3, 3), fov = 62, sway = 1.2 })
	end
	if not s.beat(if calm then 1.3 else 1.15) then
		return
	end

	-- 3  the last arm takes the camera
	if not calm then
		s.over(0.35, function(k)
			lens = k
		end)
		s.sound("whoosh", 1.2, 0.6)
		s.sound("bubble", 1, 0.6)
		s.cam(0.62, { from = at(-8, 13, -31), to = at(-1, 1.6, -9), look = at(0, 2, 3), lookTo = at(1, 0.6, 2), fov = 64, fovTo = 96, rollTo = 0.7, ease = "in" })
		s.after(0.46, function()
			s.black(1, 0.14)
			s.sound("splash", 1.2, 0.6)
		end)
		if not s.beat(0.64) then
			return
		end
		lens = 0
		s.sound("heartbeat", 1.6, 0.8)
		if not s.beat(0.55) then
			return
		end
	end

	-- 4  and there it is
	for i = 1, 6 do
		s.over(0.5, function(k)
			hold[i] = 1 - smooth(k)
		end)
	end
	s.black(0, 0.2)
	s.quiet("rumble")
	s.sound("roar", 1)
	s.sound("boom", 0.8)
	s.shake(2.4, 0.9)
	s.lights(1.35, 1.5, 1, 0.1)
	s.splash(at(0, 0.6, 0), 9)
	s.wave({ color = rgb(66, 196, 136), to = 60 })
	local rise = if calm then 1.3 else 0.7
	s.swim(function(t)
		local y = mix(-11, 11, ease("back", t / rise)) + math.sin(t * 1.6) * 0.4
		return s.pose(at(0, y, 0), UP * 0.2, at(-2, 6, -34)), 4, 0
	end)
	whole(s, 2, { a = 0.32, aTo = -0.16, up = -0.16, upTo = -0.05, fov = 62, fovTo = 54, fill = 0.84, off = V(0, 0.6, 0) })
	if not s.beat(if calm then 2.4 else 1.75) then
		return
	end
	s.swim(nil)
	if not calm then
		s.sound("heartbeat", 1.4, 0.9)
		s.eyeShot(0.75)
		if not s.beat(0.75) then
			return
		end
	end

	-- 5  it goes down and takes everything with it
	local from: CFrame = s.cf
	s.swim(function(t)
		return from * CFrame.Angles(0.5 * smooth(t / 0.5), 0, 0) + V(0, -26 * ease("in", t / 0.75), 0), 7, 0
	end)
	for i, arm in arms do
		arm.reach(0.55 + i * 0.05, 0, "in")
	end
	s.marksOff()
	s.sound("whoosh", 1, 0.5)
	s.after(0.5, function()
		s.splash(at(0, 0.6, 0), 8)
		s.sound("splash", 1.2, 0.7)
		s.shake(2, 0.5)
		s.wave({ from = 40, to = 2, seconds = 0.6, color = rgb(112, 58, 160) }) -- the sea closes over it
	end)
	s.cam(0.9, { from = at(12, 24, -27), to = at(9, 26, -24), look = at(0, 3, 2), fov = 60 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Leviathan: a wave as high as the town, and something swims inside it
---------------------------------------------------------------------------
-- a wall of water in columns; its front looks to the beach, the place is under its foot
local function waveWall(s: Scene): any
	local n = if s.low then 8 else 13
	local w = 116 / n
	local tones = { rgb(26, 86, 112), rgb(38, 122, 150), rgb(70, 170, 192), rgb(234, 246, 248) }
	local slabs = { { 0, 0.42, 0 }, { 0.42, 0.74, 1.6 }, { 0.74, 0.93, 4.6 }, { 0.9, 1, 8.6 } } -- from, to, how far it leans over
	local items = {}
	for i = 1, n do
		local x = (i - 0.5 - n / 2) * w
		local high = 54 + 7 * math.cos(x / 58 * 1.5) + (i * 7 % 3) * 1.7
		for j, b in slabs do
			table.insert(items, {
				rel = CFrame.new(x, high * (b[1] + b[2]) / 2, b[3] + (i % 2) * 0.5),
				size = V(w * 1.02, high * (b[2] - b[1]) * 1.02, 8),
				color = shade(tones[j], if i % 2 == 0 then -0.1 else 0.03),
			})
		end
	end
	return s.rig(items, { at = CFrame.new(s.at(0, -66, -170)) })
end

local function leviathan(s: Scene)
	local at, calm = s.at, s.calm
	local wave = waveWall(s)
	-- what swims in it: x of its nose, y, and how much of it you see
	local noseX, noseY = 46, 30
	local shadow = s.chain({
		count = 15,
		grow = 0,
		colors = { rgb(12, 46, 62), rgb(16, 56, 72) },
		width = function(k)
			return if k < 0.13 then 6.4 else mix(5, 1.6, k)
		end,
		curve = function(k, t)
			return wave.cf * V(noseX + k * 40, noseY + math.sin(k * 8 - t * 3) * 3.4 * smooth(k * 3), 5.8)
		end,
	})
	local eye = s.voxels({ ".yyy.", "yykyy", "yykyy", ".yyy." }, { key = { y = rgb(120, 250, 220), k = rgb(10, 30, 40) }, neon = "y", cell = 0.95, scale = 0.01, hidden = true })
	s.tick(function()
		eye.place(wave.cf * CFrame.new(noseX + 2.6, noseY + 0.8, 9.6) * CFrame.Angles(0, math.pi, 0))
	end)

	-- 1  a line on the horizon
	s.open(0.4)
	s.face(at(0, 0, -60))
	s.sound("rumble", 0.7)
	s.over(2.6, function(k)
		wave.place(CFrame.new(at(0, mix(-50, 0, smooth(k * 1.7)), mix(-170, -35, ease("out", k * 1.15)))))
	end)
	s.cam(if calm then 3 else 1.4, { from = at(4.5, 6.4, 35), to = at(3.5, 5.6, 33), look = at(0, 8, -40), lookTo = at(0, if calm then 17 else 11, -40), fov = 56, fovTo = if calm then 74 else 60 })
	if not s.beat(1.35) then
		return
	end

	-- 2  it is a wave, and the wave is not empty
	s.act("shock", 0.5)
	s.tint(rgb(120, 200, 214), 0.4, 1)
	s.beats("thud", 3, 0.42, 0.8, 0.6, 0.08)
	s.shake(0.8, 1.6)
	shadow.grow = 1
	s.over(1.3, function(k)
		noseX = mix(46, -22, ease("out", k))
	end)
	if not calm then
		s.cam(1.5, { from = at(-6.4, 3, 33), to = at(-6, 2.8, 31), look = at(-5, 14, -26), lookTo = at(-6, 24, -26), fov = 70, sway = 1.4 })
	end
	if not s.beat(1.4) then
		return
	end

	-- 3  everything holds its breath, and an eye opens
	s.quiet("rumble")
	s.slow(0.15, 0.1)
	s.sound("heartbeat", 1.5, 0.75)
	eye.show()
	eye.grow(0.05, 1, "back")
	s.after(0.3, function()
		s.sound("chime", 0.6, 0.5)
	end)
	s.cam(1, { from = at(-2, 10, 18), to = at(-12, 20, 0), look = at(-12, 28, -26), lookTo = at(-18, 30.5, -26), fov = 58, fovTo = 44 })
	if not s.beat(0.95) then
		return
	end

	-- 4  it comes through the wall
	s.slow(1, 0)
	shadow.stop()
	eye.stop()
	s.fly({ at(-2, 24, -46), at(-1, 29, -24), at(0, 25, -4), at(0, 9, 8), at(0, -20, 14) }, if calm then 2.6 else 1.9, { ease = "linear", lens = at(-50, 12, -4), speed = 6 })
	s.ribbon(true, rgb(120, 250, 230), rgb(40, 150, 170))
	wave.burst(1.5, 11)
	s.sound("impact", 1.2)
	s.sound("roar", 1)
	s.sound("splash", 1.3, 0.7)
	s.flash(rgb(226, 248, 250), 0.6, 0.35)
	s.tint(nil, 0, 0.3)
	s.shake(3, 0.8)
	s.lights(1.4, 1.4, 1, 0.1)
	local rain = s.weather("rain", { much = 0.8 })
	if calm then
		if not s.beat(0.12) then -- (until it is out of the wall, or the camera would stand in the water)
			return
		end
		whole(s, 2.2, { a = -2.2, aTo = -1.8, up = 0.02, fov = 58, fill = 0.66 })
		if not s.beat(1.78) then
			return
		end
	else
		s.cam(0.5, { from = at(-46, 10, -4), to = at(-42, 11, -5), look = at(0, 20, -12), fov = 64 })
		if not s.beat(0.42) then
			return
		end
		s.slow(0.16, 0.08)
		s.sound("whoosh", 1, 0.4)
		whole(s, 1.4, { a = -2.45, aTo = -1.9, up = -0.06, upTo = 0.1, fov = 54, fill = 0.8, fillTo = 0.86, roll = 0.08, rollTo = -0.04 })
		if not s.beat(1.35) then
			return
		end
		s.slow(1, 0.08)
		s.sound("whoosh", 1.1, 0.8)
		wave.stop() -- the camera stands where the wall was
		s.cam(1.1, { from = at(-3, 9, -35), to = at(-2, 9.5, -36), look = at(0, 14, 4), lookTo = at(0, 4, 9), fov = 70 })
		if not s.beat(0.72) then
			return
		end
	end
	s.ribbon(false)
	s.splash(at(0, 0.6, 10), 9)
	s.sound("boom", 1)
	s.sound("splash", 1.2, 0.8)
	s.shake(2.4, 0.6)
	s.wave({ at = at(0, 0.6, 10), to = 70 })
	rain.stop()
	if not s.beat(0.5) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Koi Dragon: a waterfall drops out of the sky, a little koi climbs it, and a dragon comes out of the gate
---------------------------------------------------------------------------
local function koiDragon(s: Scene)
	local at, calm = s.at, s.calm
	local GATE = 56 -- how high the gate stands
	-- the fall: strips of water that run down one block length and start again
	local link, tones = 7.4, { rgb(222, 240, 246), rgb(156, 206, 226), rgb(108, 170, 204) }
	local round = link * #tones
	local strips = {}
	local gate = s.voxels({
		{ -9, 8, 0, 2, 16, 2, "r" },
		{ 9, 8, 0, 2, 16, 2, "r" },
		{ 0, 11, 0, 21, 1.4, 1.6, "d" },
		{ 0, 15.4, 0, 25, 1.8, 3, "r" },
		{ 0, 16.8, 0, 28, 1.1, 3.8, "g" },
		{ -14, 17.8, 0, 2, 1.4, 3, "g" },
		{ 14, 17.8, 0, 2, 1.4, 3, "g" },
		{ 0, 13.2, -0.4, 3, 3, 1.6, "g" },
	}, { key = { r = rgb(214, 62, 50), d = rgb(162, 40, 42), g = rgb(250, 202, 84) }, at = CFrame.new(at(0, GATE, 4)), hidden = true })
	for i = 1, if s.low then 3 else 5 do
		local items = {}
		local count = if s.low then 3 else 5
		local wide = 15 / count
		local x = (i - (count + 1) / 2) * wide
		for j = 0, 11 do
			table.insert(items, { rel = CFrame.new(x, (j - 2) * link, math.abs(x) * 0.16 - (i % 2) * 0.4), size = V(wide * 1.02, link * 1.02, 3.4), color = tones[(j + i * 2) % 3 + 1] })
		end
		strips[i] = s.rig(items, { hidden = true })
	end
	local clouds = s.voxels({
		{ -15, 0, 0, 12, 4, 9, "w" },
		{ 15, 0.6, 0, 13, 5, 9, "w" },
		{ -21, 1.6, 2, 8, 5, 7, "s" },
		{ 22, -1, -1, 9, 4, 8, "s" },
		{ -11, -2.4, -2, 8, 3, 8, "s" },
		{ 11, -2, -2, 9, 3, 8, "s" },
	}, { key = { w = rgb(252, 246, 238), s = rgb(244, 214, 206) }, at = CFrame.new(at(0, GATE, 5)), hidden = true })
	local drop, runs = 1, 0 -- drop: 1 = still up in the sky
	s.tick(function(dt)
		runs += dt * 34
		for i, strip in strips do
			strip.place(CFrame.new(at(0, 84 * drop - (runs * (0.9 + i * 0.07)) % round, 4)))
		end
	end)

	-- 1  one drop, and then the whole sky
	s.open(0.35)
	s.weather("petals", { color = rgb(252, 214, 220), box = V(90, 60, 70), at = at(0, 34, -4), much = 1.6 })
	s.face(at(0, 0, -10))
	s.sound("bubble", 0.7, 1.7)
	s.cam(0.8, { from = at(6, 4.6, 6), to = at(5, 4.2, 9), look = at(0, 5.6, 23), lookTo = at(0, 7.5, 20), fov = 58 })
	if not s.beat(if calm then 0.7 else 0.55) then
		return
	end
	for _, strip in strips do
		strip.show()
	end
	s.over(0.45, function(k)
		drop = 1 - k * k
	end, function()
		s.sound("splash", 1.4, 0.7)
		s.sound("thud", 1, 0.7)
		s.shake(1.8, 0.6)
		s.splash(at(0, 0.6, 2), 9)
		s.act("shock", 0.2)
		s.wave({ color = rgb(156, 206, 226), to = 50 })
	end)
	s.sound("whoosh", 1, 0.7)
	s.cam(1, { from = at(17, 5, -20), to = at(15, 6, -18), look = at(0, 14, 4), lookTo = at(0, 9, 4), fov = 72 })
	if not s.beat(0.95) then
		return
	end

	-- 2  a koi, no bigger than your arm, swims up it
	gate.show()
	clouds.show()
	s.resize(7)
	local climb = if calm then 2 else 1.7
	s.swim(function(t)
		local k = math.clamp(t / climb, 0, 1)
		local y = mix(3, GATE - 8, k ^ 0.8)
		local a = k * 9
		local pos = at(math.cos(a) * 8, y, 1 - math.abs(math.sin(a)) * 6)
		return s.pose(pos, V(-math.sin(a) * 0.55, 1, 0).Unit, nil, 0), 9, 0
	end)
	s.ribbon(true, rgb(255, 226, 150), rgb(240, 96, 70))
	oneByOne(s, 7, climb / 7.6, function(i) -- higher and higher
		s.sound("coin", 0.55, 0.7 + i * 0.12)
	end)
	s.shot(climb, function(_, k)
		local fish: Vector3 = s.cf.Position
		local y = fish.Y - s.C.Y
		local far = -21 * s.fit(1.4)
		return CFrame.lookAt(at(mix(7, -7, k), math.max(y - 5, s.top + 1.4), far), at(0, y + mix(1, 4, k), 2)), mix(58, 66, k)
	end)
	if not s.beat(climb) then
		return
	end

	-- 3  the gate. It is tired. It looks up.
	s.slow(0.25, 0.1)
	s.ribbon(false)
	s.float(s.cf, 2, 1.2)
	s.sound("heartbeat", 1, 1.2)
	s.cam(0.8, { from = at(-9, GATE - 15, -16), to = at(-7, GATE - 12, -14), look = at(0, GATE + 1, 2), fov = 70 })
	if not s.beat(0.75) then
		return
	end

	-- 4  it swims through, and it is not a koi any more
	s.slow(1, 0)
	s.sound("impact", 1)
	s.sound("reveal", 1)
	s.sound("fanfare", 0.9)
	s.flash(rgb(255, 226, 150), 0.8, 0.5)
	s.shake(1.6, 0.5)
	s.sky("sunrise", 0.8)
	s.lights(1.3, 1.5, 1, 0.1)
	s.over(0.5, function(k)
		s.resize(mix(7, s.studs, ease("back", k)))
	end)
	s.ribbon(true, rgb(255, 214, 96), rgb(236, 70, 54))
	s.puff(at(0, GATE + 8, 0), 70, { color = rgb(255, 214, 96), color2 = rgb(236, 70, 54), size = 1.4, speed = 34, life = 1.4, pull = 8 })
	s.wave({ at = at(0, GATE + 8, 2), color = rgb(255, 202, 84), from = 4, to = 46, seconds = 0.9 })
	local lens = at(0, GATE + 12, -40)
	s.fly({ at(2, GATE - 3, 0), at(9, GATE + 14, -6), at(-4, GATE + 21, -10), at(-24, GATE + 15, -9) }, 2.4, { ease = "linear", lens = lens, speed = 6 })
	if not calm then
		s.cam(0.42, { from = at(-4, GATE - 2, -27), to = at(-2, GATE + 1, -32), look = at(2, GATE + 9, 0), fov = 78 })
		if not s.beat(0.55) then
			return
		end
		s.slow(0.35, 0.2)
	end
	whole(s, 1.6, { a = 0.3, aTo = -0.25, up = -0.08, upTo = 0.06, fov = 54, fill = 0.7, fillTo = 0.8, off = V(-1, -1, 0) })
	if not s.beat(1.45) then
		return
	end

	-- 5  all the way down again
	s.slow(1, 0.1)
	local top: Vector3 = s.cf.Position
	local fall = if calm then 1.5 else 1.05
	s.fly({ top, at(-6, GATE + 22, -4), at(0, GATE, 0), at(0, -24, 0) }, fall, { ease = "in", lens = at(0, 30, -60), speed = 9 })
	s.sound("whoosh", 1.2, 0.7)
	s.over(fall * 0.95, function(k) -- the last water falls with it
		drop = -1.4 * k * k
	end)
	if calm then
		s.cam(fall, { from = at(5, 12, -46), look = at(0, 64, 0), lookTo = at(0, 4, 0), ease = "in", fov = 74 })
	else
		-- the camera falls after it, always a fish length above
		s.shot(fall, function(_, k)
			local fish: Vector3 = s.cf.Position
			local far = s.fit(1.5)
			local eye = V(fish.X, math.max(fish.Y + 21 * far, s.C.Y + 24), fish.Z) - (at(0, 0, 14 * far) - at(0, 0, 0))
			return CFrame.lookAt(eye, V(fish.X, math.max(fish.Y, s.C.Y), fish.Z)) * CFrame.Angles(0, 0, 0.4 * k * k), 62
		end)
	end
	if not s.beat(fall) then
		return
	end
	s.ribbon(false)
	s.splash(at(0, 0.6, 0), 9)
	s.sound("splash", 1.3, 0.8)
	s.sound("boom", 0.8)
	for _, strip in strips do
		strip.stop()
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Galaxy Whale: it swims over you and brings the night; you are pulled up into its belly, and in there
-- floats a little sea with a ring, a little you and a little whale. Then the little whale jumps out.
---------------------------------------------------------------------------
local function galaxyWhale(s: Scene)
	local at, calm = s.at, s.calm
	local INSIDE = 150 -- the sky in its belly is a dark room high over the sea
	local ink, violet = rgb(20, 14, 48), rgb(28, 18, 62)
	local walls = {} -- (deep toward the sea side: on tall phones the camera stands far back)
	for _, w in { { 0, 0, 52, 124, 104, 2 }, { 0, 0, -112, 124, 104, 2 }, { 61, 0, -30, 2, 104, 166 }, { -61, 0, -30, 2, 104, 166 }, { 0, 51, -30, 124, 2, 166 }, { 0, -51, -30, 124, 2, 166 } } do
		table.insert(walls, { rel = CFrame.new(w[1], w[2], w[3]), size = V(w[4], w[5], w[6]), color = if #walls % 2 == 0 then ink else violet })
	end
	local room = s.rig(walls, { at = CFrame.new(at(0, INSIDE, 0)), hidden = true })
	-- a galaxy of cubes: a bright middle and two arms
	local swirl = { { rel = CFrame.new(0, 0, 0), size = V(4, 1.6, 4), color = rgb(190, 168, 150), material = Enum.Material.Neon } }
	local dust = { rgb(196, 84, 170), rgb(126, 98, 196), rgb(170, 170, 196) }
	for i = 1, if s.low then 10 else 30 do
		local k = math.ceil(i / 2) / (if s.low then 5 else 15)
		local a = k * 4.4 + (i % 2) * math.pi
		local big = mix(2.2, 0.7, k)
		table.insert(swirl, { rel = CFrame.new(math.cos(a) * (3 + 19 * k), 0, math.sin(a) * (3 + 19 * k)) * CFrame.Angles(0, -a, 0), size = V(big, big * 0.6, big * 1.7), color = dust[i % 3 + 1], material = Enum.Material.Neon })
	end
	local galaxy = s.rig(swirl, { hidden = true })
	local stars = {}
	for i = 1, if s.low then 7 else 34 do
		local a, y = i * 2.39996, ((i * 0.618) % 1 - 0.5) * 72
		local size = 0.45 + (i * 0.37) % 0.8
		table.insert(stars, { rel = CFrame.new(math.sin(a) * 46, y, 34 + math.cos(a) * 16), size = V(size, size, size), color = if i % 4 == 0 then rgb(196, 110, 176) else CatchKit.PEARL, material = Enum.Material.Neon })
	end
	local far = s.rig(stars, { at = CFrame.new(at(0, INSIDE, 0)), hidden = true })
	local tilt = CFrame.new(at(33, INSIDE + 17, 38)) * CFrame.Angles(-1.05, 0, 0.35)
	-- the little sea: your harbour again, as small as a table, on a lump of rock
	local land = {
		{ rel = CFrame.new(0, -0.5, 0), size = V(11.8, 1, 11.8), color = rgb(58, 132, 172) },
		{ rel = CFrame.new(0, -0.56, 0) * CFrame.Angles(0, math.pi / 4, 0), size = V(11.8, 1, 11.8), color = rgb(50, 118, 158) },
		{ rel = CFrame.new(0, -1.9, 0), size = V(10, 1.8, 10), color = rgb(92, 76, 112) },
		{ rel = CFrame.new(0.6, -3.5, 0.4), size = V(5, 1.6, 5), color = rgb(70, 58, 90) },
	}
	local stones = if s.low then 8 else 14
	for i = 1, stones do
		local a = i / stones * TAU
		table.insert(land, { rel = CFrame.Angles(0, a, 0) * CFrame.new(0, 0.3, 7.2), size = V(if s.low then 3.6 else 2.4, 0.8 + (i % 3) * 0.2, 1.3), color = if i % 2 == 0 then rgb(206, 190, 160) else rgb(176, 160, 138) })
	end
	local small = at(0, INSIDE - 4, 8)
	local world = s.rig(land, { at = CFrame.new(small), hidden = true })
	local feet = at(0, INSIDE - 3.3, 15.2)
	local you = s.figure({ color = rgb(250, 232, 190), alpha = 0, scale = 0.5, at = CFrame.lookAt(feet, at(0, INSIDE - 3.3, 0)), hidden = true })
	s.tick(function(_, t)
		if not galaxy.hidden then
			galaxy.place(tilt * CFrame.Angles(0, t * 0.5, 0))
		end
	end)

	-- 1  a shadow: it is as long as the harbour, and behind it the day goes out
	s.open(0.4)
	s.resize(46)
	s.sound("starship", 1, 0.55)
	s.sound("rumble", 0.5)
	s.fly({ at(-6, 25, -38), at(-2, 24, -12), at(0, 23, 8), at(0, 23, 24) }, 3, { ease = "linear", speed = 1.6 })
	s.after(0.5, function()
		s.sky("night", 1.3)
		s.act("shock", 0.5)
	end)
	s.lights(1.2, 0.8, 1)
	s.cam(1.7, { from = at(4, 1.8, 2), to = at(2, 1.9, 0), look = at(0, 10, 24), lookTo = at(0, 24, 7), fov = 78, fovTo = 88, fit = false })
	if not s.beat(1.65) then
		return
	end

	-- 2  up, into it
	s.quiet("rumble")
	s.sound("whoosh", 1, 0.45)
	s.weather("stars", { much = 2.4, color = rgb(255, 255, 255), color2 = rgb(255, 150, 226), box = V(30, 14, 30), at = at(0, 12, 2) })
	s.shot(0.75, function(_, k)
		local belly: Vector3 = s.cf.Position
		return CFrame.lookAt(at(0, mix(2, 14, k ^ 2), 0), V(belly.X, belly.Y, belly.Z), Vector3.zAxis), mix(84, 60, k)
	end)
	s.after(0.5, function()
		s.black(1, 0.2)
	end)
	if not s.beat(0.75) then
		return
	end

	-- 3  a whole sky in there, and a little sea in the middle of it. Quiet. A very small whale hops over it
	s.hideFish()
	for _, rig in { room, far, galaxy, world, you } do
		rig.show()
	end
	s.resize(5)
	s.black(0, 0.35)
	s.tint(rgb(196, 176, 255), 0.2, 0.2)
	s.weather("stars", { much = 0.8, color = rgb(255, 255, 255), color2 = rgb(200, 180, 255), box = V(80, 60, 30), at = at(0, INSIDE, 30) })
	s.cam(if calm then 4.4 else 1.7, { from = at(9, INSIDE + 4, -30), to = if calm then at(3, INSIDE + 3, -26) else at(-2, INSIDE + 1.5, -12), look = at(0, INSIDE - 2, 8), lookTo = at(0, INSIDE - (if calm then 0 else 2), 8), fov = if calm then 50 else 48 })
	s.after(0.3, function()
		s.sound("bubble", 0.7, 1.7)
		s.fly({ at(-5, INSIDE - 5.4, 7), at(-2.6, INSIDE + 0.6, 7), at(2.6, INSIDE + 0.6, 7), at(5, INSIDE - 5.4, 7) }, 0.95, { ease = "linear", lens = at(0, INSIDE, -30), speed = 12 })
	end)
	s.after(1.2, function() -- plop
		s.hideFish()
		s.sound("splash", 0.5, 2)
		s.puff(at(4.6, INSIDE - 3.6, 7), 14, { kind = "spark", color = rgb(236, 246, 250), color2 = rgb(150, 206, 226), size = 0.7, speed = 7, pull = -14, life = 0.5 })
	end)
	if not s.beat(if calm then 2 else 1.6) then
		return
	end
	-- ...and jumps out of its little world, as big as it really is
	s.sound("reveal", 1)
	s.sound("starship", 0.8, 0.8)
	s.flash(rgb(226, 206, 255), 0.45, 0.4)
	s.puff(at(0, INSIDE - 3, 7), 60, { kind = "spark", color = rgb(255, 255, 255), color2 = rgb(255, 130, 220), size = 2.4, speed = 22, reach = 8, pull = 0, life = 1.2 })
	s.lights(1.5, 1.6, 1)
	local rise = if calm then 3 else 6
	s.fly({ at(0, INSIDE - 5, 7), at(-4, INSIDE + rise / 2, 5), at(3, INSIDE + rise, 4), at(if calm then 8 else 13, INSIDE + rise - 1, 3) }, 3.2, { ease = "out", lens = at(0, INSIDE, -34), speed = 2.4 })
	s.over(0.8, function(k)
		s.resize(mix(5, s.studs, ease("back", k)))
	end)
	s.ribbon(true, rgb(255, 150, 226), rgb(120, 100, 230))
	if not calm then
		whole(s, 1.7, { a = 0.1, aTo = -0.5, up = 0.02, upTo = 0.14, fov = 50, fill = 0.74, fillTo = 0.82 })
	end
	if not s.beat(1.65) then
		return
	end

	-- 4  back on the ring: one star comes down for you
	s.black(1, 0.12)
	if not s.beat(0.14) then
		return
	end
	s.hideFish()
	s.ribbon(false)
	for _, rig in { room, far, galaxy, world, you } do
		rig.stop()
	end
	s.resize(s.studs)
	s.tint(nil, 0, 0.1)
	s.black(0, 0.25)
	local star = s.voxels({ "..w..", "..w..", "wwwww", "..w..", "..w.." }, { neon = "w", key = { w = CatchKit.PEARL }, cell = 0.8 })
	s.over(0.55, function(k)
		star.place(CFrame.new(at(mix(26, 0, k), mix(52, 1, k * k), mix(26, 2, k))) * CFrame.Angles(0, 0, k * 6))
	end, function()
		star.stop()
		s.sound("splash", 1, 1.2)
		s.sound("coin", 0.8, 0.8)
		s.splash(at(0, 0.6, 2), 5)
		s.wave({ color = rgb(196, 110, 176), to = 48 })
		s.puff(at(0, 2, 2), 50, { kind = "spark", color = rgb(255, 255, 255), color2 = rgb(255, 130, 220), size = 2, speed = 20, pull = -4 })
	end)
	s.sound("whoosh", 0.8, 1.3)
	s.cam(0.9, { from = at(-10, 7.6, -31), look = at(4, 12, 6), lookTo = at(0, 6, 6), fov = 66 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Thousand-Eye Angler: a kind little light in the dark. Then an eye opens. Then all of them.
---------------------------------------------------------------------------
-- eyes that open, look at something and blink: { at, size, open 0..1, look } each, four blocks per eye
local function eyeCrowd(s: Scene, count: number): any
	local crowd: any = { list = {}, look = s.at(0, 5, 24) }
	for i = 1, count do
		local parts = {}
		local iris = if i % 3 == 0 then rgb(236, 96, 150) else rgb(250, 232, 110)
		for j, c in { CatchKit.PEARL, CatchKit.PEARL, CatchKit.tone(iris), rgb(16, 10, 20) } do
			local p = s.take(V(0.1, 0.1, 0.1), c, if j < 4 then Enum.Material.Neon else nil)
			if p then
				p.CFrame = CFrame.new(0, -260, 0)
				parts[j] = p
			end
		end
		crowd.list[i] = { parts = parts, at = Vector3.zero, size = 2, open = 0, sized = -1, look = nil }
	end
	local moved, to = {}, {}
	s.tick(function(_, t)
		table.clear(moved)
		table.clear(to)
		for i, e in crowd.list do
			local shut = e.open < 0.04
			local z = e.size
			if not shut and math.abs(e.open - e.sized) > 0.02 then
				e.sized = e.open
				local sizes = { V(z * 1.9, z * 0.66 * e.open, 0.3), V(z * 1.2, z * 1.1 * e.open, 0.3), V(z * 0.72, z * 0.86 * e.open, 0.3), V(z * 0.34, z * 0.5 * e.open, 0.3) }
				for j, p in e.parts do
					p.Size = sizes[j]
				end
			end
			local aim: Vector3 = e.look or crowd.look
			local cf = CFrame.lookAt(e.at + V(0, math.sin(t * 1.2 + i) * 0.3, 0), aim)
			for j, p in e.parts do
				table.insert(moved, p)
				table.insert(to, if shut then CFrame.new(0, -260, 0) else cf * CFrame.new(0, 0, -0.07 * j))
			end
		end
		if #moved > 0 then
			workspace:BulkMoveTo(moved, to, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end)
	function crowd.open(i: number, seconds: number, want: number)
		local e = crowd.list[i]
		if e then
			local from = e.open
			s.over(seconds, function(k)
				e.open = mix(from, want, ease("back", k))
			end)
		end
	end
	return crowd
end

local function thousandEye(s: Scene)
	local at, calm = s.at, s.calm
	local lure = s.voxels({ ".c.", "cwc", ".c." }, { neon = "wc", key = { w = rgb(255, 240, 180), c = rgb(230, 170, 70) }, cell = 0.7, depth = 1, hidden = true })
	local many = if s.low then 9 else 18
	s.warm(many * 4)
	local lamp = at(4.5, 9.5, 8)
	s.tick(function(_, t)
		lure.place(CFrame.new(lamp + V(math.sin(t * 1.9) * 0.9, math.sin(t * 2.7) * 0.5, 0)) * CFrame.Angles(0, 0, math.sin(t * 1.9) * 0.4))
	end)
	local stalk = s.chain({ count = 9, width = 0.5, tip = 0.8, colors = { rgb(92, 40, 74), rgb(70, 28, 60) }, curve = function(k)
		return lure.cf.Position + V(0, 0.5 + 13 * k, 7 * k * k)
	end })

	-- 1  it hums. It is warm. You want to touch it.
	s.open(0.8)
	s.lights(0.1, 0.1, 0.5, 0)
	s.tint(rgb(110, 90, 170), 0.6, 0)
	s.stand()
	lure.show()
	s.weather("motes", { much = 0.8, color = rgb(255, 232, 160), box = V(16, 10, 16), at = at(0, 8, 8) })
	oneByOne(s, 4, 0.36, function(i)
		s.sound("chime", 0.45, ({ 1.5, 1.7, 1.35, 1.9 })[i])
	end)
	s.over(1.5, function(k)
		lamp = at(mix(4.5, 0.5, k), mix(9.5, 6.4, k), mix(8, 16, smooth(k)))
	end)
	s.cam(1.5, { from = at(-7, 5.6, -8), to = at(-4.5, 5.2, 3), look = at(2.5, 7.4, 13), lookTo = at(0.3, 6, 20), fov = 54 })
	if not s.beat(1.4) then
		return
	end

	-- 2  from behind you: one eye. Two. Too many to count.
	local eyes = eyeCrowd(s, many)
	for i, e in eyes.list do
		local a = (i * 0.618) % 1
		local wide = if s.fit() > 1.2 then 24 else 62
		e.at = at((a - 0.5) * wide, 5 + (i * 0.37 % 1) * 17, -6 - (i * 0.71 % 1) * 20)
		e.size = 1.9 + (i * 0.43 % 1) * 2.4
		e.look = e.at + V(math.sin(i * 3) * 6, math.cos(i * 5) * 3, 14) -- (they don't look at you yet)
	end
	eyes.list[1].at, eyes.list[1].size = at(0, 14, -16), 5
	local when = 0
	for i = 1, many do
		when = if i <= 4 then (i - 1) * 0.3 else when + (if s.low then 0.07 else 0.035)
		s.after(0.15 + when, function()
			eyes.open(i, 0.22, 1)
			if i <= 4 or i % 3 == 0 then
				s.sound("tick", 1.4, 0.6 + 0.04 * i)
			end
		end)
	end
	s.after(0.3, function()
		s.act("shock", 0.6)
	end)
	s.cam(2.3, { from = at(7.5, 7.4, 33), to = at(5.6, 7, 31.5), look = at(-2, 9.5, -10), lookTo = at(-3, 12, -10), fov = 64 })
	if not s.beat(if calm then 1.75 else 1.6) then
		return
	end

	-- 3  they all look at you. Nobody makes a sound.
	s.sound("thud", 0.7, 0.6)
	for _, e in eyes.list do
		e.look = nil
	end
	eyes.look = s.head()
	s.puff(at(0, 7, 12), 10, { color = rgb(255, 232, 160), speed = 5, pull = 0 })
	if not s.beat(0.6) then
		return
	end
	-- ...and shut. The light goes out.
	for i = 1, many do
		eyes.open(i, 0.07, 0)
	end
	lure.hide()
	stalk.stop()
	s.sound("close", 1.2, 0.5)
	s.black(1, 0.1)
	if not s.beat(0.45) then
		return
	end

	-- 4  THERE
	s.tint(rgb(255, 214, 226), 0.2, 0.1)
	s.lights(1.7, 1.8, 1, 0)
	s.swim(function(t)
		local cam = workspace.CurrentCamera
		local pos = at(0, 11 + math.sin(t * 1.6) * 0.4, mix(9, 1, ease("out", t / 0.4)))
		return s.pose(pos, V(0.9, 0.02, -0.5 + 0.22 * smooth(t / 1.4)).Unit, cam and cam.CFrame.Position), 3, 0
	end)
	for i, e in eyes.list do -- a crown of eyes round it
		local a = (i - 0.5) / many * TAU
		local r = 15 + (i % 2) * 5
		e.at = at(math.sin(a) * r * 1.35, 12 + math.cos(a) * r * 0.86, 15)
		if e.at.Y < s.C.Y + 3 then
			e.at += V(0, 7, 0)
		end
		e.size = 2.2 + (i % 3) * 0.9
	end
	eyes.look = at(0, 11, -40)
	s.black(0, 0.07)
	s.flash(rgb(255, 236, 160), 0.55, 0.3)
	s.sound("impact", 1.2)
	s.sound("roar", 0.9, 1.25)
	s.shake(2.6, 0.6)
	s.wave({ color = rgb(236, 96, 150), to = 60 })
	for i = 1, many do
		s.after(0.15 + i * 0.03, function()
			eyes.open(i, 0.2, 1)
		end)
	end
	whole(s, 2, { a = 0.35, aTo = -0.05, up = -0.05, upTo = 0.03, fov = 52, fovTo = 48, fill = 0.62, fillTo = 0.74, roll = 0.05, rollTo = 0 })
	if not s.beat(1) then
		return
	end
	-- (one blink, all together)
	for i = 1, many do
		eyes.open(i, 0.08, 0)
		s.after(0.14, function()
			eyes.open(i, 0.1, 1)
		end)
	end
	s.sound("tick", 1.6, 0.5)
	if not s.beat(0.75) then
		return
	end

	-- 5  it snaps, and the picture is gone
	local from: CFrame = s.cf
	local goal: Vector3 = workspace.CurrentCamera.CFrame.Position
	s.swim(function(t)
		local k = ease("in", t / 0.3)
		local pos = from.Position:Lerp(goal, k * 0.8)
		return s.pose(pos, from.LookVector:Lerp((goal - from.Position).Unit, math.min(k * 3, 0.97)).Unit, goal), 10, 0
	end)
	s.sound("whoosh", 1.2, 0.7)
	s.after(0.22, function()
		s.black(1, 0.05)
		s.sound("crack3", 1, 0.7)
	end)
	if not s.beat(0.55) then
		return
	end
	for _, e in eyes.list do
		e.open = 0
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Hydra Serpent: you pull one head out of the water. Two. Three. And they all want you.
---------------------------------------------------------------------------
local HYDRA = {
	{ 0, 0.5, 0.6, 3, 2, 3, "g" }, -- skull
	{ 0, 0.1, -1.8, 2.2, 1.2, 2.2, "l" }, -- snout
	{ 0, -0.95, -1.1, 1.9, 0.6, 2.8, "d" }, -- jaw
	{ 1.35, 1, -0.6, 0.6, 0.7, 0.8, "y", true },
	{ -1.35, 1, -0.6, 0.6, 0.7, 0.8, "y", true },
	{ 0.7, -0.5, -2.6, 0.3, 0.6, 0.3, "w" },
	{ -0.7, -0.5, -2.6, 0.3, 0.6, 0.3, "w" },
	{ 0, 1.9, 0.9, 0.5, 1.1, 2, "l" }, -- crest
	{ 1, 1.9, 1.7, 0.5, 1.2, 0.6, "l" },
	{ -1, 1.9, 1.7, 0.5, 1.2, 0.6, "l" },
}

local function hydra(s: Scene)
	local at, calm = s.at, s.calm
	local key = { g = rgb(58, 150, 82), l = rgb(150, 236, 108), d = rgb(28, 78, 46), y = rgb(255, 214, 80), w = rgb(244, 246, 230) }
	local PLACES = { at(0, 13.5, -1), at(9, 11, -3), at(-9, 12, -3) }
	local heads, necks, up = {}, {}, { 0, 0, 0 }
	local lunge = 0
	local look = { at(-4, 7, -40), at(22, 6, -34), at(-22, 6, -34) }
	local function headAt(i: number, t: number): Vector3
		local rest = PLACES[i] + V(math.sin(t * 1.3 + i * 2) * 0.8, math.sin(t * 1.9 + i) * 0.5, 0)
		local pos = at((i - 2) * -1.5, -5, 3):Lerp(rest, up[i])
		local cam = workspace.CurrentCamera
		if lunge > 0 and cam then
			local side = ({ 0, -2.4, 2.4 })[i]
			pos = pos:Lerp(cam.CFrame * V(side, 0.4 - math.abs(side) * 0.3, -4.5), lunge)
		end
		return pos
	end
	for i = 1, 3 do
		heads[i] = s.voxels(HYDRA, { key = key, neon = "y", cell = 1.35, hidden = true })
		necks[i] = s.chain({ count = 11, width = 2.7, tip = 0.75, colors = { key.g, shade(key.g, -0.2), key.l }, grow = 0, curve = function(k, t)
			local a, b = at((i - 2) * -2.5, -3, 5), headAt(i, t) + V(0, 0, 1.6)
			-- an S out of the water
			return a:Lerp(b, k) + V(0, math.sin(k * math.pi) * 1.5, math.sin(k * math.pi * 2) * -4.2)
		end })
	end
	s.tick(function(_, t)
		for i, h in heads do
			local pos = headAt(i, t)
			h.place(CFrame.lookAt(pos, look[i]) * CFrame.Angles(math.sin(t * 3 + i) * 0.06, 0, math.sin(t * 1.7 + i * 2) * 0.12))
		end
	end)
	local function rise(i: number, word: string)
		heads[i].show()
		necks[i].grow = 1
		s.over(0.45, function(k)
			up[i] = ease("back", k)
		end)
		s.splash(at((i - 2) * -2, 0.6, 2), 6)
		s.sound("splash", 1, 1.2 - i * 0.12)
		s.sound("impact", 0.7, 1.25 - i * 0.12)
		s.shake(0.8 + i * 0.4, 0.4)
		s.kick(6, 0.4)
		s.words(word, 0.62, { style = "slam", y = 520, size = 62 + i * 12, color = key.l })
	end

	-- 1  one bite on the line
	s.hook({ open = 0.3 })
	s.boil(2)
	local lift = (s.fit(1.6) - 1) * 8 -- on a phone the camera is further away: over the lanterns
	s.cam(if calm then 3.6 else 1.2, { from = at(-6, 5 + lift, -21), to = if calm then at(-2, 9 + lift, -33) else at(-5, 5 + lift, -24), look = at(0, 4.5, 14), lookTo = at(0, 8.5, 1), fov = 62, fovTo = 68 })
	if not s.beat(0.55) then
		return
	end
	s.letGo()
	s.act("shock", 0.2)
	rise(1, "ONE HEAD!")
	if not s.beat(if calm then 0.95 else 0.75) then
		return
	end

	-- 2  two
	rise(2, "TWO HEADS!")
	if not calm then
		s.cam(0.8, { from = at(13, 6.5 + lift, -21), to = at(12, 7 + lift, -22.5), look = at(3, 8, 2), fov = 66 })
	end
	if not s.beat(if calm then 0.95 else 0.7) then
		return
	end

	-- 3  three
	rise(3, "THREE HEADS!")
	if not calm then
		s.cam(0.8, { from = at(-1, 5 + lift, -23), to = at(0, 4.4 + lift, -25), look = at(0, 8, 2), fov = 72 })
	end
	if not s.beat(if calm then 0.95 else 0.7) then
		return
	end

	-- 4  they look at each other. They have made up their mind.
	look[2], look[3] = PLACES[1], PLACES[1]
	s.sound("heartbeat", 1.3, 0.8)
	s.after(0.55, function()
		look[1], look[2], look[3] = s.head(), s.head(), s.head()
		s.sound("tick", 1.5, 0.5)
	end)
	s.cam(1, { from = at(3, 8.5, 32), to = at(2, 7.6, 30.5), look = at(0, 9.5, 0), fov = 56 })
	if not s.beat(0.95) then
		return
	end

	-- 5  SNAP
	if calm then
		s.black(1, 0.5)
		if not s.beat(0.55) then
			return
		end
	else
		s.sound("whoosh", 1.3, 0.6)
		s.over(0.2, function(k)
			lunge = ease("in", k)
			for i = 1, 3 do
				look[i] = workspace.CurrentCamera.CFrame.Position
			end
		end)
		s.after(0.17, function()
			s.black(1, 0.05)
			s.sound("crack2", 1.2, 0.7)
		end)
		if not s.beat(0.4) then
			return
		end
	end
	for i = 1, 3 do
		heads[i].stop()
		necks[i].stop()
	end

	-- 6  the whole beast in one leap: three of it, side by side
	local twins = s.copies(2, { color = key.g, alpha = 0, parts = 22 })
	local arc = { at(20, -10, 5), at(1, 33, 1), at(-20, -13, -3) }
	local long = if calm then 2.4 else 1.5
	local lens = at(0, 8, -40)
	local function leapAt(t: number, side: number): CFrame
		local pos, dir = CatchKit.bezier(arc, math.clamp(t / long, 0, 1))
		local weave = math.sin(t * 5 + side * 2) * 0.7
		return s.pose(pos + V(0, side * 3.6 + weave, math.abs(side) * 4), dir, lens, side * 0.1)
	end
	s.swim(function(t)
		twins.place(1, leapAt(t - 0.1, 1))
		twins.place(2, leapAt(t - 0.16, -1))
		return leapAt(t, 0), 8, 0
	end)
	s.black(0, 0.1)
	s.flash(key.l, 0.4, 0.25)
	s.sound("roar", 1, 1.1)
	s.sound("splash", 1.2, 0.8)
	s.lights(1.4, 1.5, 1, 0)
	s.ribbon(true, rgb(255, 214, 80), key.g)
	s.splash(at(16, 0.6, 5), 8)
	if calm then
		whole(s, 2.6, { a = 0.1, aTo = -0.1, up = 0, fov = 60, fill = 0.55 })
		if not s.beat(1.95) then
			return
		end
	else
		s.cam(0.4, { from = at(3, 5.5, -32), look = "fish", fov = 74 })
		if not s.beat(0.4) then
			return
		end
		s.slow(0.2, 0.08)
		s.sound("whoosh", 1, 0.45)
		whole(s, 1.5, { a = 0.3, aTo = -0.3, up = -0.08, upTo = 0.1, fov = 54, fill = 0.66, fillTo = 0.72 })
		if not s.beat(1.4) then
			return
		end
		s.slow(1, 0.05)
		s.cam(0.7, { from = at(1, 8, -33), look = at(-8, 9, 0), lookTo = at(-17, 3, -2), fov = 70 })
		if not s.beat(0.35) then
			return
		end
	end
	s.ribbon(false)
	oneByOne(s, 3, 0.13, function(i) -- one, two, three
		s.splash(at(-13.5 - i, 0.6, -6 + i * 2), 5 + i)
		s.sound("splash", 1, 1.3 - i * 0.15)
	end)
	if not s.beat(if calm then 0.7 else 0.5) then
		return
	end
	twins.stop()
	s.calmSea(1.3, "NEVER COUNT ON ONE...")
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Coral Golem: the reef climbs out of the sea, block by block, and stands up
---------------------------------------------------------------------------
local function coralGolem(s: Scene)
	local at, calm = s.at, s.calm
	local key = { a = rgb(255, 122, 138), b = rgb(222, 84, 110), c = rgb(255, 208, 164), t = rgb(60, 214, 188), s = rgb(178, 150, 150), y = rgb(90, 240, 210) }
	local spot = CFrame.new(at(0, 0.6, 5))
	local o = { key = key, neon = "y", cell = 1.12, at = spot, hidden = true }
	-- y = cells over the water, so all four share one place
	local body = {
		s.voxels({ -- legs
			{ 2.6, 1, -0.3, 3.4, 2, 4, "s" },
			{ -2.6, 1, -0.3, 3.4, 2, 4, "s" },
			{ 2.4, 3.6, 0, 2.6, 3.4, 2.8, "b" },
			{ -2.4, 3.6, 0, 2.6, 3.4, 2.8, "b" },
			{ 3.6, 3.2, -1.3, 0.9, 1.6, 0.9, "t" },
			{ -3.4, 4, -1.4, 0.8, 1.2, 0.8, "c" },
		}, o),
		s.voxels({ -- trunk
			{ 0, 6.4, 0, 6.4, 2.4, 4, "b" },
			{ 0, 9.6, 0, 8.6, 4.2, 5, "a" },
			{ 0, 9.4, -2.7, 3.6, 2.6, 0.8, "c" },
			{ 0, 9.4, -3.2, 1.6, 1.4, 0.6, "y", true },
			{ 3.2, 12.2, 0.8, 2.2, 1.6, 2.4, "t" },
			{ -3, 12.4, 0.6, 1.6, 2.2, 1.6, "c" },
		}, o),
		s.voxels({ -- arms
			{ 5.6, 10.4, 0, 2.8, 3, 3, "b" },
			{ -5.6, 10.4, 0, 2.8, 3, 3, "b" },
			{ 6.2, 7.2, -0.4, 2.2, 3.6, 2.2, "a" },
			{ -6.2, 7.2, -0.4, 2.2, 3.6, 2.2, "a" },
			{ 6.3, 4.2, -0.8, 3.4, 2.8, 3.4, "s" },
			{ -6.3, 4.2, -0.8, 3.4, 2.8, 3.4, "s" },
			{ 7, 12.6, 0, 0.9, 2.2, 0.9, "c" },
			{ -7, 12.8, 0, 0.9, 2.6, 0.9, "t" },
		}, o),
		s.voxels({ -- head
			{ 0, 13.6, -0.6, 4, 3.2, 3.6, "a" },
			{ 1, 13.9, -2.5, 0.9, 0.7, 0.4, "y", true },
			{ -1, 13.9, -2.5, 0.9, 0.7, 0.4, "y", true },
			{ 0, 12.5, -2.1, 2.8, 0.8, 1.2, "b" },
			{ 1.6, 16.4, -0.4, 0.9, 2.6, 0.9, "c" },
			{ 2.7, 16.8, -0.4, 1.6, 0.8, 0.8, "c" },
			{ -1.4, 16.6, -0.4, 0.9, 3, 0.9, "t" },
			{ -2.5, 17.2, -0.4, 1.6, 0.8, 0.8, "t" },
		}, o),
	}
	local turn = 0
	local lean = 0
	s.tick(function(dt)
		for _, rig in body do
			if rig.apart > 0.02 then -- loose blocks go round the ring
				turn += dt * 0.28
				rig.place(spot * CFrame.Angles(0, turn, 0))
			else
				rig.place(spot * CFrame.Angles(-lean, 0, 0))
			end
		end
	end)

	-- 1  plop. plop. Bits of reef pop up and float round the ring.
	s.open(0.35)
	s.weather("bubbles", { much = 1.4 })
	for i, rig in body do
		s.after((i - 1) * 0.16, function()
			rig.show()
			rig.spread(15)
			s.over(0.5, function(k)
				rig.scale(mix(0.05, 0.85, ease("back", k)))
			end)
		end)
	end
	oneByOne(s, 7, 0.15, function(i)
		s.sound("bubble", 0.7, 0.9 + (i * 5 % 7) * 0.13)
		local a = i * 2.4
		s.splash(s.round(a, 12, 0.6), 2)
	end)
	s.after(0.5, function()
		s.act("shock", 0.7)
	end)
	local lift = (s.fit(1.6) - 1) * 8 -- on a phone the camera is further away: over the lanterns
	s.cam(if calm then 2.6 else 1.3, { from = at(15, 6 + lift, -15), to = at(8, 5 + lift, if calm then -31 else -12), look = at(-1, 6, 14), lookTo = if calm then at(0, 9, 5) else at(-2, 6, 14), fov = 66 })
	if not s.beat(1.25) then
		return
	end

	-- 2  legs. Trunk. Arms. Head. Clack.
	local gap = if calm then 0.32 else 0.27
	for i, rig in body do
		s.after((i - 1) * gap, function()
			rig.scale(1)
			s.over(0.3, function(k)
				rig.spread(15 * (1 - ease("in", k)))
				if k >= 1 then
					rig.place(spot)
				end
			end)
		end)
		s.after((i - 1) * gap + 0.29, function()
			s.sound("thud", 1, 0.75 + i * 0.1)
			s.sound("crack" .. (i - 1) % 3 + 1, 0.9, 0.8 + i * 0.08)
			s.shake(1.8 - i * 0.2, 0.25)
			s.puff(at(0, i * 3.6, 3), 22, { color = key.c, color2 = key.b, speed = 16 })
			if i == 1 then
				s.splash(at(3, 0.6, 5), 5)
				s.splash(at(-3, 0.6, 5), 5)
			end
		end)
	end
	if not calm then
		s.orbit(1.35, { at = at(0, 5, 5), radius = 27, radiusTo = 31, height = 4, heightTo = 2, a = -0.7, b = 0.15, fov = 60, fovTo = 68 })
	end
	if not s.beat(1.35) then
		return
	end

	-- 3  it looks down. You look up. It has no idea what you are.
	s.over(0.7, function(k)
		lean = -0.2 * smooth(k)
	end)
	spot = spot * CFrame.Angles(0, math.pi, 0)
	s.sound("rumble", 0.35, 1.2)
	s.sound("chime", 0.5, 0.7)
	s.cam(1, { from = at(7.5, 3.6, 32), to = at(6.5, 3.4, 31), look = at(0, 9, 10), lookTo = at(0, 11, 8), fov = 70 })
	if not s.beat(0.95) then
		return
	end

	-- 4  and out of its chest...
	s.quiet("rumble")
	s.sound("impact", 1.2)
	s.sound("crack3", 1.2, 0.8)
	s.sound("reveal", 0.9)
	s.flash(key.c, 0.7, 0.4)
	s.shake(3, 0.7)
	s.kick(12, 0.6)
	s.wave({ at = at(0, 9, 5), color = key.t, from = 3, to = 44, seconds = 0.7 })
	s.puff(at(0, 9, 5), 80, { color = key.a, color2 = key.t, size = 1.3, speed = 36, life = 1.2 })
	turn = 0
	for i, rig in body do
		s.over(0.5, function(k)
			rig.spread(mix(1, 12 + i, ease("out", k)))
			rig.scale(mix(1, 0.55, k))
		end)
	end
	spot = CFrame.new(at(0, 1.5, 16)) -- (behind it, so nothing hides it)
	s.lights(1.35, 1.4, 1, 0.1)
	s.swim(function(t)
		local pos = at(0, 10.5 + math.sin(t * 1.5) * 0.5, mix(5, -4, ease("out", t / 0.5)))
		return s.pose(pos, V(0.94, 0.05, -0.34).Unit), 3.5, 0
	end)
	whole(s, 2, { a = 0.5, aTo = -0.2, up = 0.04, upTo = 0.12, fov = 50, fill = 0.72, fillTo = 0.8 })
	if not s.beat(if calm then 2.1 else 1.85) then
		return
	end

	-- 5  it drops like a rock
	local from: CFrame = s.cf
	for _, rig in body do
		rig.burst(0.9, 15)
	end
	s.swim(function(t)
		return from + V(0, 1.6 * math.sin(math.min(t / 0.25, 1) * math.pi / 2) - 70 * math.max(t - 0.2, 0) ^ 2, 0), 1, 0
	end)
	s.after(0.52, function()
		s.splash(at(0, 0.6, -4), 9)
		s.sound("splash", 1.2, 0.7)
		s.sound("thud", 1.2, 0.5)
		s.shake(2.4, 0.5)
		s.wave({ at = at(0, 0.6, -4), to = 50 })
	end)
	s.cam(1, { from = at(-13, 11, -31), to = at(-12, 10, -30), look = at(0, 7, 0), lookTo = at(0, 3, 0), fov = 66 })
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Thunder Ray: lightning so slow you can watch it grow, and something slides down it
---------------------------------------------------------------------------
local function thunderRay(s: Scene)
	local at, calm = s.at, s.calm
	-- the bolt, from the cloud to the middle of the ring
	local way = { at(14, 60, 26), at(4, 52, 23), at(15, 44, 18), at(1, 35, 15), at(11, 27, 9), at(-5, 19, 7), at(5, 10.5, 2), at(0, 0.5, 0) }
	local glow = { rgb(246, 240, 190), rgb(255, 232, 90), rgb(150, 226, 246) }
	local function onBolt(k: number): Vector3
		local q = math.clamp(k, 0, 1) * (#way - 1)
		local i = math.min(math.floor(q) + 1, #way - 1)
		return way[i]:Lerp(way[i + 1], q - (i - 1))
	end
	local bolt = s.chain({ count = 28, width = 1.7, tip = 0.8, neon = true, colors = glow, grow = 0, curve = onBolt })
	local forks = {}
	for i, f in { { 2, -14, -12 }, { 4, -13, -14 }, { 5, 14, -12 }, { 6, -13, -12 } } do
		local root: Vector3 = way[f[1] + 1]
		forks[i] = s.chain({ count = 5, width = 0.9, tip = 0.4, neon = true, colors = { glow[3], glow[1] }, grow = 0, curve = function(k)
			return root + V(f[2] * k, f[3] * k + (if k > 0.3 and k < 0.75 then 2.6 else 0), 0)
		end })
	end
	local cloud = s.voxels({ { 0, 0, 0, 34, 6, 16, "d" }, { 12, 4, 2, 16, 5, 12, "e" }, { -10, 3.6, 1, 18, 5, 12, "d" }, { 2, -3.4, -2, 18, 2.4, 10, "e" } }, { key = { d = rgb(52, 58, 88), e = rgb(74, 82, 116) }, at = CFrame.new(at(13, 64, 27)), hidden = true })
	s.warm(16)

	-- 1  the storm counts: one... two...
	s.open(0.3)
	cloud.show()
	local rain = s.weather("rain", { much = 1.3 })
	s.act("brace", 0.4)
	s.sound("thunder", 0.7, 0.8)
	oneByOne(s, 2, 0.5, function(i)
		s.flash(rgb(214, 232, 255), 0.35, 0.2)
		local x = if i == 1 then 34 else -30
		s.bolt(at(x, 70, 90), at(x * 0.8, 1, 84), { color = glow[3], width = 1.3 })
		s.sound("boom", 0.5, 1.4)
	end)
	s.cam(1.15, { from = at(-5, 4, 9), to = at(-3.6, 3.8, 12.5), look = at(0, 6, 24), lookTo = at(0, 7.4, 24), fov = 66, sway = 1.6 })
	if not s.beat(1.1) then
		return
	end

	-- 2  the third one forgets to be fast. The rain hangs still.
	s.quiet("thunder")
	s.slow(0.12, 0.05)
	s.grey(0.45, 0.2)
	s.act("stand", 0.6)
	local crawl = if calm then 1.9 else 1.6
	bolt.reach(crawl * 0.118, 1, "linear")
	for i, fork in forks do
		s.after(crawl * (0.18 + i * 0.16), function()
			fork.reach(0.05, 1)
		end)
	end
	oneByOne(s, 7, crawl / 7, function(i) -- it cracks its way down
		s.sound("tick", 1.5, 1.8 - i * 0.15)
		s.sound("crack1", 0.35, 1.5 - i * 0.08)
	end)
	s.shot(crawl, function(_, k)
		local tip = onBolt(bolt.grow)
		return CFrame.lookAt(at(mix(-9, -5, k), 2.4, -15 * s.fit(1.5)), at(5, 34, 14):Lerp(tip, 0.6)), mix(56, 72, k)
	end)
	if not s.beat(crawl) then
		return
	end

	-- 3  touch down, and it slides
	s.slow(if calm then 0.8 else 1, 0)
	s.grey(0, 0.1)
	s.sound("impact", 1.1)
	s.sound("thunder", 1, 1.1)
	s.flash(rgb(255, 244, 190), 0.7, 0.3)
	s.shake(2, 0.5)
	s.lights(1.4, 1.5, 1, 0)
	s.marks(0.5, { both = true, quiet = true, from = 31, colors = glow })
	local slide = {}
	for i, p in way do
		slide[i] = p + V(0, if i == #way then 9 else 3.4, if i == #way then -4 else -2)
	end
	table.remove(slide, 1) -- (these two are too close to the cloud)
	table.remove(slide, 1)
	local down = 1.35
	s.fly(slide, down, { ease = "linear", speed = 6, bank = 0.2 })
	s.ribbon(true, glow[2], glow[3])
	s.sound("starship", 1, 1.4)
	if calm then
		s.cam(down, { from = at(-6, 14, -40), to = at(-3, 10, -42), look = at(3, 44, 10), lookTo = "fish", fov = 72 })
	else
		-- the camera slides straight down on the sea side, and the ray swings from side to side in front of it
		-- (turning with every corner of the bolt made you dizzy)
		s.shot(down, function(_, k)
			local fish: Vector3 = s.cf.Position
			local line = slide[1]:Lerp(slide[#slide], k)
			local mid = V(line.X, fish.Y, line.Z)
			local eye = mid + (at(mix(-9, 4, k), mix(4, 11, k), -17) - at(0, 0, 0)) * s.fit(1.4)
			return CFrame.lookAt(eye, mid:Lerp(fish, 0.5)) * CFrame.Angles(0, 0, (fish.X - line.X) * 0.014), mix(80, 66, k)
		end)
	end
	if not s.beat(down / (if calm then 0.8 else 1)) then
		return
	end

	-- 4  it spreads its wings over the ring
	s.slow(1, 0)
	bolt.fade(1, 0.35)
	for _, fork in forks do
		fork.fade(1, 0.2)
	end
	s.ribbon(false)
	s.wave({ color = glow[2], to = 70 })
	s.sound("boom", 1)
	s.sound("reveal", 0.7)
	local lens = at(0, 20, -36)
	s.swim(function(t)
		local a = 0.35 - t * 0.35
		return s.pose(at(0, 9.6 + math.sin(t * 2) * 0.5, -3), V(math.sin(a), 0.1, -math.cos(a)).Unit, lens), 4, 0
	end)
	oneByOne(s, if calm then 2 else 4, 0.34, function(i) -- sparks jump from its wings to the ring
		local side = if i % 2 == 0 then 1 else -1
		local wing: Vector3 = s.cf.Position + s.cf.RightVector * side * s.length * 0.42
		s.bolt(wing, s.round(math.pi - side * (0.7 + i * 0.22), 23, s.top), { color = glow[1 + i % 3], width = 0.45, forks = 0 })
		s.sound("crack1", 0.7, 1.6)
	end)
	whole(s, 1.7, { a = 0.25, aTo = -0.25, up = 0.42, upTo = 0.62, fov = 52, fill = 0.74, fillTo = 0.84 })
	if not s.beat(1.6) then
		return
	end

	-- 5  and home again, the fast way
	rain.stop()
	s.marksOff()
	bolt.stop()
	local from: Vector3 = s.cf.Position
	s.fly({ from, from + V(0, -2, 2), at(4, 32, 10), at(14, 74, 27) }, 0.5, { ease = "in", speed = 10 })
	s.after(0.3, function()
		s.hideFish()
		s.bolt(at(0, 1, 0), at(13, 62, 27), { color = glow[1], width = 2, seconds = 0.4 })
		s.flash(rgb(255, 250, 226), 0.8, 0.4)
		s.sound("thunder", 1.2)
		s.sound("impact", 1.1, 1.1)
		s.shake(3, 0.6)
		s.splash(at(0, 0.6, 0), 7)
		s.act("shock", 0.15)
	end)
	s.cam(0.8, { from = at(-8, 7.6, -33), look = at(0, 9, 0), lookTo = at(4, 22, 6), fov = 76 })
	if not s.beat(0.85) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Tidal Phoenix Fish: it burns out, falls to ash, and gets up again
---------------------------------------------------------------------------
local ASHES = { -- a fish in grey blocks, its nose to the left
	"......ddd.......",
	"....ggggggg...d.",
	"..ggggwggggg.gg.",
	".gkgggggggggggg.",
	"ggggggwggggg.gg.",
	"..dggggggg....d.",
	"....ddd.........",
}
local WING = { -- one wing: x cells out from the body, y up; the bright edge last
	{ 2, 1, 0, 4, 2.4, 1, "r" },
	{ 5.5, 2.6, 0, 3.4, 2.6, 1, "r" },
	{ 8.8, 4.8, 0, 3.4, 3, 1, "r" },
	{ 11.6, 7.8, 0, 2.6, 3.8, 1, "o" },
	{ 13.2, 11.4, 0, 1.8, 3.6, 1, "y", true },
	{ 3.4, -1.4, 0.4, 2, 2.6, 0.8, "o" },
	{ 6.2, -1, 0.4, 2, 4, 0.8, "o" },
	{ 9, 0.6, 0.4, 2, 5, 0.8, "o" },
	{ 11.4, 3, 0.4, 1.8, 5, 0.8, "y", true },
	{ 6.2, -3.8, 0.4, 1.4, 1.8, 0.8, "y", true },
	{ 9, -2.8, 0.4, 1.4, 2, 0.8, "y", true },
}

local function phoenix(s: Scene)
	local at, calm = s.at, s.calm
	local key = { r = rgb(244, 84, 38), o = rgb(255, 146, 44), y = rgb(255, 206, 80), g = rgb(116, 108, 114), d = rgb(84, 78, 88), w = rgb(158, 150, 152), k = rgb(40, 36, 44) }
	local cell = s.studs / 16
	local perch = CFrame.new(at(0, 10, 0))
	local ash = s.voxels(ASHES, { key = key, cell = cell, depth = 2, at = perch, hidden = true })
	local wings = {}
	for i = 1, 2 do
		local side = if i == 1 then 1 else -1
		local boxes = {}
		for j, b in WING do
			boxes[j] = { b[1] * side, b[2], b[3], b[4], b[5], b[6], b[7], b[8] }
		end
		wings[i] = s.voxels(boxes, { key = key, cell = 1.25, scale = 0.05, hidden = true })
	end
	local ember = s.voxels({ { 0, 0, 0, 1, 1, 1, "y", true }, { 0, 0, 0, 1.5, 0.6, 1.5, "o", true } }, { key = key, at = CFrame.new(at(0, 1.5, 0)), hidden = true })

	-- 1  no warning: it is already on fire and already flying
	s.open(0.2)
	s.sound("whoosh", 1.2, 0.8)
	s.sound("starship", 0.8, 1.2)
	s.lights(1.3, 1.6, 1, 0)
	s.act("shock", 0.1)
	s.race({ lens = at(0, 9, -40), speed = if calm then 2.2 else 4.6, angle = math.pi - 1.6, high = 5 })
	s.ribbon(true, key.y, key.r)
	local sparks = s.weather("embers", { much = 1.4, color = key.o, color2 = key.r })
	s.cam(1.35, { from = at(2, 7, -35), to = at(0, 8, -33), look = at(0, 6, 0), fov = 74, sway = 1 })
	s.after(0.75, function()
		s.sound("whoosh", 1, 0.9)
	end)
	if not s.beat(if calm then 1.5 else 1.25) then
		return
	end

	-- 2  too fast. The fire goes out.
	local from: Vector3 = s.cf.Position
	local dir: Vector3 = s.cf.LookVector
	s.swim(function(t)
		local k = smooth(t / 0.5)
		return s.pose(from:Lerp(perch.Position, k), dir:Lerp(Vector3.xAxis, k).Unit, at(0, 9, -40)), 5 * (1 - k), 0
	end)
	s.ribbon(false)
	s.sound("bubble", 0.8, 0.5)
	s.grey(1, 0.5)
	s.lights(0.8, 0.5, 0.7, 0.5)
	s.cam(1.9, { from = at(-2, 9, -30), to = at(0, 6.5, -23), look = at(0, 9.6, 0), lookTo = at(0, 7.5, 0), fov = 58 })
	if not s.beat(0.6) then
		return
	end
	sparks.stop()
	s.hideFish()
	ash.show()
	s.sound("crack1", 0.9, 0.7)
	local snow = s.weather("ash", { much = 1.4 })
	if not s.beat(0.35) then
		return
	end
	ash.burst(1.1, 6)
	s.puff(perch.Position, 60, { color = key.w, color2 = key.d, size = 0.9, speed = 9, reach = 10, pull = 12, life = 1.5 })
	s.sound("crack3", 0.8, 0.6)
	s.act("stand", 0.6)
	if not s.beat(if calm then 0.9 else 0.75) then
		return
	end

	-- 3  one little ember. It beats.
	ember.show()
	oneByOne(s, 3, 0.36, function(i)
		s.sound("heartbeat", 0.8 + i * 0.3, 0.8 + i * 0.12)
		ember.scale(0.6 + i * 0.35)
		ember.grow(0.25, 0.5 + i * 0.22, "out")
		s.puff(at(0, 1.8, 0), 6 + i * 6, { color = key.y, color2 = key.r, size = 0.5, speed = 5 + i * 3, pull = -8 })
		s.grey(1 - i * 0.15, 0.2)
	end)
	s.cam(1.2, { from = at(-4.5, 3, -9), to = at(-3, 2.4, -6.2), look = at(0, 2, 0), lookTo = at(0, 2.4, 2), fov = 46 })
	if not s.beat(1.1) then
		return
	end

	-- 4  UP
	ember.stop()
	snow.stop()
	s.grey(0, 0.1)
	s.sky("sunrise", 1.2)
	s.sound("impact", 1.2)
	s.sound("fanfare", 0.9)
	s.sound("boom", 0.9)
	s.flash(key.y, 0.8, 0.45)
	s.shake(3, 0.8)
	s.lights(1.5, 1.8, 1, 0)
	s.act("shock", 0.15)
	s.wave({ color = key.o, to = 80, height = 1.2 })
	s.weather("embers", { much = 3, color = key.y, color2 = key.r, box = V(24, 1, 24), at = at(0, 1, 2), size = 1.6 })
	local pillar = s.ray(at(0, 0.7, 4), at(0, 64, 4), { color = key.o, width = 14, width2 = 26, alpha = 0.5 })
	pillar.fade(1, 1.6)
	s.swim(function(t)
		local y = mix(-6, 17, ease("back", t / 0.8)) + math.sin(t * 2) * 0.4
		return s.pose(at(0, y, -1), V(0.34 - 0.2 * smooth(t), 1, -0.12).Unit, at(0, 14, -44)), 5, 0
	end)
	for i, wing in wings do
		wing.show()
		s.after(0.2, function()
			wing.grow(0.5, 1, "back")
		end)
		local side = if i == 1 then 1 else -1
		s.tick(function(_, t)
			local body: CFrame = s.cf
			if body then
				local beat = math.sin(t * 4.4) * 0.3
				wing.place(CFrame.new(body.Position + V(side * 0.8, 1.6, 2.4)) * CFrame.Angles(0, side * 0.22, side * beat))
			end
		end)
	end
	s.shot(2.1, function(_, k)
		local e = ease("out", k)
		local far = mix(28, 36, e) * s.fit(1.9)
		local y = if s.cf then s.cf.Position.Y - s.C.Y else 10
		return CFrame.lookAt(at(mix(7, -3, e), mix(4, 11, e), -far), at(0, mix(y + 1, 20.5, e), 0)), 60
	end)
	oneByOne(s, 3, 0.55, function(i)
		s.sound("whoosh", 0.9, 0.6 + i * 0.06)
	end)
	if not s.beat(if calm then 2.1 else 1.85) then
		return
	end

	-- 5  gone into the morning, and one feather of light is left
	local high: Vector3 = s.cf.Position
	s.fly({ high, high + V(-1, 9, 5), at(-6, 48, 32), at(-14, 104, 90) }, 0.75, { ease = "in", lens = at(0, 14, -44), speed = 10 })
	s.ribbon(true, key.y, key.r)
	s.sound("whoosh", 1.3, 1.2)
	for _, wing in wings do
		wing.grow(0.7, 0.4, "in")
	end
	s.cam(0.8, { from = at(-3, 8, -34), look = at(0, 16, 0), lookTo = at(-5, 30, 24), fov = 66 })
	if not s.beat(0.75) then
		return
	end
	for _, wing in wings do
		wing.stop()
	end
	s.ribbon(false)
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Sea Unicorn: only its horn cuts through the water. It draws a ring of light, the ring stands up, and it jumps
---------------------------------------------------------------------------
local HOOP = 14 -- how wide the ring is
local DRAWN, STANDS = 1.5, 0.8 -- seconds to draw it, and to stand it up
local PASTEL = { rgb(255, 150, 190), rgb(255, 200, 130), rgb(250, 236, 140), rgb(160, 236, 180), rgb(140, 210, 250), rgb(200, 170, 255) }

local function hoopSign(g: any, c: any)
	local o = { group = "hoop" }
	g.span(0, 0.9)
	local count = if g.low then 24 else 42
	for i = 1, count do
		local a, b = (i - 1) / count * TAU, i / count * TAU
		g.line(math.sin(a) * HOOP, math.cos(a) * HOOP, math.sin(b) * HOOP, math.cos(b) * HOOP, 1, CatchKit.tone(PASTEL[(i - 1) // (count / 6) + 1]), o)
	end
	g.span(0.9, 1)
	for i = 0, 3 do
		local a = (i + 0.5) / 4 * TAU
		g.star(math.sin(a) * HOOP, math.cos(a) * HOOP, 2.8, CatchKit.PEARL, { group = "hoop", layer = 2 })
	end
	if not g.low then
		g.dashes(HOOP - 2, 24, 0.8, 0.3, c.pale, o, true)
	end
	return {
		hoop = function(t: number): CFrame
			-- flat on the water until it is drawn, then it stands up to face the camera
			local k = smooth((t - DRAWN - 0.1) / STANDS)
			return CFrame.new(0, 15.4 * k, 0) * CFrame.Angles(-math.pi / 2 * k, 0, 0) * CatchKit.turned(k * TAU / 4 + math.max(t - DRAWN - STANDS, 0) * 0.2)
		end,
	}
end

local function seaUnicorn(s: Scene)
	local at, calm = s.at, s.calm
	local key = { g = rgb(255, 214, 120), p = rgb(255, 240, 224), k = rgb(255, 160, 214) }
	local horn = s.voxels({
		{ 0, 0.2, 0, 1.5, 1.2, 1.5, "p" },
		{ 0, 1.2, -0.2, 1.25, 1, 1.25, "k" },
		{ 0, 2.1, -0.4, 1, 1, 1, "p" },
		{ 0, 3, -0.6, 0.75, 1, 0.75, "k" },
		{ 0, 3.9, -0.8, 0.5, 1, 0.5, "g", true },
	}, { key = key, foot = true, hidden = true })
	s.signAt(s.plane, 1, false)
	local a, cut = -0.5, true
	local puffAt = 0
	s.tick(function(_, t)
		if cut then
			horn.place(CFrame.lookAt(s.round(a, HOOP, 0.3 + math.sin(t * 9) * 0.12), s.round(a + 0.1, HOOP, 0.3)))
			if t > puffAt then
				puffAt = t + 0.07
				s.puff(s.round(a - 0.05, HOOP, 0.9), 5, { color = PASTEL[math.floor(t * 9) % 6 + 1], color2 = key.p, size = 0.8, speed = 6, life = 0.8, pull = 10 })
			end
		end
	end)

	-- 1  something sharp comes round the ring, and behind it the water stays bright
	s.open(0.4)
	horn.show()
	s.weather("motes", { much = 1, color = key.p, color2 = key.k })
	s.sound("bubble", 0.6, 1.4)
	local lead = 0.45
	s.over(lead, function(k)
		a = mix(-1.3, 0, k)
	end)
	s.after(lead, function()
		s.draw(DRAWN)
		s.over(DRAWN * 0.83, function(k) -- (exactly as fast as the pen)
			a = k * TAU
		end)
		oneByOne(s, 8, DRAWN * 0.83 / 8, function(i) -- up the scale, one note per colour
			s.sound("chime", 0.5, ({ 0.75, 0.84, 0.94, 1, 1.12, 1.26, 1.41, 1.5 })[i])
		end)
	end)
	if calm then
		s.cam(2, { from = at(5, 24, -34), to = at(0, 26, -31), look = at(0, 1, 1), fov = 58 })
	else
		-- low beside the horn, then up and up until you see what it draws
		s.shot(2, function(_, k)
			local e = smooth((k - 0.3) / 0.7)
			local near = s.round(a - 0.75, HOOP - 7, 3)
			local pos = near:Lerp(at(-4, 33 * s.fit(1.5), -20), e)
			return CFrame.lookAt(s.dry(pos), s.round(a, HOOP, 1.5):Lerp(at(0, 0, 1), e)), mix(66, 58, e)
		end)
	end
	if not s.beat(lead + DRAWN * 0.83 + 0.1) then
		return
	end

	-- 2  the horn goes under, and the ring stands up
	cut = false
	horn.move(0.25, horn.cf - V(0, 6, 0), "in", horn.stop)
	s.sound("splash", 0.7, 1.5)
	s.sound("riser", 0.7, 1.4)
	s.cam(1.35, { from = at(-9, 9, -33), to = at(-4, 7.6, -36), look = at(0, 6, 0), lookTo = at(0, 15, 0), fov = 60 })
	if not s.beat(1) then
		return
	end

	-- 3  a ring of light, and nothing in it. Will it make that jump?
	s.quiet("riser")
	s.sound("coin", 0.4, 0.7)
	s.words("READY... SET...", 0.9, { style = "fade", color = PASTEL[1], y = 520 })
	if not s.beat(if calm then 0.8 else 0.65) then
		return
	end

	-- 4  through
	local lens = at(-3, 11, -44)
	s.swim(function(t)
		local k = math.clamp(t / 0.95, 0, 1)
		local pos, dir = CatchKit.bezier({ at(13, -10, 14), at(3, 31, 2), at(-13, 9, -13) }, 1 - (1 - k) ^ 1.6)
		return s.pose(pos, dir, lens, 0.1), 7 * (1 - k * 0.6), 0
	end)
	s.lights(1.3, 1.6, 1, 0.1)
	s.sound("splash", 1, 1.1)
	s.sound("reveal", 1.1)
	s.sound("levelUp", 0.7)
	s.splash(at(9, 0.6, 10), 7)
	s.ribbon(true, PASTEL[1], PASTEL[5])
	s.act("shock", 0.3)
	if not s.beat(0.36) then
		return
	end
	s.flash(key.p, 0.5, 0.35)
	s.puff(at(0, 15.4, -1), 70, { kind = "spark", color = key.p, color2 = PASTEL[1], size = 2.2, speed = 30, reach = 10, pull = 4, life = 1.3 })
	s.slow(0.14, 0.12)
	s.sound("chime", 0.7, 0.6)
	whole(s, 1.7, { a = 0.25, aTo = -0.35, up = -0.06, upTo = 0.08, fov = 56, fill = 0.62, fillTo = 0.76 })
	if not s.beat(1.6) then
		return
	end

	-- 5  it lands, the ring falls into sparks
	s.slow(1, 0.1)
	local from: Vector3 = s.cf.Position
	s.fly({ from, from + V(-3, -1, -3), at(-12, -14, -10) }, 0.55, { ease = "in", lens = lens, speed = 8 })
	s.wipe(0.5)
	s.weather("stars", { much = 2, color = key.p, color2 = PASTEL[1], box = V(30, 26, 6), at = at(0, 14, 0) })
	s.after(0.34, function()
		s.ribbon(false)
		s.splash(at(-10.5, 0.6, -10), 6)
		s.sound("splash", 1, 1.2)
		s.wave({ at = at(-10.5, 0.6, -10), color = PASTEL[5], to = 40 })
	end)
	s.cam(0.8, { from = at(2, 9, -38), look = at(-3, 10, -4), lookTo = at(-3, 5, 0), fov = 64 })
	if not s.beat(0.75) then
		return
	end
	s.calmSea(1.3, "PERFECT JUMP!")
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Abyssal Dragonfish: a radar, a red search light, and it is looking for you
---------------------------------------------------------------------------
-- a radar on the water; its hand is turned by `sweep` (set by the film)
local sweep = 0
local function radarSign(g: any, c: any)
	g.span(0, 0.5)
	g.circle(17.8, 36, 0.4, c.main)
	g.span(0.2, 0.6)
	g.circle(11.6, 24, 0.24, c.cool)
	g.circle(5.6, 14, 0.24, c.cool)
	g.span(0.4, 0.7)
	g.line(-17.4, 0, 17.4, 0, 0.18, c.cool)
	g.line(0, -17.4, 0, 17.4, 0.18, c.cool)
	g.span(0.5, 0.8)
	for i = 0, 4 do -- the hand and its fading tail
		local a = -i * 0.09
		g.line(0, 0, math.sin(a) * 17, math.cos(a) * 17, 1.1 - i * 0.18, c.hot:Lerp(c.dark, i * 0.2), { group = "hand", layer = 6 - i })
	end
	g.disc(0, 0, 1, c.hot, { layer = 7 })
	return {
		hand = function(): CFrame
			return CatchKit.turned(-sweep)
		end,
	}
end

local function dragonfish(s: Scene)
	local at, calm = s.at, s.calm
	local red, rose = rgb(255, 62, 88), rgb(255, 150, 180)
	sweep = -2.9
	local marks = s.show.ring.marks
	local shine = false
	-- the light runs round the stone with the beam
	local beam = s.ray(at(0, 1.4, 0), at(0, 1.4, 1), { color = red, width = 1.4, width2 = 13, alpha = 1 })
	s.tick(function()
		if shine then
			beam.set(at(0, 1.6, 0), s.round(sweep, 31, 6.5))
		end
		local here = math.floor((sweep % TAU) / TAU * 60 + 0.5)
		for i, m in marks do
			local d = math.abs((i - 1 - here + 30) % 60 - 30)
			local on = d < 3 and shine
			if on and m.Transparency > 0.5 then
				s.mark(i, if d < 2 then red else rgb(170, 40, 70))
			elseif not on and m.Transparency < 0.5 then
				m.Transparency = 1
			end
		end
	end)
	local function turnTo(seconds: number, to: number, how: string?)
		local from = sweep
		s.over(seconds, function(k)
			sweep = mix(from, to, ease(how or "linear", k))
		end)
	end

	-- 1  from straight above: ping. The hand goes round. The dot at the top is you.
	s.lights(0.3, 0.3, 0.8, 0)
	s.tint(rgb(150, 130, 190), 0.4, 0)
	s.open(0.3)
	s.act("stand")
	s.sound("starship", 0.5, 0.45)
	shine = true
	s.draw(0.55)
	s.after(0.35, function()
		turnTo(1.35, -0.5)
	end)
	oneByOne(s, 3, 0.55, function(i)
		s.sound("chime", 0.7, 0.5)
		s.wave({ color = s.colors.main, from = 1, to = 18, seconds = 0.7, height = 0.12, width = 0.7, at = at(0, 1.2, 0) })
		if i == 3 then
			s.sound("tick", 1.4, 1.4)
		end
	end)
	s.fromAbove(1.8, if calm then 0 else 0.12)
	if not s.beat(1.75) then
		return
	end

	-- 2  the light is real. Don't move.
	beam.fade(0.25, 0.1)
	s.act("brace", 0.4)
	s.beats("heartbeat", 3, 0.42, 1.2, 1, 0.05)
	turnTo(1.4, 1.15)
	s.after(0.3, function()
		s.tint(rgb(255, 120, 140), 0.45, 0.15)
	end)
	s.after(0.66, function()
		s.tint(rgb(150, 130, 190), 0.4, 0.3)
	end)
	s.cam(2.1, { from = at(10, 3.6, 14), to = at(8, 3.4, 15.5), look = at(-1, 5, 22), lookTo = at(0, 5, 23), fov = 60, sway = 1 })
	if not s.beat(1.3) then
		return
	end

	-- 3  it goes past. It goes out. Phew...
	beam.fade(1, 0.12)
	shine = false
	s.sound("close", 0.7, 0.6)
	s.act("stand", 0.5)
	if not s.beat(if calm then 0.9 else 0.75) then
		return
	end

	-- 4  FOUND YOU
	sweep = 0
	shine = true
	beam.fade(0.1, 0.03)
	s.tint(rgb(255, 110, 130), 0.55, 0.05)
	s.act("shock", 0.1)
	s.sound("alarm", 0.9)
	s.sound("impact", 1)
	s.shake(1.4, 0.4)
	s.words("FOUND YOU!", 0.85, { style = "slam", size = 96, y = 510, color = red })
	s.cam(0.9, { from = at(1.4, 5.4, 6), to = at(1, 5, 11), look = at(0, 6, 24), fov = 50, fovTo = 40, sway = 2 })
	if not s.beat(0.85) then
		return
	end

	-- 5  behind that light there is a face
	s.quiet("alarm")
	s.tint(rgb(255, 190, 200), 0.18, 0.15)
	s.lights(1.8, 1.9, 0.6, 0)
	s.wipe(0.3)
	shine = false
	s.sound("roar", 0.9, 1.3)
	s.sound("boom", 0.8)
	s.splash(at(0, 0.6, 1), 8)
	s.swim(function(t)
		local k = ease("out", t / 0.55)
		local pos = at(mix(3, 0, k), mix(-3, 10.5, k) + math.sin(t * 1.7) * 0.4, 0)
		return s.pose(pos, V(-0.95, mix(0.5, 0.04, k), mix(-0.6, -0.3, smooth(t / 1.5))).Unit, at(0, 9, -40)), 4, 0
	end)
	-- its own lamp sweeps over the picture once
	s.tick(function(_, t)
		if s.cf and s.path then
			local eye: Vector3 = s.show.fish.eye()
			local way = (s.cf.LookVector + V(0, -0.18 + math.sin(t * 1.4) * 0.14, -0.1)).Unit
			beam.set(eye, eye + way * 46)
		end
	end)
	beam.fade(0.3, 0.2)
	s.weather("motes", { much = 1.2, color = rose, color2 = red, box = V(50, 18, 30), at = at(0, 10, 0) })
	whole(s, 1.9, { a = -0.4, aTo = 0.15, up = -0.02, upTo = 0.1, fov = 52, fill = 0.66, fillTo = 0.78, roll = -0.06, rollTo = 0 })
	if not s.beat(if calm then 1.9 else 1.65) then
		return
	end

	-- 6  click. The lights go out, one, two, three
	oneByOne(s, 3, 0.17, function(i)
		s.sound("tick", 1.6, 1.2 - i * 0.2)
		s.lights(1.8 - i * 0.6, 1.9 - i * 0.6, 0.4, 0)
		if i == 2 then
			beam.fade(1, 0.02)
		elseif i == 3 then
			s.black(1, 0.06)
			s.hideFish()
		end
	end)
	if not s.beat(0.6) then
		return
	end
	s.sound("splash", 0.7, 0.7)
	if not s.beat(0.2) then
		return
	end
	s.calmSea(1.3, "LIGHTS OUT...")
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Storm Kraken: a toy boat, four waterspouts round the ring, and what stands on top of them
---------------------------------------------------------------------------
local function stormKraken(s: Scene)
	local at, calm = s.at, s.calm
	local water = { rgb(120, 156, 186), rgb(84, 116, 152), rgb(166, 200, 220), rgb(62, 86, 122) }
	local wide, high, spin = 30, 30, 0 -- how far out the spouts stand, how high, how far they have turned
	local count = if s.low then 3 else 4
	local spouts = {}
	local function foot(i: number): Vector3
		return s.round(spin + i / count * TAU, wide, 0)
	end
	for i = 1, count do
		spouts[i] = s.chain({
			count = 14,
			grow = 0,
			colors = water,
			width = function(k)
				return 2.2 + 4.6 * k ^ 1.5
			end,
			curve = function(k, t)
				local a = k * 6.5 - t * 7 + i * 1.7
				local r = 0.5 + 2.4 * k
				return foot(i) + V(math.cos(a) * r, k * high, math.sin(a) * r)
			end,
		})
	end
	local boat = s.voxels({ "...r...", "...rr..", "...rrr.", "...w...", "bbbbbbb", ".bbbbb." }, { key = { b = rgb(150, 98, 60), r = rgb(238, 96, 80), w = rgb(236, 226, 206) }, depth = 2, cell = 0.8, foot = true })
	local ride = 0 -- 0 = the boat is on the water, 1 = up on the first spout, 2 = it falls
	s.tick(function(_, t)
		local top = foot(1) + V(0, high * spouts[1].grow + 1.5, 0)
		if ride == 0 then
			boat.place(CFrame.new(at(9 - t * 2.6, 0.5 + math.sin(t * 4) * 0.25, 9)) * CFrame.Angles(0, 0, math.sin(t * 3) * 0.12))
		elseif ride == 1 then
			boat.place(CFrame.new(boat.cf.Position:Lerp(top, 0.12)) * CFrame.Angles(0, t * 7, 0.3))
		end
	end)
	s.warm(20)
	s.tick(function(dt)
		spin += dt * (if calm then 0.7 else 1.25) * (if wide > 38 then 0.25 else 1)
	end)

	-- 1  la la la, a little boat
	s.open(0.4)
	s.sound("bubble", 0.5, 1.3)
	s.sound("coin", 0.35, 0.8)
	local rain = s.weather("rain", { much = 0.5 })
	s.cam(0.9, { from = at(3, 3.4, -7), to = at(2, 3.2, -5), look = at(7, 2, 9), lookTo = at(6, 2.6, 9), fov = 50 })
	if not s.beat(0.75) then
		return
	end

	-- 2  four spouts
	for i, spout in spouts do
		spout.reach(0.7 + i * 0.1, 1)
	end
	ride = 1
	rain.much(1.6)
	s.act("brace", 0.3)
	s.sound("rumble", 1)
	s.sound("starship", 0.9, 0.7)
	s.sound("splash", 1, 0.7)
	oneByOne(s, 4, 0.36, function(i) -- the wind turns
		s.sound("whoosh", 0.9, 0.55 + (i % 2) * 0.15)
	end)
	s.shake(1, 1.6)
	s.sky("night", 1.4)
	if calm then
		s.cam(2.4, { from = at(-6, 20, -54), to = at(-2, 18, -50), look = at(0, 10, 0), fov = 62 })
	else
		s.orbit(1.7, { at = at(0, 9, 0), radius = 16, radiusTo = 44, height = -4, heightTo = 9, a = 1.1, b = -0.5, fov = 82, fovTo = 68 })
	end
	if not s.beat(1.6) then
		return
	end

	-- 3  and then no wind at all. The sun looks in.
	s.quiet("rumble")
	s.quiet("starship")
	rain.much(0)
	s.over(0.7, function(k)
		wide = mix(30, 46, smooth(k))
	end)
	local sun = s.ray(at(6, 60, 34), at(0, 2.2, 24), { color = rgb(255, 226, 170), width = 3, width2 = 12, alpha = 0.5 })
	s.tint(rgb(255, 232, 196), 0.35, 0.3)
	s.act("stand", 0.4)
	s.sound("chime", 0.5, 0.8)
	ride = 2
	local drop: CFrame = CFrame.new(at(5, 26, 17))
	s.over(0.62, function(k)
		boat.place(drop * CFrame.new(0, -25 * k * k, 0) * CFrame.Angles(k * 5, 0, k * 2))
	end, function()
		s.splash(at(5, 0.6, 17), 2.5)
		s.sound("bubble", 0.9, 1.5)
		boat.stop()
	end)
	s.cam(1, { from = at(-4, 5.2, 11), to = at(-3.4, 5, 12), look = at(1, 6, 22), fov = 58 })
	if not s.beat(0.95) then
		return
	end

	-- 4  all four crash into one, and it stands on top
	sun.fade(1, 0.1)
	s.tint(nil, 0, 0.15)
	rain.much(1.4)
	s.sound("thunder", 1.1)
	s.sound("roar", 1, 0.85)
	s.shake(3, 0.9)
	s.flash(rgb(206, 232, 255), 0.6, 0.3)
	s.act("shock", 0.2)
	s.over(0.45, function(k)
		wide = mix(46, 2.6, ease("in", k))
		high = mix(30, 21, k)
	end, function()
		s.sound("impact", 1.1)
		s.splash(at(0, 0.6, 0), 9)
		s.wave({ color = rgb(128, 210, 240), to = 80 })
	end)
	s.lights(1.6, 1.8, 1, 0.1)
	s.swim(function(t)
		local y = mix(-12, 31, ease("out", (t - 0.3) / 0.6)) + math.sin(t * 2.2) * 0.6
		return s.pose(at(0, y, 0), V(math.sin(t * 1.3) * 0.3, 0.2, 0), at(0, 18, -44)), 5, 0
	end)
	local struck = 0
	oneByOne(s, 3, 0.55, function(i)
		s.after(0.5, function()
			struck += 1
			local side = if i % 2 == 0 then -1 else 1
			local arm: Vector3 = s.cf.Position + V(side * s.length * 0.4, 0, 0)
			s.bolt(at(side * 26, 66, 20), arm, { color = rgb(150, 226, 250), width = 0.9, forks = 1 })
			s.sound("crack1", 0.9, 1.4)
			s.sound("boom", 0.6, 1.2 + struck * 0.1)
			s.flash(rgb(206, 232, 255), 0.3, 0.15)
		end)
	end)
	s.shot(0.75, function(_, k)
		local y = math.max(s.cf.Position.Y - s.C.Y, 6)
		return CFrame.lookAt(at(3, mix(7.5, 13, k), -36 * s.fit(1.6)), at(0, mix(8, y - 3, k), 0)), 68
	end)
	if not s.beat(0.7) then
		return
	end
	whole(s, 1.9, { a = 0.35, aTo = -0.3, up = -0.2, upTo = 0.02, fov = 58, fill = 0.56, fillTo = 0.7, off = V(0, -2, 0) })
	if not s.beat(if calm then 1.9 else 1.6) then
		return
	end

	-- 5  the storm falls down
	local from: CFrame = s.cf
	s.swim(function(t)
		return from + V(0, -52 * ease("in", t / 0.7), 0), 8, 0
	end)
	for _, spout in spouts do
		spout.reach(0.6, 0, "in")
	end
	s.sound("whoosh", 1.2, 0.5)
	s.after(0.5, function()
		s.splash(at(0, 0.6, 0), 10)
		s.sound("splash", 1.3, 0.6)
		s.sound("thud", 1.2, 0.6)
		s.shake(2.6, 0.5)
		s.wave({ from = 4, to = 70, color = water[1] })
	end)
	s.cam(0.9, { from = at(0, 46, -32), to = at(0, 40, -29), look = at(0, 18, 0), lookTo = at(0, 0, 2), fov = 66 })
	if not s.beat(0.8) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Jade Leviathan: temple steps rise from the sea, the lanterns light, and the statue on top opens its eyes
---------------------------------------------------------------------------
local function jadeLeviathan(s: Scene)
	local at, calm = s.at, s.calm
	local key = { j = rgb(70, 158, 122), l = rgb(132, 204, 164), d = rgb(38, 98, 80), s = rgb(204, 214, 190), g = rgb(250, 204, 90), y = rgb(255, 190, 90) }
	local STEP = 2.5
	local tiers, lamps = {}, {}
	for i = 1, 4 do -- (the first one is the widest; every tier carries its share of the stairs)
		local half = 14.6 - i * 2.7
		local y = (i - 1) * STEP
		local boxes = {
			{ 0, y + 1, 0, half * 2, 2, half * 2, if i % 2 == 0 then "j" else "d" },
			{ 0, y + 2.25, 0, half * 2 + 0.8, 0.5, half * 2 + 0.8, if i == 4 then "g" else "l" },
			{ 0, y + 0.7, -half - 0.9, 5.4, 1.4, 1.8, "s" },
			{ 0, y + 1.7, -half - 0.2, 5.4, 1.6, 1.4, "s" },
			{ half * 0.62, y + 1.1, -half - 0.15, 1.8, 1.2, 0.5, "g" },
			{ -half * 0.62, y + 1.1, -half - 0.15, 1.8, 1.2, 0.5, "g" },
		}
		tiers[i] = s.voxels(boxes, { key = key, at = CFrame.new(at(0, -14, 5)), hidden = true })
	end
	for i = 1, 3 do -- two lanterns on every tier but the top, at the front corners
		local half = 14.6 - i * 2.7 - 0.9
		local y = i * STEP
		local boxes = {}
		for _, side in { 1, -1 } do
			table.insert(boxes, { side * half, y + 0.7, -half, 0.7, 1.4, 0.7, "d" })
			table.insert(boxes, { side * half, y + 2, -half, 1.4, 1.3, 1.4, "y", true })
		end
		lamps[i] = s.voxels(boxes, { key = key, at = CFrame.new(at(0, 0.4, 5)), hidden = true })
	end
	local top = 4 * STEP + 0.6
	local place = CFrame.new(at(0, 0.4, 5))
	local tall = s.shape.Y * s.length

	-- 1  stone on stone: the sea lifts something up
	s.open(0.5)
	s.stand()
	s.sound("rumble", 0.9)
	s.weather("snow", { much = 0.5, color = rgb(250, 226, 160), color2 = rgb(190, 236, 200), size = 0.8 })
	s.act("shock", 0.8)
	for i, tier in tiers do
		s.after((i - 1) * 0.3, function()
			tier.show()
			tier.place(CFrame.new(at(0, -14, 5)))
			tier.move(0.42, place, "out")
			s.splash(at((14 - i * 2.7) * (if i % 2 == 0 then 1 else -1), 0.6, -6 + i), 6 - i)
			s.sound("splash", 0.6, 0.8 + i * 0.1)
		end)
		s.after((i - 1) * 0.3 + 0.38, function()
			s.sound("thud", 1.1, 0.62 + i * 0.09)
			s.shake(1.4, 0.3)
		end)
	end
	s.cam(1.75, { from = at(-5, 7.6, -31), to = at(4, 12, -34), look = at(0, 1.5, 5), lookTo = at(0, 7, 5), fov = 62 })
	if not s.beat(1.6) then
		return
	end

	-- 2  up the stairs. Two lanterns, and two more. A gong for each.
	s.quiet("rumble")
	s.resize(s.studs)
	local perch = at(0, top + tall * 0.5 + 0.6, 5)
	local facing = V(0.96, 0, -0.28).Unit
	s.place(s.pose(perch, facing, at(0, 12, -40)), 0, 0)
	s.grey(0.9, 0.35)
	oneByOne(s, 4, if calm then 0.4 else 0.33, function(i)
		if lamps[i] then
			lamps[i].show()
		end
		s.sound("chime", 0.8, 0.42 + i * 0.05)
		s.sound("thud", 0.4, 1.3)
		s.puff(at((14.6 - i * 2.7) * 0.9, i * STEP + 2.4, -8 + i * 2.6), 6, { color = key.y, speed = 4, pull = -4, size = 0.5 })
	end)
	s.shot(1.7, function(_, k)
		local e = smooth(k)
		local pos = at(0, mix(3.4, top + 3.6, e), mix(-19 * s.fit(1.5), 5 - 18 * s.fit(1.9), e))
		return CFrame.lookAt(s.dry(pos), at(0, mix(6, top + 2.6, e), 5)), mix(72, 60, e)
	end)
	if not s.beat(if calm then 1.75 else 1.45) then
		return
	end

	-- 3  a statue. Only stone. Isn't it?
	s.sound("heartbeat", 1, 0.7)
	s.eyeShot(1)
	if not s.beat(0.85) then
		return
	end

	-- 4  no.
	s.grey(0, 0.12)
	s.sky("sunrise", 1)
	s.sound("roar", 1, 0.95)
	s.sound("impact", 1)
	s.sound("reveal", 0.8)
	s.flash(rgb(206, 255, 216), 0.55, 0.4)
	s.shake(2.4, 0.8)
	s.lights(1.5, 1.7, 1, 0.1)
	s.wave({ at = at(0, top + 1, 5), color = key.l, from = 6, to = 60, seconds = 0.9 })
	s.puff(perch, 70, { color = key.s, color2 = key.j, size = 1, speed = 22, reach = s.length * 0.5, life = 1.1 })
	-- it stretches, then winds round the top of its temple
	s.swim(function(t)
		local go = smooth((t - 0.25) / 0.6)
		local w = (t - 0.25) * 0.95 * go
		local r = 9.5 * go
		local out = V(math.sin(w), 0, -math.cos(w)) * r
		local dir = CFrame.Angles(0, -w, 0) * facing
		return s.pose(perch + out + V(0, 2.4 * go + math.sin(t * 2.4) * 0.5, 0), dir, at(0, 14, -44), 0.12 * go), 5, 0
	end)
	s.ribbon(true, key.g, key.l)
	whole(s, 1.9, { a = -0.15, aTo = 0.45, up = 0.02, upTo = 0.16, fov = 56, fill = 0.7, fillTo = 0.8, off = V(0, -2, 0) })
	if not s.beat(if calm then 1.9 else 1.65) then
		return
	end

	-- 5  over the ring and home. The temple goes with it.
	local from: Vector3, dir: Vector3 = s.cf.Position, s.cf.LookVector
	s.fly({ from, from + dir * 9 + V(0, 3, 0), at(12, 12, -12), at(9, -18, -13) }, 0.85, { ease = "in", lens = at(0, 12, -44), speed = 8, bank = 0.2 })
	for i = 1, 4 do
		s.after(0.25 + (4 - i) * 0.06, function()
			tiers[i].move(0.6, CFrame.new(at(0, -14, 5)), "in")
			if lamps[i] then
				lamps[i].move(0.6, CFrame.new(at(0, -14, 5)), "in")
			end
		end)
	end
	s.sound("rumble", 0.7, 1.2)
	s.after(0.62, function()
		s.ribbon(false)
		s.splash(at(10, 0.6, -12), 8)
		s.sound("splash", 1.2, 0.8)
		s.shake(1.8, 0.5)
		s.wave({ at = at(10, 0.6, -12), color = key.l, to = 60 })
	end)
	s.cam(1, { from = at(-4, 11, -33), to = at(-3, 10, -35), look = at(3, 14, 0), lookTo = at(4, 5, 0), fov = 66 })
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
return {
	["Kraken"] = { words = "YOU PULLED. IT PULLED BACK...", sky = "night", length = 17, colors = { main = rgb(66, 214, 146), hot = rgb(168, 104, 220), cool = rgb(112, 58, 160), dark = rgb(20, 10, 34) }, film = kraken, calm = kraken },
	["Leviathan"] = { words = "THAT WAS NO WAVE...", sky = "day", length = 24, colors = { main = rgb(70, 200, 200), hot = rgb(120, 250, 230), cool = rgb(38, 122, 150), dark = rgb(8, 34, 46) }, film = leviathan, calm = leviathan },
	["Koi Dragon"] = { words = "IT NEVER GAVE UP...", sky = "golden", length = 24, colors = { main = rgb(236, 70, 54), hot = rgb(255, 206, 90), cool = rgb(156, 206, 226), dark = rgb(60, 16, 20) }, film = koiDragon, calm = koiDragon },
	["Galaxy Whale"] = { words = "THERE IS A WORLD IN THERE...", sky = "day", length = 21, colors = { main = rgb(150, 120, 240), hot = rgb(255, 130, 220), cool = rgb(110, 100, 210), dark = rgb(16, 10, 40) }, film = galaxyWhale, calm = galaxyWhale },
	["Thousand-Eye Angler"] = { words = "THEY ALL SAW YOU...", sky = "night", length = 17, colors = { main = rgb(250, 226, 110), hot = rgb(236, 96, 150), cool = rgb(150, 70, 130), dark = rgb(24, 8, 24) }, film = thousandEye, calm = thousandEye },
	["Hydra Serpent"] = { sky = "morning", length = 21, colors = { main = rgb(150, 236, 108), hot = rgb(255, 214, 80), cool = rgb(58, 150, 82), dark = rgb(10, 34, 18) }, film = hydra, calm = hydra },
	["Coral Golem"] = { words = "THE REEF STOOD UP...", sky = "day", length = 16, colors = { main = rgb(255, 122, 138), hot = rgb(255, 208, 164), cool = rgb(60, 214, 188), dark = rgb(50, 20, 34) }, film = coralGolem, calm = coralGolem },
	["Thunder Ray"] = { words = "IT RIDES THE LIGHTNING...", sky = "night", length = 15, colors = { main = rgb(255, 232, 90), hot = rgb(150, 226, 246), cool = rgb(74, 100, 180), dark = rgb(12, 18, 44) }, film = thunderRay, calm = thunderRay },
	["Tidal Phoenix Fish"] = { words = "ASH TODAY, FIRE TOMORROW...", sky = "sunset", length = 18, colors = { main = rgb(255, 146, 44), hot = rgb(255, 206, 80), cool = rgb(244, 84, 38), dark = rgb(48, 14, 10) }, film = phoenix, calm = phoenix },
	["Sea Unicorn"] = { sky = "dawn", length = 17, colors = { main = rgb(255, 150, 210), hot = rgb(255, 214, 120), cool = rgb(140, 210, 250), dark = rgb(40, 22, 56) }, sigil = hoopSign, film = seaUnicorn, calm = seaUnicorn },
	["Abyssal Dragonfish"] = { sky = "night", length = 17, colors = { main = rgb(230, 70, 100), hot = rgb(255, 90, 110), cool = rgb(120, 44, 80), dark = rgb(18, 6, 20) }, sigil = radarSign, film = dragonfish, calm = dragonfish },
	["Storm Kraken"] = { words = "THE STORM HAS ARMS...", sky = "dusk", length = 17, colors = { main = rgb(128, 210, 240), hot = rgb(206, 236, 250), cool = rgb(84, 116, 152), dark = rgb(12, 20, 36) }, film = stormKraken, calm = stormKraken },
	["Jade Leviathan"] = { words = "YOU WOKE THE TEMPLE...", sky = "morning", length = 18, colors = { main = rgb(132, 204, 164), hot = rgb(250, 204, 90), cool = rgb(70, 158, 122), dark = rgb(10, 34, 26) }, film = jadeLeviathan, calm = jadeLeviathan },
}
