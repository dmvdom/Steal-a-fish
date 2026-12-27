-- Films for Mythic fish, the second dozen: the bones, dragons, leviathans and krakens. Every one has its own
-- little story, told with the tools of client/CatchKit (read its head first). RareCatch picks them by name.
--
-- Each fish has two films: `film`, and `calm` for players who switched off flashes and shaking (slower and
-- fewer shots, the same story). Props are queued at the start of a film and wait hidden until they are needed.
local CatchKit = require(script.Parent.Parent.CatchKit)

local Lighting = game:GetService("Lighting")

type Scene = CatchKit.Scene

local V = Vector3.new
local rgb = Color3.fromRGB
local A = CFrame.Angles
local NEON = Enum.Material.Neon
local SMOOTH = Enum.Material.SmoothPlastic
local AWAY = CFrame.new(0, -260, -62) -- where cubes without a place wait
local TAU = math.pi * 2
local LEFT, RIGHT = V(1, 0, 0), V(-1, 0, 0) -- in the picture, seen from the sea

local mix, smooth, ease, along, shade, tone = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.along, CatchKit.shade, CatchKit.tone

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

local function spot(what: any, k: number, t: number): Vector3
	return if type(what) == "function" then what(k, t) else what
end

-- The camera that keeps something whole in the picture. o:
--   aim (Vector3 or fn(k, t)), way (from there to the camera, any length), wayTo
--   w, h = how many studs have to fit, wTo, hTo; fov (50), fovTo; roll, rollTo or roll = fn(k, t); ease
local function frame(s: Scene, seconds: number, o: any)
	s.shot(seconds, function(t: number, q: number)
		local k = ease(o.ease, q)
		local aim = spot(o.aim, k, t)
		local fov = mix(o.fov or 50, o.fovTo or o.fov or 50, k)
		local way: Vector3 = o.way:Lerp(o.wayTo or o.way, k).Unit
		local d = far(mix(o.w, o.wTo or o.w, k), mix(o.h, o.hTo or o.h, k), fov)
		local roll = if type(o.roll) == "function" then o.roll(k, t) else mix(o.roll or 0, o.rollTo or o.roll or 0, k)
		return CFrame.lookAt(clear(s, aim + way * d), aim) * A(0, 0, roll), fov
	end)
end

-- the middle of the fish, for `aim`
local function onFish(s: Scene): () -> Vector3
	return function()
		return if s.cf then s.cf.Position else s.at(0, 9, 0)
	end
end

-- Loose cubes that each go their own way, made a few a frame and moved in one go.
-- look(i) -> size, colour, material?; set(i, CFrame or nil, size?) and flush() from a tick
local function bits(s: Scene, n: number, look: (number) -> (Vector3, Color3, Enum.Material?)): any
	local b: any = { parts = {}, to = table.create(n, AWAY), n = n, dead = false }
	for i = 1, n do
		table.insert(s.jobs, function()
			if not b.dead then
				local size, color, material = look(i)
				b.parts[i] = s.take(size, color, material)
			end
		end)
	end
	function b.set(i: number, cf: CFrame?, size: Vector3?)
		b.to[i] = cf or AWAY
		local p = b.parts[i]
		if p and size and (p.Size - size).Magnitude > 0.06 then
			p.Size = size
		end
	end
	local moved: { BasePart }, to: { CFrame } = {}, {}
	function b.flush()
		table.clear(moved)
		table.clear(to)
		for i = 1, n do
			if b.parts[i] then
				table.insert(moved, b.parts[i])
				table.insert(to, b.to[i])
			end
		end
		if #moved > 0 then
			workspace:BulkMoveTo(moved, to, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end
	function b.stop()
		b.dead = true
		for i = 1, n do
			if b.parts[i] then
				s.give(b.parts[i])
				b.parts[i] = nil
			end
		end
	end
	return b
end

-- a cube stretched from one point to the other
local function link(a: Vector3, b: Vector3, wide: number): (CFrame?, Vector3?)
	local d = b - a
	local long = d.Magnitude
	if long < 0.05 then
		return nil, nil
	end
	local up = if math.abs(d.Y / long) > 0.95 then Vector3.zAxis else Vector3.yAxis
	return CFrame.lookAt((a + b) / 2, b, up), V(wide, wide, long)
end

-- the fish follows these points and slips into the sea on the way, with a splash where it goes in
local function slipAway(s: Scene, points: { Vector3 }, seconds: number, size: number, how: string?)
	local sea = s.C.Y + 0.6
	for i = 1, 60 do
		local p = along(points, ease(how, i / 60))
		if p.Y < sea and i > 4 then
			s.after(seconds * i / 60, function()
				s.ribbon(false)
				s.splash(V(p.X, sea, p.Z), size)
				s.sound("splash", 0.9, 0.85)
				s.wave({ at = V(p.X, sea, p.Z), from = 2, to = 34, seconds = 0.9 })
			end)
			break
		end
	end
	s.fly(points, seconds, { ease = how })
end

-- the same sound a few times, at moments of your own
local function rhythm(s: Scene, name: string, times: { number }, volume: number, pitch: number, climb: number?)
	for i, at in times do
		s.after(at, function()
			s.sound(name, volume, pitch + (climb or 0) * (i - 1))
		end)
	end
end

-- you, standing on your spot
local function standing(s: Scene, pose: string?)
	s.stand()
	s.act(pose or "stand", 0)
end

---------------------------------------------------------------------------
-- Bone Shark: bones float in the ring. Click by click they put themselves together; the last one is the
-- skull. Two red eyes, one bite, and it is alive. It ends in its mouth.
---------------------------------------------------------------------------
local BONE = { b = rgb(240, 231, 212), s = rgb(208, 195, 168), d = rgb(158, 143, 120) }
local BONES_AT = V(0, 9.5, 0)

-- { art, middle of the piece from the middle of the shark, where it floats before (x, z, turn), clicks at }
-- art: boxes in cells of 0.6 studs; the nose is on the left of the picture
local BONES: { { any } } = {
	{ { { 0, 0, 0, 2, 1.3, 1, "b" }, { -1.6, 2, 0, 1.6, 2.8, 0.8, "b" }, { -2.7, 4.1, 0, 1.4, 1.6, 0.8, "s" }, { -1.4, -1.7, 0, 1.4, 2.2, 0.8, "s" } }, V(-6.3, 0, 0), { -7, -5, 1.2 }, 0 }, -- tail
	{ { { 0, 0, 0, 2.2, 1.4, 1.4, "b" }, { 0, 1.3, 0, 0.8, 1.2, 0.8, "s" } }, V(-4.6, 0.1, 0), { 7.5, -8, 2.2 }, 0.42 },
	{ { { 0, 0, 0, 2.2, 1.7, 1.7, "b" }, { 0, 1.6, 0, 0.8, 1.6, 0.8, "s" }, { 0, -1.8, 1.2, 0.7, 2.2, 0.6, "s" }, { 0, -1.8, -1.2, 0.7, 2.2, 0.6, "s" } }, V(-3, 0.2, 0), { -11, 3, 0.4 }, 0.78 },
	{ { { 0, 0, 0, 2.2, 1.9, 1.9, "b" }, { 0, -2, 1.6, 0.8, 3, 0.6, "s" }, { 0, -2, -1.6, 0.8, 3, 0.6, "s" }, { 0, -3.7, 0, 0.8, 0.6, 3, "d" } }, V(-1.3, 0.3, 0), { 1.5, 5, 2.8 }, 1.08 },
	{ { { 0.6, 1.6, 0, 3.4, 1.4, 0.8, "s" }, { -0.2, 3, 0, 2.6, 1.4, 0.8, "b" }, { -1, 4.4, 0, 1.6, 1.4, 0.8, "s" } }, V(-0.6, 0.2, 0), { 12, 2, 1.7 }, 1.32 }, -- the fin
	{ { { 0, 0, 0, 2.2, 2.1, 2.1, "b" }, { 0, -2.2, 1.8, 0.8, 3.4, 0.6, "s" }, { 0, -2.2, -1.8, 0.8, 3.4, 0.6, "s" }, { 0, -4.1, 0, 0.8, 0.6, 3.4, "d" } }, V(0.4, 0.3, 0), { -4, 9, 0.9 }, 1.5 },
	{ { { 0, 0, 0, 2.2, 2.2, 2.2, "b" }, { 0, -2.2, 1.9, 0.8, 3.2, 0.6, "s" }, { 0, -2.2, -1.9, 0.8, 3.2, 0.6, "s" }, { -0.6, -3.6, 3, 2.6, 0.7, 2, "b" }, { -0.6, -3.6, -3, 2.6, 0.7, 2, "b" } }, V(2.1, 0.3, 0), { 6, 8, 2.5 }, 1.64 },
	{ { { 0.4, 0, 0, 6, 0.9, 3, "s" }, { 1, 0.9, -1.3, 0.6, 0.9, 0.4, "b" }, { 2.4, 0.9, -1.3, 0.6, 0.9, 0.4, "b" }, { 2.8, 0.9, 0.6, 0.5, 0.9, 1.6, "b" } }, V(4.9, -1.4, 0), { 9.5, -3.5, 3.6 }, 1.76 }, -- jaw
	{
		{ { -0.6, 1, 0, 6, 1.4, 3.2, "b" }, { 0.6, -0.5, 0, 8, 1.7, 3.2, "b" }, { -2.7, 0.6, 0, 1.4, 2.6, 3.6, "s" }, { 1, 0.6, -1.65, 1.5, 1.4, 0.3, "k" }, { 1, 0.6, 1.65, 1.5, 1.4, 0.3, "k" }, { 0.6, -1.8, -1.3, 0.6, 0.9, 0.4, "b" }, { 2, -1.8, -1.3, 0.6, 0.9, 0.4, "b" }, { 3.6, -1.8, 0, 0.6, 0.9, 2, "b" }, { 3.4, 0.4, 0, 1.4, 0.6, 1.6, "d" } },
		V(5, 0.9, 0),
		{ 3.4, -6.5, -0.5 },
		2.2,
	}, -- skull
}

local function bones(s: Scene, start: number, stretch: number, click: (number, Vector3) -> ()): any
	local set: any = { pieces = {}, open = 0, on = true }
	local C: CFrame = s.C
	for i, b in BONES do
		local rest: { number } = b[3]
		local rig = s.voxels(b[1], { cell = 0.6, key = BONE, hidden = true })
		set.pieces[i] = { rig = rig, home = C * CFrame.new(BONES_AT + b[2]), rest = C * CFrame.new(rest[1], 1.1, rest[2]) * A(0.25, rest[3], 0.3 * (i % 3 - 1)), at = start + b[4] * stretch, hit = false }
		rig.show(true)
	end
	local go = 0.3 * stretch
	set.stop = s.tick(function(_, t: number)
		for i, p in set.pieces do
			local k = math.clamp((s.t - p.at) / go, 0, 1)
			if k <= 0 then
				p.rig.place(p.rest * CFrame.new(0, math.sin(t * 1.6 + i * 1.7) * 0.22, 0) * A(math.sin(t * 1.1 + i) * 0.07, 0, math.sin(t * 1.3 + i * 2) * 0.09))
			else
				local e = k * k * (2 - k)
				local cf = p.rest:Lerp(p.home, e) + V(0, math.sin(e * math.pi) * 2.5, 0)
				if k >= 1 then
					cf = p.home + V(0, math.sin(t * 1.7) * 0.2, 0)
					if i == 8 then -- the jaw drops
						cf *= CFrame.new(-1.8, 0, 0) * A(0, 0, -set.open) * CFrame.new(1.8, 0, 0)
					end
					if not p.hit then
						p.hit = true
						click(i, p.home.Position)
					end
				end
				p.rig.place(cf)
			end
		end
	end)
	return set
end

local function boneClick(s: Scene): (number, Vector3) -> ()
	return function(i, pos)
		s.sound("click", 1.3, 0.7 + i * 0.07)
		s.sound(if i == #BONES then "impact" else "thud", if i == #BONES then 0.6 else 0.35, 1.5)
		s.puff(pos, if i == #BONES then 30 else 10, { color = BONE.b, color2 = BONE.d, size = 0.4, speed = 9, life = 0.6 })
		s.shake(if i == #BONES then 1.2 else 0.25, 0.25)
		for m = 0, 5 do
			s.mark(i * 6 + m + 28, if i == #BONES then s.colors.hot else s.colors.pale)
		end
	end
end

-- two red cubes in the holes of the skull
local function boneEyes(s: Scene): any
	return bits(s, 2, function()
		return V(0.55, 0.55, 0.3), tone(rgb(255, 60, 50)), NEON
	end)
end
local function lightEyes(s: Scene, eyes: any)
	for i = 1, 2 do
		eyes.set(i, s.C * CFrame.new(BONES_AT + V(5.6, 1.3, if i == 1 then -1.12 else 1.12)))
	end
	eyes.flush()
	s.twinkle(s.C:PointToWorldSpace(BONES_AT + V(5.6, 1.3, -1.6)), 3)
end

local function boneFilm(s: Scene)
	local at = s.at
	local eyes = boneEyes(s)
	local set = bones(s, 1.35, 1, boneClick(s))
	s.warm(20)
	standing(s)
	s.open(0.5)
	s.grey(0.45, 0)
	s.weather("ash", { much = 0.7, color = BONE.b })
	s.sound("bubble", 0.5, 0.6)
	s.sound("hover", 0.5, 0.4)
	-- the skull drifts by, right in front of the lens; you are far behind it
	frame(s, 1.4, { aim = at(1.5, 2.4, 6), way = V(6.5, 0.3, -20.5), wayTo = V(5, 0.9, -19.5), w = 11, h = 15.8, wTo = 10.5, hTo = 15, fov = 50 })
	if not s.beat(1.4) then
		return
	end
	-- click, click, click-click-click
	s.act("shock", 0.3)
	frame(s, 2.4, { aim = at(0, 9, 0), way = V(-0.75, -0.05, -1), wayTo = V(0.3, 0.1, -1), w = 19, h = 13, wTo = 17, hTo = 11, fov = 46 })
	if not s.beat(2.5) then
		return
	end
	-- nothing moves... then it looks at you
	frame(s, 1, { aim = at(5, 9.6, 0), way = V(0.9, 0.05, -1), wayTo = V(0.6, 0.02, -1), w = 9, h = 7, wTo = 7.5, hTo = 6, fov = 38 })
	s.after(0.42, function()
		lightEyes(s, eyes)
		s.sound("heartbeat", 1.5, 0.8)
		s.sound("error", 0.35, 0.5)
		s.over(0.45, function(k)
			set.open = 0.5 * smooth(k)
		end)
	end)
	if not s.beat(0.95) then
		return
	end
	-- the bite: now it has skin
	set.stop()
	for _, p in set.pieces do
		p.rig.burst(0.7, 10)
	end
	eyes.stop()
	s.grey(0, 0.1)
	s.sky("golden", 0.6)
	s.flash(BONE.b, 0.7, 0.3)
	s.sound("impact", 1.1, 1.1)
	s.sound("roar", 0.8, 1.15)
	s.shake(2.4, 0.5)
	s.wave({ color = s.colors.hot, from = 4, to = 60, height = 0.7 })
	s.puff(at(0, 9.5, 0), 60, { color = BONE.b, color2 = BONE.d, size = 0.7, speed = 24, reach = 9 })
	s.lights(1.3, 1.3)
	s.swim(function(t)
		return s.pose(at(0, 9.5 + math.sin(t * 1.7) * 0.3, 0), LEFT, at(0, 10, -30)) * A(0, math.sin(t * 2.2) * 0.12, 0), 5
	end)
	frame(s, 1.35, { aim = at(0, 9.5, 0), way = V(0.42, 0.1, -1), wayTo = V(-0.12, 0.05, -1), w = 18, h = 10, wTo = 17, hTo = 9, fov = 44, ease = "out" })
	if not s.beat(1.3) then
		return
	end
	-- it turns to the lens and bites
	local lens = at(-5, 8, -25.5)
	s.sound("riser", 1.1, 1.45)
	s.sound("whoosh", 0.8, 0.6)
	local way = { at(0, 9.5, 0), at(2.5, 9.9, -4), at(0.5, 9.3, -9.5), at(-4.2, 8.5, -22) }
	s.swim(function(t)
		local pos, dir = along(way, math.min(t, 1) ^ 1.15)
		return s.pose(pos, dir, lens), 11
	end)
	s.shot(1, function(_, k: number)
		local aim = at(1.5, 9, 0):Lerp(s.cf.Position, 0.45)
		return CFrame.lookAt(lens, aim) * A(0, 0, 0.1 * k), mix(56, 66, k)
	end)
	s.after(0.9, function()
		s.black(1, 0.07)
		s.quiet("riser")
		s.sound("thud", 1.4, 0.7)
		s.sound("crack1", 0.8, 0.7)
		s.hideFish()
	end)
	if not s.beat(1.25) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

local function boneCalm(s: Scene)
	local at = s.at
	local eyes = boneEyes(s)
	local set = bones(s, 0.9, 1.15, boneClick(s))
	standing(s)
	s.open(0.6)
	s.grey(0.35, 0.4)
	s.sound("bubble", 0.4, 0.6)
	frame(s, 4.2, { aim = at(0, 7.5, 2), way = V(-0.2, 0.05, -1), wayTo = V(0.15, 0.08, -1), w = 24, h = 16, wTo = 20, hTo = 14 })
	if not s.beat(3.7) then
		return
	end
	lightEyes(s, eyes)
	s.sound("heartbeat", 1, 0.8)
	if not s.beat(0.7) then
		return
	end
	s.grey(0, 0.8)
	s.sound("reveal", 0.7)
	set.stop()
	eyes.stop()
	for _, p in set.pieces do
		p.rig.grow(0.5, 0.01, "in", p.rig.stop)
	end
	s.puff(at(0, 9.5, 0), 40, { color = BONE.b, color2 = BONE.d, size = 0.6, speed = 8, reach = 9, pull = 5, life = 1.6 })
	s.float(s.pose(at(0, 9.5, 0), LEFT, at(0, 10, -30)), 3)
	frame(s, 1.8, { aim = at(0, 9.5, 0), way = V(0.15, 0.08, -1), w = 20, h = 12, wTo = 18, hTo = 11 })
	if not s.beat(1.8) then
		return
	end
	slipAway(s, { at(0, 9.5, 0), at(8, 10, 1), at(13, 4, 2), at(15, -9, 2) }, 1.1, 5, "in")
	frame(s, 1.3, { aim = at(4, 7, 0), way = V(0.1, 0.1, -1), w = 30, h = 18 })
	if not s.beat(1.3) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Celestial Dragon: you lie on your back and look at the stars. Lines join them to a dragon; it blinks,
-- swims down the sky into the ring, and what jumps out again is real. It goes back up as a falling star.
---------------------------------------------------------------------------
-- The way it swims. Until it wakes, its tail is at the first point and its head at the fifth
local STAR_WAY = { V(-17, 24, 25), V(-10, 31, 26), V(-2, 24, 27), V(6, 31, 26), V(14, 28, 25), V(20, 21, 19), V(16, 13, 9), V(7, 6.5, 3), V(0, 0, 0), V(-5, -9, -2), V(-9, -18, -4) }
local STAR_NODES = 11
-- extra stars: from which node, how far forward and up
local STAR_EXTRA = { { 11, 3.4, -1.4 }, { 11, 2.8, 1.5 }, { 11, -2.2, 3.8 }, { 8, -1, 3.2 }, { 6, -1, 3.2 }, { 4, -0.9, 2.6 }, { 1, -3.2, 2 }, { 1, -3, -1.8 } }
local STAR_LINKS = { { 12, 13 } }
for i = 1, STAR_NODES - 1 do
	table.insert(STAR_LINKS, { i, i + 1 })
end
for i, e in STAR_EXTRA do
	table.insert(STAR_LINKS, { e[1], STAR_NODES + i })
end

-- the star picture; o.head (0..1 of the way for its head) moves it, o.drawn = how many lines are there
local function starDragon(s: Scene, popFor: number): any
	local count = STAR_NODES + #STAR_EXTRA
	local way = {}
	for i, p in STAR_WAY do
		way[i] = s.at(p.X, p.Y, p.Z)
	end
	local gold, blue, white = tone(rgb(255, 224, 110)), tone(rgb(120, 190, 250)), CatchKit.PEARL
	local stars = bits(s, count, function(i)
		return V(1, 1, 1), if i == 13 then gold elseif i % 3 == 0 then white else gold, NEON
	end)
	local lines = bits(s, #STAR_LINKS, function()
		return V(0.4, 0.4, 1), blue, NEON
	end)
	local o: any = { head = 4 / 10, drawn = 0, eye = 1, alive = 0, t0 = s.t }
	local pos: { Vector3 } = table.create(count, Vector3.zero)
	local sea = s.C.Y + 0.8
	o.stop = s.tick(function(_, t: number)
		for i = 1, STAR_NODES do
			local k = o.head - (4 / 10) * (1 - (i - 1) / (STAR_NODES - 1))
			local p, dir = along(way, k)
			pos[i] = p + V(0, math.sin(t * 5 - i * 0.8) * 0.9 * o.alive, 0)
			for j, e in STAR_EXTRA do
				if e[1] == i then
					local up = V(0, 1, 0) - dir * dir.Y
					pos[STAR_NODES + j] = pos[i] + dir * e[2] + (if up.Magnitude > 0.1 then up.Unit else V(0, 0, 1)) * e[3]
				end
			end
		end
		local age = t - o.t0
		for i = 1, count do
			local k = math.clamp((age - ((i * 7) % count) / count * popFor) / 0.18, 0, 1)
			local big = (if i <= STAR_NODES then 1.35 else 0.95) * (1 + 0.18 * math.sin(t * 4 + i * 2.1))
			if i == 13 then
				big *= o.eye
			end
			local size = big * k * (1 + 0.8 * math.sin(k * math.pi))
			stars.set(i, if k > 0 and pos[i].Y > sea then CFrame.new(pos[i]) * A(0, 0, math.pi / 4) else nil, V(1, 1, 1) * math.max(size, 0.05))
		end
		for i, l in STAR_LINKS do
			local a, b = pos[l[1]], pos[l[2]]
			local k = math.clamp(o.drawn - i, 0, 1)
			local cf, size = nil, nil
			if k > 0.02 and a.Y > sea and b.Y > sea then
				cf, size = link(a, a:Lerp(b, k), 0.4)
			end
			lines.set(i, cf, size)
		end
		stars.flush()
		lines.flush()
	end)
	function o.gone()
		o.stop()
		stars.stop()
		lines.stop()
	end
	return o
end

local function celestialFilm(s: Scene)
	local at = s.at
	local sky = starDragon(s, 1.6)
	standing(s)
	s.open(0.4)
	s.weather("stars", { much = 0.8, at = at(0, 34, 34), box = V(120, 44, 10) })
	s.sound("hover", 0.5, 0.35)
	s.beats("chime", 5, 0.42, 0.45, 0.7, 0.12)
	-- from your shoes up into the night
	s.cam(1.7, { from = at(-5, 2.2, 8), to = at(-1, 2, 2), look = at(0, 5, 24), lookTo = at(0, 26, 26), fov = 52, fovTo = 58, ease = "in" })
	if not s.beat(1.15) then
		return
	end
	-- line by line
	frame(s, 1.8, { aim = at(0, 27, 26), way = V(0.05, -0.75, -0.8), wayTo = V(-0.05, -0.72, -0.8), w = 46, h = 22, wTo = 40, hTo = 18, fov = 58 })
	s.over(1.2, function(k)
		sky.drawn = k * (#STAR_LINKS + 1)
	end)
	rhythm(s, "tick", { 0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1.05 }, 0.7, 0.9, 0.09)
	if not s.beat(1.5) then
		return
	end
	-- it is only a picture... is it?
	s.duck(0, 1)
	frame(s, 0.9, { aim = at(14, 28, 25), way = V(0.1, -0.75, -0.8), w = 17, h = 11, wTo = 14, hTo = 9, fov = 34 })
	s.after(0.35, function()
		s.over(0.35, function(k)
			sky.eye = if k < 1 then 0.15 + 0.1 * k else 2
		end)
	end)
	s.after(0.7, function()
		s.sound("chime", 1.1, 1.7)
		s.twinkle(at(15.2, 29.5, 24), 6)
	end)
	if not s.beat(0.95) then
		return
	end
	-- it wakes up and swims down the sky
	s.sound("starship", 0.9, 1.1)
	s.sound("roar", 0.6, 1.4)
	s.act("shock", 0.3)
	s.over(1.35, function(k)
		sky.alive = math.min(1, k * 4)
		sky.head = mix(0.4, 1.25, k ^ 1.6)
	end)
	s.shot(1.2, function(_, k: number)
		local aim = at(8, 24, 24):Lerp(at(3, 6, 3), smooth(k))
		local d = far(mix(40, 30, k), 24, 62)
		return CFrame.lookAt(clear(s, aim + V(0.1, mix(-0.55, 0.1, k), -1).Unit * d), aim) * A(0, 0, mix(0, -0.14, k)), 62
	end)
	s.after(0.95, function()
		s.splash(at(0, 0.6, 0), 6)
		s.sound("splash", 1, 1.1)
		s.puff(at(0, 1, 0), 60, { kind = "spark", color = rgb(255, 226, 120), size = 1.6, speed = 22, pull = 8 })
		s.marks(0.6, { both = true, quiet = true })
	end)
	if not s.beat(1.3) then
		return
	end
	-- and out comes a real one
	sky.gone()
	s.flash(rgb(200, 225, 255), 0.6, 0.35)
	s.sound("impact", 1)
	s.sound("splash", 1.2, 0.8)
	s.sound("reveal", 0.9)
	s.shake(2, 0.5)
	s.splash(at(6, 0.6, 1), 8)
	s.wave({ color = s.colors.hot, from = 4, to = 70 })
	s.ribbon(true, rgb(255, 220, 110), rgb(110, 190, 250))
	s.fly({ at(12, -10, 3), at(6.5, 5, 1), at(-0.5, 11.5, -2), at(-9, 11.5, -3), at(-18, 6, -4) }, 1.4, { ease = "linear", speed = 7 })
	s.after(0.5, function()
		s.slow(0.13, 0.15)
		s.sound("whoosh", 0.9, 0.5)
		s.lights(1.35, 1.6, nil, 0.1)
		s.puff(s.cf.Position, 50, { kind = "spark", color = rgb(255, 230, 140), size = 1.2, speed = 12, reach = 8, pull = 2, life = 1.6 })
	end)
	frame(s, 1.9, { aim = function(k)
		return at(1, 7, 0):Lerp(s.cf.Position, smooth(k * 3))
	end, way = V(0.25, -0.08, -1), wayTo = V(-0.3, 0.1, -1), w = 24, h = 15, wTo = 21, hTo = 12, fov = 48 })
	if not s.beat(1.9) then
		return
	end
	-- home again, as a falling star that falls upward
	s.slow(1, 0.05)
	s.sound("starship", 0.8, 1.5)
	local from: Vector3 = s.cf.Position
	s.fly({ from, from + V(-8, 0, 3), at(-14, 22, 12), at(6, 46, 40), at(30, 74, 70) }, 0.95, { ease = "in", speed = 9 })
	s.shot(1, function(_, k: number)
		return CFrame.lookAt(at(9, 7.6, -27), at(-5, 12, 0):Lerp(at(3, 34, 30), smooth(k * 1.3))), 72
	end)
	s.after(0.9, function()
		s.ribbon(false)
		s.hideFish()
		s.twinkle(at(20, 60, 56), 10)
		s.sound("chime", 0.9, 1.9)
	end)
	if not s.beat(1) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function celestialCalm(s: Scene)
	local at = s.at
	local sky = starDragon(s, 1.2)
	standing(s)
	s.open(0.6)
	s.weather("stars", { much = 0.6, at = at(0, 34, 34), box = V(120, 44, 10) })
	s.beats("chime", 5, 0.5, 0.35, 0.7, 0.12)
	s.over(2.2, function(k)
		sky.drawn = smooth((k - 0.3) / 0.7) * (#STAR_LINKS + 1)
	end)
	frame(s, 2.6, { aim = at(0, 27, 26), way = V(0.05, -0.75, -0.8), w = 50, h = 26, wTo = 46, hTo = 22, fov = 58 })
	if not s.beat(2.6) then
		return
	end
	s.sound("starship", 0.5, 0.9)
	s.over(2, function(k)
		sky.alive = smooth(k * 3)
		sky.head = mix(0.4, 1.25, smooth(k))
	end)
	s.shot(2, function(_, k: number)
		local aim = at(4, 25, 25):Lerp(at(1, 9, 2), smooth(k))
		return CFrame.lookAt(clear(s, aim + V(0.05, mix(-0.7, 0.05, smooth(k)), -1).Unit * far(42, 24, 58)), aim), 58
	end)
	if not s.beat(1.9) then
		return
	end
	sky.gone()
	s.sound("splash", 0.7, 0.9)
	s.sound("reveal", 0.7)
	s.splash(at(6, 0.6, 1), 5)
	s.fly({ at(9, -9, 2), at(5, 5, 1), at(0, 10, -2), at(-3, 10.5, -2) }, 1.5, { ease = "out", speed = 4 })
	frame(s, 2.4, { aim = at(-1, 9, -1), way = V(0.05, 0.05, -1), w = 28, h = 17, wTo = 24, hTo = 14 })
	if not s.beat(2.3) then
		return
	end
	s.fly({ at(-3, 10.5, -2), at(-10, 14, 4), at(-6, 30, 20), at(10, 60, 50) }, 1.2, { ease = "in" })
	s.after(1, function()
		s.hideFish()
		s.sound("chime", 0.6, 1.7)
	end)
	if not s.beat(1.1) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Solar Leviathan: a giant sun over the sea, and the moon slides in front. Dark, silent; only a burning
-- ring is left. Then the ring turns, lets go of its own tail, and has a face.
---------------------------------------------------------------------------
local SUN = V(0, 20, 12)
local DISC = { "...hhhh...", ".hhhhhhhh.", ".hhhhhhhh.", "hhhhhhhhhh", "hhhhhhhhhh", "hhhhhhhhhh", "hhhhhhhhhh", ".hhhhhhhh.", ".hhhhhhhh.", "...hhhh..." }

local function eclipse(s: Scene): any
	local C: CFrame = s.C
	local o: any = { angle = 0, arc = TAU, speed = 0.9, r = 10.2, spin = 0.3, on = true }
	o.sun = s.voxels(DISC, { cell = 1.65, key = { h = rgb(255, 176, 60) }, neon = "h", hidden = true, at = C * CFrame.new(SUN) })
	o.core = s.voxels({ ".pppp.", "pppppp", "pppppp", "pppppp", "pppppp", ".pppp." }, { cell = 1.65, key = { p = rgb(255, 226, 130) }, neon = "p", hidden = true, at = C * CFrame.new(SUN - V(0, 0, 1)) })
	local rays = {}
	for i = 0, 11 do
		local long = if i % 2 == 0 then 3 else 1.8
		local a = i / 12 * TAU
		local r = 9.6 + long / 2
		table.insert(rays, { rel = CFrame.new(math.cos(a) * r, math.sin(a) * r, 0) * A(0, 0, a), size = V(long, 1.4, 1.2), color = if i % 2 == 0 then rgb(255, 150, 40) else rgb(255, 204, 90) })
	end
	o.rays = s.rig(rays, { hidden = true })
	o.moon = s.voxels(DISC, { cell = 1.78, key = { h = rgb(22, 18, 30) }, hidden = true, at = C * CFrame.new(SUN + V(32, 5, -2.6)) })
	-- the burning ring; k = 1 is its head
	o.fire = s.chain({ count = 28, neon = true, grow = 0, colors = { rgb(255, 170, 50), rgb(255, 120, 36), rgb(255, 212, 110) }, width = function(k)
		return 0.7 + 1.1 * k + 0.35 * math.sin(k * 40)
	end, curve = function(k, t)
		local a = o.angle - (1 - k) * o.arc
		local r = o.r + math.sin(k * 25 + t * 9) * 0.35
		return s.at(SUN.X + math.cos(a) * r, SUN.Y + math.sin(a) * r, SUN.Z - 3)
	end })
	s.tick(function(dt, t)
		o.angle += o.speed * dt
		if o.on then
			o.rays.place(C * CFrame.new(SUN + V(0, 0, 0.4)) * A(0, 0, t * o.spin))
			o.core.scale(1 + 0.03 * math.sin(t * 5))
		end
	end)
	return o
end

-- it swims at the head of the burning ring
local function ringSwim(s: Scene, o: any)
	local lens = s.at(0, 12, -34)
	s.swim(function(t)
		local a = o.angle
		return s.pose(s.at(SUN.X + math.cos(a) * (o.r + 0.6), SUN.Y + math.sin(a) * (o.r + 0.6), SUN.Z - 3), V(-math.sin(a), math.cos(a), 0), lens), 7
	end)
end

local function solarFilm(s: Scene)
	local at = s.at
	local o = eclipse(s)
	standing(s)
	s.open(0.35)
	for _, rig in { o.sun, o.core, o.rays } do
		rig.show(true)
	end
	s.sound("reveal", 0.6, 0.7)
	s.sound("hover", 0.5, 0.6)
	-- the biggest sun you ever saw, and you, tiny, under it
	frame(s, 3, { aim = at(0, 16, 12), way = V(-0.12, -0.3, -1), wayTo = V(0.05, -0.3, -1), w = 38, h = 32, wTo = 33, hTo = 29, fov = 62, ease = "linear" })
	if not s.beat(1.1) then
		return
	end
	-- something cold slides over it
	local C: CFrame = s.C
	o.moon.show(true)
	o.moon.move(1.45, C * CFrame.new(SUN + V(0, -0.2, -2.6)), "out")
	s.sky("night", 1.3)
	s.lights(0.3, 0.3, 0.6, 1.2)
	s.sound("whoosh", 1, 0.35)
	s.sound("rumble", 0.7, 0.7)
	s.over(1.4, function(k)
		o.spin = 0.3 * (1 - k)
	end)
	if not s.beat(1.45) then
		return
	end
	-- total darkness: one last glint, then only the ring
	s.quiet("rumble")
	s.duck(0, 1.2)
	o.sun.hide()
	o.core.hide()
	o.rays.hide()
	o.on = false
	o.speed = 0.25
	o.fire.reach(0.5, 1, "smooth")
	s.act("shock", 0.4)
	s.twinkle(at(6.4, 26.5, 7), 10)
	s.sound("chime", 0.9, 0.7)
	s.beats("heartbeat", 2, 0.42, 1.2, 0.8)
	if not s.beat(0.95) then
		return
	end
	-- the ring bites loose: it was the fish all along
	o.angle, o.speed, o.arc = 0.6, 4.6, 4.5
	ringSwim(s, o)
	s.over(1.3, function(k)
		o.arc = mix(5.2, 3.4, k)
		o.r = mix(10.2, 11.5, smooth(k))
	end)
	s.flash(rgb(255, 190, 90), 0.75, 0.4)
	s.sound("roar", 1)
	s.sound("boom", 0.9, 0.8)
	s.shake(2.4, 0.8)
	s.kick(12, 0.7)
	s.lights(1.2, 1.4, 1, 0.1)
	s.sky("sunrise", 1.2)
	s.weather("embers", { much = 1.6, box = V(80, 1, 70) })
	s.wave({ color = rgb(255, 160, 60), at = at(SUN.X, 1, 4), from = 6, to = 80 })
	frame(s, 1.45, { aim = at(0, 19, 9), way = V(0.25, -0.22, -1), wayTo = V(-0.25, -0.12, -1), w = 36, h = 34, wTo = 32, hTo = 30, fov = 62, roll = -0.06, rollTo = 0.08 })
	if not s.beat(1.4) then
		return
	end
	-- it hangs before the free sun
	o.moon.burst(0.8, 16)
	o.fire.stop()
	o.on = true
	for _, rig in { o.sun, o.core, o.rays } do
		rig.show(true)
	end
	o.spin = 0.7
	s.ribbon(true, rgb(255, 170, 50), rgb(255, 90, 40))
	s.sky("morning", 0.5)
	s.sound("impact", 0.9)
	s.sound("fanfare", 0.8)
	s.flash(rgb(255, 220, 140), 0.5, 0.3)
	s.fly({ at(-20, 14, -1), at(-9, 15.5, -3), at(1, 15.5, -4), at(4, 15, -4) }, 1.5, { ease = "out", speed = 5 })
	frame(s, 1.5, { aim = function(k)
		return at(-2, 16.5, 2):Lerp(s.cf.Position, 0.6)
	end, way = V(0.15, -0.25, -1), wayTo = V(-0.1, -0.2, -1), w = 24, h = 18, wTo = 21, hTo = 15, fov = 46 })
	if not s.beat(1.5) then
		return
	end
	-- the sun sets, with a hiss
	s.dive(0.6)
	for _, rig in { o.sun, o.core, o.rays } do
		rig.fade(1, 0.5)
	end
	s.after(0.52, function()
		s.sound("bubble", 1, 0.5)
		s.puff(at(0, 2, 0), 50, { kind = "smoke", color = rgb(244, 236, 226), color2 = rgb(200, 196, 200), size = 5, speed = 16, pull = -8, life = 1.4, reach = 6 })
	end)
	s.cam(0.9, { from = at(-8, 8, -28), look = at(0, 13, 0), lookTo = at(0, 5, 0), fov = 68 })
	if not s.beat(0.85) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function solarCalm(s: Scene)
	local at = s.at
	local o = eclipse(s)
	standing(s)
	s.open(0.6)
	for _, rig in { o.sun, o.core, o.rays } do
		rig.show(true)
	end
	s.sound("hover", 0.4, 0.6)
	frame(s, 4, { aim = at(0, 16, 12), way = V(0, -0.3, -1), w = 38, h = 33, wTo = 35, hTo = 31, fov = 62 })
	if not s.beat(0.9) then
		return
	end
	o.moon.show(true)
	o.moon.move(1.9, s.C * CFrame.new(SUN + V(0, -0.2, -2.6)), "smooth")
	s.sky(0.72, 1.9)
	s.lights(0.5, 0.5, 0.8, 1.5)
	if not s.beat(1.9) then
		return
	end
	o.sun.hide()
	o.core.hide()
	o.rays.hide()
	o.on = false
	o.speed = 0.3
	o.fire.reach(0.9, 1, "smooth")
	s.sound("chime", 0.6, 0.7)
	if not s.beat(1.2) then
		return
	end
	o.angle, o.speed, o.arc = 2.6, 1.1, 4.4
	ringSwim(s, o)
	s.lights(1.2, 1.2, 1, 0.5)
	s.sound("reveal", 0.7, 0.8)
	frame(s, 2, { aim = at(0, 19, 9), way = V(0, -0.2, -1), w = 35, h = 34, fov = 62 })
	if not s.beat(2) then
		return
	end
	local here: Vector3 = s.cf.Position
	o.fire.reach(1, 0, "in")
	slipAway(s, { here, at(-12, 14, 4), at(-7, 5, 1), at(-2, -10, 0) }, 1.5, 5, "smooth")
	frame(s, 1.6, { aim = at(-3, 11, 5), way = V(0, 0.05, -1), w = 34, h = 26 })
	if not s.beat(1.5) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Star Kraken: your line hooks a star. Arms come out of the sea and pick them all, yours last. In the
-- dark it rises with the stars round its head, plays with them, and throws them back.
---------------------------------------------------------------------------
local STAR_SPOTS = { V(12.5, 17, 7), V(6.5, 23, 10), V(0, 18.5, 9), V(-7, 23.5, 10), V(-13, 17, 7) }
local STAR_ART = { "..h..", ".hhh.", "hhwhh", ".hhh.", ".h.h." }
-- which arm takes which star, and when (reach out, pull down)
local GRABS = { { 1, 1, 0 }, { 2, 5, 0.3 }, { 1, 2, 0.75 }, { 2, 4, 1.02 }, { 3, 3, 1.45 } }

local function pixelStars(s: Scene): { any }
	local stars = {}
	for i, p in STAR_SPOTS do
		stars[i] = s.voxels(STAR_ART, { cell = 0.72, depth = 1.4, key = { h = rgb(255, 214, 96), w = rgb(255, 246, 214) }, neon = "hw", at = CFrame.new(s.at(p.X, p.Y, p.Z)), hidden = true })
	end
	return stars
end

local function thief(s: Scene, x: number, z: number): any
	local root: Vector3 = s.at(x, -2, z)
	local arm: any = { tip = root + V(0, 1, 0) }
	arm.chain = s.chain({ count = if s.low then 9 else 13, width = 2.1, tip = 0.3, grow = 0, colors = { rgb(112, 62, 176), rgb(88, 46, 146), rgb(232, 126, 224) }, curve = function(k, t)
		local bend: Vector3 = root + V((arm.tip.X - root.X) * 0.15, math.max(arm.tip.Y - root.Y, 1) * 0.72, -2.5)
		local p = root:Lerp(bend, k):Lerp(bend:Lerp(arm.tip, k), k)
		return p + V(math.sin(t * 3 + k * 5 + x) * 0.9 * k * (1 - k) * 3, 0, 0)
	end })
	return arm
end

-- an arm goes up to a star and pulls it under
local function grab(s: Scene, arm: any, star: any, slow: number, hit: () -> ())
	local from: Vector3 = arm.tip
	local to: Vector3 = star.cf.Position
	arm.chain.grow = 1
	s.over(0.32 * slow, function(k)
		arm.tip = from:Lerp(to, ease("out", k))
	end, function()
		hit()
		local down = V(mix(to.X, s.C.X, 0.25), s.C.Y - 5, to.Z - 2)
		s.over(0.34 * slow, function(k)
			arm.tip = to:Lerp(down, ease("in", k))
			star.place(CFrame.new(arm.tip) * A(0, 0, k * 2))
		end, function()
			star.hide()
		end)
	end)
end

-- the stars go round its head
local function crown(s: Scene, stars: { any }, o: any)
	s.tick(function(dt, t)
		if not o.on then
			return
		end
		o.a += o.speed * dt
		local mid: Vector3 = if s.cf then s.cf.Position else s.at(0, 9, 0)
		for i, star in stars do
			local a = o.a + i / #stars * TAU
			star.place(CFrame.new(mid + V(math.cos(a) * o.r, o.y + math.sin(t * 3 + i * 2) * o.hop, math.sin(a) * o.r * 0.75)) * A(0, 0, math.sin(t * 2 + i) * 0.3))
		end
	end)
end

local function throwBack(s: Scene, stars: { any }, seconds: number)
	for i, star in stars do
		local p = STAR_SPOTS[i]
		star.move(seconds * (0.8 + 0.06 * i), CFrame.new(s.at(p.X * 1.4, p.Y + 6, p.Z + 6)) * A(0, 0, TAU / 5), "out")
	end
end

local function starFilm(s: Scene)
	local at = s.at
	local stars = pixelStars(s)
	local arms = { thief(s, 9, 1), thief(s, -9, 1), thief(s, 1, 3) }
	s.hook({ to = function()
		return stars[3].cf.Position
	end, sound = false })
	s.boil(0)
	for _, star in stars do
		star.show(true)
	end
	local mine = 1
	s.tick(function(_, t)
		if mine > 0 then
			local p = STAR_SPOTS[3]
			stars[3].place(CFrame.new(at(p.X + math.sin(t * 9) * 0.25, p.Y + math.sin(t * 6) * 0.4, p.Z)) * A(0, 0, math.sin(t * 7) * 0.2))
		end
	end)
	s.weather("stars", { much = 0.5, at = at(0, 34, 40), box = V(110, 40, 8) })
	s.sound("chime", 0.8, 1.3)
	s.sound("hover", 0.5, 0.8)
	-- you fish in the sky, and something bites
	frame(s, 1.2, { aim = at(0, 12.5, 17), way = V(1, -0.26, -0.75), wayTo = V(0.8, -0.32, -0.9), w = 20, h = 25, wTo = 21, hTo = 25, fov = 60 })
	if not s.beat(1.2) then
		return
	end
	-- all of them, one by one
	frame(s, 2.35, { aim = at(0, 13.5, 8), way = V(0.12, -0.24, -1), wayTo = V(-0.06, -0.3, -1), w = 34, h = 27, wTo = 31, hTo = 25, fov = 62 })
	for n, g in GRABS do
		s.after(g[3], function()
			if g[2] == 3 then
				mine = 0
			end
			s.sound("whoosh", 0.7, 0.9 - n * 0.06)
			grab(s, arms[g[1]], stars[g[2]], 1, function()
				s.sound("coin", 0.7, 1.35 - n * 0.14)
				s.sound("thud", 0.7, 0.8)
				s.puff(stars[g[2]].cf.Position, 14, { kind = "spark", color = rgb(255, 226, 120), size = 1.2, speed = 12 })
				s.lights(1 - n * 0.17, 1 - n * 0.17, 1 - n * 0.15, 0.2)
				s.tint(rgb(60, 44, 110), n * 0.11, 0.2)
				if n == #GRABS then
					s.letGo()
					s.act("shock", 0.15)
					s.shake(0.8, 0.3)
				end
			end)
		end)
	end
	if not s.beat(2.35) then
		return
	end
	-- no light at all
	for _, arm in arms do
		arm.chain.stop()
	end
	s.black(0.86, 0.12)
	s.duck(0, 0.9)
	s.beats("heartbeat", 2, 0.36, 1.4, 0.8)
	frame(s, 0.8, { aim = at(0, 7, 2), way = V(0, -0.02, -1), w = 24, h = 17, fov = 50 })
	if not s.beat(0.75) then
		return
	end
	-- it comes up wearing them
	s.black(0, 0.15)
	s.tint(nil, 0, 0.3)
	s.lights(1.35, 1.4, 1, 0.1)
	local o = { a = 0, speed = 2.6, r = 8.4, y = 4.8, hop = 0.5, on = true }
	crown(s, stars, o)
	s.after(0.12, function()
		for _, star in stars do
			star.show(true)
		end
	end)
	s.sound("roar", 0.9, 0.8)
	s.sound("splash", 1.2, 0.7)
	s.sound("boom", 0.8)
	s.shake(2, 0.6)
	s.splash(at(0, 0.6, 0), 9)
	s.wave({ color = s.colors.hot, from = 5, to = 70 })
	s.column(at(8.5, 0.6, 4), 9, 2.4, 0.5)
	s.column(at(-8.5, 0.6, 4), 9, 2.4, 0.5)
	local lens = at(0, 9, -26)
	s.swim(function(t)
		local k = math.min(t / 0.7, 1)
		return s.pose(at(0, mix(-7, 9, ease("back", k)) + math.sin(t * 1.8) * 0.3, 0), V(math.sin(t * 1.6) * 0.3, 1, 0), lens), 5
	end)
	frame(s, 1.5, { aim = at(0, 9.5, 0), way = V(-0.12, -0.08, -1), wayTo = V(0.1, -0.05, -1), w = 23, h = 17, wTo = 21, hTo = 15, fov = 52, ease = "out" })
	if not s.beat(1.45) then
		return
	end
	-- it juggles, and it is very pleased with itself
	o.speed = 5.5
	s.over(0.3, function(k)
		o.hop = mix(0.5, 2, k)
		o.r = mix(8.4, 7.4, k)
		o.y = mix(4.8, 5.8, k)
	end)
	rhythm(s, "coin", { 0, 0.18, 0.36, 0.54, 0.72 }, 0.5, 1.1, 0.12)
	frame(s, 1, { aim = at(0, 10.8, 0), way = V(0.35, 0.12, -1), wayTo = V(0.15, 0.02, -1), w = 15, h = 13, wTo = 14, hTo = 12, fov = 42 })
	if not s.beat(1) then
		return
	end
	-- and gives them back
	o.on = false
	throwBack(s, stars, 0.7)
	s.sound("whoosh", 1.1, 1.3)
	s.sound("reveal", 0.9)
	s.lights(1, 1, 1, 0.4)
	s.puff(at(0, 13, 0), 60, { kind = "spark", color = rgb(255, 226, 120), size = 1.4, speed = 30, pull = 10, reach = 6 })
	slipAway(s, { at(0, 9, 0), at(0, 11, 0), at(0, 3, 0), at(0, -10, 0) }, 0.9, 7, "in")
	frame(s, 0.95, { aim = at(0, 12, 4), way = V(0, -0.2, -1), w = 36, h = 27, wTo = 40, hTo = 30, fov = 62 })
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function starCalm(s: Scene)
	local at = s.at
	local stars = pixelStars(s)
	local arms = { thief(s, 9, 1), thief(s, -9, 1), thief(s, 1, 3) }
	s.hook({ to = stars[3].cf.Position, sound = false, open = 0.6 })
	s.boil(0)
	for _, star in stars do
		star.show(true)
	end
	s.sound("chime", 0.6, 1.2)
	frame(s, 4, { aim = at(0, 13.5, 8), way = V(0.05, -0.27, -1), w = 36, h = 29, wTo = 33, hTo = 27, fov = 62 })
	for n, g in GRABS do
		s.after(0.7 + g[3] * 1.2, function()
			grab(s, arms[g[1]], stars[g[2]], 1.8, function()
				s.sound("coin", 0.4, 1.35 - n * 0.14)
				s.lights(1 - n * 0.12, 1 - n * 0.12, 1, 0.5)
				if n == #GRABS then
					s.letGo()
				end
			end)
		end)
	end
	if not s.beat(3.8) then
		return
	end
	for _, arm in arms do
		arm.chain.stop()
	end
	local o = { a = 0, speed = 1.2, r = 8, y = 4, hop = 0.5, on = true }
	crown(s, stars, o)
	for _, star in stars do
		star.show(true)
	end
	s.lights(1.3, 1.2, 1, 0.8)
	s.sound("reveal", 0.7, 0.8)
	s.splash(at(0, 0.6, 0), 5)
	local lens = at(0, 9, -26)
	s.swim(function(t)
		return s.pose(at(0, mix(-7, 9, ease("out", math.min(t / 1.2, 1))) + math.sin(t * 1.6) * 0.25, 0), V(0, 1, 0), lens), 3
	end)
	frame(s, 2.4, { aim = at(0, 9.5, 0), way = V(0, -0.05, -1), w = 22, h = 17, wTo = 20, hTo = 15 })
	if not s.beat(2.4) then
		return
	end
	o.on = false
	throwBack(s, stars, 1)
	s.sound("chime", 0.6, 1.6)
	slipAway(s, { at(0, 9, 0), at(0, 10, 0), at(0, 3, 0), at(0, -10, 0) }, 1.2, 5, "smooth")
	frame(s, 1.2, { aim = at(0, 12, 4), way = V(0, -0.2, -1), w = 38, h = 29, fov = 62 })
	if not s.beat(1.2) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Dream Eater Leviathan: the sweetest dream, a rainbow over the ring. Something slurps it up band by band,
-- and the colour of the whole world goes with it. Then it burps... and paints a new one across the sky.
---------------------------------------------------------------------------
local BANDS = { rgb(255, 98, 112), rgb(255, 168, 76), rgb(255, 228, 100), rgb(112, 222, 144), rgb(100, 172, 255) }

local function rainbow(s: Scene): { any }
	local bands = {}
	-- (phones get three broad ones)
	local list = if s.low then { 1, 3, 5 } else { 1, 2, 3, 4, 5 }
	local wide = if s.low then 2.6 else 1.6
	for n, i in list do
		local r = 19.4 - (n - 1) * wide * 0.97
		local band: any = { from = 0, to = 1, i = i }
		-- from 0 (left foot) to 1 (right foot)
		band.chain = s.chain({ count = 13, width = wide, tip = 1, colors = { BANDS[i], shade(BANDS[i], 0.12) }, curve = function(k)
			local a = math.pi * mix(band.from, band.to, k)
			return s.at(math.cos(a) * r, 0.4 + math.sin(a) * r, 10)
		end })
		bands[n] = band
	end
	return bands
end

local function slide(s: Scene, band: any, seconds: number, from: number, to: number, how: string)
	local f0, t0 = band.from, band.to
	s.over(seconds, function(k)
		local e = ease(how, k)
		band.from, band.to = mix(f0, from, e), mix(t0, to, e)
		band.chain.grow = if band.to - band.from < 0.01 then 0 else 1
	end)
end

-- the drain in the sea at the rainbow's right foot
local function gulpHole(s: Scene): any
	local ink, edge = rgb(34, 16, 58), rgb(74, 34, 112)
	return s.voxels({ { 0, 0, 0, 8, 0.4, 5, ink }, { 0, 0, 0, 5, 0.42, 8, ink }, { 4.4, 0.1, 1, 1.4, 0.7, 2.6, edge }, { -4.4, 0.1, -1, 1.4, 0.7, 2.6, edge }, { 1, 0.1, -4.4, 2.6, 0.7, 1.4, edge }, { -1, 0.1, 4.4, 2.6, 0.7, 1.4, edge } }, { at = CFrame.new(s.at(-16, 0.8, 9)), scale = 0.05, hidden = true })
end

-- it flies the arch from right to left and leaves the rainbow behind it
local function paintSky(s: Scene, bands: { any }, seconds: number)
	local r = 16.2
	s.swim(function(t)
		local a = math.pi * mix(0.86, -0.14, math.min(t / seconds, 1))
		for _, band in bands do
			band.from, band.to = math.clamp(a / math.pi + 0.13, 0, 1), 1
			band.chain.grow = if band.from > 0.985 then 0 else 1
		end
		return s.pose(s.at(math.cos(a) * r, 0.4 + math.sin(a) * r, 8.6), V(math.sin(a), -math.cos(a), 0), s.at(0, 9, -30)), 7
	end)
end

local function dreamFilm(s: Scene)
	local at = s.at
	local bands = rainbow(s)
	local hole = gulpHole(s)
	standing(s, "hold")
	s.open(0.4)
	local petals = s.weather("petals", { much = 1.3 })
	s.sound("reward", 0.6, 1)
	s.sound("hover", 0.4, 1)
	-- lovely
	frame(s, 1.5, { aim = at(0, 9.5, 10), way = V(0.12, 0.12, -1), wayTo = V(0, 0.05, -1), w = 45, h = 25, wTo = 42, hTo = 23, fov = 58, ease = "linear" })
	if not s.beat(1.4) then
		return
	end
	-- slurp, slurp, slurp
	petals.stop()
	hole.show(true)
	hole.grow(0.3, 1, "back")
	s.tick(function(_, t)
		hole.place(CFrame.new(at(-16, 0.8, 9)) * A(0, t * 5, 0))
	end)
	s.sound("rumble", 0.5, 1.2)
	s.act("shock", 0.3)
	for i, band in bands do
		s.after(0.1 + (i - 1) * (1.45 / #bands), function()
			slide(s, band, 0.5, 1, 1, "in")
			s.sound("bubble", 1, 1.35 - i * 0.13)
			s.sound("whoosh", 0.6, 1.3 - i * 0.14)
			s.after(0.45, function()
				s.grey(i / #bands, 0.12)
				s.splash(at(-16, 0.9, 9), 2 + i * 0.4)
				s.shake(0.3 + i * 0.12, 0.2)
			end)
		end)
	end
	frame(s, 2, { aim = function(k)
		return at(4, 12, 10):Lerp(at(-14, 4.5, 9), k)
	end, way = V(0.1, 0.1, -1), wayTo = V(0.35, 0.25, -1), w = 34, h = 22, wTo = 17, hTo = 13, fov = 56 })
	if not s.beat(2) then
		return
	end
	-- nothing left. No colour, no sound; a nose
	s.quiet("rumble")
	s.duck(0, 1.7)
	hole.grow(0.35, 0.02, "in")
	s.lights(0.8, 0.5, nil, 0.2)
	s.swim(function(t)
		local k = smooth(t / 1)
		return s.pose(at(mix(-16, -11, k), mix(-11, 7.5, k), 7), V(0.55, 1, -0.3):Lerp(V(1, 0.12, -0.35), k).Unit, at(-6, 8, -20)), 2
	end)
	s.sound("bubble", 0.4, 0.5)
	frame(s, 1.1, { aim = at(-10.5, 6.2, 7), way = V(0.35, 0.12, -1), wayTo = V(0.2, 0.05, -1), w = 23, h = 13, fov = 48 })
	if not s.beat(1.05) then
		return
	end
	s.swim(nil)
	s.sound("heartbeat", 1.4, 0.7)
	s.eyeShot(0.7)
	if not s.beat(0.7) then
		return
	end
	-- burp! everything comes back
	s.grey(0, 0.12)
	s.lights(1.35, 1.4, 1, 0.1)
	s.flash(rgb(255, 170, 230), 0.7, 0.35)
	s.sound("impact", 0.9, 1.2)
	s.sound("bubble", 1.4, 0.45)
	s.sound("fanfare", 0.9)
	s.shake(2, 0.5)
	s.kick(10, 0.5)
	local mouth: Vector3 = s.parts().mid
	for i = 1, if s.low then 2 else 4 do
		s.after((i - 1) * 0.12, function()
			s.wave({ color = BANDS[i], at = V(mouth.X, s.C.Y + 1, mouth.Z), from = 3, to = 60, seconds = 0.9, height = 0.8 })
			s.puff(mouth + s.cf.LookVector * 9, 26, { color = BANDS[i], color2 = BANDS[i + 1], size = 1.1, speed = 26, reach = 3, pull = 14, life = 1.2 })
		end)
	end
	local here: Vector3 = s.cf.Position
	s.act("hold", 0.4)
	s.swim(function(t)
		return s.pose(here + V(t * 1.6, math.sin(t * 2) * 0.4, -t), V(1, 0.1, -0.22), at(-6, 9, -30)), 5
	end)
	frame(s, 1.25, { aim = onFish(s), way = V(0.1, 0.02, -1), wayTo = V(-0.2, 0.08, -1), w = 23, h = 13, wTo = 20.5, hTo = 11, fov = 46, ease = "out" })
	if not s.beat(1.2) then
		return
	end
	-- and it paints a new one
	s.ribbon(true, BANDS[1], BANDS[5])
	paintSky(s, bands, 1.1)
	s.sound("starship", 0.6, 1.5)
	rhythm(s, "chime", { 0.1, 0.3, 0.5, 0.7, 0.9 }, 0.6, 0.8, 0.15)
	s.after(0.93, function()
		s.ribbon(false)
		s.splash(at(16, 0.6, 9), 7)
		s.sound("splash", 1)
	end)
	frame(s, 1.35, { aim = at(0, 10.5, 9), way = V(-0.12, -0.1, -1), wayTo = V(0.05, -0.02, -1), w = 44, h = 27, fov = 58 })
	if not s.beat(1.3) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function dreamCalm(s: Scene)
	local at = s.at
	local bands = rainbow(s)
	standing(s, "hold")
	s.open(0.6)
	s.weather("petals", { much = 0.8 })
	s.sound("reward", 0.4, 1)
	frame(s, 3.6, { aim = at(0, 9.5, 10), way = V(0, 0.08, -1), w = 45, h = 25, fov = 58 })
	if not s.beat(1.1) then
		return
	end
	for i, band in bands do
		s.after((i - 1) * (1.5 / #bands), function()
			slide(s, band, 0.9, 1, 1, "smooth")
			s.sound("bubble", 0.5, 1.3 - i * 0.12)
			s.grey(0.9 * i / #bands, 0.6)
		end)
	end
	if not s.beat(2.5) then
		return
	end
	s.swim(function(t)
		local k = smooth(t / 1.6)
		return s.pose(at(mix(-16, -9, k), mix(-11, 8, k), 7), V(0.55, 1, -0.3):Lerp(V(1, 0.1, -0.2), k).Unit, at(-6, 8, -20)), 3
	end)
	frame(s, 2.3, { aim = at(-9, 7, 7), way = V(0.15, 0.08, -1), w = 25, h = 15 })
	if not s.beat(1.4) then
		return
	end
	s.grey(0, 1)
	s.sound("reveal", 0.7)
	if not s.beat(0.9) then
		return
	end
	paintSky(s, bands, 1.8)
	rhythm(s, "chime", { 0.2, 0.5, 0.8, 1.1, 1.4 }, 0.4, 0.8, 0.15)
	s.after(1.55, function()
		s.splash(at(16, 0.6, 9), 5)
		s.sound("splash", 0.6)
	end)
	frame(s, 2, { aim = at(0, 10.5, 9), way = V(0, 0, -1), w = 46, h = 28, fov = 58 })
	if not s.beat(1.9) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Mirror Kraken: the film starts upside down. When the picture has turned, something falls UP out of the
-- sky and its twin comes out of the sea; they meet at a mirror in the air, and only one of them is real.
---------------------------------------------------------------------------
local MIRROR_Y = 11.6

-- flat tiles that float between the two: the mirror, seen from its edge
local function mirror(s: Scene): any
	local art = {}
	for i = -2, 2 do
		for j = -1, 1 do
			if math.abs(i) + math.abs(j) < 3 then
				table.insert(art, { i * 4.1, 0, j * 3.6, 4, 0.35, 3.5, if (i + j) % 2 == 0 then rgb(226, 238, 248) else rgb(180, 198, 220) })
			end
		end
	end
	return s.voxels(art, { at = CFrame.new(s.at(0, MIRROR_Y, 0)), scale = 0.02, hidden = true })
end

-- where the one in the sea is when they are `gap` studs apart; its twin is the same, turned over
local function twins(s: Scene, gap: number, lens: Vector3, lean: number): (CFrame, CFrame)
	local low = s.pose(s.at(0, MIRROR_Y - gap / 2, 0), V(lean, 1, 0), lens)
	local high = s.pose(s.at(0, MIRROR_Y + gap / 2, 0), V(lean, 1, 0), lens) * A(0, 0, math.pi)
	return low, high
end

local function mirrorFilm(s: Scene)
	local at = s.at
	local calm: boolean = s.calm
	local plate = mirror(s)
	local shards = bits(s, 12, function(i)
		local w = 0.7 + (i * 0.37) % 0.9
		return V(w, w * 1.6, 0.2), if i % 2 == 0 then rgb(232, 242, 250) else rgb(172, 192, 218)
	end)
	standing(s)
	local twin = s.copies(1, { color = rgb(220, 232, 246), alpha = 0.12, parts = 26 })
	s.open(if calm then 0.6 else 0.4)
	s.lights(1.1, 1)
	s.sound("hover", 0.5, 0.5)
	s.beats("chime", 3, 0.5, 0.5, 1.2, -0.2)
	-- everything is the wrong way up
	local lens = at(0, 11, -28)
	if calm then
		frame(s, 1.5, { aim = at(0, 9, 14), way = V(0.1, 0, -1), w = 26, h = 19 })
	else
		s.shot(1.55, function(_, k: number)
			local e = smooth((k - 0.25) / 0.7)
			local pos = at(mix(-2, 0, k), mix(4.2, 6, k), mix(9, -7, k))
			return CFrame.lookAt(pos, at(0, mix(5, 7.5, k), 24)) * A(0, 0, math.pi * (1 - e)), mix(58, 66, k)
		end)
		s.after(0.75, function()
			s.sound("whoosh", 0.8, 0.5)
		end)
	end
	if not s.beat(1.55) then
		return
	end
	-- (the copy has only the big blocks of the fish: these are its eyes)
	local stare = bits(s, 2, function()
		return V(1.5, 1.1, 0.5), rgb(74, 92, 130)
	end)
	local eyeAt: Vector3? = nil
	local function reflect(cf: CFrame?)
		twin.place(1, cf)
		for i = 1, 2 do
			local e = eyeAt
			stare.set(i, if cf and e then cf * CFrame.new(if i == 1 then e.X else -e.X, e.Y, e.Z) else nil)
		end
		stare.flush()
	end
	-- the upside-down one jumps first: down, out of the sky
	s.act("shock", 0.3)
	s.sound("splash", 1, 1.4)
	s.sound("whoosh", 0.9, 1.3)
	for _, x in { -5, 5 } do
		s.puff(at(x, 27, 0), 24, { kind = "bubble", color = rgb(236, 246, 252), size = 1.4, speed = 12, pull = 30, reach = 5 })
	end
	s.swim(function(t)
		local _, high = twins(s, mix(34, 15.5, ease("out", t / 0.8)) + math.sin(t * 1.8) * 0.3, lens, 0)
		return high, 4
	end)
	frame(s, 1.05, { aim = at(0, 17, 0), way = V(0.25, -0.3, -1), wayTo = V(0.1, -0.2, -1), w = 20, h = 14, fov = 54, ease = "out" })
	if not s.beat(1.05) then
		return
	end
	eyeAt = s.cf:PointToObjectSpace(s.parts().eye)
	-- and the sea answers. The same face, the same moves
	local o = { gap = 24, lean = 0 }
	local clock = s.t
	s.over(if calm then 1.8 else 1.2, function(k)
		o.gap = mix(26, 10.6, smooth(k))
	end)
	s.swim(function()
		local t = s.t - clock
		local low, high = twins(s, o.gap, lens, math.sin(t * 2.6) * 0.45)
		reflect(high)
		return low, 4
	end)
	s.splash(at(0, 0.6, 0), 6)
	s.sound("splash", 1, 0.8)
	s.sound("reveal", 0.5, 0.7)
	s.after(0.35, function()
		plate.show(true)
		plate.grow(0.6, 1, "out")
	end)
	frame(s, 1.7, { aim = at(0, MIRROR_Y, 0), way = V(0, 0, -1), w = 24, h = 24, wTo = 21, hTo = 21.5, fov = 56 })
	if not s.beat(if calm then 2.1 else 1.65) then
		return
	end
	-- nose to nose. The mirror does not like it
	s.duck(0, 1)
	frame(s, 1, { aim = at(0, MIRROR_Y, 0), way = V(0.2, 0.06, -1), wayTo = V(0, 0.03, -1), w = 16, h = 14, wTo = 14, hTo = 12, fov = 40 })
	for i = 1, 3 do
		s.after(0.12 + (i - 1) * 0.3, function()
			s.sound("crack" .. i, 1, 1.1 - i * 0.08)
			s.shake(0.4 * i, 0.15)
			plate.spread(i * 0.35)
			s.twinkle(at((i - 2) * 3.5, MIRROR_Y, -5), 3)
		end)
	end
	if not s.beat(1) then
		return
	end
	-- one is left
	plate.burst(0.8, 14)
	twin.fade(1, 0.25)
	reflect(nil)
	local a0 = s.t
	s.tick(function(_, t: number)
		local mid: Vector3 = if s.cf then s.cf.Position else at(0, 9, 0)
		for i = 1, shards.n do
			local a = (t - a0) * 1.3 + i * 2.39996
			local r = mix(3, 7.6, ease("out", (t - a0) / 0.5)) + (i % 3)
			shards.set(i, CFrame.new(mid + V(math.cos(a) * r, ((i * 1.7) % 8) - 3.6, math.sin(a) * r * 0.7 + 4)) * A(t + i, t * 1.4 + i, 0))
		end
		shards.flush()
	end)
	s.flash(rgb(232, 242, 255), 0.75, 0.4)
	s.sound("impact", 1.1, 1.3)
	s.sound("crack3", 1.2, 1.4)
	s.sound("fanfare", 0.7)
	s.shake(2.2, 0.5)
	s.wave({ color = rgb(210, 226, 245), at = at(0, MIRROR_Y, 0), from = 3, to = 46, height = 0.4 })
	s.lights(1.35, 1.4, 1, 0.1)
	local from: Vector3 = s.cf.Position
	s.swim(function(t)
		return s.pose(from:Lerp(at(0, 9, -1), smooth(t / 0.6)) + V(0, math.sin(t * 1.8) * 0.25, 0), V(math.sin(t * 1.5) * 0.25, 1, 0), lens), 4
	end)
	frame(s, 1.4, { aim = at(0, 9, -1), way = V(-0.35, 0.05, -1), wayTo = V(0.2, 0.02, -1), w = 17, h = 13, wTo = 15, hTo = 12, fov = 46, ease = "out" })
	if not s.beat(if calm then 1.6 else 1.35) then
		return
	end
	-- down it goes; and up it goes?
	twin.fade(0.12, 0.05)
	clock = s.t
	local long = if calm then 1.1 else 0.75
	s.swim(function(t)
		local low, high = twins(s, mix(10.6, 46, ease("in", t / long)), lens, 0)
		reflect(high)
		return low, 7
	end)
	s.after(long * 0.62, function()
		s.splash(at(0, 0.6, 0), if calm then 5 else 7)
		s.sound("splash", 1, 0.9)
	end)
	s.sound("whoosh", 0.8, 0.8)
	frame(s, long, { aim = at(0, MIRROR_Y, 0), way = V(0, 0, -1), w = 28, h = 27, fov = 58 })
	if not s.beat(long) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Fever Dream Dragon: nothing has the right size. A dragon like a bee buzzes round your head; pop, it is
-- as big as the town; pop, it is a crumb; pop. And there is a duck.
---------------------------------------------------------------------------
local DUCK = { "...yyyy....", "..yykyyy...", "oooyyyyy...", "..yyyyy...y", "...yyyyyyyy", "..yyyysssyy", "..yyyyyyyy.", "...yyyyyy.." }

local function duckRig(s: Scene): any
	return s.voxels(DUCK, { depth = 5, foot = true, scale = 0.2, hidden = true, key = { y = rgb(255, 214, 72), o = rgb(255, 142, 50), s = rgb(236, 180, 48) } })
end

-- the size jumps, with a wobble
local function pop(s: Scene, length: number, seconds: number)
	local from: number = s.length
	s.over(seconds, function(k)
		s.resize(math.max(0.6, mix(from, length, ease("back", k))))
	end)
end

-- the light changes its mind all the time
local function fever(s: Scene, much: number)
	local COLORS = { rgb(190, 130, 255), rgb(110, 240, 220), rgb(255, 130, 180), rgb(255, 220, 130) }
	for i = 0, 11 do
		s.after(i * 0.62, function()
			if not s.home then
				s.tint(COLORS[i % #COLORS + 1], much, 0.6)
			end
		end)
	end
end

-- like a bee, round your head
local function buzz(s: Scene, turns: number)
	local head: Vector3 = s.head()
	local lens = head + V(0, 1, -9)
	s.swim(function(t)
		local a = t * turns
		local r = 2.9 + math.sin(t * 5) * 0.5
		local pos = head + V(math.sin(a) * r, 0.7 + math.sin(t * 7) * 0.7, -math.cos(a) * r * 0.75 - 0.8)
		return s.pose(pos, V(math.cos(a), math.cos(t * 7) * 0.35, math.sin(a) * 0.75).Unit, lens), 14
	end)
end

local function feverFilm(s: Scene)
	local at = s.at
	local duck = duckRig(s)
	standing(s)
	local head: Vector3 = s.head()
	s.open(0.4)
	fever(s, 0.34)
	duck.show(true)
	local o = { x = 5, z = 11, k = 0.2 }
	s.tick(function(_, t: number)
		duck.place(CFrame.new(at(o.x, 0.4, o.z)) * A(math.sin(t * 2) * 0.08, math.sin(t * 0.9) * 0.3, math.sin(t * 2.6) * 0.1))
	end)
	s.sound("spinStart", 0.7, 0.6)
	s.sound("hover", 0.7, 0.35)
	s.beats("tick", 4, 0.35, 0.6, 1.5, -0.25)
	-- the room goes away from you
	s.shot(1.4, function(t: number, k: number)
		local fov = mix(20, 92, smooth(k))
		local d = far(8, 9.5, fov)
		return CFrame.lookAt(s.dry(head + V(0.12, 0.02, -1).Unit * d + V(0, 0.4, 0)), head - V(0, 0.8, 0)) * A(0, 0, math.sin(t * 3) * 0.16), fov
	end)
	if not s.beat(1.4) then
		return
	end
	-- bzzz
	s.resize(2.6)
	buzz(s, 6.5)
	rhythm(s, "hover", { 0, 0.2, 0.4, 0.6, 0.8, 1, 1.2 }, 0.7, 2.1, 0.03)
	s.act("shock", 0.4)
	s.tick(function()
		if s.length < 4 and s.cf and not s.home then
			s.face(s.cf.Position)
		end
	end)
	frame(s, 1.5, { aim = head + V(0, 0.3, 0), way = V(0.4, 0.08, -1), wayTo = V(-0.3, 0.04, -1), w = 9.5, h = 7.5, wTo = 8, hTo = 6.5, fov = 46, roll = function(_, t)
		return math.sin(t * 2.7) * 0.14
	end })
	if not s.beat(1.35) then
		return
	end
	-- it stops, right at your nose, and thinks
	local near = s.pose(head + V(-1.9, 0.1, -2.6), V(0.75, 0.05, 0.6).Unit, head + V(0, 0, -9))
	s.float(near, 2, 0.08)
	s.duck(0, 0.8)
	s.sound("chime", 0.9, 2)
	if not s.beat(0.55) then
		return
	end
	-- POP. The town has a dragon on it
	s.stand()
	s.sound("impact", 1.1, 0.8)
	s.sound("bubble", 1.4, 0.4)
	s.sound("roar", 1, 0.6)
	s.shake(2.6, 0.7)
	s.flash(rgb(255, 150, 210), 0.6, 0.3)
	s.resize(8)
	pop(s, 46, 0.35)
	s.swim(function(t)
		return s.pose(at(mix(-2, 4, smooth(t / 1.4)), 22 + math.sin(t * 1.6) * 0.8, 46), V(1, 0.04, -0.12).Unit, at(0, 8, -30)), 3
	end)
	o.x, o.z = -14.5, 35
	duck.grow(0.4, 1.7, "back")
	frame(s, 1.5, { aim = at(0, 13, 32), way = V(0.1, -0.08, -1), wayTo = V(-0.08, -0.12, -1), w = 53, h = 31, wTo = 50, hTo = 28, fov = 66, fovTo = 58, roll = function(_, t)
		return math.sin(t * 2.4 + 1) * 0.1
	end })
	if not s.beat(1.45) then
		return
	end
	-- pop. A crumb with a squeak; the duck stays
	s.sound("bubble", 1.2, 2)
	s.sound("click", 1, 2)
	pop(s, 1.1, 0.12)
	o.x, o.z = 3.5, 17.5
	duck.scale(0.28)
	s.float(s.pose(head + V(1.2, -0.4, -4), LEFT, head + V(0, 0, -12)), 12, 0.15)
	frame(s, 0.6, { aim = head + V(0.9, -0.5, -3.6), way = V(0.1, 0.1, -1), w = 4.4, h = 3.6, wTo = 3.4, hTo = 2.8, fov = 40, roll = -0.12, rollTo = 0.1 })
	if not s.beat(0.6) then
		return
	end
	-- the right one, at last, but it can't fly straight
	s.sound("reveal", 1, 1.1)
	s.sound("bubble", 1, 0.8)
	s.flash(rgb(150, 255, 230), 0.5, 0.3)
	s.resize(6)
	pop(s, 19, 0.3)
	s.lights(1.35, 1.4, 1, 0.1)
	s.ribbon(true, rgb(80, 240, 210), rgb(255, 80, 150))
	s.puff(at(0, 10, -1), 50, { color = rgb(255, 120, 190), color2 = rgb(90, 235, 215), size = 1, speed = 24, reach = 7 })
	s.swim(function(t)
		local roll = TAU * smooth((t - 0.55) / 0.55) -- a barrel roll, just because
		return s.pose(at(-5 + t * 5.5, 10 + math.sin(t * 5) * 1.3, -1), V(1, math.cos(t * 5) * 0.4, -0.12).Unit, at(0, 10, -30)) * A(0, 0, roll), 8
	end)
	frame(s, 1.6, { aim = function()
		return at(0, 10, 0):Lerp(s.cf.Position, 0.7)
	end, way = V(0.15, 0.1, -1), w = 23, h = 15, wTo = 21, hTo = 13, fov = 48, roll = function(_, t)
		return math.sin(t * 3.2) * 0.13
	end })
	if not s.beat(1.6) then
		return
	end
	-- down the drain, smaller and smaller
	s.sound("spinStart", 0.9, 1.5)
	s.over(0.8, function(k)
		s.resize(mix(19, 2, k))
	end)
	s.swim(function(t)
		local k = math.min(t / 0.8, 1)
		local a, r = 1.7 + k * 9, mix(9, 0.3, k)
		return s.pose(at(math.sin(a) * r, mix(9, -2, k * k), math.cos(a) * r), V(math.cos(a), -0.5 * k, -math.sin(a)).Unit, at(0, 9, -30)), 10
	end)
	s.after(0.72, function()
		s.ribbon(false)
		s.splash(at(0, 0.6, 0), 2.5)
		s.sound("bubble", 1.3, 1.7)
		s.wave({ from = 1, to = 24, seconds = 0.7 })
	end)
	frame(s, 0.9, { aim = at(0, 5, 0), way = V(0.1, 0.75, -1), w = 24, h = 17, wTo = 16, hTo = 11, fov = 52, roll = 0.05, rollTo = 0.7 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function feverCalm(s: Scene)
	local at = s.at
	local duck = duckRig(s)
	standing(s)
	local head: Vector3 = s.head()
	s.open(0.6)
	fever(s, 0.2)
	duck.show(true)
	local o = { x = 5, z = 14 }
	s.tick(function(_, t: number)
		duck.place(CFrame.new(at(o.x, 0.4, o.z)) * A(0, math.sin(t * 0.7) * 0.3, math.sin(t * 1.5) * 0.06))
	end)
	s.resize(2.6)
	buzz(s, 3)
	s.sound("hover", 0.5, 1.8)
	s.act("shock", 0.6)
	frame(s, 2, { aim = head + V(0, 0, 0), way = V(0.2, 0.06, -1), w = 11, h = 9, wTo = 10, hTo = 8, fov = 46 })
	if not s.beat(1.9) then
		return
	end
	s.sound("bubble", 0.8, 0.5)
	s.resize(30)
	pop(s, 46, 1)
	s.swim(function(t)
		return s.pose(at(-4 + t * 2, 21 + math.sin(t * 1.4) * 0.5, 46), V(1, 0.03, -0.1).Unit, at(0, 8, -30)), 2
	end)
	o.x, o.z = -17, 35
	duck.scale(0.8)
	duck.grow(1, 1.9, "smooth")
	frame(s, 1.9, { aim = at(0, 13, 32), way = V(0, -0.1, -1), w = 54, h = 31, fov = 60 })
	if not s.beat(1.9) then
		return
	end
	s.sound("reveal", 0.6)
	s.resize(19)
	duck.scale(0.28)
	o.x, o.z = 8, 12
	s.float(s.pose(at(0, 10, -1), LEFT, at(0, 10, -30)), 3)
	frame(s, 1.8, { aim = at(0, 10, -1), way = V(0.1, 0.06, -1), w = 23, h = 14, wTo = 21, hTo = 13 })
	if not s.beat(1.8) then
		return
	end
	s.over(1.1, function(k)
		s.resize(mix(19, 3, k))
	end)
	slipAway(s, { at(0, 10, -1), at(7, 9, 1), at(5, 4, 4), at(0, -4, 1) }, 1.1, 3, "smooth")
	frame(s, 1.2, { aim = at(2, 6, 0), way = V(0, 0.15, -1), w = 26, h = 16 })
	if not s.beat(1.2) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Skeleton Leviathan: ribs as high as houses grow out of the sea, one pair after the other. You glide
-- in through them like through a gate, and see that somebody is coming in behind you.
---------------------------------------------------------------------------
local RIB_Z = { -31, -16.5, -9.5, -2.5, 4.5, 11.5 }
local GHOST = rgb(90, 240, 160)

local function ribCage(s: Scene): any
	local list = if s.low then { -31, -15, -3, 9 } else RIB_Z
	local cage: any = { ribs = {}, spine = nil, tall = 1 }
	for i, z in list do
		for _, side in { -1, 1 } do
			local grow = 1 + 0.06 * (i % 2)
			local way = { s.at(side * 6.5, -2, z), s.at(side * 9.6 * grow, 5.5, z + 0.6), s.at(side * 8.6 * grow, 11.5, z), s.at(side * 1.2, 15.4, z - 0.6) }
			local rib = s.chain({ count = 8, width = 1.7, tip = 0.62, grow = 0, colors = { rgb(236, 226, 202), rgb(204, 190, 160), rgb(222, 210, 182) }, curve = function(k)
				return (along(way, k))
			end })
			table.insert(cage.ribs, { rib = rib, pair = i, z = z })
		end
	end
	local back = {}
	for i, z in list do
		table.insert(back, { 0, 15.6, z, 2.8, 1.9, 2.6, rgb(226, 214, 186) })
		if i > 1 then
			table.insert(back, { 0, 17.1, z, 0.9, 1.6, 1.6, rgb(196, 182, 152) })
			table.insert(back, { 0, 15.6, (z + list[i - 1]) / 2, 1.3, 1.1, math.abs(z - list[i - 1]) - 2.4, rgb(158, 146, 122) })
		end
	end
	cage.spine = s.voxels(back, { hidden = true, at = s.C * CFrame.new(0, -19, 0) })
	cage.pairs = #list
	return cage
end

local function raise(s: Scene, cage: any, gap: number, grow: number)
	for _, r in cage.ribs do
		s.after((r.pair - 1) * gap, function()
			r.rib.reach(grow, 1, "out")
			if r.rib == cage.ribs[r.pair * 2].rib then
				s.sound("thud", 0.9, 0.55 + r.pair * 0.05)
				s.shake(0.7, 0.25)
				for _, side in { -1, 1 } do
					s.splash(s.at(side * 7.5, 0.7, r.z), 3.5)
				end
			end
		end)
	end
	s.after(cage.pairs * gap * 0.6, function()
		cage.spine.show(true)
		cage.spine.move(grow + cage.pairs * gap * 0.4, s.C, "out")
	end)
end

local function sinkCage(s: Scene, cage: any, seconds: number)
	for _, r in cage.ribs do
		r.rib.reach(seconds, 0, "in")
	end
	cage.spine.move(seconds, s.C * CFrame.new(0, -21, 0), "in")
end

local function gateFilm(s: Scene)
	local at = s.at
	local cage = ribCage(s)
	standing(s)
	s.open(0.5)
	s.weather("motes", { much = 1.6, color = GHOST, color2 = rgb(40, 130, 100), size = 1.4 })
	s.tint(rgb(150, 230, 200), 0.3, 0.1)
	s.sound("rumble", 0.9, 0.8)
	raise(s, cage, 0.17, 0.5)
	-- from the open sea: the gate grows out of the water
	s.cam(1.6, { from = at(15, 8, -58), to = at(5, 8.5, -52), look = at(0, 8.5, -14), fov = 52, ease = "out" })
	if not s.beat(1.4) then
		return
	end
	-- through it, the marks run ahead
	s.quiet("rumble")
	s.sound("whoosh", 0.9, 0.5)
	s.beats("heartbeat", 4, 0.48, 1, 0.75, 0.05)
	s.marks(1.9, { from = 31, both = true, quiet = true, colors = { s.colors.pale, tone(GHOST), tone(rgb(40, 160, 110)) } })
	s.shot(2.05, function(_, k: number)
		local e = smooth(k)
		local pos = at(mix(3, 0, e), mix(8.4, 5.6, e), mix(-51, 9.5, e))
		return CFrame.lookAt(pos, at(0, mix(8.2, 5.1, e), mix(-4, 25, e))) * A(0, 0, math.sin(k * 7) * 0.035), mix(64, 78, math.sin(k * math.pi)) - 12 * smooth((k - 0.8) / 0.2)
	end)
	if not s.beat(1.85) then
		return
	end
	-- you look past the camera
	s.duck(0, 1)
	s.sound("hover", 0.7, 0.3)
	s.after(0.25, function()
		s.act("shock", 0.25)
		s.sound("heartbeat", 1.5, 0.7)
		s.tint(GHOST, 0.34, 0.4)
	end)
	s.cam(0.8, { from = at(1.6, 4.8, 14.5), to = at(1, 4.6, 16.2), look = "you", fov = 44, fovTo = 38 })
	if not s.beat(0.8) then
		return
	end
	-- somebody comes home
	s.sound("roar", 0.9, 0.75)
	s.sound("starship", 0.7, 0.7)
	s.lights(1.4, 1.6, 1, 0.1)
	s.ribbon(true, GHOST, rgb(40, 150, 110))
	s.fly({ at(0, 8.2, -40), at(0, 7.8, -24), at(0, 7.6, -7), at(0.5, 10, 11) }, 1.5, { ease = "linear", speed = 9 })
	s.cam(1.5, { from = at(-6.5, 8.6, 31), to = at(-5, 8.2, 29.5), look = at(0, 7.4, -10), lookTo = at(0, 8.8, -2), fov = 58 })
	s.shake(0.4, 1.4)
	if not s.beat(1.42) then
		return
	end
	-- on top of its own old bones
	s.sound("impact", 0.9, 0.8)
	s.sound("reveal", 0.8, 0.8)
	s.flash(GHOST, 0.45, 0.3)
	s.tint(GHOST, 0.1, 0.3)
	s.fly({ at(-17, 15, -14), at(-9, 20.5, -9), at(-1, 21.5, -3), at(3, 21.5, 0) }, 1.5, { ease = "out", speed = 5, lens = at(20, 24, -28) })
	frame(s, 1.5, { aim = function(k)
		return at(-2, 17, -4):Lerp(s.cf.Position - V(0, 2, 0), 0.75)
	end, way = V(0.95, 0.32, -1), wayTo = V(0.65, 0.18, -1), w = 24, h = 17, wTo = 22.5, hTo = 15, fov = 50 })
	if not s.beat(1.45) then
		return
	end
	-- the gate closes behind it
	sinkCage(s, cage, 0.75)
	s.sound("rumble", 0.8, 1.1)
	s.ribbon(false)
	slipAway(s, { s.cf.Position, at(12, 21, -2), at(13, 9, 1), at(11, -12, 2) }, 0.9, 7, "in")
	s.cam(1, { from = at(-24, 11, -27), look = at(2, 13, 0), lookTo = at(3, 6, 0), fov = 68 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function gateCalm(s: Scene)
	local at = s.at
	local cage = ribCage(s)
	standing(s)
	s.open(0.6)
	s.weather("motes", { much = 1.2, color = GHOST, color2 = rgb(40, 130, 100), size = 1.4 })
	s.tint(rgb(150, 230, 200), 0.2, 0.5)
	raise(s, cage, 0.22, 0.9)
	s.sound("rumble", 0.5, 0.8)
	s.shot(3.8, function(_, k: number)
		local e = smooth((k - 0.3) / 0.7)
		return CFrame.lookAt(at(0, mix(9.5, 6.5, e), mix(-56, -8, e)), at(0, mix(8, 5.5, e), mix(-6, 25, e))), 60
	end)
	if not s.beat(1.6) then
		return
	end
	s.quiet("rumble")
	s.beats("heartbeat", 3, 0.7, 0.7, 0.75)
	if not s.beat(2.3) then
		return
	end
	s.sound("reveal", 0.6, 0.8)
	s.lights(1.3, 1.3, 1, 0.5)
	s.fly({ at(-18, 15, -14), at(-9, 20.5, -9), at(-1, 21.5, -3), at(2, 21.5, -1) }, 2.2, { ease = "out", speed = 4, lens = at(20, 24, -28) })
	frame(s, 2.3, { aim = at(1, 19, -2), way = V(0.85, 0.28, -1), wayTo = V(0.7, 0.2, -1), w = 28, h = 18, wTo = 24, hTo = 16 })
	if not s.beat(2.3) then
		return
	end
	sinkCage(s, cage, 1.2)
	slipAway(s, { at(2, 21, -4), at(11, 21, -2), at(13, 9, 1), at(11, -12, 2) }, 1.3, 5, "in")
	frame(s, 1.4, { aim = at(4, 11, 0), way = V(-0.8, 0.12, -1), w = 40, h = 29 })
	if not s.beat(1.35) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Thunder Drake: black. BOOM: a picture, it is far away. BOOM: closer. BOOM: it is next to your ear.
-- Then two drums roll it out of the sea inside a bolt.
---------------------------------------------------------------------------
local BOLT = rgb(255, 232, 120)

local function drums(s: Scene): any
	local wood = { a = rgb(150, 74, 44), b = rgb(112, 52, 34), g = rgb(236, 190, 84), p = rgb(244, 232, 204), q = rgb(222, 204, 168) }
	local o: any = { rigs = {} }
	for i, side in { 1, -1 } do
		local feet = CFrame.new(s.at(side * 9, s.top, 22.6)) * A(0, side * 0.2, 0)
		o.rigs[i] = s.voxels({ { 0, 3.6, 0.6, 4.2, 5.6, 3, "a" }, { 0, 3.6, 0.6, 5.8, 4, 3, "b" }, { 0, 3.6, -0.6, 3.6, 5, 0.9, "p" }, { 0, 3.6, -0.6, 5.2, 3.4, 0.9, "p" }, { 0, 3.6, -1.1, 2, 2, 0.2, "h" }, { 0, 6.4, -0.7, 3.4, 0.5, 1, "g" }, { 0, 0.8, -0.7, 3.4, 0.5, 1, "g" }, { 2.9, 3.6, -0.7, 0.5, 3.4, 1, "g" }, { -2.9, 3.6, -0.7, 0.5, 3.4, 1, "g" }, { 0, 0.3, 0.6, 6.4, 0.7, 3.4, "b" } }, { key = wood, at = feet, hidden = true })
	end
	-- a drum that is hit jumps
	function o.hit(i: number, hard: number)
		local rig = o.rigs[i]
		s.over(0.2, function(k)
			rig.scale(1 + 0.16 * hard * math.sin(k * math.pi))
		end)
		s.puff(rig.cf.Position + V(0, 3.6, -1.6), 8, { color = BOLT, size = 0.5, speed = 12, life = 0.4 })
	end
	return o
end

local function thunderFilm(s: Scene)
	local at = s.at
	local o = drums(s)
	s.warm(44)
	standing(s)
	s.open(0)
	s.black(1, 0)
	s.weather("rain", { much = 1.2 })
	for _, rig in o.rigs do
		rig.show(true)
	end
	s.sound("rumble", 0.5, 0.7)
	if not s.beat(0.45) then
		return
	end
	s.quiet("rumble")
	-- three beats, three pictures
	local head: Vector3 = s.head()
	local lens = at(0, 8, -30)
	local pictures = {
		{ s.pose(at(-13, 25, 74), LEFT, lens), { aim = at(0, 11, 26), way = V(0.12, -0.12, -1), w = 38, h = 23, fov = 50 }, at(16, 46, 60), at(9, 8, 60) },
		{ s.pose(at(3, 15.5, 38), V(-1, -0.12, -0.35).Unit, lens), { aim = at(0, 9.5, 25), way = V(-0.12, -0.1, -1), w = 27, h = 18, fov = 50 }, at(-14, 44, 46), at(-12, 6, 40) },
		{ s.pose(head + V(-1.6, 6, 7.4), V(0.1, -0.42, -1).Unit, lens), { aim = head + V(-0.4, 1.5, 0), way = V(0.25, 0.02, -1), w = 13, h = 9.5, fov = 44 }, at(9, 40, 44), at(12, 5, 40) },
	}
	for i, p in pictures do
		s.place(p[1], 0, 0)
		s.swim(nil)
		local shot = p[2]
		shot.wTo, shot.hTo = shot.w * 0.93, shot.h * 0.93
		frame(s, 0.7, shot)
		s.black(0, 0)
		s.lights(0.75 + i * 0.25, 1.6, 1, 0)
		s.bolt(p[3], p[4], { color = BOLT, width = 1.1, seconds = 0.35 })
		o.hit(1, 1)
		o.hit(2, 1)
		s.sound("boom", 1.1, 0.95 - i * 0.05)
		s.sound("thud", 1.3, 0.55)
		if i == 3 then
			s.sound("roar", 0.5, 1.2)
			s.act("shock", 0)
		end
		s.shake(0.8 + i * 0.4, 0.3)
		s.after(0.4, function()
			s.black(1, 0.14)
		end)
		if not s.beat(0.72) then
			return
		end
	end
	-- nothing. Only rain
	s.hideFish()
	s.beats("heartbeat", 2, 0.33, 1.3, 1)
	if not s.beat(0.6) then
		return
	end
	-- the roll
	s.black(0, 0.1)
	s.stand()
	local taps = { 0, 0.22, 0.42, 0.59, 0.73, 0.84, 0.92, 0.99, 1.05 }
	for i, t in taps do
		s.after(t, function()
			o.hit(i % 2 + 1, 0.5 + i * 0.06)
			s.sound("thud", 0.7 + i * 0.05, 0.6 + i * 0.05)
			if i % 3 == 1 then
				local a = i * 1.9
				local foot = s.round(a, s.R, s.top)
				s.bolt(foot + V(6 - i, 38, 6), foot, { color = BOLT, width = 0.6 })
				s.puff(foot, 16, { color = BOLT, size = 0.6, speed = 16 })
				s.mark(math.floor(a / TAU * 60) + 1, s.colors.hot)
			end
		end)
	end
	s.boil(3)
	s.sound("riser", 1, 1.25)
	frame(s, 1.15, { aim = at(1, 5.5, 20), way = V(-0.5, 0.1, -1), wayTo = V(-0.1, 0.12, -1), w = 24, h = 12, wTo = 34, hTo = 17, fov = 52, ease = "in" })
	if not s.beat(1.12) then
		return
	end
	-- the ninth beat brings it out
	s.boil(0)
	s.flash(rgb(230, 236, 255), 0.7, 0.35)
	s.bolt(at(5, 58, 8), at(0, 0.8, 0), { color = BOLT, width = 1.9, seconds = 0.5, jag = 3 })
	s.sound("thunder", 1.2)
	s.sound("impact", 1.2, 0.9)
	s.sound("roar", 0.9)
	s.shake(3, 0.8)
	s.kick(14, 0.6)
	s.splash(at(0, 0.6, 0), 9)
	s.wave({ color = s.colors.hot, from = 4, to = 80 })
	s.marks(0.5, { both = true, quiet = true })
	s.ribbon(true, BOLT, rgb(100, 170, 250))
	s.lights(1.35, 1.7, 1, 0)
	s.fly({ at(4, -13, 1), at(2, 3, 0), at(-3, 14, -2), at(-9, 15.5, -4) }, 0.95, { ease = "out", speed = 9 })
	frame(s, 0.75, { aim = function(k)
		return at(0, 7, 0):Lerp(s.cf.Position, 0.5 * k)
	end, way = V(0.1, -0.12, -1), w = 30, h = 24, fov = 62 })
	if not s.beat(0.75) then
		return
	end
	-- it crackles
	local here: CFrame = s.pose(at(-3, 14, -3), RIGHT, lens)
	s.swim(function(t)
		return here + V(-t * 1.5, math.sin(t * 2) * 0.35, 0), 5
	end)
	for i = 0, 3 do
		s.after(0.08 + i * 0.32, function()
			local body: CFrame = s.cf
			local side = if i % 2 == 0 then 1 else -1
			s.bolt((body * CFrame.new(0, 1.5 * side, 7 - i * 4)).Position, (body * CFrame.new(-2, 5.5 * side, 3 - i * 5)).Position, { color = BOLT, width = 0.35, forks = 0 })
			s.sound("tick", 0.8, 1.8)
		end)
	end
	frame(s, 1.35, { aim = onFish(s), way = V(-0.3, -0.12, -1), wayTo = V(0.12, -0.02, -1), w = 23, h = 13.5, wTo = 21, hTo = 12, fov = 46, ease = "out" })
	if not s.beat(1.35) then
		return
	end
	-- back into the clouds, faster than you can look
	local pos: Vector3 = s.cf.Position
	s.fly({ pos, pos + V(-8, 3, 4), at(-10, 38, 22), at(0, 84, 50) }, 0.55, { ease = "in", speed = 12 })
	s.shot(0.75, function(_, k: number)
		return CFrame.lookAt(at(6, 7.6, -28), at(-7, 14, 0):Lerp(at(-5, 24, 14), smooth(k * 1.4))), 72
	end)
	s.after(0.5, function()
		s.hideFish()
		s.ribbon(false)
		s.bolt(at(-2, 62, 34), at(-9, 1, 30), { color = BOLT, width = 1.2, seconds = 0.35 })
		s.sound("boom", 1, 0.7)
		o.hit(1, 1)
		o.hit(2, 1)
	end)
	if not s.beat(0.8) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function thunderCalm(s: Scene)
	local at = s.at
	local o = drums(s)
	s.warm(20)
	standing(s)
	s.open(0.6)
	s.weather("rain", { much = 0.8 })
	for _, rig in o.rigs do
		rig.show(true)
	end
	-- it comes nearer with every beat, in one slow line
	s.fly({ at(-26, 26, 66), at(-4, 22, 58), at(17, 19, 42), at(24, 16, 26), at(17, 13.5, 6) }, 3.4, { ease = "linear", speed = 5 })
	for i = 0, 3 do
		s.after(0.4 + i * 0.75, function()
			o.hit(1, 0.6)
			o.hit(2, 0.6)
			s.sound("thud", 0.7, 0.55 + i * 0.04)
		end)
	end
	frame(s, 3.3, { aim = at(0, 12, 26), way = V(0, -0.08, -1), w = 42, h = 26 })
	if not s.beat(3.1) then
		return
	end
	s.sound("reveal", 0.7, 0.8)
	s.sound("thunder", 0.4)
	s.lights(1.3, 1.4, 1, 0.5)
	s.fly({ at(12, 13, 3), at(5, 13.5, -2), at(0, 13.5, -3), at(-3, 13.5, -3) }, 2.2, { ease = "out", speed = 4 })
	s.after(0.6, function()
		s.bolt(at(9, 40, 30), at(12, 3, 34), { color = BOLT, width = 0.6 })
	end)
	frame(s, 2.2, { aim = at(1, 13, -2), way = V(0, -0.05, -1), w = 28, h = 17, wTo = 25, hTo = 15 })
	if not s.beat(2.2) then
		return
	end
	slipAway(s, { at(-3, 13.5, -3), at(-11, 13, 0), at(-14, 5, 3), at(-13, -11, 4) }, 1.2, 5, "in")
	frame(s, 1.3, { aim = at(-5, 9, 0), way = V(0, 0, -1), w = 32, h = 20 })
	if not s.beat(1.3) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Atlantean Sea Dragon: from high up, slow and grand. White columns come out of the golden sea, a golden
-- trident between them, and the dragon of the temple bows its head to you.
---------------------------------------------------------------------------
local MARBLE = { a = rgb(240, 233, 216), b = rgb(212, 202, 182), c = rgb(132, 176, 170), g = rgb(246, 196, 84), h = rgb(255, 222, 128), n = rgb(206, 146, 52) }
local COLUMN: { any } = { { 0, 0.6, 0, 3.6, 1.4, 3.6, "b" }, { 0, 6.4, 0, 2.5, 10.4, 2.5, "a" }, { 0, 3.4, -1.3, 1.2, 2.6, 0.4, "c" }, { 0, 11.8, 0, 3, 0.7, 3, "g" }, { 0, 12.8, 0, 4, 1.4, 4, "a" } }
local ROOF: { any } = { { 0, 14.2, 0, 25.5, 1.5, 4.2, "b" }, { 0, 15.4, 0, 21, 1.1, 3.8, "a" }, { 0, 16.5, 0, 15, 1.1, 3.4, "b" }, { 0, 17.6, 0, 8, 1.1, 3, "a" }, { 0, 15.9, -2, 2.6, 2.6, 0.5, "g" }, { 0, 15.9, -2.2, 1.2, 1.2, 0.5, "c" } }
local TRIDENT = { "...h...", "h..h..h", "g..h..g", "g..g..g", "gg.g.gg", ".ggggg.", "...h...", "...g...", "...g...", "...n...", "...g...", "...g...", "...n...", "..ggg.." }
local TEMPLE_Z = { -14, -3.5, 7 }

local function temple(s: Scene): any
	local o: any = { list = {} }
	for i, z in TEMPLE_Z do
		for _, side in { 1, -1 } do
			local home = s.C * CFrame.new(side * 10, 0, z)
			table.insert(o.list, { rig = s.voxels(COLUMN, { key = MARBLE, hidden = true, at = home - V(0, 17, 0) }), home = home, row = #TEMPLE_Z - i, side = side })
		end
	end
	local home = s.C * CFrame.new(0, 0, 7)
	table.insert(o.list, { rig = s.voxels(ROOF, { key = MARBLE, hidden = true, at = home - V(0, 21, 0) }), home = home, row = 1.2, side = 0 })
	o.trident = s.voxels(TRIDENT, { cell = 0.8, key = MARBLE, foot = true, hidden = true, at = CFrame.new(s.at(0, -13, 0)) })
	return o
end

local function rise(s: Scene, o: any, gap: number, seconds: number)
	for _, c in o.list do
		s.after(c.row * gap, function()
			c.rig.show(true)
			c.rig.move(seconds, c.home, "out")
			if c.side ~= 0 then
				s.splash(c.home.Position + V(0, 0.7, 0), 5)
				s.sound("thud", 0.6, 0.6 + c.row * 0.07)
			end
		end)
	end
end

local function sinkTemple(s: Scene, o: any, seconds: number)
	for _, c in o.list do
		c.rig.move(seconds, c.home - V(0, 21, 0), "in")
	end
	o.trident.move(seconds * 0.7, o.trident.cf - V(0, 17, 0), "in")
end

local function atlantisFilm(s: Scene)
	local at = s.at
	local o = temple(s)
	standing(s)
	s.open(0.5)
	s.sound("rumble", 0.8, 0.9)
	s.sound("starship", 0.4, 0.6)
	s.shake(0.3, 1.6)
	rise(s, o, 0.22, 0.95)
	-- a gull's eye
	s.cam(1.8, { from = at(26, 33, -40), to = at(12, 13, -37), look = at(0, 3, 4), lookTo = at(0, 7.5, 3), fov = 54, ease = "smooth" })
	if not s.beat(1.6) then
		return
	end
	-- the trident, and the light on it
	s.quiet("rumble")
	o.trident.show(true)
	o.trident.move(1, CFrame.new(at(0, 1.6, 0)) * A(0, TAU, 0), "out")
	s.over(1.1, function(k)
		o.trident.place(CFrame.new(at(0, mix(-13, 1.6, ease("out", k)), 0)) * A(0, TAU * ease("out", k), 0))
	end)
	s.sound("fanfare", 0.9, 0.9)
	s.sound("splash", 0.9, 0.8)
	s.splash(at(0, 0.6, 0), 6)
	s.marks(1, { both = true, quiet = true, colors = { s.colors.pale, tone(MARBLE.g), tone(MARBLE.g) } })
	for i = -1, 1 do
		local ray = s.ray(at(i * 16, 46, 34), at(i * 2.5, 2, 0), { color = rgb(255, 226, 150), width = 3, width2 = 8, alpha = 1 })
		ray.fade(0.72, 0.8)
		s.after(5, function()
			ray.fade(1, 0.6)
		end)
	end
	frame(s, 1.3, { aim = at(0, 7, 2), way = V(-0.18, -0.06, -1), wayTo = V(0.05, -0.1, -1), w = 24, h = 17, wTo = 22, hTo = 16, fov = 52 })
	if not s.beat(1.25) then
		return
	end
	-- the keeper of the house, along its roof
	s.sound("roar", 0.7, 0.9)
	s.sound("reveal", 0.7, 0.9)
	s.lights(1.3, 1.4, 1, 0.2)
	s.fly({ at(29, 8, 26), at(17, 18, 17), at(7, 22, 9), at(-2, 21.5, 5), at(-6, 21, 4) }, 1.65, { ease = "out", speed = 5 })
	frame(s, 1.65, { aim = at(0, 12.5, 6), way = V(-0.1, -0.02, -1), wayTo = V(0.05, -0.08, -1), w = 34, h = 27, wTo = 30, hTo = 25, fov = 54 })
	if not s.beat(1.4) then
		return
	end
	-- quiet. It bows
	s.duck(0.03, 1.2)
	s.act("hold", 0.4)
	local low = s.at(0, 13.6, 15.4)
	s.swim(function(t)
		local k = smooth(t / 0.75)
		return s.pose(low + V(0, mix(5, 0, k), mix(-3, 0, k)), V(0, mix(-0.25, -0.88, k), mix(1, 0.5, k)).Unit, at(-30, 12, 16)), 2
	end)
	s.after(0.7, function()
		s.sound("chime", 0.9, 0.9)
		s.puff(s.head() + V(0, 2.6, -1), 24, { kind = "spark", color = MARBLE.h, size = 1.1, speed = 6, pull = -3, life = 1.1 })
	end)
	frame(s, 1.45, { aim = at(0, 12, 17), way = V(-1, 0.02, -0.35), wayTo = V(-1, -0.04, -0.15), w = 19, h = 21.5, wTo = 17, hTo = 20.5, fov = 46 })
	if not s.beat(1.4) then
		return
	end
	-- the whole dragon, between its columns
	s.sound("whoosh", 0.8, 0.7)
	s.ribbon(true, MARBLE.g, rgb(60, 180, 180))
	s.fly({ at(-24, 5, -15), at(-10, 9.5, -18.5), at(0, 10, -19), at(3, 9.8, -19) }, 1.25, { ease = "out", speed = 5 })
	frame(s, 1.25, { aim = function()
		return at(0, 9.5, -19):Lerp(s.cf.Position, 0.6)
	end, way = V(0.2, 0.12, -1), wayTo = V(-0.08, 0.05, -1), w = 22, h = 14, wTo = 21, hTo = 12.5, fov = 46 })
	if not s.beat(1.25) then
		return
	end
	-- and the sea takes it all back
	sinkTemple(s, o, 0.85)
	s.sound("rumble", 0.9, 1)
	s.dive(0.65)
	s.cam(0.9, { from = at(9, 9.5, -34), look = at(0, 12, 0), lookTo = at(0, 5, 0), fov = 66 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.25)
	s.beat(1.25)
end

local function atlantisCalm(s: Scene)
	local at = s.at
	local o = temple(s)
	standing(s)
	s.open(0.6)
	s.sound("rumble", 0.4, 0.9)
	rise(s, o, 0.3, 1.5)
	o.trident.show(true)
	s.after(1, function()
		s.over(1.4, function(k)
			o.trident.place(CFrame.new(at(0, mix(-13, 1.6, ease("smooth", k)), 0)))
		end)
		s.sound("fanfare", 0.5, 0.9)
	end)
	s.cam(2.8, { from = at(12, 20, -46), to = at(2, 13, -42), look = at(0, 6, 4), lookTo = at(0, 9, 4), fov = 52 })
	if not s.beat(2.7) then
		return
	end
	s.quiet("rumble")
	s.sound("reveal", 0.6, 0.8)
	s.fly({ at(29, 10, 24), at(16, 19, 16), at(5, 22, 8), at(-3, 21.5, 4) }, 2.1, { ease = "out", speed = 4 })
	frame(s, 2.2, { aim = at(0, 13, 6), way = V(0.02, -0.06, -1), w = 33, h = 27, fov = 54 })
	if not s.beat(2.1) then
		return
	end
	s.act("hold", 0.6)
	s.swim(function(t)
		local k = smooth(t / 1.1)
		return s.pose(at(0, mix(18, 13.6, k), mix(12.4, 15.4, k)), V(0, mix(-0.25, -0.88, k), mix(1, 0.5, k)).Unit, at(-30, 12, 16)), 2
	end)
	s.after(1, function()
		s.sound("chime", 0.7, 0.9)
	end)
	frame(s, 1.8, { aim = at(0, 12, 17), way = V(-1, 0, -0.25), w = 19, h = 21.5, wTo = 18, hTo = 21, fov = 46 })
	if not s.beat(1.8) then
		return
	end
	sinkTemple(s, o, 1.3)
	slipAway(s, { at(-4, 11, -7), at(5, 12, -7), at(12, 6, -5), at(13, -10, -3) }, 1.3, 5, "in")
	frame(s, 1.4, { aim = at(2, 9, 0), way = V(0, 0.08, -1), w = 34, h = 22 })
	if not s.beat(1.35) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Galaxy Serpent: seen from above, the black water is space, and a galaxy starts to turn in it. The
-- wheel lifts out of the sea, stands up behind the ring, and one of its arms swims away.
---------------------------------------------------------------------------
-- the sign: four spiral arms of stars round a bright middle
local function galaxySign(g: any, c: any)
	local function arm(turn: number, r0: number, r1: number): (number) -> (number, number)
		return function(k)
			local r = mix(r0, r1, k ^ 0.85)
			local a = turn + math.log(r / r0) * 1.75
			return math.sin(a) * r, math.cos(a) * r
		end
	end
	local arms = { group = "arms", layer = 1 }
	g.span(0, 0.12)
	g.disc(0, 0, 2.5, c.hot, { group = "core", layer = 2 })
	g.disc(0, 0, 1.5, CatchKit.PEARL, { group = "core", layer = 3 })
	g.span(0.1, 0.8)
	for i = 0, 1 do
		g.curve(arm(i * math.pi, 2.6, 17.4), 13, function(k)
			return mix(1.9, 0.5, k)
		end, c.main, arms)
		g.curve(arm(i * math.pi + 0.34, 3, 16), 11, function(k)
			return mix(0.8, 0.28, k)
		end, c.pale, { group = "arms", layer = 2 })
	end
	g.span(0.35, 0.95)
	for i = 0, 1 do
		g.curve(arm(i * math.pi + math.pi / 2, 4, 15), 8, function(k)
			return mix(1, 0.3, k)
		end, c.cool, arms)
	end
	for i = 1, if g.low then 10 else 18 do -- far stars
		local a, r = i * 2.39996, 5 + (i * 5.3) % 12.5
		g.disc(math.sin(a) * r, math.cos(a) * r, 0.2 + (i % 3) * 0.12, if i % 3 == 0 then c.hot else CatchKit.PEARL, { group = "arms", layer = 3 })
	end
	return {
		arms = function(t: number)
			return CatchKit.turned(-0.5 * t - 1.1 * math.max(t - 0.7, 0))
		end,
		core = function(t: number)
			return CatchKit.turned(t * 0.8)
		end,
	}
end

local WHEEL = V(0, 21, 13) -- its middle when it stands

-- the wheel comes up out of the water and stands up; how = ease
local function standUp(s: Scene, seconds: number, how: string)
	local from: CFrame, to: CFrame = s.plane, s.upright(s.at(WHEEL.X, WHEEL.Y, WHEEL.Z))
	s.over(seconds, function(k)
		local e = ease(how, k)
		-- (up first, so its rim does not cut through the ring)
		s.plane = CFrame.new(from.Position:Lerp(to.Position, ease("out", k))) * A(-math.pi / 2 * e, 0, 0) * from.Rotation
	end)
end

local function galaxyFilm(s: Scene)
	local at = s.at
	standing(s)
	s.open(0.6)
	s.sound("starship", 0.8, 0.5)
	s.sound("hover", 0.6, 0.3)
	-- one star. Then all of them
	s.draw(2)
	s.marks(1.9, { both = true, quiet = true })
	s.beats("chime", 6, 0.33, 0.4, 0.7, 0.14)
	s.twinkle(at(0, 2, 0), 8)
	s.fromAbove(2.3, 0.9)
	if not s.beat(2.2) then
		return
	end
	-- the sea is not deep enough for it
	s.sound("rumble", 0.8, 0.6)
	s.sound("whoosh", 1, 0.4)
	s.act("shock", 0.4)
	standUp(s, 1.2, "smooth")
	s.after(0.15, function()
		s.splash(at(9, 0.6, 5), 5)
		s.splash(at(-9, 0.6, 5), 5)
	end)
	local high: CFrame = workspace.CurrentCamera.CFrame
	s.shot(1.35, function(_, k: number)
		local e = smooth(k)
		local aim = at(0, mix(0, 19, e), mix(0, 13, e))
		local d = far(41, 41, 62)
		local low = CFrame.lookAt(clear(s, aim + V(0.05, -0.22, -1).Unit * d), aim)
		return high:Lerp(low, e), mix(45, 62, e)
	end)
	if not s.beat(1.35) then
		return
	end
	-- hush; the middle winks
	s.quiet("rumble")
	s.duck(0, 0.8)
	s.slow(0.15, 0.1)
	s.sound("heartbeat", 1.4, 0.7)
	s.twinkle(at(WHEEL.X, WHEEL.Y, WHEEL.Z - 2), 10)
	if not s.beat(0.55) then
		return
	end
	-- one arm lets go
	s.slow(1, 0.05)
	s.flash(rgb(170, 210, 255), 0.65, 0.35)
	s.sound("impact", 1, 0.8)
	s.sound("roar", 0.9, 1.05)
	s.shake(2.2, 0.6)
	s.lights(1.35, 1.6, 1, 0.1)
	s.ribbon(true, rgb(130, 210, 255), rgb(255, 200, 100))
	s.puff(at(WHEEL.X, WHEEL.Y, WHEEL.Z - 2), 70, { kind = "spark", color = rgb(190, 226, 255), size = 1.5, speed = 34, pull = 0, life = 1.3 })
	local lens = at(0, 14, -34)
	s.over(0.5, function(k)
		s.resize(mix(5, 20, smooth(k)))
	end)
	s.swim(function(t)
		local k = math.min(t / 1.35, 1)
		local a = -0.4 + 6.2 * k ^ 0.8
		local r = mix(1, 13.5, k ^ 0.7)
		local dir = V(-math.sin(a), math.cos(a), 0) + V(math.cos(a), math.sin(a), 0) * 0.45
		return s.pose(at(WHEEL.X + math.cos(a) * r, WHEEL.Y + math.sin(a) * r, WHEEL.Z - 3.5 - k * 3), dir.Unit, lens), 8
	end)
	frame(s, 1.4, { aim = at(0, 20, 10), way = V(0.22, -0.2, -1), wayTo = V(-0.18, -0.24, -1), w = 40, h = 39, wTo = 37, hTo = 36, fov = 62, rollTo = -0.12 })
	if not s.beat(1.35) then
		return
	end
	-- a whole galaxy for a coat
	s.sound("reveal", 0.9)
	s.sound("fanfare", 0.8)
	s.resize(19)
	s.fly({ at(21, 13, 0), at(9, 15.5, -3), at(-1, 16, -5), at(-4, 15.8, -5) }, 1.45, { ease = "out", speed = 5 })
	frame(s, 1.45, { aim = function()
		return at(0, 16, 0):Lerp(s.cf.Position, 0.7)
	end, way = V(-0.22, -0.2, -1), wayTo = V(0.1, -0.12, -1), w = 23, h = 16, wTo = 21, hTo = 13.5, fov = 46 })
	if not s.beat(1.45) then
		return
	end
	-- it takes the galaxy home through its own middle
	local from: Vector3 = s.cf.Position
	s.ribbon(false)
	s.fly({ from, at(-13, 21, -1), at(-6, 27, 6), at(WHEEL.X, WHEEL.Y, WHEEL.Z - 1) }, 0.7, { ease = "in", speed = 10 })
	s.over(0.7, function(k)
		s.resize(mix(19, 1.5, k ^ 1.5))
	end)
	s.after(0.35, function()
		s.wipe(0.45)
	end)
	s.sound("starship", 0.8, 1.6)
	s.after(0.72, function()
		s.hideFish()
		s.twinkle(at(WHEEL.X, WHEEL.Y, WHEEL.Z - 2), 10)
		s.sound("chime", 1, 1.8)
		s.sound("thud", 0.6, 0.6)
		s.marksOff()
	end)
	frame(s, 1, { aim = at(0, 19, 11), way = V(0, -0.2, -1), w = 38, h = 38, wTo = 34, hTo = 34, fov = 62 })
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.2)
	s.beat(1.2)
end

local function galaxyCalm(s: Scene)
	local at = s.at
	standing(s)
	s.open(0.6)
	s.sound("starship", 0.4, 0.5)
	s.draw(2.2)
	s.marks(2, { both = true, quiet = true })
	s.fromAbove(2.5, 0)
	if not s.beat(2.4) then
		return
	end
	standUp(s, 1.8, "smooth")
	frame(s, 2.2, { aim = at(0, 17, 12), way = V(0, -0.15, -1), w = 44, h = 42, wTo = 41, hTo = 40, fov = 62 })
	if not s.beat(2) then
		return
	end
	s.sound("reveal", 0.7, 0.8)
	s.lights(1.3, 1.4, 1, 0.4)
	s.puff(at(WHEEL.X, WHEEL.Y, WHEEL.Z - 2), 40, { kind = "spark", color = rgb(190, 226, 255), size = 1.2, speed = 14, pull = 0, life = 1.6 })
	s.over(0.9, function(k)
		s.resize(mix(3, 19, smooth(k)))
	end)
	s.fly({ at(1, 21, 11), at(10, 19, 5), at(4, 16, -3), at(-2, 16, -5) }, 1.9, { ease = "out", speed = 4 })
	frame(s, 2.5, { aim = at(1, 17, 0), way = V(0, -0.12, -1), w = 28, h = 20, wTo = 25, hTo = 17, fov = 52 })
	if not s.beat(2.5) then
		return
	end
	s.wipe(1)
	slipAway(s, { at(-2, 16, -5), at(-11, 15, -2), at(-14, 6, 2), at(-12, -11, 3) }, 1.2, 5, "in")
	frame(s, 1.3, { aim = at(-4, 11, 0), way = V(0, 0, -1), w = 33, h = 25 })
	if not s.beat(1.3) then
		return
	end
	s.calmSea(1.3)
	s.beat(1.3)
end

---------------------------------------------------------------------------
-- Antimatter Dragon: the film starts with THE END. Everything is broken, black is white and white is
-- black. Then it runs backwards: the lighthouse un-explodes, the dragon un-dives... tail first.
---------------------------------------------------------------------------
-- The picture as a photo negative: black and white change places. It uses the stage's own colour filter;
-- s.grey (and with it s.calmSea and CatchKit.finish) sets that back to normal.
local NEGATIVE = -2
local function negative(s: Scene, on: boolean)
	local filter: any = Lighting:FindFirstChild("CatchGrade")
	if filter and not s.calm then
		filter.Contrast = if on then NEGATIVE else 0
	end
end

-- a lighthouse in quarters, so it has something to break into; it stands in the ring, on the left
local HOUSE = V(9, 0.3, 7)
local function lighthouse(s: Scene): any
	local W, W2, M, M2, K, G = rgb(240, 238, 246), rgb(206, 202, 220), rgb(236, 64, 180), rgb(184, 42, 142), rgb(44, 38, 60), rgb(255, 236, 170)
	local art = {}
	-- height of the middle, width, height, two tones
	for i, tier in { { 1, 7, 2, K, K }, { 4, 5.2, 4, W, W2 }, { 7.2, 4.8, 2.4, M, M2 }, { 10.2, 4.4, 3.6, W, W2 }, { 13, 4, 2, M, M2 } } do
		for q = 0, 3 do
			local x, z = if q % 2 == 0 then 0.25 else -0.25, if q < 2 then 0.25 else -0.25
			table.insert(art, { x * tier[2], tier[1], z * tier[2], tier[2] / 2, tier[3], tier[2] / 2, if (q + i) % 2 == 0 then tier[4] else tier[5] })
		end
	end
	table.insert(art, { 0, 14.4, 0, 5.6, 0.8, 5.6, K })
	table.insert(art, { 0, 16, 0, 2.6, 2.4, 2.6, G, true })
	table.insert(art, { 0, 17.6, 0, 4.2, 0.9, 4.2, M })
	table.insert(art, { 0, 18.5, 0, 2.2, 0.9, 2.2, M2 })
	return s.voxels(art, { hidden = true, at = s.C * CFrame.new(HOUSE) })
end

-- the way it dived, long ago; the film plays it from the end
local UNDIVE = { V(-7, 10.5, -5), V(-0.5, 13.5, -4.5), V(4.5, 9.5, -2), V(5, -1, 0), V(4, -13, 2) }
local function undive(s: Scene, seconds: number, how: string)
	local way = {}
	for i, p in UNDIVE do
		way[i] = s.at(p.X, p.Y, p.Z)
	end
	local lens = s.at(0, 9, -30)
	s.swim(function(t)
		local pos, dir = along(way, 1 - ease(how, t / seconds))
		return s.pose(pos, dir, lens), 6
	end)
end

local function antiFilm(s: Scene)
	local at = s.at
	local tower = lighthouse(s)
	local pairsOf = bits(s, 16, function(i)
		return V(1, 1, 1) * (0.7 + (i // 2 % 3) * 0.25), if i % 2 == 0 then rgb(246, 244, 252) else rgb(20, 16, 30)
	end)
	standing(s, "shock")
	s.open(0.3)
	negative(s, true)
	tower.spread(15)
	tower.show(true)
	s.slow(0.35, 0)
	s.words("THE END", 1.2, { style = "slam", size = 110, y = 320, color = rgb(255, 90, 200) })
	s.sound("impact", 0.9, 0.5)
	s.sound("rumble", 0.7, 0.6)
	-- too late. Everything is in pieces already
	local drift = s.t
	s.tick(function(_, t: number)
		if tower.apart > 14 then
			tower.spread(15 + (t - drift) * 2)
		end
	end)
	frame(s, 1.35, { aim = at(5, 14.5, 5), way = V(0.1, -0.12, -1), wayTo = V(-0.1, -0.06, -1), w = 34, h = 29, wTo = 39, hTo = 33, fov = 56, ease = "linear" })
	if not s.beat(1.25) then
		return
	end
	-- wait. Back, back, back!
	s.quiet("rumble")
	s.slow(1, 0)
	s.sound("riser", 1, 1.1)
	s.beats("tick", 10, 0.13, 0.8, 0.8, 0.12)
	s.marks(1.3, { back = true, quiet = true })
	s.over(1.3, function(k)
		tower.spread(13.9 * (1 - ease("in", k)))
	end)
	for i = 0, 2 do -- the waves run home
		s.after(i * 0.4, function()
			s.wave({ color = s.colors.pale, from = 62 - i * 8, to = 3, seconds = 0.75, height = 0.7 })
		end)
	end
	undive(s, 1.35, "smooth")
	s.after(0.3, function()
		s.splash(at(5, 0.6, 0), 7)
		s.sound("splash", 1, 1.6)
	end)
	s.act("stand", 1)
	frame(s, 1.4, { aim = at(2, 11.5, 2), way = V(-0.1, 0, -1), wayTo = V(0.12, 0.04, -1), w = 36, h = 30, wTo = 31, hTo = 25, fov = 56 })
	if not s.beat(1.4) then
		return
	end
	-- stop. It is looking at you out of the wrong side of the picture
	s.quiet("riser")
	s.swim(nil)
	s.duck(0, 0.9)
	s.sound("thud", 1.2, 0.6)
	s.sound("heartbeat", 1.4, 0.7)
	s.eyeShot(0.75)
	if not s.beat(0.75) then
		return
	end
	-- the colours flip, and what it touches is not there any more
	negative(s, false)
	s.flash(rgb(255, 255, 255), 0.8, 0.4)
	s.sound("impact", 1.2, 1.2)
	s.sound("roar", 0.8, 0.85)
	s.sound("boom", 0.9)
	s.shake(2.6, 0.6)
	s.lights(1.4, 1.7, 1, 0)
	s.sky("dusk", 0.8)
	tower.move(0.5, CFrame.new(at(3, 11, 0)) * A(0.6, 2, 0.4), "in")
	tower.grow(0.5, 0.02, "in", tower.stop)
	s.puff(at(9, 9, 6), 50, { color = rgb(246, 240, 252), color2 = rgb(236, 64, 180), size = 1, speed = 20, reach = 9, pull = 0 })
	local a0 = s.t
	s.tick(function(_, t: number)
		local body: CFrame = s.cf or CFrame.new(at(0, 11, -4))
		for i = 1, pairsOf.n, 2 do
			-- a white one and a black one on the same path; when they meet, both are gone
			local w = (t - a0) * 1.9 + i * 0.9
			local r = 4.6 + (i % 4) * 0.5
			local z = ((i * 2.3) % 15) - 7.5
			for j = 0, 1 do
				local a = if j == 0 then w else math.pi - w
				local meet = math.abs(math.cos(w))
				pairsOf.set(i + j, if t - a0 > 5 or meet < 0.12 then nil else body * CFrame.new(math.cos(a) * r, math.sin(a) * r * 0.8, z) * A(w, w * 1.3, 0))
			end
		end
		pairsOf.flush()
	end)
	local pos: Vector3 = s.cf.Position
	s.swim(function(t)
		-- (it still drifts backwards)
		return s.pose(pos:Lerp(at(-1, 11.5, -4), smooth(t / 0.7)) + V(-t * 0.8, math.sin(t * 1.8) * 0.3, 0), V(1, 0.06, -0.1).Unit, at(0, 10, -30)), 4
	end)
	frame(s, 1.45, { aim = onFish(s), way = V(0.35, 0.05, -1), wayTo = V(-0.1, 0.05, -1), w = 23, h = 15, wTo = 21, hTo = 13, fov = 46, ease = "out" })
	if not s.beat(1.45) then
		return
	end
	-- round it goes, tail in front, into a point that was never there
	s.sound("starship", 0.8, 1.3)
	s.sound("spinStart", 0.8, 0.8)
	s.ribbon(true, rgb(250, 246, 255), rgb(236, 64, 180))
	s.over(0.95, function(k)
		s.resize(mix(19, 1.5, k ^ 2.5))
	end)
	s.swim(function(t)
		local k = math.min(t / 0.95, 1)
		local a = -2.6 - 7 * k
		local r = mix(9, 0.2, ease("in", k))
		return s.pose(at(math.sin(a) * r, mix(11.5, 9, k), math.cos(a) * r), V(math.cos(a), 0, -math.sin(a)), at(0, 9, -30)), 9
	end)
	s.after(0.92, function()
		s.ribbon(false)
		s.hideFish()
		pairsOf.stop()
		s.twinkle(at(0, 9, 0), 10)
		s.wave({ color = s.colors.pale, at = at(0, 9, 0), from = 34, to = 1, seconds = 0.5 })
		s.sound("thud", 1.2, 1.6)
		s.sound("chime", 0.9, 0.5)
	end)
	frame(s, 1.3, { aim = at(0, 9, 0), way = V(0.1, 0.3, -1), wayTo = V(-0.05, 0.12, -1), w = 28, h = 19, wTo = 24, hTo = 16, fov = 54 })
	if not s.beat(1.25) then
		return
	end
	s.calmSea(1.2, "THE START...")
	s.beat(1.2)
end

local function antiCalm(s: Scene)
	local at = s.at
	local tower = lighthouse(s)
	standing(s)
	s.open(0.6)
	s.grey(1, 0)
	tower.spread(12)
	tower.show(true)
	s.words("THE END", 1.5, { size = 100, y = 320, color = rgb(255, 90, 200) })
	s.sound("rumble", 0.4, 0.6)
	frame(s, 4.2, { aim = at(3, 11.5, 4), way = V(0, -0.05, -1), w = 36, h = 29, wTo = 33, hTo = 25, fov = 54 })
	if not s.beat(1.4) then
		return
	end
	s.quiet("rumble")
	s.beats("tick", 8, 0.3, 0.4, 0.9, 0.06)
	s.over(2.2, function(k)
		tower.spread(12 * (1 - smooth(k)))
	end)
	s.marks(2.3, { back = true, quiet = true })
	undive(s, 2.4, "smooth")
	s.after(0.75, function()
		s.splash(at(5, 0.6, 0), 5)
		s.sound("splash", 0.6, 1.5)
	end)
	if not s.beat(2.5) then
		return
	end
	s.grey(0, 0.9)
	s.sound("reveal", 0.7, 0.8)
	s.lights(1.3, 1.4, 1, 0.5)
	s.float(s.pose(at(-8.5, 12, -5), V(1, 0.05, -0.05).Unit, at(0, 10, -30)), 3)
	frame(s, 1.9, { aim = at(-5, 12, -5), way = V(0, 0.02, -1), w = 29, h = 17, wTo = 27, hTo = 15 })
	if not s.beat(1.9) then
		return
	end
	s.over(1.1, function(k)
		s.resize(mix(19, 2, k * k))
	end)
	local from: Vector3 = s.cf.Position
	s.swim(function(t)
		return s.pose(from:Lerp(at(0, 9, 0), smooth(t / 1.1)), V(1, 0.05, -0.05).Unit, at(0, 10, -30)), 4
	end)
	s.after(1.05, function()
		s.hideFish()
		s.twinkle(at(0, 9, 0), 7)
		s.sound("chime", 0.6, 0.6)
	end)
	frame(s, 1.3, { aim = at(1, 9.5, 0), way = V(0, 0.04, -1), w = 28, h = 19 })
	if not s.beat(1.25) then
		return
	end
	-- (the way to you has to be free)
	tower.move(0.6, s.C * CFrame.new(HOUSE - V(0, 22, 0)), "in")
	s.calmSea(1.3, "THE START...")
	s.beat(1.3)
end

---------------------------------------------------------------------------
return {
	["Bone Shark"] = {
		words = "THE BONES WOKE UP...", sky = "dawn", length = 15.5, film = boneFilm, calm = boneCalm,
		colors = { main = rgb(214, 202, 176), hot = rgb(235, 70, 60), cool = rgb(120, 136, 150), dark = rgb(26, 26, 36), pale = rgb(240, 231, 212) },
	},
	["Celestial Dragon"] = {
		words = "THE STARS CAME ALIVE...", sky = "night", length = 19, film = celestialFilm, calm = celestialCalm,
		colors = { main = rgb(110, 176, 240), hot = rgb(255, 216, 100), cool = rgb(90, 120, 220) },
	},
	["Solar Leviathan"] = {
		words = "THE SUN HAS SCALES...", sky = "day", length = 19, film = solarFilm, calm = solarCalm,
	},
	["Star Kraken"] = {
		words = "IT STOLE THE STARS...", sky = 0.72, length = 11.5, film = starFilm, calm = starCalm,
		colors = { main = rgb(150, 90, 220), hot = rgb(255, 210, 96), cool = rgb(226, 120, 220) },
	},
	["Dream Eater Leviathan"] = {
		words = "IT ATE THE RAINBOW...", sky = "day", length = 19.5, film = dreamFilm, calm = dreamCalm,
	},
	["Mirror Kraken"] = {
		words = "WHICH ONE IS REAL?...", sky = "morning", length = 11.5, film = mirrorFilm, calm = mirrorFilm,
		colors = { main = rgb(170, 190, 216), hot = rgb(214, 226, 240), cool = rgb(120, 146, 184), dark = rgb(24, 30, 44) },
	},
	["Fever Dream Dragon"] = {
		words = "EVEN THE DUCK IS DIZZY...", sky = "sunset", length = 19, film = feverFilm, calm = feverCalm,
	},
	["Skeleton Leviathan"] = {
		words = "THE GATE IS OPEN...", sky = "night", length = 19, film = gateFilm, calm = gateCalm,
	},
	["Thunder Drake"] = {
		words = "IT KEEPS THE BEAT...", sky = "night", length = 19, film = thunderFilm, calm = thunderCalm,
	},
	["Atlantean Sea Dragon"] = {
		words = "THE LOST CITY BOWS TO YOU...", sky = "golden", length = 19, film = atlantisFilm, calm = atlantisCalm,
	},
	["Galaxy Serpent"] = {
		words = "IT SWIMS BETWEEN STARS...", sky = "night", length = 19, film = galaxyFilm, calm = galaxyCalm, sigil = galaxySign,
		colors = { main = rgb(110, 180, 250), hot = rgb(255, 200, 100), cool = rgb(150, 100, 230), dark = rgb(48, 42, 108) },
	},
	["Antimatter Dragon"] = {
		words = "THE START...", sky = "night", length = 19, film = antiFilm, calm = antiCalm,
		colors = { main = rgb(236, 64, 180), hot = rgb(250, 130, 214), cool = rgb(150, 110, 220), dark = rgb(14, 12, 20), pale = rgb(240, 236, 250) },
	},
}
