-- Draws the effect sets players buy (shared/EffectSets): glowing pixel auras, a trail and a burst.
-- All client-side. The server only sets the player's "Effect" attribute, so everybody sees it.
--   EffectShow.build(id, parent, low) -> art { step(t, base, scale), destroy() }   -- also the shop previews
--   EffectShow.try(id, seconds, onEnd) / EffectShow.stopTry()                       -- only you see a try-on
-- Shapes are built round the HumanoidRootPart: feet at y = -3, head at y = 2, front = -Z.
-- In a boat the same shapes grow to fit round the boat.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local EffectSets = require(ReplicatedStorage.Shared.EffectSets)
local Look = require(ReplicatedStorage.Shared.Look)
local Impact = require(script.Parent.Impact)

local rgb = Color3.fromRGB
local V3, CF, ANG = Vector3.new, CFrame.new, CFrame.Angles
local sin, cos, pi, floor = math.sin, math.cos, math.pi, math.floor
local TAU = pi * 2
local AWAY = CF(0, -6000, 0) -- where a piece waits while it isn't showing

local player = Players.LocalPlayer
local LOW = Look.isLowEnd()
local SEE = if LOW then 90 else 170 -- studs
local MOST = if LOW then 4 else 10 -- how many players' effects at once (nearest first)

local EffectShow = {}

---------------------------------------------------------------------------
-- The kit every set is built with
---------------------------------------------------------------------------
local function newKit(parent: Instance, low: boolean)
	local k = { parts = {} :: { Part }, size = {} :: { Vector3 }, level = {} :: { number }, cf = {} :: { CFrame }, scale = 0, low = low }

	-- adds a piece and returns its number. look: "glow" (default), "solid", "ice", "metal"
	function k.add(size: Vector3, color: Color3, look: string?, shape: Enum.PartType?): number
		local p = Instance.new("Part")
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Shape = shape or Enum.PartType.Block
		p.Size = size
		-- glowing parts burn out to white, so they start a little darker and richer
		local h, sat, v = color:ToHSV()
		p.Color = if look then color else Color3.fromHSV(h, math.min(1, sat * 1.15), v * 0.86)
		p.Material = if look == "solid" then Enum.Material.SmoothPlastic elseif look == "ice" then Enum.Material.Glass elseif look == "metal" then Enum.Material.Metal else Enum.Material.Neon
		if look == "ice" then
			p.Transparency = 0.25
			p.Reflectance = 0.1
		end
		p.CFrame = AWAY
		p.Parent = parent
		table.insert(k.parts, p)
		table.insert(k.size, size)
		table.insert(k.level, 4)
		table.insert(k.cf, AWAY)
		return #k.parts
	end

	-- pieces grow and shrink in 4 chunky steps, which looks right for pixels and costs little
	function k.grow(i: number, amount: number)
		local level = math.clamp(math.ceil(amount * 4), 0, 4)
		if level ~= k.level[i] then
			k.level[i] = level
			if level > 0 then
				k.parts[i].Size = k.size[i] * (level / 4) * k.scale
			end
		end
	end

	function k.put(i: number, cf: CFrame)
		k.cf[i] = cf
	end

	function k.flush(base: CFrame, scale: number)
		if scale ~= k.scale then
			k.scale = scale
			for i, p in k.parts do
				p.Size = k.size[i] * (math.max(k.level[i], 1) / 4) * scale
			end
		end
		local out = table.create(#k.parts)
		for i, cf in k.cf do
			out[i] = if cf == AWAY or k.level[i] == 0 then AWAY else base * (cf.Rotation + cf.Position * scale)
		end
		if parent:IsDescendantOf(workspace) then
			workspace:BulkMoveTo(k.parts, out, Enum.BulkMoveMode.FireCFrameChanged)
		else
			for i, p in k.parts do
				p.CFrame = out[i]
			end
		end
	end

	-- a loop of small pixels: path(life 0..1, seed 0..1, n) gives each one's place
	function k.motes(count: number, size: number, colors: { Color3 }, seconds: number, path: (number, number, number) -> CFrame, look: string?)
		local rng = Random.new(count * 31 + #k.parts)
		local list = {}
		for n = 1, if low then math.ceil(count / 2) else count do
			local s = size * rng:NextNumber(0.6, 1.25)
			list[n] = { i = k.add(V3(s, s, s), colors[(n - 1) % #colors + 1], look), at = rng:NextNumber(), seed = rng:NextNumber(), speed = rng:NextNumber(0.8, 1.2) }
		end
		return function(t: number)
			for n, m in list do
				local life = (m.at + t / seconds * m.speed) % 1
				k.grow(m.i, math.min(life * 6, (1 - life) * 3, 1))
				k.put(m.i, path(life, m.seed, n) * ANG(t * 2 + n, t * 1.5 * m.speed, 0))
			end
		end
	end
	return k
end

---------------------------------------------------------------------------
-- The sets: each builder adds its pieces and returns a step(t)
---------------------------------------------------------------------------
local Build: { [string]: (any) -> (number) -> () } = {}

-- Sea Dragon: a long pixel dragon that never stops swimming round you
function Build.Dragon(k)
	local N = if k.low then 22 else 40
	local jade, deep, belly, gold = rgb(40, 225, 175), rgb(14, 104, 122), rgb(190, 255, 215), rgb(255, 196, 60)
	local body = {}
	for i = 1, N do
		local f = i / N
		local w = 1.15 * (1 - f ^ 1.8 * 0.8) * math.min(1, 0.72 + i * 0.07)
		local seg = { w = w, main = k.add(V3(w, w, 0.5), deep:Lerp(rgb(24, 150, 140), (i % 2) * 0.6), "solid"), stripe = k.add(V3(w * 1.08, w * 0.3, 0.34), jade) }
		if i % 2 == 0 then
			seg.fin = k.add(V3(0.16, w * 0.75, 0.42), gold)
		else
			seg.belly = k.add(V3(w * 0.62, 0.14, 0.46), belly)
		end
		if i == 7 or i == 24 then
			seg.legs = { k.add(V3(0.32, 0.95, 0.36), deep, "solid"), k.add(V3(0.32, 0.95, 0.36), deep, "solid"), k.add(V3(0.5, 0.2, 0.6), gold), k.add(V3(0.5, 0.2, 0.6), gold) }
		end
		body[i] = seg
	end
	local tuft = { k.add(V3(0.12, 1.1, 0.8), gold), k.add(V3(1.1, 0.12, 0.8), jade) }
	local red = rgb(255, 60, 70)
	local head = {
		{ k.add(V3(1.6, 1.2, 1.3), deep, "solid"), CF(0, 0, 0) },
		{ k.add(V3(1.68, 0.34, 1.1), jade), CF(0, 0.3, 0) },
		{ k.add(V3(1.1, 0.55, 1.3), rgb(24, 150, 140), "solid"), CF(0, 0.02, -1.2) },
		{ k.add(V3(0.5, 0.2, 1.1), jade), CF(0, 0.32, -1.15) },
		{ k.add(V3(0.24, 0.24, 0.24), gold), CF(0.32, 0.3, -1.8) },
		{ k.add(V3(0.24, 0.24, 0.24), gold), CF(-0.32, 0.3, -1.8) },
		{ k.add(V3(0.9, 0.24, 1.15), deep, "solid"), CF(0, -0.55, -0.95) * ANG(-0.35, 0, 0) },
		{ k.add(V3(0.6, 0.12, 0.9), red), CF(0, -0.36, -0.95) * ANG(-0.28, 0, 0) },
		{ k.add(V3(0.3, 0.36, 0.34), red), CF(0.72, 0.28, -0.45) },
		{ k.add(V3(0.3, 0.36, 0.34), red), CF(-0.72, 0.28, -0.45) },
		{ k.add(V3(0.46, 0.18, 0.5), gold), CF(0.68, 0.58, -0.4) * ANG(0, 0, 0.4) },
		{ k.add(V3(0.46, 0.18, 0.5), gold), CF(-0.68, 0.58, -0.4) * ANG(0, 0, -0.4) },
		{ k.add(V3(0.26, 0.26, 1.3), gold), CF(0.5, 0.95, 0.7) * ANG(0.6, 0.3, 0) },
		{ k.add(V3(0.26, 0.26, 1.3), gold), CF(-0.5, 0.95, 0.7) * ANG(0.6, -0.3, 0) },
		{ k.add(V3(0.2, 0.7, 0.2), gold), CF(0.66, 1.4, 0.8) },
		{ k.add(V3(0.2, 0.7, 0.2), gold), CF(-0.66, 1.4, 0.8) },
		{ k.add(V3(0.14, 0.14, 1.7), gold), CF(0.95, 0.05, -1.5) * ANG(0, -0.8, 0) },
		{ k.add(V3(0.14, 0.14, 1.7), gold), CF(-0.95, 0.05, -1.5) * ANG(0, 0.8, 0) },
		{ k.add(V3(0.2, 0.9, 0.8), jade), CF(0.9, 0.1, 0.6) * ANG(0, 0.5, 0) },
		{ k.add(V3(0.2, 0.9, 0.8), jade), CF(-0.9, 0.1, 0.6) * ANG(0, -0.5, 0) },
	}
	for _, x in { -0.4, 0.4 } do
		table.insert(head, { k.add(V3(0.14, 0.34, 0.14), rgb(255, 255, 255)), CF(x, -0.34, -1.72) })
	end
	local pearl = k.add(V3(0.85, 0.85, 0.85), rgb(255, 235, 170), nil, Enum.PartType.Ball)
	local motes = k.motes(16, 0.26, { jade, gold, belly }, 2.2, function(life, seed)
		local a = seed * TAU + life * 2
		return CF(cos(a) * (2.4 + seed * 2), -2.8 + life * 7, sin(a) * (2.4 + seed * 2))
	end)
	-- a rising coil: the tail is low, the head looks out over your shoulder height
	local function at(u: number, f: number): Vector3
		local r = 3.7 - f * 0.5 + sin(u * 1.7) * 0.25
		return V3(cos(u) * r, 3.1 - f * 5.2 + sin(u * 2 + f * 4) * 0.3, sin(u) * r)
	end
	return function(t)
		local lead = t * 1.25
		local span = 8.4 -- radians of coil: once and a third round you
		local headCf = CFrame.lookAt(at(lead, 0), at(lead + 0.2, 0)) * ANG(sin(t * 2) * 0.1, 0, sin(t * 1.3) * 0.12)
		for _, h in head do
			k.put(h[1], headCf * h[2])
		end
		k.put(pearl, CF(at(lead + 0.85 + sin(t * 1.7) * 0.06, 0) + V3(0, sin(t * 2.4) * 0.2, 0)))
		local last = headCf
		for i, seg in body do
			local f = i / N
			local u = lead - 0.16 - f * span
			local cf = CFrame.lookAt(at(u, f), at(u + 0.1, f - 0.1 / span))
			local w = seg.w
			k.put(seg.main, cf)
			k.put(seg.stripe, cf * CF(0, w * 0.18, 0))
			if seg.fin then
				k.put(seg.fin, cf * CF(0, w * 0.5 + w * 0.3, 0) * ANG(0.4, 0, 0))
			end
			if seg.belly then
				k.put(seg.belly, cf * CF(0, -w * 0.5, 0))
			end
			if seg.legs then
				for n = 1, 2 do
					local side = if n == 1 then 1 else -1
					local leg = cf * CF(side * w * 0.6, -w * 0.3, 0) * ANG(sin(t * 4 + i + n * pi) * 0.5, 0, side * 0.5) * CF(0, -0.4, 0)
					k.put(seg.legs[n], leg)
					k.put(seg.legs[n + 2], leg * CF(0, -0.5, -0.15))
				end
			end
			last = cf
		end
		k.put(tuft[1], last * CF(0, 0, 0.6) * ANG(0, sin(t * 5) * 0.3, 0))
		k.put(tuft[2], last * CF(0, 0, 0.6) * ANG(0, sin(t * 5) * 0.3, 0))
		motes(t)
	end
end

-- Manta Wings: big glowing ray wings on your back that really beat
function Build.Wings(k)
	local COLS = 9
	local length = { 2.6, 3.6, 4, 3.9, 3.5, 2.9, 2.2, 1.5, 0.8 }
	local rise = { 0.2, 0.75, 1.2, 1.55, 1.75, 1.8, 1.7, 1.45, 1.1 }
	local inner, outer, edge, pink = rgb(30, 50, 170), rgb(50, 170, 255), rgb(170, 250, 255), rgb(255, 90, 215)
	local cols = {}
	for side = -1, 1, 2 do
		for c = 1, COLS do
			local w = {
				side = side,
				c = c,
				web = k.add(V3(0.74, length[c], 0.2), inner:Lerp(outer, c / COLS), "solid"),
				vein = k.add(V3(0.2, length[c] * 0.86, 0.26), outer:Lerp(edge, c / COLS)),
				top = k.add(V3(0.8, 0.36, 0.42), edge),
				tip = k.add(V3(0.74, 0.34, 0.28), pink),
			}
			if c == 3 or c == 6 then
				w.spot = k.add(V3(0.66, 0.66, 0.34), pink)
				w.core = k.add(V3(0.32, 0.32, 0.4), rgb(255, 245, 200))
			end
			table.insert(cols, w)
		end
	end
	local tail = {}
	for i = 1, 12 do
		local w = 0.42 - i * 0.025
		tail[i] = k.add(V3(w, w, 0.5), if i % 3 == 0 then pink else outer)
	end
	local motes = k.motes(22, 0.24, { outer, edge, pink }, 1.8, function(life, seed, n)
		local side = if n % 2 == 0 then 1 else -1
		return CF(side * (1.5 + seed * 6), 2.6 - life * 5, 1.2 + life * 2)
	end)
	return function(t)
		for side = -1, 1, 2 do
			-- each column hinges on the one before it, so the beat rolls out to the tip
			local joint = CF(side * 0.3, 0.7, 0.85) * ANG(0, side * -0.12, side * (0.1 + 0.2 * sin(t * 2.4)))
			for _, w in cols do
				if w.side == side then
					local c = w.c
					joint = joint * ANG(0, side * (-0.02 + 0.05 * sin(t * 2.4 - c * 0.4)), side * (0.015 + 0.07 * sin(t * 2.4 - c * 0.45))) * CF(side * 0.72, 0, 0)
					local len, up = length[c], rise[c]
					k.put(w.web, joint * CF(0, up - len / 2, 0))
					k.put(w.vein, joint * CF(0, up - len / 2, 0))
					k.put(w.top, joint * CF(0, up + 0.05, 0))
					k.put(w.tip, joint * CF(0, up - len, 0))
					if w.spot then
						k.put(w.spot, joint * CF(0, up - len * 0.4, 0) * ANG(0, 0, pi / 4))
						k.put(w.core, joint * CF(0, up - len * 0.4, 0) * ANG(0, 0, pi / 4))
					end
				end
			end
		end
		local cf = CF(0, -0.6, 0.8) * ANG(-0.5, 0, 0)
		for i = 1, #tail do
			cf = cf * ANG(0.05 + 0.03 * sin(t * 2.4 - i * 0.4), sin(t * 2 - i * 0.5) * 0.12, 0) * CF(0, 0, 0.44)
			k.put(tail[i], cf)
		end
		motes(t)
	end
end

-- Kraken's Grasp: tentacles curl up out of a dark pool under your feet
function Build.Kraken(k)
	local ARMS, SEGS = if k.low then 5 else 7, 11
	local arms = {}
	for a = 1, ARMS do
		local arm = {}
		for s = 1, SEGS do
			local w = 1.05 * (1 - (s - 1) / SEGS * 0.82)
			arm[s] = {
				k.add(V3(w, 0.66, w), rgb(64, 22, 116):Lerp(rgb(150, 60, 220), s / SEGS), if s < 9 then "solid" else nil),
				if s % 2 == 1 then k.add(V3(w * 0.55, 0.36, 0.2), rgb(255, 90, 200)) else k.add(V3(w * 1.06, 0.16, w * 1.06), rgb(190, 90, 255)),
				w,
			}
		end
		arms[a] = arm
	end
	local pool = {}
	for i = 1, 16 do
		pool[i] = k.add(V3(1.7, 0.14, 1.2), if i % 2 == 0 then rgb(34, 10, 66) else rgb(150, 50, 235), if i % 2 == 0 then "solid" else nil)
	end
	local eyes = {}
	for side = -1, 1, 2 do
		table.insert(eyes, { k.add(V3(0.9, 0.16, 0.6), rgb(255, 220, 60)), side, 0 })
		table.insert(eyes, { k.add(V3(0.24, 0.2, 0.62), rgb(20, 6, 40), "solid"), side, 0.02 })
	end
	local motes = k.motes(18, 0.3, { rgb(90, 30, 160), rgb(200, 90, 255), rgb(255, 110, 215) }, 2, function(life, seed)
		local a = seed * TAU - life * 1.4
		return CF(cos(a) * (1.8 + seed * 2.2), -3 + life * 6.5, sin(a) * (1.8 + seed * 2.2))
	end)
	return function(t)
		for a, arm in arms do
			local dir = a / ARMS * TAU + sin(t * 0.4) * 0.25
			-- up out of the pool, leaning out, then the tips curl over
			local cf = CF(cos(dir) * 2.7, -3.1, sin(dir) * 2.7) * ANG(0, -dir - pi / 2, 0) * ANG(-0.3, 0, 0)
			for s, seg in arm do
				local bend = -0.03 + (s / SEGS) ^ 2 * 0.62 * sin(t * 0.9 + a * 2) + sin(t * 2 + a * 1.7 - s * 0.5) * 0.1
				cf = cf * CF(0, 0.3, 0) * ANG(bend, 0, sin(t * 1.4 + a - s * 0.4) * 0.09) * CF(0, 0.3, 0)
				k.put(seg[1], cf)
				k.put(seg[2], if s % 2 == 1 then cf * CF(0, 0, -seg[3] / 2 - 0.04) else cf)
			end
		end
		for i, p in pool do
			local d = i / #pool * TAU - t * (if i % 2 == 0 then 0.5 else -0.35)
			local r = if i % 2 == 0 then 1.6 else 3.3
			k.put(p, CF(cos(d) * r, -2.96 + (i % 2) * 0.03, sin(d) * r) * ANG(0, -d + 0.4, 0))
		end
		local blink = if t % 4 < 0.16 then 0.1 else 1
		for _, e in eyes do
			k.grow(e[1], blink)
			k.put(e[1], CF(e[2] * 0.95 + (if e[3] > 0 then sin(t * 0.8) * 0.22 else 0), -2.84 + e[3], -2.3) * ANG(0, e[2] * 0.35, 0))
		end
		motes(t)
	end
end

-- Galaxy Drift: a tilted spiral of stars, with planets going round
function Build.Galaxy(k)
	local stars = {}
	local n = if k.low then 34 else 64
	local colors = { rgb(255, 160, 240), rgb(150, 130, 255), rgb(100, 230, 255), rgb(255, 245, 210) }
	for i = 1, n do
		local f = i / n
		local s = 0.5 - f * 0.22
		stars[i] = { i = k.add(V3(s, s, s), colors[i % 4 + 1]), arm = i % 2 * pi, f = f, wob = (i * 7 % 10) / 10 }
	end
	local big = k.add(V3(1.8, 1.8, 1.8), rgb(255, 150, 90), "solid", Enum.PartType.Ball)
	local ring = k.add(V3(0.12, 3.5, 3.5), rgb(255, 205, 110), nil, Enum.PartType.Cylinder)
	local sea = k.add(V3(1.3, 1.3, 1.3), rgb(60, 170, 255), nil, Enum.PartType.Ball)
	local moon = k.add(V3(0.45, 0.45, 0.45), rgb(235, 235, 245), nil, Enum.PartType.Ball)
	local pink = k.add(V3(0.95, 0.95, 0.95), rgb(255, 100, 200), nil, Enum.PartType.Ball)
	local comet = {}
	for i = 1, 10 do
		local s = 0.62 - i * 0.05
		comet[i] = k.add(V3(s, s, s), rgb(255, 255, 255):Lerp(rgb(110, 150, 255), i / 10))
	end
	local tilt = ANG(0.38, 0, 0.22)
	return function(t)
		for _, s in stars do
			local r = 1.8 + s.f * 3.4
			local a = s.arm + s.f * 3.6 + t * (1.5 - s.f * 0.5)
			k.put(s.i, tilt * CF(cos(a) * r, sin(t * 2 + s.wob * TAU) * 0.16, sin(a) * r) * ANG(t, a, 0))
		end
		local a1, a2, a3 = t * 0.7, t * 1.05 + 2, -t * 1.3 + 4
		local home = CF(cos(a1) * 4.6, 2.3 + sin(t) * 0.3, sin(a1) * 4.6)
		k.put(big, home)
		k.put(ring, home * ANG(0.3, 0, pi / 2 - 0.45))
		local blue = CF(cos(a2) * 4, -1.2, sin(a2) * 4)
		k.put(sea, blue)
		k.put(moon, blue * CF(cos(t * 4) * 1.2, 0.2, sin(t * 4) * 1.2))
		k.put(pink, CF(cos(a3) * 3.1, 4.1, sin(a3) * 3.1))
		for i, p in comet do
			local c = t * 2.4 - i * 0.13
			k.put(p, ANG(0.9, 0.4, 0) * CF(cos(c) * 5, 0, sin(c) * 5))
		end
	end
end

-- Treasure King: a crown over your head and gold coins that never stop pouring round
function Build.Treasure(k)
	local gold, pale = rgb(255, 196, 50), rgb(255, 238, 150)
	local coins = {}
	local n = if k.low then 9 else 16
	for i = 1, n do
		coins[i] = { k.add(V3(0.2, 1.3, 1.3), gold, nil, Enum.PartType.Cylinder), k.add(V3(0.26, 0.6, 0.6), pale) }
	end
	local crown = {}
	for i = 1, 8 do
		local a = i / 8 * TAU
		local turn = ANG(0, -a, 0)
		table.insert(crown, { k.add(V3(0.4, 0.75, 1.32), gold), turn * CF(1.5, 0, 0) })
		if i % 2 == 0 then
			table.insert(crown, { k.add(V3(0.38, 1.2, 0.66), gold), turn * CF(1.5, 0.85, 0) })
			table.insert(crown, { k.add(V3(0.55, 0.55, 0.55), if i % 4 == 0 then rgb(255, 70, 100) else rgb(80, 200, 255)), turn * CF(1.5, 1.6, 0) * ANG(pi / 4, 0, pi / 4) })
		end
	end
	local motes = k.motes(26, 0.26, { pale, gold, rgb(255, 255, 255) }, 1.6, function(life, seed, i)
		local a = seed * TAU * 3 + i
		return CF(cos(a) * (1.6 + seed * 2.6), 5 - life * 7.8, sin(a) * (1.6 + seed * 2.6))
	end)
	return function(t)
		for i, c in coins do
			local f = i / n
			local a = t * 1.7 + f * TAU * 2
			local y = -2.4 + ((f + t * 0.12) % 1) * 6
			local r = 3.4 + sin(f * TAU + t) * 0.4
			local cf = CF(cos(a) * r, y, sin(a) * r) * ANG(0, t * 3 + i, 0)
			k.put(c[1], cf)
			k.put(c[2], cf * ANG(pi / 4, 0, 0))
		end
		local top = CF(0, 4.7 + sin(t * 1.8) * 0.22, 0) * ANG(sin(t) * 0.08, t * 0.8, 0)
		for _, c in crown do
			k.put(c[1], top * c[2])
		end
		motes(t)
	end
end

-- Storm Caller: your own thundercloud, with rain and lightning
function Build.Storm(k)
	local lumps = {}
	local shape = { { 0, 0, 0, 3.6, 1.5, 3 }, { 2.2, -0.1, 0.3, 2.3, 1.15, 2.3 }, { -2.2, -0.05, -0.2, 2.4, 1.2, 2.2 }, { 0.8, 0.95, 0.1, 2.3, 1.2, 2 }, { -0.9, 0.8, 0.4, 1.9, 1.1, 1.8 }, { 0.5, -0.1, 1.6, 2.2, 1, 1.4 }, { -0.5, -0.15, -1.6, 2.4, 1, 1.4 } }
	for i, s in shape do
		lumps[i] = { k.add(V3(s[4], s[5], s[6]), rgb(58, 66, 104):Lerp(rgb(120, 132, 180), if i == 4 or i == 5 then 0.7 else (i % 3) * 0.15), "solid"), V3(s[1], s[2], s[3]), i }
	end
	local under = k.add(V3(3.8, 0.2, 2.8), rgb(80, 190, 255))
	-- each bolt keeps one path for a while; it is drawn as straight pieces between random points
	local bolts = {}
	for b = 1, if k.low then 1 else 2 do
		local segs = {}
		for s = 1, 6 do
			segs[s] = k.add(V3(0.34, 1.75, 0.34), if b == 1 then rgb(255, 240, 130) else rgb(110, 205, 255))
		end
		bolts[b] = { segs = segs, seq = -1, points = {} }
	end
	local arcs = {}
	for i = 1, 8 do
		arcs[i] = k.add(V3(0.2, 0.2, 1.5), if i % 2 == 0 then rgb(90, 200, 255) else rgb(255, 240, 130))
	end
	local rng = Random.new()
	local rain = k.motes(28, 0.24, { rgb(80, 170, 255), rgb(170, 225, 255) }, 0.9, function(life, seed, i)
		local a = i * 2.4
		return CF(cos(a) * (0.6 + seed * 2.8), 4.8 - life * 7.6, sin(a) * (0.6 + seed * 2.2))
	end)
	return function(t)
		for _, l in lumps do
			k.put(l[1], CF(l[2] + V3(sin(t * 0.8 + l[3]) * 0.1, 5.9 + sin(t * 1.4 + l[3]) * 0.15, 0)))
		end
		k.put(under, CF(0, 5.05, 0))
		for b, bolt in bolts do
			-- a new strike about every 1.4 s, held long enough that it glows instead of flickering
			local clock = t / 1.4 + b * 0.5
			local seq, f = floor(clock), clock % 1
			if seq ~= bolt.seq then
				bolt.seq = seq
				local a = rng:NextNumber(0, TAU)
				for s = 0, 6 do
					local spread = s / 6 * 3.6
					bolt.points[s] = V3(cos(a) * spread + rng:NextNumber(-0.7, 0.7), 5.1 - s / 6 * 8.1, sin(a) * spread + rng:NextNumber(-0.7, 0.7))
				end
			end
			for s, i in bolt.segs do
				if f < 0.55 then
					local from, to = bolt.points[s - 1], bolt.points[s]
					k.put(i, CFrame.lookAt((from + to) / 2, to) * ANG(pi / 2, 0, 0))
					k.grow(i, 1 - f * 1.3)
				else
					k.put(i, AWAY)
				end
			end
		end
		for i, a in arcs do
			local d = i / #arcs * TAU + t * 2.2
			k.put(a, CF(cos(d) * 3.1, -1.6 + sin(t * 5 + i * 2.1) * 1, sin(d) * 3.1) * ANG(sin(t * 9 + i) * 0.9, -d, 0))
		end
		rain(t)
	end
end

-- Jelly Rave: glowing jellyfish dance round you, changing colour
function Build.Jelly(k)
	local jellies = {}
	local n = if k.low then 3 else 5
	for j = 1, n do
		local arms = {}
		for a = 1, 4 do
			arms[a] = { k.add(V3(0.24, 0.8, 0.24), rgb(255, 255, 255)), k.add(V3(0.18, 0.8, 0.18), rgb(255, 255, 255)) }
		end
		jellies[j] = { dome = k.add(V3(1.9, 0.8, 1.9), rgb(255, 120, 220)), cap = k.add(V3(1.3, 0.55, 1.3), rgb(255, 255, 255)), rim = k.add(V3(2.15, 0.24, 2.15), rgb(255, 255, 255)), arms = arms }
	end
	local motes = k.motes(22, 0.28, { rgb(120, 255, 230), rgb(255, 130, 220), rgb(255, 235, 110) }, 2.4, function(life, seed, i)
		local a = i * 2.4 + sin(life * 5 + i) * 0.3
		return CF(cos(a) * (1.8 + seed * 2), -3 + life * 6.5, sin(a) * (1.8 + seed * 2))
	end)
	local painted = -1
	return function(t)
		local paint = floor(t * 8)
		local repaint = paint ~= painted
		painted = paint
		for j, jelly in jellies do
			local a = j / n * TAU + t * 0.75
			local beat = sin(t * 3.4 + j * 1.3)
			local cf = CF(cos(a) * 4.1, 1.3 + sin(t * 1.3 + j * 2) * 1.8 + beat * 0.3, sin(a) * 4.1) * ANG(0, -a, 0) * ANG(0, 0, -0.2)
			k.put(jelly.dome, cf)
			k.put(jelly.cap, cf * CF(0, 0.6 + beat * 0.08, 0))
			k.put(jelly.rim, cf * CF(0, -0.44 - beat * 0.1, 0))
			if repaint then
				local hue = (j / n + t * 0.12) % 1
				k.parts[jelly.dome].Color = Color3.fromHSV(hue, 0.85, 0.9)
				k.parts[jelly.cap].Color = Color3.fromHSV(hue, 0.6, 1)
				k.parts[jelly.rim].Color = Color3.fromHSV((hue + 0.12) % 1, 0.85, 0.9)
			end
			for i, arm in jelly.arms do
				local side = cf * ANG(0, i / 4 * TAU + pi / 4, 0) * CF(0.66, -0.55, 0) * ANG(0, 0, 0.12 + sin(t * 3.4 + j * 1.3 - 0.8) * 0.22)
				k.put(arm[1], side * CF(0, -0.42, 0))
				k.put(arm[2], side * CF(0, -0.8, 0) * ANG(0, 0, sin(t * 3.4 + j * 1.3 - 1.7) * 0.35) * CF(0, -0.4, 0))
				if repaint then
					local c = Color3.fromHSV((j / n + t * 0.12 + 0.5) % 1, 0.7, 0.95)
					k.parts[arm[1]].Color = c
					k.parts[arm[2]].Color = c
				end
			end
		end
		motes(t)
	end
end

-- Magma Core: a ring of fire with cracked lava rocks flying round it
function Build.Magma(k)
	local rocks, flames = {}, {}
	local n = if k.low then 5 else 7
	local basalt = rgb(62, 34, 40)
	for i = 1, n do
		local s = 0.8 + (i * 5 % 4) * 0.16
		-- chunky rock: three boxes at angles, with a hot core showing between them
		rocks[i] = {
			{ k.add(V3(s, s * 0.8, s * 0.9), basalt, "solid"), CF(0, 0, 0) },
			{ k.add(V3(s * 0.7, s * 0.7, s * 0.8), rgb(84, 46, 48), "solid"), CF(s * 0.34, s * 0.3, 0.1) * ANG(0.4, 0.5, 0.2) },
			{ k.add(V3(s * 0.6, s * 0.6, s * 0.7), rgb(44, 26, 34), "solid"), CF(-s * 0.36, -s * 0.2, -0.1) * ANG(0.2, 0.9, 0.5) },
			{ k.add(V3(s * 0.94, s * 0.94, s * 0.94), rgb(255, 96, 20)), CF(0, 0.04, 0) * ANG(0.6, 0.6, 0.3) },
		}
	end
	for i = 1, if k.low then 8 else 14 do
		flames[i] = { k.add(V3(1.05, 1.1, 1.05), rgb(235, 40, 16)), k.add(V3(0.8, 1.1, 0.8), rgb(255, 104, 20)), k.add(V3(0.52, 1, 0.52), rgb(255, 176, 40)), k.add(V3(0.26, 0.6, 0.26), rgb(255, 236, 130)) }
	end
	local cracks = {}
	for i = 1, 12 do
		cracks[i] = k.add(V3(1.5, 0.12, 0.26), if i % 2 == 0 then rgb(255, 90, 20) else rgb(255, 180, 50))
	end
	local embers = k.motes(26, 0.26, { rgb(255, 190, 60), rgb(255, 100, 24), rgb(255, 50, 24) }, 1.7, function(life, seed, i)
		local a = i * 2.4 + life * 1.6
		local r = 3 - life * 1.3 + seed
		return CF(cos(a) * r, -2.7 + life * 8.5, sin(a) * r)
	end)
	return function(t)
		for i, f in flames do
			local a = i / #flames * TAU - t * 0.3
			local h = 0.75 + 0.45 * sin(t * 4.6 + i * 2.3) + 0.3 * sin(t * 7.7 + i)
			local cf = CF(cos(a) * 3, -2.95, sin(a) * 3) * ANG(0, i * 1.3 + floor(t * 6 + i) * 0.5, 0)
			local sway = sin(t * 4 + i) * 0.14
			k.put(f[1], cf * CF(0, 0.35 + h * 0.15, 0))
			k.put(f[2], cf * CF(sway, 0.9 + h * 0.7, 0))
			k.put(f[3], cf * CF(sway * 2, 1.4 + h * 1.4, 0))
			k.put(f[4], cf * CF(sway * 3, 1.9 + h * 2.1, 0))
		end
		for i, p in cracks do
			local a = i / #cracks * TAU
			k.put(p, CF(cos(a) * (1.2 + (i % 3) * 0.5), -2.95, sin(a) * (1.2 + (i % 3) * 0.5)) * ANG(0, -a + sin(i * 9) * 0.8, 0))
		end
		for i, rock in rocks do
			local a = i / n * TAU + t * 0.95
			local cf = CF(cos(a) * 4, 1.5 + sin(t * 1.6 + i * 1.9) * 1.2, sin(a) * 4) * ANG(t * 0.9 + i, t * 0.6 + i * 2, 0)
			for _, p in rock do
				k.put(p[1], cf * p[2])
			end
		end
		embers(t)
	end
end

-- Frost Tide: a huge snowflake turning under you, ice blades and snow
function Build.Frost(k)
	local ice, white = rgb(140, 220, 255), rgb(240, 252, 255)
	local flake = {}
	for a = 1, 6 do
		local turn = ANG(0, a / 6 * TAU, 0)
		table.insert(flake, { k.add(V3(4.6, 0.16, 0.42), white), turn * CF(2.4, 0, 0) })
		for _, b in { { 2.3, 1.6 }, { 3.5, 1.1 } } do
			for side = -1, 1, 2 do
				table.insert(flake, { k.add(V3(b[2], 0.14, 0.34), ice), turn * CF(b[1], 0, 0) * ANG(0, side * 0.95, 0) * CF(b[2] / 2, 0, 0) })
			end
		end
	end
	local blades = {}
	local n = if k.low then 5 else 8
	for i = 1, n do
		blades[i] = { k.add(V3(0.75, 2.5, 0.75), ice, "ice"), k.add(V3(0.3, 3.1, 0.3), rgb(110, 205, 255)), k.add(V3(0.44, 0.8, 0.44), white) }
	end
	local snow = k.motes(32, 0.27, { white, ice }, 3, function(life, seed, i)
		local a = i * 2.4 + sin(life * 6 + i) * 0.35
		return CF(cos(a) * (1.2 + seed * 3), 4.4 - life * 7.2, sin(a) * (1.2 + seed * 3))
	end)
	return function(t)
		local spin = CF(0, -2.9, 0) * ANG(0, t * 0.6, 0)
		for _, f in flake do
			k.put(f[1], spin * f[2])
		end
		for i, b in blades do
			local a = i / n * TAU - t * 0.9
			local cf = CF(cos(a) * 3.7, 0.6 + sin(t * 1.7 + i * 1.6) * 0.8, sin(a) * 3.7) * ANG(0, -a, -0.3) * ANG(0, t * 1.6 + i, 0)
			k.put(b[1], cf)
			k.put(b[2], cf)
			k.put(b[3], cf * CF(0, 1.7, 0))
		end
		snow(t)
	end
end

-- Coral Bloom: flowers open round your feet and petals spin up
function Build.Bloom(k)
	local flowers = {}
	local n = if k.low then 4 else 7
	local tints = { rgb(255, 80, 150), rgb(255, 150, 200), rgb(255, 120, 90) }
	for i = 1, n do
		local petals = {}
		for p = 1, 5 do
			petals[p] = k.add(V3(1.05, 0.2, 0.74), tints[i % 3 + 1])
		end
		flowers[i] = { mid = k.add(V3(0.6, 0.42, 0.6), rgb(255, 205, 70)), petals = petals }
	end
	local swirl = k.motes(44, 0.36, tints, 3, function(life, seed, i)
		local a = i * 2.4 + life * 5
		local r = 2 + seed * 1.6
		return CF(cos(a) * r, -2.9 + life * 8.4, sin(a) * r)
	end)
	return function(t)
		for i, f in flowers do
			local a = i / n * TAU + t * 0.4
			local open = 0.45 + 0.4 * sin(t * 1.5 + i * 1.8)
			local cf = CF(cos(a) * 3.5, -2.2 + sin(t * 1.8 + i) * 0.3, sin(a) * 3.5) * ANG(0, t + i, 0)
			k.put(f.mid, cf)
			for p, id in f.petals do
				k.put(id, cf * ANG(0, p / 5 * TAU, 0) * ANG(0, 0, 0.75 - open) * CF(0.8, 0, 0))
			end
		end
		swirl(t)
	end
end

function EffectShow.build(id: string, parent: Instance, low: boolean?): any
	local make = Build[id]
	if not make then
		return nil
	end
	local kit = newKit(parent, low == true)
	local step = make(kit)
	local art = {}
	function art.step(t: number, base: CFrame, scale: number)
		if kit.scale == 0 then
			kit.scale = scale -- so the first grow() has a size to work with
			for i, p in kit.parts do
				p.Size = kit.size[i] * scale
			end
		end
		step(t)
		kit.flush(base, scale)
	end
	function art.hide()
		for _, p in kit.parts do
			p.CFrame = AWAY
		end
	end
	function art.destroy()
		for _, p in kit.parts do
			p:Destroy()
		end
	end
	return art
end

---------------------------------------------------------------------------
-- In the world: one show per player who wears a set
---------------------------------------------------------------------------
local folder = Instance.new("Folder")
folder.Name = "EffectSets"
folder.Parent = workspace

type Show = { id: string, art: any, hub: Part, trail: Trail, a0: Attachment, a1: Attachment, sparks: ParticleEmitter, light: PointLight, home: Folder, near: boolean, shown: boolean, born: number }
local shows: { [Player]: Show } = {}
local trying: { id: string, ends: number, onEnd: (() -> ())? }? = nil

local function endShow(who: Player)
	local s = shows[who]
	if s then
		shows[who] = nil
		s.home:Destroy()
	end
end

local function startShow(who: Player, id: string)
	endShow(who)
	local def = EffectSets.Defs[id]
	if not def or not Build[id] then
		return
	end
	local home = Instance.new("Folder")
	home.Name = who.Name
	local hub = Instance.new("Part")
	hub.Name = "Hub"
	hub.Anchored = true
	hub.CanCollide = false
	hub.CanQuery = false
	hub.CanTouch = false
	hub.Transparency = 1
	hub.Size = V3(4, 5, 4)
	hub.CFrame = AWAY
	hub.Parent = home
	local a0, a1 = Instance.new("Attachment"), Instance.new("Attachment")
	a0.Parent, a1.Parent = hub, hub
	local trail = Instance.new("Trail")
	trail.Attachment0, trail.Attachment1 = a0, a1
	trail.Color = EffectSets.trailColor(def)
	trail.LightEmission = 0.8
	trail.LightInfluence = 0
	trail.FaceCamera = true
	trail.Lifetime = 0.9
	trail.MinLength = 0.15
	trail.Transparency = NumberSequence.new(0.15, 1)
	trail.WidthScale = NumberSequence.new(1, 0.15)
	trail.Enabled = false
	trail.Parent = hub
	local sparks = Instance.new("ParticleEmitter")
	sparks.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparks.Color = trail.Color
	sparks.LightEmission = 1
	sparks.LightInfluence = 0
	sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.45), NumberSequenceKeypoint.new(1, 0) })
	sparks.Lifetime = NumberRange.new(0.6, 1.3)
	sparks.Speed = NumberRange.new(0.5, 2)
	sparks.SpreadAngle = Vector2.new(180, 180)
	sparks.Rate = if LOW then 6 else 16
	sparks.Enabled = false
	sparks.Parent = hub
	local light = Instance.new("PointLight")
	light.Color = def.color
	light.Range = 14
	light.Brightness = 1.4
	light.Enabled = false
	light.Parent = hub
	home.Parent = folder
	shows[who] = { id = id, art = EffectShow.build(id, home, LOW), hub = hub, trail = trail, a0 = a0, a1 = a1, sparks = sparks, light = light, home = home, near = false, shown = false, born = os.clock() }
end

-- A ring of pixels thrown out from you, in the set's colours.
local function burst(id: string, base: CFrame, scale: number)
	local def = EffectSets.Defs[id]
	local n = if LOW then 12 else 26
	local bits = {}
	local home = Instance.new("Folder")
	for i = 1, n do
		local p = Instance.new("Part")
		p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
		p.Material = Enum.Material.Neon
		p.Color = def.trail[i % #def.trail + 1]
		local a = i / n * TAU
		bits[i] = { p = p, dir = V3(cos(a), 0.25 + (i % 4) * 0.32, sin(a)), size = 0.35 + (i % 3) * 0.14 }
		p.Size = Vector3.one * bits[i].size * scale
		p.CFrame = base
		p.Parent = home
	end
	home.Parent = folder
	task.spawn(function()
		local t0 = os.clock()
		while true do
			local f = (os.clock() - t0) / 0.8
			if f >= 1 then
				break
			end
			local out = (1 - (1 - f) ^ 3) * 7 * scale
			for i, b in bits do
				b.p.Size = Vector3.one * b.size * scale * math.max(0.1, 1 - f)
				b.p.CFrame = CF(base.Position + b.dir * out - V3(0, f * f * 3 * scale, 0)) * ANG(f * 8 + i, f * 6, 0)
			end
			RunService.PreRender:Wait()
		end
		home:Destroy()
	end)
end

local function wanted(who: Player): string?
	if who == player and trying then
		return trying.id
	end
	local id = who:GetAttribute("Effect")
	return if type(id) == "string" and EffectSets.Defs[id] then id else nil
end

local function boatRoot(who: Player): BasePart?
	if not who:GetAttribute("Boating") then
		return nil
	end
	local boats = workspace:FindFirstChild("Boats")
	local boat = boats and boats:FindFirstChild(who.Name .. "_Boat")
	return boat and boat:FindFirstChild("Root") :: BasePart?
end

-- Where a player's effect stands and how big it is: round them, or round their boat.
local function stand(who: Player): (CFrame?, number)
	local boat = boatRoot(who)
	if boat then
		return boat.CFrame, math.clamp(math.max(boat.Size.X, boat.Size.Z * 0.75) / 0.8 / 5, 1.3, 3.5)
	end
	local char = who.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		return nil, 1
	end
	local up = root.CFrame.Position
	local look = root.CFrame.LookVector
	-- stay upright through flips and dances: the feet stay down
	local flat = V3(look.X, 0, look.Z)
	if flat.Magnitude < 0.05 then
		return CF(up), 1
	end
	return CFrame.lookAt(up, up + flat), 1
end

local function hush(s: Show)
	if s.shown then
		s.shown = false
		s.art.hide()
		s.trail.Enabled = false
		s.sparks.Enabled = false
		s.light.Enabled = false
		s.hub.CFrame = AWAY
	end
end

-- twice a second: who wears what, and which of them are near enough to draw
local function sort()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local list = {}
	for _, who in Players:GetPlayers() do
		local id = wanted(who)
		local s = shows[who]
		if (s and s.id) ~= id then
			if id then
				startShow(who, id)
			else
				endShow(who)
			end
			s = shows[who]
		end
		if s then
			local at = stand(who)
			local dist = if at then (at.Position - cam.CFrame.Position).Magnitude else math.huge
			s.near = false
			if dist < SEE then
				table.insert(list, { s = s, d = if who == player then 0 else dist })
			end
		end
	end
	table.sort(list, function(a, b)
		return a.d < b.d
	end)
	for i = 1, math.min(MOST, #list) do
		list[i].s.near = true
	end
end

local nextSort = 0
RunService.PreRender:Connect(function()
	local now = os.clock()
	if trying and now >= trying.ends then
		EffectShow.stopTry()
	end
	if now >= nextSort then
		nextSort = now + 0.5
		sort()
	end
	local cam = workspace.CurrentCamera
	for who, s in shows do
		local base, scale = stand(who)
		-- in first person your own effect would sit in front of your eyes
		local inside = base and who == player and scale == 1 and (cam.CFrame.Position - base.Position).Magnitude < 2.6
		-- mini-games keep the floor and the marks on it clear: only the trail shows there
		if not s.near or not base or inside then
			hush(s)
			continue
		end
		local inRound = who:GetAttribute("InMiniGame") ~= nil
		if not s.shown then
			s.shown = true
			s.hub.CFrame = base
			s.light.Enabled = not LOW
			s.sparks.Enabled = true
			local w = 0.9 * scale
			s.a0.Position, s.a1.Position = V3(0, w, 0.4 * scale), V3(0, -w, 0.4 * scale)
			s.trail.Enabled = true
			if now - s.born < 1.5 then
				burst(s.id, base, scale)
			end
		end
		s.hub.CFrame = base
		if inRound then
			s.art.hide()
		else
			local t = now - s.born
			s.art.step(if Impact.calm() then t * 0.55 else t, base, scale)
		end
	end
end)

-- An emote sets it off again.
local function watch(who: Player)
	local function character(char: Model)
		char:GetAttributeChangedSignal("Emote"):Connect(function()
			local s = shows[who]
			if s and s.shown and (char:GetAttribute("Emote") or "") ~= "" then
				local base, scale = stand(who)
				if base then
					burst(s.id, base, scale)
				end
			end
		end)
	end
	who.CharacterAdded:Connect(character)
	if who.Character then
		character(who.Character)
	end
end
Players.PlayerAdded:Connect(watch)
for _, who in Players:GetPlayers() do
	watch(who)
end
Players.PlayerRemoving:Connect(endShow)

---------------------------------------------------------------------------
-- Try one on: only on your screen
---------------------------------------------------------------------------
function EffectShow.try(id: string, seconds: number, onEnd: (() -> ())?)
	EffectShow.stopTry()
	endShow(player) -- start fresh even when it is the one you wear, so the burst plays
	trying = { id = id, ends = os.clock() + seconds, onEnd = onEnd }
	nextSort = 0
end

function EffectShow.stopTry()
	local was = trying
	trying = nil
	nextSort = 0
	if was and was.onEnd then
		was.onEnd()
	end
end

return EffectShow
