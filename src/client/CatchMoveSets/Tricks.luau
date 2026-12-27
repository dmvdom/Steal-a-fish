-- Moves on the stone and in the air: tricks of the fish itself (client/CatchMoves explains styles and `m`).
local rgb = Color3.fromRGB
local V = Vector3.new
local FOAM = rgb(236, 246, 250)
local TAU = math.pi * 2

local Tricks = {}

-- up the edge of the stone, sideways like a crab, and snip: your line is cut. fast = more steps
Tricks.climb = {
	peak = 0.7,
	view = V(-2.5, 5.2, 1.0),
	look = V(0, 4.2, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		m.hook(at(-0.9 * d, 0.6, 17.5))
		for i = 1, 4 do
			m.cue(0.24 + i * 0.09, function()
				m.sound("click", 0.6, 0.8 + (i % 2) * 0.3)
			end)
		end
		m.cue(0.68, function()
			m.sound("click", 1, 1.7)
			m.sound("crack1", 0.6, 1.5)
			m.s.letGo()
			m.act("shock")
			m.puff(at(-0.6 * d, m.top + 2.2, 20.2), 10, { kind = "spark", color = FOAM, size = 0.9, speed = 10, life = 0.4 })
		end)
		return function(k)
			local up, over = m.smooth(m.seg(k, 0, 0.26)), m.seg(k, 0.26, 0.6)
			local step = math.abs(math.sin(over * math.pi * (p.steps or 4))) * 0.35
			local x = m.mix(4.6, 1.1 + m.L * 0.14, m.smooth(over))
			local pos = at(x * d, m.mix(-m.half - 0.6, m.stone, up) + step, 20.4)
			local lean = math.sin(over * math.pi * 8) * 0.12 * (if over < 1 then 1 else 0)
			-- the snip: it leans in and back
			local snip = math.sin(m.seg(k, 0.6, 0.8) * math.pi)
			local proud = math.sin(m.seg(k, 0.8, 1) * TAU * 1.5) * 0.18
			return m.front(pos + m.go(-0.7 * d * snip, 0.2 * snip, 0), 0.92) * CFrame.Angles(0, 0, lean + proud), 5 + over * 6
		end
	end,
}

-- hops like a pogo stick. hops, spin = turns
Tricks.bounce = {
	peak = 0.8,
	view = V(-2, 5.4, 1.06),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = p.hops or 3
		for i = 0, n - 1 do
			m.cue(i / n + 0.01, function()
				if i > 0 then
					m.thump(m.s.cf.Position, 0.6)
				end
				m.sound("bubble", 0.7, 0.75 + i * 0.22)
			end)
		end
		m.cue(0, function()
			m.splash(7 * d, 17.5, m.L * 0.4)
		end)
		return function(k)
			local r = (k * n) % 1
			local i = math.floor(k * n)
			local h = math.sin(r * math.pi) ^ 0.9
			m.size(if h < 0.25 and i > 0 then 1 - 0.16 * (1 - h / 0.25) else 1)
			local pos = at(m.mix(7, 0.4, k) * d, m.stone + h * (2 + i * 0.7), m.mix(18.5, 20.6, math.min(k * 2, 1)))
			local cf = m.front(pos, 0.55) * CFrame.Angles(0, 0, math.sin(k * n * math.pi * 2) * 0.16)
			return m.yaw(cf, m.turns(p.spin or 0) * m.smooth(k)), 6 + h * 5
		end
	end,
}

-- spins on its edge like a coin, slower and flatter, and clack. turns
Tricks.coin = {
	peak = 0.74,
	view = V(-1.5, 6.4, 1.02),
	look = V(0, 3.8, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local r = m.L * 0.42
		for i = 1, 6 do
			m.cue(0.14 + 0.56 * (1 - (1 - i / 6) ^ 1.6), function()
				m.sound("coin", 0.2 + 0.04 * i, 1.6 + i * 0.05)
			end)
		end
		m.cue(0.72, function()
			m.sound("thud", 0.7, 1.5)
			m.sound("chime", 0.6, 1.4)
		end)
		local turns = m.turns(p.turns or 4)
		return function(k, t)
			local drop = m.seg(k, 0, 0.14)
			local fall = m.seg(k, 0.2, 0.72) ^ 2.2 * (1 - m.seg(k, 0.74, 1))
			local pos = at(m.mix(2.4, 0.6, k) * d, m.top + 0.3 + r * math.cos(fall * 1.25) + (1 - drop) ^ 2 * 9, 20.8)
			local cf = m.front(pos, 1)
			-- (the flatter it lies, the faster it wobbles)
			local a = turns * (k + 0.5 * k * k)
			cf = m.yaw(cf, a * (1 - m.seg(k, 0.6, 0.74)) + 0)
			return cf * CFrame.Angles(-fall * 1.1, 0, math.sin(t * 24) * 0.3 * fall), 2
		end
	end,
}

-- it takes its time. Everybody waits. Then a sneeze. slow = how far it gets
Tricks.crawl = {
	peak = 0.8,
	view = V(-2, 4.8, 0.98),
	look = V(0, 3.8, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local steps = if m.T < 1 then 2 else 3
		local wait = m.prop({ { -1.4, 0, 0, 0.8, 0.8, 0.8, "w" }, { 0, 0, 0, 0.8, 0.8, 0.8, "w" }, { 1.4, 0, 0, 0.8, 0.8, 0.8, "w" } }, { cell = 0.55 })
		for i = 1, steps do
			m.cue(i / steps * 0.6 - 0.12, function()
				m.sound("tick", 0.7, 0.7 + 0.1 * i)
			end)
		end
		m.cue(0.45, function()
			wait.show()
		end)
		m.cue(0.76, function()
			wait.stop()
			m.sound("bubble", 1, 1.8)
			m.sound("whoosh", 0.7, 1.7)
			m.act("shock")
			m.puff(m.s.cf.Position, 14, { kind = "bubble", color = FOAM, size = 0.6, speed = 13 })
		end)
		return function(k, t)
			local q = math.min(k / 0.6, 1) * steps
			local e = if q >= steps then 1 else (math.floor(q) + m.smooth((q % 1) * 1.8)) / steps
			local pos = at(m.mix(5.4, p.slow or 1.8, e) * d, m.stone, 20.8)
			wait.place(CFrame.new(pos + V(0, m.half + 1.2 + math.sin(t * 6) * 0.12, 0)))
			local breathe = m.seg(k, 0.6, 0.76)
			m.size(1 + 0.14 * breathe * (if k < 0.76 then 1 else 0))
			local go = m.seg(k, 0.76, 1)
			local cf = m.front(pos + m.go(0, math.sin(go * math.pi) * 2.6, 0), 0.35 + 0.3 * breathe)
			return m.flip(cf, -m.turns(1) * m.smooth(go)), if k > 0.76 then 12 else 2
		end
	end,
}

-- spins itself down into the stone until only its eyes look out, blinks, and pops free. turns
Tricks.screw = {
	peak = 0.78,
	view = V(-1.5, 5.4, 0.98),
	look = V(0, 3.6, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		for i = 1, 4 do
			m.cue(i * 0.11, function()
				m.sound("crack" .. (i % 3 + 1), 0.45, 1.2 + i * 0.1)
				m.puff(at((2 + m.L * 0.12) * d, m.top + 0.3, 22.6), 9, { color = rgb(198, 184, 168), size = 0.45, speed = 11, life = 0.5, reach = 1.6 })
			end)
		end
		m.cue(0.76, function()
			m.sound("bubble", 1, 0.8)
			m.sound("chime", 0.6, 1.5)
			m.thump(at((2 + m.L * 0.12) * d, m.stone, 22.6), 1)
			m.act("shock")
		end)
		return function(k, t)
			local down = m.smooth(m.seg(k, 0.06, 0.5))
			local drop = (1 - m.seg(k, 0, 0.1)) ^ 2 * 6
			local out = 1 - (1 - m.seg(k, 0.76, 1)) ^ 2.4
			local y = m.mix(m.stone, m.top - m.half * 0.55, down) + drop
			local pos = at((2 + m.L * 0.12) * d, m.mix(y, m.stone + 3.4, out), 22.6)
			local look = math.sin(m.seg(k, 0.52, 0.74) * TAU) * 0.6
			return m.yaw(m.front(pos, 0.9), m.turns(p.turns or 3) * (down - out) + look), if k > 0.5 and k < 0.76 then 1 else 9
		end
	end,
}

-- flat as a pancake, and BOING. Its shadow grows, it lands and bounces out. high
Tricks.spring = {
	peak = 0.62,
	view = V(-2, 5.2, 1.06),
	go = function(m, p)
		local at, d = m.at, m.d
		local spot = V(1.6 * d, 0, 20.9)
		local shade = m.prop({ { 0, 0, 0, 4, 0.12, 2.6, rgb(70, 66, 80) }, { 0, 0, 0, 2.8, 0.13, 3.6, rgb(70, 66, 80) } }, { cell = m.L * 0.16 })
		m.cue(0.2, function()
			m.sound("bubble", 1, 0.5)
			m.sound("whoosh", 0.8, 1.5)
			shade.show()
			m.act("shock")
		end)
		m.cue(0.62, function()
			shade.hide()
			m.thump(at(spot.X, m.stone, spot.Z), 1.3)
			m.sound("bubble", 0.8, 0.8)
		end)
		m.cue(0.82, function()
			m.sound("bubble", 0.6, 1.2)
		end)
		return function(k)
			local high = p.high or 15
			local pos, lie = nil, 0
			if k < 0.2 then
				lie = math.sin(k / 0.2 * math.pi / 2)
				m.size(1 - 0.28 * lie)
				pos = at(spot.X, m.stone - m.half * 0.25 * lie, spot.Z)
			elseif k < 0.62 then
				local q = m.seg(k, 0.2, 0.62)
				m.size(1)
				shade.scale(0.35 + 0.65 * math.abs(q * 2 - 1))
				shade.place(CFrame.new(at(spot.X, m.top + 0.12, spot.Z)))
				pos = at(spot.X, m.stone + math.sin(q * math.pi) * high, spot.Z)
			else
				local q = m.seg(k, 0.62, 1) * 2
				local h = math.abs(math.sin(q * math.pi)) * (if q < 1 then 2.6 else 1.4)
				pos = at(spot.X * (1 - 0.35 * q / 2), m.stone + h, spot.Z)
			end
			local cf = m.front(pos, 0.5)
			return m.flip(cf, -m.turns(p.flips or 0) * m.smooth(m.seg(k, 0.22, 0.6))), 8
		end
	end,
}

-- shakes itself like a wet dog, and all of it lands on you. color, color2
Tricks.shake = {
	peak = 0.45,
	view = V(-2.5, 5.2, 1.04),
	go = function(m, p)
		local at, d = m.at, m.d
		local a, b = p.color or FOAM, p.color2 or rgb(142, 192, 214)
		m.cue(0, function()
			m.splash(4 * d, 18, m.L * 0.45)
		end)
		m.cue(0.22, function()
			m.thump(m.s.cf.Position, 0.7)
		end)
		for i = 0, 3 do
			m.cue(0.32 + i * 0.12, function()
				m.puff(m.s.cf.Position, 15, { color = a, color2 = b, size = 0.5, speed = 20, life = 0.6, pull = 26, reach = m.L * 0.5 })
				m.sound("whoosh", 0.35, 1.4 + (i % 2) * 0.25)
				if i == 1 then
					m.act("shock")
					m.puff(m.face, 14, { color = a, color2 = b, size = 0.5, speed = 6, pull = 22, reach = 2 })
				end
			end)
		end
		return function(k, t)
			local q = m.seg(k, 0, 0.22)
			local hop = m.at(m.mix(4.5, 1.4, q) * d, m.mix(-1.5, m.stone, q) + math.sin(q * math.pi) * 3, m.mix(17.6, 20.6, q))
			local much = math.sin(m.seg(k, 0.28, 0.8) * math.pi)
			local cf = m.front(hop, 0.6)
			local fast = if m.calm then 14 else 42
			return m.roll(cf, math.sin(t * fast) * 0.55 * much) * CFrame.Angles(0, math.sin(t * fast * 0.9) * 0.25 * much, 0), 5 + much * 12
		end
	end,
}

-- a sheet of paper falls down, folds itself up, click, click, and there it is. color, folds
Tricks.fold = {
	room = 1.45,
	peak = 0.64,
	view = V(-1.5, 5.2, 1.0),
	go = function(m, p)
		local at, d = m.at, m.d
		local w = m.L * 0.42
		local colors = { p.color or rgb(246, 244, 238), p.color2 or rgb(214, 224, 236) }
		local mid = at(0.8 * d, 5.4, 18.6)
		local flaps = {}
		-- a square of four panels; each one folds over the line next to the middle
		for i = 1, 4 do
			flaps[i] = m.s.rig({ { rel = CFrame.new(0, w / 2, 0), size = V(w, w, 0.14), color = colors[i % 2 + 1] } }, { hidden = true })
		end
		local core = m.s.rig({ { rel = CFrame.identity, size = V(w, w, 0.16), color = colors[1] } }, { hidden = true })
		m.cue(0, function()
			core.show()
			for _, flap in flaps do
				flap.show()
			end
			m.sound("whoosh", 0.4, 1.5)
		end)
		for i = 1, 4 do
			m.cue(0.14 + i * 0.1, function()
				m.sound("click", 0.8, 0.9 + i * 0.15)
			end)
		end
		m.cue(0.62, function()
			core.burst(0.4, 6)
			for _, flap in flaps do
				flap.burst(0.4, 8)
			end
			m.sound("chime", 0.7, 1.2)
			m.puff(mid, 12, { color = colors[1], color2 = colors[2], size = 0.55, speed = 12, pull = 10 })
			m.act("shock")
		end)
		return function(k, t)
			local fall = 1 - (1 - m.seg(k, 0, 0.2)) ^ 2
			local sway = math.sin(t * 6) * 0.5 * (1 - m.seg(k, 0, 0.3))
			local base = CFrame.new(mid + V(sway, (1 - fall) * 7, 0)) * CFrame.Angles(0.25 + sway * 0.4, k * 1.2 * d, sway * 0.5)
			if k < 0.62 then
				core.place(base)
				for i, flap in flaps do
					local e = m.smooth(m.seg(k, 0.14 + i * 0.1 - 0.06, 0.14 + i * 0.1 + 0.04))
					flap.place(base * CFrame.Angles(0, 0, i * math.pi / 2) * CFrame.new(0, w / 2, 0) * CFrame.Angles(-e * (math.pi - 0.1 * i), 0, 0))
				end
				return nil
			end
			local q = m.seg(k, 0.62, 1)
			m.size(math.max(m.ease("back", q * 1.6), 0.25))
			return m.yaw(m.side(mid + V(0, math.sin(q * 6) * 0.3, 0), 1, 0.15), (1 - m.smooth(q * 1.3)) * 2.4), 8
		end
	end,
}

-- a box (an egg, a jar, a pot...) drops down, shakes, and bursts. color, color2, knocks
Tricks.crate = {
	room = 1.45,
	peak = 0.7,
	view = V(-2, 4.9, 0.98),
	look = V(0, 4.2, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local a, b = p.color or rgb(160, 116, 72), p.color2 or rgb(214, 178, 120)
		local c = m.L * 0.2
		-- stepped like an egg or a pot: narrow at the foot and at the top
		local art = {
			{ 0, 0.4, 0, 2.6, 0.8, 2.6, a }, { 0, 1.4, 0, 3.8, 1.2, 3.6, b }, { 0, 2.5, 0, 4, 1, 3.8, a },
			{ 0, 3.4, 0, 3.4, 0.9, 3.2, b }, { 0, 4.1, 0, 2.2, 0.6, 2.2, a }, { 0.9, 2, -1.95, 0.9, 0.9, 0.4, a }, { -1, 3.2, -1.7, 0.8, 0.7, 0.4, a },
		}
		local box = m.prop(art, { cell = c, foot = true })
		local n: number = p.knocks or 3
		m.cue(0.01, function()
			box.show()
		end)
		m.cue(0.16, function()
			m.thump(at(1 * d, m.stone, 20.7), 1)
		end)
		for i = 1, n do
			m.cue(0.2 + i / n * 0.42, function()
				m.sound("crack" .. math.min(i, 3), 0.6, 1.1 + i * 0.12)
			end)
		end
		m.cue(0.69, function()
			box.burst(0.5, 9)
			m.sound("thud", 0.8, 1.4)
			m.act("shock")
			m.puff(at(1 * d, m.top + 2, 20.7), 18, { color = a, color2 = b, size = 0.55, speed = 15 })
		end)
		return function(k)
			if k < 0.69 then
				local drop = (1 - m.seg(k, 0, 0.16)) ^ 1.6 * 12
				local q = m.seg(k, 0.2, 0.66) * n
				local wild = (1 - q % 1) ^ 2 * (if k > 0.2 and k < 0.66 then 1 else 0)
				box.place(CFrame.new(at(1 * d, m.top + 0.1 + drop + wild * 0.5, 20.7)) * CFrame.Angles(0, 0.3 * d, math.sin(q * 18) * 0.2 * wild))
				return nil
			end
			local q = 1 - (1 - m.seg(k, 0.69, 1)) ^ 2.4
			m.size(0.5 + 0.5 * m.smooth(q * 1.6))
			return m.yaw(m.front(at(1 * d, m.top + 2 + q * 3.4, 20), 0.7), (1 - q) * -2.4), 9
		end
	end,
}

-- a dance on the beat, and you can't help it. beats, colors
Tricks.dance = {
	peak = 0.75,
	view = V(-1, 5.6, 1.06),
	look = V(0, 4.6, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = if m.T < 1 then 3 else p.beats or 4
		local tones = p.colors or { m.paint.hot, m.paint.main, m.paint.cool }
		local tiles = {}
		local many = if m.low then 5 else 9
		for i = 1, many do
			local a = (i / many - 0.5) * 2.2
			table.insert(tiles, { rel = CFrame.new(at(math.sin(a) * 7, 0.75, 21 - math.cos(a) * 4.6)), size = V(1.8, 0.3, 1.8), color = m.s.colors.main, material = Enum.Material.Neon })
		end
		local floor = m.s.rig(tiles, { at = CFrame.identity, hidden = true })
		for i = 0, n - 1 do
			m.cue(i / n + 0.02, function()
				floor.show()
				floor.color(function(j: number): Color3
					return m.s.paint and tones[(i + j) % #tones + 1]:Lerp(rgb(20, 16, 30), 0.35)
				end)
				m.sound(if i % 2 == 0 then "thud" else "tick", 0.8, if i % 2 == 0 then 1.2 else 1.6)
				m.sound("chime", 0.4, ({ 1, 1.26, 1.5, 1.26, 1.68, 1.5 })[i % 6 + 1])
				m.act(({ "hold", "shock", "brace" })[i % 3 + 1], 0.12)
				m.moved = true
				m.shift(0, 0, 0, (if i % 2 == 0 then 0.35 else -0.35) * d)
			end)
		end
		return function(k)
			local q = k * n
			local i = math.floor(math.min(q, n - 0.001))
			local e = m.smooth((q % 1) * 2.4)
			local side = if i % 2 == 0 then 1 else -1
			local lean = m.mix(-side, side, e)
			local hop = math.sin(math.min((q % 1) * 2.4, 1) * math.pi) * 0.8
			local pos = at((2.6 + lean * 0.7) * d, m.stone + 0.6 + hop, 19.6)
			local up = m.smooth(m.seg(k, 0, 0.12))
			pos -= V(0, (1 - up) * (m.stone + m.half + 1), 0)
			local cf = m.front(pos, 0.75) * CFrame.Angles(0, 0, lean * 0.32)
			return m.yaw(cf, (if i == n - 1 then m.turns(1) * m.smooth(q % 1) else 0)), 8
		end
	end,
}

-- sound asleep. Zzz... pop, and it gets the fright of its life
Tricks.sleep = {
	peak = 0.66,
	view = V(-2, 5, 1.0),
	look = V(0, 5, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local zs = {}
		for i = 1, if m.low then 1 else 2 do
			zs[i] = m.prop({ "aaa", ".a.", "aaa" }, { key = { a = rgb(240, 244, 250) }, cell = 0.24 + i * 0.05 + m.L * 0.012 })
		end
		m.cue(0.04, function()
			m.sound("bubble", 0.5, 0.45)
			for _, z in zs do
				z.show()
			end
		end)
		m.cue(0.34, function()
			m.sound("bubble", 0.5, 0.4)
		end)
		m.cue(0.62, function()
			for _, z in zs do
				z.burst(0.3, 4)
			end
			m.sound("alarm", 0.4, 1.4)
			m.sound("bubble", 0.8, 1.7)
			m.act("shock")
		end)
		m.cue(0.8, function()
			m.s.quiet("alarm")
		end)
		return function(k, t)
			local up = m.smooth(k / 0.3)
			local wake = m.seg(k, 0.62, 1)
			local pos = at(1.2 * d, m.mix(-m.half - 0.5, 4.4, up) + math.sin(t * 2.6) * 0.3 + math.sin(wake * math.pi) * 3, 18)
			for i, z in zs do
				local q = (t * 0.8 + i * 0.5) % 1
				if k < 0.62 then
					z.place(CFrame.new(pos + m.go(-(0.8 + q * 2.2) * d, m.half + 0.6 + q * 2.6, 0)) * CFrame.Angles(0, 0, math.sin(t * 3 + i) * 0.3))
				end
			end
			if wake <= 0 then
				return m.side(pos, 1, -0.12) * CFrame.Angles(0, 0, 0.5 + math.sin(t * 2) * 0.12), 1.2
			end
			local cf = m.front(pos, 0.8 * m.smooth(wake * 3))
			return cf * CFrame.Angles(0, 0, math.sin(t * 38) * (if m.calm then 0.05 else 0.2) * (1 - wake)), 14
		end
	end,
}

-- jumps from place to place without the way between. steps
Tricks.glitch = {
	peak = 0.7,
	view = V(-1, 5.4, 1.08),
	go = function(m, p)
		local at, d = m.at, m.d
		local n: number = if m.calm then 3 else p.steps or 6
		local bits = {}
		local tones = { rgb(226, 72, 190), rgb(84, 214, 130), rgb(86, 146, 226) }
		for i = 1, if m.low then 5 else 9 do
			table.insert(bits, { rel = CFrame.new(math.sin(i * 2.4) * m.L * 0.45, ((i * 0.61) % 1 - 0.5) * m.L * 0.6, math.cos(i * 2.4) * m.L * 0.3), size = V(m.L * 0.3, m.L * 0.045, m.L * 0.05), color = tones[i % 3 + 1] })
		end
		local noise = m.s.rig(bits, { hidden = true })
		local xs, ys = { 5, -3.5, 2, -5, 4, -1.5, 3, 0.4 }, { 3, 6.5, 8, 3.6, 7, 4.4, 5.6, 6 }
		local now = CFrame.identity
		for i = 0, n - 1 do
			m.cue(i / n * 0.72 + 0.01, function()
				m.sound("tick", 0.9, if i % 2 == 0 then 0.6 else 1.5)
				m.sound("click", 0.5, 0.6 + (i * 0.37) % 0.8)
			end)
		end
		m.cue(0.74, function()
			noise.stop()
			m.sound("open", 0.6, 1.3)
		end)
		return function(k)
			local q = math.min(k / 0.72, 1) * n
			local i = math.min(math.floor(q), n)
			local r = q % 1
			local last = i >= n
			local j = if last then 8 else i % 7 + 1
			local pos = at(xs[j] * d, ys[j], 18 + (i % 3) * 0.6)
			now = if i % 2 == 0 then m.side(pos) else m.front(pos, 0.9)
			if not last then
				noise.show(r < 0.45)
				noise.place(CFrame.new(pos + V((r * 40 // 1 % 3 - 1) * 0.3, 0, 0)))
				m.size(if r < 0.2 and not m.calm then 0.8 + (i % 3) * 0.25 else 1)
			else
				m.size(1)
			end
			return now, if last then 7 else 0
		end
	end,
}

-- goes up on its own engines: cough, cough... and there it goes. coughs, flame = colour
Tricks.boost = {
	peak = 0.74,
	view = V(-3, 5, 1.08),
	go = function(m, p)
		local at, d = m.at, m.d
		local hot = p.flame or rgb(255, 176, 72)
		local n: number = p.coughs or 2
		m.cue(0, function()
			m.splash(2 * d, 17.6, m.L * 0.4)
			m.sound("starship", 0.4, 1.3)
		end)
		local function burn(count: number, big: number)
			local cf = m.s.cf
			if cf then
				m.puff(cf.Position - cf.LookVector * m.L * 0.42 - V(0, m.L * 0.1, 0), count, { color = hot, color2 = rgb(206, 72, 48), size = big, speed = 12, life = 0.45, pull = 30, reach = 0.8 })
			end
		end
		for i = 1, n do
			m.cue(i / (n + 1) * 0.66, function()
				m.sound("thud", 0.6, 1.8)
				m.puff(m.s.cf.Position - V(0, m.half, 0), 8, { kind = "smoke", color = rgb(170, 168, 172), size = 1.3, speed = 6, pull = -4, life = 0.6 })
			end)
		end
		for i = 1, 7 do
			m.cue(i * 0.09, function()
				burn(6, 0.5)
			end)
		end
		m.cue(0.7, function()
			m.sound("whoosh", 1, 1.1)
			burn(26, 0.9)
			m.act("shock")
		end)
		m.cue(0.85, function()
			burn(16, 0.8)
		end)
		return function(k, t)
			local up = m.smooth(k / 0.3) * 4.4
			local q = m.seg(k, 0.1, 0.66) * (n + 1)
			local dip = math.sin((q % 1) * math.pi) * 1.1 * (if k < 0.66 then 1 else 0)
			local go = m.seg(k, 0.7, 1)
			local x = m.mix(2.2, -0.6, k)
			local pos = at(x * d + math.sin(t * 40) * 0.04, -1 + up - dip + go * go * 3 + 0.6, 17.8)
			return m.side(pos, 1, m.mix(0.2, 0.75, m.smooth(go * 1.5)) + math.sin(t * 11) * 0.06), 6 + go * 8
		end
	end,
}

-- in through one ring, out of the other. color, trips
Tricks.portal = {
	room = 1.2,
	peak = 0.66,
	view = V(0, 5.6, 1.16),
	look = V(0, 5.4, 20),
	go = function(m, p)
		local at, d = m.at, m.d
		local r = m.L * 0.36 + 0.7
		local tones = { p.color or m.colors.hot, p.color2 or m.colors.cool }
		local gates = {}
		local x = 4.6 + m.L * 0.12
		for g = 1, 2 do
			local items = {}
			local n = if m.low then 8 else 12
			for j = 1, n do
				local a = j / n * TAU
				table.insert(items, { rel = CFrame.new(math.cos(a) * r, math.sin(a) * r, 0) * CFrame.Angles(0, 0, a), size = V(0.45, r * 2 * math.pi / n * 0.8, 0.45), color = m.s.colors.pale:Lerp(tones[g], 0.85), material = Enum.Material.Neon })
			end
			local side = if g == 1 then 1 else -1
			gates[g] = m.s.rig(items, { hidden = true, scale = 0.05, at = CFrame.new(at(x * side * d, 5.4, 18)) * CFrame.Angles(0, 0.95 * side * d, 0) })
		end
		local trips = p.trips or 1
		m.cue(0.01, function()
			for _, gate in gates do
				gate.show()
				gate.grow(m.T * 0.18, 1, "back")
			end
			m.sound("open", 0.7, 0.8)
		end)
		for i = 0, trips - 1 do
			m.cue(0.14 + (i + 0.5) / trips * 0.62, function()
				m.sound("whoosh", 0.7, 1.2 + i * 0.15)
				m.sound("chime", 0.4, 1 + i * 0.2)
			end)
		end
		m.cue(0.86, function()
			for _, gate in gates do
				gate.burst(0.3, 5)
			end
		end)
		return function(k)
			if k < 0.12 then
				return nil
			end
			local q = m.seg(k, 0.12, 0.78) * trips
			if k >= 0.78 then
				local e = 1 - (1 - m.seg(k, 0.78, 1)) ^ 2
				return m.front(at(m.mix(-x + 1, 0, e) * d, 5.4 + e, 17.4), 0.7 * e), 8
			end
			-- from the middle into the left one, out of the right one and back to the middle
			local e = q % 1
			local first = q < 1
			local px = if e < 0.5 then m.mix(if first then 0 else 0.6, x + 0.4, e * 2) else m.mix(-x - 0.4, if q > trips - 0.5 then -x + 1 else 0.6, e * 2 - 1)
			m.size(math.clamp((x + 0.6 - math.abs(px)) / 1.6, 0.12, 1))
			return m.pose(at(px * d, 5.4, 17.8), m.go(d, 0, 0.15).Unit), 9
		end
	end,
}

-- throws things round itself, faster and faster. colors, count
Tricks.juggle = {
	room = 1.2,
	peak = 0.7,
	view = V(-1.5, 5.4, 1.06),
	go = function(m, p)
		local at, d = m.at, m.d
		local tones = p.colors or { m.paint.hot, m.paint.main, m.paint.cool, m.paint.pale }
		local n: number = math.min(p.count or 4, if m.low then 5 else 7)
		local balls = {}
		local c = m.L * 0.1
		for i = 1, n do
			local tone = tones[(i - 1) % #tones + 1]
			balls[i] = m.prop({ { 0, 0, 0, 2, 1.3, 1.3, tone }, { 0, 0, 0, 1.3, 2, 1.3, tone }, { 0, 0, 0, 1.2, 1.2, 2, m.shade(tone, 0.3) } }, { cell = c })
		end
		m.cue(0, function()
			m.splash(0.6 * d, 17.6, m.L * 0.45)
			for _, ball in balls do
				ball.show()
			end
		end)
		for i = 1, 5 do
			m.cue(i * 0.14, function()
				m.sound("bubble", 0.45, 0.9 + i * 0.13)
			end)
		end
		m.cue(0.8, function()
			for _, ball in balls do
				ball.burst(0.35, 4)
			end
			m.sound("chime", 0.6, 1.3)
		end)
		return function(k, t)
			local up = 1 - (1 - m.seg(k, 0, 0.25)) ^ 3
			local pos = at(0.6 * d, m.mix(-1.5, 5.4, up) + math.sin(t * 6) * 0.2, 17.8)
			local r = (m.L * 0.42 + 1.4) * m.smooth(k * 3)
			if k < 0.8 then
				for i, ball in balls do
					local a = i / n * TAU + (t * 3 + k * k * 8) * d * (if m.calm then 0.5 else 1)
					ball.place(CFrame.new(pos + (if p.flat then m.go(math.cos(a) * r * 1.2, math.sin(a) * r * 0.25, math.sin(a) * r) else m.go(math.cos(a) * r, math.sin(a) * r, -0.6))) * CFrame.Angles(t * 3, a, 0))
				end
			end
			return m.front(pos, 0.6) * CFrame.Angles(0, 0, math.sin(t * 8) * 0.12), 7
		end
	end,
}

-- on its belly round the stone, and bump. color = what flies up behind it, ball = rolls and grows
Tricks.slide = {
	peak = 0.66,
	view = V(-3, 5.6, 1.08),
	look = V(0.6, 4, 21),
	go = function(m, p)
		local at, d = m.at, m.d
		local s = m.s
		m.sound("whoosh", 0.7, 0.8)
		for i = 1, 5 do
			m.cue(i * 0.11, function()
				m.puff(s.cf.Position - V(0, m.half * 0.7, 0), 8, { color = p.color or FOAM, color2 = p.color2, size = 0.45, speed = 10, life = 0.5 })
			end)
		end
		m.cue(0.62, function()
			m.thump(s.cf.Position, 1.2)
			m.act("shock")
			m.shift(-0.9 * d, 0, 0)
		end)
		return function(k, t)
			local e = 1 - (1 - math.min(k / 0.62, 1)) ^ 1.8
			local stop = 0.09 + m.L * 0.014
			local a = m.mix(1.15, stop, e) * d
			if p.ball then
				m.size(0.6 + 0.55 * e)
			end
			local pos = s.round(-a, 22.4, m.top + 0.15 + m.half * 0.8)
			local back = m.seg(k, 0.62, 1)
			if back > 0 then
				pos += m.go(0.8 * d * back, math.sin(back * math.pi) * 1.8, -1.2 * back)
				return m.yaw(m.front(pos, 0.7 * m.smooth(back * 2)), m.turns(p.spin or 0) * back), 8
			end
			local way = m.go(-math.cos(a) * d, 0, math.sin(math.abs(a)))
			local lie = m.pose(pos, way, 0)
			if p.ball then
				return m.flip(lie, -m.turns(3) * e), 3
			end
			return lie * CFrame.Angles(0, 0, math.sin(t * 12) * 0.1), 3
		end
	end,
}

return Tricks
