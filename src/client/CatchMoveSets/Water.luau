-- Moves in and over the water in front of you (client/CatchMoves explains styles and `m`).
-- Places: x = to the left of the picture (times m.d, the side it comes from), y up from the water, z toward
-- the beach. You stand at z = 24, the stone begins at 20, the water between it and the camera is the stage.
local Icons = require(script.Parent.Icons)

local rgb = Color3.fromRGB
local V = Vector3.new
local FOAM = rgb(236, 246, 250)
local TAU = math.pi * 2

local Water = {}

-- no time: one spin out of the water. spin = "flip" "roll" "yaw"
Water.quick = {
	peak = 0.45,
	go = function(m, p)
		local at, d = m.at, m.d
		m.cue(0, function()
			m.splash(4.5 * d, 17.5, m.L * 0.45)
		end)
		local a, b, c = at(4.5 * d, -1.5, 17.5), at(3 * d, 9.5, 18), at(0.4 * d, 6.8, 18.5)
		return function(k)
			local e = 1 - (1 - k) ^ 1.7
			local cf = m.jump(e, a, b, c)
			cf = cf:Lerp(m.side(cf.Position), m.smooth(k * 1.6))
			local turn = m.turns(1) * m.smooth(k)
			return (m[p.spin or "flip"] or m.flip)(cf, turn), 9
		end
	end,
}

-- one high jump from side to side. flips = turns over its nose, high, wide, over = a big icon it jumps over
Water.leap = {
	peak = 0.42,
	view = V(-1.5, 5, 1.08),
	go = function(m, p)
		local at, d = m.at, m.d
		local wide, high = p.wide or 6.5, p.high or 15
		local under = nil :: any
		if p.over then
			local icon = Icons[p.over]
			under = m.prop(icon.art, { key = icon.key, cell = 1.1, depth = 1, foot = true })
			m.cue(0, under.show)
			m.cue(0.8, function()
				under.burst(0.4, 6)
			end)
		end
		m.cue(0.02, function()
			m.splash(wide * d, 17.5)
		end)
		m.cue(0.84, function()
			m.splash(-wide * 0.8 * d, 17)
			m.act("shock")
		end)
		local a, b, c = at((wide + 1) * d, -2, 17.5), at(0, high, 17.5), at(-(wide + 0.5) * d, -m.L * 0.5, 16.5)
		return function(k, t)
			if under then
				under.place(CFrame.new(at(0, 0.6 - (1 - m.smooth(k * 5)) * 5, 18.5)) * CFrame.Angles(0, 0, math.sin(t * 3) * 0.12))
			end
			if k > 0.93 then
				return nil
			end
			local cf = m.jump(k / 0.92, a, b, c)
			return m.flip(cf, -m.turns(p.flips or 0) * m.smooth(k / 0.8)), 9
		end
	end,
}

-- straight up, turning round its nose like a drill. turns
Water.corkscrew = {
	peak = 0.55,
	view = V(-2.5, 4.6, 1.05),
	go = function(m, p)
		local at, d = m.at, m.d
		m.cue(0, function()
			m.splash(1.5 * d, 17.5, m.L * 0.6)
		end)
		for i = 1, 3 do
			m.cue(i * 0.2, function()
				if m.s.cf then
					m.puff(m.s.cf.Position, 12, { color = FOAM, color2 = m.paint.cool, size = 0.45, speed = 16, life = 0.5, reach = 1 })
					m.sound("whoosh", 0.35, 1 + i * 0.2)
				end
			end)
		end
		return function(k)
			local e = 1 - (1 - k) ^ 2
			local pos = at(m.mix(1.8, -0.6, e) * d, m.mix(-m.L * 0.45, 7.6 + m.L * 0.12, e), 17.8)
			return m.roll(m.pose(pos, m.go(-0.35 * d, 1, 0.1).Unit), m.turns(p.turns or 3) * e), 10
		end
	end,
}

-- a flying fish: hops over the water towards you. hops
Water.skip = {
	peak = 0.62,
	view = V(-4, 5.2, 1.1),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = p.hops or 3
		local function way(k: number): Vector3
			local h = math.abs(math.sin(k * n * math.pi))
			return at(m.mix(13, 0.5, k) * d, 0.9 + m.half * 0.4 + h * (3 + 2.6 * k), m.mix(12.5, 18, k))
		end
		for i = 1, n - 1 do
			m.cue(i / n, function()
				local q = way(i / n)
				local x = m.s.C:PointToObjectSpace(q)
				m.splash(x.X, x.Z, m.L * 0.4)
				m.sound("bubble", 0.5, 0.8 + i * 0.15)
			end)
		end
		return function(k)
			return m.track(way, k * (1 - 0.35 / n), 0.15), 11
		end
	end,
}

-- blows itself up like a balloon, and off it goes: pfffft. big = how many times bigger
Water.puff = {
	peak = 0.62,
	view = V(-2, 5.4, 1.2),
	go = function(m, p)
		local at, d = m.at, m.d
		local big: number = math.min(p.big or 1.6, math.max(10.5 / m.see, 1.25))
		m.cue(0, function()
			m.splash(1.5 * d, 17.6, m.L * 0.4)
			m.sound("bubble", 0.6, 0.7)
		end)
		for i = 1, 3 do
			m.cue(0.18 + i * 0.1, function()
				m.sound("bubble", 0.5, 0.8 + i * 0.22)
			end)
		end
		m.cue(0.6, function()
			m.sound("whoosh", 0.8, 1.6)
			m.act("shock")
		end)
		m.cue(0.62, function()
			m.puff(m.s.cf.Position, 22, { kind = "bubble", color = FOAM, size = 0.7, speed = 14, pull = 2 })
		end)
		return function(k)
			if k < 0.6 then
				local up = 1 - (1 - m.seg(k, 0, 0.28)) ^ 3
				-- in three breaths
				local q = m.seg(k, 0.2, 0.55) * 3
				local breath = (math.floor(q) + m.smooth((q % 1) * 2)) / 3
				m.size(m.mix(1, big, math.min(breath, 1)))
				local shiver = if m.calm then 0 else math.sin(m.t * 60) * 0.05 * m.seg(k, 0.45, 0.6)
				return m.front(at(1 * d, m.mix(-1.5, 5.6, up) + shiver, 17.6), 0.75), 4
			end
			local q = m.seg(k, 0.6, 1)
			m.size(m.mix(big, 1, m.smooth(q * 1.3)))
			local a = q * m.turns(1.5)
			local pos = at((1 + math.sin(a) * 3.4) * d, 5.6 + q * 2.4 + math.sin(a * 2) * 1.1, 17.6 + math.cos(a) * 0.8)
			return m.roll(m.pose(pos, m.go(-math.cos(a) * d, math.cos(a * 2) * 0.7, 0.2).Unit), a), 14
		end
	end,
}

-- swims up in a column of light, beat by beat. beats
Water.pulse = {
	peak = 0.6,
	view = V(-2, 5, 1.05),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = p.beats or 3
		local ray = m.s.ray(at(0, 0.6, 18), at(0, 22, 18), { color = p.light or m.paint.hot, width = m.L * 0.7, width2 = m.L * 1.2, alpha = 0.95 })
		ray.fade(0.55, m.T * 0.25)
		for i = 0, n - 1 do
			m.cue(i / n * 0.8 + 0.02, function()
				m.sound("chime", 0.45, 0.8 + i * 0.2)
				m.s.wave({ from = 1, to = 6 + i * 2, seconds = 0.5, at = at(0, 0.7, 18), color = m.colors.cool, width = 0.6, height = 0.25 })
			end)
		end
		m.cue(0.86, function()
			ray.fade(1, m.T * 0.14)
		end)
		return function(k)
			local q = math.min(k / 0.9, 1) * n
			local beat = (math.floor(q) + 1 - (1 - q % 1) ^ 3) / n
			if q >= n then
				beat = 1
			end
			m.size(1 + 0.12 * math.sin((q % 1) * math.pi))
			local pos = at(math.sin(k * 3) * 0.8 * d, m.mix(-m.half - 0.5, 6.3, beat), 18)
			return m.yaw(m.front(pos, 0.85), math.sin(k * 5) * 0.25), 6
		end
	end,
}

-- glides in low, a big loop, and level again. loops
Water.loop = {
	peak = 0.55,
	view = V(-1, 6, 1.16),
	look = V(0, 6, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = if m.calm then 1 else p.loops or 1
		local r = 2.8 + m.L * 0.22
		m.cue(0.05, function()
			m.sound("whoosh", 0.7, 0.8)
		end)
		m.cue(0.5, function()
			m.sound("whoosh", 0.6, 1.2)
		end)
		m.cue(0.24, function()
			m.splash(0, 17.5, m.L * 0.35)
		end)
		local low = 1.5 + m.half * 0.5
		local function way(k: number): Vector3
			if k < 0.26 then
				local q = k / 0.26
				return at(m.mix(15, 0, q) * d, low + (1 - q) ^ 2 * 3, m.mix(14, 18, q))
			elseif k < 0.82 then
				local a = (k - 0.26) / 0.56 * TAU * n
				return at(-math.sin(a) * r * d, low + r - math.cos(a) * r, 18)
			end
			local q = (k - 0.82) / 0.18
			return at(-q * 3.5 * d, low + q * q * 3, 18)
		end
		return function(k)
			return m.track(way, k, 0.1), 7
		end
	end,
}

-- a wave rolls in with the fish on top. color
Water.surf = {
	peak = 0.7,
	view = V(-3, 6, 1.18),
	go = function(m, p)
		local at, d = m.at, m.d
		local deep, mid = p.color or rgb(70, 140, 186), rgb(122, 186, 214)
		local art = {
			{ 0, 1, 0, 5, 2, 7, deep }, { -0.4, 2.5, 0, 3.6, 1.2, 6.6, mid }, { -1, 3.5, 0, 2.2, 0.9, 6.2, FOAM },
			{ -2.2, 3.1, 1, 0.9, 0.9, 1.6, FOAM }, { -2.4, 2.9, -1.4, 0.8, 0.8, 1.5, FOAM }, { 3.2, 0.7, 0, 2.6, 1.2, 6, deep },
			{ -2.9, 0.6, 2, 1, 0.8, 1.4, FOAM }, { -2.9, 0.6, -1, 1, 0.8, 1.8, FOAM },
		}
		local grow = 0.65 + m.L * 0.055
		local wave = m.prop(art, { foot = false, scale = grow })
		m.cue(0, function()
			wave.show()
			m.sound("splash", 0.9, 0.7)
		end)
		m.cue(0.74, function()
			m.splash(1 * d, 18, m.L * 0.75)
			wave.burst(0.4, 6)
			m.act("shock")
			m.puff(m.face, 14, { color = FOAM, size = 0.5, speed = 10 })
		end)
		return function(k, t)
			local e = m.smooth(k / 0.76)
			local x = m.mix(15, 1.4, e)
			wave.place(CFrame.new(at(x * d, -0.4 + math.sin(t * 7) * 0.15, 17.4)) * CFrame.Angles(0, if d > 0 then math.pi else 0, 0))
			local y = 4 * grow + m.half * 0.8 + math.sin(t * 9) * 0.25
			if k < 0.74 then
				return m.pose(at((x - 0.6) * d, y, 17.4), m.go(-d, 0.12 + math.sin(t * 5) * 0.14, 0).Unit, math.sin(t * 4) * 0.12), 8
			end
			local q = m.seg(k, 0.74, 1)
			return m.flip(m.side(at(m.mix(0.8, 0, q) * d, y + math.sin(q * math.pi) * 2.2, 18), 1), m.turns(-(p.flips or 0)) * m.smooth(q)), 9
		end
	end,
}

-- through a ring of water (or of anything: color), one after the other. rings
Water.hoop = {
	peak = 0.42,
	view = V(-4.5, 5.4, 1.1),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = math.min(p.rings or 1, if m.low then 1 else 3)
		local a, b, c = at(9 * d, -2, 14), at(0.5 * d, 15.5, 17), at(-5.5 * d, 1.5, 19.5)
		m.cue(0.02, function()
			m.splash(7.5 * d, 14.5)
		end)
		local r = m.L * 0.42 + 0.9
		for i = 1, n do
			local when = if n == 1 then 0.42 else m.mix(0.28, 0.62, (i - 1) / (n - 1))
			local cf = m.jump(when / 0.95, a, b, c)
			local dir = (m.jump(when / 0.95 + 0.02, a, b, c).Position - cf.Position).Unit
			local items = {}
			local count = if n == 1 then 14 else 10
			for j = 1, count do
				local q = j / count * TAU
				local w = r * 2.6 * math.pi / count * 0.72
				table.insert(items, { rel = CFrame.new(math.cos(q) * r, math.sin(q) * r, 0) * CFrame.Angles(0, 0, q), size = V(0.6, w, 0.6), color = if j % 2 == 0 then p.color or rgb(142, 200, 226) else FOAM })
			end
			local ring = m.s.rig(items, { at = CFrame.lookAt(cf.Position, cf.Position + dir), hidden = true, scale = 0.05 })
			m.cue(0.01, function()
				ring.show()
				ring.grow(m.T * 0.2, 1, "back")
			end)
			m.cue(when, function()
				ring.burst(0.45, 7)
				m.sound("chime", 0.7, 0.9 + i * 0.2)
				m.puff(cf.Position, 14, { color = FOAM, size = 0.5, speed = 13 })
			end)
		end
		return function(k)
			local cf = m.jump(k * 0.95, a, b, c)
			return m.flip(cf, -m.turns(p.flips or 0) * m.smooth(m.seg(k, 0.4, 0.95))), 9
		end
	end,
}

-- balances on a fountain. spin = turns up there
Water.fountain = {
	peak = 0.5,
	view = V(-2, 5.6, 1.08),
	go = function(m, p)
		local at, d = m.at, m.d
		local column = nil :: any
		local x, high = 1.6 * d, 5.6
		m.cue(0, function()
			column = m.s.column(at(x, 0.6, 18), high, 1.5 + m.L * 0.1, m.T * 0.75)
			m.splash(x, 18, m.L * 0.4)
			m.sound("bubble", 0.7, 0.7)
		end)
		m.cue(0.85, function()
			if column then
				column.stop()
			end
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.25)) ^ 3
			local wob = if m.calm then 0.3 else 1
			local pos = at(x + math.sin(t * 8) * 0.5 * wob, m.mix(-1, high + m.half * 0.8, up) + math.sin(t * 13) * 0.25 * wob, 18)
			return m.yaw(m.side(pos, 1, math.sin(t * 9) * 0.3 * wob), m.turns(p.turns or 1) * m.smooth(m.seg(k, 0.25, 0.9))), 9
		end
	end,
}

-- round and round in a whirlpool, then out of the middle. turns
Water.whirl = {
	peak = 0.72,
	view = V(-1, 8.2, 1.12),
	look = V(0, 3.6, 19),
	go = function(m, p)
		local at, d = m.at, m.d
		local r = 3 + m.L * 0.24
		local items = {}
		local n = if m.low then 10 else 18
		for i = 1, n do
			local a, q = i / n * TAU * 2, i / n
			table.insert(items, { rel = CFrame.new(math.cos(a) * r * (0.35 + 0.75 * q), 0, math.sin(a) * r * (0.35 + 0.75 * q)) * CFrame.Angles(0, -a, 0), size = V(0.5, 0.3, 2.4 * (0.5 + q * 0.6)), color = if i % 3 == 0 then FOAM else rgb(142, 192, 214) })
		end
		local pool = m.s.rig(items, { hidden = true })
		local mid = at(0, 0.75, 16.4)
		m.cue(0, function()
			pool.show()
			m.sound("whoosh", 0.7, 0.6)
			m.sound("bubble", 0.6, 0.6)
		end)
		m.cue(0.66, function()
			m.splash(0, 16.4, m.L * 0.8)
			pool.burst(0.4, 6)
			m.act("shock")
		end)
		local turns = m.turns(p.turns or 2.5)
		return function(k)
			local e = m.seg(k, 0, 0.66)
			local a = turns * e ^ 1.5
			pool.place(CFrame.new(mid) * CFrame.Angles(0, a * d, 0))
			if k < 0.66 then
				local reach = r * (1 - 0.8 * e ^ 2)
				local pos = at(math.cos(a) * reach * d, 0.9 + m.half * 0.45, 16.4 + math.sin(a) * reach)
				return m.pose(pos, m.go(-math.sin(a) * d, 0, math.cos(a)), 0.3), 11
			end
			local q = 1 - (1 - m.seg(k, 0.66, 1)) ^ 2
			return m.roll(m.pose(at(0, m.mix(0, 8, q), 16.8), m.go(-0.3 * d, 1, 0).Unit), a + q * m.turns(1)), 11
		end
	end,
}

-- comes up inside a big bubble, and pop
Water.bubble = {
	peak = 0.62,
	view = V(-2, 5, 1.06),
	go = function(m, p)
		local at, d = m.at, m.d
		local r = m.L * 0.62
		local items = {}
		local n = if m.low then 12 else 22
		for i = 1, n do -- cubes spread over a ball
			local y = 1 - (i - 0.5) / n * 2
			local w, a = math.sqrt(1 - y * y), i * 2.39996
			table.insert(items, { rel = CFrame.new(V(math.cos(a) * w, y, math.sin(a) * w) * r), size = V(1, 1, 1) * r * 0.3, color = if i % 4 == 0 then FOAM else p.color or rgb(168, 220, 240) })
		end
		local shell = m.s.rig(items, { hidden = true, alpha = 0.35 })
		m.cue(0, function()
			shell.show()
			m.splash(1.4 * d, 17.6, m.L * 0.4)
		end)
		m.cue(0.6, function()
			shell.burst(0.35, 7)
			m.sound("bubble", 1, 1.5)
			m.sound("crack1", 0.35, 1.8)
			m.puff(m.s.cf.Position, 18, { kind = "bubble", color = FOAM, size = 0.8, speed = 13, pull = 2 })
			m.act("shock")
		end)
		return function(k, t)
			local up = m.smooth(k / 0.55)
			local drop = m.seg(k, 0.6, 1)
			local pos = at((1.4 + math.sin(t * 4) * 0.5) * d, m.mix(-r, 6.6, up) + math.sin(drop * math.pi) * 1.2 - drop * 0.6, 17.6)
			local cf = CFrame.new(pos) * CFrame.Angles(0, t * 1.4, math.sin(t * 3) * 0.2)
			if k < 0.6 then
				shell.place(cf)
			end
			return m.front(pos, 0.6) * CFrame.Angles(0, 0, if k < 0.6 then math.sin(t * 5) * 0.25 else 0), if k < 0.6 then 3 else 10
		end
	end,
}

-- falls out of the sky like a shooting star, and comes up smoking. fire = false: no smoke
Water.comet = {
	peak = 0.42,
	view = V(-4, 5.6, 1.18),
	look = V(0, 5.6, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		m.s.ribbon(true, p.glow, p.glow2)
		m.sound("whoosh", 0.9, 0.7)
		m.cue(0.36, function()
			m.s.ribbon(false)
			m.splash(0.8 * d, 17, m.L * 0.85)
			m.sound("boom", 0.45, 1.3)
			m.s.shake(0.9, 0.35)
			m.s.wave({ from = 2, to = 20, seconds = 0.6, at = at(0.8 * d, 0.7, 17) })
			m.act("shock")
		end)
		for i = 1, 2 do
			m.cue(0.52 + i * 0.13, function()
				if p.fire ~= false then
					m.puff(m.s.cf.Position, 9, { kind = "smoke", color = rgb(150, 146, 150), size = 1.4, speed = 5, pull = -8, life = 0.7 })
				end
			end)
		end
		local a, b = at(12 * d, 25, 26), at(0.8 * d, -2.5, 17)
		return function(k, t)
			if k < 0.38 then
				local e = (k / 0.38) ^ 1.3
				return m.roll(m.pose(a:Lerp(b, e), (b - a).Unit), m.turns(1) * e), 12
			end
			if k < 0.46 then
				return nil
			end
			local q = m.seg(k, 0.46, 1)
			local pos = at(0.6 * d, m.mix(-1.5, 6.4, 1 - (1 - q) ^ 3), 17.6)
			-- it sees stars
			return m.front(pos, 0.7) * CFrame.Angles(0, 0, math.sin(t * 11) * 0.28 * (1 - q)), 5
		end
	end,
}

-- only its eyes come out: left... right... and there it is, right in front of you
Water.peek = {
	peak = 0.68,
	view = V(-1.5, 4.6, 1.02),
	look = V(0, 4.2, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local spots = p.spots or 2
		for i = 0, spots - 1 do
			m.cue(i * 0.6 / spots + 0.02, function()
				m.sound("bubble", 0.5, 1 + i * 0.25)
				m.puff(at(if i % 2 == 0 then 3.8 * d else -3.4 * d, 0.8, 17), 6, { kind = "bubble", color = FOAM, size = 0.45, speed = 5, pull = 6 })
			end)
		end
		m.cue(0.62, function()
			m.splash(0, 15, m.L * 0.6)
			m.act("shock")
			m.s.shake(0.4, 0.2)
		end)
		return function(k, t)
			if k < 0.6 then
				local q = k / 0.6 * spots
				local i = math.floor(q)
				local up = math.sin((q % 1) * math.pi) ^ 0.6
				local x = if i % 2 == 0 then 3.8 * d else -3.4 * d
				local pos = at(x, m.mix(-m.half - 0.6, m.half * 0.35 + 0.4, up), 17)
				return m.yaw(m.front(pos, 0.9), math.sin(t * 9) * 0.35), 2
			end
			local q = 1 - (1 - m.seg(k, 0.6, 0.86)) ^ 3
			local pos = at(0, m.mix(-m.half, 4.7, q), 16.4)
			return m.front(pos, 0.92) * CFrame.Angles(0, 0, math.sin(t * 16) * 0.1 * q), 8
		end
	end,
}

-- pops up here, there and everywhere. pops
Water.mole = {
	peak = 0.8,
	view = V(-1, 5.6, 1.08),
	look = V(0, 3.8, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = p.pops or 4
		local xs, zs = { 4.6, -4, 1.2, -5.2, 3.2, -1.5 }, { 16.5, 17.5, 15, 16, 18, 16.5 }
		for i = 1, n do
			m.cue((i - 1) / n + 0.01, function()
				local j = (i - 1) % 6 + 1
				m.splash(xs[j] * d, zs[j], m.L * 0.32)
				m.sound("bubble", 0.7, 0.8 + i * 0.18)
				if i < n then
					m.s.face(at(xs[j] * d, 2, zs[j]))
					m.moved = true
				end
			end)
		end
		return function(k)
			local q = math.min(k * n, n - 0.001)
			local i = math.floor(q)
			local r = q % 1
			local j = i % 6 + 1
			local high = if i == n - 1 then 1 - (1 - math.min(r * 1.4, 1)) ^ 3 else math.sin(r * math.pi) ^ 0.7
			local pos = at(xs[j] * d, m.mix(-m.half - 1, 2.6 + m.half * 0.7 + (if i == n - 1 then 2.4 else 0), high), zs[j])
			return m.yaw(m.front(pos, 0.8), (r - 0.5) * (if i % 2 == 0 then 0.8 else -0.8)), 8
		end
	end,
}

-- only a fin goes round you in the water... and then the whole mouth. laps
Water.fin = {
	peak = 0.72,
	view = V(-2, 5, 1.12),
	look = V(0, 4, 19.5),
	go = function(m, p)
		local at, d = m.at, m.d
		m.sound("rumble", 0.5, 1.2)
		m.s.beats("heartbeat", 2, math.max(0.32, m.T * 0.2), 0.8, 1.1, 0.1)
		m.cue(0.62, function()
			m.s.quiet("rumble")
			m.splash(0.5 * d, 15.5, m.L * 0.7)
			m.sound(p.cry or "roar", 0.55, p.pitch or 1.25)
			m.act("shock")
			m.s.shake(1, 0.4)
		end)
		local turns = TAU * (if m.calm then 0.75 else p.laps or 1.25)
		return function(k)
			if k < 0.54 then
				local a = 0.6 + k / 0.54 * turns
				local pos = at(math.cos(a) * 6.5 * d, 0.6 - m.half * 0.35, 13.5 + math.sin(a) * 3.4)
				return m.pose(pos, m.go(-math.sin(a) * d, 0, math.cos(a) * 0.5).Unit), 9
			elseif k < 0.6 then
				return nil
			end
			local q = 1 - (1 - m.seg(k, 0.6, 0.84)) ^ 2.6
			local pos = at(0.5 * d, m.mix(-m.L * 0.5, 5.6, q), 15.2)
			local rise = m.go(-0.25 * d, 0.55 * (1 - q) + 0.1, -0.9).Unit
			return m.pose(pos, rise, 0), 11
		end
	end,
}

-- tail up, a slap, and you are soaked. slaps
Water.slap = {
	peak = 0.58,
	view = V(-3, 5.6, 1.14),
	go = function(m, p)
		local at, d = m.at, m.d
		m.cue(0.02, function()
			m.splash(1.5 * d, 16.6, m.L * 0.4)
		end)
		m.cue(0.56, function()
			m.splash(-0.5 * d, 18.5, m.L * 0.9)
			m.sound("boom", 0.4, 1.4)
			m.s.shake(1.1, 0.35)
			m.act("shock")
			m.s.column(at(-2 * d, 0.6, 18.8), 7, 1.8, 0.1)
		end)
		m.cue(0.64, function()
			m.puff(m.face, 26, { color = FOAM, color2 = rgb(142, 192, 214), size = 0.55, speed = 9, life = 0.9, pull = 30, reach = 2.4 })
		end)
		return function(k)
			if k < 0.6 then
				-- nose down in the water, the tail stands up, sways, and comes down flat
				local up = m.smooth(m.seg(k, 0, 0.24))
				local down = m.seg(k, 0.46, 0.57) ^ 2
				local a = m.mix(math.rad(-86), math.rad(-8), down)
				local pos = at(m.mix(1.6, 0.6, down) * d, m.mix(-m.L * 0.6, m.L * 0.2, up) - down * m.L * 0.24, 17)
				local sway = math.sin(m.seg(k, 0.2, 0.46) * TAU) * 0.22
				local cf = m.pose(pos, m.go(-d * math.cos(a), math.sin(a), 0.02).Unit)
				return cf * CFrame.Angles(0, sway, 0), 5
			end
			local q = 1 - (1 - m.seg(k, 0.68, 1)) ^ 3
			if q <= 0 then
				return nil
			end
			return m.front(at(1.8 * d, m.mix(-m.half - 1, 4.8, q), 16.5), 0.7), 8 -- very pleased with itself
		end
	end,
}

-- a whole row of little ones jumps past, and the last one is yours. count
Water.school = {
	peak = 0.66,
	view = V(-1.5, 5, 1.08),
	go = function(m, p)
		local at, d = m.at, m.d
		local n = if m.low then 3 else p.count or 5
		local c = m.L * 0.085
		local small = {}
		for i = 1, n do
			small[i] = m.prop({ { 0, 0, 0, 1.4, 2.2, 4, "m" }, { 0, 0, 2.8, 0.7, 2.8, 1.4, "h" }, { 0, 0.3, -1.4, 1.7, 0.7, 0.7, "k" } }, { cell = c })
		end
		local function arc(k: number): CFrame
			return m.jump(k, at(8.5 * d, -1.5, 17), at(0.5 * d, 12.5, 17.5), at(-8 * d, -2.5, 17))
		end
		local gap = 0.09
		for i = 1, n do
			m.cue((i - 1) * gap + 0.03, function()
				m.sound("bubble", 0.45, 0.9 + i * 0.12)
				m.puff(at(7 * d, 0.8, 17), 5, { color = FOAM, size = 0.4, speed = 9 })
			end)
		end
		m.cue(n * gap + 0.05, function()
			m.splash(7 * d, 17, m.L * 0.5)
		end)
		return function(k)
			for i, rig in small do
				local q = (k - (i - 1) * gap) / 0.42
				if q > 0 and q < 1 then
					rig.show()
					rig.place(arc(q))
				elseif not rig.hidden then
					rig.hide()
				end
			end
			local q = m.seg(k, n * gap, 1)
			if q <= 0 then
				return nil
			end
			-- it takes its time at the top, right over the water in front of you
			local e = 0.52 * (1 - (1 - q) ^ 2)
			return m.flip(arc(e), -m.turns(p.flips or 1) * m.smooth(q)), 9
		end
	end,
}

return Water
