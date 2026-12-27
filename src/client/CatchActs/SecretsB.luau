-- Six Secret fish, six films (see client/CatchKit for the tools, client/RareCatch for who calls them).
--   Nessie             a grey morning, a blurry photo in the paper, and then somebody rises behind you
--   Sunken Sun Turtle  the longest night, and the sun comes up out of the ring on a shell
--   Phantom Megalodon  a ghost ship's bell calls it; lightning shows it; it swims right through you
--   Golden Kraken      it rains coins, golden arms make a crown round the ring, and the crown is for you
--   Big Bang Whale     everything falls into one dot, silence, and a new sky
--   Starmaker Ray      hangs a star with every beat of its wings; they are its own picture
-- Every fish: props first, then `film`, then `calm` (slow, no flash, no shake). After each s.beat: get out
-- when it says false.
local CatchKit = require(script.Parent.Parent.CatchKit)

local V = Vector3.new
local rgb = Color3.fromRGB
local UP = Vector3.yAxis
local TAU = math.pi * 2
local NEON = Enum.Material.Neon
local mix, smooth, ease, shade, tone, bezier, along = CatchKit.mix, CatchKit.smooth, CatchKit.ease, CatchKit.shade, CatchKit.tone, CatchKit.bezier, CatchKit.along

type Scene = CatchKit.Scene

-- a camera place for a tall phone: the same view from further back
local function lens(s: Scene, from: Vector3, look: Vector3, most: number?): CFrame
	return CFrame.lookAt(s.dry(look + (from - look) * s.fit(most or 1.6)), look)
end

local function screen(): Vector2
	local cam = workspace.CurrentCamera
	return if cam then cam.ViewportSize else Vector2.new(1280, 720)
end

-- A phone held upright sees only a narrow strip. The kit steps back for it; this opens the lens as well
-- (`most` = how much), so the whole fish stays in the picture. On a wide screen nothing changes.
local function broad(fov: number, most: number?): number
	local view = screen()
	local k = math.clamp(0.95 * view.Y / math.max(view.X, 1), 1, most or 1.2)
	return math.min(2 * math.deg(math.atan(math.tan(math.rad(fov / 2)) * k)), math.max(fov, 100))
end

local function shoot(s: Scene, seconds: number, o: any)
	-- inside the ring there is no room to step back (the stones are in the way): there it is all lens
	local from: Vector3? = o.from
	local inside = from ~= nil and V(from.X - s.C.X, 0, from.Z - s.C.Z).Magnitude < 24
	local most = if inside then 1.9 else 1.2
	if inside then
		o.fit = false
	end
	o.fov = broad(o.fov or 60, most)
	o.fovTo = if o.fovTo then broad(o.fovTo, most) else nil
	s.cam(seconds, o)
end

local function circle(s: Scene, seconds: number, o: any)
	local fit = s.fit(1.6)
	o.radius /= fit
	o.radiusTo = if o.radiusTo then o.radiusTo / fit else nil
	o.fov = broad(o.fov or 60, 1.9)
	s.orbit(seconds, o)
end

---------------------------------------------------------------------------
-- Nessie: "IS IT REAL?"
---------------------------------------------------------------------------
local PAGE_AWAY = 6 -- how far before the lens the newspaper hangs

-- three humps far out in the fog
local HUMP = {
	"...h....",
	"..mmmh..",
	".cmmmmc.",
	"ccmmmmcc",
}

local function fogBanks(s: Scene): { any }
	local pale, grey = rgb(222, 228, 230), rgb(196, 206, 212)
	local at = CFrame.new(s.at(0, 0, 0))
	local near = s.voxels({
		{ 17, 1.9, -17, 14, 1.6, 4, pale },
		{ -16, 1.8, -9, 11, 1.4, 4, grey },
		{ -14, 3, -9, 6, 1.2, 3, pale },
	}, { at = at, alpha = 0.72 })
	local far = s.voxels({
		{ 31, 3, -40, 24, 3.4, 6, grey },
		{ 27, 6, -40, 13, 2.8, 5, pale },
		{ -30, 2.8, -54, 28, 3.2, 7, grey },
		{ -33, 5.8, -54, 15, 2.6, 5, pale },
		{ 5, 2.2, -64, 40, 3.4, 6, pale },
	}, { at = at, alpha = 0.66 })
	s.tick(function(_, t)
		near.place(at + V(math.sin(t * 0.3) * 2, 0, 0))
		far.place(at + V(-t * 0.7, math.sin(t * 0.5) * 0.3, 0))
	end)
	return { near, far }
end

-- The words live in a frame of 1040 x 640 that fits into any screen. The photo leaves room for two lines
-- there: how high it is, as a part of the screen
local function wordScale(): number
	local view = screen()
	return math.max(math.min(view.X / 1040, view.Y / 640), 0.01)
end

local function photoHigh(): number
	return math.min(0.5, 450 * wordScale() / screen().Y)
end

-- The front page: a frame of paper with a window for the photo. It is held right before the lens, so it is
-- as big as the picture.
local function newsPage(s: Scene, fov: number): any
	local view = screen()
	local high = 2 * PAGE_AWAY * math.tan(math.rad(fov / 2))
	local wide = high * view.X / math.max(view.Y, 1)
	local w, h, up = wide * 0.7, high * photoHigh(), 0
	local W, H = wide * 1.12, high * 1.12
	local paper, ink = rgb(236, 224, 194), rgb(44, 40, 46)
	local side = (W - w) / 2
	local head, foot = H / 2 - up - h / 2, H / 2 + up - h / 2
	local boxes: { any } = {
		{ 0, H / 2 - head / 2, 0, W, head, 0.1, paper, true },
		{ 0, -H / 2 + foot / 2, 0, W, foot, 0.1, paper, true },
		{ w / 2 + side / 2, up, 0, side, h + 0.02, 0.1, paper, true },
		{ -w / 2 - side / 2, up, 0, side, h + 0.02, 0.1, paper, true },
		{ 0, up + h / 2 + high * 0.012, 0.08, w, high * 0.012, 0.05, ink },
		{ 0, up - h / 2 - high * 0.012, 0.08, w, high * 0.012, 0.05, ink },
	}
	-- columns of tiny print on both sides
	for i = 0, if s.low then 1 else 5 do
		local y = up + h / 2 - h * (0.1 + i * 0.15)
		local long = wide * (if i % 3 == 2 then 0.06 else 0.095)
		table.insert(boxes, { w / 2 + wide * 0.075, y, 0.08, long, h * 0.044, 0.05, ink })
		table.insert(boxes, { -w / 2 - wide * 0.075, y, 0.08, long, h * 0.044, 0.05, ink })
	end
	return s.voxels(boxes, { hidden = true })
end

-- it whirls in and stops the picture: `cf` = the lens, which stands still now
local function frontPage(s: Scene, page: any, cf: CFrame, fov: number, seconds: number, line: string)
	page.show(true)
	s.shot(seconds, function(t)
		local e = ease("out", t / (if s.calm then 0.8 else 0.42))
		local spot = cf * CFrame.new(0, if s.calm then (e - 1) * 7 else 0, -PAGE_AWAY)
		page.scale(if s.calm then 1 else mix(0.05, 1, e))
		page.place(spot * CFrame.Angles(0, 0, if s.calm then 0 else (1 - e) * 10))
		return cf, fov
	end)
	local wait = if s.calm then 0.7 else 0.4
	local half = photoHigh() * screen().Y / wordScale() / 2
	s.after(wait, function()
		s.sound("thud", 0.8, 1.2)
		s.words("THE SEA NEWS", seconds - wait, { y = 320 - half - 70, size = 54, color = rgb(214, 196, 150) })
		s.words(line, seconds - wait, { y = 320 + half + 70, size = 62, style = "slam", color = rgb(214, 196, 150) })
	end)
end

-- the humps go by, one after the other
local function humps(s: Scene): any
	local list = {}
	for i = 1, 3 do
		list[i] = s.voxels(HUMP, { cell = 2.3, depth = 3, foot = true, scale = ({ 1, 1.25, 0.8 })[i], key = { m = rgb(58, 92, 80), c = rgb(42, 66, 64), h = rgb(96, 132, 110) } })
	end
	local herd: any = { down = nil }
	local stop = s.tick(function(_, t)
		for i, hump in list do
			local rise = smooth((t - 0.2 - i * 0.35) / 0.8)
			if herd.down then
				rise *= 1 - smooth((s.t - herd.down) / 0.6)
			end
			hump.place(CFrame.new(s.at((2 - i) * 21 + 13 * (1 - smooth(t / 2.6)), mix(-11, 0.2, rise) + math.sin(t * 1.7 - i) * 0.6, -46)))
		end
	end)
	function herd.stop()
		stop()
		for _, hump in list do
			hump.stop()
		end
	end
	return herd
end

-- she comes up right behind you, neck first
local function riseBehind(s: Scene, seconds: number)
	s.resize(30)
	s.swim(function(t)
		local k = smooth(t / seconds)
		local pos = s.at(-9, mix(-17, 7.4, k) + math.sin(t * 1.5) * 0.25, 4) -- (over your shoulder, not hidden behind you)
		return CFrame.lookAt(pos, pos + V(0.16, 0, 1)), 2, 0
	end)
end

-- one cold drop from her chin on your head
local function drip(s: Scene)
	local drop = s.take(V(0.34, 0.5, 0.34), rgb(176, 214, 230))
	if not drop then
		return
	end
	local from, to = s.head() + V(-0.2, 5, -0.6), s.head() + V(0, 0.7, 0)
	s.over(0.32, function(k)
		drop.CFrame = CFrame.new(from:Lerp(to, k * k))
	end, function()
		s.give(drop)
		s.puff(to, 12, { color = rgb(190, 224, 238), size = 0.35, speed = 6, life = 0.5 })
		s.sound("bubble", 1, 1.7)
	end)
end

-- cheek to cheek, for the photo
local function besideYou(s: Scene)
	s.resize(17)
	local pos = s.at(-4.9, 2.9, 13)
	s.float(CFrame.lookAt(pos, pos + V(0.1, 0, 1)), 3, 0.12)
end

local function nessieFilm(s: Scene)
	local at = s.at
	fogBanks(s)
	local herd = humps(s)
	local fov = broad(48)
	local page = newsPage(s, fov)
	s.stand()
	s.act("stand", 0)
	s.grey(0.55, 0)
	s.tint(rgb(196, 214, 226), 0.35, 0)

	-- 1  you look out to sea, from the beach. Something goes by in the fog
	s.open(0.8)
	s.sound("whoosh", 0.35, 0.5)
	s.sound("bubble", 0.4, 0.7)
	s.puff(at(0, 3, 4), 40, { kind = "smoke", color = rgb(226, 232, 234), size = 8, speed = 3, life = 5, pull = 0, reach = 30 })
	for i = 0, 2 do
		s.after(0.65 + i * 0.4, function()
			s.sound("splash", 0.25 + i * 0.05, 0.6 - i * 0.05)
		end)
	end
	local look = at(-1, 6, -20)
	local a, b = lens(s, at(5.4, 10, 42), look), lens(s, at(4, 9.2, 37.5), look)
	s.shot(2.5, function(_, k)
		return a:Lerp(b, smooth(k)), fov
	end)
	if not s.beat(2.5) then
		return
	end

	-- 2  click: the famous blurry photo
	s.slow(0)
	s.grey(1, 0)
	s.tint(rgb(255, 232, 190), 0.4, 0)
	s.flash(nil, 0.85, 0.35)
	s.sound("click", 1.2, 0.8)
	s.sound("spinStart", 0.8, 1.2)
	frontPage(s, page, b, fov, 1.7, "IS IT REAL?")
	if not s.beat(1.7) then
		return
	end

	-- 3  you turn your back on it: nothing there... and it is very quiet
	page.hide()
	herd.stop()
	s.slow(1)
	s.grey(0.5, 0)
	s.tint(rgb(196, 214, 226), 0.3, 0)
	s.duck(0, 4)
	s.lights(0.5, 1.2, 1)
	s.face(at(0, 0, 60))
	s.act("stand", 0)
	riseBehind(s, 2)
	s.after(0.5, function()
		s.sound("bubble", 0.35, 0.6)
	end)
	s.after(1, function()
		s.sound("bubble", 0.45, 0.5)
	end)
	s.after(0.05, function()
		s.lights(1, 1.2, 1, 1.8)
	end)
	shoot(s, 2.7, { from = at(2.4, 5.6, 34.5), to = at(2.6, 4.8, 33), look = at(-0.6, 7.4, 23), lookTo = at(-2.2, 9.6, 20), fov = 54, fovTo = 60 })
	if not s.beat(2) then
		return
	end
	drip(s)
	if not s.beat(0.7) then
		return
	end

	-- 4  you spin round. There she is, all of her, and the colours are back
	s.resize(25)
	s.float(CFrame.lookAt(at(-3, 3.4, 7), at(-2.9, 3.4, 8)), 3, 0.25)
	s.face(at(0, 0, 0))
	s.act("shock", 0.12)
	s.grey(0, 0.3)
	s.tint(nil, 0, 0.4)
	s.sky("morning", 0.8)
	s.duck(0.2, 9)
	s.sound("impact", 1)
	s.sound("roar", 0.55, 1.35)
	s.shake(1.6, 0.5)
	s.splash(at(-3, 0.6, 9), 6)
	s.wave({ at = at(-3, 0.7, 8), from = 5, to = 46, seconds = 1 })
	s.puff(at(-3, 5, 9), 40, { color = rgb(214, 236, 242), size = 0.6, speed = 16, reach = 10 })
	shoot(s, 1.5, { from = at(26, 8.4, 5), to = at(23.5, 7.4, 8), look = at(-1, 6.8, 11.5), fov = 58, fovTo = 52, ease = "out" })
	if not s.beat(1.5) then
		return
	end

	-- 5  so you take your own photo: three, two, one
	s.face(at(0, 0, 60))
	s.act("stand", 0)
	besideYou(s)
	s.sound("chime", 0.6, 1.2)
	local snapLook = at(-1.7, 6.7, 21)
	local from, snap = lens(s, at(1.6, 6.4, 35), snapLook), lens(s, at(0.6, 6.8, 33.4), snapLook)
	s.shot(1.35, function(_, k)
		return from:Lerp(snap, smooth(k)), fov
	end)
	for i = 0, 2 do
		s.after(0.1 + i * 0.4, function()
			s.words(tostring(3 - i), 0.38, { style = "slam", y = 90, size = 96 })
			s.sound("tick", 1.4, 0.8 + i * 0.15)
		end)
	end
	if not s.beat(1.35) then
		return
	end
	s.swim(nil)
	s.slow(0)
	s.flash(nil, 0.9, 0.4)
	s.sound("click", 1.2, 0.8)
	s.sound("reveal", 0.9)
	frontPage(s, page, snap, fov, 1.5, "IT'S REAL!")
	if not s.beat(1.5) then
		return
	end

	-- 6  and away she goes, back into the fog
	page.stop()
	s.slow(1)
	s.act("stand", 0)
	s.stand()
	s.resize(22)
	s.swim(function(t)
		local k = math.clamp(t / 1.15, 0, 1)
		local pos = at(mix(4, -7, k), mix(3.4, -11, ease("in", k)) + math.sin(k * 9) * 0.6, mix(6, -8, k))
		return CFrame.lookAt(pos, pos + V(-0.75, 0, -1)), 6, 0
	end)
	s.after(0.55, function()
		s.splash(at(-3.4, 0.6, -4), 5)
		s.sound("splash", 0.9, 0.7)
		s.wave({ at = at(-3.4, 0.7, -4), from = 3, to = 40, seconds = 1.1 })
	end)
	shoot(s, 1, { from = at(-16, 13, -31), to = at(-14, 12, -29), look = at(0, 4, 2), fov = 62 })
	if not s.beat(1) then
		return
	end
	s.calmSea(1.4, "NOBODY WILL BELIEVE YOU...")
	s.beat(1.4)
end

local function nessieCalm(s: Scene)
	local at = s.at
	fogBanks(s)
	local herd = humps(s)
	local fov = broad(48)
	local page = newsPage(s, fov)
	s.stand()
	s.grey(0.5, 0)
	s.open(1)
	s.sound("bubble", 0.4, 0.7)
	local look = at(-1, 6, -20)
	local still = lens(s, at(4, 9.2, 37.5), look)
	s.shot(2.8, function()
		return still, fov
	end)
	if not s.beat(2.8) then
		return
	end
	s.slow(0)
	s.grey(0.9, 0.5)
	frontPage(s, page, still, fov, 2.4, "IS IT REAL?")
	if not s.beat(2.4) then
		return
	end
	page.hide()
	herd.stop()
	s.slow(1)
	s.grey(0.4, 0.4)
	s.face(at(0, 0, 60))
	riseBehind(s, 2.4)
	s.sound("bubble", 0.4, 0.6)
	shoot(s, 3, { from = at(2.4, 5.2, 34.4), to = at(2.6, 4.8, 33.4), look = at(-2, 9, 20.5), fov = 60 })
	if not s.beat(3) then
		return
	end
	s.resize(25)
	s.float(CFrame.lookAt(at(-3, 3.4, 7), at(-2.9, 3.4, 8)), 3, 0.25)
	s.face(at(0, 0, 0))
	s.act("shock", 0.5)
	s.grey(0, 1)
	s.sound("chime", 0.8, 0.8)
	s.sound("reveal", 0.6)
	shoot(s, 2.6, { from = at(27, 8, 5), to = at(25.5, 7.6, 7), look = at(-1, 6.6, 11.5), fov = 54 })
	if not s.beat(2.6) then
		return
	end
	page.stop()
	s.calmSea(1.6, "NOBODY WILL BELIEVE YOU...")
	s.beat(1.6)
end

---------------------------------------------------------------------------
-- Sunken Sun Turtle: "THE SUN SLEEPS HERE..."
---------------------------------------------------------------------------
local SUN = {
	"....hhhhh....",
	"..hhmmmmmhh..",
	".hmmmmmmmmmh.",
	".hmmpppppmmh.",
	"hmmpppppppmmh",
	"hmmpppppppmmh",
	"hmmpppppppmmh",
	"hmmpppppppmmh",
	"hmmpppppppmmh",
	".hmmpppppmmh.",
	".hmmmmmmmmmh.",
	"..hhmmmmmhh..",
	"....hhhhh....",
}

-- The pixel sun and its turning rays. It hangs behind the turtle, seen from the camera (`away`), wherever
-- the turtle goes.
local function newSun(s: Scene): any
	local disc = s.voxels(SUN, { cell = 1.7, depth = 0.7, neon = "hmp", hidden = true })
	local items = {}
	local n = if s.low then 8 else 12
	for i = 0, n - 1 do
		local turn = CFrame.Angles(0, 0, i / n * TAU)
		local long = i % 2 == 0
		table.insert(items, { rel = turn * CFrame.new(0, 13.7, 0), size = V(3, 2.4, 1), color = s.colors.hot, material = NEON })
		if not s.low then
			table.insert(items, { rel = turn * CFrame.new(0, if long then 16.6 else 15.7, 0), size = V(1.6, if long then 3.4 else 1.6, 0.9), color = s.colors.main, material = NEON })
		end
	end
	local rays = s.rig(items, { hidden = true })
	local sun: any = { away = V(0, 0, -4.5), lift = 4, on = false }
	local stop = s.tick(function(_, t)
		if sun.on and s.cf then
			local cf = CFrame.new(s.cf.Position + sun.away + V(0, sun.lift, 0))
			disc.place(cf)
			rays.place(cf * CFrame.Angles(0, 0, t * 0.3))
		end
	end)
	function sun.show()
		sun.on = true
		disc.show(true)
		rays.show(true)
	end
	function sun.stop()
		stop()
		disc.stop()
		rays.stop()
	end
	return sun
end

-- a sun wheel on the water
local function sunSign(g: any, c: any): any
	g.span(0, 0.45)
	g.curve(function(k)
		local r = 7.6 + (if math.floor(k * 24 + 0.5) % 2 == 0 then 1.2 else 0)
		return math.sin(k * TAU) * r, math.cos(k * TAU) * r
	end, 24, 0.5, c.main)
	g.span(0.35, 1)
	for i = 0, 11 do
		local a = i / 12 * TAU
		local half = if i % 2 == 0 then 0.13 else 0.09
		local tip = if i % 2 == 0 then 18.2 else 14.6
		g.tri(math.sin(a - half) * 10, math.cos(a - half) * 10, math.sin(a + half) * 10, math.cos(a + half) * 10, math.sin(a) * tip, math.cos(a) * tip, if i % 2 == 0 then c.hot else c.main, { group = "rays", layer = 1 })
	end
	g.dashes(16.6, 12, 2, 0.4, c.pale, { group = "rays" })
	return {
		rays = function(t)
			return CatchKit.turned(t * 0.12)
		end,
	}
end

-- up out of the ring: turtle, shell and sun
local function sunrise(s: Scene, seconds: number)
	s.resize(s.studs)
	s.swim(function(t)
		local pos = s.at(0, mix(-24, 5.2, smooth(t / seconds)), 2)
		return CFrame.lookAt(pos, pos + V(1, 0, 0.1)), 2.5, 0
	end)
end

local function sunFilm(s: Scene)
	local at = s.at
	local sun = newSun(s)
	s.stand()
	s.act("stand", 0)
	s.lights(1, 1, 0.45)
	s.tint(rgb(150, 170, 230), 0.4, 0)

	-- 1  a night that does not end; a little warmth in the middle of the ring
	s.open(0.9)
	local glow = s.weather("embers", { much = 0.3, at = at(0, 0.9, 0), box = V(5, 0.4, 5), size = 0.8 })
	for i = -1, 1 do
		local ray = s.ray(at(i * 0.8, 0.7, 0), at(i * 7, 17, 2), { color = s.paint.main, width = 0.8, width2 = 4, alpha = 1 })
		ray.fade(0.72, 1.4)
		s.after(2.1, function()
			ray.fade(0.35, 1)
		end)
		s.after(3.3, function()
			ray.stop()
		end)
	end
	s.beats("chime", 3, 0.6, 0.45, 0.5, 0.06)
	s.words("THE SUN SLEEPS HERE...", 1.9, { style = "rise", y = 510, size = 58 })
	shoot(s, 2.1, { from = at(-13, 2.8, -11), to = at(-9.5, 3.2, -5), look = at(1.5, 4.2, 12), fov = 60, fovTo = 54, sway = 0.6 })
	if not s.beat(2.1) then
		return
	end

	-- 2  it stirs: the sun wheel burns itself into the water
	s.draw(1.1)
	s.marks(1.1, { both = true, from = 31 })
	glow.much(1.6)
	s.sound("rumble", 0.8)
	s.sound("riser", 1)
	s.shake(0.5, 1.3)
	shoot(s, 1.25, { from = at(-7, 38, -25), to = at(-3, 31, -17), look = at(0, 0, 1.5), fov = 56, fovTo = 50, ease = "in" })
	if not s.beat(1.25) then
		return
	end

	-- 3  dark. nothing. And then the sun comes up, with you in front of it
	s.black(1, 0.08)
	s.quiet("rumble")
	s.quiet("riser")
	s.duck(0, 0.6)
	s.wipe(0.3)
	s.lights(1.1, 0.6, 0.12)
	s.tint(rgb(255, 190, 120), 0.25, 0.4)
	shoot(s, 3.6, { from = at(-5, 6.4, 47), to = at(-4.2, 5.8, 42), look = at(1, 9.4, 0), fov = 47, fovTo = 43 })
	if not s.beat(0.5) then
		return
	end
	s.black(0, 0.5)
	sun.show()
	sunrise(s, 2.6)
	s.sky("sunrise", 2.6)
	s.duck(0.3, 8)
	s.sound("starship", 0.7, 0.6)
	s.sound("reveal", 0.7, 0.8)
	s.after(0.8, function()
		s.sound("fanfare", 0.9)
	end)
	s.after(1.15, function()
		s.act("hold", 0.9)
		s.splash(at(0, 0.6, 2), 6)
		s.sound("splash", 0.7, 0.6)
		s.wave({ color = s.colors.hot, from = 8, to = 70, seconds = 1.6 })
	end)
	if not s.beat(3) then
		return
	end

	-- 4  all of it, in the morning light
	sun.away = V(0, 0, 5)
	s.sky("morning", 1)
	s.tint(nil, 0, 0.5)
	s.lights(1.25, 1, 1, 0.1)
	s.float(CFrame.lookAt(at(0, 5.6, 0), at(1, 5.55, -0.45)), 3, 0.3)
	s.puff(at(0, 5, -2), 50, { kind = "spark", size = 1.6, speed = 16, reach = 9, pull = -3, life = 1.4 })
	s.sound("whoosh", 0.8, 0.7)
	circle(s, 1.35, { at = at(0, 6.8, 0), radius = 24, radiusTo = 20, height = 0.4, heightTo = -1.4, a = -0.55, b = 0.1, fov = 54, ease = "out" })
	if not s.beat(1.35) then
		return
	end
	s.swim(nil)
	s.eyeShot(0.85)
	if not s.beat(0.85) then
		return
	end

	-- 5  day: it glides up over your head
	s.sky("day", 1.2)
	s.act("hold", 0.2)
	sun.lift = 2.5
	local beam = s.ray(at(0, 20, 16), s.head(), { color = s.paint.pale, width = 14, width2 = 5, alpha = 1 })
	beam.fade(0.6, 0.8)
	s.swim(function(t)
		local pos = along({ at(6, 7, -2), at(3, 16, 6), at(0, 23, 16) }, ease("out", t / 1.5))
		return CFrame.lookAt(pos, pos + V(1, 0.22, -0.5)), 5, 0
	end)
	s.weather("motes", { much = 1.4, at = at(0, 10, 16), color = s.paint.pale })
	s.sound("whoosh", 1, 0.6)
	shoot(s, 1.7, { from = at(-13, 3, -13), to = at(-10, 3.4, -10), look = at(0, 9, 10), lookTo = at(0, 14.5, 16), fov = 66, fovTo = 74 })
	if not s.beat(1.7) then
		return
	end

	-- 6  and evening: it takes the light down with it
	beam.stop()
	sun.lift = 4
	s.act("stand", 0.4)
	s.sky("sunset", 0.7)
	s.tint(rgb(255, 150, 90), 0.3, 0.6)
	s.swim(function(t)
		local pos = at(0, mix(16, -25, ease("in", t / 1.05) * 0.75 + 0.25 * math.clamp(t / 1.05, 0, 1)), 3)
		return CFrame.lookAt(pos, pos + V(1, -0.2, -0.3)), 4, 0
	end)
	s.after(0.6, function()
		s.splash(at(0, 0.6, 2), 8)
		s.sound("splash", 1, 0.7)
		s.sound("whoosh", 0.8, 0.4)
		s.shake(1.4, 0.6)
		s.wave({ color = s.colors.hot, from = 6, to = 60, seconds = 1 })
		s.puff(at(0, 2, 2), 40, { kind = "smoke", color = rgb(255, 226, 200), size = 7, speed = 10, life = 1.6, pull = -8, reach = 12 })
	end)
	shoot(s, 1.15, { from = at(-15, 9, -44), to = at(-11, 8, -40), look = at(0, 7.5, 2), lookTo = at(0, 4, 2), fov = 58 })
	if not s.beat(1.15) then
		return
	end
	sun.stop()
	glow.stop()
	s.marksOff()
	s.calmSea(1.4, "YOU WOKE THE SUN...")
	s.beat(1.4)
end

local function sunCalm(s: Scene)
	local at = s.at
	local sun = newSun(s)
	s.stand()
	s.open(1)
	local glow = s.weather("embers", { much = 0.4, at = at(0, 0.9, 0), box = V(6, 0.4, 6) })
	s.sound("chime", 0.5, 0.5)
	s.words("THE SUN SLEEPS HERE...", 2.4, { y = 570, size = 58 })
	s.draw(2.4)
	shoot(s, 2.8, { from = at(-7, 34, -25), to = at(-5, 31, -21), look = at(0, 0, 1.5), fov = 54 })
	if not s.beat(2.8) then
		return
	end
	s.wipe(0.8)
	sun.show()
	sunrise(s, 3.4)
	s.sky("sunrise", 3.4)
	s.sound("reveal", 0.6, 0.8)
	s.sound("fanfare", 0.6)
	s.after(1.4, function()
		s.act("hold", 1.2)
	end)
	shoot(s, 4.2, { from = at(-4.8, 6.2, 45), to = at(-4.2, 5.8, 43), look = at(1, 9.4, 0), fov = 45 })
	if not s.beat(4.2) then
		return
	end
	sun.away = V(0, 0, 5)
	s.sky("morning", 2)
	s.float(CFrame.lookAt(at(0, 5.6, 0), at(1, 5.55, -0.45)), 3, 0.3)
	circle(s, 2.6, { at = at(0, 6.8, 0), radius = 23, radiusTo = 21, height = 0, a = -0.25, b = 0.05, fov = 54 })
	if not s.beat(2.6) then
		return
	end
	s.sky("sunset", 1.6)
	s.act("stand", 1)
	s.swim(function(t)
		local pos = at(0, mix(5.6, -25, smooth(t / 2)), 2)
		return CFrame.lookAt(pos, pos + V(1, -0.05, -0.3)), 3, 0
	end)
	s.sound("splash", 0.6, 0.6)
	shoot(s, 1.9, { from = at(-13, 9, -42), look = at(0, 6, 2), fov = 58 })
	if not s.beat(1.9) then
		return
	end
	sun.stop()
	glow.stop()
	s.calmSea(1.6, "YOU WOKE THE SUN...")
	s.beat(1.6)
end

---------------------------------------------------------------------------
-- Phantom Megalodon: the bell that calls it
---------------------------------------------------------------------------
-- What is left of a ghost ship stands in the middle of the ring: two posts, a beam, and a bell that swings
-- by itself.
local function newBell(s: Scene): any
	local wood, dim, brass, light = rgb(86, 84, 96), rgb(62, 62, 78), rgb(96, 142, 138), rgb(150, 198, 190)
	local frame = s.voxels({
		{ 4.6, 5.6, 0, 1.2, 13, 1.2, wood },
		{ -4.6, 5, 0, 1.2, 12, 1.2, dim },
		{ 0, 11.6, 0, 12.4, 1.2, 1.4, wood },
		{ 4.6, 12.8, 0, 2, 1.2, 2, dim },
		{ 3, 10.2, 0, 1, 2, 0.9, dim },
		{ -3, 10.2, 0, 1, 2, 0.9, wood },
		{ 0, 1, 2.6, 13, 1.1, 1.4, dim },
		{ 1.4, 2, 2.9, 9, 1, 1.2, wood },
	}, { at = CFrame.new(s.at(0, 0, 3)), hidden = true })
	local ring = s.voxels({
		{ 0, -0.5, 0, 0.6, 1, 0.6, dim },
		{ 0, -1.3, 0, 1.8, 0.7, 1.8, brass },
		{ 0, -2.6, 0, 2.7, 2, 2.7, brass },
		{ 0.75, -2.5, -1.4, 0.5, 1.8, 0.2, light },
		{ 0, -4, 0, 3.7, 0.9, 3.7, light },
		{ 0, -4.7, 0, 0.9, 0.9, 0.9, rgb(52, 48, 60) },
	}, { hidden = true })
	local pivot = CFrame.new(s.at(0, 11, 3))
	local bell: any = { swing = 0.12, since = 0 }
	local stop = s.tick(function(dt)
		bell.since += dt
		bell.swing = math.max(bell.swing - dt * 0.14, 0.05)
		ring.place(pivot * CFrame.Angles(0, 0, math.sin(bell.since * 4.2) * bell.swing))
	end)
	function bell.show()
		frame.show(true)
		ring.show(true)
	end
	function bell.toll(volume: number, pitch: number?)
		bell.swing = 0.62
		s.sound("chime", volume, (pitch or 1) * 0.42)
		s.sound("thud", volume * 0.45, 1.5)
		s.wave({ at = s.at(0, 7, 3), color = s.colors.cool, from = 2, to = 26, seconds = 1.1, height = 0.3, width = 0.6 })
	end
	function bell.eaten()
		stop()
		frame.burst(0.9, 16)
		ring.stop()
	end
	function bell.stop()
		stop()
		frame.stop()
		ring.stop()
	end
	return bell
end

-- Slow lightning: the ghost is only there while the light lasts. fn(t) -> CFrame
local function lightning(s: Scene, seconds: number, fn: (number) -> CFrame)
	s.flash(rgb(206, 224, 255), 0.55, seconds * 0.6)
	s.sound("thunder", 1)
	s.swim(function(t)
		return fn(t), 2.5, 0
	end)
	s.lights(1.7, 1.8, 1.3, 0.04)
	s.after(seconds * 0.45, function()
		s.lights(0.5, 0.9, 0.35, seconds * 0.5)
	end)
	s.after(seconds, function()
		if s.cf then
			s.puff(s.cf.Position, 50, { kind = "spark", color = s.paint.pale, size = 1.2, speed = 5, reach = s.length * 0.5, pull = -2, life = 1.1 })
		end
		s.hideFish()
	end)
end

-- the ring turns into a mouth
local function jawSign(g: any, c: any): any
	for jaw = 1, 2 do
		local o = { group = if jaw == 1 then "top" else "low" }
		local flip = if jaw == 1 then 1 else -1
		local function put(a: number, r: number): (number, number)
			return math.sin(a) * r, math.cos(a) * r * flip
		end
		g.span(0, 0.4)
		g.curve(function(k)
			return put(mix(-1.5, 1.5, k), 18)
		end, if g.low then 8 else 12, 1.1, c.main, o)
		g.span(0.3, 1)
		local n = if g.low then 4 else 7
		for i = 1, n do
			local a = mix(-1.25, 1.25, (i - 0.5 - (if jaw == 2 then 0.25 else -0.25)) / n)
			local x1, y1 = put(a - 0.14, 17.6)
			local x2, y2 = put(a + 0.14, 17.6)
			local x3, y3 = put(a, 11)
			g.tri(x1, y1, x2, y2, x3, y3, if i % 2 == 0 then c.pale else CatchKit.PEARL, { group = o.group, layer = 1 })
		end
		for i = 1, 4 do
			local a = mix(-0.95, 0.95, (i - 0.5) / 4)
			local x, y = put(a, 15.9)
			g.line(x - 0.6, y, x + 0.6, y, 0.8, c.hot, { group = o.group, layer = 2 })
		end
	end
	-- open, open... shut
	local function shut(t: number): number
		return 6.6 * ease("in", (t - 0.86) / 0.14)
	end
	return {
		top = function(t)
			return CFrame.new(0, 0, -shut(t))
		end,
		low = function(t)
			return CFrame.new(0, 0, shut(t))
		end,
	}
end

-- through the pier and through you. `slow` = how long it takes to pass
local function throughYou(s: Scene, soul: any, slow: number)
	local at = s.at
	s.resize(26)
	local z = 74
	s.swim(function(_, dt)
		z -= dt * 56
		local pos = at(0, 6.8 + math.sin(z * 0.08) * 0.4, z)
		return CFrame.lookAt(pos, pos + V(0, 0, -1)), 6, 0
	end)
	-- your ghost is dragged along a little, and slips back in
	local home: CFrame = s.show.actor.at
	s.after(0.62, function()
		s.slow(0.2, 0.08)
		s.tint(s.paint.cool, 0.45, 0.2)
		s.act("shock", 0.5)
		s.sound("whoosh", 1.2, 0.4)
		s.sound("reveal", 0.5, 0.5)
		s.puff(s.head(), 60, { kind = "spark", color = s.paint.pale, size = 1.4, speed = 16, life = 0.9, pull = -2, reach = 3 })
		soul.place(home)
		soul.show(true)
		soul.move(slow * 0.17, home + V(0.6, 1.6, -7.5), "out")
	end)
	s.after(0.62 + slow, function()
		s.slow(1, 0.05)
		s.tint(nil, 0, 0.3)
		s.sound("whoosh", 1.2, 0.8)
		s.shake(1.6, 0.4)
		soul.move(0.3, home, "in", function()
			soul.stop()
			s.sound("thud", 0.8, 1.3)
		end)
	end)
end

-- straight up out of the middle, mouth first; one flank to the camera
local function breach(s: Scene, seconds: number, high: number)
	s.resize(23)
	s.swim(function(t)
		local k = ease("out", t / seconds)
		return CFrame.fromMatrix(s.at(0, mix(-15, high, k), 3), V(0.45, 0, -0.893), V(0.893, 0, 0.45), -UP), 7 * (1 - k * 0.6), 0
	end)
end

local function ghostFilm(s: Scene)
	local at = s.at
	s.stand()
	s.act("stand", 0)
	local bell = newBell(s)
	local eyes = s.voxels({ { 1.5, 0, 0, 1.1, 0.7, 0.5, "h", true }, { -1.5, 0, 0, 1.1, 0.7, 0.5, "h", true } }, { hidden = true })
	local soul = s.figure({ color = s.paint.pale, alpha = 0.4, hidden = true })
	s.warm(16)

	-- 1  rain, and a bell that nobody rings
	bell.show()
	s.lights(1, 1, 0.6)
	s.tint(rgb(150, 176, 226), 0.35, 0)
	local rain = s.weather("rain", { much = 1 })
	s.open(0.5)
	s.sound("whoosh", 0.5, 0.45)
	s.after(0.55, function()
		bell.toll(1)
	end)
	s.after(1.75, function()
		bell.toll(1.1)
	end)
	shoot(s, 2.5, { from = at(-5, 6.4, -6), to = at(-13, 7.4, -19), look = at(0, 8, 3), lookTo = at(1.5, 6.4, 13), fov = 46, fovTo = 58, sway = 0.7 })
	if not s.beat(2.5) then
		return
	end

	-- 2  third time: the light shows what hangs in the air behind you
	bell.toll(1.2)
	s.bolt(at(26, 60, 70), at(17, 2, 66), { seconds = 0.8, width = 0.9 })
	s.resize(25)
	lightning(s, 1.3, function(t)
		local pos = at(6 - t * 5, 16, 47)
		return CFrame.lookAt(pos, pos + V(-1, 0, -0.12))
	end)
	shoot(s, 1.5, { from = at(6, 3.6, 5), to = at(5.4, 3.8, 7), look = at(0, 10.5, 30), fov = 54 })
	if not s.beat(1.5) then
		return
	end

	-- 3  and again: right beside the ring, all of it
	bell.toll(1.2, 0.94)
	s.after(0.3, function()
		s.resize(19)
		lightning(s, 1.35, function(t)
			local pos = at(-2.5 + t * 3.4, 9 + math.sin(t * 2) * 0.3, -33)
			return CFrame.lookAt(pos, pos + V(1, 0.02, -0.28))
		end)
		s.sound("roar", 0.5, 0.8)
	end)
	shoot(s, 1.75, { from = at(-1, 8.6, -57), to = at(1, 8.2, -53.5), look = at(0, 8.6, -30), fov = 52 })
	if not s.beat(1.75) then
		return
	end

	-- 4  the rain stops. No bell. Two lights come up the pier behind you
	s.hideFish()
	rain.much(0)
	s.duck(0, 1.6)
	s.lights(1, 1, 0.75)
	s.beats("heartbeat", 3, 0.45, 1.1, 0.95, 0.05)
	eyes.show(true)
	s.over(1.45, function(k)
		eyes.place(CFrame.new(at(1.6, 13.6 - k * 0.8, 74 - 22 * k * k)))
		eyes.scale(1.1 + 0.9 * k)
	end)
	shoot(s, 1.45, { from = at(2.4, 5.6, 14.6), to = at(1.9, 5.7, 17), look = at(0.3, 7.8, 24), fov = 48, fovTo = 44 })
	if not s.beat(1.45) then
		return
	end

	-- 5  it does not stop for you
	eyes.stop()
	s.lights(1.35, 1.3, 1)
	s.sound("starship", 0.7, 0.7)
	throughYou(s, soul, 1.35)
	shoot(s, 2.4, { from = at(12.5, 5.4, 6), to = at(11, 6, 8.5), look = at(0, 6.6, 25), lookTo = at(0, 6.6, 21), fov = 66 })
	if not s.beat(2.4) then
		return
	end

	-- 6  from above: the ring is a mouth, and it closes round the bell
	s.hideFish()
	rain.much(0.7)
	s.draw(0.8)
	s.marks(0.7, { both = true, quiet = true })
	s.sound("rumble", 0.8)
	for i = 0, 2 do
		s.after(i * 0.26, function()
			bell.toll(0.9 + i * 0.1, 1 + i * 0.12)
		end)
	end
	s.after(0.98, function()
		s.sound("caught", 1)
		s.sound("impact", 0.8, 0.8)
		s.shake(2, 0.3)
	end)
	s.fromAbove(1.2, 0.15)
	if not s.beat(1.2) then
		return
	end

	-- 7  up it comes, and the bell rings no more
	breach(s, 0.95, 17)
	s.lights(1.6, 1.6, 1)
	s.wipe(0.25)
	s.quiet("rumble")
	s.flash(rgb(206, 224, 255), 0.7, 0.5)
	s.sound("roar", 1.1)
	s.sound("splash", 1.3, 0.7)
	s.sound("boom", 0.9)
	s.shake(3, 0.8)
	s.kick(10, 0.6)
	s.after(0.1, function()
		bell.eaten()
		s.splash(at(0, 0.6, 3), 9)
		s.wave({ from = 5, to = 80, seconds = 1 })
	end)
	s.after(0.98, function()
		s.puff(at(0, 17, 3), 70, { kind = "spark", color = s.paint.pale, size = 2, speed = 14, reach = 12, pull = -3, life = 1.2 })
		s.hideFish()
		s.sound("whoosh", 0.8, 0.5)
	end)
	shoot(s, 1.25, { from = at(-12, 3, -12), to = at(-13, 2.6, -13), look = at(0, 6, 3), lookTo = at(0, 13.5, 3), fov = 76, ease = "out" })
	if not s.beat(1.25) then
		return
	end
	s.marksOff()
	rain.stop()
	s.calmSea(1.5, "IT SWAM RIGHT THROUGH YOU...")
	s.after(0.7, function()
		s.sound("chime", 0.5, 0.42)
	end)
	s.beat(1.5)
end

local function ghostCalm(s: Scene)
	local at = s.at
	s.stand()
	local bell = newBell(s)
	local soul = s.figure({ color = s.paint.pale, alpha = 0.4, hidden = true })
	bell.show()
	s.tint(rgb(150, 176, 226), 0.3, 0)
	local rain = s.weather("rain", { much = 0.6 })
	s.open(1)
	s.after(0.8, function()
		bell.toll(0.8)
	end)
	shoot(s, 2.8, { from = at(-9, 7, -13), to = at(-11.5, 7.4, -17), look = at(0.5, 7.4, 6), fov = 56 })
	if not s.beat(2.8) then
		return
	end
	bell.toll(0.8, 0.94)
	s.resize(19)
	s.lights(0, 0, 1)
	s.swim(function(t)
		local pos = at(-3 + t * 1.8, 9, -33)
		return CFrame.lookAt(pos, pos + V(1, 0.02, -0.28)), 2.5, 0
	end)
	s.after(0.05, function()
		s.lights(1.4, 1.4, 1, 1)
	end)
	shoot(s, 3, { from = at(0, 8.4, -57), to = at(0, 8.3, -55), look = at(0, 8.6, -30), fov = 52 })
	if not s.beat(3) then
		return
	end
	-- slowly through you, like a cloud
	rain.much(0)
	s.resize(26)
	s.swim(function(t)
		local pos = at(0, 6.8, 58 - t * 15)
		return CFrame.lookAt(pos, pos + V(0, 0, -1)), 3, 0
	end)
	local home: CFrame = s.show.actor.at
	s.after(1.4, function()
		s.sound("reveal", 0.5, 0.5)
		s.act("shock", 0.8)
		soul.place(home)
		soul.show(true)
		soul.move(1, home + V(0.6, 1.4, -5), "smooth", function()
			soul.move(0.8, home, "smooth", soul.stop)
		end)
	end)
	shoot(s, 3.6, { from = at(12, 5.6, 6), to = at(11.4, 5.9, 7.4), look = at(0, 6.6, 24), fov = 66 })
	if not s.beat(3.6) then
		return
	end
	s.hideFish()
	s.draw(1)
	s.sound("chime", 0.6, 0.42)
	s.fromAbove(1.8, 0)
	if not s.beat(1.8) then
		return
	end
	bell.stop()
	rain.stop()
	s.calmSea(1.6, "IT SWAM RIGHT THROUGH YOU...")
	s.beat(1.6)
end

---------------------------------------------------------------------------
-- Golden Kraken: a crown for you
---------------------------------------------------------------------------
-- coins of two blocks that fall and spin, again and again
local function coinRain(s: Scene, count: number): any
	local rain: any = { from = nil, slow = 0.5 }
	local list = {}
	for i = 1, count do
		local a, r = i * 2.39996, 4 + (i * 5.3) % 25
		list[i] = {
			rig = s.voxels({ { 0, 0, 0, 1.5, 0.86, 0.3, "m" }, { 0, 0, 0, 0.86, 1.5, 0.34, "h" } }, { hidden = true }),
			x = math.sin(a) * r,
			z = math.cos(a) * r,
			off = (i * 0.618) % 1,
			land = if r > 19 and r < 28 then s.top + 0.6 else 0.4,
		}
	end
	s.tick(function(_, t)
		if not rain.from then
			return
		end
		for i, coin in list do
			local k = ((t - rain.from) * rain.slow + coin.off) % 1
			coin.rig.show(true)
			coin.rig.place(CFrame.new(s.at(coin.x, mix(40, coin.land, k), coin.z)) * CFrame.Angles(0, t * 6 + i, 0.3))
		end
	end)
	function rain.go()
		rain.from = s.t
	end
	function rain.stop()
		rain.from = nil
		for _, coin in list do
			coin.rig.stop()
		end
	end
	return rain
end

-- golden arms round the ring, bent like the spikes of a crown, a jewel on every tip
local function crownArms(s: Scene): any
	local n = if s.low then 5 else 8
	local list = {}
	for i = 1, n do
		-- none right behind you: two of them frame you
		local a = (i - 0.5) / n * TAU
		local function curve(k: number, t: number): Vector3
			local sway = math.sin(t * 1.4 + i * 1.7 + k * 3) * 0.05 * k
			return s.round(a + sway, 31 + 7 * math.sin(k * 2.5) - 11 * k ^ 3, -2 + 27 * k - 3 * k ^ 5)
		end
		local arm = s.chain({ count = if s.low then 8 else 10, width = 3.6, tip = 0.34, grow = 0, curve = curve, colors = { s.paint.main, shade(s.paint.main, -0.22), s.paint.cool } })
		local jewel = s.voxels({ { 0, 0, 0, 1.9, 1.9, 1.9, "p", true } }, { hidden = true })
		list[i] = { arm = arm, jewel = jewel, a = a }
	end
	s.tick(function(_, t)
		for _, one in list do
			if one.arm.grow > 0.05 then
				one.jewel.show(true)
				one.jewel.place(CFrame.new(one.arm.curve(one.arm.grow, t)) * CFrame.Angles(0.7, t, 0.7))
			end
		end
	end)
	local arms = { n = n }
	-- one after the other, like notes; `gap` seconds apart
	function arms.rise(gap: number, seconds: number)
		for i, one in list do
			s.after((i - 1) * gap, function()
				one.arm.reach(seconds, 1, "back")
				local at = s.round(one.a, 31, 0.6)
				s.splash(at, 5)
				s.sound("coin", 0.9, 0.75 + i * 0.09)
				s.sound("thud", 0.7, 0.8 + i * 0.04)
				s.shake(0.7, 0.2)
			end)
		end
	end
	function arms.sink(seconds: number)
		for _, one in list do
			one.arm.reach(seconds, 0, "in")
			one.jewel.stop()
		end
	end
	return arms
end

-- one more arm reaches over from the kraken and puts the crown on your head
local function crowning(s: Scene): any
	local tip = s.at(0, 9, 9)
	local arm = s.chain({
		count = 9,
		width = 1.9,
		tip = 0.4,
		grow = 0,
		curve = function(k)
			return (bezier({ s.at(0, 4, 5), s.at(0, tip.Y - s.C.Y + 8, 12), tip }, k))
		end,
	})
	local gold, light = s.paint.main, s.paint.pale
	local crown = s.voxels({
		{ 0, 0.3, 0, 2, 0.6, 2, gold },
		{ 0, 0.95, -0.85, 0.45, 0.8, 0.3, light },
		{ 0.8, 0.9, -0.8, 0.4, 0.7, 0.4, gold },
		{ -0.8, 0.9, -0.8, 0.4, 0.7, 0.4, gold },
		{ 0.8, 0.9, 0.8, 0.4, 0.7, 0.4, gold },
		{ -0.8, 0.9, 0.8, 0.4, 0.7, 0.4, gold },
		{ 0, 0.32, -1.05, 0.5, 0.4, 0.2, rgb(220, 70, 90), true },
	}, { hidden = true })
	local worn = false
	s.tick(function()
		if worn then
			crown.place(CFrame.new(s.head() + V(0, 0.5, 0)))
		else
			crown.place(CFrame.new(tip + V(0, -1, 0)))
		end
	end)
	return {
		crown = crown,
		give = function(seconds: number, done: () -> ())
			crown.show(true)
			arm.reach(seconds * 0.45, 1)
			local from, over, on = s.at(0, 9, 9), s.head() + V(0, 6, -1), s.head() + V(0, 1.6, 0)
			s.over(seconds, function(k)
				tip = if k < 0.6 then from:Lerp(over, smooth(k / 0.6)) else over:Lerp(on, ease("in", (k - 0.6) / 0.4))
			end, function()
				worn = true
				done()
				arm.reach(0.5, 0, "in")
			end)
		end,
	}
end

-- the kraken, its face to `eye`
local function krakenAt(s: Scene, pos: Vector3, eye: Vector3, rise: number)
	s.swim(function(t)
		local p = pos + V(0, mix(-14, 0, ease("back", t / math.max(rise, 0.01))) + math.sin(t * 1.8) * 0.3, 0)
		return s.pose(p, UP, eye), 4, 0
	end)
end

local function bigCoin(s: Scene): any
	if s.low then
		return s.voxels({ ".h.", "hmh", ".h." }, { cell = 0.63, depth = 0.55, hidden = true })
	end
	return s.voxels({ ".hhh.", "hmmmh", "hmpmh", "hmmmh", ".hhh." }, { cell = 0.38, depth = 0.9, hidden = true })
end

local function coinDrop(s: Scene, coin: any, spot: Vector3)
	s.over(1.4, function(_, t)
		-- down, two hops, and it spins on its edge until it lies still
		local y = if t < 0.4 then 13 * (1 - (t / 0.4) ^ 2) elseif t < 0.7 then 1.5 * math.sin((t - 0.4) / 0.3 * math.pi) elseif t < 0.88 then 0.5 * math.sin((t - 0.7) / 0.18 * math.pi) else 0
		coin.place(CFrame.new(spot + V(0, 0.95 + y, 0)) * CFrame.Angles(0, 16 * (1 - (1 - math.clamp(t / 1.4, 0, 1)) ^ 2), 0))
	end)
	for i, at in { 0.4, 0.7, 0.88 } do
		s.after(at, function()
			s.sound("coin", 1.1 - i * 0.25, 1 + i * 0.12)
		end)
	end
end

local function goldFilm(s: Scene)
	local at = s.at
	s.stand()
	s.act("stand", 0)
	local coin = bigCoin(s)
	local arms = crownArms(s)
	local gift = crowning(s)
	local rain = coinRain(s, if s.low then 3 else 10)

	-- 1  one coin falls out of the sky, right at your feet
	coin.show(true)
	coinDrop(s, coin, at(1.7, s.top, 21.2))
	s.open(0.25)
	shoot(s, 1.45, { from = at(4.6, 3.7, 13.4), to = at(3.8, 3.5, 14.8), look = at(0.8, 4.5, 22.5), fov = 44, fovTo = 42 })
	if not s.beat(1.45) then
		return
	end

	-- 2  you look up: it rains gold
	s.act("hold", 0.3)
	rain.go()
	local flecks = s.weather("snow", { much = 1.6, color = s.paint.hot, color2 = s.paint.cool, size = 1.1 })
	s.beats("coin", 6, 0.17, 0.7, 0.9, 0.08)
	s.after(0.6, function()
		s.sound("rumble", 0.8)
		s.shake(0.5, 0.9)
	end)
	shoot(s, 1.2, { from = at(-2.4, 3.6, 12.6), to = at(-3, 3.2, 10), look = at(0, 6.4, 24), lookTo = at(0, 11, 26), fov = 50, fovTo = 60 })
	if not s.beat(1.2) then
		return
	end

	-- 3  arm by arm, a crown as big as the ring
	local gap = 2 / arms.n
	s.sky("dusk", 3) -- gold looks best before a violet sky
	arms.rise(gap, 0.7)
	s.after(2.1, function()
		s.marks(0.5, { both = true, quiet = true, colors = { s.colors.pale, s.colors.hot, s.colors.main } })
		s.sound("reveal", 0.9)
	end)
	shoot(s, 3.1, { path = { at(-20, 7.5, -48), at(-14, 22, -58), at(-4, 43, -57) }, look = at(0, 7, 0), lookTo = at(0, 7.5, 0), fov = 66, fovTo = 60 })
	if not s.beat(2.6) then
		return
	end
	-- everything holds its breath
	s.quiet("rumble")
	s.duck(0, 0.9)
	s.slow(0.06, 0.05)
	if not s.beat(0.6) then
		return
	end

	-- 4  the king himself
	s.slow(1, 0.02)
	s.duck(0.3, 9)
	coin.stop()
	local eye = at(3, 4.6, -17.5)
	krakenAt(s, at(0, 7.4, 3), eye, 0.5)
	s.sound("impact", 1.1)
	s.sound("roar", 0.9, 0.8)
	s.flash(rgb(255, 232, 170), 0.6, 0.35)
	s.shake(2.4, 0.6)
	s.kick(10, 0.6)
	s.splash(at(0, 0.6, 2), 8)
	s.wave({ color = s.colors.hot, from = 4, to = 60, seconds = 0.9 })
	s.puff(at(0, 6, 1), 70, { color = s.paint.hot, color2 = s.paint.cool, size = 1, speed = 26, life = 1.4, reach = 6 })
	shoot(s, 1.6, { from = at(4.4, 2.4, -17), to = eye, look = at(0, 7.4, 3), fov = 62, fovTo = 52, ease = "out" })
	if not s.beat(1.6) then
		return
	end
	s.swim(nil)
	s.eyeShot(0.75)
	if not s.beat(0.75) then
		return
	end

	-- 5  it bows, and reaches over to you
	s.stand()
	s.act("brace", 0.4)
	krakenAt(s, at(0, 6.6, 1.5), s.head(), 0)
	s.sound("whoosh", 0.7, 0.6)
	s.beats("chime", 3, 0.42, 0.6, 0.8, 0.12)
	gift.give(1.45, function()
		s.sound("jackpot", 1)
		s.sound("thud", 0.8, 1.4)
		s.act("hold", 0.3)
		s.wave({ at = at(0, s.top + 0.4, 24), color = s.colors.hot, from = 1, to = 24, seconds = 0.7 })
		s.puff(s.head() + V(0, 1, 0), 50, { color = s.paint.hot, color2 = s.paint.pale, size = 0.6, speed = 15, life = 1.1 })
	end)
	shoot(s, 1.6, { from = at(-22, 9.6, 8), to = at(-19.5, 8.8, 11), look = at(0, 7.4, 13), lookTo = at(0, 7.8, 14.5), fov = 58, fovTo = 55 })
	if not s.beat(1.6) then
		return
	end
	-- you, king of the sea
	s.after(0.35, function()
		s.twinkle(s.head() + V(0.3, 1.2, -1.2), 2.6)
	end)
	shoot(s, 1.05, { from = at(2.2, 4.6, 11.5), to = at(0.8, 5.4, 14.6), look = at(0, 7, 24), fov = 44 })
	if not s.beat(1.05) then
		return
	end

	-- 6  down they all go, with a bow
	s.act("stand", 0.4)
	arms.sink(0.9)
	s.swim(function(t)
		return s.pose(at(0, mix(6.6, -14, ease("in", t / 0.95)), 1.5), UP, s.head()), 5, 0
	end)
	s.after(0.6, function()
		s.splash(at(0, 0.6, 1), 7)
		s.sound("splash", 1, 0.8)
		s.wave({ color = s.colors.hot, from = 4, to = 70, seconds = 1 })
		s.marksOff()
	end)
	shoot(s, 1.05, { from = at(13, 17, -46), to = at(11, 14, -42), look = at(0, 7, 6), lookTo = at(0, 5, 10), fov = 62 })
	if not s.beat(1.05) then
		return
	end
	rain.stop()
	flecks.stop()
	s.calmSea(1.4, "THE SEA CROWNED YOU...")
	s.after(1, function()
		gift.crown.fade(1, 0.35)
	end)
	s.beat(1.4)
end

local function goldCalm(s: Scene)
	local at = s.at
	s.stand()
	local coin = bigCoin(s)
	coin.show(true)
	local arms = crownArms(s)
	local gift = crowning(s)
	coinDrop(s, coin, at(1.7, s.top, 21.2))
	s.open(0.4)
	shoot(s, 2, { from = at(4.4, 3.6, 13.6), to = at(4, 3.5, 14.4), look = at(0.8, 4.5, 22.5), fov = 43 })
	if not s.beat(2) then
		return
	end
	local flecks = s.weather("snow", { color = s.paint.hot, color2 = s.paint.cool, size = 1.1 })
	s.sky("dusk", 3.6)
	arms.rise(0.3, 1.2)
	shoot(s, 3.6, { from = at(-9, 36, -60), to = at(-6, 40, -57), look = at(0, 7.5, 0), fov = 60 })
	if not s.beat(3.6) then
		return
	end
	coin.stop()
	local eye = at(3, 4.6, -18)
	krakenAt(s, at(0, 7.4, 3), eye, 1)
	s.sound("reveal", 0.7)
	shoot(s, 2.4, { from = at(3.4, 4.4, -18.6), to = eye, look = at(0, 7.4, 3), fov = 54 })
	if not s.beat(2.4) then
		return
	end
	krakenAt(s, at(0, 6.6, 1.5), s.head(), 0)
	gift.give(1.8, function()
		s.sound("chime", 1, 1.2)
		s.act("hold", 0.7)
	end)
	shoot(s, 2.8, { from = at(-21, 9.2, 10), to = at(-20, 9, 11), look = at(0, 7.6, 14), fov = 54 })
	if not s.beat(2.8) then
		return
	end
	arms.sink(1)
	flecks.stop()
	s.calmSea(1.7, "THE SEA CROWNED YOU...")
	s.after(1.2, function()
		gift.crown.fade(1, 0.45)
	end)
	s.beat(1.7)
end

---------------------------------------------------------------------------
-- Big Bang Whale: one dot
---------------------------------------------------------------------------
local DOT = V(0, 10, 0) -- where everything goes and everything comes from
local GALAXY = V(0, 39, 62)

-- things that were lying about: a boat, a palm, a crate, a ball, an umbrella, a bucket
local function lostThings(s: Scene): { any }
	local wood, red, white, green, sand = rgb(160, 108, 66), rgb(226, 88, 80), rgb(240, 236, 224), rgb(92, 170, 96), rgb(236, 206, 140)
	local art: { any } = {
		{ { 0, 0, 0, 6, 1.2, 2.6, wood }, { 0, 0.9, 0, 7.4, 0.7, 3, red }, { 0, 3, 0, 0.4, 4, 0.4, white }, { -1.1, 3.4, 0, 1.9, 2.4, 0.3, white } },
		{ { 0, 0, 0, 0.9, 5, 0.9, wood }, { 0, 2.8, 0, 4.6, 0.7, 1.4, green }, { 0, 2.8, 0, 1.4, 0.8, 4.6, green } },
		{ { 0, 0, 0, 2.4, 2.4, 2.4, sand }, { 0, 0, 0, 2.6, 0.5, 2.6, wood } },
		{ { 0, 0, 0, 1.6, 2.4, 1.6, red }, { 0, 0, 0, 2.4, 1.5, 1.5, white } },
		{ { 0, 0, 0, 0.3, 4, 0.3, white }, { 0, 2, 0, 4, 0.6, 4, red }, { 0, 2.5, 0, 2, 0.6, 2, white } },
		{ { 0, 0, 0, 1.5, 1.7, 1.5, rgb(104, 180, 214) }, { 0, 1.1, 0, 1.8, 0.4, 1.8, white } },
	}
	local list = {}
	for i, boxes in art do
		if s.low and i > 4 then
			break
		end
		list[i] = { rig = s.voxels(boxes, { hidden = true }), a = i / #art * TAU + 0.6, r = 17 + (i * 5) % 13, y = 3 + (i * 3) % 7 }
	end
	return list
end

-- a cloud of little cubes: pulled together (from far to nothing), or thrown out as new stars
local function starDust(s: Scene): any
	local items = {}
	local set = { s.paint.main, s.paint.hot, s.paint.cool, s.paint.pale }
	local n = if s.low then 12 else 38
	for i = 1, n do
		local y = -0.15 + 1.1 * (i - 0.5) / n
		local r = math.sqrt(math.max(1 - y * y, 0.05))
		local size = 0.45 + (i * 0.37) % 0.8
		table.insert(items, { rel = CFrame.new(math.cos(i * 2.39996) * r * 0.3, y * 0.3, math.sin(i * 2.39996) * r * 0.3), size = V(size, size, size), color = tone(set[i % 4 + 1]), material = NEON })
	end
	return s.rig(items, { at = CFrame.new(s.at(DOT.X, DOT.Y, DOT.Z)), hidden = true })
end

-- a galaxy of strokes; it stands in the sky over the beach
local function galaxySign(g: any, c: any): any
	local o = { group = "all" }
	local function arm(start: number, from: number, to: number, r0: number, r1: number): (number) -> (number, number)
		return function(k: number)
			local q = mix(from, to, k)
			local a = start - q * 3.7
			local r = mix(r0, r1, q ^ 0.85)
			return math.sin(a) * r, math.cos(a) * r
		end
	end
	g.span(0, 0.2)
	g.pixels({ ".mm.", "mwwm", "mwwm", ".mm." }, 1.35, { m = c.hot, w = CatchKit.PEARL }, 0, 0, { group = "all", layer = 2 })
	for i, color in { c.hot, c.main, c.cool } do
		g.span(0.1 + i * 0.2, 0.3 + i * 0.2)
		for side = 0, 1 do
			g.curve(arm(side * math.pi, (i - 1) / 3, i / 3, 2.6, 17.4), if g.low then 4 else 6, 2.5 - i * 0.55, color, o)
		end
	end
	g.span(0.3, 0.9)
	for side = 0, 1 do
		g.curve(arm(side * math.pi + 1.45, 0.1, 0.8, 2.6, 16), if g.low then 4 else 9, 0.6, c.cool, o)
	end
	g.span(0.4, 1)
	for i = 1, if g.low then 5 else 16 do -- stars between the arms
		local a, r = i * 2.39996, 5 + (i * 4.7) % 13
		local x, y, size = math.sin(a) * r, math.cos(a) * r, 0.45 + (i % 3) * 0.2
		g.line(x - size, y, x + size, y, size * 2, if i % 3 == 0 then CatchKit.PEARL elseif i % 3 == 1 then c.pale else c.hot, { group = "all", layer = 1 })
	end
	return {
		all = function(t)
			return CatchKit.turned(t * 0.16)
		end,
	}
end

-- the dot itself, always white
local function newDot(s: Scene): any
	return s.rig({ { rel = CFrame.identity, size = V(1, 1, 1), color = CatchKit.PEARL, material = NEON } }, { at = CFrame.new(s.at(DOT.X, DOT.Y, DOT.Z)), hidden = true })
end

local function swallow(s: Scene, things: { any }, dust: any, seconds: number)
	dust.show(true)
	for _, thing in things do
		thing.rig.show(true)
	end
	s.over(seconds, function(k)
		local pull = k ^ 2.4
		dust.spread(46 * (1 - pull))
		for i, thing in things do
			-- the near ones go first; round and round, smaller and smaller
			local q = math.clamp((k - i * 0.035) / 0.74, 0, 1) ^ 2.2
			local a = thing.a + q * 7
			local r = thing.r * (1 - q)
			thing.rig.scale(math.max(1.15 * (1 - q * 0.96), 0.03))
			thing.rig.place(CFrame.new(s.at(math.sin(a) * r, mix(thing.y, DOT.Y, q), math.cos(a) * r)) * CFrame.Angles(k * 3 + i, k * 5, i))
		end
	end, function()
		dust.hide()
		for _, thing in things do
			thing.rig.stop()
		end
	end)
end

-- across the galaxy, high over your head
local function acrossTheSky(s: Scene, seconds: number, eye: Vector3)
	local at = s.at
	s.resize(27)
	s.fly({ at(34, 16, 46), at(12, 31, 50), at(-12, 35, 49), at(-36, 26, 44) }, seconds, { ease = "linear", lens = eye, speed = 4, bank = 0.08 })
	s.ribbon(true)
end

local function bangFilm(s: Scene)
	local at = s.at
	s.stand()
	s.act("stand", 0)
	local dot = newDot(s)
	local night = s.rig({ { rel = CFrame.identity, size = V(500, 500, 1), color = Color3.new(0, 0, 0), material = NEON } }, { at = CFrame.new(at(0, 20, 7)), hidden = true })
	local drops = {}
	for i = 1, 3 do
		drops[i] = s.voxels({ { 0, 0, 0, 0.5, 0.5, 0.5, rgb(150, 206, 226) } }, { hidden = true })
	end
	local things = lostThings(s)
	local dust = starDust(s)
	s.signAt(s.upright(at(GALAXY.X, GALAXY.Y, GALAXY.Z)), 1.9, false)

	-- 1  a lovely evening. A drop of water falls... up
	s.open(0.5)
	for i, drop in drops do
		s.after(0.25 + i * 0.27, function()
			drop.show(true)
			s.sound("bubble", 0.7, 1.3 + i * 0.25)
			s.over(1.5, function(_, t)
				drop.place(CFrame.new(at(({ 1.7, -2, 0.9 })[i], 3.4 + 2 * t + 5 * t * t, 21.6)) * CFrame.Angles(t * 3, t * 2, 0))
			end)
		end)
	end
	shoot(s, 1.6, { from = at(-1.6, 5.2, 11.5), to = at(-1.2, 5, 13), look = at(0, 6, 24), lookTo = at(0, 6.9, 24), fov = 46 })
	if not s.beat(1.6) then
		return
	end

	-- 2  and then everything falls: into one dot
	dot.show(true)
	swallow(s, things, dust, 2.35)
	s.act("shock", 0.3)
	s.sky("night", 2.3)
	s.lights(0.1, 0.1, 0.15, 2.3)
	s.tint(rgb(170, 140, 255), 0.45, 2.2)
	s.duck(0, 6)
	s.sound("spinStart", 1, 0.7)
	s.sound("riser", 1.2, 0.58)
	s.sound("starship", 0.7, 0.6)
	s.shake(1, 2.3)
	s.over(2.35, function(k, t)
		local shiver = if s.calm then 0 else math.sin(t * 60) * 0.12 * k
		dot.place(CFrame.new(at(DOT.X + shiver, DOT.Y, DOT.Z)) * CFrame.Angles(t * 4, t * 5, 0))
		dot.scale(0.3 + 1.7 * k * k)
	end)
	for i = 0, if s.low then 3 else 6 do
		-- the light goes in as well
		local a = i / 7 * TAU
		local ray = s.ray(at(math.sin(a) * 60, 12 + 34 * math.abs(math.cos(a)), 26 + math.cos(a) * 20), at(DOT.X, DOT.Y, DOT.Z), { color = if i % 2 == 0 then s.paint.main else s.paint.hot, width = 7, width2 = 0.2, alpha = 1 })
		ray.fade(0.45, 1.8)
		s.after(2.35, ray.stop)
	end
	shoot(s, 2.35, { from = at(-15, 10.5, -37), to = at(-3, 12, -28), look = at(0, 8, 2), lookTo = at(0, 10, 0), fov = 72, fovTo = 34, ease = "in" })
	if not s.beat(2.35) then
		return
	end

	-- 3  nothing. No sound. One dot
	for _, name in { "riser", "starship", "spinStart" } do
		s.quiet(name)
	end
	for _, drop in drops do
		drop.stop()
	end
	night.show(true)
	dust.hide()
	s.lights(0, 0, 0)
	s.over(1.3, function(k, t)
		dot.place(CFrame.new(at(DOT.X, DOT.Y, DOT.Z)))
		-- it beats once, and gets smaller still
		dot.scale(mix(0.42, 0.1, smooth(k * 1.2)) + 0.16 * math.max(0, math.sin((t - 0.5) * 9)) * (if t > 0.5 and t < 0.85 then 1 else 0))
	end)
	s.after(0.5, function()
		s.sound("heartbeat", 1.2, 1.1)
	end)
	s.cam(1.35, { from = at(0, 10, -13), look = at(DOT.X, DOT.Y, DOT.Z), fov = 40, fit = false })
	if not s.beat(1.35) then
		return
	end

	-- 4  BANG
	night.stop()
	dot.stop()
	s.lights(1.25, 1.2, 1)
	s.tint(nil, 0, 0.2)
	s.flash(rgb(255, 246, 224), 0.9, 0.7)
	s.sound("impact", 1.4)
	s.sound("boom", 1.3, 0.8)
	s.sound("reveal", 1)
	s.sound("fanfare", 1)
	s.duck(0.3, 9)
	s.shake(4, 1)
	s.kick(16, 0.9)
	dust.show(true)
	s.over(1.5, function(k)
		dust.spread(58 * ease("out", k))
	end)
	for i, color in { s.colors.hot, s.colors.main, s.colors.cool } do
		s.after((i - 1) * 0.13, function()
			s.wave({ color = color, from = 3, to = 90, seconds = 1.1, width = 3 })
			s.puff(at(DOT.X, DOT.Y, DOT.Z), 60, { kind = if i == 2 then "spark" else "pixel", color = color:Lerp(Color3.new(1, 1, 1), 0.3), color2 = color, size = 1.6, speed = 46, life = 1.5, pull = 0 })
		end)
	end
	s.draw(1.1)
	s.over(0.45, function(k)
		s.resize(mix(2, s.studs, ease("out", k)))
	end)
	local eye = at(-3, 8, -45)
	local path = { at(0, 10, 0), at(5, 24, -2), at(-6, 15.5, -11) }
	s.swim(function(t)
		local pos, dir = bezier(path, 1 - (1 - math.clamp(t / 1.1, 0, 1)) ^ 2)
		return s.pose(pos, dir, eye, 0.1), 8, 0
	end)
	shoot(s, 1.15, { from = at(-1, 7.4, -39), to = eye, look = at(0, 13, 0), lookTo = at(-2, 18, 0), fov = 80, fovTo = 70, ease = "out" })
	if not s.beat(1.15) then
		return
	end

	-- 5  slowly now: the whale, and the sky it made
	s.slow(0.4, 0.1)
	s.sound("whoosh", 0.8, 0.5)
	s.ribbon(true)
	s.swim(function(t)
		local pos = at(-1.5 - t * 7, 15 + t * 0.8, -11)
		return s.pose(pos, V(-1, 0.1, -0.12), nil, 0), 3, 0
	end)
	shoot(s, 1.5, { from = at(-5, 9, -44), to = at(-7, 8.6, -41), look = at(-3.4, 17, -11), fov = 54, fovTo = 48 })
	if not s.beat(1.5) then
		return
	end
	s.swim(nil)
	s.eyeShot(0.8)
	if not s.beat(0.8) then
		return
	end

	-- 6  you under all of it
	s.slow(1, 0.05)
	s.act("hold", 0.3)
	s.sound("starship", 0.7, 0.9)
	acrossTheSky(s, 2.3, at(3, 3, 4))
	for i = 1, 3 do
		s.after(i * 0.55, function()
			s.puff(s.cf.Position + V(0, 6, 0), 40, { kind = "spark", color = s.paint.pale, color2 = s.paint.hot, size = 2.6, speed = 22, life = 1.4, pull = 8 })
			s.sound("chime", 0.6, 0.9 + i * 0.2)
		end)
	end
	shoot(s, 2.1, { from = at(5, 3.4, 5.5), to = at(3.6, 3, 2.5), look = at(0, 20, 42), lookTo = at(-1, 22, 42), fov = 78 })
	if not s.beat(2.1) then
		return
	end

	-- 7  back to where it came from, and the galaxy with it
	dust.stop()
	s.place(CFrame.lookAt(at(1, 24, 8), at(0, 40, 0)))
	s.resize(s.studs)
	s.act("stand", 0.4)
	s.dive(0.75)
	shoot(s, 0.95, { from = at(-10, 9, -42), look = at(0, 17, 0), lookTo = at(0, 5, 0), fov = 66 })
	if not s.beat(0.95) then
		return
	end
	s.calmSea(1.4, "A NEW SKY IS BORN...")
	s.twinkle(at(0, s.top + 8, 23), 3)
	s.beat(1.4)
end

local function bangCalm(s: Scene)
	local at = s.at
	s.stand()
	local dot = newDot(s)
	local things = lostThings(s)
	local dust = starDust(s)
	s.signAt(s.upright(at(GALAXY.X, GALAXY.Y, GALAXY.Z)), 1.9, false)
	s.open(0.6)
	s.sky("night", 3)
	dot.show(true)
	swallow(s, things, dust, 3)
	s.over(3, function(k)
		dot.scale(0.3 + 1.2 * k)
	end)
	shoot(s, 3.2, { from = at(-8, 8, -34), to = at(-5, 8.8, -31), look = at(0, 9.4, 0), fov = 56 })
	if not s.beat(3.2) then
		return
	end
	s.duck(0, 1.2)
	s.over(1, function(k)
		dot.scale(mix(1.5, 0.2, smooth(k)))
	end)
	if not s.beat(1.2) then
		return
	end
	dot.stop()
	s.duck(0.3, 8)
	s.sound("reveal", 0.7)
	s.sound("fanfare", 0.6)
	dust.show(true)
	s.over(3, function(k)
		dust.spread(58 * ease("out", k))
	end)
	s.draw(2.4)
	s.swim(function(t)
		local pos = at(1.5 - t * 1.4, 14 + math.sin(t) * 0.3, -10)
		return s.pose(pos, V(-1, 0.06, -0.12), nil, 0), 3, 0
	end)
	s.over(1.2, function(k)
		s.resize(mix(4, s.studs, smooth(k)))
	end)
	shoot(s, 3.6, { from = at(-3, 9, -45), to = at(-4.5, 8.8, -42), look = at(-2, 17, -10), fov = 56 })
	if not s.beat(3.6) then
		return
	end
	s.act("hold", 0.8)
	acrossTheSky(s, 4.4, at(3, 3, 4))
	shoot(s, 3.4, { from = at(4.4, 3.3, 4.6), to = at(3.8, 3.1, 3.4), look = at(0, 21, 42), fov = 78 })
	if not s.beat(3.4) then
		return
	end
	s.ribbon(false)
	dust.stop()
	s.calmSea(1.7, "A NEW SKY IS BORN...")
	s.beat(1.7)
end

---------------------------------------------------------------------------
-- Starmaker Ray: "MAKE A WISH..."
---------------------------------------------------------------------------
-- Its stars, in the order it hangs them: tail, one wing, the two horns, the other wing. x right, y up
local STARS = { { 0, -14 }, { 0, -1.8 }, { 8, 0.4 }, { 16, 1.7 }, { 8.8, 9.4 }, { 2.2, 15.2 }, { -2.2, 15.2 }, { -8.8, 9.4 }, { -16, 1.7 }, { -8, 0.4 } }
local PICTURE, PICTURE_SCALE = V(0, 38, 56), 1.45
local STAR_GAP = 0.36 -- seconds from star to star
local STAR_DRAW = 5.4 -- s.draw(this): star i is there after (i - 1) * STAR_GAP, the lines come at 4.65
local NOTES = { 0.75, 0.84, 0.94, 1.12, 1.26, 1.5, 1.68, 1.89, 2.24, 2.52 }

local function starPlace(s: Scene, i: number): Vector3
	local p = STARS[i]
	return s.at(PICTURE.X - p[1] * PICTURE_SCALE, PICTURE.Y + p[2] * PICTURE_SCALE, PICTURE.Z)
end

local function raySign(g: any, c: any): any
	local key = { h = c.hot, w = CatchKit.PEARL }
	g.span(0, #STARS * STAR_GAP / STAR_DRAW / 0.92)
	for i, p in STARS do
		-- three tiles each, so every star takes the same time
		g.pixels({ ".h.", "hhh", ".h." }, if i == 1 or i == 4 or i == 9 then 1.15 else 0.85, key, p[1], p[2], { layer = 3 })
	end
	g.span(4.65 / STAR_DRAW / 0.92, 1)
	for i = 1, #STARS do
		local a, b = STARS[i], if i == #STARS then STARS[2] else STARS[i + 1]
		g.line(a[1], a[2], b[1], b[2], 0.42, c.main, { layer = 1 })
	end
	for _, side in { -1, 1 } do -- the lines inside the wings
		g.line(side * 16, 1.7, side * 4, 6, 0.22, c.cool)
		g.line(side * 4, 6, 0, -1.8, 0.22, c.cool)
		g.line(side * 4, 6, side * 2.2, 15.2, 0.22, c.cool)
	end
	return {}
end

-- it hangs star after star; the ray is always where the next one appears
local function hangStars(s: Scene, eye: Vector3)
	local points = { s.at(0, 8, 28) }
	for i = 1, #STARS do
		table.insert(points, starPlace(s, i) - V(0, 0, 5))
	end
	s.resize(19)
	s.fly(points, STAR_GAP * #STARS, { ease = "linear", lens = eye, speed = 8 })
	s.after(STAR_GAP, function()
		s.draw(STAR_DRAW)
	end)
	for i = 1, #STARS do
		s.after(STAR_GAP * i, function()
			s.sound("chime", 0.75, NOTES[i])
			s.puff(starPlace(s, i) - V(0, 0, 2), 14, { kind = "spark", color = s.paint.hot, size = 2.4, speed = 12, life = 0.8, pull = 3 })
		end)
	end
end

-- nose up, its back to you, as big as the picture: it swims into its own stars
local function intoPicture(s: Scene, seconds: number)
	local from, to = s.at(0, 10, 20), s.at(PICTURE.X, PICTURE.Y, PICTURE.Z - 5)
	local wide = 32 * PICTURE_SCALE
	s.swim(function(t)
		local k = ease("out", t / seconds)
		local pos = from:Lerp(to, k) + V(math.sin(k * math.pi) * 5, 0, 0)
		return CFrame.fromMatrix(pos, -Vector3.xAxis, -Vector3.zAxis, -UP) * CFrame.Angles(0, 0, math.sin(k * math.pi) * 0.4), mix(8, 2.2, k), 0
	end)
	s.over(seconds, function(k)
		s.resize(mix(12, wide, ease("out", k)))
	end)
end

-- the first star: a present for you
local function newStar(s: Scene): any
	return s.voxels({ "..h..", ".hph.", "hpwph", ".hph.", "..h.." }, { cell = 0.34, depth = 1, neon = "hpw", hidden = true })
end

local function starFilm(s: Scene)
	local at = s.at
	s.stand()
	s.act("stand", 0)
	local star = newStar(s)
	s.signAt(s.upright(at(PICTURE.X, PICTURE.Y, PICTURE.Z)), PICTURE_SCALE, false)
	s.tint(rgb(176, 170, 240), 0.3, 0)

	-- 1  from high above: somebody glides through the dark ring, and gold falls off its wings
	local high = 58 * s.fit(1.9)
	local up = at(0, high, -4)
	s.fly({ at(15, 4.5, -44), at(6, 5, -14), at(-5, 6, 8), at(-13, 9, 30) }, 2.1, { lens = up, speed = 5, ease = "linear" })
	s.ribbon(true)
	s.open(0.6)
	s.sound("whoosh", 0.6, 0.5)
	s.beats("chime", 3, 0.55, 0.4, 0.75, 0.12)
	s.shot(1.9, function(_, k)
		return CFrame.lookAt(up + V(0, -4 * k, 0), at(0, 0, -3.9), Vector3.zAxis) * CFrame.Angles(0, 0, 0.2 - 0.25 * k), 46
	end)
	if not s.beat(1.9) then
		return
	end

	-- 2  behind it, close: its whole back full of stars
	s.fly({ at(16, 6, 14), at(9, 7.5, 0), at(-2, 9, -7), at(-9, 9.5, 2) }, 1.8, { speed = 4.5, ease = "linear", bank = 0.12 })
	s.sound("starship", 0.4, 1.2)
	s.ride(1.4, V(0.35, 0.78, 0.95), { to = V(-0.2, 0.95, 0.8), fov = 60, ahead = 0.05 })
	if not s.beat(1.4) then
		return
	end

	-- 3  it stops before you, very quietly, and gives you a star
	s.ribbon(false)
	s.duck(0.05, 1.4)
	s.resize(12)
	local bow = at(0, 9.6, 12.5)
	s.swim(function(t)
		return CFrame.lookAt(bow + V(0, math.sin(t * 2) * 0.3, 0), s.head() + V(0, -1, 0)), 3, 0
	end)
	s.act("hold", 0.5)
	star.show(true)
	s.sound("chime", 0.9, 1.5)
	s.over(1.15, function(k, t)
		local hands: Vector3 = s.show.actor.hands()
		star.place(CFrame.new((bow + V(0, -0.6, 4)):Lerp(hands + V(0, 1.1, 0), smooth(k * 1.5))) * CFrame.Angles(0, t * 4, 0))
	end)
	shoot(s, 1.15, { from = at(-15, 8, 13), to = at(-13, 7.6, 14.5), look = at(0, 8.4, 18.8), fov = 56, fovTo = 50 })
	if not s.beat(1.15) then
		return
	end

	-- 4  you let it fly: that was the first. With every beat of its wings comes another
	s.duck(0.3, 9)
	s.sound("whoosh", 1, 1.1)
	s.ribbon(true)
	star.move(STAR_GAP, CFrame.new(starPlace(s, 1)), "smooth", function()
		star.stop()
	end)
	local eye = at(3.5, 3.4, -1)
	hangStars(s, eye)
	shoot(s, 3.95, { from = at(5, 3.2, 1.5), to = at(3, 3, -3), look = at(0, 20, 42), lookTo = at(0, 24.5, 44), fov = 68, fovTo = 72 })
	if not s.beat(3.95) then
		return
	end

	-- 5  a look at its back, while the last star still shivers
	s.swim(nil)
	s.sideShot(0.8)
	s.sound("bubble", 0.4, 1.6)
	if not s.beat(0.8) then
		return
	end

	-- 6  lines from star to star, and it fits
	s.ribbon(false)
	s.sound("riser", 0.9, 1.35)
	intoPicture(s, 1)
	shoot(s, 1.95, { from = at(3, 3, -7), to = at(1, 3.2, -12), look = at(0, 24, 44), fov = 70, fovTo = 66 })
	s.after(1, function()
		s.sound("impact", 1)
		s.sound("reveal", 1.1)
		s.sound("fanfare", 0.8)
		s.flash(rgb(255, 240, 190), 0.6, 0.5)
		s.shake(1.4, 0.5)
		s.marks(0.6, { both = true, quiet = true })
		s.tint(nil, 0, 0.3)
		for _, i in { 1, 4, 6, 7, 9 } do
			s.puff(starPlace(s, i) - V(0, 0, 6), 16, { kind = "spark", color = s.paint.hot, size = 4, speed = 16, life = 1.2, pull = 4 })
		end
	end)
	if not s.beat(1.95) then
		return
	end

	-- 7  the picture falls down as a rain of stars, and the ray with it
	s.wipe(0.5)
	s.weather("snow", { much = 2.4, color = s.paint.hot, color2 = s.paint.pale, size = 1.5 })
	s.marksOff()
	s.act("stand", 0.4)
	s.place(CFrame.lookAt(at(2, 22, 12), at(0, 40, 0)))
	s.resize(s.studs)
	s.ribbon(true)
	s.dive(0.7)
	shoot(s, 0.9, { from = at(-9, 8.6, -38), look = at(0, 15, 2), lookTo = at(0, 5, 2), fov = 64 })
	if not s.beat(0.9) then
		return
	end
	s.calmSea(1.5, "MAKE A WISH...")
	s.beat(1.5)
end

local function starCalm(s: Scene)
	local at = s.at
	s.stand()
	s.signAt(s.upright(at(PICTURE.X, PICTURE.Y, PICTURE.Z)), PICTURE_SCALE, false)
	local up = at(0, 58 * s.fit(1.9), -4)
	s.fly({ at(13, 5, -30), at(5, 5.5, -10), at(-4, 6, 6), at(-10, 8, 20) }, 3, { lens = up, speed = 4, ease = "linear" })
	s.open(1)
	s.sound("chime", 0.5, 0.75)
	s.shot(2.5, function()
		return CFrame.lookAt(up, at(0, 0, -3.9), Vector3.zAxis), 46
	end)
	if not s.beat(2.5) then
		return
	end
	s.act("hold", 1)
	hangStars(s, at(3.5, 3.4, -4))
	shoot(s, 5.4, { from = at(4, 3.1, -4), to = at(3, 3, -6), look = at(0, 23.5, 44), fov = 72 })
	if not s.beat(3.8) then
		return
	end
	s.swim(function(t)
		local a, b = starPlace(s, #STARS) - V(0, 0, 5), at(-8, 30, 44)
		local pos = a:Lerp(b, smooth(t / 1.4))
		return s.pose(pos, V(-1, 0.1, -0.2), at(3, 3, -5)), 3, 0
	end)
	if not s.beat(1.6) then
		return
	end
	intoPicture(s, 1.8)
	s.sound("reveal", 0.7)
	s.sound("fanfare", 0.5)
	shoot(s, 3.4, { from = at(2, 3, -8), to = at(1, 3.2, -10.5), look = at(0, 24, 44), fov = 68 })
	if not s.beat(3.4) then
		return
	end
	s.wipe(0.8)
	s.weather("snow", { color = s.paint.hot, color2 = s.paint.pale, size = 1.4 })
	s.calmSea(1.7, "MAKE A WISH...")
	s.beat(1.7)
end

---------------------------------------------------------------------------
return {
	["Nessie"] = {
		words = "NOBODY WILL BELIEVE YOU...",
		sky = "dawn",
		length = 18,
		colors = { main = rgb(84, 158, 112), hot = rgb(168, 214, 164), cool = rgb(120, 176, 178), dark = rgb(18, 30, 30), pale = rgb(216, 230, 216) },
		film = nessieFilm,
		calm = nessieCalm,
	},
	["Sunken Sun Turtle"] = {
		words = "YOU WOKE THE SUN...",
		sky = "night",
		length = 16,
		colors = { main = rgb(255, 190, 60), hot = rgb(255, 118, 40), cool = rgb(255, 92, 72), dark = rgb(44, 16, 22), pale = rgb(255, 236, 178) },
		sigil = sunSign,
		film = sunFilm,
		calm = sunCalm,
	},
	["Phantom Megalodon"] = {
		words = "IT SWAM RIGHT THROUGH YOU...",
		sky = "night",
		length = 20,
		colors = { main = rgb(116, 190, 236), hot = rgb(92, 224, 236), cool = rgb(112, 130, 214), dark = rgb(10, 16, 36), pale = rgb(212, 236, 248) },
		sigil = jawSign,
		film = ghostFilm,
		calm = ghostCalm,
	},
	["Golden Kraken"] = {
		words = "THE SEA CROWNED YOU...",
		sky = "golden",
		length = 15,
		colors = { main = rgb(240, 178, 44), hot = rgb(255, 214, 96), cool = rgb(204, 122, 36), dark = rgb(44, 24, 12), pale = rgb(255, 242, 196) },
		film = goldFilm,
		calm = goldCalm,
	},
	["Big Bang Whale"] = {
		words = "A NEW SKY IS BORN...",
		sky = "golden",
		length = 18,
		colors = { main = rgb(255, 200, 104), hot = rgb(255, 104, 190), cool = rgb(128, 116, 250), dark = rgb(22, 12, 44), pale = rgb(255, 240, 216) },
		sigil = galaxySign,
		film = bangFilm,
		calm = bangCalm,
	},
	["Starmaker Ray"] = {
		words = "MAKE A WISH...",
		sky = "night",
		length = 16,
		colors = { main = rgb(150, 116, 246), hot = rgb(255, 220, 104), cool = rgb(98, 92, 214), dark = rgb(18, 10, 44), pale = rgb(255, 246, 220) },
		sigil = raySign,
		film = starFilm,
		calm = starCalm,
	},
}
