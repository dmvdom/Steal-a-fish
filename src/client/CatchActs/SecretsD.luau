-- Films for five more Secrets, made with client/CatchKit (client/RareCatch plays them):
--   Infinity Nautilus      a key turns in the water, and you fall through six worlds, down to the smallest: this one
--   Dragonskull King       you pull a sword out of a stone. It was not a stone, and you are standing on its head
--   Day and Night Koi      one pulls up the day, one pulls up the night, and the sky turns like a wheel
--   Under-the-Bed Monster  a bed, two eyes under it, and an arm that reaches for your foot... with your lost sock
--   Lighthouse Angler      a lighthouse in the fog bends down to look at you, and its island gets up
-- Every fish has one function for both ways: `calm` has fewer and longer shots, slow cameras, no flash or shake
-- (the kit leaves those out by itself). Places: s.at(x = left, y = up, z = toward the beach).
local CatchKit = require(script.Parent.Parent.CatchKit)

type Scene = CatchKit.Scene

local V = Vector3.new
local rgb = Color3.fromRGB
local mix, smooth, ease, shade, tone = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.shade, CatchKit.tone
local UP = Vector3.yAxis
local TAU = math.pi * 2
local NEON = Enum.Material.Neon
local PEARL = CatchKit.PEARL

---------------------------------------------------------------------------
-- Shared little things
---------------------------------------------------------------------------
-- a field of view that shows as much from side to side on a tall phone; for cameras that can't step back
local function lens(s: Scene, fov: number, most: number?): number
	return math.deg(2 * math.atan(math.tan(math.rad(fov / 2)) * s.fit(most or 1.5)))
end

-- stands upright, the left of the picture towards `ahead`
local function heading(pos: Vector3, ahead: Vector3): CFrame
	local x = ahead.Unit
	local y = (UP - x * x.Y).Unit
	return CFrame.fromMatrix(pos, x, y, x:Cross(y))
end

-- the film starts with you standing there; what is queued before this is built behind the cover
local function begin(s: Scene, seconds: number?)
	s.hideFish()
	s.stand()
	s.act("stand", 0)
	s.open(seconds)
end

-- The whole fish, well lit. o: a, b = side the camera looks from (0 = the sea, + = the left of the picture),
-- far, farTo = distance in fish lengths, up, upTo = height in lengths, off = Vector3 beside its middle, mid = look
-- here and not where it is now, fov, most
local function portrait(s: Scene, seconds: number, o: any)
	local fit = s.fit(o.most or 1.9)
	s.shot(seconds, function(_, k)
		local e = ease(o.ease, k)
		local mid: Vector3 = (o.mid or (if s.cf then s.cf.Position else s.at(0, 8, 0))) + (o.off or Vector3.zero)
		local a = mix(o.a or 0, o.b or o.a or 0, e)
		local d = s.length * mix(o.far or 1, o.farTo or o.far or 1, e) * fit
		local pos = mid + V(math.sin(a) * d, s.length * mix(o.up or 0.1, o.upTo or o.up or 0.1, e), -math.cos(a) * d)
		return CFrame.lookAt(s.dry(pos), mid) * CFrame.Angles(0, 0, mix(o.roll or 0, o.rollTo or o.roll or 0, e)), o.fov or 52
	end)
end

---------------------------------------------------------------------------
-- Infinity Nautilus: six worlds in one shell
---------------------------------------------------------------------------
local KEY = { "hhh", "h.h", "hhh", ".m.", ".m.", ".mm", ".m.", ".mm" }

-- The worlds, the biggest first: the ground, its door, and what stands round the door
-- { x, y, wide, long, high, color, neon }, counted in half doors from the middle of it
local WORLDS = {
	{ -- lava
		wall = rgb(104, 34, 26), door = rgb(220, 96, 36),
		{ -2, 0.3, 0.7, 2.8, 0.1, rgb(255, 140, 50), true }, { 1.9, -0.6, 0.6, 2.2, 0.1, rgb(255, 170, 70), true }, { 0.3, 1.7, 2.4, 0.5, 0.1, rgb(255, 140, 50), true },
		{ -1.7, -1.9, 1, 1, 0.9, rgb(66, 28, 30) }, { 2.4, 1.6, 1.1, 1.1, 1.1, rgb(66, 28, 30) }, { 2.4, 1.6, 0.6, 0.6, 1.3, rgb(255, 170, 70), true }, { -2.9, -1.2, 0.8, 0.8, 0.7, rgb(84, 34, 32) },
	},
	{ -- ice
		wall = rgb(130, 184, 216), door = rgb(176, 214, 232),
		{ -1.8, 0.8, 0.7, 0.7, 1.6, rgb(232, 246, 252) }, { 1.8, -0.4, 0.8, 0.8, 1.9, rgb(206, 234, 248) }, { 0.6, 1.8, 0.7, 0.7, 1.3, rgb(232, 246, 252) },
		{ -2.4, -1, 1.3, 1.3, 0.4, rgb(94, 148, 202) }, { 2.3, 1.7, 1.4, 1.2, 0.5, rgb(232, 246, 252) }, { -0.7, -1.9, 1.2, 0.8, 0.6, rgb(94, 148, 202) }, { -1.9, 2, 0.5, 0.5, 1, rgb(206, 234, 248) },
	},
	{ -- jungle
		wall = rgb(46, 104, 54), door = rgb(96, 164, 70),
		{ -1.9, 0.5, 1.5, 1.5, 0.9, rgb(70, 146, 64) }, { 2, -0.8, 1.7, 1.5, 1.1, rgb(84, 162, 72) }, { 0.7, 1.9, 1.6, 1.2, 0.8, rgb(36, 84, 48) },
		{ -1.9, 0.5, 0.5, 0.5, 1.2, rgb(240, 110, 130) }, { 2, -0.8, 0.5, 0.5, 1.4, rgb(255, 206, 90) }, { -1.2, -1.9, 1.3, 0.9, 0.7, rgb(36, 84, 48) }, { 2.4, 1.6, 0.9, 0.9, 1.3, rgb(70, 146, 64) },
	},
	{ -- clouds
		wall = rgb(104, 164, 214), door = rgb(236, 240, 246),
		{ -1.9, 0.3, 1.3, 2.2, 0.7, rgb(244, 246, 250) }, { -2.7, 0.5, 1, 1.2, 0.4, rgb(214, 226, 240) }, { 2, -0.8, 1.2, 1.7, 0.8, rgb(244, 246, 250) },
		{ 2.7, -0.5, 1, 1, 0.4, rgb(214, 226, 240) }, { 0.4, 1.9, 2.4, 0.9, 0.6, rgb(244, 246, 250) }, { -0.7, -1.9, 1.7, 0.8, 0.5, rgb(244, 246, 250) }, { 2.2, 1.9, 0.9, 0.9, 0.5, rgb(255, 214, 110), true },
	},
	{ -- desert
		wall = rgb(222, 176, 108), door = rgb(190, 122, 66),
		{ -2.1, 0.6, 1.8, 1.8, 0.4, rgb(202, 148, 84) }, { -2.1, 0.6, 1.2, 1.2, 0.9, rgb(236, 196, 128) }, { -2.1, 0.6, 0.6, 0.6, 1.4, rgb(202, 148, 84) },
		{ 1.8, -0.6, 0.4, 0.4, 1.6, rgb(86, 146, 86) }, { 1.8, -0.2, 0.35, 0.9, 0.8, rgb(86, 146, 86) }, { 0.6, 1.8, 0.4, 0.4, 1.2, rgb(86, 146, 86) }, { 1.9, 1.8, 0.8, 0.6, 0.4, rgb(202, 148, 84) },
	},
	{ -- a city at night
		wall = rgb(30, 32, 62), door = rgb(66, 58, 112),
		{ -1.9, 0.5, 0.9, 0.9, 1.8, rgb(56, 58, 98) }, { -1.9, 0.5, 0.5, 0.95, 1.3, rgb(255, 210, 110), true }, { 1.9, -0.6, 0.9, 1.1, 1.5, rgb(72, 66, 118) },
		{ 1.9, -0.6, 0.95, 0.5, 1, rgb(120, 200, 240), true }, { 0.4, 1.9, 1.3, 0.8, 1.3, rgb(56, 58, 98) }, { 0.4, 1.9, 0.6, 0.85, 0.9, rgb(255, 210, 110), true }, { -0.6, -1.9, 1, 0.8, 1.1, rgb(72, 66, 118) },
	},
}

-- the sign: the shell with its chambers; they light up from the biggest to the smallest
local function shellSign(g: any, c: any)
	local SHRINK = 0.42 -- how much smaller it is after one turn
	local function edge(k: number): (number, number)
		local a = k * 1.75 * TAU
		local r = 18 * SHRINK ^ (k * 1.75)
		return math.sin(a) * r, math.cos(a) * r
	end
	g.span(0, 0.6)
	g.curve(edge, 34, function(k)
		return mix(1.3, 0.45, k)
	end, c.hot, { layer = 3 })
	for i = 0, 5 do
		local a = i / 6 * TAU
		local r = 18 * SHRINK ^ (i / 6)
		g.span(0.2 + i * 0.1, 0.26 + i * 0.1)
		g.line(math.sin(a) * r, math.cos(a) * r, math.sin(a) * r * SHRINK, math.cos(a) * r * SHRINK, 0.6, c.hot, { layer = 2 })
		local b = a + TAU / 12
		local mid = 18 * SHRINK ^ ((i + 0.5) / 6) * 0.71
		g.span(0.34 + i * 0.1, 0.42 + i * 0.1)
		g.disc(math.sin(b) * mid, math.cos(b) * mid, mid * 0.33, tone(WORLDS[i + 1].door), { layer = 1 })
		g.disc(math.sin(b) * mid, math.cos(b) * mid, mid * 0.13, PEARL, { layer = 2 })
	end
	g.span(0.92, 1)
	g.star(0, 0, 3.4, PEARL, { layer = 4, group = "heart" })
	return {
		heart = function(t)
			return CatchKit.turned(t * 1.4)
		end,
	}
end

-- six floors over the ring, each with a door in it. They open by themselves when the camera comes near.
local function worldTower(s: Scene): any
	local tower = { gates = {}, y = {}, near = 0 }
	local y, half = 128, 7
	local list = if s.low then { 1, 2, 3, 4, 6 } else { 1, 2, 3, 4, 5, 6 }
	for n, w in list do
		local world = WORLDS[w]
		local h, far = half, 38
		local items = {}
		local function add(x: number, z: number, wide: number, long: number, low: number, high: number, color: Color3, neon: boolean?)
			table.insert(items, { rel = CFrame.new(x, (low + high) / 2, z), size = V(wide, high - low, long), color = if neon then tone(color) else color, material = if neon then NEON else nil })
		end
		add(-(far + h) / 2, 0, far - h, far * 2, -1, 0, world.wall)
		add((far + h) / 2, 0, far - h, far * 2, -1, 0, world.wall)
		add(0, -(far + h) / 2, h * 2, far - h, -1, 0, world.wall)
		add(0, (far + h) / 2, h * 2, far - h, -1, 0, world.wall)
		if not s.low then -- the golden rib round the door
			for side = -1, 1, 2 do
				add(side * h * 1.06, 0, h * 0.14, h * 2.26, -1.2, 0.5, rgb(255, 200, 90), true)
				add(0, side * h * 1.06, h * 2, h * 0.14, -1.2, 0.5, rgb(255, 200, 90), true)
			end
		end
		for i = 1, if s.low then 3 else 7 do
			local p = world[i]
			add(p[1] * h, p[2] * h, p[3] * h, p[4] * h, 0, p[5] * h * 0.6, p[6], p[7])
		end
		local cf = CFrame.new(s.at(0, y, 4)) * CFrame.Angles(0, n * 0.42, 0)
		local gate: any = { y = y, h = h, cf = cf, gap = 19 * h / 7 }
		gate.floor = s.rig(items, { at = cf, hidden = true })
		gate.doors = {}
		for side = -1, 1, 2 do
			gate.doors[side] = s.rig({ { rel = CFrame.new(side * h / 2, -1.6, 0), size = V(h, 0.8, h * 2), color = shade(world.door, if side < 0 then 0 else -0.14) } }, { at = cf, hidden = true })
		end
		tower.gates[n] = gate
		y -= gate.gap
		half *= 0.88
	end
	function tower.show()
		for _, gate in tower.gates do
			gate.floor.show()
			gate.doors[-1].show()
			gate.doors[1].show()
		end
	end
	-- the camera is this high now
	function tower.at(eye: number, passed: (number) -> ())
		for n, gate in tower.gates do
			local d = eye - gate.y
			local open = smooth((gate.gap * 0.92 - d) / (gate.gap * 0.5))
			if open ~= gate.open then
				gate.open = open
				for side = -1, 1, 2 do
					gate.doors[side].place(gate.cf * CFrame.new(side * open * gate.h * 1.05, 0, 0))
				end
			end
			if d < 0.5 and not gate.gone then
				gate.gone = true
				gate.floor.stop()
				gate.doors[-1].stop()
				gate.doors[1].stop()
				passed(n)
			end
		end
	end
	return tower
end

-- you wave with both arms, for this long
local function wave(s: Scene, seconds: number)
	for i = 0, math.floor(seconds / 0.32) do
		s.after(i * 0.32, function()
			s.act(if i % 2 == 0 then "hold" else "shock", 0.2)
		end)
	end
end

local function nautilus(s: Scene)
	local at, calm = s.at, s.calm
	local key = s.voxels(KEY, { neon = "hm", cell = 0.62, at = CFrame.new(at(0, -4, -4)), key = { m = rgb(255, 198, 90), h = rgb(255, 226, 150) } })

	-- 1  black water, and a golden key comes up out of it
	begin(s, 0.5)
	s.lights(0.7, 0.8, 0.8, 0)
	s.weather("motes", { much = 0.8, color = rgb(255, 214, 120), color2 = rgb(150, 120, 240) })
	s.sound("bubble", 0.7, 0.7)
	s.over(1.5, function(k, t)
		key.place(CFrame.new(at(0, mix(-3, 4.3, ease("back", k)), -4)) * CFrame.Angles(0, t * 2.6, 0))
	end)
	s.after(0.35, function()
		s.splash(at(0, 0.6, -4), 3)
		s.sound("chime", 0.8, 0.75)
		s.puff(at(0, 3, -4), 24, { kind = "spark", size = 1.3, speed = 9, pull = 6 })
	end)
	s.cam(1.9, { from = at(3.4, 2.4, -15), to = at(-1.5, 4, -13), look = at(0, 4.6, -4), fov = 52 })
	if not s.beat(if calm then 1.8 else 1.7) then
		return
	end

	-- 2  it turns in the sea like in a lock, and the shell draws itself round it
	local from = key.cf.Position
	s.over(0.5, function(k)
		key.place(CFrame.new(from:Lerp(at(0, 3.4, 0), smooth(k))) * CFrame.Angles(math.pi / 2 * smooth(k), 0, 0))
	end)
	s.draw(1.5)
	s.fromAbove(if calm then 2.6 else 2.1, if calm then 0 else -0.5)
	s.after(0.5, function()
		s.over(0.35, function(k)
			key.place(CFrame.new(at(0, 3.4, 0)) * CFrame.Angles(math.pi / 2, 0, 0) * CFrame.Angles(0, 0, ease("back", k) * 1.6))
		end)
		s.sound("click", 1.2, 0.6)
		s.sound("thud", 0.7, 0.7)
	end)
	for i = 0, 5 do
		s.after(0.65 + i * 0.17, function()
			s.sound("chime", 0.6, 0.7 * 2 ^ (i / 6))
		end)
	end
	if not s.beat(if calm then 2.2 else 2) then
		return
	end

	-- 3  the lock opens, and there it is
	key.stop()
	s.wipe(0.25)
	local tower = worldTower(s) -- (built now, seen later)
	s.sound("reveal", 1)
	s.sound("splash", 1, 0.8)
	s.flash(rgb(255, 226, 160), 0.5, 0.35)
	s.shake(1.4, 0.6)
	s.splash(at(0, 0.6, 2), 9)
	s.wave({ color = s.colors.hot, to = 70 })
	s.lights(1.5, 1.5, 1, 0.2)
	s.swim(function(t)
		local k = ease("out", t / (if calm then 1.4 else 0.8))
		return CFrame.new(at(0, mix(-9, 12.5, k) + math.sin(t * 1.5) * 0.35, 3)) * CFrame.Angles(0, math.pi / 2 + mix(-0.9, 0.28, ease("out", t / 2.4)), 0) * CFrame.Angles(0.06, 0, 0), 2.4, 0
	end)
	s.act("shock", 0.2)
	portrait(s, if calm then 3 else 2, { a = 0.3, b = -0.14, far = 1.5, farTo = 1.12, up = -0.1, upTo = 0.04, mid = at(0, 12.5, 3) })
	if not s.beat(if calm then 2.4 else 1.9) then
		return
	end

	-- 4  quiet: it looks at you, and nods at its own shell
	if not calm then
		s.swim(nil)
		s.eyeShot(0.8)
		if not s.beat(0.8) then
			return
		end
	end

	-- 5  in through the biggest door, and down through all its worlds
	s.black(1, 0.06)
	if not s.beat(0.14) then
		return
	end
	s.hideFish()
	s.stand()
	s.act("stand", 0)
	s.lights(1, 1, 1, 0)
	s.sky("night", 0)
	tower.show()
	s.black(0, 0.15)
	s.sound("whoosh", 1, 0.6)
	local fall = if calm then 3.4 else 3.1
	local turn = if calm then 0.5 else 2.4
	s.shot(fall, function(_, k)
		local e = if calm then k else mix(k, k * k, 0.35)
		local y = mix(149, 22, e)
		tower.at(y, function(n)
			s.sound("click", 0.7, 0.7 + n * 0.12)
			s.sound("whoosh", 0.7, 0.8 + n * 0.12)
			s.sound("chime", 0.5, 0.7 * 2 ^ (n / 6))
			if not calm then
				s.kick(5, 0.3)
			end
		end)
		-- at the very end it looks at you
		local down = smooth((k - 0.82) / 0.18)
		local a = turn * (1 - smooth(k))
		local eye = at(0, y, 4 + 4 * down)
		return CFrame.lookAt(eye, at(0, 2, mix(4, 21, down)), V(math.sin(a), 0, math.cos(a))), lens(s, mix(76, 60, down), 1.2)
	end)
	s.after(fall - 0.55, function()
		wave(s, 0.9)
	end)
	if not s.beat(fall + (if calm then 0.5 else 0.4)) then
		return
	end

	-- 6  you wave at the sky, and in the shell somebody waves back
	local tiny = s.figure({ color = rgb(255, 236, 190), alpha = 0, scale = 0.95, hidden = true })
	local window = s.voxels({ { 0, 0, 0.5, 8, 9.6, 0.4, rgb(255, 200, 90), true }, { 0, 0, 0.5, 9.6, 8, 0.38, rgb(255, 200, 90), true }, { 0, 0, 0.2, 7, 8.6, 0.4, rgb(66, 58, 140), true }, { 0, 0, 0.2, 8.6, 7, 0.38, rgb(66, 58, 140), true }, { 0, -3, -0.4, 5.6, 0.7, 1, rgb(206, 190, 168) }, { 2.7, 2, -0.1, 0.5, 0.5, 0.2, PEARL, true }, { -2.9, 0.6, -0.1, 0.4, 0.4, 0.2, PEARL, true } }, { hidden = true })
	s.resize(36)
	-- its flank to the beach, its nose to the left as you see it from there
	local home = CFrame.lookAt(at(5, 19, -20), at(-20, 19, -23))
	local function hang(t: number)
		s.place(home + V(0, math.sin(t * 1.3) * 0.5, 0), 2, 0)
		local flat = CFrame.lookAt(s.cf.Position, s.cf.Position + V(s.cf.LookVector.Z, 0, -s.cf.LookVector.X))
		local spot = s.cf.Position - s.cf.LookVector * s.length * 0.173 + UP * s.length * 0.074
		local front = if flat.LookVector.Z > 0 then flat.Rotation else flat.Rotation * CFrame.Angles(0, math.pi, 0)
		window.place(front + spot + front.LookVector * s.length * 0.155)
		tiny.place((front + spot + front.LookVector * (s.length * 0.155 + 0.9) - UP * 2.6) * CFrame.Angles(0, 0, math.sin(t * 9.8) * 0.16))
	end
	s.swim(function(t)
		hang(t)
		return s.cf, 2, 0
	end)
	window.show()
	tiny.show()
	s.stand(0, at(0, 0, -20))
	s.lights(1.6, 1.6, 1, 0)
	s.sound("reveal", 0.8, 1.2)
	s.sound("starship", 0.4, 0.6)
	s.weather("stars", { much = 1.4, at = at(0, 26, -36) })
	wave(s, if calm then 1.6 else 1.4)
	s.cam(if calm then 2.2 else 1.75, { from = at(-7, 7.5, 38), to = at(-4.5, 7.5, 35), look = at(2, 14.5, -20), fov = 58, fovTo = 52 })
	if not s.beat(if calm then 1.9 else 1.7) then
		return
	end
	s.quiet("starship")
	s.sound("click", 1, 0.5)
	s.black(1, 0.08)
	if not s.beat(0.16) then
		return
	end
	window.stop()
	tiny.stop()
	s.calmSea(1.4)
	s.beat(1.4)
end

---------------------------------------------------------------------------
-- Dragonskull King: the sword in the stone
---------------------------------------------------------------------------
-- (x, y, z, wide, high, deep) the point of the blade is at the bottom
local SWORD = {
	{ 0, 2.6, 0, 0.75, 5.2, 0.35, rgb(196, 206, 222) },
	{ 0, 2.4, 0, 0.25, 4.6, 0.45, rgb(236, 242, 250) },
	{ 0, 5.4, 0, 2.6, 0.55, 0.6, rgb(240, 178, 62) },
	{ 0, 6.3, 0, 0.5, 1.4, 0.5, rgb(116, 62, 44) },
	{ 0, 7.3, 0, 0.9, 0.8, 0.8, rgb(214, 54, 54) },
}
local STONE = {
	{ 0, 1.2, 0, 11, 2.6, 9, rgb(196, 184, 156) },
	{ 0, 2.9, 0.4, 8.2, 1.6, 7, rgb(226, 214, 186) },
	{ 0, 4, 0.8, 4.6, 0.9, 4.4, rgb(236, 226, 202) },
	{ 0, 4.3, 0.9, 0.9, 0.9, 1.4, rgb(70, 60, 54) }, -- the crack the sword sits in
	{ -3.2, 3.2, -1.6, 2.4, 1.4, 1.8, rgb(104, 140, 66) },
	{ 4, 2, -2.8, 2.6, 1.2, 2.4, rgb(86, 120, 58) },
	{ 1.4, 3.9, -2.4, 1.2, 0.5, 1, rgb(104, 140, 66) },
	{ 2.7, 4, -1.2, 0.9, 0.35, 0.9, rgb(250, 194, 70) },
	{ -1.8, 4, -2, 0.9, 0.35, 0.9, rgb(250, 194, 70) },
	{ 6, 0.8, -3, 2, 1.4, 2, rgb(172, 160, 134) },
	{ -6, 0.7, -2, 2.2, 1.2, 2.6, rgb(172, 160, 134) },
}

-- Fire: a thick tongue of cubes that gets wider and redder. from, to = fn() -> Vector3
local function fireJet(s: Scene, from: () -> Vector3, to: () -> Vector3): any
	local tongues = {}
	for i = 1, if s.low then 1 else 3 do
		local a = i * TAU / 3
		tongues[i] = s.chain({
			count = if i == 1 then 15 else 11, grow = 0, neon = true,
			width = function(k)
				return mix(0.8, if i == 1 then 5.6 else 3.6, k ^ 0.8)
			end,
			colors = if i == 1 then { rgb(255, 214, 120), rgb(255, 176, 70), rgb(255, 196, 96) } else { rgb(250, 120, 44), rgb(226, 76, 36), rgb(255, 150, 56) },
			curve = function(k, t)
				local p, q = from(), to()
				local dir = (q - p).Unit
				local side = dir:Cross(UP).Unit
				local up = side:Cross(dir)
				local r = (if i == 1 then 0.7 else 3.6) * k
				local turn = a + k * 5 - t * 7
				return p:Lerp(q, k) + side * math.cos(turn) * r + up * (math.sin(turn) * r + math.sin(k * 6 - t * 9) * 0.6 * k)
			end,
		})
	end
	return tongues
end

local function skullKing(s: Scene)
	local at, calm = s.at, s.calm
	local L = s.studs
	local stone = s.voxels(STONE, { foot = true, at = CFrame.new(at(0, 0.2, 0)) })
	local sword = s.voxels(SWORD, { at = CFrame.new(at(0, 2.6, 0.9)) })
	local eyes = {}
	for i = 1, 2 do -- two fires that wake up under it
		eyes[i] = s.voxels({ { 0, 0, 0, 3.4, 0.5, 2.6, rgb(255, 130, 40), true }, { 0, 0.1, 0, 1.8, 0.7, 1.4, rgb(255, 214, 120), true } }, { hidden = true, at = CFrame.new(at(if i == 1 then 8.6 else -8.6, 0.75, -4)), scale = 0.05 })
	end
	local you = at(0, 4.75, 2.6) -- your feet, behind the sword
	local function stand(pos: Vector3, lean: number?)
		s.show.actor.place(CFrame.new(pos) * CFrame.Angles(lean or 0, 0, 0))
	end

	-- 1  a golden evening, a white rock, and an old sword in it that nobody could ever pull out
	s.hideFish()
	stand(you)
	s.act("reel", 0)
	s.open(0.5)
	local sun = s.ray(at(6, 34, 14), at(0, 5, 1), { color = rgb(255, 226, 150), width = 3, width2 = 8, alpha = 0.6 })
	s.sound("chime", 0.6, 0.8)
	s.weather("motes", { color = rgb(255, 230, 160), color2 = rgb(255, 196, 90) })
	s.cam(if calm then 2.4 else 1.7, { from = at(13, 9, -21), to = at(6, 7.6, -14.5), look = at(0, 6.4, 1), fov = 54 })
	if not s.beat(if calm then 1.9 else 1.6) then
		return
	end

	-- 2  you pull. And pull. It moves a little...
	local tug = 0
	local pulling = s.tick(function(_, t)
		if tug > 0 then
			stand(you + V(0, tug * 0.25, 0), 0.05 * tug * (1 + (if calm then 0 else math.sin(t * 50) * 0.3)))
			sword.place(CFrame.new(at(0, 2.6 + tug * 0.5, 0.9)) * CFrame.Angles(0, 0, if calm then 0 else math.sin(t * 43) * 0.012 * tug))
		end
	end)
	s.act("reel", 0.1)
	for i, t in { 0.1, 0.65, 1.15 } do
		s.after(t, function()
			s.over(0.3, function(k)
				tug = i * ease("back", k)
			end)
			s.sound("thud", 0.6 + i * 0.15, 0.9 + i * 0.12)
			s.shake(0.25 * i, 0.25)
			s.puff(at(0, 5.2, 0.6), 10, { color = rgb(226, 214, 186), size = 0.5, speed = 8 })
		end)
	end
	s.cam(1.6, { from = at(-5, 6.2, -9.5), to = at(-3.4, 7, -8), look = at(0, 7.8, 1.4), fov = 52, fovTo = 46 })
	if not s.beat(1.6) then
		return
	end

	-- 3  quiet. The evening goes out, and in the water, left and right of the rock, two fires go on
	s.quiet("chime")
	sun.fade(1, 0.4)
	s.sky("night", 1.4)
	for i, eye in eyes do
		s.after(0.25 + i * 0.28, function()
			eye.show()
			eye.grow(0.35, 1, "back")
			s.sound("heartbeat", 1.3, 0.75)
			s.puff(eye.cf.Position + V(0, 0.6, 0), 16, { color = rgb(255, 176, 70), color2 = rgb(200, 60, 30), size = 0.6, speed = 7, pull = -8 })
		end)
	end
	s.after(1, function()
		s.act("shock", 0.15)
	end)
	s.cam(1.35, { from = at(0, 13, -24), to = at(0, 11.5, -21), look = at(0, 2.6, 0), fov = 56 })
	if not s.beat(if calm then 1.4 else 1.3) then
		return
	end

	-- 4  that was not a rock. It gets up, higher and higher, with you on its head
	s.lights(1.35, 1.5, 1, 0.3)
	pulling()
	stone.burst(0.7, 20)
	sword.hide()
	eyes[1].stop()
	eyes[2].stop()
	local up = 10.2
	local rise = if calm then 2 else 1.5
	local function head(): Vector3
		return (s.cf * CFrame.new(0, L * 0.165, -L * 0.06)).Position
	end
	s.swim(function(t)
		local k = ease("out", t / rise)
		-- it walks: a step to the left, a step to the right
		local step = math.sin(t * 4) * (if calm then 0.02 else 0.05)
		local cf = CFrame.lookAt(at(0, mix(-L * 0.22, up, k), 3), at(0, mix(-L * 0.22, up, k), -30)) * CFrame.Angles(mix(-0.1, 0.03, k), 0, step)
		s.cf = cf
		s.show.actor.place(CFrame.new(head()))
		return cf, 4, 0
	end)
	s.act("brace", 0.1)
	s.sound("rumble", 1.2, 0.8)
	s.sound("roar", 1.1, 0.65)
	s.shake(2, 1.4)
	for i = -1, 1, 2 do
		s.splash(at(i * 9, 0.6, -2), 7)
		s.column(at(i * 12, 0.6, 4), 13, 3, 1)
	end
	s.wave({ color = s.colors.hot, to = 70, seconds = 1.2, width = 3 })
	s.weather("embers", { much = 1, color = rgb(255, 190, 90), color2 = rgb(214, 70, 36) })
	s.shot(rise + 0.4, function(_, k)
		local e = smooth(k)
		return CFrame.lookAt(at(mix(-5, 3, e), mix(3.4, 2.4, e), -17 - 5 * e), at(0, mix(3, up + 1.4, ease("out", k * 1.2)), 2)), lens(s, 74, 1.35)
	end)
	if not s.beat(rise + (if calm then 0.3 else 0.2)) then
		return
	end

	-- 5  a king crab in the skull of the last dragon, and a very small you between the horns
	s.act("shock", 0.2)
	s.quiet("rumble")
	for i = 0, 2 do
		s.after(i * 0.5, function()
			s.sound("thud", 1.2, 0.5)
			s.shake(0.8, 0.25)
		end)
	end
	portrait(s, if calm then 2.8 else 1.7, { a = -0.5, b = 0.42, far = 1.24, farTo = 1.12, up = 0.05, upTo = 0.14, off = V(0, 1, 0) })
	if not s.beat(if calm then 2.1 else 1.6) then
		return
	end

	-- 6  and it breathes out
	local jet = fireJet(s, function()
		return (s.cf * CFrame.new(0, -L * 0.05, -L * 0.3)).Position
	end, function()
		return at(24, 19, -24)
	end)
	s.act("hold", 0.2)
	s.sound("riser", 0.9, 1.3)
	s.after(0.35, function()
		for _, tongue in jet do
			tongue.reach(if calm then 0.8 else 0.35, 1, "smooth")
		end
		s.quiet("riser")
		s.sound("boom", 1.2, 0.7)
		s.sound("roar", 1.2, 0.55)
		s.sound("starship", 0.8, 1.3)
		s.shake(1.6, 1.4)
		s.kick(8, 0.8)
		s.marks(0.9, { from = 31, both = true, quiet = true, colors = { rgb(214, 160, 80), rgb(206, 100, 40), rgb(180, 60, 34) } })
		s.tint(rgb(255, 176, 110), 0.3, 0.3)
	end)
	s.tick(function(_, t)
		if #jet > 0 and s.path and t % 0.16 < 0.02 then
			s.puff(at(18, 14, -17), 5, { color = rgb(255, 196, 96), color2 = rgb(190, 50, 30), size = 1.4, speed = 16, pull = -8, reach = 7 })
		end
	end)
	s.cam(if calm then 2.4 else 2, { from = at(-7, 4, -18), to = at(-9.5, 4.6, -19), look = at(4, 12.4, -4), fit = false, fov = lens(s, 78, 1.25) })
	if not s.beat(if calm then 1.75 else 1.55) then
		return
	end
	for _, tongue in jet do
		tongue.stop()
	end
	table.clear(jet)
	s.quiet("starship")
	s.tint(nil, 0, 0.5)

	-- 7  quiet again. In the jaws sits the king himself, and he would like his sword back
	s.act("stand", 0.4)
	s.lights(1.9, 1.5, 1, 0.3)
	local face = (s.cf * CFrame.new(0, -L * 0.18, -L * 0.2)).Position
	s.sound("click", 0.8, 0.6)
	s.cam(if calm then 1.6 else 1.05, { from = face + V(3.4, 0.4, -14.5), to = face + V(1.4, 0, -11.5), look = face, fov = 46 })
	s.after(0.5, function()
		s.twinkle(s.show.fish.eye() + V(0, 0, -0.8), 3)
		s.sound("chime", 0.7, 1.2)
	end)
	if not s.beat(if calm then 1.3 else 1.05) then
		return
	end
	s.marksOff()
	s.calmSea(1.5)
	-- (it stands next to you now)
	sword.place(CFrame.new(at(3.6, s.top - 0.6, s.R)) * CFrame.Angles(0, 0, -0.1))
	sword.show()
	s.sound("thud", 0.7, 1.2)
	s.beat(1.5)
end

---------------------------------------------------------------------------
-- Day and Night Koi: the sky is a wheel
---------------------------------------------------------------------------
local HUB = V(0, 15, 46) -- the middle of the sky
-- a koi of a few blocks, its nose to the left. b body, l light, f fin, e eye, s spot
local KOI = {
	{ 0, 0, 0, 6, 2.6, 1.6, "b" }, { 3.7, -0.1, 0, 2, 2, 1.4, "l" }, { -3.7, 0.1, 0, 1.7, 1.4, 1, "b" },
	{ -5.3, 1.2, 0, 2.2, 1.3, 0.6, "f" }, { -5.3, -1, 0, 2.2, 1.3, 0.6, "f" }, { 0.4, 1.8, 0, 3, 1.1, 0.5, "f" }, { 3.8, 0.4, 0, 0.7, 0.7, 1.6, "e" }, { 0.8, 0.5, 0, 1.9, 1.3, 1.75, "s" },
	-- (from here on not on slow phones)
	{ -1.9, -0.4, 0, 1.3, 1.1, 1.75, "s" }, { 1, -1.6, 0, 1.6, 1.3, 2, "f" }, { -6.6, 2, 0, 1.1, 1, 0.5, "f" }, { -6.6, -1.8, 0, 1.1, 1, 0.5, "f" },
}

-- half a sky with half a sun (or half a moon) in the middle of the wheel; side 1 = left
local function halfSky(s: Scene, side: number): any
	local day = side > 0
	local list: { any } = {}
	local function add(x: number, y: number, z: number, w: number, h: number, d: number, color: Color3, flat: boolean?)
		table.insert(list, { x * side, y, z, w, h, d, color, not flat })
	end
	-- (neon draws brighter: these are the deep tones of a sky; the night does not glow)
	add(58, 0, 1, 116, 232, 1, if day then rgb(92, 142, 164) else rgb(24, 26, 70), not day)
	local disc = if day then { rgb(182, 140, 48), rgb(188, 160, 88) } else { rgb(128, 134, 160), rgb(156, 160, 178) }
	for i, w in { { 9, 9 }, { 7.4, 14 }, { 4.6, 18 } } do
		add(w[1] / 2, 0, 0.1 - i * 0.05, w[1], w[2], 1, disc[1])
	end
	if day then
		add(3, 0, -0.6, 6, 11, 1, disc[2])
		for i = -1, 1 do -- its rays
			add(13.4 - math.abs(i) * 2.4, i * 10.4, -0.2, if i == 0 then 5 else 3, if i == 0 then 3 else 3, 0.8, disc[1])
		end
		for _, c in if s.low then { { 40, 17, 1 } } else { { 34, 21, 1 }, { 58, -3, 1.4 }, { 30, -22, 0.9 }, { 62, 34, 1.1 } } do
			add(c[1], c[2], -0.3, 17 * c[3], 3.6 * c[3], 0.8, rgb(158, 160, 164))
			add(c[1] - 1.5, c[2] + 2.8 * c[3], -0.35, 9 * c[3], 3.4 * c[3], 0.8, rgb(164, 166, 168))
		end
	else
		for _, c in { { 4.4, 3.6, 2.4 }, { 2, -4, 3 }, { 6, -1.6, 1.4 } } do -- craters
			add(c[1], c[2], -0.6, c[3], c[3], 0.6, rgb(98, 104, 134))
		end
		for i = 1, if s.low then 5 else 14 do
			local size = 0.8 + (i * 0.37) % 1.1
			add(17 + (i * 17.3) % 60, ((i * 23.7) % 84) - 40, -0.3, size, size, 0.6, if i % 3 == 0 then rgb(176, 150, 96) else PEARL)
		end
	end
	return s.voxels(list, { hidden = true })
end

local function koi(s: Scene)
	local at, calm = s.at, s.calm
	local hub = at(HUB.X, HUB.Y, HUB.Z)
	local sky = { halfSky(s, 1), halfSky(s, -1) }
	local fish = {}
	for i = 1, 2 do
		local art = if s.low then table.move(KOI, 1, 8, 1, {}) else KOI
		fish[i] = s.voxels(art, {
			hidden = true,
			key = if i == 1 then { b = rgb(255, 246, 226), l = rgb(255, 214, 112), f = rgb(255, 178, 62), e = rgb(40, 28, 30), s = rgb(250, 146, 52) } else { b = rgb(44, 52, 132), l = rgb(70, 84, 178), f = rgb(196, 208, 236), e = rgb(240, 244, 255), s = rgb(24, 28, 78) },
		})
	end
	local GOLD, BLUE = rgb(255, 206, 96), rgb(150, 170, 240)
	local angle, speed, drop = 0, 0, { 170, 170 }
	s.tick(function(dt)
		angle += speed * dt
		for i, half in sky do
			half.place((CFrame.new(hub) - V(0, drop[i], 0)) * CFrame.Angles(0, 0, angle))
		end
	end)

	-- 1  grey dawn. A golden koi jumps out of the sea on the left and pulls the day up behind it
	begin(s, 0.5)
	s.cam(3, { from = at(0, 9, -33), to = at(0, 8.4, -29), look = at(0, 12.5, 24), fov = 62 })
	local pull = if calm then 1.5 else 1
	local function lift(i: number)
		local side = if i == 1 then 1 else -1
		sky[i].show()
		fish[i].show()
		fish[i].scale(2.6)
		s.sound("splash", 0.9, if i == 1 then 1.1 else 0.8)
		s.sound("whoosh", 0.8, if i == 1 then 1 else 0.6)
		s.over(pull, function(k)
			local e = smooth(k)
			drop[i] = mix(140, 0, e)
			-- it swims at the edge of the sky, up and over
			local function way(q: number): Vector3
				return at(side * mix(48, 14, q), mix(-10, 62, q), 40)
			end
			local p = way(e)
			fish[i].place(heading(p, way(e + 0.02) - p))
			if k > 0.05 and k < 0.8 and math.floor(k * 20) % 2 == 0 then
				s.puff(p, 6, { color = if i == 1 then GOLD else BLUE, size = 1.6, speed = 14, pull = 14, reach = 6 })
			end
		end, function()
			fish[i].hide()
			s.sound("chime", 0.9, if i == 1 then 1.2 else 0.7)
		end)
	end
	s.after(0.4, function()
		lift(1)
	end)
	s.after(0.4 + pull * 0.95, function()
		lift(2)
	end)
	if not s.beat(0.4 + pull * 2 + 0.1) then
		return
	end

	-- 2  quiet. Good morning on the left, good night on the right, and you exactly on the line
	for i = 1, 60 do
		if i ~= 1 and i ~= 31 then
			s.mark(i, if i > 31 then tone(GOLD) else tone(BLUE))
		end
	end
	s.sound("tick", 1, 0.8)
	s.after(0.55, function()
		s.face(at(40, 0, 8))
		s.sound("tick", 0.8, 1.2)
	end)
	s.after(1.05, function()
		s.face(at(-40, 0, 8))
		s.sound("tick", 0.8, 0.7)
	end)
	s.cam(1.7, { from = at(0, 6.4, 5), to = at(0, 6.2, 8), look = at(0, 6.4, 24), fov = 52 })
	if not s.beat(if calm then 2 else 1.6) then
		return
	end

	-- 3  they chase each other round you, and the whole sky begins to turn
	s.stand()
	local spin = if calm then 2.2 else 2.6
	local run = 0
	local chase = true
	for i = 1, 2 do
		fish[i].show()
		fish[i].scale(1)
	end
	s.act("brace", 0.4)
	s.sound("starship", 0.8, 0.9)
	s.sound("riser", 0.8, 0.6)
	s.over(spin, function(k)
		speed = mix(0, if calm then 0.5 else 4.6, k * k)
	end)
	local glow = 0
	s.tick(function(dt, t)
		if not chase then
			return
		end
		run += (if calm then 1.6 else 2.4 + math.abs(speed)) * dt
		for i = 1, 2 do
			local a = run + (i - 1) * math.pi
			local function way(q: number): Vector3
				return s.round(q, 15, 6.8 + 2.6 * math.cos(q))
			end
			fish[i].place(heading(way(a), way(a + 0.05) - way(a)))
			if t > glow then
				s.puff(way(a - 0.35), 5, { kind = "spark", color = if i == 1 then GOLD else BLUE, size = 1.3, speed = 3, pull = 0, life = 0.8 })
			end
		end
		if t > glow then
			glow = t + 0.06
		end
	end)
	s.cam(spin, { from = at(0, 5, -25), to = at(0, 5.6, -32), look = at(0, 12, 24), fov = 74, fovTo = 66 })
	if not s.beat(spin) then
		return
	end

	-- 4  over your head they bite each other's tails, and the ring is closed
	chase = false
	s.quiet("starship")
	s.quiet("riser")
	fish[1].hide()
	fish[2].hide()
	s.sound("reveal", 1.1)
	s.sound("impact", 0.7, 1.3)
	s.flash(rgb(255, 236, 190), 0.5, 0.4)
	s.wave({ at = at(0, 13, 6), color = tone(GOLD), from = 4, to = 60, seconds = 0.9 })
	s.puff(at(0, 13, 6), 70, { kind = "spark", color = GOLD, color2 = BLUE, size = 2, speed = 30, pull = 0, reach = 8 })
	s.lights(1.5, 1.4, 1, 0.1)
	s.act("hold", 0.3)
	s.over(1, function(k)
		speed = mix(if calm then 0.5 else 4.6, -0.35, ease("out", k))
	end)
	local whirl, fast = 0, -0.9
	local middle = at(0, 13.5, 6)
	s.swim(function(t, dt)
		whirl += fast * dt
		return CFrame.lookAt(middle + V(0, math.sin(t * 1.6) * 0.3, 0), middle + V(0, 0, -30)) * CFrame.Angles(0, 0, whirl), 3, 0
	end)
	portrait(s, if calm then 3 else 2.1, { a = -0.32, b = 0.2, far = 1.7, farTo = 1.28, up = -0.2, upTo = -0.05, off = V(0, -0.4, 0) })
	if not s.beat(if calm then 2.9 else 2) then
		return
	end

	-- 5  the little ball between them: half a sun, half a moon
	if not calm then
		s.sound("heartbeat", 1.1, 0.8)
		s.cam(0.9, { from = middle + V(1, 0.4, -13), to = middle + V(0, 0, -8), look = middle, fov = 46 })
		s.after(0.4, function()
			s.twinkle(middle + V(0.6, 0.8, -2), 4)
			s.sound("chime", 0.8, 1.5)
		end)
		if not s.beat(0.9) then
			return
		end
	end

	-- 6  round and round, smaller and smaller, and the wheel stops at night
	local size, spun = s.length, fast
	s.over(1, function(k)
		fast = mix(spun, -11, k)
		s.resize(mix(size, 0.8, ease("in", k)))
	end, function()
		s.hideFish()
		s.puff(middle, 40, { kind = "spark", color = GOLD, color2 = BLUE, size = 1.6, speed = 18, pull = 10 })
		s.sound("chime", 1, 1.8)
	end)
	s.over(1.1, function(k)
		drop[1] = 170 * ease("in", k)
		drop[2] = 170 * ease("in", math.max(0, k * 1.2 - 0.2))
	end)
	speed = 0
	s.over(0.5, function(k)
		angle *= 1 - k * 0.15
	end)
	s.sky("night", 0.8)
	s.marksOff()
	s.sound("whoosh", 0.9, 0.6)
	s.cam(1.15, { from = at(0, 5.5, -32), look = at(0, 12.5, 14), fov = 64 })
	if not s.beat(1.15) then
		return
	end
	for _, half in sky do
		half.stop()
	end
	s.resize(s.studs)
	s.calmSea(1.5)
	s.beat(1.5)
end

---------------------------------------------------------------------------
-- Under-the-Bed Monster: your lost sock
---------------------------------------------------------------------------
-- the bed, its foot end to the sea side; you lie in it with your feet out
local BED = {
	{ 0, 5, -1.9, 8.4, 1.2, 8, rgb(236, 232, 224) }, -- mattress
	{ 0, 4.2, -5.7, 9.2, 1.3, 0.8, rgb(132, 86, 52) },
	{ 4.7, 4.2, -1.8, 0.8, 1.3, 8, rgb(116, 74, 46) },
	{ -4.7, 4.2, -1.8, 0.8, 1.3, 8, rgb(116, 74, 46) },
	{ 4.7, 3.6, -5.7, 1.2, 7.2, 1.2, rgb(150, 98, 60) },
	{ -4.7, 3.6, -5.7, 1.2, 7.2, 1.2, rgb(150, 98, 60) },
	{ 4.7, 5, 2.2, 1.2, 10, 1.2, rgb(150, 98, 60) },
	{ -4.7, 5, 2.2, 1.2, 10, 1.2, rgb(150, 98, 60) },
	{ 0, 7, 2.4, 8.4, 4.4, 0.6, rgb(116, 74, 46) },
	{ 0, 6.4, -3.6, 8.8, 1.7, 3, rgb(112, 170, 196) }, -- the quilt
	{ 0, 1.9, -1.6, 8.6, 3.6, 0.5, rgb(18, 12, 34) }, -- the dark under it
	{ 0, 5.9, -1, 5, 0.8, 2.2, rgb(250, 248, 240) }, -- the pillow
	-- (from here on not on slow phones)
	{ 2.3, 6.5, -3.6, 2, 1.62, 3.1, rgb(240, 158, 178) },
	{ -2.3, 6.5, -3.6, 2, 1.62, 3.1, rgb(250, 214, 122) },
	{ 4.7, 7.8, -5.7, 1.5, 0.5, 1.5, rgb(240, 190, 84) },
	{ -4.7, 7.8, -5.7, 1.5, 0.5, 1.5, rgb(240, 190, 84) },
	{ 4.7, 10.6, 2.2, 1.5, 0.5, 1.5, rgb(240, 190, 84) },
	{ -4.7, 10.6, 2.2, 1.5, 0.5, 1.5, rgb(240, 190, 84) },
}
-- what else got lost under beds: a ball, a hat, a toy boat, a book
local LOST = {
	{ { 0, 0, 0, 2.4, 2.4, 2.4, rgb(236, 84, 84) }, { 0, 0, 0, 2.5, 0.7, 2.5, rgb(250, 246, 236) } },
	{ { 0, -0.6, 0, 3.2, 0.4, 3.2, rgb(70, 130, 200) }, { 0, 0.3, 0, 1.9, 1.5, 1.9, rgb(90, 156, 224) }, { 0, -0.1, 0, 2, 0.4, 2, rgb(255, 214, 110) } },
	{ { 0, -0.6, 0, 3.2, 1, 1.4, rgb(150, 92, 56) }, { 0.3, 0.8, 0, 0.3, 2, 0.3, rgb(116, 74, 46) }, { -0.4, 0.9, 0, 1.2, 1.4, 0.2, rgb(250, 246, 236) } },
	{ { 0, 0, 0, 1.8, 2.5, 0.8, rgb(96, 176, 116) }, { 0.15, 0, 0, 1.7, 2.2, 0.5, rgb(250, 246, 236) } },
}
local SOCK = { { 0, 0, 0, 1, 1.5, 0.8, rgb(232, 74, 82) }, { 0, 0.35, 0, 1.06, 0.4, 0.86, rgb(250, 246, 236) }, { 0, 1, 0, 1.1, 0.6, 0.9, rgb(250, 246, 236) }, { 0.5, -0.9, 0, 1.9, 0.8, 0.8, rgb(232, 74, 82) } }
local FUR, FUR2, PAW = rgb(112, 88, 204), rgb(86, 66, 170), rgb(246, 170, 206)

-- the sign: a round rug under the bed
local function rug(g: any, c: any)
	g.span(0, 0.5)
	g.circle(17.4, 18, 1.8, c.cool)
	g.span(0.2, 0.7)
	g.circle(14.4, 16, 1.2, c.hot)
	g.span(0.5, 1)
	g.circle(11.8, 14, 0.8, c.main)
	return {}
end

local function bedMonster(s: Scene)
	local at, calm = s.at, s.calm
	local bedAt = at(0, 1.2, 1)
	local bed = s.voxels(if s.low then table.move(BED, 1, 12, 1, {}) else BED, { at = CFrame.new(bedAt) })
	local sock = s.voxels(SOCK, { hidden = true, cell = 0.95 })
	-- two eyes in the dark. They look, they blink
	local eyes = s.voxels({ { 1.8, 0, 0, 2, 2, 0.4, rgb(255, 214, 90), true }, { -1.8, 0, 0, 2, 2, 0.4, rgb(255, 214, 90), true }, { 1.5, 0, -0.3, 0.8, 1, 0.3, rgb(24, 16, 40) }, { -1.5, 0, -0.3, 0.8, 1, 0.3, rgb(24, 16, 40) }, { 0, -1.5, 0, 2.6, 0.35, 0.3, rgb(236, 230, 220) } }, { hidden = true })
	local lamp = s.voxels({ { 0, 0.6, 0, 1.6, 1.2, 1.6, rgb(255, 214, 120), true }, { 0, -0.4, 0, 0.6, 1, 0.6, rgb(240, 190, 84) } }, { at = CFrame.new(bedAt + V(4.7, 9.2, -5.7)) })
	-- one arm that comes out from under the bed
	local foot = bedAt + V(-0.7, 6.4, -7.6)
	local reachTo = foot + V(-2.6, -0.6, -1.6)
	local paw = s.voxels({ { 0, 0, 0, 2.2, 1.4, 2, PAW }, { 0.8, 0.8, -0.5, 0.6, 0.7, 0.7, FUR }, { 0, 0.9, -0.5, 0.6, 0.7, 0.7, FUR }, { -0.8, 0.8, -0.5, 0.6, 0.7, 0.7, FUR } }, { hidden = true })
	local arm = s.chain({ count = 13, width = 1.8, tip = 0.8, grow = 0, colors = { FUR, FUR2 }, curve = function(k, t)
		local a, b = bedAt + V(-2, 1, -3), bedAt + V(-9.5, 1, -9)
		local p = CatchKit.bezier({ a, b, reachTo }, k)
		return s.dry(p + V(math.sin(t * 2 + k * 5) * 0.3, math.cos(t * 1.6 + k * 4) * 0.25, 0) * k)
	end })
	-- and four as high as houses (two on slow phones)
	local big = {}
	local SPOTS = if s.low then { { 1.05, 30 }, { -1.05, 30 } } else { { 1.05, 30 }, { -1.05, 30 }, { 2, 25 }, { -2, 25 } }
	local bend = 0 -- 0 = they tower over you, 1 = they hold you
	for i, q in SPOTS do
		big[i] = s.chain({ count = 11, width = 3.6, tip = 0.85, grow = 0, colors = { shade(FUR2, -0.62), shade(FUR2, -0.74) }, curve = function(k, t)
			local side = math.sign(q[1])
			local root = s.round(-q[1], 17, -1)
			local top = root + V(side * 5, q[2] * 0.95, 0)
			local tip = root * V(0.45, 0, 0.6) + at(0, 0, 0) * V(0.55, 0, 0.4) + V(0, q[2] * 0.62, -2)
			local hug = at(side * mix(17, 6.4, k), 3 + math.sin(k * 2.6) * 6.5, mix(root.Z - at(0, 0, 0).Z, if i > 2 then -8 else -3, k))
			local p = CatchKit.bezier({ root, top, tip }, k)
			return p:Lerp(hug, bend) + V(math.sin(t * 1.4 + i + k * 3) * 0.7 * k, 0, 0)
		end })
	end
	-- in bed, on your back, your head on the pillow
	local function lie()
		s.show.actor.place(CFrame.fromMatrix(bedAt + V(0, 6.2, -6.6), Vector3.xAxis, Vector3.zAxis, -UP))
	end

	s.tick(function(_, t)
		if arm.grow > 0.05 and not arm.dead then
			paw.show()
			paw.place(CFrame.new(arm.curve(arm.grow, t) + V(0, 0.4, 0)))
		end
	end)
	local lost = {}
	if not s.low then
		for i, art in LOST do
			lost[i] = s.voxels(art, { hidden = true })
		end
		s.tick(function(_, t)
			for i, thing in lost do
				if not big[i].dead then
					thing.place(CFrame.new(big[i].curve(big[i].grow, t) - V(0, 2.6, 0)) * CFrame.Angles(0, t * 0.8 + i, 0))
				end
			end
		end)
	end

	-- 1  the last lamp is on. You sleep. One foot has no sock
	s.hideFish()
	lie()
	s.act("stand", 0)
	s.open(0.6)
	s.lights(0.8, 0.7, 0.6, 0)
	s.tint(rgb(255, 214, 160), 0.2, 0)
	s.draw(1)
	s.sound("bubble", 0.4, 0.5)
	s.cam(if calm then 2.2 else 1.8, { from = at(-12, 11, -21), to = at(-7.5, 9.5, -17.5), look = at(0, 6, -1), fov = 56 })
	if not s.beat(if calm then 2 else 1.6) then
		return
	end

	-- 2  click. Dark. And under the bed somebody is awake
	s.sound("click", 1.2, 0.7)
	lamp.color(rgb(70, 62, 74))
	s.lights(0.12, 0.25, 0.2, 0.05)
	s.tint(rgb(120, 130, 220), 0.45, 0.1)
	eyes.place(CFrame.new(bedAt + V(0, 1.7, -5)))
	s.cam(1.5, { from = at(1.5, 4.2, -18), to = at(0.6, 3.4, -13.5), look = at(0, 3.8, -3), fov = 50 })
	s.after(0.6, function()
		eyes.show()
		s.sound("heartbeat", 1.2, 0.7)
	end)
	for _, t in { 1, 1.25 } do
		s.after(t, function()
			eyes.hide()
		end)
		s.after(t + 0.1, function()
			eyes.show()
			s.sound("tick", 0.5, 0.6)
		end)
	end
	if not s.beat(if calm then 1.6 else 1.5) then
		return
	end

	-- 3  a big soft arm, very slowly, to your foot...
	arm.reach(if calm then 1.7 else 1.45, 1, "smooth")
	s.beats("heartbeat", 3, 0.48, 1, 0.85, 0.06)
	s.cam(if calm then 2.2 else 1.9, { from = at(5, 9, -20), to = at(3, 9.6, -18), look = foot + V(-2.5, -2.4, 0), lookTo = foot + V(-1, -0.4, 0), fov = 56, fovTo = 46, sway = 1 })
	if not s.beat(if calm then 1.7 else 1.6) then
		return
	end
	-- quiet. It taps you... it has something for you
	s.sound("click", 0.7, 1.3)
	sock.place(CFrame.new(reachTo + V(0, 0.9, 0)) * CFrame.Angles(0, 0.3, 0))
	sock.show()
	sock.move(0.3, sock.cf + V(0, 1.7, 0), "back")
	s.after(0.25, function()
		s.twinkle(sock.cf.Position + V(0, 0.4, -0.8), 3)
		s.sound("chime", 1, 1.4)
	end)
	s.cam(1.2, { from = at(1.5, 9.4, -18), to = at(0.6, 9.2, -16.5), look = reachTo + V(1.2, 1.2, 0), fov = 44 })
	if not s.beat(if calm then 1.5 else 1.15) then
		return
	end

	-- 4  you sit up... and see the rest of it
	s.stand()
	s.show.actor.place(CFrame.lookAt(bedAt + V(0, 6.9, -2), bedAt + V(0, 6.9, -30)))
	s.act("shock", 0)
	eyes.hide()
	arm.stop()
	paw.stop()
	sock.hide()
	for _, a in big do
		a.reach(if calm then 1 else 0.6, 1, "back")
	end
	s.sound("rumble", 0.9, 0.8)
	s.sound("roar", 0.6, 0.5)
	s.shake(1.2, 0.9)
	for i = -1, 1, 2 do
		s.splash(at(i * 15, 0.6, -4), 6)
	end
	s.cam(1.3, { from = at(0, 5, -27), to = at(0, 4, -31), look = at(0, 14, 2), fov = 72 })
	if not s.beat(if calm then 1.45 else 1.25) then
		return
	end

	-- 5  click: the lamp. And it is only... big, and soft, and a bit shy
	s.sound("click", 1.4, 1.1)
	s.sound("reveal", 0.9, 1.1)
	s.quiet("rumble")
	bed.stop()
	lamp.stop()
	eyes.stop()
	for _, thing in lost do
		thing.show()
	end
	s.hideYou()
	for _, a in big do
		for i, l in a.links do
			l.p.Color = if i >= #a.links - 1 then PAW elseif i % 2 == 0 then FUR else FUR2
		end
	end
	s.lights(1.8, 1.3, 1, 0.05)
	s.tint(rgb(255, 222, 170), 0.18, 0.1)
	s.flash(rgb(255, 232, 180), 0.45, 0.35)
	s.weather("motes", { much = 1.5, color = rgb(255, 230, 150), color2 = rgb(246, 170, 206) })
	local mid = at(0, 8.4, 0)
	s.float(CFrame.lookAt(mid, mid + V(0, 0, -30)), 2.6, 0.3)
	portrait(s, if calm then 3 else 2.2, { a = 0.3, b = -0.12, far = 2.2, farTo = 1.35, up = 0.02, upTo = 0.16, off = V(0, if calm then 1.5 else 2.2, 0), fov = 56 })
	if not s.beat(if calm then 2.4 else 2) then
		return
	end

	-- 6  a hug, for you and the bed at the same time
	s.show.actor.place(CFrame.new(mid + V(0.4, s.length * 0.17, -s.length * 0.12)))
	s.act("hold", 0.2)
	s.over(if calm then 1.1 else 0.6, function(k)
		bend = ease("back", k)
	end)
	for _, thing in lost do
		thing.stop()
	end
	s.sound("levelUp", 0.7, 0.9)
	s.sound("thud", 0.6, 0.6)
	s.puff(mid + V(0, 2, -4), 30, { kind = "spark", color = rgb(255, 224, 122), color2 = PAW, size = 1.6, speed = 14, pull = 0 })
	s.cam(1.5, { from = at(3, 7, -27), to = at(0, 6.4, -22), look = at(0, 8.2, 0), fov = 56 })
	if not s.beat(if calm then 1.5 else 1.35) then
		return
	end
	for _, a in big do
		a.stop()
	end
	s.calmSea(1.5)
	sock.place(CFrame.new(at(2.9, s.top + 1.5, s.R - 0.5)) * CFrame.Angles(0, 0.3, 0))
	sock.show()
	s.beat(1.5)
end

---------------------------------------------------------------------------
-- Lighthouse Angler: the light that looks back
---------------------------------------------------------------------------
local ROWBOAT = {
	{ 0, 0.4, 0, 7, 0.8, 2.6, rgb(150, 92, 56) },
	{ 0, 1.1, -1.5, 8, 1, 0.5, rgb(206, 74, 62) },
	{ 0, 1.1, 1.5, 8, 1, 0.5, rgb(206, 74, 62) },
	{ 4.1, 1.2, 0, 0.7, 1.2, 2.4, rgb(236, 226, 206) },
	{ -4.1, 1.1, 0, 0.7, 1, 2.6, rgb(236, 226, 206) },
	{ -1.6, 1, 0, 1, 0.4, 2.8, rgb(178, 118, 74) },
}
-- the lighthouse; its foot is the end of the neck
local TOWER = {
	{ 0, 1, 0, 3.8, 2, 3.8, rgb(238, 232, 222) }, { 0, 3, 0, 3.5, 2, 3.5, rgb(222, 68, 58) }, { 0, 5, 0, 3.2, 2, 3.2, rgb(238, 232, 222) }, { 0, 7, 0, 2.9, 2, 2.9, rgb(222, 68, 58) },
	{ 0, 8.3, 0, 4.4, 0.6, 4.4, rgb(40, 52, 76) }, { 0, 9.6, 0, 2.3, 2, 2.3, rgb(255, 224, 140), true }, { 0, 10.9, 0, 3.4, 0.7, 3.4, rgb(222, 68, 58) }, { 0, 11.6, 0, 1.8, 0.8, 1.8, rgb(180, 48, 44) },
	{ 0, 1, -1.8, 1.2, 1.8, 0.4, rgb(96, 62, 44) },
}

-- a lot of little fish that hop along the road of light, all the way home
local function littleFish(s: Scene): any
	local school = { list = {}, on = false }
	local tones = { rgb(255, 170, 70), rgb(120, 210, 220), rgb(246, 130, 150), rgb(250, 226, 130) }
	for i = 1, if s.low then 9 else 34 do
		table.insert(s.jobs, function()
			local c = tones[i % 4 + 1]
			local body, tail = s.take(V(0.9, 1.2, 2), c), s.take(V(0.5, 1.4, 0.9), shade(c, -0.25))
			if body and tail then
				table.insert(school.list, { body = body, tail = tail, x = ((i * 0.618) % 1 - 0.5), z = (i * 0.383) % 1, hop = (i * 0.29) % 1, v = 0.85 + (i * 0.17) % 0.4 })
			end
		end)
	end
	local parts: { BasePart }, places: { CFrame } = {}, {}
	s.tick(function(_, t)
		if not school.on then
			return
		end
		for i, f in school.list do
			local z = (f.z + t * 0.16 * f.v) % 1
			local q = (t * 0.9 * f.v + f.hop) % 1
			local wide = mix(14, 11, z)
			local pos = s.at(f.x * wide + mix(-3, 0, z), 0.3 + math.sin(q * math.pi) * 3.2, mix(-18, 60, z))
			local cf = CFrame.lookAt(pos, pos + V(0, math.cos(q * math.pi) * 0.9, 1))
			parts[i * 2 - 1], places[i * 2 - 1] = f.body, cf
			parts[i * 2], places[i * 2] = f.tail, cf * CFrame.new(math.sin(t * 16 + i) * 0.2, 0, 1.35)
		end
		workspace:BulkMoveTo(parts, places, Enum.BulkMoveMode.FireCFrameChanged)
	end)
	return school
end

local function lighthouse(s: Scene)
	local at, calm = s.at, s.calm
	local L = s.studs
	local boat = s.voxels(ROWBOAT, { foot = true })
	local tower = s.voxels(TOWER, { at = CFrame.new(at(0, 6, 4)) })
	-- where the tower stands and how far it leans over: 0 = like any lighthouse, 1 = it looks at you
	local lean = 0
	local base = at(-2, 0.4, 6)
	local function neck(k: number): Vector3
		local straight = base + V(0, 6 * k, 0)
		local bent = CatchKit.bezier({ base, base + V(-3.7, 19.2, 2.4), base + V(0, 14.6, -3) }, k)
		return straight:Lerp(bent, lean)
	end
	local stalk = s.chain({ count = 10, width = 3.4, tip = 0.95, colors = { rgb(112, 122, 138), rgb(92, 102, 120) }, curve = neck })
	local rock = s.voxels({ { 0, 0.6, 0, 8, 1.4, 7, rgb(92, 102, 120) }, { 0.4, 1.5, 0.2, 6, 0.8, 5, rgb(104, 160, 76) }, { -3.6, 0.5, -2, 3, 1, 3, rgb(112, 122, 138) } }, { at = CFrame.new(base) })
	local you, way = at(13, 0, -12), at(4.6, 0, -6.5)
	local boatAt, bow = you, V(-1, 0, 0.55)
	local afloat = true
	-- the light: turning round, or on you
	local beam = s.ray(base, base + UP, { color = rgb(255, 232, 160), width = 1.6, width2 = 11, alpha = 0.35 })
	local gaze = s.ray(base, base + UP, { color = rgb(255, 232, 160), width = 1.8, width2 = 5, alpha = 1 }) -- (when it looks at you)
	local turn, aim = 1.2, 0
	local lamp: Vector3 = base
	s.tick(function(dt, t)
		if afloat then
			local bob = CFrame.new(boatAt + V(0, 0.35 + math.sin(t * 1.8) * 0.2, 0)) * CFrame.Angles(math.sin(t * 1.3) * 0.05, 0, 0)
			local cf = bob * heading(Vector3.zero, bow)
			boat.place(cf)
			s.show.actor.place(CFrame.lookAt(cf.Position + V(0, 0.95, 0), cf.Position + V(0, 0.95, 0) + bow))
		end
		if tower.hidden or tower.dead then
			return
		end
		local foot, before = neck(1), neck(0.92)
		local axis = (foot - before).Unit
		local up = UP:Lerp(axis, lean).Unit
		local side = Vector3.xAxis
		local cf = CFrame.fromMatrix(foot - up * 0.6, (side - up * side:Dot(up)).Unit, up)
		tower.place(cf)
		lamp = (cf * CFrame.new(0, 9.6, 0)).Position
		turn += dt * (if calm then 1.1 else 1.9) * (1 - aim)
		local round = V(math.sin(turn), -0.1, -math.cos(turn)) * 60
		beam.set(lamp, lamp + round)
		gaze.set(lamp, s.head() - UP)
	end)

	-- 1  fog, fog, fog, and one light that goes round. You row to it: there you are safe
	s.hideFish()
	s.act("reel", 0)
	s.lights(0.8, 0.9, 1, 0)
	s.tint(rgb(190, 206, 220), 0.4, 0)
	s.open(0.6)
	local fogOn = true
	local fogAt = 0
	s.tick(function(_, t)
		if fogOn and t > fogAt then
			fogAt = t + 0.18
			local a = t * 2.4
			s.puff(at(math.sin(a * 3) * 18, 3, 4 + math.cos(a * 2) * 12), 4, { kind = "smoke", color = rgb(196, 208, 220), color2 = rgb(150, 164, 184), size = 9, speed = 3, pull = 0, life = 2.6, reach = 16 })
		end
	end)
	s.sound("starship", 0.4, 0.4) -- (a horn, far away)
	s.beats("splash", 3, 0.7, 0.35, 1.5)
	s.over(if calm then 3.4 else 2.7, function(k)
		boatAt = you:Lerp(way, smooth(k))
	end)
	s.cam(if calm then 2.4 else 1.9, { from = at(-6, 6.5, -28), to = at(-4, 5.6, -24), look = at(5, 5, -3), lookTo = at(2.4, 6.4, 0), fov = 60 })
	if not s.beat(if calm then 2 else 1.8) then
		return
	end

	-- 2  so tall, so quiet... and then it stops turning
	s.cam(if calm then 2.6 else 2.2, { from = at(-8, 3, -14.5), to = at(-9, 3.8, -14.5), look = at(1, 8.4, 0), lookTo = at(1.4, 9, -1), fit = false, fov = lens(s, 72, 1.35) })
	if not s.beat(0.75) then
		return
	end
	s.quiet("starship")
	s.sound("thud", 0.8, 0.6)
	s.over(0.5, function(k)
		aim = k
	end)
	beam.fade(1, 0.5)
	gaze.fade(0.35, 0.6)
	s.act("stand", 0.3)
	s.after(0.4, function()
		s.over(if calm then 1.2 else 0.9, function(k)
			lean = ease("back", k)
		end)
		s.sound("whoosh", 0.8, 0.5)
		s.sound("rumble", 0.5, 1.2)
	end)
	s.after(0.8, function()
		s.act("shock", 0.15)
	end)
	if not s.beat(if calm then 1.6 else 1.4) then
		return
	end

	-- 3  it looks at you. You look at it. Blink... blink
	s.quiet("rumble")
	for i, t in { 0.4, 0.72 } do
		s.after(t, function()
			gaze.fade(1, 0.02)
			s.sound("tick", 1, 0.8 + i * 0.2)
		end)
		s.after(t + 0.13, function()
			gaze.fade(0.35, 0.02)
		end)
	end
	s.cam(1.2, { from = at(-6.4, 7, -13.4), to = at(-5, 7, -12), look = at(3, 7.8, -4.6), fov = 56 })
	if not s.beat(if calm then 1.4 else 1.15) then
		return
	end

	-- 4  and the island gets up
	fogOn = false
	gaze.fade(1, 0.1)
	stalk.stop()
	tower.stop()
	rock.stop()
	-- the road of light on the water: long planks that shimmer
	local planks = {}
	for i = 1, if s.low then 5 else 11 do
		local z = mix(-17, 18, (i - 1) / (if s.low then 4 else 10))
		planks[i] = { math.sin(i * 2.4) * 1.6, 0.5, z, mix(13, 8, (i - 1) / 10) - (i % 3) * 1.6, 0.12, if s.low then 4.6 else 2, if i % 2 == 0 then rgb(255, 214, 120) else rgb(240, 180, 84), true }
	end
	local path = s.voxels(planks, { hidden = true, at = CFrame.new(at(0, 0.15, 0)) })
	local school = littleFish(s)
	s.tint(nil, 0, 0.6)
	s.lights(1.5, 1.6, 1, 0.3)
	s.sound("boom", 1, 0.6)
	s.sound("splash", 1.3, 0.6)
	s.sound("rumble", 1.1, 0.7)
	s.shake(2, 1.4)
	local up = L * 0.36
	local rise = if calm then 1.8 else 1.2
	local side = V(0.94, 0, -0.34).Unit -- where its nose points
	local mid = at(-1, 0, 7)
	s.swim(function(t)
		local k = ease("out", t / rise)
		local pos = mid + V(0, mix(-L * 0.12, up, k) + math.sin(t * 1.2) * 0.35 * k, 0)
		return CFrame.lookAt(pos, pos + side) * CFrame.Angles(mix(0.14, 0, k), 0, 0), 2, 0
	end)
	s.splash(at(9, 0.6, 1), 8)
	s.splash(at(-9, 0.6, 5), 8)
	s.column(at(-12, 0.6, 9), 12, 3, 1.1)
	s.column(at(13, 0.6, 9), 10, 3, 1)
	s.wave({ color = s.colors.cool, to = 80, seconds = 1.2, width = 3 })
	boatAt, bow = at(-14, 0, -5), V(0.8, 0, 0.7)
	s.shot(rise + 0.4, function(_, k)
		local e = smooth(k)
		return CFrame.lookAt(at(mix(3, -1, e), 3.8 - e, -14 - 5 * e), at(0.5, mix(4, up + 0.5, ease("out", k * 1.3)), 2)), lens(s, 80, 1.35)
	end)
	if not s.beat(rise + 0.25) then
		return
	end

	-- 5  so old that an island grew on it, and it smiles
	s.quiet("rumble")
	s.sound("chime", 0.8, 0.7)
	s.puff(mid + V(0, 2, -8), 20, { color = rgb(214, 232, 240), size = 0.8, speed = 9 })
	portrait(s, if calm then 2.8 else 1.9, { a = 0.45, b = 0.05, far = 1.36, farTo = 1.18, up = 0, upTo = 0.16, off = V(1, 0, 0) })
	if not s.beat(if calm then 2.2 else 1.8) then
		return
	end

	-- 6  then it lights the way home, for you and for a hundred little fish
	boatAt, bow = at(1, 0, -10), V(-0.1, 0, 1)
	s.act("hold", 0.4)
	s.over(3, function(k)
		boatAt = at(mix(0, -0.6, k), 0, mix(-9, 13, k))
	end)
	local spot = at(-14.5, L * 0.33, 6)
	s.swim(function(t)
		local pos = spot + V(0, math.sin(t * 1.2) * 0.35, t * 0.5)
		return CFrame.lookAt(pos, pos + V(0.42, 0, 1)), 2.4, 0
	end)
	school.on = true
	path.show()
	local road = s.ray(base, base + UP, { color = rgb(255, 226, 140), width = 2, width2 = 16, alpha = 1 })
	road.fade(0.4, 0.4)
	s.tick(function(_, t)
		if s.cf and s.path then
			local light = (s.cf * CFrame.new(0, L * 0.375, -L * 0.43)).Position
			road.set(light, at(math.sin(t * 0.8) * 3, 3, 40))
		end
	end)
	s.marks(0.8, { from = 31, both = true, quiet = true, colors = { rgb(206, 176, 104), rgb(200, 150, 70), rgb(190, 128, 60) } })
	s.sound("reveal", 1)
	s.beats("bubble", 6, 0.35, 0.6, 1, 0.08)
	s.beats("chime", 4, 0.5, 0.5, 0.8, 0.14)
	s.cam(if calm then 3 else 2.5, { from = at(8, 7.5, -24), to = at(6, 10, -22), look = at(-4.5, 7, 12), fov = 72 })
	if not s.beat(if calm then 2.3 else 2.2) then
		return
	end
	afloat = false
	school.on = false
	for _, f in school.list do
		s.give(f.body)
		s.give(f.tail)
	end
	table.clear(school.list)
	boat.stop()
	path.stop()
	road.stop()
	s.marksOff()
	s.calmSea(1.5)
	-- one last look from far away: the light goes over you
	local bye = s.ray(at(30, 14, 60), at(30, 5, 20), { color = rgb(255, 226, 140), width = 1.5, width2 = 9, alpha = 0.5 })
	s.over(1.5, function(k)
		bye.set(at(34, 15, 62), at(mix(34, -30, smooth(k)), 4, 14))
	end)
	s.beat(1.5)
end

return {
	["Infinity Nautilus"] = {
		words = "YOU ARE IN THERE TOO...",
		sky = "dusk",
		length = 17,
		colors = { main = rgb(142, 104, 236), hot = rgb(255, 204, 100), cool = rgb(112, 206, 236), dark = rgb(22, 16, 52), pale = rgb(244, 238, 250) },
		sigil = shellSign,
		film = nautilus,
		calm = nautilus,
	},
	["Dragonskull King"] = {
		words = "PUT THE SWORD BACK...",
		sky = "golden",
		length = 23,
		colors = { main = rgb(222, 84, 52), hot = rgb(255, 182, 72), cool = rgb(188, 172, 140), dark = rgb(38, 16, 18), pale = rgb(240, 230, 204) },
		film = skullKing,
		calm = skullKing,
	},
	["Day and Night Koi"] = {
		words = "GOOD MORNING AND GOOD NIGHT...",
		sky = "dawn",
		length = 15,
		colors = { main = rgb(255, 184, 82), hot = rgb(255, 222, 140), cool = rgb(110, 130, 230), dark = rgb(20, 22, 58), pale = rgb(246, 240, 226) },
		film = koi,
		calm = koi,
	},
	["Under-the-Bed Monster"] = {
		words = "IT FOUND YOUR SOCK...",
		sky = "night",
		length = 16,
		colors = { main = rgb(134, 108, 230), hot = rgb(255, 214, 116), cool = rgb(236, 142, 186), dark = rgb(24, 18, 46), pale = rgb(250, 236, 240) },
		sigil = rug,
		film = bedMonster,
		calm = bedMonster,
	},
	["Lighthouse Angler"] = {
		words = "IT LIGHTS YOUR WAY HOME...",
		sky = "night",
		length = 23,
		colors = { main = rgb(232, 92, 72), hot = rgb(255, 222, 138), cool = rgb(96, 142, 172), dark = rgb(14, 26, 38), pale = rgb(238, 234, 222) },
		film = lighthouse,
		calm = lighthouse,
	},
}
