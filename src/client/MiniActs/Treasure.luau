-- Treasure Rush, the show: a bright pirate adventure with a storm rolling in. Wide, sailing camera.
-- Intro: gold rains on the beach, a flight up the wreck past the chest and the gems, then the storm
-- and the Ghost Galleon with a cannon shot into the camera. While you play: a hotter and hotter
-- pick-up streak, and once a round the galleon really sails past. (Rules: Games/Treasure.)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Layout = require(ReplicatedStorage.Shared.MGLayout)

local V = Vector3.new
local rgb = Color3.fromRGB
local GOLD, GEM, GHOST, ORANGE = rgb(255, 215, 80), rgb(120, 230, 255), rgb(130, 255, 215), rgb(255, 150, 60)
local W = Layout.wreck
local SHIP_LONG = 62 -- the galleon, bow to stern
local FLAT = CFrame.Angles(0, 0, math.pi / 2)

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

-- something thrown from a to b in a high curve
local function arc(a: Vector3, b: Vector3, high: number, k: number): Vector3
	return a:Lerp(b, k) + V(0, 4 * high * k * (1 - k), 0)
end

local function coinRain(s: any, centre: Vector3, wide: number, count: number, seconds: number)
	for i = 1, if s.low then math.ceil(count / 2) else count do
		s.after((i - 1) / count * seconds, function()
			local a, r = i * 2.4, wide * math.sqrt(((i * 7) % count) / count)
			local land = centre + V(math.cos(a) * r, 1.2, math.sin(a) * r)
			local coin = sized(s, if i % 5 == 0 then "Big Gem" else "Gold Coin", CFrame.new(land + V(0, 26, 0)), "Y", 2.4)
			coin.spin(300)
			s.over(0.7, function(k)
				-- falls, then one bounce
				local y = if k < 0.7 then 26 * (1 - (k / 0.7) ^ 2) else math.sin((k - 0.7) / 0.3 * math.pi) * 2.4
				coin.place(CFrame.new(land + V(0, y, 0)))
			end)
			if i % 3 == 1 then
				s.sound("coin", 0.3, 0.9 + (i % 4) * 0.1)
			end
		end)
	end
end

-- the galleon between two points; returns the model
local function sail(fx: any, from: Vector3, to: Vector3, seconds: number, long: number): any
	local dir = (to - from).Unit
	local ship = sized(fx, "Ghost Galleon", CFrame.lookAt(from, to), "Z", long)
	ship.fade(1)
	ship.fade(0, 0.9)
	local fading = false
	local wisps = {}
	for i = 1, if fx.low then 5 else 10 do
		wisps[i] = fx.part({ Name = "Mist", Shape = Enum.PartType.Ball, Material = Enum.Material.Neon, Color = GHOST, Transparency = 0.72, Size = V(6, 6, 6) })
	end
	fx.over(seconds, function(k)
		local t = k * seconds
		local at = from:Lerp(to, k) + V(0, math.sin(t * 1.6) * 1.4, 0)
		ship.place(CFrame.lookAt(at, at + dir) * CFrame.Angles(math.sin(t * 1.3) * 0.04, 0, math.sin(t * 0.9) * 0.07))
		for i, w in wisps do
			-- mist rolls along under the hull
			local back = (i / #wisps - 0.5) * long
			local s = 5 + 3 * math.sin(t * 1.5 + i * 2)
			w.Size = V(s, s, s)
			w.CFrame = CFrame.new(at - dir * back + V(math.sin(i * 5 + t) * 5, -2 + math.sin(t + i) * 1.2, math.cos(i * 5 + t) * 5))
		end
		if k > 0.88 and not fading then
			fading = true
			ship.fade(1, seconds * 0.12)
			for _, w in wisps do
				fx.tween(w, seconds * 0.12, { Transparency = 1 })
			end
		end
	end, function()
		ship.destroy()
		for _, w in wisps do
			w:Destroy()
		end
	end)
	return ship
end

function Act.intro(s: any)
	-- 1. low over the sand: it rains gold
	s.mood("gold", 0.4)
	local beach = s.at(16, 0, 38)
	s.cam(2.1, { path = { s.at(48, 2.5, 60), s.at(34, 3.5, 54), s.at(18, 7, 56) }, look = beach + V(0, 2, 0), lookTo = Layout.shipAt(6, 14, 0), fov = 64, fovTo = 56, roll = 4, rollTo = -2, ease = "out" })
	coinRain(s, beach, 13, 16, 1.1)
	if not s.beat(0.7) then
		return
	end
	s.title("TREASURE RUSH", "Grab all the treasure you can!", GOLD, 1.5)
	if not s.beat(1.2) then
		return
	end
	-- 2. up the wreck: a chest on deck, gems at the mast
	local deck = Layout.shipAt(14, W.deckY, 3)
	local chest, size = sized(s, "Treasure Chest", CFrame.lookAt(deck, deck + V(0, 0, 1)), "X", 7)
	s.over(0.35, function(k)
		chest.scale(size * (0.3 + 0.7 * (1 - (1 - k) ^ 3)))
	end)
	s.column(deck, GOLD, 50, 1.8)
	s.impact(deck, { size = 0.9, color = GOLD, sound = "reveal" })
	for i = 1, 3 do
		local gem = sized(s, "Big Gem", CFrame.new(Layout.shipAt(W.mastX + (i - 2) * 3, W.yardY + 2.5, 3)), "Y", 3)
		gem.spin(140)
	end
	s.cam(1.7, { path = { Layout.shipAt(30, W.deckY + 5, 17), Layout.shipAt(26, W.deckY + 11, 21), Layout.shipAt(25, W.yardY + 3, 28) }, look = deck + V(0, 2, 0), lookTo = Layout.shipAt(10, W.deckY + 8, 1), fov = 60, ease = "inout" })
	s.words("Coins 1   Gems 3   Chests 10", 1.7, GOLD)
	if not s.beat(1.7) then
		return
	end
	-- 3. the storm, and the galleon
	s.mood("storm", 0.2)
	s.flash(GHOST, 0.4, 0.4)
	s.sound("thunder", 0.6)
	local a, b = s.at(-62, 2, -108), s.at(34, 2, -98)
	local ship = sail(s, a, b, 4.5, SHIP_LONG)
	s.cam(2.4, {
		from = s.at(30, 7, -52),
		to = s.at(12, 12, -44),
		look = function()
			return ship.at().Position + V(0, 13, 0)
		end,
		fov = 70,
		fovTo = 62,
		roll = -5,
		rollTo = 2,
		ease = "linear",
	})
	s.words("Watch for the GHOST GALLEON!", 2.4, GHOST)
	if not s.beat(1.1) then
		return
	end
	-- her cannon: gold straight at you
	local from = ship.at().Position + V(0, 8, 0)
	local hit = s.at(16, 1, -56)
	local ball = s.part({ Name = "Shot", Shape = Enum.PartType.Ball, Material = Enum.Material.Neon, Color = GOLD, Size = V(3.4, 3.4, 3.4), CFrame = CFrame.new(from) })
	s.burst(from, ORANGE, 14)
	s.sound("boom", 0.6)
	s.over(0.6, function(k)
		ball.CFrame = CFrame.new(arc(from, hit, 12, k))
	end, function()
		ball:Destroy()
		s.impact(hit, { size = 1.4, color = GOLD, frame = true, sound = "slam" })
		coinRain(s, hit, 6, 8, 0.2)
	end)
	s.beat(2)
end

function Act.short(s: any)
	s.mood("gold", 0.3)
	s.cam(2.5, { path = { s.at(44, 9, 56), s.at(28, 16, 62), s.at(6, 25, 66) }, look = Layout.shipAt(4, 11, 0), fov = 66, fovTo = 56, ease = "out" })
	coinRain(s, s.at(20, 0, 38), 13, 10, 0.7)
	if not s.beat(0.3) then
		return
	end
	s.title("TREASURE RUSH", "Don't stop: streaks pay double!", GOLD)
	s.beat(2.2)
end

function Act.finale(s: any, info: any)
	local one = nil
	for _, p in s.players do
		if p.player.UserId == info.winner and info.won ~= false then
			one = p
		end
	end
	local feet = if one then one.root.Position - V(0, 3, 0) else info.pos or Layout.shipAt(20, W.deckY, 0)
	s.mood("gold", 0.2)
	-- up and away: the winner in a rain of gold
	local way, side = s.at(0, 0, 1) - s.at(0, 0, 0), s.at(-1, 0, 0) - s.at(0, 0, 0)
	if one then
		way, side = openSide(one, { { 11, -5, 5 }, { 14, 0, 8 }, { 18, 6, 13 } })
	end
	s.cam(2.4, { path = { feet + way * 11 - side * 5 + V(0, 5, 0), feet + way * 14 + V(0, 8, 0), feet + way * 18 + side * 6 + V(0, 13, 0) }, look = feet + V(0, 3, 0), fov = 62, fovTo = 54, roll = -3, rollTo = 3, ease = "out" })
	coinRain(s, feet, 8, 18, 1)
	if not s.beat(0.35) then
		return
	end
	for i = 1, 4 do
		local at = feet + CFrame.Angles(0, i * math.pi / 2 + 0.6, 0):VectorToWorldSpace(V(0, 0, 5.5))
		local chest, size = sized(s, "Treasure Chest", CFrame.lookAt(at, V(feet.X, at.Y, feet.Z)) * CFrame.Angles(0, math.pi, 0), "X", 4.5)
		s.over(0.3, function(k)
			chest.scale(size * (0.2 + 0.8 * k))
		end)
	end
	s.impact(feet, { size = 1.4, color = GOLD, frame = true, sound = "jackpot" })
	s.column(feet, GOLD, 60, 1.6)
	s.title(if one then string.upper(one.name) else "TIME'S UP!", if one then "richest pirate of the cove!" else "The tide takes the rest", GOLD)
	s.confetti({ GOLD, ORANGE, rgb(255, 255, 255) }, 45)
	s.beat(2.05)
end

---------------------------------------------------------------------------
-- while you play
---------------------------------------------------------------------------
local mults: { [any]: number } = setmetatable({}, { __mode = "k" }) :: any -- the streak level you have

Act.events = {
	collect = function(fx: any, info: any)
		local mult, streak = info.mult or 1, info.streak or 1
		local color = if info.kind == "gem" then GEM else GOLD
		fx.float(info.pos, "+" .. info.points, color)
		-- the coin sound climbs with the streak
		fx.sound("coin", 0.4, 1 + math.min(streak, 16) * 0.03)
		if info.kind == "chest" then
			fx.score("+" .. info.points, GOLD)
			fx.impact(info.pos, { size = 1.2, color = GOLD, frame = true, sound = "bigReward" })
			fx.freeze(0.07)
			fx.kick(7, 0.4)
		else
			fx.burst(info.pos, color, 5)
		end
		local before = mults[fx] or 1
		mults[fx] = mult
		if mult > before then
			fx.combo(mult, if mult >= 3 then "TREASURE FEVER!" else "treasure streak!", if mult >= 3 then ORANGE else GOLD)
			fx.kick(4, 0.3)
			fx.sound("levelUp", 0.4)
			fx.vignette(if mult >= 3 then ORANGE else GOLD, 0.4, 1)
		elseif mult >= 2 then
			fx.combo(mult, streak .. " in a row", if mult >= 3 then ORANGE else GOLD)
		elseif before > 1 then
			fx.combo(0)
		end
	end,
	chest = function(fx: any, info: any)
		fx.ring(info.pos, 10, GOLD, 0.7)
		fx.sound("chime", 0.5, 1, info.pos)
		if fx.playing then
			fx.banner("TREASURE CHEST IN THE HOLD!", GOLD)
		end
	end,
	galleon = function(fx: any, info: any)
		sail(fx, info.from, info.to, info.seconds, SHIP_LONG)
		fx.sound("thunder", 0.5)
		if fx.playing then
			fx.banner("GHOST GALLEON! RUN TO THE GOLD!", GHOST)
			fx.mood("storm", 0.8)
			fx.flash(GHOST, 0.3, 0.4)
			fx.shake(0.35, 0.8)
			fx.after(info.seconds - 1, function()
				fx.mood(nil, 1.2)
			end)
		end
	end,
	goldshot = function(fx: any, info: any)
		local secs = info.seconds or 1.4
		-- golden, not red: this is where you WANT to be
		local spot = fx.part({ Name = "GoldSpot", Shape = Enum.PartType.Cylinder, Material = Enum.Material.Neon, Color = GOLD, Transparency = 0.55, Size = V(0.2, 11, 11), CFrame = CFrame.new(info.pos + V(0, 0.4, 0)) * FLAT, life = secs + 0.1 })
		fx.tween(spot, secs, { Size = V(0.25, 4, 4), Transparency = 0.15 }, Enum.EasingStyle.Linear)
		local beam = fx.part({ Name = "GoldBeam", Shape = Enum.PartType.Cylinder, Material = Enum.Material.Neon, Color = GOLD, Transparency = 0.75, Size = V(40, 1, 1), CFrame = CFrame.new(info.pos + V(0, 20, 0)) * FLAT, life = secs + 0.1 })
		fx.tween(beam, secs, { Transparency = 0.4 })
		local ball = fx.part({ Name = "Shot", Shape = Enum.PartType.Ball, Material = Enum.Material.Neon, Color = GOLD, Size = V(3, 3, 3), CFrame = CFrame.new(info.from) })
		fx.burst(info.from, ORANGE, 8)
		fx.sound("boom", 0.4, 1.1, info.from)
		fx.over(secs, function(k)
			ball.CFrame = CFrame.new(arc(info.from, info.pos, 26, k))
		end, function()
			ball:Destroy()
			fx.impact(info.pos, { size = 1, color = GOLD, debris = if fx.low then 5 else 10, sound = "thud" })
			fx.burst(info.pos + V(0, 1, 0), GOLD, 8)
		end)
	end,
}

function Act.stop(fx: any)
	mults[fx] = nil
end

return Act
