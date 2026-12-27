-- The film kit: everything a cutscene for a rare fish is made of. client/RareCatch picks the scene (the
-- "act") of a fish, client/CatchActs/* hold the acts, and this file gives them their tools.
--
-- An act is a table: { words, sigil?, sky?, colors?, length?, film = function(s), calm = function(s) }.
--   local function film(s)
--       s.hook()                                   -- you pull on a line of light
--       if not s.beat(1) then return end           -- wait; false = skipped or closed: get out at once
--       ...
--       s.calmSea(1.4)                             -- the quiet end SizeUp starts from (says the words)
--       s.beat(1.4)
--   end
-- `s` (the scene) comes from CatchKit.begin. Everything it makes lives in s.box or in the block pool and
-- CatchKit.finish takes it all back, whenever the film ends. Nothing here starts threads: one tick (the
-- end of `begin`) moves it all, and a mistake in a callback only ends that callback.
--
-- Places: s.at(x, y, z) with x = to the LEFT of the picture, y = up from the water, z = toward the beach.
-- The ring is s.R = 24 round the middle, its stone is s.top high; the camera stands at z = -30 or less and
-- looks to +z. Keep things over y = 0.5 (the sea is glass: see-through things vanish behind it).
--
-- Time: s.beat, s.after and the camera run on the real clock. Everything that moves (s.swim, s.over,
-- s.tick, rigs, chains, water, particles) runs on the scene's own clock, which s.slow can slow or stop.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local CatchStage = require(script.Parent.CatchStage)
local Impact = require(script.Parent.Impact)
local Music = require(script.Parent.Music)
local Sfx = require(script.Parent.Sfx)
local Sky = require(script.Parent.Sky)
local Ui = require(script.Parent.Ui)

local CatchKit = {}

local rgb = Color3.fromRGB
local V = Vector3.new
local NEON = Enum.Material.Neon
local SMOOTH = Enum.Material.SmoothPlastic
local WHITE = Color3.new(1, 1, 1)
local PEARL = rgb(184, 178, 162) -- (neon comes out brighter than its colour: this one reads as white)
local UP = Vector3.yAxis
local TAU = math.pi * 2
local AWAY = CFrame.new(0, -260, -62) -- where resting blocks wait
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local BUBBLE = "rbxasset://textures/whiteCircle.png"
local SQUARE = "rbxasset://textures/particles/SquareParticle.png"
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local tone = CatchStage.tone

CatchKit.PEARL = PEARL
CatchKit.tone = tone

-- times of day for s.sky
CatchKit.SKY = { sunrise = 0, morning = 0.065, day = 0.3, golden = 0.575, sunset = 0.62, dusk = 0.655, night = 0.82, dawn = 0.975 }

---------------------------------------------------------------------------
-- Little helpers
---------------------------------------------------------------------------
local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end
CatchKit.smooth = smooth

local function mix(a: number, b: number, k: number): number
	return a + (b - a) * k
end
CatchKit.mix = mix

-- 0..1 -> 0..1
local EASE: { [string]: (number) -> number } = {
	linear = function(k)
		return k
	end,
	smooth = smooth,
	["in"] = function(k)
		return k * k * k
	end,
	out = function(k)
		return 1 - (1 - k) ^ 3
	end,
	back = function(k) -- a little too far, then home
		local q = k - 1
		return 1 + 2.7 * q ^ 3 + 1.7 * q ^ 2
	end,
	bounce = function(k)
		return 1 - math.abs(math.cos(k * math.pi * 2.5)) * (1 - k) ^ 2
	end,
	snap = function(k) -- waits, then jumps
		return smooth((k - 0.6) / 0.25)
	end,
}
local function ease(name: string?, k: number): number
	return (EASE[name or "smooth"] or smooth)(math.clamp(k, 0, 1))
end
CatchKit.ease = ease

-- a darker (k < 0) or lighter (k > 0) step of a colour, for the 2-3 tones of a pixel prop
local function shade(c: Color3, k: number): Color3
	return if k < 0 then c:Lerp(rgb(12, 14, 30), -k) else c:Lerp(rgb(255, 250, 238), k)
end
CatchKit.shade = shade

local function bezier(p: { Vector3 }, k: number): (Vector3, Vector3)
	local a, b = p[1]:Lerp(p[2], k), p[2]:Lerp(p[3], k)
	local d = b - a
	return a:Lerp(b, k), if d.Magnitude > 1e-3 then d.Unit else UP
end
CatchKit.bezier = bezier

-- a smooth way through all the points: place and direction at k = 0..1
local function along(p: { Vector3 }, k: number): (Vector3, Vector3)
	local n = #p
	if n < 2 then
		return p[1] or Vector3.zero, UP
	end
	local q = math.clamp(k, 0, 1) * (n - 1)
	local i = math.min(math.floor(q) + 1, n - 1)
	local t = q - (i - 1)
	local b, c = p[i], p[i + 1]
	local a, d = p[i - 1] or (b * 2 - c), p[i + 2] or (c * 2 - b)
	local pos = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t)
	local dir = 0.5 * ((c - a) + 2 * (2 * a - 5 * b + 4 * c - d) * t + 3 * (3 * b - a - 3 * c + d) * t * t)
	return pos, if dir.Magnitude > 1e-3 then dir.Unit else UP
end
CatchKit.along = along

local function piece(parent: Instance?, class: string, props: { [string]: any }): BasePart
	local p = Instance.new(class) :: any
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Material = NEON
	for k, v in props do
		p[k] = v
	end
	p.Parent = parent
	return p
end

local function numbers(...: number): NumberSequence
	local list, keys = { ... }, {}
	for i = 1, #list, 2 do
		table.insert(keys, NumberSequenceKeypoint.new(list[i], list[i + 1]))
	end
	return NumberSequence.new(keys)
end

---------------------------------------------------------------------------
-- The block pool: plain cubes, kept between scenes
---------------------------------------------------------------------------
type Stock = { folder: Folder, free: { BasePart } }
local stock: Stock? = nil

local function openStock(box: Instance): Stock
	local old = stock
	-- (when somebody destroyed the last scene's folder the blocks went with it)
	if old and pcall(function()
		old.folder.Parent = box
	end) and old.folder.Parent == box then
		return old
	end
	local folder = Instance.new("Folder")
	folder.Name = "Blocks"
	folder.Parent = box
	local new = { folder = folder, free = {} }
	stock = new
	return new
end

---------------------------------------------------------------------------
-- The pen: a sign is a list of strokes on the water, planned first and built a few parts at a time.
-- x = right and y = up as you see it from above (the camera looks from the sea to the beach).
---------------------------------------------------------------------------
type Stroke = {
	class: string,
	size: Vector3,
	rel: CFrame, -- finished place on the plane
	color: Color3,
	from: Vector3?, -- a line grows out of this point
	dir: Vector3,
	mid: Vector3, -- anything else pops up out of this one
	at: number, -- 0..1 of the drawing
	group: string?, -- keeps moving after it is drawn
	part: BasePart?,
	done: boolean,
	cut: boolean?, -- left out: there were too many
}
type Look = { layer: number?, group: string? } -- layer = higher lies on top, group = moves after it is drawn

local THICK = 0.08

-- `fine` = how many of the planned strokes a curve gets; the ready signs thin out their dotted circles too
local function newPen(fine: number, dots: boolean)
	local items: { { Stroke } } = {} -- strokes that appear together
	local g = { strokes = {} :: { Stroke }, items = items }
	local spanFrom, spanTo, first = 0, 1, 1

	local function close()
		local n = #items - first + 1
		for i = first, #items do
			for _, st in items[i] do
				st.at = spanFrom + (spanTo - spanFrom) * (i - first) / math.max(n, 1)
			end
		end
		first = #items + 1
	end
	-- what is drawn from here on appears between these two moments (0..1)
	function g.span(from: number, to: number)
		close()
		spanFrom, spanTo = from, to
	end
	g.close = close

	local function flat(x: number, y: number, o: Look?): Vector3
		return V(-x, ((o and o.layer) or 0) * 0.05, y)
	end
	local function add(item: { Stroke })
		table.insert(items, item)
		for _, st in item do
			table.insert(g.strokes, st)
		end
	end

	function g.line(x1: number, y1: number, x2: number, y2: number, wide: number, color: Color3, o: Look?)
		local a, b = flat(x1, y1, o), flat(x2, y2, o)
		local len = (b - a).Magnitude
		if len < 0.01 then
			return
		end
		local dir = (b - a) / len
		add({ { class = "Part", size = V(len, THICK, wide), rel = CFrame.fromMatrix((a + b) / 2, dir, UP, dir:Cross(UP)), color = color, from = a, dir = dir, mid = (a + b) / 2, at = 0, group = o and o.group, done = false } })
	end
	-- fn(k) -> x, y for k = 0..1, drawn like a pen would
	function g.curve(fn: (number) -> (number, number), n: number, wide: number | ((number) -> number), color: Color3, o: Look?)
		n = math.max(math.min(n, 6), math.ceil(n * fine))
		local x0, y0 = fn(0)
		for i = 1, n do
			local x, y = fn(i / n)
			local w = if type(wide) == "function" then wide((i - 0.5) / n) else wide
			-- a little too long, so the corners close
			local dx, dy = x - x0, y - y0
			local d = math.max(math.sqrt(dx * dx + dy * dy), 1e-3)
			local e = w * 0.22 / d
			g.line(x0 - dx * e, y0 - dy * e, x + dx * e, y + dy * e, w, color, o)
			x0, y0 = x, y
		end
	end
	-- from the top, clockwise
	function g.circle(r: number, n: number, wide: number, color: Color3, o: Look?)
		g.curve(function(k)
			return math.sin(k * TAU) * r, math.cos(k * TAU) * r
		end, n, wide, color, o)
	end
	-- a dotted circle; `long` along it, or across it when `across`
	function g.dashes(r: number, n: number, long: number, wide: number, color: Color3, o: Look?, across: boolean?)
		if dots then
			n = math.ceil(n * fine)
		end
		for i = 0, n - 1 do
			local a = i / n * TAU
			local s, c = math.sin(a), math.cos(a)
			if across then
				g.line(s * (r - long / 2), c * (r - long / 2), s * (r + long / 2), c * (r + long / 2), wide, color, o)
			else
				g.line(s * r - c * long / 2, c * r + s * long / 2, s * r + c * long / 2, c * r - s * long / 2, wide, color, o)
			end
		end
	end
	function g.disc(x: number, y: number, r: number, color: Color3, o: Look?)
		local at = flat(x, y, o)
		add({ { class = "Cylinder", size = V(THICK, r * 2, r * 2), rel = CFrame.new(at) * CFrame.Angles(0, 0, math.pi / 2), color = color, dir = UP, mid = at, at = 0, group = o and o.group, done = false } })
	end
	-- a filled triangle: two wedges lying on their side
	function g.tri(x1: number, y1: number, x2: number, y2: number, x3: number, y3: number, color: Color3, o: Look?)
		local a, b, c = flat(x1, y1, o), flat(x2, y2, o), flat(x3, y3, o)
		local mid = (a + b + c) / 3
		local ab, ac, bc = b - a, c - a, c - b
		-- the longest side has to be b-c
		if ab:Dot(ab) > ac:Dot(ac) and ab:Dot(ab) > bc:Dot(bc) then
			a, c = c, a
		elseif ac:Dot(ac) > bc:Dot(bc) and ac:Dot(ac) > ab:Dot(ab) then
			a, b = b, a
		end
		ab, ac, bc = b - a, c - a, c - b
		local right = ac:Cross(ab).Unit
		local up = bc:Cross(right).Unit
		local back = bc.Unit
		local tall = math.abs(ab:Dot(up))
		local group = o and o.group
		add({
			{ class = "WedgePart", size = V(THICK, tall, math.abs(ab:Dot(back))), rel = CFrame.fromMatrix((a + b) / 2, right, up, back), color = color, dir = UP, mid = mid, at = 0, group = group, done = false },
			{ class = "WedgePart", size = V(THICK, tall, math.abs(ac:Dot(back))), rel = CFrame.fromMatrix((a + c) / 2, -right, up, -back), color = color, dir = UP, mid = mid, at = 0, group = group, done = false },
		})
	end
	-- a long four-pointed twinkle
	function g.star(x: number, y: number, r: number, color: Color3, o: Look?)
		local q = r * 0.2
		g.tri(x - q, y, x + q, y, x, y + r, color, o)
		g.tri(x - q, y, x + q, y, x, y - r, color, o)
		g.tri(x, y - q, x, y + q, x + r * 0.72, y, color, o)
		g.tri(x, y - q, x, y + q, x - r * 0.72, y, color, o)
	end
	-- a pixel picture: rows of characters, the top row first, one tile per run of the same letter.
	-- key = { [letter] = Color3 }; spaces and dots stay empty; cell = studs per pixel; (x, y) = its middle
	function g.pixels(rows: { string }, cell: number, key: { [string]: Color3 }, x: number?, y: number?, o: Look?)
		local wide = 0
		for _, row in rows do
			wide = math.max(wide, #row)
		end
		for i, row in rows do
			local c = 1
			while c <= #row do
				local letter = row:sub(c, c)
				local last = c
				while row:sub(last + 1, last + 1) == letter do
					last += 1
				end
				local color = key[letter]
				if color and letter ~= " " and letter ~= "." then
					local at = flat((x or 0) + ((c + last - 1) / 2 - wide / 2) * cell, (y or 0) + (#rows / 2 - i + 0.5) * cell, o)
					add({ { class = "Part", size = V((last - c + 1) * cell * 0.98, THICK, cell * 0.98), rel = CFrame.new(at), color = color, dir = UP, mid = at, at = 0, group = o and o.group, done = false } })
				end
				c = last + 1
			end
		end
	end
	return g
end

---------------------------------------------------------------------------
-- The ready signs (an act can draw its own). They fit in a circle of 18.4 studs. The fish hangs over the middle (about 5 studs), so
-- what matters is drawn round it. `c` = { main, hot, cool, dark }. What a sign returns moves its
-- groups: fn(seconds, spin) -> CFrame, + turns against the clock; `spin` grows until the burst.
---------------------------------------------------------------------------
local SIGILS: { [string]: (any, any) -> { [string]: (number, number) -> CFrame } } = {}

local function turned(angle: number): CFrame
	return CFrame.Angles(0, angle, 0)
end
CatchKit.turned = turned
CatchKit.SIGILS = SIGILS

-- Chronosail: twelve moons for hours (full at the top, new at the bottom), a tide that runs round, a
-- ship's wheel, and two hands that run backwards
-- (many blocks fly in its film as well, so it is a thin one: about 110 strokes, 50 on slow phones)
SIGILS.clock = function(g, c)
	g.span(0, 0.35)
	g.circle(18.2, 36, 0.42, c.main)
	if not g.few then
		g.span(0.12, 0.42)
		g.circle(12.7, 24, 0.22, c.cool)
	end
	g.span(0.2, 0.72)
	for i = 0, 11, if g.few then 2 else 1 do
		local a = i / 12 * TAU
		local s, k = math.sin(a), math.cos(a)
		local lit = 1 - math.min(i, 12 - i) / 6
		g.disc(s * 15.45, k * 15.45, 1.5, PEARL, { layer = 2 })
		if lit < 1 then
			-- the shadow slides over along the circle, the other way on the way back
			local off = lit * 2.9 * (if i <= 6 then 1 else -1)
			g.disc(s * 15.45 + k * off, k * 15.45 - s * off, 1.55, c.dark, { layer = 3 })
		end
	end
	if not g.few then
		g.span(0.35, 0.8)
		g.curve(function(k)
			local r = 10.6 + 0.7 * math.sin(k * TAU * 5)
			return math.sin(k * TAU) * r, math.cos(k * TAU) * r
		end, 36, 0.3, c.cool, { group = "tide" })
	end
	g.span(0.5, 0.85)
	g.circle(7.4, 22, 0.5, c.main, { group = "wheel" })
	local spokes = if g.few then 4 else 8
	for i = 0, spokes - 1 do
		local a = i / spokes * TAU
		g.line(math.sin(a) * 2, math.cos(a) * 2, math.sin(a) * 9.4, math.cos(a) * 9.4, 0.5, c.main, { group = "wheel" })
	end
	g.span(0.8, 0.95)
	for _, hand in { { "long", 12.2, 0.6, 1.15 }, { "short", 8.4, 0.95, 1.5 } } do
		local o = { group = hand[1], layer = 5 }
		local tip, w, head = hand[2], hand[3], hand[4]
		g.line(0, -3.4, 0, tip - 3.2, w, c.hot, o)
		g.tri(-head, tip - 3.6, head, tip - 3.6, 0, tip, c.hot, o)
		g.tri(-head, tip - 3.6, head, tip - 3.6, 0, tip - 5, c.hot, o)
		g.disc(0, -3.4, head * 0.62, c.hot, o)
	end
	g.disc(0, 0, 1.1, PEARL, { layer = 6 })
	return {
		tide = function(t)
			return turned(-t * 0.35)
		end,
		wheel = function(_, spin)
			return turned(spin * 0.4)
		end,
		long = function(_, spin)
			return turned(-1 + spin * 2.4)
		end,
		short = function(_, spin)
			return turned(1.15 + spin * 0.55)
		end,
	}
end

-- world 1: the trident between two rows of waves
SIGILS.trident = function(g, c)
	g.span(0, 0.35)
	g.circle(18.2, 44, 0.42, c.main)
	g.span(0.1, 0.45)
	g.dashes(16.7, 36, 1.3, 0.22, c.cool, { group = "ring" })
	g.span(0.25, 0.7)
	for row = 0, 3 do
		local y = -8.5 + row * 3.6
		local reach = math.sqrt(15.4 ^ 2 - y * y)
		for _, side in { -1, 1 } do
			local x0 = 3.6 + row * 0.5
			if reach - x0 > 2 then
				g.curve(function(k)
					local x = mix(x0, reach, k)
					return side * x, y + math.abs(math.sin((x - x0) * 0.85)) * 1.1
				end, 12, 0.3, c.cool)
			end
		end
	end
	g.span(0.45, 0.75)
	g.line(0, -14.6, 0, 6, 1.1, c.main, { layer = 1 })
	g.curve(function(k)
		local x = mix(-6.6, 6.6, k)
		return x, 3.4 + (math.abs(x) / 6.6) ^ 2.4 * 4
	end, 14, 1, c.main, { layer = 1 })
	for _, x in { -6.6, 0, 6.6 } do
		g.line(x, 6, x, 11.2, 1, c.main, { layer = 1 })
	end
	g.span(0.75, 1)
	g.disc(0, -15, 1.25, c.hot, { layer = 2 })
	for _, x in { -6.6, 6.6 } do
		g.tri(x - 1.6, 10, x + 1.6, 10, x, 14.4, c.hot, { layer = 2 })
		g.tri(x - 1.6, 10, x + 1.6, 10, x, 8.6, c.hot, { layer = 2 })
	end
	g.tri(-2, 11, 2, 11, 0, 16.4, c.hot, { layer = 2 })
	g.tri(-2, 11, 2, 11, 0, 9.4, c.hot, { layer = 2 })
	for _, x in { -3.3, 3.3 } do
		g.disc(x, 7.6, 0.6, PEARL, { layer = 2 })
	end
	return {
		ring = function(t, spin)
			return turned(-t * 0.25 - spin * 0.25)
		end,
	}
end

-- world 2: a star map with a whale in it, and a comet going round
SIGILS.stars = function(g, c)
	local P = { { -12.6, -0.6 }, { -8.6, 5.2 }, { -1, 7.4 }, { 6, 4.6 }, { 9.6, -0.8 }, { 14.2, 4.4 }, { 14.6, -5 }, { 4.6, -5.6 }, { -3, -7.4 }, { -9.4, -5.4 }, { -5, -13.4 } }
	local LINKS = { { 1, 2 }, { 2, 3 }, { 3, 4 }, { 4, 5 }, { 5, 6 }, { 6, 7 }, { 7, 5 }, { 5, 8 }, { 8, 9 }, { 9, 10 }, { 10, 1 }, { 9, 11 }, { 10, 11 } }
	g.span(0, 0.35)
	g.circle(18.2, 44, 0.42, c.main)
	g.span(0.1, 0.4)
	g.dashes(16.4, 48, 0.9, 0.2, c.cool, { group = "ring" }, true)
	g.span(0.15, 0.9)
	for i = 1, if g.low then 14 else 26 do -- far little stars, always the same ones
		local a, r = i * 2.39996, 4 + (i * 7.3) % 11.4
		g.disc(math.sin(a) * r, math.cos(a) * r, 0.12 + (i % 3) * 0.07, c.cool)
	end
	g.span(0.3, 0.8)
	for _, l in LINKS do
		local a, b = P[l[1]], P[l[2]]
		g.line(a[1], a[2], b[1], b[2], 0.26, c.main, { layer = 1 })
	end
	g.span(0.35, 0.95)
	for i, p in P do
		if i % 3 == 1 or i == 6 then
			g.star(p[1], p[2], 2.3, c.hot, { layer = 2 })
		end
		g.disc(p[1], p[2], if i % 3 == 1 then 0.6 else 0.5, PEARL, { layer = 3 })
	end
	g.disc(-8.6, 1.6, 0.55, c.hot, { layer = 3 }) -- its eye
	g.span(0.8, 1)
	g.disc(0, 14.4, 0.75, PEARL, { group = "comet", layer = 4 })
	for i = 1, 6 do
		local a, b = -(i - 1) * 0.11, -i * 0.11
		g.line(math.sin(a) * 14.4, math.cos(a) * 14.4, math.sin(b) * 14.4, math.cos(b) * 14.4, 1.1 - i * 0.16, c.hot, { group = "comet", layer = 3 })
	end
	return {
		ring = function(t)
			return turned(t * 0.2)
		end,
		comet = function(t, spin)
			return turned(-t * 0.8 - spin * 1.6)
		end,
	}
end

-- world 3: the eye of the dream; the fish is its pupil
SIGILS.eye = function(g, c)
	local function lid(top: number)
		return function(k: number)
			local x = mix(-15.6, 15.6, k)
			return x, top * (1 - (math.abs(x) / 15.6) ^ 1.9)
		end
	end
	local function taper(w: number)
		return function(k: number)
			return w * (0.35 + 0.65 * math.sin(k * math.pi))
		end
	end
	g.span(0, 0.35)
	g.circle(18.2, 44, 0.42, c.main)
	g.span(0.15, 0.45)
	g.curve(lid(8.8), 26, taper(0.95), c.main, { layer = 2 })
	g.span(0.25, 0.55)
	g.curve(lid(-8.2), 26, taper(0.7), c.main, { layer = 2 })
	g.span(0.35, 0.6)
	g.curve(function(k)
		local x = mix(-12.6, 12.6, k)
		return x, 11.2 * (1 - (math.abs(x) / 15.6) ^ 2.1)
	end, 18, taper(0.34), c.cool)
	g.span(0.45, 0.7)
	g.circle(7.1, 28, 0.7, c.hot, { layer = 1 })
	g.disc(0, 0, 6.8, c.hot:Lerp(c.dark, 0.72))
	g.span(0.55, 0.85)
	g.dashes(5.5, if g.low then 14 else 22, 2.2, 0.24, c.hot, { layer = 2, group = "iris" }, true)
	g.span(0.65, 0.95)
	for i = -4, 4 do -- lashes
		local x = i * 3
		local y = 11.2 * (1 - (math.abs(x) / 15.6) ^ 2.1)
		local long = 3.6 - math.abs(i) * 0.35
		local lean = i * 0.17
		g.line(x + math.sin(lean) * 0.7, y + 0.7, x + math.sin(lean) * long, y + math.cos(lean) * long, 0.42, c.main)
	end
	for i = -2, 2 do -- tears
		local x = i * 3.6
		local y = -8.2 * (1 - (math.abs(x) / 15.6) ^ 1.9) - 2.6 - (2 - math.abs(i)) * 0.7
		g.disc(x, y, 0.62, c.cool)
		g.tri(x - 0.52, y + 0.3, x + 0.52, y + 0.3, x, y + 1.9, c.cool)
	end
	g.span(0.9, 1)
	g.disc(3.4, 3.9, 1.05, PEARL, { layer = 4 })
	g.disc(-3.7, -3.6, 0.55, PEARL, { layer = 4 })
	return {
		iris = function(t, spin)
			return turned(t * 0.3 + spin * 1.1)
		end,
	}
end

-- world 4: a dragon rolled up like a shell, chasing round
SIGILS.dragon = function(g, c)
	local TURNS, R0, R1 = 1.95, 5, 13.2
	local function at(k: number): (number, number, number)
		local a = 0.6 + k * TURNS * TAU
		return a, R0 + (R1 - R0) * k ^ 0.9, a
	end
	local function point(k: number): (number, number)
		local a, r = at(k)
		return math.sin(a) * r, math.cos(a) * r
	end
	local o = { group = "dragon", layer = 1 }
	g.span(0, 0.3)
	g.circle(18.2, 44, 0.42, c.main)
	g.span(0.15, 0.8)
	g.curve(point, 60, function(k)
		return 0.3 + 1.75 * k ^ 0.8
	end, c.main, o)
	g.span(0.3, 0.85)
	local n = if g.low then 11 else 18
	for i = 1, n do -- fins down its back
		local a, r = at(i / (n + 0.6))
		local size = 0.35 + 0.65 * i / n
		local out = r + size * 0.8
		local s, k = math.sin(a), math.cos(a)
		g.tri(s * out - k * 0.85 * size, k * out + s * 0.85 * size, s * out + k * 0.85 * size, k * out - s * 0.85 * size, s * (out + 1.7 * size) - k * 0.9 * size, k * (out + 1.7 * size) + s * 0.9 * size, c.hot, o)
	end
	-- the head, in its own little frame: u = forward, v = outward
	local a, r = at(1)
	local s, k = math.sin(a), math.cos(a)
	local function head(u: number, v: number): (number, number)
		return s * (r + v) + k * u, k * (r + v) - s * u
	end
	local function face(u1: number, v1: number, u2: number, v2: number, u3: number, v3: number, color: Color3, layer: number)
		local x1, y1 = head(u1, v1)
		local x2, y2 = head(u2, v2)
		local x3, y3 = head(u3, v3)
		g.tri(x1, y1, x2, y2, x3, y3, color, { group = "dragon", layer = layer })
	end
	g.span(0.82, 1)
	face(-0.4, -1.6, -0.4, 1.7, 2.6, 1.3, c.main, 2) -- brow
	face(-0.4, -1.6, 2.6, 1.3, 5.4, -0.2, c.main, 2) -- snout
	face(0.2, -1.5, 1.4, -1.2, 4.2, -2.4, c.main, 2) -- the open jaw
	face(0.2, 1.4, 1.5, 1.4, -3, 3.9, c.hot, 3) -- horns
	face(-0.9, 0.9, 0.2, 1.2, -3.8, 2.3, c.hot, 3)
	local ex, ey = head(1.5, 0.55)
	g.disc(ex, ey, 0.42, PEARL, { group = "dragon", layer = 4 })
	for w = 1, 2 do -- whiskers
		g.curve(function(q)
			return head(4.6 - 0.6 * w + 3.4 * q, 0.5 + (if w == 1 then 2.6 * math.sin(q * 2.6) else -2.2 * math.sin(q * 2.2) - 1))
		end, 7, 0.2, c.hot, { group = "dragon", layer = 2 })
	end
	return {
		dragon = function(t, spin)
			return turned(-t * 0.25 - spin * 0.8)
		end,
	}
end

-- world 5: a sun and three planets on crossed orbits
SIGILS.orbits = function(g, c)
	local A, B = 15.6, 5.8
	g.span(0, 0.35)
	g.circle(18.2, 44, 0.42, c.main)
	for i = 0, 2 do
		local tilt = i * math.pi / 3
		g.span(0.12 + i * 0.16, 0.5 + i * 0.16)
		g.curve(function(k)
			local x, y = math.cos(k * TAU) * A, math.sin(k * TAU) * B
			return x * math.cos(tilt) - y * math.sin(tilt), x * math.sin(tilt) + y * math.cos(tilt)
		end, 34, 0.26, if i == 1 then c.main else c.cool, { layer = i })
	end
	g.span(0.45, 0.8)
	g.disc(0, 0, 3.1, c.main, { layer = 4 })
	for i = 0, 11 do
		local a = i / 12 * TAU
		local r1, half = if i % 2 == 0 then 6.2 else 5, 0.19
		g.tri(math.sin(a - half) * 3.4, math.cos(a - half) * 3.4, math.sin(a + half) * 3.4, math.cos(a + half) * 3.4, math.sin(a) * r1, math.cos(a) * r1, c.hot, { layer = 4, group = "sun" })
	end
	g.span(0.75, 0.95)
	g.disc(0, 0, 1.35, c.hot, { layer = 6, group = "p1" })
	g.line(-2.5, -0.8, 2.5, 0.8, 0.4, PEARL, { layer = 7, group = "p1" })
	g.disc(0, 0, 1, PEARL, { layer = 6, group = "p2" })
	g.disc(0.45, 0.25, 0.8, c.cool, { layer = 7, group = "p2" })
	g.disc(0, 0, 1.15, c.cool, { layer = 6, group = "p3" })
	g.disc(1.75, 0.5, 0.38, PEARL, { layer = 6, group = "p3" })
	local move: { [string]: (number, number) -> CFrame } = {
		sun = function(t, spin)
			return turned(t * 0.2 + spin * 0.3)
		end,
	}
	for i = 0, 2 do
		local tilt = i * math.pi / 3
		move["p" .. i + 1] = function(t, spin)
			local a = i * 2.2 - t * 0.7 - spin * (0.9 + i * 0.25)
			local x, y = math.cos(a) * A, math.sin(a) * B
			return CFrame.new(-(x * math.cos(tilt) - y * math.sin(tilt)), 0, x * math.sin(tilt) + y * math.cos(tilt))
		end
	end
	return move
end

-- every Mythic: a compass rose that swings and settles, with the fish for a needle
SIGILS.compass = function(g, c)
	g.span(0, 0.35)
	g.circle(18.2, 44, 0.42, c.main)
	g.span(0.12, 0.45)
	g.circle(12.6, 32, 0.24, c.cool)
	g.span(0.2, 0.6)
	g.dashes(16.6, 32, 1.4, 0.26, c.cool, { group = "ring" }, true)
	local function spike(a: number, long: number, wide: number, bright: Color3, dim: Color3, layer: number)
		local o = { group = "rose", layer = layer }
		local s, k = math.sin(a), math.cos(a)
		local q = wide * 0.7071
		-- half light and half dark, like on an old sea map
		g.tri(0, 0, s * long, k * long, s * q - k * q, k * q + s * q, bright, o)
		g.tri(0, 0, s * long, k * long, s * q + k * q, k * q - s * q, dim, o)
	end
	g.span(0.4, 0.68)
	for i = 0, 3 do
		spike((i + 0.5) / 4 * TAU, 10.2, 3.4, c.cool, c.cool:Lerp(c.dark, 0.6), 1)
	end
	g.span(0.62, 0.92)
	for i = 0, 3 do
		local color = if i == 0 then c.hot else c.main
		spike(i / 4 * TAU, 15.6, 4.2, color, color:Lerp(c.dark, 0.6), 3)
	end
	g.span(0.88, 1)
	g.star(0, 16.9, 1.5, PEARL, { group = "rose", layer = 5 })
	for i = 0, 3 do
		local a = (i + 0.5) / 4 * TAU
		g.disc(math.sin(a) * 12.6, math.cos(a) * 12.6, 0.8, c.hot, { layer = 4 })
	end
	return {
		ring = function(t, spin)
			return turned(t * 0.15 + spin * 0.4)
		end,
		rose = function(t)
			return turned(0.9 * math.exp(-t * 1.5) * math.cos(t * 5.5))
		end,
	}
end

---------------------------------------------------------------------------
-- The scene. `begin` puts it together from the parts below, each adds its tools to `s`.
---------------------------------------------------------------------------
export type Scene = { [string]: any }

local function safely(fn: (...any) -> ...any, ...: any): boolean
	local ok, err = pcall(fn, ...)
	if not ok then
		warn("[RareCatch] " .. tostring(err))
	end
	return ok
end

---- places, waiting, sound, sky ----
local function addBasics(s: Scene)
	local show, C = s.show, s.C

	-- a point on the stage: x to the left of the picture, y up, z toward the beach
	function s.at(x: number, y: number, z: number): Vector3
		return C:PointToWorldSpace(V(x, y, z))
	end
	-- a point on a circle round the middle: 0 = by the beach (where you stand), clockwise from above
	function s.round(a: number, r: number, y: number): Vector3
		return s.at(-math.sin(a) * r, y, math.cos(a) * r)
	end
	-- never under water
	function s.dry(p: Vector3): Vector3
		return V(p.X, math.max(p.Y, C.Y + 1.3), p.Z)
	end
	-- 1 on wide screens, up to `most` on tall phones: cameras stand that much further back there
	function s.fit(most: number?): number
		local cam = workspace.CurrentCamera
		local view = if cam then cam.ViewportSize else Vector2.new(16, 9)
		return math.clamp(1.45 * view.Y / math.max(view.X, 1), 1, most or 2)
	end
	function s.alive(): boolean
		return not show.skipped and not show.closed
	end

	-- waits to the next cut; the cuts keep to one clock, so a slow frame does not push the rest back
	function s.beat(seconds: number): boolean
		if seconds > 0 then
			s.due += seconds
			local left = s.zero + s.due - os.clock()
			if left < seconds * 0.4 then
				left = seconds * 0.4
				s.due = os.clock() - s.zero + left
			end
			show.wait(left)
		end
		return s.alive()
	end
	-- once, later (real seconds)
	function s.after(seconds: number, fn: () -> ())
		table.insert(s.timers, { at = os.clock() + seconds, fn = fn })
	end
	-- every frame, fn(dt, t) on the scene's clock; returns what stops it
	function s.tick(fn: (number, number) -> ()): () -> ()
		local entry = { fn = fn, dead = false }
		table.insert(s.ticks, entry)
		return function()
			entry.dead = true
		end
	end
	-- fn(k, t): k goes 0..1 in `seconds` of the scene's clock, t = seconds since the start
	function s.over(seconds: number, fn: (number, number) -> (), done: (() -> ())?): () -> ()
		local t0 = s.t
		local stop
		stop = s.tick(function()
			local t = s.t - t0
			local k = math.clamp(t / math.max(seconds, 0.01), 0, 1)
			fn(k, t)
			if k >= 1 then
				stop()
				if done then
					done()
				end
			end
		end)
		fn(0, 0)
		return stop
	end
	-- slow motion: 1 = normal, 0.2 = a fifth, 0 = time stands still; `seconds` to get there
	function s.slow(rate: number, seconds: number?)
		s.rateFrom, s.rateTo = s.rate, math.clamp(rate, 0, 3)
		s.rateAt, s.rateFor = os.clock(), seconds or 0
	end

	function s.sound(name: string, volume: number?, pitch: number?)
		Sfx.play(name, { volume = volume or 1, pitch = pitch })
	end
	function s.quiet(name: string)
		Sfx.stop(name)
	end
	-- a rhythm: a sound every `gap` seconds, `count` times, each a bit louder and higher
	function s.beats(name: string, count: number, gap: number, volume: number?, pitch: number?, climb: number?)
		for i = 0, count - 1 do
			s.after(i * gap, function()
				s.sound(name, (volume or 1) * (1 + 0.08 * i), (pitch or 1) + (climb or 0) * i)
			end)
		end
	end
	function s.duck(amount: number, seconds: number?)
		Music.duck(amount, seconds or 25)
	end

	-- the time of day: a name (CatchKit.SKY) or a phase 0..1; it runs forward, only the night can go back to
	-- dusk, sunset or golden (see show.sky)
	function s.sky(name: string | number, seconds: number?)
		show.sky(if type(name) == "number" then name else CatchKit.SKY[name] or CatchKit.SKY.dusk, seconds or 0.5)
	end
	-- a list of { start, name, seconds }
	function s.skies(list: { { any } })
		for _, d in list do
			s.after(d[1], function()
				s.sky(d[2], d[3])
			end)
		end
	end
	-- the sky darkens (at night it is dark already)
	function s.darken(seconds: number)
		local now = Sky.phase()
		s.sky(if now > 0.64 or now < 0.03 then "night" else "dusk", seconds)
	end

	-- a flash over the whole screen: none in calm mode, never more than three in a second
	function s.flash(color: Color3?, strength: number?, seconds: number?)
		local now = os.clock()
		while s.flashes[1] and now - s.flashes[1] > 1 do
			table.remove(s.flashes, 1)
		end
		if s.calm or #s.flashes >= 3 then
			return
		end
		table.insert(s.flashes, now)
		local c = color or rgb(255, 250, 238)
		show.fade(c, 1 - math.clamp(strength or 0.75, 0, 0.9), 0)
		show.fade(c, 1, seconds or 0.35)
	end
	-- the picture goes dark (amount 1 = black) or comes back (0)
	function s.black(amount: number, seconds: number?)
		s.opened = true
		show.fade(rgb(6, 8, 18), 1 - math.clamp(amount, 0, 1), seconds or 0.2)
	end
	-- the film starts behind a closed cover: this opens it (s.hook does it too)
	function s.open(seconds: number?)
		s.opened = true
		show.bars(true)
		show.fade(show.cover.BackgroundColor3, 1, seconds or 0.35)
		Music.duck(0.06, 25)
	end

	s.grey, s.tint, s.lights = show.grey, show.tint, show.lights
	function s.shake(degrees: number, seconds: number?)
		show.jolt(degrees, seconds or 0.5) -- (does nothing in calm mode)
	end
	function s.kick(degrees: number, seconds: number?)
		Impact.fovKick(degrees, seconds or 0.7) -- (nor does this)
	end
end

---- blocks, rigs, chains, lightning ----
local function addProps(s: Scene)
	local show = s.show

	-- one cube out of the pool, or nil when the scene has its fill (140; 60 on phones)
	function s.take(size: Vector3, color: Color3, material: Enum.Material?, alpha: number?): BasePart?
		if s.out >= s.cap then
			if not s.warned and RunService:IsStudio() then
				s.warned = true
				warn("[RareCatch] over " .. s.cap .. " blocks in one scene: the rest is left out")
			end
			return nil
		end
		s.out += 1
		local p = table.remove(s.stock.free) or piece(s.stock.folder, "Part", { Name = "Block", CFrame = AWAY })
		p.Size, p.Color, p.Material, p.Transparency = size, color, material or SMOOTH, alpha or 0
		s.blocks[p] = true
		return p
	end
	function s.give(p: BasePart)
		if s.blocks[p] then
			s.blocks[p] = nil
			s.out -= 1
			p.CFrame = AWAY
			table.insert(s.stock.free, p)
		end
	end
	-- makes blocks ahead, so a sudden bolt or burst does not have to
	function s.warm(count: number)
		for _ = 1, count do
			table.insert(s.jobs, function()
				if #s.stock.free < s.cap then
					table.insert(s.stock.free, piece(s.stock.folder, "Part", { Name = "Block", CFrame = AWAY }))
				end
			end)
		end
	end
	-- makes the next few parts that are still to come: props first, then the sign
	function s.build(most: number)
		for _ = 1, most do
			local job = table.remove(s.jobs, 1) or table.remove(s.signJobs, 1)
			if not job then
				return
			end
			safely(job)
		end
	end

	-- A rig: many blocks that move, grow and fade as one.
	-- items = { { rel = CFrame, size, color, material? } }
	-- o: at (CFrame), scale, alpha (0 = solid, 1 = gone), hidden
	function s.rig(items: { any }, o: any?): any
		local opts = o or {}
		local rig: any = { cf = opts.at or AWAY, k = opts.scale or 1, sized = opts.scale or 1, alpha = opts.alpha or 0, hidden = opts.hidden == true, apart = 0, drop = 0, links = {}, dirty = true, dead = false }
		local low, high = V(math.huge, math.huge, math.huge), V(-math.huge, -math.huge, -math.huge)
		for i, item in items do
			local at: Vector3 = item.rel.Position
			low, high = low:Min(at - item.size / 2), high:Max(at + item.size / 2)
			table.insert(s.jobs, function()
				if rig.dead then
					return
				end
				local p = s.take(item.size * rig.k, item.color, item.material, rig.alpha)
				if p then
					local a = i * 2.39996
					local way = if at.Magnitude > 0.05 then at.Unit else V(math.cos(a), 0.4, math.sin(a)).Unit
					table.insert(rig.links, { p = p, rel = item.rel, size = item.size, way = (way + V(math.sin(a * 3), math.cos(a * 5) * 0.6, math.cos(a)) * 0.35) * (0.6 + (i * 0.37) % 0.8), turn = V(math.sin(a), math.cos(a * 2), math.sin(a * 3)), fall = 0.7 + (i * 0.23) % 0.6 })
					rig.dirty = true
				end
			end)
		end
		rig.size = if #items > 0 then high - low else Vector3.zero -- at scale 1
		rig.total = #items
		function rig.ready(): boolean
			return #rig.links >= math.min(rig.total, 1) and #s.jobs == 0
		end
		function rig.place(cf: CFrame)
			rig.cf, rig.dirty = cf, true
		end
		function rig.scale(k: number)
			rig.k, rig.dirty = math.max(k, 0.01), true
		end
		function rig.fade(alpha: number, seconds: number?)
			local from = rig.alpha
			local function set(a: number)
				rig.alpha, rig.dirty = a, true
				for _, l in rig.links do
					l.p.Transparency = a
				end
			end
			if seconds and seconds > 0 then
				s.over(seconds, function(k)
					set(mix(from, alpha, k))
				end)
			else
				set(alpha)
			end
		end
		function rig.show(on: boolean?)
			rig.hidden, rig.dirty = on == false, true
		end
		function rig.hide()
			rig.show(false)
		end
		-- glides to a place
		function rig.move(seconds: number, to: CFrame, how: string?, done: (() -> ())?)
			local from = rig.cf
			s.over(seconds, function(k)
				rig.place(from:Lerp(to, ease(how, k)))
			end, done)
		end
		function rig.grow(seconds: number, to: number, how: string?, done: (() -> ())?)
			local from = rig.k
			s.over(seconds, function(k)
				rig.scale(mix(from, to, ease(how, k)))
			end, done)
		end
		-- every block this many studs out of its place
		function rig.spread(studs: number)
			rig.apart, rig.dirty = studs, true
		end
		-- blocks fly in and lock together
		function rig.gather(seconds: number, studs: number?, how: string?)
			rig.show(true)
			s.over(seconds, function(k)
				rig.spread((studs or 14) * (1 - ease(how or "out", k)))
			end)
		end
		-- it breaks to pieces that fly and fall
		function rig.burst(seconds: number, studs: number?)
			s.over(seconds, function(k, t)
				rig.apart, rig.drop, rig.dirty = (studs or 12) * ease("out", k), 26 * t * t, true
				if k > 0.7 then
					rig.fade((k - 0.7) / 0.3)
				end
			end, rig.stop)
		end
		-- another colour, or fn(i) -> Color3 for each block
		function rig.color(c: Color3 | ((number) -> Color3))
			for i, l in rig.links do
				l.p.Color = if type(c) == "function" then c(i) else c
			end
		end
		function rig.stop()
			rig.dead = true
			for _, l in rig.links do
				s.give(l.p)
			end
			table.clear(rig.links)
		end
		function rig.flush(moved: { BasePart }, to: { CFrame })
			local k, cf: CFrame = rig.k, rig.cf
			local gone = rig.hidden or rig.alpha >= 0.98
			local resize = math.abs(k / rig.sized - 1) > 0.015
			if resize then
				rig.sized = k
			end
			for _, l in rig.links do
				table.insert(moved, l.p)
				if gone then
					table.insert(to, AWAY)
				elseif rig.apart > 0.02 then
					local spin = l.turn * rig.apart * 0.12
					table.insert(to, cf * (CFrame.new(l.rel.Position * k + l.way * rig.apart) * l.rel.Rotation * CFrame.Angles(spin.X, spin.Y, spin.Z)) - V(0, rig.drop * l.fall, 0))
				else
					table.insert(to, cf * (l.rel.Rotation + l.rel.Position * k))
				end
				if resize then
					l.p.Size = l.size * k
				end
			end
		end
		table.insert(s.rigs, rig)
		return rig
	end

	-- Pixel props. `art` is one of
	--   { "..##..", ".#oo#." }          rows of letters, the top row first: a flat picture, o.depth cells thick
	--   { { rows }, { rows } }          several of those, one behind the other, the front one first
	--   { { x, y, z, w, h, d, color, neon? } }   boxes: middle and size in cells (x = left of the picture)
	-- o.key = { [letter] = Color3 }; m h c d p (the scene's main, hot, cool, dark, pale) and w (white),
	-- k (ink) are always there; a space or a dot is nothing. o.neon = letters that glow, "mh".
	-- o.cell = studs per cell (1), o.depth, o.foot = true: the place is under its feet, not its middle;
	-- and at, scale, alpha, hidden as in s.rig. The front looks along -Z of its CFrame: with no turn that
	-- is toward the camera on the sea side.
	function s.voxels(art: { any }, o: any?): any
		local opts = o or {}
		local cell = opts.cell or 1
		local items = {}
		local key: { [string]: Color3 } = { m = s.paint.main, h = s.paint.hot, c = s.paint.cool, d = s.paint.dark, p = s.paint.pale, w = rgb(236, 236, 228), k = rgb(28, 26, 40) }
		for letter, color in opts.key or {} do
			key[letter] = color
		end
		local glow: string = opts.neon or ""
		local function add(x: number, y: number, z: number, w: number, h: number, d: number, color: Color3, neon: boolean)
			table.insert(items, { rel = CFrame.new(x * cell, y * cell, z * cell), size = V(w, h, d) * cell, color = if neon then tone(color) else color, material = if neon then NEON else SMOOTH })
		end
		local first = art[1]
		if type(first) == "table" and type(first[1]) == "number" then
			for _, b in art do
				add(b[1], b[2], b[3], b[4], b[5], b[6], if type(b[7]) == "string" then key[b[7]] or key.m else b[7] or key.m, b[8] == true)
			end
		else
			local layers: { { string } } = if type(first) == "string" then { art } else art
			local depth: number = opts.depth or 1
			local wide, tall = 0, 0
			for _, rows in layers do
				tall = math.max(tall, #rows)
				for _, row in rows do
					wide = math.max(wide, #row)
				end
			end
			for n, rows in layers do
				-- runs of one letter, then equal runs under each other, become one block
				local open: { [string]: any } = {}
				for i, row in rows do
					local here: { [string]: any } = {}
					local c = 1
					while c <= #row do
						local letter = row:sub(c, c)
						local last = c
						while row:sub(last + 1, last + 1) == letter do
							last += 1
						end
						if letter ~= " " and letter ~= "." then
							local id = letter .. c .. "_" .. last
							local run = open[id]
							if run then
								run.to = i
							else
								run = { letter = letter, a = c, b = last, from = i, to = i }
							end
							here[id] = run
						end
						c = last + 1
					end
					for _, run in here do
						if not run.listed then
							run.listed = true
							run.layer = n
							table.insert(items, run)
						end
					end
					open = here
				end
			end
			local runs = items
			items = {}
			for _, r in runs do
				local x = wide / 2 - (r.a + r.b - 1) / 2
				local y = tall / 2 - (r.from + r.to - 1) / 2
				local z = (r.layer - (#layers + 1) / 2) * depth
				add(x, y, z, r.b - r.a + 1, r.to - r.from + 1, depth, key[r.letter] or key.m, glow:find(r.letter, 1, true) ~= nil)
			end
		end
		if opts.foot then
			local bottom = math.huge
			for _, item in items do
				bottom = math.min(bottom, item.rel.Y - item.size.Y / 2)
			end
			for _, item in items do
				item.rel -= V(0, bottom, 0)
			end
		end
		return s.rig(items, opts)
	end

	-- You, as you stand right now, in see-through blocks of one soft colour. Place = your feet.
	function s.figure(o: any?): any
		local opts = o or {}
		local color = opts.color or s.paint.pale
		local model: Model = show.actor.model
		local items = {}
		for _, p in model:GetChildren() do
			if p:IsA("BasePart") and p.Name ~= "HumanoidRootPart" and p.Transparency < 0.9 then
				table.insert(items, { rel = show.actor.at:ToObjectSpace(p.CFrame), size = p.Size * 0.96, color = color })
			end
		end
		if not opts.alpha then
			opts = table.clone(opts)
			opts.alpha = 0.5
		end
		return s.rig(items, opts)
	end

	-- A tentacle, a chain, a rope, a snake: cubes along a curve.
	-- o.curve = fn(k, t) -> Vector3, k = 0 at the root .. 1 at the tip, t = the scene's clock
	-- o.count (14; fewer on phones), o.width (studs, or fn(k) -> studs), o.tip (width at the end, 0.4 of it),
	-- o.colors (the links take turns), o.neon, o.style = "chain" (flat links, turned by turns),
	-- o.grow = how much of it is out, 0..1, o.alpha
	-- Returns { curve, grow (both may be changed any time), reach(seconds, to), fade(alpha, seconds?), stop() }
	function s.chain(o: any): any
		local n = o.count or 14
		if s.low then
			n = math.max(6, math.ceil(n * 0.6))
		end
		local colors: { Color3 } = o.colors or { s.paint.main, shade(s.paint.main, -0.25), s.paint.cool }
		local chain: any = { curve = o.curve, grow = o.grow or 1, alpha = o.alpha or 0, links = {}, n = n, dead = false, flat = o.style == "chain" }
		for i = 1, n do
			local k = (i - 0.5) / n
			local w: number = if type(o.width) == "function" then o.width(k) else mix(o.width or 1, (o.width or 1) * (o.tip or 0.4), k)
			table.insert(s.jobs, function()
				local color = colors[(i - 1) % #colors + 1]
				local p = if chain.dead then nil else s.take(V(w, w, w), if o.neon then tone(color) else color, if o.neon then NEON else SMOOTH, chain.alpha)
				if p then
					p.CFrame = AWAY
					table.insert(chain.links, { p = p, i = i, w = w, long = 0 })
				end
			end)
		end
		function chain.reach(seconds: number, to: number, how: string?)
			local from = chain.grow
			s.over(seconds, function(k)
				chain.grow = mix(from, to, ease(how or "out", k))
			end)
		end
		function chain.fade(alpha: number, seconds: number?)
			local from = chain.alpha
			local function set(a: number)
				chain.alpha = a
				for _, l in chain.links do
					l.p.Transparency = a
				end
			end
			if seconds and seconds > 0 then
				s.over(seconds, function(k)
					set(mix(from, alpha, k))
				end)
			else
				set(alpha)
			end
		end
		function chain.stop()
			chain.dead = true
			for _, l in chain.links do
				s.give(l.p)
			end
			table.clear(chain.links)
		end
		local points: { Vector3 } = {}
		function chain.flush(moved: { BasePart }, to: { CFrame })
			if #chain.links == 0 then
				return
			end
			local gone = chain.grow < 0.02 or chain.alpha >= 0.98
			if not gone then
				for i = 0, n do
					points[i + 1] = chain.curve(i / n * chain.grow, s.t)
				end
			end
			for _, l in chain.links do
				table.insert(moved, l.p)
				if gone then
					table.insert(to, AWAY)
					continue
				end
				local a, b = points[l.i], points[l.i + 1]
				local long = (b - a).Magnitude
				if long < 0.02 or long ~= long then
					table.insert(to, AWAY)
					continue
				end
				local dir = (b - a) / long
				local cf = CFrame.lookAt((a + b) / 2, b, if math.abs(dir.Y) > 0.95 then Vector3.zAxis else UP)
				if chain.flat and l.i % 2 == 0 then
					cf *= CFrame.Angles(0, 0, math.pi / 2)
				end
				table.insert(to, cf)
				if math.abs(long - l.long) > l.long * 0.12 then
					l.long = long
					l.p.Size = if chain.flat then V(l.w * 0.4, l.w, long * 1.4) else V(l.w, l.w, long * 1.2)
				end
			end
		end
		table.insert(s.chains, chain)
		return chain
	end

	-- lightning: a jagged line of glowing blocks. o: color, width (0.5), seconds, jag (studs), forks (2)
	function s.bolt(from: Vector3, to: Vector3, o: any?)
		local opts = o or {}
		local color = tone(opts.color or s.colors.pale)
		local width = opts.width or 0.5
		local list: { BasePart } = {}
		local function strike(a: Vector3, b: Vector3, n: number, w: number)
			local jag = opts.jag or (b - a).Magnitude * 0.09
			local at = a
			for i = 1, n do
				local nextAt = a:Lerp(b, i / n)
				if i < n then
					nextAt += V(math.random() - 0.5, (math.random() - 0.5) * 0.5, math.random() - 0.5) * 2 * jag
				end
				local long = (nextAt - at).Magnitude
				local p = if long > 0.05 then s.take(V(w, w, long * 1.05), color, NEON) else nil
				if p then
					p.CFrame = CFrame.lookAt((at + nextAt) / 2, nextAt, if math.abs((nextAt - at).Unit.Y) > 0.95 then Vector3.zAxis else UP)
					table.insert(list, p)
				end
				if i % 3 == 0 and n > 3 and #list < 20 and (opts.forks or 2) >= i / 3 then
					strike(nextAt, nextAt + ((b - a) / n * 1.6) + V(math.random() - 0.5, 0, math.random() - 0.5) * jag * 5, 2, w * 0.6)
				end
				at = nextAt
			end
		end
		strike(from, to, if s.low then 5 else 8, width)
		local life = opts.seconds or (if s.calm then 0.7 else 0.25)
		s.over(life, function(k)
			local clear = if s.calm then 1 - math.sin(k * math.pi) * 0.7 elseif k > 0.3 and k < 0.42 then 0.8 else smooth((k - 0.6) / 0.4)
			for _, p in list do
				p.Transparency = clear
			end
		end, function()
			for _, p in list do
				s.give(p)
			end
		end)
	end
end

---- the fish ----
local function addFish(s: Scene)
	local show, C, kind = s.show, s.C, s.kind
	local model: Model = show.fish.model

	-- How big it is in this film (SizeUp sets its own length later) and the box round it
	local ext: Vector3 = show.fish.size
	local longest = math.max(ext.X, ext.Y, ext.Z, 0.01)
	s.shape = ext / longest
	local studs = if kind == "front" then 12 elseif kind == "top" then 15 elseif ext.Z > 3.2 * math.max(ext.X, ext.Y) then 21 else 17
	s.studs = if s.rarity == "Secret" then studs else studs * 0.86
	function s.resize(length: number)
		s.length = length
		show.fish.setLength(length)
	end

	-- poses it: `dir` = where it goes, `lens` = who looks at it (the camera), `bank` = lean into the bend
	--   long ones point their nose along `dir`; flat ones (rays, turtles) also tip their back to the
	--   lens; ones with a face (jellies, octopuses, eyes) look at the lens and lean along the way
	function s.pose(pos: Vector3, dir: Vector3, lens: Vector3?, bank: number?): CFrame
		local cam = workspace.CurrentCamera
		local eye = lens or (if cam then cam.CFrame.Position else s.at(0, 6, -40))
		local look = if (eye - pos).Magnitude > 0.1 then (eye - pos).Unit else -C.LookVector
		if kind == "front" then
			local face = V(look.X, look.Y * 0.35, look.Z)
			local cf = CFrame.lookAt(pos, pos + (if face.Magnitude > 0.05 then face else C.LookVector))
			return cf * CFrame.Angles(0, 0, -dir:Dot(cf.RightVector) * 0.38)
		end
		local up = if kind == "top" then UP:Lerp(look, 0.55) else UP
		if math.abs(dir:Dot(up.Unit)) > 0.985 then
			up = -C.LookVector:Lerp(UP, 0.1)
		end
		return CFrame.lookAt(pos, pos + dir, up) * CFrame.Angles(0, 0, -(bank or 0))
	end
	-- -Z of `cf` = its nose (or its face); speed and turn only move its fins
	function s.place(cf: CFrame, speed: number?, turn: number?)
		s.cf = cf
		s.fresh = true -- (its pieces are back in their places: see s.clockwork)
		show.fish.place(if s.mirrored then cf * CFrame.Angles(0, math.pi, 0) else cf, speed or 3, turn or 0)
	end
	-- fn(t, dt) -> CFrame, speed, turn every frame, on the scene's clock; nil = frozen where it is
	function s.swim(fn: ((number, number) -> (CFrame, number?, number?))?)
		s.path, s.pathAt = fn, s.t
		if fn then
			s.place(fn(0, 0))
		end
	end
	-- it floats where it is and breathes (a frozen one: s.swim(nil))
	function s.float(cf: CFrame, speed: number?, bob: number?)
		s.swim(function(t)
			return cf + V(0, math.sin(t * 1.7) * (bob or 0.35), 0), speed or 3, 0
		end)
	end
	-- swims through the points; o: ease ("smooth"), lens, bank, speed (of its fins), done
	function s.fly(points: { Vector3 }, seconds: number, o: any?)
		local opts = o or {}
		local fired = false
		s.swim(function(t)
			local k = math.clamp(t / math.max(seconds, 0.01), 0, 1)
			local pos, dir = along(points, ease(opts.ease, k))
			if k >= 1 and not fired then
				fired = true
				if opts.done then
					s.after(0, opts.done)
				end
			end
			return s.pose(pos, dir, opts.lens, opts.bank), opts.speed or 7, 0
		end)
	end
	function s.hideFish()
		s.path = nil
		show.fish.hide()
	end
	function s.showFish()
		if s.cf then
			s.place(s.cf, 3, 0)
		end
	end

	-- the clockwork on Chronosail's side keeps running, also while everything else is frozen
	local works, dials = {}, {}
	for _, p in if s.spec.name == "Chronosail" then model:GetDescendants() else {} do
		local name = p:GetAttribute("Piece")
		if type(name) == "string" and p:IsA("BasePart") then
			local hand = name:match("^Hand(%d)")
			if hand or name:match("^Cog") then
				table.insert(works, { part = p, hand = tonumber(hand), base = p.CFrame })
			elseif name:match("^Clock") or name:match("^Dial") or name:match("^Badge") then
				table.insert(dials, p)
			end
		end
	end
	local worked = 0
	function s.clockwork(moved: boolean, dt: number)
		if #works == 0 or not s.cf then
			return
		end
		worked += dt * (if s.path then 5 else 1.4)
		local mid, right = s.cf.Position, s.cf.RightVector
		for _, w in works do
			if moved then
				w.base = w.part.CFrame
			end
			local at = w.base.Position
			if w.hand then
				-- round the middle of the dial it sits on (there may be one on each side)
				local pin, most = nil, 0
				for _, d in dials do
					if (d.Position - mid):Dot(right) * (at - mid):Dot(right) > 0 and d.Size.Magnitude > most then
						pin, most = d.Position, d.Size.Magnitude
					end
				end
				if pin then
					local spin = CFrame.fromAxisAngle(right, worked * (if w.hand == 1 then 1 else 0.3) * math.sign((at - mid):Dot(right)))
					w.part.CFrame = CFrame.new(pin) * spin * CFrame.new(-pin) * w.base
				end
			else
				w.part.CFrame = CFrame.new(at) * CFrame.fromAxisAngle(right, worked * 0.8) * (w.base - at)
			end
		end
	end

	-- Copies of the fish in one pale colour: its biggest pieces only. o: color, alpha (0.45), parts (20)
	-- Returns { trail(gap), place(i, CFrame), fade(alpha, seconds?), hide(), stop() }: trail = they follow the
	-- real one, `gap` seconds behind each other.
	function s.copies(count: number, o: any?): any
		local opts = o or {}
		local most: number = if s.low then 8 else math.min(opts.parts or 20, 26)
		count = if s.low then 1 else math.clamp(count, 1, 4)
		if not s.cf then
			s.place(CFrame.new(s.at(0, 30, 60)), 0, 0)
			show.fish.hide()
			s.cf = nil
		end
		local base: CFrame = show.fish.at
		local from = {}
		for _, p in show.fish.parts do
			if p.Transparency < 0.6 and p ~= model.PrimaryPart then
				table.insert(from, { p = p, rel = base:ToObjectSpace(p.CFrame), size = p.Size, big = p.Size.X * p.Size.Y * p.Size.Z })
			end
		end
		table.sort(from, function(a, b)
			return a.big > b.big
		end)
		local length = math.max(show.fish.length, 0.1)
		local color = opts.color or s.paint.hot:Lerp(WHITE, 0.35)
		local copies: any = { list = {}, alpha = opts.alpha or 0.45, gap = nil, dead = false }
		for i = 1, count do
			local copy = { cf = nil :: CFrame?, k = 1, sized = 1, links = {} :: { any } }
			copies.list[i] = copy
			for j = 1, math.min(most, #from) do
				table.insert(s.jobs, function()
					if copies.dead then
						return
					end
					local q = from[j]
					local p = q.p:Clone()
					for _, c in p:GetChildren() do
						if not c:IsA("DataModelMesh") then
							c:Destroy()
						end
					end
					if p:IsA("MeshPart") then
						p.TextureContent = Content.none -- (the picture of the pixel fish)
					end
					p.Name = "Copy"
					p.Material, p.Color, p.Reflectance = SMOOTH, color, 0
					p.CastShadow = false
					p.Transparency = copies.alpha
					p.CFrame = AWAY
					p.Parent = s.box
					table.insert(copy.links, { p = p, rel = q.rel, size = q.size })
				end)
			end
		end
		function copies.trail(gap: number?)
			copies.gap = gap
		end
		function copies.place(i: number, cf: CFrame?)
			local copy = copies.list[i]
			if copy then
				copies.gap = nil
				copy.cf = if cf and s.mirrored then cf * CFrame.Angles(0, math.pi, 0) else cf
			end
		end
		function copies.fade(alpha: number, seconds: number?)
			local a0 = copies.alpha
			s.over(seconds or 0.01, function(k)
				copies.alpha = mix(a0, alpha, k)
				for _, copy in copies.list do
					for _, l in copy.links do
						l.p.Transparency = copies.alpha
					end
				end
			end)
		end
		function copies.hide()
			copies.gap = nil
			for _, copy in copies.list do
				copy.cf = nil
			end
		end
		function copies.stop()
			copies.dead = true
			for _, copy in copies.list do
				for _, l in copy.links do
					l.p:Destroy()
				end
				table.clear(copy.links)
			end
		end
		function copies.flush(moved: { BasePart }, to: { CFrame })
			for i, copy in copies.list do
				local cf: CFrame? = copy.cf
				local k = show.fish.length / length
				if copies.gap then
					-- where it was a moment ago
					local want = s.t - copies.gap * i
					cf = nil
					for n = #s.history, 1, -1 do
						if s.history[n].t <= want then
							cf = s.history[n].cf
							break
						end
					end
				end
				if copies.alpha >= 0.98 then
					cf = nil
				end
				local resize = math.abs(k / copy.sized - 1) > 0.02
				copy.sized = if resize then k else copy.sized
				for _, l in copy.links do
					table.insert(moved, l.p)
					table.insert(to, if cf then cf * (l.rel.Rotation + l.rel.Position * k) else AWAY)
					if resize then
						l.p.Size = l.size * k
					end
				end
			end
		end
		table.insert(s.ghosts, copies)
		return copies
	end

	-- the burning ribbon behind it
	local colors = s.paint
	s.tail = piece(s.box, "Part", { Name = "Ribbon", Size = V(0.2, 0.2, 0.2), CFrame = C, Transparency = 1 })
	local trails: { Trail } = {}
	for i, r in { { 1.1, 0.75, 0.15 }, { 2.5, 1.05, 0.45 }, { 0.5, 1.35, 0.2 } } do
		if i == 3 and s.low then
			break
		end
		local lift = if i == 3 then 2.7 else 0
		local a0 = Ui.new("Attachment", { Position = V(0, lift + r[1] / 2, 0), Parent = s.tail })
		local a1 = Ui.new("Attachment", { Position = V(0, lift - r[1] / 2, 0), Parent = s.tail })
		trails[i] = Ui.new("Trail", {
			Attachment0 = a0,
			Attachment1 = a1,
			Enabled = false,
			Lifetime = r[2],
			LightEmission = 0.6,
			LightInfluence = 0,
			MinLength = 0.3,
			Transparency = NumberSequence.new(r[3], 1),
			WidthScale = NumberSequence.new(1, 0.15),
			Parent = s.tail,
		})
	end
	local sparks = Ui.new("ParticleEmitter", {
		Texture = SQUARE,
		LightEmission = 0.6,
		LightInfluence = 0,
		Size = numbers(0, 0.7, 1, 0),
		Lifetime = NumberRange.new(0.5, 1.1),
		Speed = NumberRange.new(2, 7),
		SpreadAngle = Vector2.new(180, 180),
		Acceleration = V(0, -7, 0),
		Rate = if s.low then 20 else 55,
		Enabled = false,
		Parent = s.tail,
	})
	table.insert(s.emitters, sparks)
	-- two of the scene's colours, or your own
	function s.ribbon(on: boolean, first: Color3?, second: Color3?)
		if on then
			local a, b = first or colors.hot, second or colors.main
			trails[1].Color = ColorSequence.new(colors.pale:Lerp(a, 0.4), a)
			trails[2].Color = ColorSequence.new(a, b)
			if trails[3] then
				trails[3].Color = ColorSequence.new(colors.cool, b)
			end
			sparks.Color = ColorSequence.new(a:Lerp(WHITE, 0.4), b)
		end
		for _, trail in trails do
			trail.Enabled = on
		end
		sparks.Enabled = on
	end

	-- a twinkle, for an eye that catches the light
	local glint = piece(s.box, "Part", { Name = "Glint", Size = V(0.1, 0.1, 0.1), CFrame = C, Transparency = 1 })
	local glintFx = Ui.new("ParticleEmitter", {
		Texture = SPARKLE,
		Color = ColorSequence.new(WHITE, colors.hot:Lerp(WHITE, 0.3)),
		LightEmission = 0.8,
		LightInfluence = 0,
		Transparency = NumberSequence.new(0, 1),
		Lifetime = NumberRange.new(0.5),
		Speed = NumberRange.new(0),
		RotSpeed = NumberRange.new(120),
		ZOffset = 1,
		Rate = 0,
		Parent = glint,
	})
	function s.twinkle(pos: Vector3, size: number?)
		local big = math.min(size or 3, 10)
		glint.CFrame = CFrame.new(pos)
		glintFx.Size = numbers(0, 0, 0.3, big, 1, 0)
		glintFx:Emit(3)
	end
end

---- you ----
local function addYou(s: Scene)
	local show = s.show
	local skull = show.actor.model:FindFirstChild("Head") :: BasePart?
	-- "stand" "reel" "shock" "hold" "brace", `seconds` to get there
	function s.act(pose: string, seconds: number?)
		show.actor.pose(pose, seconds or 0.25)
	end
	function s.head(): Vector3
		return if skull then skull.Position else show.actor.at.Position + V(0, 4.5, 0)
	end
	-- your usual spot, or on the ring at an angle (0 = that spot, clockwise), looking at the middle or at `to`
	function s.stand(a: number?, to: Vector3?)
		if not a and not to then
			show.actor.place(show.spot)
			return
		end
		local feet = s.round(a or 0, s.R, s.top + 0.05)
		local aim = to or s.at(0, 0, 0)
		show.actor.place(CFrame.lookAt(feet, V(aim.X, feet.Y, aim.Z)))
	end
	function s.hideYou()
		show.actor.hide()
	end
	-- turns you where you stand
	function s.face(to: Vector3)
		local feet: Vector3 = show.actor.at.Position
		show.actor.place(CFrame.lookAt(feet, V(to.X, feet.Y, to.Z)))
	end

	-- the line of light from your hands into the dark water
	local line = piece(s.box, "Part", { Name = "Line", Color = PEARL, Size = V(0.1, 0.1, 1), Transparency = 1 })
	local boil = piece(s.box, "Part", { Name = "Boil", Size = V(9, 0.2, 9), CFrame = s.C * CFrame.new(0, 0.7, 0), Transparency = 1 })
	local bubbles = Ui.new("ParticleEmitter", {
		Texture = SQUARE,
		Color = ColorSequence.new(rgb(236, 246, 250), rgb(170, 206, 222)),
		LightEmission = 0.2,
		LightInfluence = 0.4,
		Size = numbers(0, 0.2, 0.6, 0.7, 1, 0),
		Transparency = NumberSequence.new(0, 0.4),
		Lifetime = NumberRange.new(0.3, 0.8),
		Speed = NumberRange.new(3, 9),
		Acceleration = V(0, -10, 0),
		SpreadAngle = Vector2.new(35, 35),
		Rate = 0,
		Parent = boil,
	})
	table.insert(s.emitters, bubbles)
	-- The usual start: you at your spot, leaning back on the line, the water bubbles, a low rumble.
	-- o: to = Vector3 or fn(t) -> Vector3 (where the line goes in), sound = false, open = seconds
	function s.hook(o: any?)
		local opts = o or {}
		show.fish.hide()
		show.actor.place(show.spot)
		show.actor.pose("reel", 0)
		s.open(opts.open)
		s.lineTo = opts.to or s.at(0, 0.6, 0)
		if typeof(s.lineTo) == "Vector3" then
			boil.CFrame = CFrame.new(s.lineTo.X, s.C.Y + 0.7, s.lineTo.Z)
		end
		line.Transparency = 0
		bubbles.Rate = if s.low then 25 else 60
		if opts.sound ~= false then
			s.sound("rumble", 0.9)
		end
	end
	-- the water boils harder: 1 = as in s.hook, 3 = a lot, 0 = still
	function s.boil(much: number)
		bubbles.Rate = (if s.low then 25 else 60) * much
	end
	function s.letGo()
		s.lineTo = nil
		line.Transparency = 1
		bubbles.Rate = 0
		s.quiet("rumble")
	end
	function s.lineStep()
		local to = s.lineTo
		if not to then
			return
		end
		local now = os.clock()
		local shiver = if s.calm then 0 else math.sin(now * 70) * 0.09
		local a: Vector3 = show.actor.hands()
		local b: Vector3 = if type(to) == "function" then to(s.t) else to
		b += V(math.sin(now * 5) * 0.7, 0, shiver)
		line.Size = V(0.14, 0.14, math.max((b - a).Magnitude, 0.1))
		line.CFrame = CFrame.lookAt((a + b) / 2, b)
	end
end

---- the camera ----
local function addCamera(s: Scene)
	local show = s.show

	-- fn(seconds since the cut, 0..1 of the shot) -> CFrame, field of view
	function s.shot(seconds: number, fn: (number, number) -> (CFrame, number?))
		show.shoot(function(t: number)
			return fn(t, math.clamp(t / math.max(seconds, 0.01), 0, 1))
		end)
	end

	local function aimOf(what: any, k: number): Vector3
		if what == "fish" then
			return if s.cf then s.cf.Position else s.at(0, 5, 0)
		elseif what == "you" then
			return s.head()
		elseif type(what) == "function" then
			return what(k)
		end
		return what or s.at(0, s.top + 3, 0)
	end

	-- The easy way to film. o:
	--   from, to (Vector3) or path = { Vector3, ... }    the way of the camera
	--   look = Vector3, "fish", "you" or fn(k) -> Vector3; lookTo = the same, to glide over to
	--   fov (60), fovTo, roll, rollTo (radians), ease ("smooth")
	--   sway = degrees of a hand-held feel (off in calm mode), fit = false: don't step back on tall phones
	function s.cam(seconds: number, o: any)
		local points: { Vector3 } = o.path or { o.from, o.to or o.from }
		s.shot(seconds, function(t, q)
			local k = ease(o.ease, q)
			local pos = if #points > 2 then (along(points, k)) else points[1]:Lerp(points[2] or points[1], k)
			local look = aimOf(o.look, k)
			if o.lookTo then
				look = look:Lerp(aimOf(o.lookTo, k), k)
			end
			if o.fit ~= false then
				pos = look + (pos - look) * s.fit(1.6)
			end
			pos = s.dry(pos)
			if (look - pos).Magnitude < 0.05 then
				look = pos + s.C.LookVector * -1
			end
			local cf = CFrame.lookAt(pos, look) * CFrame.Angles(0, 0, mix(o.roll or 0, o.rollTo or o.roll or 0, k))
			if o.sway and not s.calm then
				local m = math.rad(o.sway)
				cf *= CFrame.Angles(math.noise(t * 1.3, 0.5) * m, math.noise(7.1, t * 1.1) * m, math.noise(t * 0.9, 3.3) * m * 0.5)
			end
			return cf, mix(o.fov or 60, o.fovTo or o.fov or 60, k)
		end)
	end

	-- Round something: angles in radians, 0 = from the sea, growing toward the left of the picture.
	-- o: at (as `look` in s.cam), radius, height, a, b (from, to), radiusTo, heightTo, fov, fovTo, ease
	function s.orbit(seconds: number, o: any)
		s.shot(seconds, function(_, q)
			local k = ease(o.ease, q)
			local mid = aimOf(o.at, k)
			local a = mix(o.a or 0, o.b or 0, k)
			local r = mix(o.radius or 20, o.radiusTo or o.radius or 20, k) * s.fit(1.6)
			local pos = mid + V(math.sin(a) * r, mix(o.height or 4, o.heightTo or o.height or 4, k), -math.cos(a) * r)
			return CFrame.lookAt(s.dry(pos), mid), mix(o.fov or 60, o.fovTo or o.fov or 60, k)
		end)
	end

	-- Beside the swimming fish. `from` = the camera in its frame, in fish lengths: x = its right, y = up,
	-- z = behind it (V(1.1, 0.2, -0.2) = next to its head); o: to (glides there), ahead (looks that far
	-- before its nose, 0.1), fov, fovTo, roll
	function s.ride(seconds: number, from: Vector3, o: any?)
		local opts = o or {}
		s.shot(seconds, function(_, q)
			local k = smooth(q)
			local cf: CFrame = s.cf or CFrame.new(s.at(0, 6, 0))
			local spot = from:Lerp(opts.to or from, k) * s.length * s.fit(1.5)
			local pos = cf.Position + cf.RightVector * spot.X + UP * spot.Y - cf.LookVector * spot.Z
			return CFrame.lookAt(s.dry(pos), cf.Position + cf.LookVector * s.length * (opts.ahead or 0.1)) * CFrame.Angles(0, 0, opts.roll or 0), mix(opts.fov or 70, opts.fovTo or opts.fov or 70, k)
		end)
	end

	-- straight down on the ring, close enough that it just fits; roll = how far it turns (radians)
	function s.fromAbove(seconds: number, roll: number?)
		local cam = workspace.CurrentCamera
		local view = if cam then cam.ViewportSize else Vector2.new(16, 9)
		local wide = math.min(0.83, view.X / math.max(view.Y, 1)) -- (0.83: between the black bars)
		local high = (s.R + 5.3) / math.tan(math.rad(25)) / wide
		s.shot(seconds, function(_, k)
			local a = (roll or 0) * (smooth(k) - 0.65)
			local pos = s.at(0, high * (1.1 - 0.1 * smooth(k)), 0)
			return CFrame.lookAt(pos, s.at(0, 0, 0), s.C:VectorToWorldSpace(V(math.sin(a), 0, math.cos(a)))), 50 - 5 * k ^ 6
		end)
	end

	-- the quiet end: from the sea over the still ring to you, standing there alone
	function s.still(seconds: number)
		local far = 13.5 * s.fit(1.6)
		local look = s.at(0, s.top + 3, s.R)
		s.shot(seconds, function(_, k)
			local e = 1 - (1 - k) ^ 2.4
			local pos = s.at(mix(-13, 0, e), s.top + mix(8.5, 4, e), s.R - mix(50, far, e))
			return CFrame.lookAt(s.dry(pos), look), mix(62, 55, e)
		end)
	end

	-- Close-ups of a fish that hangs still (freeze it first: s.swim(nil)). Any length.
	-- s.parts() = where things are on it: { mid, out (toward its best side), nose, eye, badge, flank, beside, shape }
	function s.parts(): any
		local body: CFrame = s.cf or CFrame.new(s.at(0, 8, 0))
		local mid = body.Position
		local shape: Vector3 = s.shape * s.length
		local nose = body.LookVector
		local out = if s.kind == "side" then body.RightVector elseif s.kind == "top" then body.UpVector else nose
		local badge: Vector3, eye: Vector3 = show.fish.side(), show.fish.eye()
		if s.kind == "side" then
			local lean = (badge - mid):Dot(out)
			if (if math.abs(lean) > 0.05 then lean else out:Dot(s.C.LookVector)) < 0 then
				out = -out
			end
			local e = (eye - mid):Dot(out)
			if e < 0 then
				eye -= out * (2 * e) -- the eye on this side
			end
		else -- (side() means the flank, and these show their back or their face)
			badge = mid + out * (if s.kind == "top" then shape.Y else shape.Z) * 0.45
		end
		return {
			mid = mid,
			out = out,
			nose = nose,
			eye = eye,
			badge = badge,
			flank = if s.kind == "front" then body.RightVector else nose,
			-- on flat ones and faces: a bit from the side that eye is on
			beside = body.RightVector * math.clamp((eye - mid):Dot(body.RightVector) / math.max(shape.X * 0.3, 0.1), -1, 1),
			shape = shape,
		}
	end
	-- round you, from your open mouth to over your shoulder, and there the fish hangs
	function s.gaspShot(seconds: number)
		local mid: Vector3, head = s.parts().mid, s.head()
		local fit = s.fit(1.4)
		s.shot(seconds, function(_, k)
			local a = mix(0.45, 2.75, smooth(k ^ 1.15))
			local r = mix(5, 9, k) * fit
			local pos = head + V(-math.sin(a) * r, mix(-0.6, 1.6, k), -math.cos(a) * r)
			return CFrame.lookAt(s.dry(pos), head:Lerp(mid, smooth((k - 0.35) / 0.45))), mix(50, 58, k)
		end)
	end
	-- its eye, with a twinkle halfway
	function s.eyeShot(seconds: number)
		local f, kind = s.parts(), s.kind
		local tall = (if kind == "side" then math.min(s.length * 0.27, f.shape.Y * 0.85) else s.length * (if kind == "top" then 0.26 else 0.4)) * s.fit(1.35)
		s.after(seconds * 0.45, function()
			s.twinkle(f.eye + f.out * 0.5, tall * 0.5)
			s.sound("chime", 0.7, 1.5)
		end)
		s.shot(seconds, function(_, k)
			local d = tall / 2 / math.tan(math.rad(17)) * mix(1.35, 0.92, 1 - (1 - k) ^ 2)
			local way = if kind == "front" then (f.out + f.beside * 0.35).Unit elseif kind == "top" then (f.out * 0.6 + f.nose * 0.7 + f.beside * 0.4).Unit else (f.out + f.nose * 0.55 + V(0, 0.08, 0)).Unit
			return CFrame.lookAt(s.dry(f.eye + way * d), f.eye - (if kind == "front" then f.beside else f.flank) * tall * 0.12) * CFrame.Angles(0, 0, mix(0.2, 0.1, k)), 34
		end)
	end
	-- its side (the back of flat ones, the front of ones with a face), turning into place like a dial
	function s.sideShot(seconds: number)
		local f, kind = s.parts(), s.kind
		local tall = s.length * (if kind == "front" then 0.75 elseif kind == "top" then 0.62 else 0.42) * s.fit(1.5)
		s.shot(seconds, function(_, k)
			local e = 1 - (1 - k) ^ 3
			local d = tall / 2 / math.tan(math.rad(20)) * mix(1.7, 1, e)
			local pos = f.badge + (f.out + V(0, -0.14, 0)).Unit * d
			return CFrame.lookAt(s.dry(pos), f.badge) * CFrame.Angles(0, 0, if s.calm then 0 else mix(-0.6, -0.05, e)), 40
		end)
	end
	-- along its back, up and over
	function s.backShot(seconds: number)
		local f, kind = s.parts(), s.kind
		local shape: Vector3, mid: Vector3 = f.shape, f.mid
		local level: Vector3 = f.nose * V(1, 0, 1)
		local ahead = if level.Magnitude > 0.05 then level.Unit else s.C.LookVector
		local long = if kind == "side" then shape.Z / 2 elseif kind == "top" then math.max(shape.X, shape.Z) / 2 else shape.X / 2
		local high = if kind == "top" then shape.X * 0.4 else shape.Y * 0.5
		s.shot(seconds, function(_, k)
			local e = smooth(k)
			local pos = mid + ahead * mix(-long * 1.15 - 2.5, long * 0.15, e) + UP * (high + mix(1.6, 9, e * e))
			local aim = mid + ahead * mix(long * 0.8, long * 0.6, e) + UP * mix(high * 0.4, -4, e)
			return CFrame.lookAt(s.dry(pos), aim), mix(82, 70, e)
		end)
	end
end

---- water, weather, light ----
-- kind of weather: how it looks and moves. `from` = the middle of its box on the stage, `box` = its size
local WEATHER: { [string]: any } = {
	rain = { texture = SQUARE, a = rgb(190, 214, 232), b = rgb(120, 156, 190), size = numbers(0, 0.16, 1, 0.16), squash = 3, life = { 0.7, 0.9 }, speed = { 62, 74 }, way = Enum.NormalId.Bottom, from = V(0, 42, -8), box = V(90, 1, 70), rate = 190 },
	snow = { texture = SQUARE, a = rgb(244, 248, 252), b = rgb(206, 222, 238), size = numbers(0, 0.34, 0.9, 0.34, 1, 0), life = { 5, 7 }, speed = { 4, 7 }, way = Enum.NormalId.Bottom, from = V(0, 30, -8), box = V(80, 1, 66), rate = 55, spread = 25, spin = 60 },
	ash = { texture = SQUARE, a = rgb(150, 142, 148), b = rgb(84, 78, 90), size = numbers(0, 0.3, 0.9, 0.26, 1, 0), life = { 5, 7 }, speed = { 3, 5 }, way = Enum.NormalId.Bottom, from = V(0, 28, -8), box = V(80, 1, 66), rate = 45, spread = 40, spin = 90 },
	petals = { texture = SQUARE, a = rgb(248, 196, 214), b = rgb(228, 140, 170), size = numbers(0, 0.42, 0.9, 0.42, 1, 0), life = { 5, 7 }, speed = { 4, 7 }, way = Enum.NormalId.Bottom, from = V(0, 28, -8), box = V(80, 1, 66), rate = 40, spread = 45, spin = 160, pull = V(3, -1, 0) },
	embers = { texture = SQUARE, a = "hot", b = "main", size = numbers(0, 0.4, 0.6, 0.3, 1, 0), life = { 2, 3.6 }, speed = { 5, 12 }, way = Enum.NormalId.Top, from = V(0, 1, -4), box = V(64, 1, 60), rate = 50, spread = 22, spin = 120, glow = 0.7 },
	bubbles = { texture = BUBBLE, a = rgb(236, 248, 252), b = rgb(160, 206, 226), size = numbers(0, 0.2, 0.7, 0.7, 1, 0), life = { 2, 3.5 }, speed = { 4, 9 }, way = Enum.NormalId.Top, from = V(0, 1, 0), box = V(44, 1, 44), rate = 40, spread = 15 },
	stars = { texture = SPARKLE, a = "pale", b = "hot", size = numbers(0, 0, 0.5, 1.4, 1, 0), life = { 1, 2.2 }, speed = { 0, 0 }, from = V(0, 22, 4), box = V(90, 30, 60), rate = 45, glow = 0.8 },
	motes = { texture = SQUARE, a = "pale", b = "main", size = numbers(0, 0, 0.4, 0.3, 1, 0), life = { 2.5, 4 }, speed = { 0.4, 1.4 }, from = V(0, 12, 0), box = V(64, 20, 60), rate = 40, spread = 180, glow = 0.5 },
}
-- one-off bursts: what they are made of
local BITS: { [string]: any } = {
	pixel = { texture = SQUARE, glow = 0.35, spin = 220 },
	spark = { texture = SPARKLE, glow = 0.7, spin = 120 },
	bubble = { texture = BUBBLE, glow = 0.2, spin = 0 },
	smoke = { texture = SMOKE, glow = 0, spin = 30 },
}

local function addWeather(s: Scene)
	local show, colors = s.show, s.paint

	-- a crown of water cubes; frozen = it hangs until release()
	function s.splash(pos: Vector3, size: number, frozen: boolean?): any
		local handle = show.splash(pos, size, frozen)
		if frozen then
			table.insert(s.loose, handle)
		end
		return handle
	end
	-- a column of water; `seconds` = how long it stands (math.huge: until handle.stop())
	function s.column(pos: Vector3, height: number, width: number, seconds: number?): any
		local handle = show.geyser(pos, height, width, seconds or 1)
		table.insert(s.loose, handle)
		return handle
	end
	-- a ring racing out over the water (or at any height: at = Vector3)
	-- o: color, at, from, to, seconds, height, width
	function s.wave(o: any?)
		local opts = o or {}
		show.pulse({ color = opts.color or s.colors.main, pos = opts.at, from = opts.from or 3, to = opts.to or 60, seconds = opts.seconds or 0.8, height = opts.height, width = opts.width })
	end

	-- "rain" "snow" "ash" "petals" "embers" "bubbles" "stars" "motes"
	-- o: much (1), color, color2, at (Vector3, middle of the cloud), box (Vector3), size (times)
	-- Returns { much(n), stop() }; stop lets what is in the air finish.
	function s.weather(kind: string, o: any?): any
		local opts, w = o or {}, WEATHER[kind] or WEATHER.motes
		local part = piece(s.box, "Part", { Name = "Weather", Transparency = 1, Size = opts.box or w.box, CFrame = CFrame.new(opts.at or s.C:PointToWorldSpace(w.from)) })
		local a = opts.color or colors[w.a] or w.a
		local b = opts.color2 or (if opts.color then shade(opts.color, -0.3) else colors[w.b] or w.b)
		local size: NumberSequence = w.size
		if opts.size then
			local keys = {}
			for _, key in size.Keypoints do
				table.insert(keys, NumberSequenceKeypoint.new(key.Time, math.min(key.Value * opts.size, 10)))
			end
			size = NumberSequence.new(keys)
		end
		local e = Ui.new("ParticleEmitter", {
			Texture = w.texture,
			Color = ColorSequence.new(a, b),
			Size = size,
			Transparency = NumberSequence.new(0),
			Lifetime = NumberRange.new(w.life[1], w.life[2]),
			Speed = NumberRange.new(w.speed[1], w.speed[2]),
			SpreadAngle = Vector2.new(w.spread or 0, w.spread or 0),
			RotSpeed = NumberRange.new(-(w.spin or 0), w.spin or 0),
			Acceleration = w.pull or Vector3.zero,
			LightEmission = w.glow or 0.1,
			LightInfluence = if w.glow then 0 else 0.5,
			Shape = Enum.ParticleEmitterShape.Box,
			ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume,
			Rate = 0,
		})
		if w.way then
			e.EmissionDirection = w.way
		end
		if w.squash then
			e.Squash = NumberSequence.new(w.squash)
			e.Orientation = Enum.ParticleOrientation.VelocityParallel
		end
		e.TimeScale = math.min(s.rate, 1)
		e.Parent = part
		table.insert(s.emitters, e)
		local handle = {}
		function handle.much(n: number)
			e.Rate = w.rate * n * (if s.low then 0.5 else 1) * (if s.calm then 0.6 else 1)
		end
		function handle.stop()
			e.Rate = 0
		end
		handle.much(opts.much or 1)
		return handle
	end

	-- a puff of bits. o: kind ("pixel", "spark", "bubble", "smoke"), color, color2, size (0.8), speed (14),
	-- life (0.9), pull (gravity, 24; under 0 = it rises), reach (how big the spot is they come from)
	local puffs: { [string]: any } = {}
	function s.puff(pos: Vector3, count: number, o: any?)
		local opts = o or {}
		local kind: string = if BITS[opts.kind] then opts.kind else "pixel"
		local look, puff = BITS[kind], puffs[kind]
		if not puff then
			puff = { part = piece(s.box, "Part", { Name = "Puff", Transparency = 1, CFrame = s.C }) }
			puff.e = Ui.new("ParticleEmitter", { Texture = look.texture, LightEmission = look.glow, LightInfluence = 0.2, SpreadAngle = Vector2.new(180, 180), Rotation = NumberRange.new(0, 360), RotSpeed = NumberRange.new(-look.spin, look.spin), Drag = 1.5, Rate = 0, Parent = puff.part })
			table.insert(s.emitters, puff.e)
			puffs[kind] = puff
		end
		local e: ParticleEmitter = puff.e
		local color = opts.color or colors.hot
		local size, speed, life, reach = math.min(opts.size or 0.8, 9), opts.speed or 14, opts.life or 0.9, opts.reach or 1
		puff.part.Size = V(reach, reach, reach)
		puff.part.CFrame = CFrame.new(pos)
		e.Color = ColorSequence.new(color, opts.color2 or shade(color, -0.35))
		e.Size = numbers(0, size, 0.6, size * 0.8, 1, 0)
		e.Speed = NumberRange.new(speed * 0.4, speed)
		e.Lifetime = NumberRange.new(life * 0.6, life)
		e.Acceleration = V(0, -(opts.pull or 24), 0)
		e.TimeScale = math.min(s.rate, 1)
		e:Emit(math.ceil(math.min(count, 80) * (if s.low then 0.5 else 1) * (if s.calm then 0.6 else 1)))
	end

	-- a soft beam of light between two points. o: color, width (3), width2, alpha (0.45, 1 = gone)
	-- Returns { set(from, to), fade(alpha, seconds), stop() }
	function s.ray(from: Vector3, to: Vector3, o: any?): any
		local opts = o or {}
		if not s.rayPart then
			s.rayPart = piece(s.box, "Part", { Name = "Rays", Transparency = 1, Size = V(0.2, 0.2, 0.2), CFrame = s.C })
		end
		local a0 = Ui.new("Attachment", { Parent = s.rayPart })
		local a1 = Ui.new("Attachment", { Parent = s.rayPart })
		a0.WorldPosition, a1.WorldPosition = from, to
		local color = opts.color or colors.hot
		local ray: any = { alpha = opts.alpha or 0.45 }
		local beam = Ui.new("Beam", { Attachment0 = a0, Attachment1 = a1, FaceCamera = true, Segments = 1, LightEmission = 0.5, LightInfluence = 0, Width0 = opts.width or 3, Width1 = opts.width2 or opts.width or 3, Color = ColorSequence.new(shade(color, 0.35), color), Transparency = NumberSequence.new(ray.alpha, math.min(1, ray.alpha + 0.35)), Parent = s.rayPart })
		function ray.set(p: Vector3, q: Vector3)
			a0.WorldPosition, a1.WorldPosition = p, q
		end
		function ray.fade(alpha: number, seconds: number?)
			local was = ray.alpha
			s.over(seconds or 0.01, function(k)
				ray.alpha = mix(was, alpha, k)
				beam.Transparency = NumberSequence.new(math.clamp(ray.alpha, 0, 1), math.clamp(ray.alpha + 0.35, 0, 1))
			end)
		end
		function ray.stop()
			beam:Destroy()
			a0:Destroy()
			a1:Destroy()
		end
		return ray
	end

	-- drops that hang in the air: half of them round `a`, half round `b`
	function s.hang(a: Vector3, b: Vector3?)
		for i = 1, if s.low then 6 else 16 do
			local size = 0.25 + (i * 0.37) % 0.75
			local p = s.take(V(size, size, size), if i % 3 == 0 then rgb(238, 248, 250) else rgb(180, 214, 230))
			if p then
				local turn, r = i * 2.39996, 3.5 + (i * 2.7) % 5.5
				p.CFrame = CFrame.new(s.dry((if i % 2 == 0 then a else b or a) + V(math.cos(turn) * r, ((i * 1.9) % 6) - 2.4, math.sin(turn) * r)))
				table.insert(s.drops, p)
			end
		end
	end
	function s.letFall()
		local list = s.drops
		s.drops = {}
		s.over(1, function(_, t)
			for _, p in list do
				if p.Position.Y > s.C.Y + 0.6 then
					p.CFrame -= V(0, math.min(t * 1.2, 1.6), 0)
				else
					p.CFrame = AWAY
				end
			end
		end, function()
			for _, p in list do
				s.give(p)
			end
		end)
	end

	-- Echoes: how you stand right now, again round the ring at these angles; hidden until s.haunt
	function s.remember(angles: { number })
		for _, a in angles do
			local fig = s.figure({ hidden = true })
			-- (from your place now to the same place turned round the middle)
			table.insert(s.echoes, { fig = fig, from = show.actor.at, angle = a })
		end
	end
	-- they run round the ring for a while, the other way than the fish
	function s.haunt(seconds: number)
		s.over(seconds, function(_, t)
			local clear = 1 - 0.5 * smooth(t / 0.3) * smooth((seconds - t) / 0.4)
			for _, echo in s.echoes do
				echo.fig.show(true)
				echo.fig.fade(clear)
				echo.fig.place(s.C * CFrame.Angles(0, -(echo.angle - t * 0.55), 0) * s.C:ToObjectSpace(echo.from))
			end
		end, function()
			for _, echo in s.echoes do
				echo.fig.stop()
			end
			table.clear(s.echoes)
		end)
	end
end

---- the ring's 60 marks, the sign, the words ----
local function addSigns(s: Scene, sigil: any)
	local show, colors = s.show, s.colors

	-- They light up one after the other, clockwise from where you stand, with a tick on every fifth.
	-- o: from (which mark is first, 1..60), back (the other way round), both (two ways at once), quiet,
	-- colors = { on every fifth, between, between }
	function s.marks(seconds: number, o: any?)
		local opts = o or {}
		local ring = show.ring
		local n = #ring.marks
		local set = opts.colors or { colors.pale, colors.main, colors.hot }
		local lit = 0
		local want = if opts.both then n // 2 + 1 else n
		s.over(seconds, function(k)
			while lit < math.min(want, math.floor(k * want) + 1) do
				local step = lit
				lit += 1
				for way = 1, if opts.both then 2 else 1 do
					local d = if (opts.back == true) ~= (way == 2) then -step else step
					local i = ((opts.from or 1) - 1 + d) % n + 1
					local five = (i - 1) % 5 == 0
					ring.light(i, if five then set[1] else set[2 + i % (#set - 1)])
				end
				if step % 5 == 0 and not opts.quiet then
					s.sound("tick", 0.8, 0.8 + 0.7 * step / want)
				end
			end
		end)
	end
	function s.mark(i: number, color: Color3?)
		show.ring.light((i - 1) % #show.ring.marks + 1, color or colors.main)
	end
	function s.marksOff()
		show.ring.dark()
	end

	-- The sign: planned now, built a few parts at a time during the first shots
	s.strokes, s.moves, s.spin = {}, {}, 0
	s.plane = s.C * CFrame.new(0, 0.6, 0) -- clear of the glass sea
	s.signScale, s.plateOn = 1, true
	local plate: BasePart? = nil
	if sigil then
		-- (the ready signs were planned with twice the strokes this film can afford)
		local own = type(sigil) == "function"
		local pen: any = newPen(if own then (if s.low then 0.5 else 1) elseif s.low then 0.36 else 0.55, not own)
		pen.low = s.low or not own
		pen.few = s.low
		local draw = if type(sigil) == "function" then sigil else SIGILS[sigil] or SIGILS.compass
		s.moves = draw(pen, colors) or {}
		pen.close()
		s.strokes = pen.strokes
		if #s.strokes > 120 and type(sigil) == "function" and RunService:IsStudio() then
			warn("[RareCatch] " .. #s.strokes .. " strokes in one sign: aim for 80")
		end
		plate = piece(s.box, "Part", { Name = "Plate", Shape = Enum.PartType.Cylinder, Material = SMOOTH, Color = colors.dark, Transparency = 1, Size = V(0.06, 1, 1), CFrame = AWAY })
		-- When the props are built it is clear how many strokes still fit (140 parts in a scene, 60 on slow
		-- phones). The smallest go first, and of equal ones every second one, so a circle becomes a dotted one.
		table.insert(s.signJobs, function()
			local over = #s.strokes - (if s.low then math.max(28, 60 - s.out) else math.max(80, 140 - s.out))
			if over <= 0 then
				return
			end
			local list = {}
			for i, item in pen.items do
				local area = 0
				for _, st in item do
					area += st.size.X * st.size.Y * st.size.Z
				end
				table.insert(list, { item = item, i = i, worth = area * (if i % 2 == 0 then 0.5 else 1) })
			end
			table.sort(list, function(a, b)
				return if a.worth ~= b.worth then a.worth < b.worth else a.i < b.i
			end)
			for _, one in list do
				if over <= 0 then
					break
				end
				over -= #one.item
				for _, st in one.item do
					st.cut = true
				end
			end
		end)
		for _, st in s.strokes do
			table.insert(s.signJobs, function()
				if s.wiped or st.cut then
					return
				end
				local props: any = { Name = "Stroke", Color = PEARL, Size = V(0.05, 0.05, 0.05), CFrame = AWAY }
				if st.class == "Cylinder" then
					props.Shape = Enum.PartType.Cylinder
				end
				st.part = piece(s.box, if st.class == "WedgePart" then "WedgePart" else "Part", props)
			end)
		end
	end
	-- Another place for the sign than flat on the water: `cf` = its middle, the side you see looks along
	-- +Y of it. s.upright(pos) makes one that stands in the air and faces the sea side.
	-- scale 1 = 18 studs in radius; plate = the dark disc behind it (only flat signs have one)
	function s.signAt(cf: CFrame, scale: number?, withPlate: boolean?)
		s.plane = cf
		s.plateOn = if withPlate ~= nil then withPlate else cf.UpVector.Y > 0.9
		local k = (scale or 1) / s.signScale
		s.signScale *= k
		for _, st in s.strokes do
			st.size *= k
			st.mid *= k
			st.rel = st.rel.Rotation + st.rel.Position * k
			if st.from then
				st.from *= k
			end
		end
	end
	function s.upright(pos: Vector3): CFrame
		-- its +Y looks to the camera (-Z), its "up" (+Z of the drawing) to the sky
		return CFrame.fromMatrix(pos, s.C.RightVector, s.C.LookVector, UP)
	end
	-- `seconds` to draw it; what moves in it speeds up until the fish swims on
	function s.draw(seconds: number)
		s.drawAt, s.drawFor = s.t, seconds
	end
	-- it is swallowed from the rim to the middle
	function s.wipe(seconds: number?)
		if s.drawAt and not s.wipeAt then
			s.wipeAt, s.wipeFor = s.t, seconds or 0.45
		end
	end
	local moving, places = {}, {}
	function s.drawing(dt: number)
		if not s.drawAt or s.wiped then
			return
		end
		local t = s.t - s.drawAt
		local k = t / math.max(s.drawFor, 0.05)
		s.spin += dt * (if s.path then 1.6 else 0.6 + 3 * math.clamp(k, 0, 1.4) ^ 3)
		local gone = if s.wipeAt then math.clamp((s.t - s.wipeAt) / math.max(s.wipeFor, 0.05), 0, 1) else 0
		-- dark ink runs out over the water first (solid: the glass sea and see-through parts don't mix)
		if plate then
			local ink = 38.6 * s.signScale * smooth(k * 5) * (1 - gone)
			local seen = s.plateOn and ink > 0.2
			plate.Size = V(0.06, math.max(ink, 0.05), math.max(ink, 0.05))
			plate.Transparency = if seen then 0 else 1
			plate.CFrame = s.plane * CFrame.new(0, -0.16, 0) * CFrame.Angles(0, 0, math.pi / 2)
		end
		table.clear(moving)
		table.clear(places)
		local where: { [string]: CFrame } = {}
		for name, fn in s.moves do
			where[name] = s.plane * fn(t, s.spin)
		end
		for _, st in s.strokes do
			local part = st.part
			if not part then
				continue
			end
			if gone >= 1 then
				part:Destroy()
				st.part = nil
				continue
			elseif gone > 0 and st.mid.Magnitude > 19.5 * s.signScale * (1 - gone) then
				part.Transparency = 1
			end
			local base = if st.group and where[st.group] then where[st.group] else s.plane
			if not st.done then
				local p = math.clamp((k - st.at * 0.92) / 0.08, 0, 1)
				if p <= 0 then
					continue
				end
				local rel
				if st.from then
					local len = st.size.X * p
					part.Size = V(math.max(len, 0.05), st.size.Y, st.size.Z)
					rel = st.rel.Rotation + (st.from + st.dir * (len / 2))
				else
					-- a small overshoot, like a stamp
					local e = if p < 1 then p * (1 + 1.1 * math.sin(p * math.pi)) else 1
					part.Size = V(math.max(st.size.X * (if st.class == "Part" then e else 1), 0.05), math.max(st.size.Y * e, 0.05), math.max(st.size.Z * e, 0.05))
					rel = st.rel.Rotation + (st.mid + (st.rel.Position - st.mid) * e)
				end
				part.CFrame = base * rel
				if p >= 1 then
					st.done = true
					part.Color = st.color -- white hot until it is finished
				end
			elseif st.group then
				table.insert(moving, part)
				table.insert(places, base * st.rel)
			end
		end
		if #moving > 0 then
			workspace:BulkMoveTo(moving, places, Enum.BulkMoveMode.FireCFrameChanged)
		end
		if gone >= 1 then
			s.wiped = true
		end
	end

	-- One line of big words. o: style ("fade", "slam", "type", "rise"), y (500; the picture is 640 high and
	-- 1040 wide), size (66), color (the lower half of the letters)
	function s.words(text: string, seconds: number, o: any?)
		local opts = o or {}
		s.said = true
		local tall = opts.size or 66
		local l = Ui.label({ Name = "RareWords", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, opts.y or 500), Size = UDim2.fromOffset(960, tall), Text = text, TextColor3 = WHITE, TextTransparency = 1, StrokeThickness = 4, ZIndex = 3, Parent = show.text })
		Ui.gradient(WHITE, (opts.color or s.paint.hot):Lerp(WHITE, 0.45)).Parent = l
		local size = Ui.new("UIScale", { Parent = l })
		table.insert(s.captions, { l = l, stroke = l:FindFirstChildOfClass("UIStroke"), size = size, at = os.clock(), seconds = seconds, style = if s.calm then "fade" else opts.style or "fade", y = opts.y or 500, letters = utf8.len(text) or #text })
	end
	function s.speak()
		for i = #s.captions, 1, -1 do
			local c = s.captions[i]
			local t = os.clock() - c.at
			local clear = 1 - smooth(t / (if c.style == "slam" then 0.08 else 0.25)) * smooth((c.seconds - t) / 0.25)
			c.l.TextTransparency = clear
			if c.stroke then
				c.stroke.Transparency = clear
			end
			if c.style == "slam" then
				c.size.Scale = 1 + 1.4 * (1 - math.clamp(t / 0.18, 0, 1)) ^ 2
			elseif c.style == "type" then
				c.l.MaxVisibleGraphemes = math.ceil(math.clamp(t / math.min(c.seconds * 0.5, 1.1), 0, 1) * c.letters)
			elseif c.style == "rise" then
				c.l.Position = UDim2.new(0.5, 0, 0, c.y + 46 * (1 - ease("out", t / 0.5)))
			end
			if t > c.seconds then
				c.l:Destroy()
				table.remove(s.captions, i)
			end
		end
	end
end

---- whole moves that many films share ----
-- out of the middle of the ring and up over the camera, slower and slower until it hangs still
local LEAP = { V(9, -8, 6), V(5, 18, 1), V(-7, 13.5, -9) }

local function addMoves(s: Scene)
	local show, C, colors = s.show, s.C, s.colors

	-- points = { start, top, end } on the stage (your own, or the usual one: s.at(9, -8, 6) and so on)
	function s.leap(seconds: number, points: { Vector3 }?)
		local path = points
		if not path then
			path = {}
			for i, p in LEAP do
				(path :: any)[i] = s.at(p.X, p.Y, p.Z)
			end
		end
		local lens = s.at(-3, 5, -s.R - 6)
		s.swim(function(t)
			local k = 1 - (1 - math.clamp(t / seconds, 0, 1)) ^ 2
			local pos, dir = bezier(path :: any, k)
			return s.pose(pos, dir, lens, 0.15), 8 * (1 - k * 0.7), 0
		end)
	end
	s.LEAP_AT = s.at(7.5, 0.6, 4.8) -- where the usual leap leaves the water

	-- Round and round over the ring: high over your head by the beach, low past the camera. s.speed =
	-- radians a second (change it any time), s.angle = where it is (0 = by the beach, clockwise).
	-- o: lens (Vector3), fromMiddle = it winds out from the middle first, speed, angle, r (19), high (6.5)
	function s.race(o: any?)
		local opts = o or {}
		s.speed, s.angle = opts.speed or s.speed, opts.angle or s.angle
		local r, high = opts.r or s.R - 5, opts.high or 6.5
		local function spot(q: number, grow: number): Vector3
			local lift = (0.5 + 0.5 * math.cos(q)) ^ 1.5
			return s.round(q, r * grow, s.top + 1.4 + s.shape.Y * s.length * 0.42 + high * lift)
		end
		s.swim(function(t, dt)
			s.angle += s.speed * dt
			local grow = math.max(if opts.fromMiddle then smooth(0.25 + t / 0.5) else 1, 0.15)
			local pos = spot(s.angle, grow)
			local way = spot(s.angle + (if s.speed < 0 then -0.05 else 0.05), grow) - pos
			local bank = if s.kind == "side" then math.clamp(s.speed * 0.11, -0.5, 0.5) else 0
			return s.pose(pos, way.Unit, opts.lens, bank), 5 + math.abs(s.speed), -math.clamp(s.speed, -2, 2)
		end)
	end

	-- up over the middle and straight down into it, with a splash, a wave, and the sign swallowed
	function s.dive(seconds: number)
		local from: Vector3 = if s.cf then s.cf.Position else s.at(0, 12, 0)
		local path = { from, s.at(0, 27, 0), s.at(0, -s.length * 0.6 - 2, 0) }
		local flat = (path[2] - from) * V(1, 0, 1)
		local right = (if flat.Magnitude > 0.5 then flat.Unit else -C.LookVector):Cross(UP)
		local lens = s.at(0, 4, -s.R - 8)
		s.swim(function(t)
			local pos, dir = bezier(path, math.clamp(t / seconds, 0, 1) ^ 1.25)
			if s.kind == "front" then
				return s.pose(pos, dir, lens), 7, 0
			end
			-- tips over its own nose, so it can't flip on the way down
			return CFrame.fromMatrix(pos, right, (-dir):Cross(right), -dir), 8, 0
		end)
		s.after(seconds * 0.84, function()
			s.ribbon(false)
			s.splash(s.at(0, 0.6, 0), if s.calm then 5 else 8)
			s.sound("splash", 1, 0.8)
			if not s.calm then
				s.sound("boom", 0.8, 1.1)
				s.shake(2, 0.6)
			end
			s.wave({ from = 3, to = if s.calm then 30 else 75, seconds = 0.9 })
			s.wipe(0.45)
		end)
	end

	-- hangs over a sign on the water: nose to the beach, and ones with a face look up at you
	function s.hover()
		s.resize(if s.kind == "side" then (if s.studs > 19 then 12.5 else 10.5) elseif s.kind == "top" then 8.5 else 7.5)
		local pos = s.at(0, s.top + 3.2, 0)
		local beach = -C.LookVector
		s.swim(nil)
		s.place(if s.kind == "front" then CFrame.lookAt(pos, pos + UP, beach) else CFrame.lookAt(pos, pos + beach, UP), 0, 0)
	end

	-- The end of every film: the fish is gone, dusk, the camera glides to you on your spot, and the words
	-- come (the act's line, unless the film has said something itself). SizeUp starts from here.
	-- text = other words, false = none. Then s.beat(seconds) and return.
	function s.calmSea(seconds: number, text: (string | boolean)?)
		s.path = nil
		s.slow(1)
		s.letGo()
		show.fish.hide()
		s.quiet("fanfare")
		s.act("stand", 0)
		s.stand()
		show.bars(false)
		show.grey(0, 0.3)
		show.tint(nil, 0, 0.5)
		show.lights(1, 1, 1, 0.3)
		show.fade(show.cover.BackgroundColor3, 1, 0.3)
		s.wipe(0.3)
		s.home = true
		-- (from early in the morning a whole day would race by: there it is evening right at the cut)
		local now = Sky.phase()
		s.sky("dusk", if now > 0.93 or now < 0.2 then 0 elseif s.calm then seconds else 1)
		s.still(seconds)
		s.sound("chime", 0.5, 0.6)
		local line = if type(text) == "string" then text elseif text == nil and not s.said then s.line else nil
		if line then
			s.words(line, seconds)
		end
	end
end

-- the entry of a fish in Config, or nil
function CatchKit.specOf(name: string): any
	return Config.FishByName[name]
end

---------------------------------------------------------------------------
-- Beginning and end
---------------------------------------------------------------------------
-- o: act (its colors, length, sky, words and sigil count), sigil (a name in SIGILS or fn(g, c)), rarity
-- ("Secret", "Mythic", "Legendary"), words
function CatchKit.begin(show: any, o: any?): Scene
	local opts = o or {}
	local act = opts.act or {}
	local data = show.data
	local rarity: string = opts.rarity or (if data.rarity == "Secret" then "Secret" else "Mythic")
	local spec: any = Config.FishByName[data.fish] or { name = data.fish, world = 1, c1 = WHITE, c2 = WHITE, c3 = WHITE }
	local colors = table.clone(show.colors)
	-- s.colors are for neon, which draws brighter; s.paint = the same tones for blocks, particles and beams
	local paint = {}
	for name, c in colors do
		paint[name] = if name == "dark" then c:Lerp(WHITE, 0.1) else Color3.new(math.min(c.R * 1.5, 1), math.min(c.G * 1.5, 1), math.min(c.B * 1.5, 1))
	end
	for name, c in act.colors or {} do
		colors[name] = if name == "dark" then c else tone(c)
		paint[name] = c
	end
	local box = Instance.new("Folder")
	box.Name = "RareCatch" -- (client/Roll looks for this name when a film got stuck)
	box.Parent = show.folder

	local C: CFrame = show.center
	local model: Model = show.fish.model
	local kind = model:GetAttribute("AnimKind") or "side"
	local s: Scene = {
		show = show, data = data, spec = spec, rarity = rarity, calm = show.calm, low = show.low,
		C = C, R = show.ring.radius, top = show.top - C.Y, -- the ring's stone, seen from the water
		colors = colors, paint = paint, box = box, kind = kind, line = act.words or opts.words,
		mirrored = kind == "front" and not model:GetAttribute("Mesh"), -- pixel ones look the other way
		zero = os.clock(), due = 0, t = 0, rate = 1, rateFrom = 1, rateTo = 1, rateAt = 0, rateFor = 0,
		timers = {}, ticks = {}, jobs = {}, signJobs = {}, flashes = {}, emitters = {}, loose = {}, captions = {},
		rigs = {}, chains = {}, ghosts = {}, echoes = {}, drops = {}, history = {},
		stock = openStock(box), blocks = {}, out = 0, cap = if show.low then 60 else 140,
		angle = 0, speed = 3, opened = false, home = false, said = false, done = false,
	}
	addBasics(s)
	addProps(s)
	addFish(s)
	addYou(s)
	addCamera(s)
	addWeather(s)
	addSigns(s, opts.sigil or act.sigil)
	addMoves(s)
	if act.length then
		s.studs = act.length
	end
	s.resize(s.studs)
	if act.sky then
		s.sky(act.sky, 0) -- (nobody sees it jump: the picture is still covered)
	end

	-- the one tick that moves it all
	local moved: { BasePart }, to: { CFrame } = {}, {}
	local paced = 1
	s.stop = show.tick(function(real: number)
		local now = os.clock()
		if not s.opened and now - s.zero > 0.7 then
			s.open() -- (the film forgot)
		end
		-- the scene's clock
		s.rate = if s.rateFor <= 0 then s.rateTo else mix(s.rateFrom, s.rateTo, math.clamp((now - s.rateAt) / s.rateFor, 0, 1))
		show.pace = s.rate
		if math.abs(paced - s.rate) > 0.03 or (paced ~= s.rate and s.rate == s.rateTo) then
			paced = s.rate
			for _, e in s.emitters do
				e.TimeScale = math.clamp(paced, 0, 1)
			end
		end
		local dt = real * s.rate
		s.t += dt

		-- what is due, the earliest first: after a slow frame there are several
		for _ = 1, #s.timers do
			local first: number? = nil
			for i, timer in s.timers do
				if now >= timer.at and (not first or timer.at < s.timers[first].at) then
					first = i
				end
			end
			if not first then
				break
			end
			safely(table.remove(s.timers, first).fn)
		end
		s.build(if s.low then 5 else 9)
		if s.path then
			local ok, cf, speed, turn = pcall(s.path, s.t - s.pathAt, dt)
			if ok and typeof(cf) == "CFrame" then
				s.place(cf, speed, turn)
				if s.t > 0 and #s.ghosts > 0 then
					table.insert(s.history, { t = s.t, cf = show.fish.at })
					if #s.history > 150 then
						table.remove(s.history, 1)
					end
				end
			elseif not ok then
				warn("[RareCatch] " .. tostring(cf))
				s.path = nil
			end
		end
		s.clockwork(s.fresh, dt)
		s.fresh = false
		if s.cf then
			s.tail.CFrame = s.cf * CFrame.new(0, 0, s.length * (if kind == "front" then 0.1 else 0.3))
		end
		for i = 1, #s.ticks do
			local entry = s.ticks[i]
			if not entry.dead and not safely(entry.fn, dt, s.t) then
				entry.dead = true
			end
		end
		for i = #s.ticks, 1, -1 do
			if s.ticks[i].dead then
				table.remove(s.ticks, i)
			end
		end
		s.lineStep()
		s.drawing(dt)
		s.speak()

		table.clear(moved)
		table.clear(to)
		for i = #s.rigs, 1, -1 do
			local rig = s.rigs[i]
			if rig.dead then
				table.remove(s.rigs, i)
			elseif rig.dirty then
				rig.dirty = false
				rig.flush(moved, to)
			end
		end
		for i = #s.chains, 1, -1 do
			local chain = s.chains[i]
			if chain.dead then
				table.remove(s.chains, i)
			elseif not safely(chain.flush, moved, to) then
				chain.stop()
				table.clear(moved)
				table.clear(to)
				break
			end
		end
		for i = #s.ghosts, 1, -1 do
			if s.ghosts[i].dead then
				table.remove(s.ghosts, i)
			else
				s.ghosts[i].flush(moved, to)
			end
		end
		if #moved > 0 and #moved == #to then
			workspace:BulkMoveTo(moved, to, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end)
	-- when the stage closes in the middle, the blocks go home before its folder is thrown away
	show.later(function()
		CatchKit.finish(s)
	end)
	return s
end

-- Takes everything back and leaves the show the way SizeUp wants it: the fish hidden, you on your spot
-- looking at the camera, no grey, no slow motion. Safe to call twice.
function CatchKit.finish(s: Scene)
	if s.done then
		return
	end
	s.done = true
	local show = s.show
	local function try(fn: () -> ())
		pcall(fn)
	end
	try(s.stop)
	for _, c in s.captions do
		try(function()
			c.l:Destroy()
		end)
	end
	for _, handle in s.loose do
		try(handle.destroy)
	end
	try(function()
		for p in s.blocks do
			p.CFrame = AWAY
			table.insert(s.stock.free, p)
		end
		table.clear(s.blocks)
		s.stock.folder.Parent = nil
	end)
	try(function()
		s.box:Destroy()
	end)
	for _, name in { "rumble", "riser", "fanfare", "roar", "thunder", "starship", "alarm" } do
		Sfx.stop(name)
	end
	show.pace = 1
	if show.closed then
		return
	end
	try(function()
		show.fish.hide()
		show.ring.dark()
		show.actor.strain = 0
	end)
	try(function()
		show.grey(0, 0)
		show.tint(nil, 0, 0.2)
		show.lights(1, 1, 1, 0.2)
	end)
	try(function()
		show.fade(show.cover.BackgroundColor3, 1, 0.15)
		show.bars(false)
	end)
	if not s.home then -- skipped or broken off somewhere on the way
		try(function()
			show.actor.pose("stand", 0)
			show.actor.place(show.spot)
		end)
		try(function()
			s.still(0.01)
		end)
	end
end

return CatchKit
