-- Jelly Drop, the show: candy colours over a deep blue drop. A falling, floating camera.
-- Intro: a dive past all three floors, then QUEEN JELLY rises out of the deep and slams. While
-- you play: the wedge she is after gets glowing edges and she hangs over it until she drops;
-- Jelly Stars turn above the tiles; the last two get their own light. (Rules: Games/Tiles.)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Layout = require(ReplicatedStorage.Shared.MGLayout)

local V = Vector3.new
local rgb = Color3.fromRGB
local PINK, VIOLET, BLUE, STAR, RED = rgb(255, 120, 210), rgb(175, 125, 255), rgb(120, 205, 255), rgb(255, 225, 90), rgb(255, 70, 130)
local T = Layout.tiles
local RIM = T.rings * T.pitch + T.radius
local QUEEN_WIDE = 27 -- studs

local Act = {}

local function sized(fx: any, name: string, cf: CFrame, axis: string, studs: number): (any, number)
	local m = fx.model(name, cf)
	local own = if m.size then (m.size :: any)[axis] else studs
	local k = math.clamp(studs / math.max(own, 0.1), 0.1, 10)
	m.scale(k)
	return m, k
end

-- the way (flat, unit) from somebody to the camera: their front, or the nearest side from where
-- nothing stands in the picture. `eyes` = the camera places to test { out, side, up } from the feet
local function openSide(one: any, eyes: { { number } }): (Vector3, Vector3)
	local face = one.root.CFrame.LookVector * V(1, 0, 1)
	face = if face.Magnitude > 0.05 then face.Unit else V(0, 0, 1)
	local skip = RaycastParams.new()
	skip.FilterType = Enum.RaycastFilterType.Exclude
	skip.FilterDescendantsInstances = { one.char }
	for _, turn in { 0, 30, -30, 60, -60, 95, -95, 130, -130, 180 } do
		local way = CFrame.Angles(0, math.rad(turn), 0):VectorToWorldSpace(face)
		local side = V(-way.Z, 0, way.X)
		local free = true
		for _, e in eyes do
			free = free and workspace:Raycast(one.root.Position, way * (e[1] + 1) + side * e[2] + V(0, e[3] - 3, 0), skip) == nil
		end
		if free then
			return way, side
		end
	end
	return face, V(-face.Z, 0, face.X)
end

-- her tentacles swing (nothing happens on a stand-in without them)
local function sway(queen: any, t: number, spread: number)
	for i = 1, 8 do
		if queen.has("Arm" .. i) then
			queen.pose("Arm" .. i, CFrame.Angles(math.rad(spread + 10 * math.sin(t * 2.4 + i * 0.8)), 0, 0))
		end
	end
end

-- one push of the bell: quick up, slow glide
local function pulse(t: number): number
	local p = (t * 0.8) % 1
	return if p < 0.3 then math.sin(p / 0.3 * math.pi / 2) else math.cos((p - 0.3) / 0.7 * math.pi / 2)
end

local function bubbles(fx: any, centre: Vector3, wide: number, count: number, seconds: number)
	for i = 1, if fx.low then math.ceil(count / 2) else count do
		local a = i * 2.4
		local r = wide * (0.4 + 0.6 * ((i * 5) % 7) / 7)
		local s = 0.8 + (i % 4) * 0.5
		local from = centre + V(math.cos(a) * r, -(i % 5) * 3, math.sin(a) * r)
		local b = fx.part({ Name = "Bubble", Shape = Enum.PartType.Ball, Material = Enum.Material.Glass, Color = if i % 2 == 0 then PINK else BLUE, Transparency = 0.35, Size = V(s, s, s), CFrame = CFrame.new(from), life = seconds + 0.1 })
		fx.tween(b, seconds, { CFrame = CFrame.new(from + V(math.sin(i) * 3, 26 + (i % 3) * 8, math.cos(i) * 3)), Transparency = 1 }, Enum.EasingStyle.Sine)
	end
end

function Act.intro(s: any)
	-- 1. the drop: down past the three floors
	s.mood("candy", 0.3)
	local floors = T.layers
	s.cam(2.1, { path = { s.at(18, 34, 66), s.at(40, 6, 62), s.at(62, -26, 44), s.at(70, -58, 20) }, look = s.at(0, 6, 0), lookTo = s.at(0, floors[2] - 4, 0), fov = 64, fovTo = 80, roll = -6, rollTo = 8, ease = "in" })
	s.sound("whoosh", 0.7, 0.8)
	for i, y in floors do
		-- a wave of light runs over every floor as the camera passes it
		s.after(0.25 + i * 0.4, function()
			s.ring(s.at(0, y, 0), RIM, ({ PINK, VIOLET, BLUE })[i], 0.7)
			s.sound("bubble", 0.5, 1.3 - i * 0.15)
		end)
	end
	if not s.beat(0.45) then
		return
	end
	s.title("JELLY DROP", "3 floors. Don't fall!", PINK, 1.5)
	if not s.beat(1.55) then
		return
	end
	-- 2. out of the deep: the Queen
	s.mood("deep", 0.3)
	local from, over = s.at(26, floors[3] - 60, 26), s.at(18, 24, 18)
	local queen, size = sized(s, "Queen Jelly", CFrame.new(from), "X", QUEEN_WIDE)
	local eye = s.at(0, 0, 0)
	local slamming = false
	s.over(4, function(k)
		if slamming then
			return
		end
		local t = k * 4
		local e = math.min(t / 1.7, 1)
		local p = from:Lerp(over, 1 - (1 - e) ^ 3) + V(0, pulse(t) * 2.5, 0)
		queen.place(CFrame.lookAt(p, V(eye.X, p.Y, eye.Z)))
		sway(queen, t, 14)
	end)
	bubbles(s, s.at(26, floors[3], 26), 14, 18, 1.6)
	s.sound("rumble", 0.7)
	s.cam(1.9, {
		from = s.at(-24, 4, -30),
		to = s.at(-14, 3, -22),
		look = function()
			return queen.at().Position
		end,
		fov = 78,
		fovTo = 62,
		roll = 6,
		rollTo = -2,
		ease = "out",
	})
	if not s.beat(0.9) then
		return
	end
	s.title("QUEEN JELLY", "She slams the glowing side: RUN!", RED, 1.5)
	s.sound("starship", 0.5)
	s.frames(PINK, 2)
	if not s.beat(1) then
		return
	end
	-- 3. the slam
	slamming = true
	local hit = s.at(24, 0, 24)
	local a = queen.at().Position
	s.cam(2, { from = s.at(-6, 9, -20), to = s.at(-10, 15, -30), look = s.at(14, 4, 14), fov = 66, fovTo = 58, roll = -3, rollTo = 0, ease = "snap" })
	s.over(0.28, function(k)
		local p = a:Lerp(hit + V(0, 9, 0), k * k)
		queen.place(CFrame.lookAt(p, V(eye.X, p.Y, eye.Z)))
		queen.scale(size * (1 + 0.12 * k))
		sway(queen, k, 14 + 45 * k)
	end, function()
		s.mood("candy", 0.3)
		s.impact(hit, { size = 2.2, color = PINK, frame = true, sound = "boom" })
		s.kick(-9, 0.5)
		-- loose jelly falls out of the picture
		for i = 1, if s.low then 4 else 8 do
			local at = hit + V(math.cos(i * 0.8) * (5 + i), 0, math.sin(i * 0.8) * (5 + i))
			local bit = s.part({ Shape = Enum.PartType.Cylinder, Material = Enum.Material.Glass, Color = if i % 2 == 0 then PINK else VIOLET, Transparency = 0.15, Size = V(1.2, 7, 7), CFrame = CFrame.new(at) * CFrame.Angles(0, 0, math.pi / 2), life = 1.4 })
			s.tween(bit, 1.3, { CFrame = CFrame.new(at - V(0, 46, 0)) * CFrame.Angles(i, i * 2, 1), Transparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end
	end)
	if not s.beat(0.45) then
		return
	end
	-- a star turns up over your head: the way out
	local star = sized(s, "Jelly Star", CFrame.new(s.at(-3, 6, -6)), "X", 4)
	star.spin(200)
	s.burst(s.at(-3, 6, -6), STAR, 14)
	s.sound("chime", 0.6)
	s.words("Grab a JELLY STAR: it saves you once!", 1.5, STAR)
	s.beat(1.6)
end

function Act.short(s: any)
	s.mood("candy", 0.3)
	s.cam(2.5, { path = { s.at(64, -22, 40), s.at(56, 4, 52), s.at(30, 26, 56) }, look = s.at(0, T.layers[2], 0), lookTo = s.at(0, 0, 0), fov = 76, fovTo = 60, roll = 7, rollTo = 0, ease = "out" })
	for i, y in T.layers do
		s.after((3 - i) * 0.18, function()
			s.ring(s.at(0, y, 0), RIM, ({ PINK, VIOLET, BLUE })[i], 0.6)
		end)
	end
	s.sound("bubble", 0.6)
	if not s.beat(0.35) then
		return
	end
	s.title("JELLY DROP", "Glowing tiles fall: run!", PINK)
	s.beat(2.15)
end

function Act.finale(s: any, info: any)
	local one = nil
	for _, p in s.players do
		if p.player.UserId == info.winner then
			one = p
		end
	end
	s.mood("candy", 0.2)
	if not one or info.won == false then
		-- nobody left: the Queen has the place to herself
		local queen = sized(s, "Queen Jelly", CFrame.new(s.at(0, 12, 0)), "X", QUEEN_WIDE)
		s.orbit(2.4, { at = s.at(0, 10, 0), radius = 52, height = 2, heightTo = 16, a = 10, b = 50, fov = 62 })
		s.over(2.4, function(k)
			queen.place(CFrame.new(s.at(0, 10 + pulse(k * 2.4) * 3, 0)) * CFrame.Angles(0, k, 0))
			sway(queen, k * 2.4, 16)
		end)
		s.title("THE QUEEN WINS!", "Everybody fell through the jelly", PINK)
		s.beat(2.4)
		return
	end
	-- a glide in to the last one standing
	local root = one.root
	local feet = root.Position - V(0, 3, 0)
	local way, side = openSide(one, { { 30, 14, 4 }, { 23, 5, 7 }, { 15, -3, 9 } })
	s.cam(2.4, { path = { feet + way * 30 + V(0, 4, 0) + side * 14, feet + way * 23 + V(0, 7, 0) + side * 5, feet + way * 15 + V(0, 9, 0) - side * 3 }, look = root, fov = 76, fovTo = 48, roll = 8, rollTo = -2, ease = "out" })
	s.spot(one.player)
	bubbles(s, feet - V(0, 4, 0), 9, 16, 1.8)
	s.sound("riser", 0.4)
	if not s.beat(0.6) then
		return
	end
	s.impact(feet, { size = 1.5, color = PINK, frame = true, sound = "jackpot" })
	s.title(string.upper(one.name), info.reason or "Last one standing!", STAR)
	s.confetti({ PINK, VIOLET, BLUE, STAR }, 45)
	for i = 1, 3 do
		local star = sized(s, "Jelly Star", CFrame.new(root.Position), "X", 2.6)
		s.over(1.8, function(k)
			local a = k * 5 + i * math.pi * 2 / 3
			star.place(CFrame.new(root.Position + V(math.cos(a) * 5, 1 + k * 4, math.sin(a) * 5)) * CFrame.Angles(0, a * 2, 0))
		end)
	end
	s.beat(1.8)
end

---------------------------------------------------------------------------
-- while you play
---------------------------------------------------------------------------
type State = { queen: any, size: number, stage: string, stars: { [number]: any }, floor: number, melts: number }
local states: { [any]: State } = setmetatable({}, { __mode = "k" }) :: any
local function stateOf(fx: any): State
	local st = states[fx]
	if not st then
		st = { queen = nil, size = 1, stage = "", stars = {}, floor = 0, melts = 0 }
		states[fx] = st
	end
	return st
end

local function myRoot(): BasePart?
	local c = Players.LocalPlayer.Character
	return c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
end

-- are you on the tiles she is after?
local function inWedge(fx: any, info: any): boolean
	local root = myRoot()
	if not root then
		return false
	end
	local rel = root.Position - fx.at(0, T.layers[info.layer], 0)
	if rel.Y < -2 or rel.Y > 14 then
		return false
	end
	local flat = (rel * V(1, 0, 1)).Magnitude
	local dir = fx.at(math.cos(info.angle), 0, math.sin(info.angle)) - fx.at(0, 0, 0)
	return flat > T.pitch * 1.4 and (rel * V(1, 0, 1)).Unit:Dot(dir) > math.cos(math.rad(36))
end

Act.events = {
	queenwarn = function(fx: any, info: any)
		local st = stateOf(fx)
		local y = T.layers[info.layer]
		local a, secs = info.angle, info.seconds
		if st.queen then
			st.queen.destroy()
		end
		local function out(r: number, h: number): Vector3
			return fx.at(math.cos(a) * r, y + h, math.sin(a) * r)
		end
		-- the top floor she takes from above; under it she comes in from the side
		local far = out(96, if info.layer == 1 then -30 else -50)
		local hover = if info.layer == 1 then out(33, 30) else out(68, 10)
		local queen, size = sized(fx, "Queen Jelly", CFrame.new(far), "X", if info.layer == 1 then QUEEN_WIDE else QUEEN_WIDE * 0.75)
		st.queen, st.size, st.stage = queen, size, "hover"
		local mid = fx.at(0, 0, 0)
		fx.tick(function(_, t)
			if st.queen ~= queen or st.stage ~= "hover" then
				return true
			end
			local e = 1 - (1 - math.min(t / 1.1, 1)) ^ 3
			local p = far:Lerp(hover, e) + V(0, pulse(t) * 2, 0)
			-- she rears back just before the drop
			local late = math.clamp((t - secs + 0.5) / 0.5, 0, 1)
			queen.place(CFrame.lookAt(p + V(0, late * 5, 0), V(mid.X, p.Y + late * 5, mid.Z)))
			sway(queen, t, 12 - 8 * late)
			return t > secs + 3 -- the server went quiet
		end)
		-- the edges of the wedge, pulsing
		local edges = {}
		for _, side in { -1, 1 } do
			local b = a + side * math.pi / 6
			local p0, p1 = fx.at(math.cos(b) * 11, y + 0.5, math.sin(b) * 11), fx.at(math.cos(b) * RIM, y + 0.5, math.sin(b) * RIM)
			table.insert(edges, fx.part({ Name = "WedgeEdge", Material = Enum.Material.Neon, Color = RED, Size = V(0.8, 0.8, (p1 - p0).Magnitude), CFrame = CFrame.lookAt((p0 + p1) / 2, p1), life = secs }))
		end
		if not fx.low then
			table.insert(edges, fx.part({ Name = "WedgeLight", Shape = Enum.PartType.Cylinder, Material = Enum.Material.Neon, Color = RED, Transparency = 0.8, Size = V(34, 20, 20), CFrame = CFrame.new(out(33, 17)) * CFrame.Angles(0, 0, math.pi / 2), life = secs }))
		end
		if not fx.calm then
			fx.tick(function(_, t)
				for i, e in edges do
					e.Transparency = (if i == 3 then 0.8 else 0.2) + 0.15 * math.sin(t * 9)
				end
				return t > secs
			end)
		end
		fx.sound("rumble", 0.5, 1, info.pos)
		if fx.playing then
			if inWedge(fx, info) then
				fx.banner("QUEEN JELLY! RUN AWAY!", RED)
				fx.vignette(RED, 0.8, secs)
				fx.sound("alarm", 0.5)
			else
				fx.banner("QUEEN JELLY IS COMING!", PINK)
			end
			fx.shake(0.25, 1)
		end
	end,
	queenslam = function(fx: any, info: any)
		local st = stateOf(fx)
		st.stage = "slam"
		local queen, size = st.queen, st.size
		local function boom()
			fx.impact(info.pos, { size = 2.3, color = PINK, debris = if fx.low then 12 else 26, frame = fx.playing, sound = "boom" })
			fx.burst(info.pos + V(0, 3, 0), VIOLET, 14)
			fx.kick(-7, 0.45)
			fx.freeze(0.08)
		end
		if not queen then
			boom()
			return
		end
		-- the tiles are already falling: she is down in a blink, then glides off into the deep
		local a = queen.at()
		local down = info.pos + V(0, 7, 0)
		fx.over(0.14, function(k)
			queen.place(CFrame.new(a.Position:Lerp(down, k)) * a.Rotation)
			sway(queen, k, 60 * k)
		end, function()
			boom()
			local away = fx.at(math.cos(info.angle) * 110, T.layers[3] - 70, math.sin(info.angle) * 110)
			fx.over(2.6, function(k)
				local p = down:Lerp(away, k * k) + V(0, pulse(k * 2.6) * 3, 0)
				queen.place(CFrame.new(p) * a.Rotation)
				queen.scale(size * (1 - 0.3 * k))
				sway(queen, k * 2.6, 20)
			end, function()
				queen.destroy()
				if st.queen == queen then
					st.queen = nil
				end
			end)
		end)
	end,
	jellystar = function(fx: any, info: any)
		local st = stateOf(fx)
		local star = sized(fx, "Jelly Star", CFrame.new(info.pos), "X", 3.4)
		st.stars[info.id] = star
		star.spin(110)
		fx.tick(function(_, t)
			star.place(CFrame.new(info.pos + V(0, math.sin(t * 2.5) * 0.5, 0)))
			return st.stars[info.id] ~= star
		end)
		fx.column(info.pos - V(0, 4, 0), STAR, 26, 1.2)
		fx.sound("chime", 0.4, 1.1, info.pos)
		if fx.playing then
			fx.float(info.pos, "JELLY STAR!", STAR)
		end
	end,
	jellystargone = function(fx: any, info: any)
		local st = stateOf(fx)
		local star = st.stars[info.id]
		st.stars[info.id] = nil
		if star then
			star.destroy()
		end
		fx.burst(info.pos, STAR, if info.by ~= 0 then 14 else 5)
		if fx.playing and info.by == Players.LocalPlayer.UserId then
			fx.banner("JELLY STAR! It saves you once!", STAR)
			fx.ring(info.pos - V(0, 3, 0), 9, STAR, 0.5)
			fx.sound("levelUp", 0.5)
			fx.kick(5, 0.35)
		end
	end,
	starsave = function(fx: any, info: any)
		fx.column(info.pos, STAR, 50, 1.2)
		fx.impact(info.pos, { size = 1.3, color = STAR, sound = "bubble" })
		if fx.playing and info.id == Players.LocalPlayer.UserId then
			fx.banner("SAVED BY THE JELLY STAR!", STAR)
			fx.flash(STAR, 0.35, 0.35)
			fx.kick(10, 0.5)
			fx.speedLines(0.4, 0.6)
			fx.sound("reward", 0.6)
		else
			fx.float(info.pos + V(0, 5, 0), info.name .. " was saved!", STAR)
		end
	end,
	jellyfall = function(fx: any, info: any)
		bubbles(fx, info.pos - V(0, 6, 0), 5, 12, 1.4)
		fx.ring(info.pos, 12, BLUE, 0.6)
		fx.sound("splash", 0.6, nil, info.pos)
		if fx.playing and info.id == Players.LocalPlayer.UserId then
			fx.vignette(BLUE, 0.8, 1.2)
			fx.shake(0.4, 0.4)
		elseif fx.playing then
			fx.banner(info.name .. " IS OUT!", BLUE)
		end
	end,
	lasttwo = function(fx: any, info: any)
		for _, id in { info.a, info.b } do
			local p = Players:GetPlayerByUserId(id)
			local c = p and p.Character
			local root = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
			if c and root then
				fx.column(root.Position - V(0, 3, 0), STAR, 60, 1.6)
				local h = Instance.new("Highlight")
				h.Adornee = c
				h.FillTransparency = 1
				h.OutlineColor = STAR
				h.DepthMode = Enum.HighlightDepthMode.Occluded
				h.Parent = fx.folder
			end
		end
		fx.banner("FINAL TWO: " .. info.nameA .. " vs " .. info.nameB, STAR)
		fx.sound("fanfare", 0.5)
		fx.shake(0.3, 0.4)
	end,
	melt = function(fx: any)
		local st = stateOf(fx)
		st.melts += 1
		if fx.playing then
			fx.banner(if st.melts == 1 then "THE EDGE IS MELTING!" else "GET TO THE MIDDLE!", RED)
			fx.vignette(RED, 0.6, 1.2)
			fx.sound("bubble", 0.7, 0.7)
			fx.shake(0.3, 0.7)
		end
		for _, y in T.layers do
			fx.ring(fx.at(0, y, 0), RIM, RED, 0.8)
		end
	end,
}

function Act.update(fx: any, info: any)
	local st = stateOf(fx)
	local floor = info.floor or 0
	if floor > st.floor and st.floor > 0 then
		local root = myRoot()
		if root then
			fx.impact(root.Position - V(0, 3, 0), { size = 0.8, color = if floor == 3 then BLUE else VIOLET, sound = "bubble" })
		end
		if floor == 3 then
			fx.banner("LAST FLOOR! CAREFUL!", RED)
			fx.vignette(BLUE, 0.6, 1.4)
			fx.sound("heartbeat", 0.6)
		else
			fx.banner("MIDDLE FLOOR!", VIOLET)
		end
	end
	if floor > 0 then
		st.floor = floor
	end
end

function Act.stop(fx: any)
	local st = states[fx]
	if st then
		st.stage = "over"
		st.queen = nil
		table.clear(st.stars)
		states[fx] = nil
	end
end

return Act
