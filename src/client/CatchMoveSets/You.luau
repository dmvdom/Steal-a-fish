-- Moves that do something to you: carry, wrap, zap, soak, scare (client/CatchMoves explains styles and `m`).
local rgb = Color3.fromRGB
local V = Vector3.new
local FOAM = rgb(236, 246, 250)
local TAU = math.pi * 2

local You = {}

-- winds itself round you like a spring, squeezes, and lets go. turns
You.coil = {
	peak = 0.68,
	view = V(-2, 5.4, 1.02),
	look = V(0, 5, 22.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = if m.calm then 1.5 else p.turns or 2.5
		local r = 2.3 + m.L * 0.16
		m.cue(0, function()
			m.splash(3 * d, 18, m.L * 0.4)
			m.act("shock")
		end)
		for i = 1, 3 do
			m.cue(i * 0.17, function()
				m.sound("whoosh", 0.4, 0.8 + i * 0.2)
			end)
		end
		m.cue(0.66, function()
			m.sound("bubble", 0.9, 0.6)
			m.puff(m.face, 12, { color = FOAM, size = 0.45, speed = 9, life = 0.5 })
			m.act("hold")
		end)
		local function way(k: number): Vector3
			local a = k * n * TAU
			-- in from the water, then round and up
			local come = m.smooth(k / 0.2)
			return at((math.sin(a) * r + (1 - come) * 6) * d, m.top + m.mix(-1.5, 6.6, k), 23.6 - math.cos(a) * r - (1 - come) * 4)
		end
		return function(k)
			if k < 0.64 then
				return m.track(way, k / 0.64, 0.2), 10
			end
			local q = m.smooth(m.seg(k, 0.64, 0.86))
			local from = m.track(way, 1, 0.2)
			return from:Lerp(m.front(at(1.6 * d, 7.6, 20.4), 0.8), q), 6
		end
	end,
}

-- one touch and your hair stands up. zaps, color
You.zap = {
	peak = 0.52,
	view = V(-2.5, 5.2, 1.02),
	look = V(0, 4.8, 21.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = if m.calm then 1 else p.zaps or 2
		local tone = p.color or rgb(232, 206, 104)
		m.s.warm(if m.low then 8 else 16)
		m.cue(0, function()
			m.splash(3 * d, 17.6, m.L * 0.4)
		end)
		for i = 0, n - 1 do
			m.cue(0.42 + i * 0.36 / n, function()
				if not m.s.cf then
					return
				end
				m.s.bolt(m.s.cf.Position, m.face + V(0, 0.6 - i * 0.8, 0), { color = tone, width = 0.4, seconds = 0.2, forks = if m.low then 0 else 1 })
				m.sound("crack" .. (i % 3 + 1), 0.8, 1.6)
				m.sound("thunder", 0.25, 1.8)
				m.act("shock")
				m.puff(m.face, 14, { kind = "spark", color = tone, color2 = FOAM, size = 0.9, speed = 12, life = 0.45 })
				m.s.shake(0.8, 0.2)
			end)
		end
		-- your hair
		local hair = m.prop({ { -1, 0.6, 0, 0.5, 2, 0.5, p.hair or "k" }, { 0, 1, 0, 0.5, 2.8, 0.5, p.hair or "k" }, { 1, 0.6, 0, 0.5, 2, 0.5, p.hair or "k" }, { 0.5, 0.7, 0.6, 0.5, 2.2, 0.5, p.hair or "k" }, { -0.5, 0.7, 0.6, 0.5, 2.2, 0.5, p.hair or "k" } }, { cell = 0.42 })
		m.cue(0.46, function()
			hair.show()
			hair.place(CFrame.new(m.s.head() + V(0, 1, 0)))
		end)
		m.cue(0.92, function()
			hair.stop()
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.3)) ^ 3
			local lean = m.smooth(m.seg(k, 0.3, 0.42)) - m.smooth(m.seg(k, 0.8, 1))
			local buzz = if m.calm then 0 else math.sin(t * 70) * 0.1 * m.seg(k, 0.3, 0.42) * (1 - m.seg(k, 0.8, 0.95))
			if k > 0.46 and k < 0.92 then
				hair.place(CFrame.new(m.s.head() + V(buzz, 1, 0)))
			end
			local pos = at((4 + m.L * 0.12 - lean * 0.9) * d, m.mix(-1.5, 6, up) + buzz, 19.6)
			return m.pose(pos, m.go(-d, -0.1, 0.45).Unit), 7
		end
	end,
}

-- fades in, floats right through you, and you shiver. color
You.ghost = {
	peak = 0.6,
	view = V(-3, 5.2, 1.04),
	look = V(0, 5, 22),
	go = function(m, p)
		local at, d = m.at, m.d
		m.sound("riser", 0.35, 0.8)
		m.s.tint(p.color or rgb(120, 150, 190), 0.3, m.T * 0.3)
		m.cue(0.5, function()
			m.s.quiet("riser")
			m.act("shock")
			m.sound("whoosh", 0.8, 0.5)
			m.puff(m.face, 16, { kind = "smoke", color = p.color or rgb(190, 214, 236), size = 1.5, speed = 7, life = 0.7, pull = -4 })
		end)
		m.cue(0.72, function()
			m.s.tint(nil, 0, m.T * 0.2)
		end)
		m.cue(0.78, function()
			m.sound("open", 0.5, 0.6)
		end)
		return function(k, t)
			local bob = math.sin(t * 3) * 0.4
			if k < 0.76 then
				local e = m.seg(k, 0, 0.76)
				local pos = at(m.mix(9, -7, e) * d, 6 + bob, m.mix(19, 24.6, m.smooth(e * 2)) - m.smooth(m.seg(e, 0.65, 1)) * 5)
				m.fade(math.clamp(0.45 + 0.5 * math.abs(e * 2 - 1) ^ 3, 0, 0.95))
				return m.pose(pos, m.go(-d, 0.05 * math.sin(t * 2), -0.12).Unit), 4
			end
			-- boo: solid again, in front of you
			local q = m.smooth(m.seg(k, 0.76, 0.94))
			m.fade(0.9 * (1 - q))
			return m.front(at(m.mix(-4, 0.8, q) * d, 6.2 + bob, 18), 0.9), 5
		end
	end,
}

-- arms come over the edge of the stone, feel about, and pull the rest of it up. arms, color
You.arms = {
	peak = 0.74,
	view = V(-2, 5.4, 1.06),
	look = V(0, 4, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = math.min(p.arms or 4, if m.low then 2 else 5)
		local tone = p.color or m.paint.main
		local chains = {}
		for i = 1, n do
			local x = (i - (n + 1) / 2) * (6.4 / math.max(n - 1, 1))
			chains[i] = m.s.chain({
				count = if m.low then 7 else 8, width = 0.5 + m.L * 0.06, tip = 0.4, grow = 0,
				colors = { tone, m.shade(tone, -0.2) },
				curve = function(k: number, t: number): Vector3
					local wave = math.sin(t * 5 + i * 1.7 + k * 3) * 0.6 * k
					return at((x + wave) * 1, m.mix(-0.6, m.top + 0.5, math.min(k * 2.2, 1)) + math.sin(k * math.pi) * 1.5, m.mix(17.8, 22.6, k ^ 1.4))
				end,
			})
			m.cue(0.03 + i * 0.07, function()
				chains[i].reach(m.T * 0.2, 1, "back")
				m.sound("thud", 0.45, 1.3 + i * 0.12)
				m.sound("bubble", 0.4, 0.6 + i * 0.1)
			end)
		end
		m.cue(0.2, function()
			m.act("shock")
		end)
		m.cue(0.56, function()
			m.splash(0.6 * d, 17.6, m.L * 0.7)
			for _, chain in chains do
				chain.reach(m.T * 0.25, 0)
			end
		end)
		return function(k, t)
			if k < 0.55 then
				-- only the top of its head
				local pos = at(0.6 * d, m.mix(-m.half - 1, m.half * 0.1 + 0.3, m.smooth(m.seg(k, 0.25, 0.5))), 16.6)
				return m.front(pos, 0.95), 3
			end
			local q = 1 - (1 - m.seg(k, 0.55, 0.9)) ^ 3
			local pos = at(0.6 * d, m.mix(m.half * 0.1, m.stone + 1.6, q) + math.sin(q * math.pi) * 1.2, m.mix(16.6, 18.4, q))
			return m.yaw(m.front(pos, 0.95), math.sin(t * 7) * 0.25 * (1 - q)), 7
		end
	end,
}

-- comes up under your feet and carries you high on its back. high
You.lift = {
	peak = 0.6,
	view = V(-4, 6.4, 1.22),
	look = V(0, 6, 20.5),
	follow = 0.5,
	go = function(m, p)
		local at, d = m.at, m.d
		local high: number = (p.high or 5.5) * (if m.calm then 0.6 else 1)
		m.sound("rumble", 0.5, 1)
		m.cue(0.16, function()
			m.act("shock")
			m.splash(1 * d, 18.4, m.L * 0.7)
			m.s.quiet("rumble")
			m.sound("whoosh", 0.8, 0.7)
		end)
		m.cue(0.34, function()
			m.act("brace")
		end)
		m.cue(0.94, function()
			m.act("hold")
		end)
		return function(k, t)
			-- up out of the water, under you, a round over the ring, and back to your place
			local up = m.smooth(m.seg(k, 0.1, 0.36))
			local down = m.smooth(m.seg(k, 0.72, 1))
			local a = m.seg(k, 0.3, 0.8) * TAU
			local x = math.sin(a) * 2.6 * d
			local z = m.mix(18.4, 20.6, up) - (1 - math.cos(a)) * 1.4
			local y = m.mix(-m.half - 1, m.top - 0.4 - m.half + high, up) - down * high * 0.7
			local pos = at(x, y, z)
			-- you on top of it
			local back = m.s.C:PointToObjectSpace(pos)
			local on = m.smooth(m.seg(k, 0.14, 0.3)) * (1 - m.smooth(m.seg(k, 0.84, 1)))
			local feet = m.mix(0, back.Y + m.half * 0.8 - m.top, on)
			m.shift(back.X * on, math.max(feet, 0), (back.Z - m.s.R) * on, math.sin(a) * 0.3 * on)
			local lean = math.sin(t * 5) * 0.06
			local dir = m.go(-math.cos(a) * d, lean + (1 - up) * 0.8, -0.2 - math.sin(a) * 0.3)
			local cf = m.pose(pos, dir.Unit)
			return cf, 7
		end
	end,
}

-- tug of war: it pulls, you pull, and then the line gives. pulls
You.tug = {
	peak = 0.72,
	view = V(-4, 5.4, 1.08),
	look = V(0, 4.2, 20.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = p.pulls or 2
		local mouth = at(3 * d, 1.2, 16)
		m.hook(function()
			return mouth
		end)
		m.act("reel")
		for i = 0, n - 1 do
			m.cue(0.06 + i / n * 0.6, function()
				m.sound("tick", 0.7, 0.8 + i * 0.15)
				m.splash(3.4 * d, 16, m.L * 0.32)
			end)
		end
		m.cue(0.68, function()
			m.s.letGo()
			m.sound("whoosh", 0.9, 1.3)
			m.splash(2 * d, 16.5, m.L * 0.6)
			m.act("shock")
		end)
		return function(k, t)
			if k < 0.68 then
				local q = m.seg(k, 0, 0.68) * n
				local pull = math.sin(q * TAU) -- + : it wins, - : you win
				local x = 3.6 + pull * 2.2
				local pos = at(x * d, 0.7 + m.half * 0.3 + math.sin(t * 17) * 0.2, 15.6)
				m.shift(0.5 * pull * d, 0, -0.45 * pull - 0.45)
				local cf = m.pose(pos, m.go(d, 0.12, -0.3).Unit, math.sin(t * 20) * 0.12)
				mouth = pos + m.go(-d * m.L * 0.3, 0.2, 0.5)
				return cf, 13
			end
			-- it comes flying at you over the edge
			local q = m.seg(k, 0.68, 1)
			local x = m.mix(3.6, 0.8, q)
			local pos = at(x * d, 1 + math.sin(q * math.pi * 0.62) * 7.4, m.mix(15.6, 18.6, q))
			m.shift(0, 0, 0)
			return m.flip(m.front(pos, 0.5), m.turns(-1) * m.smooth(q)), 10
		end
	end,
}

-- round and round your head, and you get dizzy. laps
You.orbit = {
	peak = 0.8,
	view = V(-1.5, 6.2, 1.04),
	look = V(0, 5.8, 22),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = if m.calm then 1.25 else p.laps or 2.5
		local r = 3.6 + m.L * 0.24
		for i = 1, 3 do
			m.cue(i * 0.2, function()
				m.sound(p.beep or "chime", 0.45, 0.9 + i * 0.2)
			end)
		end
		m.cue(0.05, function()
			m.act("shock")
		end)
		m.cue(0.8, function()
			m.sound("bubble", 0.7, 0.7)
			m.act("hold")
		end)
		-- (behind you it goes over your head)
		local function way(k: number): Vector3
			local a = 1.9 + k ^ 1.35 * n * TAU
			return at(math.sin(a) * r * d, 7 + (1 - math.cos(a)) * -0.9 + 1.4 - (1 - m.smooth(k * 5)) * 7, 22.6 - math.cos(a) * r * 0.72)
		end
		return function(k)
			if k < 0.8 then
				local e = k / 0.8
				local a = 1.9 + e ^ 1.35 * n * TAU
				m.shift(0, 0, 0, math.sin(a) * 0.9 * d)
				return m.track(way, e, 0.25), 11
			end
			local q = m.smooth(m.seg(k, 0.8, 1))
			m.shift(0, 0, 0, math.sin(q * 9) * 0.3 * (1 - q))
			return m.track(way, 1, 0.25):Lerp(m.front(at(0, 7.4, 19.6), 0.9), q), 5
		end
	end,
}

-- its own weather: a little cloud over your head. rain = false: only lightning; color
You.cloud = {
	peak = 0.7,
	view = V(-2, 6.2, 1.06),
	look = V(0, 5.8, 21.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local tone = p.color or rgb(176, 186, 200)
		local dark = m.shade(tone, -0.2)
		local cloud = m.prop({ { 0, 0, 0, 7, 1.6, 3, dark }, { -1.6, 1.2, 0, 3, 1.6, 2.6, tone }, { 1.2, 1.5, 0, 3.6, 2.2, 2.8, tone }, { 3, 0.6, 0.2, 1.6, 1.2, 2, tone }, { -3.4, 0.4, 0, 1.4, 1, 2, tone } }, { cell = 0.62, foot = false })
		local drops = p.drops or rgb(150, 200, 232)
		m.cue(0, function()
			cloud.show()
			m.sound("whoosh", 0.4, 0.6)
		end)
		for i = 1, 5 do
			m.cue(0.12 + i * 0.1, function()
				if p.rain ~= false then
					m.puff(at(0, 8.4, 23.4), 12, { color = drops, color2 = FOAM, size = 0.4, speed = 3, life = 0.7, pull = 60, reach = 3.4 })
					m.sound("bubble", 0.35, 1.2 + (i % 3) * 0.2)
				end
				if i == 1 then
					m.act("shock")
				end
			end)
		end
		if p.rain == false or p.bolt then
			m.s.warm(10)
			m.cue(0.64, function()
				m.s.bolt(at(0, 9, 23.4), m.face, { color = p.bolt or rgb(232, 206, 104), width = 0.45, seconds = 0.22, forks = 1 })
				m.sound("thunder", 0.5, 1.4)
				m.act("shock")
			end)
		end
		m.cue(0.68, function()
			cloud.burst(0.4, 7)
			m.act("hold")
		end)
		return function(k, t)
			local e = m.smooth(m.seg(k, 0, 0.18))
			cloud.place(CFrame.new(at((1 - e) * 9 * d, 9.8 + math.sin(t * 5) * 0.2, 23.4)))
			-- the fish waits at your side, and then comes in under the cloud
			local up = m.smooth(m.seg(k, 0.05, 0.4))
			local come = m.smooth(m.seg(k, 0.55, 0.78))
			local pos = at(m.mix(4.6 + m.L * 0.1, 0.4, come) * d, m.mix(-m.half - 1, 5.4, up) + come * 1.9 + math.sin(t * 4) * 0.25, 18.6)
			return m.yaw(m.front(pos, 0.7), math.sin(t * 3) * 0.2), 6
		end
	end,
}

-- a deep breath... and it blows you half off the stone. cry = sound, pitch, tiny = only a squeak comes out
You.roar = {
	peak = 0.56,
	view = V(-4, 5.4, 1.08),
	look = V(0, 5, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local wind = {}
		if not p.tiny then
			for i = 1, 3 do
				wind[i] = m.s.rig((function()
					local items = {}
					local n = if m.low then 6 else 9
					for j = 1, n do
						local a = j / n * TAU
						table.insert(items, { rel = CFrame.new(math.cos(a) * 1.6, math.sin(a) * 1.6, 0) * CFrame.Angles(0, 0, a), size = V(0.24, 0.9, 0.24), color = FOAM })
					end
					return items
				end)(), { hidden = true, alpha = 0.35 })
			end
		end
		m.cue(0, function()
			m.splash(3.6 * d, 17.5, m.L * 0.45)
		end)
		m.cue(0.24, function()
			m.sound("whoosh", 0.6, 0.5)
		end)
		m.cue(0.52, function()
			if p.tiny then
				m.sound("bubble", 1, 2)
				m.sound("tick", 0.8, 1.8)
				return
			end
			m.sound(p.cry or "roar", 0.8, p.pitch or 1.1)
			m.act("brace")
			m.s.shake(1.3, 0.5)
			m.puff(m.face, 24, { color = FOAM, size = 0.4, speed = 22, life = 0.6, pull = 4, reach = 2.5 })
			for _, rig in wind do
				rig.show()
			end
		end)
		m.cue(0.9, function()
			for _, rig in wind do
				rig.stop()
			end
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.24)) ^ 3
			local inhale = m.smooth(m.seg(k, 0.24, 0.5))
			local out = m.smooth(m.seg(k, 0.5, 0.56))
			m.size(1 + 0.22 * inhale * (1 - out))
			local pos = at((3.4 + m.L * 0.1 + inhale * 0.8 - out * 1.8) * d, m.mix(-1.5, 5.6, up) + inhale * 0.5, 18.8)
			local dir = m.go(-d, 0.45 * inhale * (1 - out) - 0.05, 0.42)
			local blow = m.seg(k, 0.52, 0.86)
			local mouth = pos + m.go(-d * m.L * 0.3, 0, 0.6)
			for i, rig in wind do
				local q = math.clamp(blow * 1.8 - i * 0.22, 0, 1)
				rig.scale(0.2 + q * 1.5)
				rig.place(CFrame.lookAt(mouth:Lerp(m.face, q * 1.1), m.face + m.go(-d * 4, 0, 4)))
			end
			if not p.tiny then
				m.shift(-math.sin(blow * math.pi) * 2.4 * d, 0, math.sin(blow * math.pi) * 0.8, 0)
			end
			local shake = if m.calm or out < 1 or p.tiny then 0 else math.sin(t * 50) * 0.07 * (1 - blow)
			local shy = if p.tiny then m.smooth(m.seg(k, 0.7, 0.95)) * 1.1 else 0
			return m.yaw(m.pose(pos + V(0, shake, 0), dir.Unit), shy * d), 7
		end
	end,
}

-- throws something up... it lands on your head. art = pixel picture, key, cell
You.hat = {
	peak = 0.4,
	view = V(-2, 6.2, 1.08),
	look = V(0, 5.6, 21.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local things = {}
		for i = 1, p.count or 2 do
			things[i] = m.prop(p.art or { "bbb", "bab", "bbb" }, { key = p.key or { a = m.paint.pale, b = m.paint.hot }, cell = p.cell or 0.42, depth = p.depth or 2 })
		end
		m.cue(0, function()
			m.splash(2.6 * d, 17.8, m.L * 0.4)
		end)
		m.cue(0.14, function()
			m.sound("click", 0.8, 0.7)
		end)
		m.cue(0.36, function()
			m.sound(p.ding or "chime", 0.9, 1.6)
			m.sound("whoosh", 0.4, 1.7)
			for _, thing in things do
				thing.show()
			end
		end)
		m.cue(0.8, function()
			m.sound("thud", 0.6, 1.8)
			m.act("shock")
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.16)) ^ 3
			local hum = if m.calm then 0 else math.sin(t * 60) * 0.12 * m.seg(k, 0.12, 0.34) * (if k < 0.36 then 1 else 0)
			local kick = math.sin(m.seg(k, 0.36, 0.5) * math.pi) * -0.8
			local pos = at(2.6 * d + hum, m.mix(-1.5, 4.9, up) + kick, 19)
			local q = m.seg(k, 0.36, 0.8)
			for i, thing in things do
				local goal = if i == 1 then m.s.head() + V(0, 1.1, 0) else pos + V(0, m.half + 0.5, 0)
				local from = pos + V(0, m.half, 0)
				thing.place(CFrame.new(from:Lerp(goal, q) + V(0, math.sin(q * math.pi) * (4.2 + i * 0.7), 0)) * CFrame.Angles(0, 0, (1 - q) * (if m.calm then 1 else 9) * (if i == 1 then 1 else -1)))
			end
			return m.front(pos, 0.7), 5
		end
	end,
}

-- you spin and throw it: it skims over the sea, round the horizon, and comes back. turns = spin of the fish
You.disc = {
	peak = 0.36,
	view = V(-3, 6, 1.12),
	look = V(0, 5, 20.5),
	follow = 0.2,
	go = function(m, p)
		local at, d = m.at, m.d
		m.cue(0.02, function()
			m.sound("whoosh", 0.5, 0.8)
			m.act("hold")
		end)
		m.cue(0.3, function()
			m.sound("whoosh", 1, 1.3)
			m.act("brace")
		end)
		for i = 1, 3 do
			m.cue(0.33 + i * 0.07, function()
				m.splash((-4 - i * 3) * d, 17 - i * 6, 2.4)
			end)
		end
		m.cue(0.9, function()
			m.sound("thud", 0.6, 1.6)
			m.act("hold")
			m.puff(at(0, 6.6, 21), 10, { color = FOAM, size = 0.4, speed = 9 })
		end)
		local function flat(pos: Vector3, a: number): CFrame
			-- lying like a plate, spinning
			local cf = if m.kind == "top" then CFrame.new(pos) else CFrame.new(pos) * CFrame.Angles(0, 0, if m.kind == "front" then 0 else math.pi / 2)
			return CFrame.new(pos) * CFrame.Angles(0.12, a, 0) * cf.Rotation
		end
		local path = { at(-2 * d, 4.6, 19), at(-12 * d, 2, 0), at(-26 * d, 3, -70), at(6 * d, 9, -100), at(30 * d, 9, -58), at(14 * d, 8, 0), at(0, 7, 20.6) }
		return function(k)
			if k < 0.3 then
				-- you turn with it in your hands
				local a = m.smooth(k / 0.3) * m.turns(p.spins or 1)
				m.shift(0, 0, 0, a * d)
				return m.front(m.you + V(0, 4.6, 0) + m.go(math.sin(a) * 3 * d, 0, -math.cos(a) * 3), 0.6), 5
			elseif k < 0.9 then
				local e = m.seg(k, 0.3, 0.9)
				m.shift(0, 0, 0)
				local pos = m.along(path, e)
				return flat(pos, e * m.turns(p.turns or 6)), 8
			end
			return m.front(at(0, 7, 20.4), 1), 5
		end
	end,
}

-- jab, jab, and one big punch: a ring of air, and the sea jumps back. jabs
You.punch = {
	peak = 0.62,
	view = V(-4, 5.2, 1.06),
	look = V(0, 5, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local ringItems = {}
		local n = if m.low then 8 else 14
		for j = 1, n do
			local a = j / n * TAU
			table.insert(ringItems, { rel = CFrame.new(math.cos(a) * 2, math.sin(a) * 2, 0) * CFrame.Angles(0, 0, a), size = V(0.4, 0.8, 0.5), color = if j % 2 == 0 then FOAM else p.color or m.paint.hot })
		end
		local ring = m.s.rig(ringItems, { hidden = true })
		m.cue(0, function()
			m.splash(4 * d, 18, m.L * 0.4)
		end)
		for i = 1, 2 do
			m.cue(0.18 + i * 0.12, function()
				m.sound("thud", 0.7, 1.5 + i * 0.2)
				m.puff(m.face + m.go(d * 1.4, 0, -1.4), 7, { kind = "spark", color = FOAM, size = 1, speed = 8, life = 0.35 })
				m.act(if i == 1 then "brace" else "shock", 0.08)
			end)
		end
		m.cue(0.6, function()
			ring.show()
			m.sound("boom", 0.8, 1.2)
			m.sound("impact", 0.6, 1.1)
			m.s.flash(FOAM, 0.3, 0.2)
			m.s.shake(1.6, 0.4)
			m.s.wave({ from = 3, to = 26, seconds = 0.7, at = at(-2 * d, 0.7, 12) })
			m.act("shock")
		end)
		m.cue(0.8, function()
			ring.stop()
			m.sound("chime", 1, 1.8)
			m.act("hold")
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.18)) ^ 3
			local jab = math.sin(m.seg(k, 0.26, 0.38) * math.pi) + math.sin(m.seg(k, 0.38, 0.5) * math.pi)
			local back = m.smooth(m.seg(k, 0.48, 0.58))
			local hit = m.smooth(m.seg(k, 0.58, 0.61))
			local after = m.smooth(m.seg(k, 0.74, 0.94))
			local bob = math.abs(math.sin(t * 9)) * 0.6 * (1 - hit)
			local x = 4.6 + m.L * 0.12 - jab * 1.1 + back * 1.5 - hit * 3.2 - after * 1.6
			local pos = at(x * d, m.mix(-1.5, m.stone + 1, up) + bob + after * 2, 19.6 - after * 0.6)
			ring.scale(0.4 + m.seg(k, 0.6, 0.8) * 2.2)
			ring.place(CFrame.new(at((2.2 - m.seg(k, 0.6, 0.8) * 9) * d, 5, 21)) * CFrame.Angles(0, math.pi / 2, 0))
			m.shift(-math.sin(m.seg(k, 0.6, 0.86) * math.pi) * 1.6 * d, 0, 0)
			return m.pose(pos, m.go(-d, jab * 0.1, 0.4 - after * 1.4).Unit, jab * 0.25), 10
		end
	end,
}

-- it thinks very hard, and everything floats, you too. color
You.float = {
	peak = 0.5,
	view = V(-3, 6, 1.1),
	look = V(0, 5.6, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local stones = {}
		local tones = { p.color or rgb(172, 162, 150), p.color2 or rgb(134, 126, 120), FOAM }
		for i = 1, if m.low then 4 else 8 do
			stones[i] = m.prop({ { 0, 0, 0, 1.4, 1, 1.2, tones[i % 3 + 1] }, { 0.3, 0.6, 0, 0.8, 0.5, 0.8, tones[(i + 1) % 3 + 1] } }, { cell = 0.6 + (i % 3) * 0.25 })
		end
		m.cue(0.08, function()
			for _, stone in stones do
				stone.show()
			end
			m.sound("riser", 0.4, 0.9)
		end)
		m.cue(0.2, function()
			m.act("shock")
		end)
		m.cue(0.74, function()
			m.s.quiet("riser")
			m.sound("bubble", 0.7, 0.5)
		end)
		m.cue(0.86, function()
			m.sound("thud", 0.9, 1)
			m.s.shake(0.8, 0.25)
			for _, stone in stones do
				stone.burst(0.3, 3)
			end
			m.act("hold")
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.3)) ^ 3
			local rise = m.smooth(m.seg(k, 0.1, 0.5)) - m.seg(k, 0.76, 0.86) ^ 2
			for i, stone in stones do
				local a = i / #stones * TAU + t * 0.7
				stone.place(CFrame.new(at(math.sin(a) * 6 * d, m.top + rise * (2 + (i % 3) * 1.6) + 0.4, 21.6 + math.cos(a) * 2)) * CFrame.Angles(t + i, t * 0.7, i))
			end
			m.shift(math.sin(t * 2) * 0.4 * rise, rise * 2.6, 0, math.sin(t * 1.6) * 0.5 * rise)
			m.size(1 + 0.05 * math.sin(t * 14) * rise)
			return m.front(at(3.4 * d, m.mix(-1.5, 5.6, up) + rise * 0.8, 18.6), 0.85), 3
		end
	end,
}

-- a lamp in the dark: only its light, then the whole face. color
You.lamp = {
	peak = 0.62,
	view = V(-1.5, 5, 1.0),
	look = V(0, 5.4, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local tone = p.color or m.paint.hot
		local glow = m.prop({ { 0, 0, 0, 2, 1.2, 1.2, "a" }, { 0, 0, 0, 1.2, 2, 1.2, "a" }, { 0, 0, 0, 1.2, 1.2, 2, "a" } }, { key = { a = m.s.colors.hot:Lerp(tone, 0.4) }, neon = "a", cell = 0.4 + m.L * 0.02 })
		m.s.tint(rgb(24, 26, 52), 0.55, m.T * 0.12)
		m.s.lights(0.3, 0.5, 0.4, m.T * 0.12)
		m.cue(0.04, function()
			glow.show()
			m.sound("chime", 0.5, 0.7)
		end)
		m.cue(0.3, function()
			m.sound("chime", 0.5, 0.9)
		end)
		m.cue(0.58, function()
			glow.burst(0.35, 7)
			m.s.tint(nil, 0, 0.12)
			m.s.lights(1.2, 1.4, 1, 0.1)
			m.sound(p.cry or "roar", 0.45, p.pitch or 1.5)
			m.act("shock")
			m.s.shake(0.8, 0.3)
		end)
		return function(k, t)
			local e = m.smooth(m.seg(k, 0, 0.55))
			local spot = at((m.mix(7, 0.6, e) + math.sin(t * 3) * 0.8) * d, m.mix(1.4, 6, e) + math.sin(t * 5) * 0.4, m.mix(13, 18, e))
			glow.place(CFrame.new(spot) * CFrame.Angles(0, t * 2, 0))
			if k < 0.54 then
				-- a shadow behind the light
				m.fade(0.85)
				return m.front(spot + m.go(0, -m.half * 0.6, 1.4), 0.9), 3
			end
			local q = 1 - (1 - m.seg(k, 0.54, 0.72)) ^ 3
			m.fade(0.85 * (1 - q))
			return m.front(at(0.6 * d, 5.6, m.mix(18.6, 16.4, q)), 0.95) * CFrame.Angles(0, 0, math.sin(t * 24) * 0.05 * (1 - q)), 7
		end
	end,
}

-- freezes, hangs still in a block of ice (or stone, or amber: color), crack, and out. color
You.freeze = {
	room = 1.45,
	peak = 0.66,
	view = V(-2, 5.4, 1.04),
	go = function(m, p)
		local at, d = m.at, m.d
		local tone = p.color or rgb(168, 214, 238)
		local size = m.L * (if m.kind == "side" then 0.72 else 0.62)
		local tall = math.max(m.half * 2, 2)
		local bars = {}
		-- the edges of a big cube, so the fish is seen inside
		for i = 0, 3 do
			local x, z = if i % 2 == 0 then -1 else 1, if i < 2 then -1 else 1
			table.insert(bars, { rel = CFrame.new(x * size * 0.5, 0, z * size * 0.32), size = V(0.5, tall * 1.1, 0.5), color = tone })
			table.insert(bars, { rel = CFrame.new(0, x * tall * 0.55, z * size * 0.32), size = V(size, 0.5, 0.5), color = m.shade(tone, 0.25) })
			table.insert(bars, { rel = CFrame.new(x * size * 0.5, z * tall * 0.55, 0), size = V(0.5, 0.5, size * 0.64), color = m.shade(tone, 0.25) })
		end
		local ice = m.s.rig(bars, { hidden = true, alpha = 0.15 })
		m.cue(0, function()
			m.splash(4 * d, 17.6, m.L * 0.45)
		end)
		m.cue(0.28, function()
			ice.show()
			m.sound("crack2", 0.8, 1.7)
			m.sound("chime", 0.5, 1.8)
			m.puff(m.s.cf.Position, 14, { color = tone, color2 = FOAM, size = 0.5, speed = 9, pull = 4 })
		end)
		m.cue(0.42, function()
			m.sound("thud", 0.8, 1.1)
			m.s.shake(0.5, 0.2)
		end)
		m.cue(0.52, function()
			m.sound("crack1", 0.6, 1.3)
		end)
		m.cue(0.64, function()
			ice.burst(0.5, 10)
			m.sound("crack3", 0.9, 1.3)
			m.act("shock")
		end)
		return function(k, t)
			if k < 0.28 then
				return m.jump(k / 0.28 * 0.5, at(5 * d, -1.5, 17.4), at(1.4 * d, 14, 17.8), at(-2 * d, -1.5, 18)), 9
			end
			local drop = m.seg(k, 0.3, 0.42) ^ 2
			local a = m.jump(0.5, at(5 * d, -1.5, 17.4), at(1.4 * d, 14, 17.8), at(-2 * d, -1.5, 18)).Position
			local b = at(1.4 * d, m.top + tall * 0.6 + 0.4, 20.2)
			local rock = math.sin(t * 34) * 0.07 * m.seg(k, 0.5, 0.64) * (if m.calm then 0.3 else 1)
			local out = m.seg(k, 0.64, 1)
			local cf = m.side(a:Lerp(b, drop) + V(0, math.sin(out * math.pi * 0.7) * 3, 0)) * CFrame.Angles(0, 0, if out > 0 then 0 else rock)
			if out <= 0 then
				ice.place(CFrame.new(cf.Position) * CFrame.Angles(0, 0, rock))
				return cf, 0
			end
			return m.roll(cf, math.sin(t * 40) * 0.3 * (1 - out)), 12
		end
	end,
}

-- slashes the splash in slices with its bill or saw. cuts
You.slash = {
	room = 1.45,
	peak = 0.7,
	view = V(-3, 5.4, 1.1),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = p.cuts or 3
		local post = m.prop({ { 0, 0, 0, 2.2, 1.1, 2.2, p.color or rgb(142, 200, 226) }, { 0, 1.2, 0, 2, 1.1, 2, FOAM }, { 0, 2.4, 0, 2.2, 1.1, 2.2, p.color or rgb(142, 200, 226) }, { 0, 3.6, 0, 1.6, 1.1, 1.6, FOAM } }, { cell = 1.5, foot = true })
		m.cue(0, function()
			post.show()
			m.sound("splash", 0.6, 1.2)
		end)
		for i = 1, n do
			m.cue((i - 0.5) / n * 0.74, function()
				m.sound("whoosh", 0.8, 1.3 + i * 0.12)
				m.sound("chime", 0.35, 1.9)
				m.puff(at(0, 1.4 + i * 1.3, 18), 9, { color = FOAM, size = 0.45, speed = 14, life = 0.4 })
				if i == n then
					post.burst(0.5, 8)
					m.act("shock")
				end
			end)
		end
		return function(k, t)
			post.place(CFrame.new(at(0, -5 + math.min(k * 7, 1) * 5.5, 18)))
			if k < 0.74 then
				local q = k / 0.74 * n
				local i = math.floor(q)
				local e = m.smooth(q % 1)
				local way = if i % 2 == 0 then 1 else -1
				local x = m.mix(8.5, -8.5, e) * way
				local y = m.mix(6.8, 2.2, e) + i * 0.4
				if i % 2 == 1 then
					y = m.mix(2.4, 7, e)
				end
				return m.pose(at(x * d, y, 17.6), m.go(-way * d, if i % 2 == 0 then -0.28 else 0.28, 0.02).Unit, t * 0.2), 12
			end
			-- and a bow
			local q = m.smooth(m.seg(k, 0.74, 0.9))
			return m.side(at(m.mix(6, 1, q) * d, 5.6, 17.8), 1, -math.sin(q * math.pi) * 0.5), 5
		end
	end,
}

-- a carpet of light takes you up a little: the beam of a flying saucer. color
You.beam = {
	peak = 0.6,
	view = V(-2, 6.6, 1.16),
	look = V(0, 6.4, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local ray = m.s.ray(at(0, 13, 23), at(0, m.top, 23.6), { color = p.color or m.paint.hot, width = 1.5, width2 = 5, alpha = 0.95 })
		m.sound("starship", 0.4, 1.2)
		m.cue(0.24, function()
			ray.fade(0.45, m.T * 0.08)
			m.sound("open", 0.7, 0.7)
			m.act("shock")
		end)
		for i = 1, 3 do
			m.cue(0.24 + i * 0.1, function()
				m.sound("tick", 0.6, 0.8 + i * 0.25)
				m.puff(at(0, m.top + 1, 23), 8, { kind = "spark", color = p.color or m.paint.hot, size = 0.8, speed = 5, pull = -20, reach = 2 })
			end)
		end
		m.cue(0.72, function()
			ray.fade(1, m.T * 0.06)
			m.sound("bubble", 0.8, 0.6)
		end)
		m.cue(0.86, function()
			m.act("hold")
			m.sound("thud", 0.5, 1.4)
		end)
		return function(k, t)
			local come = 1 - (1 - m.seg(k, 0, 0.24)) ^ 3
			local over = at(m.mix(12, 0, come) * d + math.sin(t * 4) * 0.3, m.mix(15, 11.4, come) - m.smooth(m.seg(k, 0.8, 1)) * 3.4, m.mix(16, 22, come) - m.smooth(m.seg(k, 0.76, 0.96)) * 3)
			ray.set(over - V(0, m.half * 0.5, 0), at(0, m.top, 23.6))
			local up = m.smooth(m.seg(k, 0.26, 0.62)) * (1 - m.seg(k, 0.72, 0.86) ^ 2)
			m.shift(0, up * 2.2, 0, if m.calm then 0 else up * 3)
			local cf = m.yaw(m.front(over, 0.7), math.sin(t * 2.4) * 0.35)
			return cf * CFrame.Angles(0, 0, math.sin(t * 5) * 0.1), 4
		end
	end,
}

-- sits down like a dog in front of you, wags, and jumps up at you. wags
You.puppy = {
	peak = 0.56,
	view = V(-3, 4.8, 0.98),
	look = V(0, 4, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		m.cue(0, function()
			m.splash(6 * d, 17.8, m.L * 0.4)
		end)
		for i = 1, 3 do
			m.cue(0.08 + i * 0.08, function()
				m.sound("tick", 0.5, 1.2 + (i % 2) * 0.3)
			end)
		end
		m.cue(0.4, function()
			m.sound("bubble", 0.8, 1.6)
		end)
		m.cue(0.72, function()
			m.sound("bubble", 0.8, 1.9)
			m.act("brace")
		end)
		return function(k, t)
			local run = math.min(k / 0.34, 1)
			local x = m.mix(7, 2.2, 1 - (1 - run) ^ 2)
			local hop = math.abs(math.sin(run * math.pi * 3)) * 0.8
			local wag = math.sin(t * (if m.calm then 10 else 22)) * 0.2 * m.seg(k, 0.36, 0.42) * (1 - m.seg(k, 0.7, 0.76))
			local up = m.seg(k, 0.7, 1)
			local sit = m.smooth(m.seg(k, 0.34, 0.42)) * (1 - m.smooth(up * 3))
			local pos = at((x - up * 1.4) * d, m.stone + hop + math.sin(up * math.pi * 0.8) * 3.2, 20.4)
			local dir = m.go(-d, 0.45 * sit + 0.3 * up, 0.5)
			return m.yaw(m.pose(pos, dir.Unit), wag), if sit > 0.5 then 9 else 7
		end
	end,
}

-- a slow turn, a look over the shoulder, and a kiss. sing = false: no song
You.kiss = {
	peak = 0.7,
	view = V(-2, 5.2, 1.0),
	look = V(0, 5, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local rock = m.prop({ { 0, 0, 0, 5, 1.6, 3.6, rgb(126, 122, 132) }, { 0.8, 1.2, 0.2, 3, 1, 2.6, rgb(160, 156, 164) }, { -2.4, -0.4, -0.6, 2, 1.2, 2, rgb(106, 102, 114) } }, { cell = m.L * 0.13 })
		m.cue(0, function()
			rock.show()
			m.splash(0.8 * d, 17.6, m.L * 0.35)
		end)
		if p.sing ~= false then
			for i, pitch in { 1, 1.26, 1.12, 1.5 } do
				m.cue(i * 0.12, function()
					m.sound("chime", 0.5, pitch)
				end)
			end
		end
		m.cue(0.68, function()
			m.sound("bubble", 0.9, 2)
			m.act("shock")
			m.puff(m.s.cf.Position + m.go(0, 0, -m.L * 0.3), 8, { color = rgb(244, 120, 150), size = 0.6, speed = 6, pull = -5 })
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.2)) ^ 3
			local y = m.mix(-m.half * 2 - 2, 0, up)
			local sit = at(0.8 * d, 1.4 + m.L * 0.22 + m.half * 0.7 + y, 17.8)
			rock.place(CFrame.new(at(0.8 * d, 0.9 + y, 18)))
			-- from its back to its best side
			local turn = m.smooth(m.seg(k, 0.4, 0.66))
			local cf = m.front(sit, 0.6 + 0.35 * turn)
			local sway = math.sin(t * 2.6) * 0.14 * (1 - turn)
			local kiss = math.sin(m.seg(k, 0.66, 0.82) * math.pi)
			cf = m.yaw(cf + m.go(0, 0, -kiss * 1.2), (1 - turn) * 2.6 * d)
			return cf * CFrame.Angles(0, 0, sway + turn * 0.12), 4
		end
	end,
}

-- blows a ring of fire, dust or bubbles you must duck under. color, kind
You.breath = {
	peak = 0.5,
	view = V(-4, 5.6, 1.1),
	look = V(0, 5, 20.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local tone, tone2 = p.color or rgb(255, 150, 60), p.color2 or rgb(214, 74, 52)
		m.cue(0, function()
			m.splash(5 * d, 17.4, m.L * 0.5)
			m.sound("whoosh", 0.5, 0.5)
		end)
		for i = 0, 7 do
			m.cue(0.42 + i * 0.05, function()
				local cf = m.s.cf
				if cf then
					local nose = m.s.parts().nose
						m.puff(nose:Lerp(m.face + V(0, 2.4, 0), 0.12 + i * 0.1), if m.low then 8 else 13, { kind = p.puff or "pixel", color = tone, color2 = tone2, size = 0.6 + i * 0.12, speed = 6 + i, life = 0.55, pull = -8, reach = 0.6 + i * 0.25 })
				end
				if i % 3 == 0 then
					m.sound("whoosh", 0.7, 0.6 + i * 0.05)
				end
				if i == 1 then
					m.act("brace")
					m.sound(p.cry or "roar", 0.5, p.pitch or 1.2)
				end
			end)
		end
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.26)) ^ 3
			local rear = m.smooth(m.seg(k, 0.24, 0.4)) - m.smooth(m.seg(k, 0.4, 0.46))
			local duck = m.smooth(m.seg(k, 0.4, 0.5)) * (1 - m.smooth(m.seg(k, 0.8, 0.95)))
			m.shift(-1.3 * duck * d, 0, 0.8 * duck)
			local pos = at((4.4 + m.L * 0.12 + rear * 1.2) * d, m.mix(-1.5, 6.4, up) + rear + math.sin(t * 5) * 0.2, 18.4)
			local proud = m.smooth(m.seg(k, 0.84, 1))
			return m.pose(pos, m.go(-d, rear * 0.5 - duck * 0.16, 0.4 - proud * 1.2).Unit), 7
		end
	end,
}

-- opens a door in a prop of its own and looks out. art = blocks (front to the camera), key, cell, knocks
You.door = {
	peak = 0.62,
	view = V(-1.5, 5, 1.0),
	look = V(0, 4.4, 20.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local a, b = p.color or rgb(214, 232, 242), p.color2 or rgb(160, 196, 216)
		local w = m.L * 0.62
		local tall = math.max(m.half * 2.3, 3)
		local frame = m.s.rig({
			{ rel = CFrame.new(-w / 2 - 0.35, tall / 2, 0), size = V(0.8, tall, 1.2), color = a },
			{ rel = CFrame.new(w / 2 + 0.35, tall / 2, 0), size = V(0.8, tall, 1.2), color = a },
			{ rel = CFrame.new(0, tall + 0.35, 0), size = V(w + 2.2, 0.8, 1.4), color = b },
			{ rel = CFrame.new(0, tall + 1, 0), size = V(w * 0.6, 0.6, 1.2), color = a },
		}, { hidden = true })
		local function leaf(side: number): any
			return m.s.rig({
				{ rel = CFrame.new(-side * w / 4, tall / 2, 0), size = V(w / 2, tall, 0.4), color = b },
				{ rel = CFrame.new(-side * w * 0.4, tall / 2, -0.35), size = V(0.4, 0.5, 0.4), color = rgb(222, 178, 80) },
			}, { hidden = true })
		end
		local left, right = leaf(1), leaf(-1)
		local n: number = p.knocks or 2
		m.cue(0.01, function()
			frame.show()
			left.show()
			right.show()
			m.sound("thud", 0.7, 0.9)
		end)
		for i = 1, n do
			m.cue(0.14 + i * 0.26 / n, function()
				m.sound("thud", 0.6, 1.9)
			end)
		end
		m.cue(0.48, function()
			m.sound("open", 0.9, 0.8)
			m.puff(at(0.6 * d, 3.6, 19), 14, { color = p.light or rgb(255, 214, 140), size = 0.5, speed = 8, pull = -4 })
		end)
		m.cue(0.9, function()
			frame.burst(0.35, 7)
			left.stop()
			right.stop()
		end)
		return function(k, t)
			local up = m.ease("back", m.seg(k, 0, 0.18))
			local knock = math.sin(t * 40) * 0.05 * (if k > 0.16 and k < 0.44 then 1 else 0)
			local base = CFrame.new(at(0.6 * d + knock, m.top - (1 - up) * (tall + 3), 20.4))
			frame.place(base)
			local open = m.smooth(m.seg(k, 0.46, 0.6)) * 1.9
			left.place(base * CFrame.new(w / 2, 0, -0.5) * CFrame.Angles(0, open, 0))
			right.place(base * CFrame.new(-w / 2, 0, -0.5) * CFrame.Angles(0, -open, 0))
			if k < 0.46 then
				return nil
			end
			local q = 1 - (1 - m.seg(k, 0.48, 0.8)) ^ 3
			local pos = at(0.6 * d, m.top + tall * 0.5 + q * 0.2, m.mix(20.6, 18, q))
			return m.yaw(m.front(pos, 0.95), math.sin(m.seg(k, 0.7, 1) * TAU) * 0.35), 5
		end
	end,
}

-- click, click, click: longer and longer, right up to your nose, and snap back
You.zoom = {
	peak = 0.66,
	view = V(-3.5, 5.4, 1.08),
	look = V(0, 5, 20.5),
	go = function(m, p)
		local at, d = m.at, m.d
		m.cue(0, function()
			m.splash(5 * d, 17.6, m.L * 0.4)
		end)
		for i = 1, 3 do
			m.cue(0.14 + i * 0.12, function()
				m.sound("click", 0.9, 0.8 + i * 0.25)
			end)
		end
		m.cue(0.5, function()
			m.act("shock")
		end)
		m.cue(0.66, function()
			m.sound("bubble", 1, 1.4)
			m.sound("thud", 0.6, 1.6)
			m.s.shake(0.5, 0.2)
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.18)) ^ 3
			local step = 0
			for i = 1, 3 do
				step += m.smooth(m.seg(k, 0.12 + i * 0.12, 0.17 + i * 0.12)) / 3
			end
			local back = m.seg(k, 0.63, 0.68)
			local ring = (1 - m.seg(k, 0.68, 1)) * m.seg(k, 0.66, 0.68) * math.sin(t * 26) * 0.12
			local long = step * (1 - back)
			m.size(0.8 + 0.6 * long + 0.2 * back + (if m.calm then 0 else ring))
			local pos = at((5.6 + m.L * 0.1 - long * 1.6 + back * 0.4) * d, m.mix(-1.5, 5.6, up), 18.8)
			return m.pose(pos, m.go(-d, 0, 0.4 - back * 0.9).Unit), 4
		end
	end,
}

-- walks in front of the sun until it fits. Night. Then it slips
You.eclipse = {
	peak = 0.6,
	view = V(0, 5, 1.02),
	look = V(0, 6.4, 20),
	follow = 0.1,
	go = function(m, p)
		local at, d = m.at, m.d
		local r = m.L * 0.62
		local items = {}
		local n = if m.low then 10 else 16
		for j = 1, n do
			local a = j / n * TAU
			local long = if j % 2 == 0 then 2.2 else 1.3
			table.insert(items, { rel = CFrame.new(math.cos(a) * r, math.sin(a) * r, 0) * CFrame.Angles(0, 0, a), size = V(long, r * TAU / n * 0.8, 0.6), color = if j % 2 == 0 then rgb(255, 196, 80) else rgb(244, 146, 52) })
		end
		local sun = m.s.rig(items, { hidden = true, neon = true })
		local mid = at(0, 7, 20)
		m.cue(0, function()
			sun.show()
			m.sound("chime", 0.5, 0.8)
		end)
		for i = 1, 4 do
			m.cue(0.08 + i * 0.09, function()
				m.sound("tick", 0.6, 1 + (i % 2) * 0.2)
			end)
		end
		m.cue(0.46, function()
			m.s.tint(rgb(20, 20, 44), 0.55, m.T * 0.08)
			m.sound("reveal", 0.8, 0.8)
			m.act("shock")
		end)
		m.cue(0.8, function()
			m.s.tint(nil, 0, m.T * 0.06)
			m.sound("bubble", 1, 1.7)
			sun.burst(0.4, 7)
		end)
		return function(k, t)
			sun.place(CFrame.new(mid) * CFrame.Angles(0, 0, t * 0.8))
			sun.scale(m.smooth(k * 8) * (1 + 0.04 * math.sin(t * 9)))
			local walk = m.seg(k, 0.02, 0.46)
			local waddle = math.sin(walk * 5 * TAU) * 0.22 * (if walk < 1 then 1 else 0)
			local slip = m.seg(k, 0.78, 1)
			local pos = at((m.mix(9, 0, walk) - slip * 1.6) * d, 6.7 + math.abs(waddle) * 1.6 - slip ^ 2 * 2.4, 18.6)
			return m.front(pos, m.mix(0.3, 0.95, m.smooth(walk))) * CFrame.Angles(0, 0, waddle + slip * 1.2 * d), 6
		end
	end,
}

-- a merry-go-round unfolds round you and you all ride. laps
You.ride = {
	peak = 0.6,
	view = V(-1, 6.4, 1.14),
	look = V(0, 5.6, 21.5),
	go = function(m, p)
		local at, d = m.at, m.d
		local r = 4.6
		local red, cream, gold = p.color or rgb(214, 72, 84), rgb(255, 243, 214), rgb(228, 176, 72)
		local items = {
			{ rel = CFrame.new(0, 10.4, 0), size = V(r * 2.3, 0.7, r * 1.5), color = red },
			{ rel = CFrame.new(0, 10.4, 0), size = V(r * 1.5, 0.8, r * 2.3), color = red },
			{ rel = CFrame.new(0, 11.1, 0), size = V(r * 1.5, 0.7, r * 1.5), color = cream },
			{ rel = CFrame.new(0, 11.8, 0), size = V(r * 0.8, 0.7, r * 0.8), color = red },
			{ rel = CFrame.new(0, 12.5, 0), size = V(0.6, 0.8, 0.6), color = gold },
		}
		for i = 1, 3 do
			local a = i / 4 * TAU
			table.insert(items, { rel = CFrame.new(math.sin(a) * r, 5, math.cos(a) * r), size = V(0.3, 10, 0.3), color = gold })
		end
		local tent = m.s.rig(items, { hidden = true, scale = 0.1 })
		local horses = {}
		for i = 1, if m.low then 1 else 3 do
			horses[i] = m.prop({ ".aa.", ".aab", ".a..", "aa..", "a...", ".a.." }, { key = { a = ({ rgb(240, 146, 170), rgb(124, 184, 220), rgb(250, 210, 110) })[i], b = cream }, cell = 0.42, depth = 2, foot = false })
		end
		m.cue(0, function()
			tent.show()
			tent.grow(m.T * 0.14, 1, "back")
			m.sound("open", 0.8, 0.9)
			m.act("hold")
		end)
		for i = 1, 6 do
			m.cue(0.08 + i * 0.13, function()
				m.sound("chime", 0.45, ({ 1, 1.26, 1.5, 1.26, 1.5, 2 })[i])
			end)
		end
		m.cue(0.14, function()
			for _, horse in horses do
				horse.show()
			end
		end)
		m.cue(0.92, function()
			tent.burst(0.35, 6)
			for _, horse in horses do
				horse.burst(0.3, 4)
			end
		end)
		local laps = if m.calm then 1 else p.laps or 2
		return function(k, t)
			local a = m.smooth(k) * laps * TAU
			tent.place(CFrame.new(at(0, m.top, 22.4)) * CFrame.Angles(0, -a * d, 0))
			for i, horse in horses do
				local b = a + i / 4 * TAU
				horse.place(CFrame.new(at(math.sin(b) * r * d, m.top + 4.4 + math.sin(t * 6 + i * 2) * 0.8, 22.4 - math.cos(b) * r)) * CFrame.Angles(0, -b * d + (if d > 0 then math.pi else 0), 0))
			end
			m.shift(0, 1 + math.sin(t * 6), -1.2, math.sin(a) * 0.8 * d)
			local up = m.smooth(m.seg(k, 0.02, 0.16))
			local pos = at(math.sin(a) * r * d, m.top + 4.6 + math.sin(t * 6) * 0.8 - (1 - up) * 6, 22 - math.cos(a) * (r + 0.6))
			return m.pose(pos, m.go(math.cos(a) * d, 0.1, math.sin(a) - 0.4).Unit), 7
		end
	end,
}

return You
