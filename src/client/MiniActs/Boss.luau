-- The show of Boss Lagoon (client/MiniShow runs it, server Games/Boss.luau decides everything):
--   intro   one film per boss: a tease, it surfaces, it roars, its name card (short = the last part)
--   events  what every attack, hit and phase change looks and sounds like while you play. These never
--           take your camera, because someone is always in danger.
--   finale  the final blow in slow motion, the boss flops over, its crown flies to whoever landed the
--           last hit, fireworks; or "it got away" with how close you were
-- The films use a boss of their own (BossMob.actor) and hide the real one, which stands on the same
-- spot in the same pose, so the cut from the film to the fight doesn't show.
local Players = game:GetService("Players")

local BossMob = require(script.Parent.Parent.BossMob)

local rgb = Color3.fromRGB
local V = Vector3.new
local FLAT = CFrame.Angles(0, 0, math.rad(90)) -- a cylinder lying flat like a coin

local BOSS = {
	Clamjaw = { species = "Captain Clamjaw", scale = 1.4, height = 21, color = rgb(255, 140, 60), sub = "The Shipwreck Crab", mood = "danger", angry = "HIS SHELL CRACKED! He's furious!", shot = 34 },
	Matriarch = { species = "The Lantern Matriarch", scale = 1, height = 16, color = rgb(150, 255, 240), sub = "Queen of the Dark Trench", mood = "deep", angry = "LIGHTS OUT! Stay near the jellies!", shot = 32 },
	Tidewyrm = { species = "Old Tidewyrm", scale = 1, height = 26, color = rgb(120, 205, 255), sub = "The Storm Around the Lighthouse", mood = "storm", angry = "IT'S CLIMBING! Ride the bubbles up and ring the top bell!", shot = 42 },
}
local GOLD, WHITE, RED, FOAM = rgb(255, 215, 70), Color3.new(1, 1, 1), rgb(255, 80, 60), rgb(200, 235, 255)
local PARTY = { rgb(255, 215, 70), rgb(255, 110, 90), rgb(110, 225, 255), rgb(255, 255, 255) }

local Act = { events = {} }

---------------------------------------------------------------------------
-- films
---------------------------------------------------------------------------
local actor: BossMob.Actor? = nil -- the film's own boss (one at a time)

local function dropActor()
	if actor then
		actor.destroy()
		actor = nil
	end
	BossMob.release()
end

-- Everything a film needs, measured from the boss: at(right, up, front) with front = the way it looks.
local function stage(s, info, full: number)
	dropActor()
	local def = BOSS[info.boss] or BOSS.Clamjaw
	local seconds = tonumber(info.seconds) or s.seconds or full
	local home = if typeof(info.pos) == "Vector3" then info.pos else s.at(0, 0, 0)
	local face = if typeof(info.face) == "Vector3" and info.face.Magnitude > 0.1 then info.face.Unit else V(1, 0, 0)
	local stand = CFrame.lookAt(home, home + face)
	local pace = seconds / full
	BossMob.hold(seconds + 0.6)
	local a = BossMob.actor(def.species, def.scale, seconds + 1)
	actor = a
	local f = { def = def, stand = stand, pace = pace, a = a, home = home }
	function f.at(right: number, up: number, front: number): Vector3
		return stand * V(right, up, -front)
	end
	-- the boss's own place: studs from home, and a turn in degrees
	function f.spot(right: number, up: number, front: number, turn: number?): CFrame
		return stand * CFrame.new(right, up, -front) * CFrame.Angles(0, math.rad(turn or 0), 0)
	end
	-- which way (right, front) lies from the boss, in s.orbit's degrees
	function f.angle(dir: Vector3): number
		local v = s.zone.arena:VectorToObjectSpace(dir)
		return math.deg(math.atan2(v.X, v.Z))
	end
	function f.beat(t: number): boolean
		return s.beat(t * pace)
	end
	function f.after(t: number, fn: () -> ())
		s.after(t * pace, function()
			if actor == a then -- not once the film is over
				fn()
			end
		end)
	end
	return f
end

-- Runs a film; whatever happens in it, its boss goes and the real one is back. `keep` = the boss stays
-- in the last picture until the next scene (or a second after the film at the latest).
local function film(play: (any, any, any) -> (), full: number, keep: boolean?)
	return function(s, info)
		local f = stage(s, info, full)
		local ok, err = pcall(play, s, info, f)
		if actor == f.a and not (keep and ok) then
			dropActor()
		end
		if not ok then
			error(err, 0) -- MiniShow plays its plain scene instead
		end
	end
end

local function splash(s, pos: Vector3, size: number)
	s.column(pos, FOAM, 26 * size, 0.9)
	s.ring(pos + V(0, 0.6, 0), 24 * size, FOAM, 0.9)
	s.burst(pos + V(0, 3, 0), FOAM, if s.low then 10 else 22)
	s.sound("splash", 1, 0.8)
end

local function nameCard(s, info, f)
	s.title(string.upper(info.bossName or f.def.species), f.def.sub, f.def.color)
end

-- it bursts out of the lagoon and lands on its spot
local function burstOut(s, f, seconds: number, from: number)
	local a = f.a
	a.place(f.spot(0, from, 0))
	a.glide(seconds * 0.62 * f.pace, f.spot(0, if s.calm then 0.5 else 5, 0), "out")
	splash(s, f.home, 1)
	f.after(seconds * 0.62, function()
		a.glide(seconds * 0.38 * f.pace, f.spot(0, 0, 0), "in")
	end)
	f.after(seconds, function()
		s.impact(f.home, { size = 2, color = f.def.color, frame = true, debris = if s.low then 8 else 16, ring = true, sound = "impact" })
	end)
end

local function roar(s, f, up: number)
	s.sound("roar", 1, 1)
	s.shake(0.6, 1)
	s.speedLines(0.7, 0.9)
	for k = 0, 2 do
		f.after(k * 0.22, function()
			s.ring(f.at(0, up, 6), 12 + k * 8, f.def.color, 0.6)
		end)
	end
end

-- Captain Clamjaw: a mast glides round the lagoon like a shark fin. A ship? No, a crab.
local function clamjawIntro(s, info, f)
	local at, a, calm = f.at, f.a, s.calm
	a.play("Walk")
	a.place(f.spot(-13, -18, -5, -90))
	a.glide(2.3 * f.pace, f.spot(9, -18, -5, -90), "linear")
	s.sound("bubble", 0.8, 0.7)
	s.cam(2.2 * f.pace, { from = at(-8, 3.2, 21), to = at(4, 3.6, 21), look = at(-9, 3.5, -5), lookTo = at(6, 4.5, -5), fov = 52, ease = "linear" })
	s.words("Oh! Is that a little ship?", 2 * f.pace, WHITE)
	for k = 0, 3 do
		f.after(0.3 + k * 0.45, function()
			s.burst(at(-15 + k * 6.5, 0.8, -5), FOAM, 5)
		end)
	end
	if not f.beat(2.15) then
		return
	end
	-- it stops, sinks, and the sand starts to shake
	a.glide(0.9 * f.pace, f.spot(0, -27, 0), "both")
	s.cam(1.4 * f.pace, { from = at(3, 2.6, 25), to = at(2, 2.2, 23), look = at(0, 2.5, 0), fov = 50, fovTo = 44 })
	s.words("...ships don't dive.", 1.3 * f.pace, rgb(255, 215, 150))
	s.sound("rumble", 0.7, 1)
	s.shake(0.25, 1.3 * f.pace)
	for k = 0, 2 do
		f.after(k * 0.4, function()
			s.ring(at(0, 0.6, 0), 8 + k * 5, FOAM, 0.8)
		end)
	end
	if not f.beat(1.3) then
		return
	end
	a.play("Idle")
	burstOut(s, f, 0.85, -27)
	s.cam(1.2 * f.pace, { from = at(2, 2.2, 23), to = at(6, if calm then 7 else 4, 33), look = at(0, 6, 0), lookTo = at(0, 13, 0), fov = 56, fovTo = 66, ease = "out" })
	if not f.beat(1.25) then
		return
	end
	-- both claws up
	a.once("Summon", "Idle")
	s.cam(1.5 * f.pace, { from = at(-13, 5, 27), to = at(-9, 6, 22), look = at(0, 11, 4), fov = 62, fovTo = 56, roll = if calm then 0 else -5, rollTo = if calm then 0 else 3 })
	f.after(0.35, function()
		roar(s, f, 9)
	end)
	if not f.beat(1.5) then
		return
	end
	-- the name card: his portholes fire a salute
	a.once("Cannon", "Idle")
	nameCard(s, info, f)
	s.cam(1.8 * f.pace, { from = at(9, 4, f.def.shot - 4), to = at(6, 5, f.def.shot - 7), look = at(0, 12, 0), fov = 58, fovTo = 54 })
	f.after(1.0, function()
		s.sound("boom", 0.7, 1.1)
		for _, side in { -1, 1 } do
			s.burst(at(side * 9, 14, -2), rgb(255, 190, 90), if s.low then 6 else 12)
		end
	end)
	f.beat(1.7)
end

-- The Lantern Matriarch: a pretty light in the dark. Then it has eyes. Then it has teeth.
local function matriarchIntro(s, info, f)
	local at, a, calm = f.at, f.a, s.calm
	a.play("Idle")
	a.only({ "Lure" })
	a.place(f.spot(3, -5, 0, 0))
	a.glide(3.2 * f.pace, f.spot(0, 0, 0), "both")
	s.mood("deep", 0.3)
	s.vignette(rgb(5, 6, 22), 0.75, 3.4 * f.pace)
	s.cam(2.1 * f.pace, { from = at(5, 9, 27), to = at(3, 11, 21), look = function(k: number)
		return a.cf * V(0, 14, -8) + V(0, math.sin(k * 5) * 0.4, 0)
	end, fov = 48, ease = "linear" })
	s.words("Ooh... such a pretty light!", 1.9 * f.pace, f.def.color)
	s.sound("chime", 0.5, 0.8)
	if not f.beat(2.05) then
		return
	end
	-- two eyes open behind it
	a.only({ "Lure", "EyeL", "EyeR", "Eye" })
	s.sound("heartbeat", 1, 1)
	s.words("...why does it have eyes?", 1.3 * f.pace, rgb(255, 245, 150))
	s.cam(1.4 * f.pace, { from = at(1, 11, 24), to = at(0.5, 10.5, 21), look = at(0, 11, -4), fov = 46, fovTo = 42 })
	if not f.beat(1.35) then
		return
	end
	-- the lure blazes: there she is
	a.only(nil)
	a.once("Rage", "Idle")
	s.impact(at(0, 6, 5), { size = 2, color = f.def.color, frame = true, debris = 0, ring = true, sound = "impact" })
	s.ring(at(0, 12, 8), 30, f.def.color, 0.8)
	s.cam(1.7 * f.pace, { from = at(1, if calm then 7 else 5, if calm then 26 else 17), to = at(-6, 5, 29), look = at(0, 8.5, -2), fov = 72, fovTo = 60, ease = "out", roll = if calm then 0 else 4, rollTo = 0 })
	f.after(0.25, function()
		roar(s, f, 8)
	end)
	if not f.beat(1.6) then
		return
	end
	-- CHOMP at the camera, and black (calm: she just swims a round)
	if calm then
		a.play("Swim")
		s.cam(1.2 * f.pace, { from = at(-6, 6, 29), to = at(-9, 8, 28), look = at(0, 9, 0), fov = 58 })
		if not f.beat(1.1) then
			return
		end
		a.play("Idle")
	else
		a.once("Lunge", "Idle")
		a.glide(0.45 * f.pace, f.spot(0, 0, 9), "in")
		s.cam(0.55 * f.pace, { from = at(0, 6, 27), to = at(0, 6, 25), look = at(0, 7, 0), fov = 66, fovTo = 84, ease = "in" })
		if not f.beat(0.5) then
			return
		end
		s.sound("chomp", 1, 0.8)
		s.black(1, 0.04)
		if not f.beat(0.4) then
			s.black(0, 0.1)
			return
		end
		a.place(f.spot(0, 0, 0))
		a.play("Idle")
		s.black(0, 0.2)
	end
	nameCard(s, info, f)
	local front = f.angle(f.stand.LookVector)
	s.orbit(2.1 * f.pace, { at = at(0, 8.5, 0), radius = 30, radiusTo = 27, height = 2, heightTo = 0, a = front - 28, b = front - 8, fov = 58 })
	f.beat(if calm then 1.8 else 2.0)
end

-- Old Tidewyrm: a storm, a lighthouse, and something that coils up round it
local function tidewyrmIntro(s, info, f)
	local at, a, calm = f.at, f.a, s.calm
	local function bolt(right: number, front: number)
		s.beam(at(right, 70, front), at(right * 0.9, 0, front), rgb(255, 250, 205), 0.35, 1.4)
		s.sound("thunder", 0.8, 1)
		if not calm then
			s.flash(rgb(215, 230, 255), 0.35, 0.25)
		end
	end
	s.mood("storm", 0.3)
	a.play("Climb")
	a.place(f.spot(0, -34, 0))
	s.cam(2 * f.pace, { from = at(26, 30, 46), to = at(20, 24, 42), look = at(0, 24, 0), lookTo = at(0, 14, 0), fov = 58 })
	s.words("Who rang the storm bell?", 1.8 * f.pace, WHITE)
	f.after(0.5, function()
		bolt(-34, -26)
	end)
	if not f.beat(1.95) then
		return
	end
	-- coils slide up round the tower; the camera climbs with them
	s.over(2.1 * f.pace, function(k: number)
		if actor == a then
			local left = 1 - k * k * (3 - 2 * k)
			a.place(f.spot(0, -34 * left, 0, (if calm then -120 else -420) * left)) -- it winds itself up the tower
		end
	end)
	s.sound("rumble", 0.9, 1)
	s.shake(0.2, 1.8 * f.pace)
	splash(s, f.home, 0.8)
	local start = f.angle(f.stand.LookVector)
	s.orbit(2.1 * f.pace, { at = at(0, 7, 0), radius = 30, radiusTo = 36, height = 1, heightTo = 9, a = start - (if calm then 35 else 85), b = start - 15, fov = 56, fovTo = 60 })
	s.words("Something is holding the lighthouse...", 1.7 * f.pace, f.def.color)
	f.after(1.3, function()
		bolt(30, -30)
	end)
	if not f.beat(2.1) then
		return
	end
	-- nose to nose, then the roar
	a.once("Roar", "Idle")
	s.cam(1.8 * f.pace, { from = at(-7, 5, 31), to = at(-5, 7, 27), look = at(0, 21, 9), fov = 60, fovTo = 68, roll = if calm then 0 else 6, rollTo = if calm then 0 else -2 })
	f.after(0.8, function()
		roar(s, f, 22)
		bolt(-24, -34)
		s.impact(f.home, { size = 1.6, color = f.def.color, frame = true, debris = 6, ring = true })
	end)
	if not f.beat(1.8) then
		return
	end
	a.once("Storm", "Idle")
	nameCard(s, info, f)
	s.cam(2.1 * f.pace, { from = at(11, 7, f.def.shot), to = at(8, 9, f.def.shot - 4), look = at(0, 17, 0), fov = 60, fovTo = 56 })
	f.after(0.7, function()
		bolt(26, -22)
	end)
	f.beat(1.95)
end

local INTROS = { Clamjaw = clamjawIntro, Matriarch = matriarchIntro, Tidewyrm = tidewyrmIntro }
Act.intro = film(function(s, info, f)
	(INTROS[info.boss] or clamjawIntro)(s, info, f)
end, 8)

-- the short one (everybody has seen the film): out of the water, roar, name
Act.short = film(function(s, info, f)
	local at, a = f.at, f.a
	local top = f.def.height
	burstOut(s, f, 0.6, -top - 6)
	s.cam(0.9, { from = at(5, 4, f.def.shot - 8), to = at(6, 5, f.def.shot - 2), look = at(0, top * 0.35, 0), lookTo = at(0, top * 0.55, 0), fov = 62, ease = "out" })
	if not f.beat(0.8) then
		return
	end
	a.once(if info.boss == "Tidewyrm" then "Roar" elseif info.boss == "Matriarch" then "Rage" else "Summon", "Idle")
	roar(s, f, top * 0.5)
	nameCard(s, info, f)
	s.cam(1.7, { from = at(6, 5, f.def.shot - 2), to = at(4, 6, f.def.shot - 5), look = at(0, top * 0.55, 0), fov = 60, fovTo = 56 })
	f.beat(1.6)
end, 2.5)

---------------------------------------------------------------------------
-- finale
---------------------------------------------------------------------------
local function rootOf(userId: any): BasePart?
	local p = if type(userId) == "number" then Players:GetPlayerByUserId(userId) else nil
	return p and p.Character and p.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function victory(s, info, f)
	local at, a, calm = f.at, f.a, s.calm
	local top = f.def.height
	local high = tonumber(info.high) or 0
	a.angry(true)
	-- 1) the last hit, almost standing still
	a.play(if info.boss == "Clamjaw" then "Dizzy" elseif info.boss == "Tidewyrm" and high > 5 then "HighStunned" else "Stunned")
	a.place(f.spot(0, high, 0))
	a.rate = 0.3
	local hit = at(0, top * 0.45 + high, 6)
	s.impact(hit, { size = 2.4, color = GOLD, frame = true, debris = if s.low then 8 else 18, ring = true, sound = "impact" })
	a.jolt()
	s.freeze(0.1)
	s.cam(1 * f.pace, { from = at(9, top * 0.35 + high, f.def.shot - 10), to = at(7, top * 0.35 + high, f.def.shot - 13), look = at(0, top * 0.45 + high, 0), fov = 52, fovTo = 47, roll = if calm then 0 else -4, rollTo = 0 })
	s.words("THE FINAL BLOW!", 0.95 * f.pace, GOLD)
	if not f.beat(0.9) then
		return
	end
	-- 2) it wobbles, crackles and falls
	a.rate = 1.35 / f.pace
	a.play("Defeat")
	a.glide(1.1 * f.pace, f.spot(0, 0, 0), "in")
	s.cam(1.5 * f.pace, { from = at(-13, 5 + high * 0.5, f.def.shot + 2), to = at(-10, 4.5, f.def.shot - 3), look = at(0, top * 0.5 + high * 0.6, 0), lookTo = at(0, top * 0.3, 0), fov = 58 })
	for k = 0, 2 do
		f.after(0.2 + k * 0.32, function()
			s.burst(at((k - 1) * 5, 5 + k * 3 + high * (1 - k / 3), 5), GOLD, if s.low then 6 else 12)
			s.sound("crack" .. (k + 1), 0.7, 1)
		end)
	end
	f.after(1.15, function()
		a.angry(false)
		s.impact(f.home, { size = 2.6, color = f.def.color, frame = false, debris = if s.low then 10 else 22, ring = true, sound = "boom" })
		splash(s, f.home, 0.9)
	end)
	if not f.beat(1.45) then
		return
	end
	-- 3) its crown pops off and spins above the lagoon
	local crown = s.model("Boss Crown", CFrame.new(at(0, 7, 4)), 1.5)
	local hero = rootOf(info.hero) or rootOf(Players.LocalPlayer.UserId)
	local from, over = at(0, 7, 4), at(0, 17, 9)
	local t0, flying = os.clock(), false
	local lift, fly = 1 * f.pace, 0.7 * f.pace
	s.tick(function() -- (gone with the scene)
		local t = os.clock() - t0
		local pos
		if not flying then
			local k = math.min(1, t / lift)
			pos = from:Lerp(over, 1 - (1 - k) * (1 - k))
		else
			local k = math.min(1, t / fly)
			local goal = if hero and hero.Parent then hero.Position + V(0, 5.2, 0) else over
			pos = over:Lerp(goal, k * k * (3 - 2 * k)) + V(0, math.sin(k * math.pi) * 6, 0)
		end
		crown.place(CFrame.new(pos) * CFrame.Angles(0, (os.clock() % 100) * (if calm then 1.5 else 4), 0))
	end)
	s.mood("gold", 0.4)
	s.sound("reveal", 1, 1)
	s.column(at(0, 0, 4), GOLD, 40, 1.2 * f.pace)
	s.title("BOSS DEFEATED!", (info.bossName or f.def.species) .. " dropped a crown!", GOLD)
	s.confetti(PARTY, if s.low then 25 else 50)
	s.cam(1.3 * f.pace, { from = at(7, 8, f.def.shot - 6), to = at(5, 11, f.def.shot - 9), look = at(0, 9, 3), lookTo = at(0, 14, 7), fov = 56 })
	for k = 0, if s.low then 1 else 3 do
		f.after(0.15 + k * 0.28, function()
			s.fireworks(at(if k % 2 == 0 then 24 else -24, 30 + k * 4, -14), PARTY, if s.low then 1 else 2)
		end)
	end
	if not f.beat(1.3) then
		return
	end
	-- 4) it lands over the head of whoever landed the last hit; the whole team is cheering
	flying, t0 = true, os.clock()
	if hero and hero.Parent then
		local who = Players:GetPlayerByUserId(info.hero or 0)
		s.sound("fanfare", 0.9, 1)
		s.words((if who then who.DisplayName else "Your team") .. (if (info.team or 1) > 1 then " and the whole team did it!" else " did it!"), 1.4 * f.pace, GOLD)
		local look = Vector3.new(hero.Position.X - f.home.X, 0, hero.Position.Z - f.home.Z)
		local a0 = if look.Magnitude > 0.1 then f.angle(look) else 0
		-- from outside, so the beaten boss lies behind them
		s.orbit(1.6 * f.pace, { at = hero.Position + V(0, 2.4, 0), radius = 13, radiusTo = 11, height = 2, heightTo = 3, a = a0 - (if calm then 10 else 28), b = a0 + 8, fov = 56 })
		for _, p in s.players do
			if p.root and p.root.Parent then
				s.burst(p.root.Position + V(0, 4, 0), GOLD, if s.low then 4 else 8)
			end
		end
		f.after(0.7, function()
			if hero.Parent then
				s.ring(hero.Position + V(0, 4.5, 0), 7, GOLD, 0.5)
				s.sound("coin", 0.8, 1)
			end
		end)
	end
	f.beat(1.25)
end

local function escape(s, info, f)
	local at, a, calm = f.at, f.a, s.calm
	local top = f.def.height
	local high = tonumber(info.high) or 0
	local left = tonumber(info.left) or 0
	a.play(if high > 5 then "High" else "Idle")
	a.place(f.spot(0, high, 0))
	s.sound("caught", 0.5, 1)
	s.words(if left > 0 and left <= 6 then string.format("SO CLOSE! Just %d more %s!", left, if left == 1 then "hit" else "hits") else "Time's up!", 1.5, WHITE)
	a.once(if info.boss == "Tidewyrm" then "Roar" else "Summon", if high > 5 then "High" else "Idle")
	s.cam(1.4 * f.pace, { from = at(8, 6 + high * 0.6, f.def.shot - 3), to = at(6, 7 + high * 0.6, f.def.shot - 6), look = at(0, top * 0.5 + high, 0), fov = 58 })
	if not f.beat(1.3) then
		return
	end
	-- it turns round and dives
	a.glide(0.6 * f.pace, f.spot(0, high * 0.4, 0, if calm then 90 else 180), "both")
	s.cam(2.2 * f.pace, { from = at(-11, 6, f.def.shot), to = at(-9, 9, f.def.shot + 3), look = at(0, top * 0.4 + high * 0.4, 0), lookTo = at(0, 3, 0), fov = 60 })
	if not f.beat(0.55) then
		return
	end
	a.glide(0.8 * f.pace, f.spot(0, -top - 12, -4, if calm then 90 else 180), "in")
	f.after(0.35, function()
		splash(s, f.home, 1)
		s.shake(0.3, 0.5)
	end)
	s.title("IT GOT AWAY!", "Next time you'll get it. You still win a gift!", f.def.color)
	f.beat(1.65)
end

local winFilm, loseFilm = film(victory, 5, true), film(escape, 3.6, true)
local ending: any = nil -- what the server said about how it ended ("bossdown" / "bossescape", just before "finale")
function Act.finale(s, info)
	local all = if ending then table.clone(ending) else {}
	for k, v in info do
		all[k] = v
	end
	info = all
	-- near the edge its front may look out over the sky: film it from the arena's side
	local mid = s.at(0, 0, 0)
	if typeof(info.pos) == "Vector3" then
		local inward = V(mid.X - info.pos.X, 0, mid.Z - info.pos.Z)
		if inward.Magnitude > 14 then
			info.face = inward.Unit
		end
		info.pos = V(info.pos.X, mid.Y, info.pos.Z) -- (`high` says how far up the lighthouse it is)
	end
	if info.won then
		winFilm(s, info)
	else
		loseFilm(s, info)
	end
end

---------------------------------------------------------------------------
-- the fight. fx never takes the camera.
---------------------------------------------------------------------------
local E = Act.events
local round = 0 -- counts up at every start and stop, so late timers know they are late
local fight = { id = nil :: string?, angry = false, lastHit = 0 }

local function later(fx, seconds: number, fn: () -> ())
	local mine = round
	fx.after(seconds, function()
		if mine == round then
			fn()
		end
	end)
end

local function say(fx, text: string, color: Color3)
	if fx.playing then
		fx.banner(text, color)
	end
end

-- the light the fight has when nothing special is going on
local function baseMood(fx, seconds: number)
	if fx.playing then
		local def = fight.id and BOSS[fight.id]
		fx.mood(if fight.angry and def then def.mood else nil, seconds)
	end
end

function Act.start(_fx)
	round += 1
	ending = nil
	fight.id, fight.angry, fight.lastHit = nil, false, 0
	dropActor()
end

function Act.stop(fx)
	round += 1
	fight.id, fight.angry = nil, false
	dropActor()
	pcall(fx.mood, nil, 0.4)
end

function E.boss(fx, info)
	fight.id = info.id
	say(fx, info.hint or "Dodge, then hit the glowing weak spot!", GOLD)
	fx.sound("alarm", 0.6, 1)
end

-- A red circle fills up from the middle: when it is full, the hit lands. Same picture for every attack.
local function fill(fx, pos: Vector3, radius: number, seconds: number, color: Color3?)
	local p = fx.part({
		Shape = Enum.PartType.Cylinder,
		Size = V(0.25, 0.6, 0.6),
		CFrame = CFrame.new(pos + V(0, 0.42, 0)) * FLAT,
		Color = color or RED,
		Material = Enum.Material.Neon,
		Transparency = 0.35,
		life = seconds + 0.03,
	})
	fx.tween(p, seconds, { Size = V(0.25, radius * 2, radius * 2) }, Enum.EasingStyle.Linear)
end

-- one flat ring of light: cheap enough for thirty cannonballs at once
local function pop(fx, pos: Vector3, radius: number, color: Color3)
	local p = fx.part({
		Shape = Enum.PartType.Cylinder,
		Size = V(0.3, 2, 2),
		CFrame = CFrame.new(pos + V(0, 0.6, 0)) * FLAT,
		Color = color,
		Material = Enum.Material.Neon,
		Transparency = 0.2,
		life = 0.42,
	})
	fx.tween(p, 0.4, { Size = V(0.3, radius * 2.2, radius * 2.2), Transparency = 1 })
end

function E.warn(fx, info)
	for _, pos in info.targets do
		fill(fx, pos, info.radius or 8, info.delay or 1.3)
	end
	if fx.playing then
		fx.vignette(RED, 0.25, info.delay or 1.3)
	end
	if #info.targets == 1 then
		fx.sound("riser", 0.5, 1)
	end
end

function E.bossslam(fx, info)
	local n = #info.targets
	local radius = info.radius or 9
	if n <= 2 then
		for _, pos in info.targets do
			fx.impact(pos, { size = radius / 5, color = if info.move == "chomp" then BOSS.Matriarch.color else rgb(255, 190, 120), frame = true, debris = if fx.low then 8 else 16, ring = true, sound = if info.move == "chomp" then "chomp" else "impact" })
		end
		fx.kick(5, 0.25)
	else
		-- a volley: every spot gets a ring, a few get the full bang
		local full = if fx.low then 2 else 4
		local color = if info.move == "star" then BOSS.Matriarch.color else rgb(255, 190, 120)
		for i, pos in info.targets do
			if i <= full then
				fx.impact(pos, { size = 1, color = color, debris = if fx.low then 3 else 6, ring = true })
			else
				pop(fx, pos, radius, color)
				if not fx.low or i % 2 == 0 then
					fx.burst(pos + V(0, 1, 0), color, 4)
				end
			end
		end
		fx.sound("boom", 0.8, 1)
		fx.shake(0.35, 0.5)
	end
end

-- something flies in an arc from a to b
local function lob(fx, from: Vector3, to: Vector3, seconds: number, size: number, color: Color3, mat: Enum.Material, up: number)
	local p = fx.part({ Shape = Enum.PartType.Ball, Size = V(size, size, size), CFrame = CFrame.new(from), Color = color, Material = mat, Transparency = 0, life = seconds + 0.03 })
	fx.tween(p, seconds / 2, { CFrame = CFrame.new((from + to) / 2 + V(0, up, 0)) }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	later(fx, seconds / 2, function()
		if not p.Parent then
			return
		end
		fx.tween(p, seconds / 2, { CFrame = CFrame.new(to + V(0, size / 2, 0)) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end)
end

-- Captain Clamjaw -----------------------------------------------------------
function E.cannon(fx, info)
	fx.sound("boom", 0.6, 1.3)
	fx.burst(info.from, rgb(255, 190, 90), if fx.low then 8 else 16)
	fx.ring(info.from, 14, rgb(255, 210, 140), 0.35)
	fx.shake(0.2, 0.3)
	for _, pos in info.targets do
		lob(fx, info.from, pos, info.fall or 0.45, 2.6, rgb(35, 35, 45), Enum.Material.Metal, 14)
	end
end

function E.stuck(fx, info)
	fx.burst(info.pos + V(0, 1, 0), rgb(225, 205, 150), if fx.low then 6 else 14)
end

function E.quake(fx, info)
	say(fx, "CLAW QUAKE! Jump the ring!", RED)
	fx.sound("rumble", 0.5, 1.2)
	fx.shake(0.15, info.delay or 1.3)
end

-- arrows of light along the way it is about to come
local function lane(fx, from: Vector3, to: Vector3, seconds: number, color: Color3)
	local dir = to - from
	if dir.Magnitude < 1 then
		return
	end
	local steps = if fx.low then 3 else 5
	for k = 1, steps do
		later(fx, (k - 1) / steps * seconds * 0.7, function()
			fx.ring(from + dir * (k / (steps + 1)) + V(0, 0.7, 0), 6, color, 0.4)
		end)
	end
end

function E.spin(fx, info)
	say(fx, "IT'S SPINNING! JUMP OVER IT!", rgb(255, 90, 60))
	fx.sound("riser", 0.7, 1)
	if info.from and info.to then
		lane(fx, info.from, info.to, info.delay or 1.2, RED)
	end
	later(fx, info.delay or 1.2, function()
		fx.sound("whoosh", 1, 0.7)
		fx.shake(0.3, 0.9)
		if fx.playing then
			fx.speedLines(0.35, 0.8)
		end
	end)
end

function E.dizzy(fx, info)
	say(fx, "It's dizzy! Hit the barnacles on its back!", GOLD)
	fx.sound("bonk", 0.9, 0.8)
	fx.ring(info.pos + V(0, 1, 0), 14, GOLD, 0.5)
end

-- the Lantern Matriarch ------------------------------------------------------
function E.matpulse(fx, info)
	local glow = BOSS.Matriarch.color
	fx.sound("heartbeat", 1, 0.9)
	fx.beam(info.from, info.mouth, glow, info.delay + info.seconds, 0.6)
	fill(fx, info.mouth, info.radius or 12, info.delay + info.seconds, RED)
	later(fx, info.delay, function()
		fx.sound("riser", 0.6, 0.8)
		if fx.playing then
			fx.vignette(glow, 0.35, info.seconds)
			fx.speedLines(0.3, info.seconds)
		end
	end)
end

function E.lunge(fx, info)
	say(fx, "SHE'S LUNGING! Get out of the red line!", rgb(255, 90, 60))
	fx.sound("riser", 0.6, 1.1)
	if info.from and info.to then
		lane(fx, info.from, info.to, info.delay or 1.1, RED)
	end
	later(fx, info.delay or 1.1, function()
		fx.sound("whoosh", 1, 0.8)
		fx.shake(0.3, 0.5)
		if info.to then
			later(fx, 0.6, function()
				fx.sound("chomp", 0.7, 0.9)
			end)
		end
	end)
end

function E.starfall(fx, info)
	local glow = BOSS.Matriarch.color
	say(fx, "STARFALL! Get off the red circles!", glow)
	fx.sound("chime", 0.8, 1.2)
	fx.burst(info.from, glow, if fx.low then 8 else 18)
	for _, pos in info.targets do
		fill(fx, pos, info.radius or 6, info.delay)
		lob(fx, info.from, pos, info.delay, 2.4, glow, Enum.Material.Neon, 34)
	end
end

function E.lurefed(fx, info)
	local glow = BOSS.Matriarch.color
	fx.sound("chime", 0.9, 1)
	if info.count >= info.need then
		say(fx, info.by .. " fed her lure! STUNNED!", glow)
	else
		say(fx, string.format("%s fed her a jelly! %d / %d: one more to stun her!", info.by, info.count, info.need), glow)
	end
end

function E.matstun(fx, _info)
	fx.sound("bonk", 1, 0.7)
	fx.shake(0.4, 0.6)
	if fx.playing then
		fx.flash(BOSS.Matriarch.color, 0.35, 0.3)
	end
end

-- Old Tidewyrm ----------------------------------------------------------------
function E.roar(fx, info)
	later(fx, info.delay or 0.3, function()
		fx.sound("roar", 0.8, 1)
		fx.shake(0.35, 0.7)
		fx.ring(info.pos, 16, BOSS.Tidewyrm.color, 0.6)
	end)
end

function E.tailsweep(fx, info)
	say(fx, "TAIL SWEEP! Jump over its tail!", rgb(255, 90, 60))
	fx.sound("riser", 0.7, 0.9)
	later(fx, info.delay or 1.3, function()
		fx.sound("whoosh", 1, 0.6)
		fx.shake(0.25, info.seconds or 2.4)
		if info.centre then
			fx.ring(info.centre + V(0, 0.7, 0), info.radius or 41, FOAM, 0.6)
		end
	end)
end

function E.lightwarn(fx, info)
	say(fx, "Lightning! Get out of the glowing puddles!", rgb(255, 240, 90))
	fx.sound("zap", 0.6, 1.2)
	for _, pos in info.targets or {} do
		fill(fx, pos, info.radius or 6.5, info.delay or 1.3, rgb(255, 230, 90))
	end
end

function E.lightning(fx, info)
	fx.sound("thunder", 1, 1.1)
	for i, pos in info.targets do
		local lean = V((i % 3 - 1) * 5, 80, (i % 2) * 6 - 3)
		fx.beam(pos + lean, pos, rgb(255, 250, 200), 0.35, 1.6)
		fx.impact(pos, { size = 1.1, color = rgb(255, 240, 120), frame = i == 1, debris = if fx.low then 3 else 7, ring = true })
	end
	if fx.playing then
		fx.flash(rgb(235, 240, 255), 0.3, 0.2)
	end
end

function E.tidelanes(fx, info)
	say(fx, "TIDAL WAVES! Get between the red lanes!", RED)
	fx.sound("rumble", 0.7, 1.2)
	for _, dir in info.dirs do
		lane(fx, info.centre + dir * info.from, info.centre + dir * (info.from + info.length), info.delay, FOAM)
	end
end

function E.tidecrash(fx, info)
	fx.sound("splash", 1, 0.7)
	fx.shake(0.45, 0.6)
	local steps = if fx.low then 4 else 7
	for _, dir in info.dirs do
		for k = 1, steps do
			local pos = info.centre + dir * (info.from + info.length * (k - 0.5) / steps)
			later(fx, (k - 1) * 0.045, function()
				-- a wall of water stands up and falls
				local rot = CFrame.lookAt(pos, pos + dir)
				local w = fx.part({ Shape = Enum.PartType.Block, Size = V(info.width, 1, 3), CFrame = rot + V(0, 0.5, 0), Color = if k % 2 == 0 then FOAM else rgb(90, 170, 225), Material = Enum.Material.Neon, Transparency = 0.25, life = 0.55 })
				local h = 7 - k * 0.5
				fx.tween(w, 0.16, { Size = V(info.width, h, 4), CFrame = rot + V(0, h / 2, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
				later(fx, 0.2, function()
					if not w.Parent then
						return
					end
					fx.tween(w, 0.3, { Size = V(info.width, 0.4, 6), CFrame = rot + V(0, 0.3, 0), Transparency = 1 })
				end)
			end)
		end
		fx.burst(info.centre + dir * (info.from + info.length * 0.6) + V(0, 3, 0), FOAM, if fx.low then 5 else 12)
	end
end

function E.bell(fx, info)
	say(fx, if info.top then (info.by or "Someone") .. " rang the top bell! STUNNED!" else "DONG! All three bells rang! STUNNED!", GOLD)
	fx.sound("chime", 1, 0.5)
	fx.sound("bonk", 0.8, 0.5)
	fx.shake(0.4, 0.7)
	for k = 0, 2 do
		later(fx, k * 0.18, function()
			fx.ring(info.pos, 18 + k * 12, GOLD, 0.6)
		end)
	end
end

function E.twclimb(fx, info)
	fx.sound("rumble", 0.8, 1)
	fx.shake(0.25, info.seconds or 2.5)
end

-- hits ------------------------------------------------------------------------
function E.stun(fx, info)
	say(fx, info.msg or "It's stuck! Hit the glowing weak spot!", GOLD)
	fx.column(info.pos - V(0, 3, 0), GOLD, 44, info.seconds) -- everyone can see where to go
	fx.ring(info.pos, 10, GOLD, 0.6)
	fx.sound("reveal", 0.7, 1.1)
	if fx.playing then
		fx.mood("gold", 0.25)
		later(fx, info.seconds, function()
			baseMood(fx, 0.5)
		end)
	end
end

function E.bosshit(fx, info)
	local now = os.clock()
	local mine = info.userId == Players.LocalPlayer.UserId
	local def = fight.id and BOSS[fight.id]
	local n = info.combo or 1
	if info.smash then
		-- the combo is full: the team's big hit
		fx.impact(info.pos, { size = 2, color = GOLD, frame = true, debris = if fx.low then 10 else 20, ring = true, sound = "impact" })
		fx.column(info.pos, GOLD, 50, 0.6)
		if fx.playing and not info.kill then
			fx.score("TEAM SMASH!", GOLD)
			fx.kick(8, 0.3)
		end
	elseif now - fight.lastHit > 0.15 then -- twelve players can hit at once: one bang is enough
		fx.impact(info.pos, { size = if mine then 1 else 0.7, color = if def then def.color else GOLD, frame = false, debris = if fx.low then 4 else 8, ring = true, sound = "thud" })
		if mine then
			fx.kick(4, 0.18)
			fx.freeze(0.06)
		end
	end
	fight.lastHit = now
	fx.float(info.pos, if mine then "HIT!" else (info.by or "HIT") .. "!", if mine then GOLD else WHITE)
	if fx.playing and n >= 2 then
		fx.combo(n, if info.smash then "TEAM SMASH!" else "TEAM COMBO", GOLD)
	end
end

function E.phase2(fx, info)
	local def = BOSS[info.id or fight.id or ""]
	local color = if def then def.color else RED
	local up = V(0, if def then def.height * 0.5 else 8, 0)
	local seconds = info.seconds or 2.8
	fight.id, fight.angry = info.id or fight.id, true
	-- you keep your camera: the server lets nobody be hit while it changes
	fx.sound("riser", 0.8, 0.8)
	fx.shake(0.2, seconds * 0.5)
	for k = 0, if fx.low then 2 else 4 do
		later(fx, k * 0.2, function()
			fx.ring(info.pos + V(0, 0.7, 0), 34 - k * 6, color, 0.4)
			fx.burst(info.pos + up, color, 5)
		end)
	end
	later(fx, seconds * 0.42, function()
		fx.impact(info.pos + V(0, 1, 0), { size = 3, color = color, frame = true, debris = if fx.low then 12 else 26, ring = true, sound = "impact" })
		fx.column(info.pos, color, 70, 1)
		fx.ring(info.pos + V(0, 0.7, 0), 60, color, 0.9)
		fx.sound("roar", 0.9, 0.9)
		if fx.playing then
			fx.kick(8, 0.4)
			fx.speedLines(0.6, 0.8)
		end
		baseMood(fx, 0.6)
		say(fx, if def then def.angry else string.upper(info.name) .. " IS ANGRY!", color)
	end)
end

function E.rock(fx, info)
	-- (only the player who was hit gets this)
	fx.banner("Ouch! Back in " .. info.seconds .. "s...", rgb(255, 120, 110))
	fx.sound("bonk", 0.9, 1)
	fx.shake(0.5, 0.5)
	fx.vignette(RED, 0.5, 0.8)
	fx.freeze(0.08)
	if typeof(info.from) == "Vector3" then
		fx.burst(info.from + V(0, 2, 0), rgb(255, 200, 180), 8)
	end
end

function E.lastchance(fx, info)
	say(fx, string.format("%d SECONDS! Give it everything!", info.seconds or 20), RED)
	fx.sound("alarm", 0.7, 1.1)
end

function E.overtime(fx, _info)
	say(fx, "OVERTIME! One last chance!", GOLD)
	fx.sound("alarm", 0.7, 1.3)
end

-- the fight is over: players get the finale film, people watching get fireworks
function E.bossdown(fx, info)
	round += 1 -- no late bangs into the film
	ending = info
	if not fx.playing then
		local pos = info.pos or fx.at(0, 0, 0)
		fx.impact(pos, { size = 2.5, color = GOLD, debris = 14, ring = true, sound = "boom" })
		fx.fireworks(pos + V(0, 40, 0), PARTY, if fx.low then 2 else 4)
		fx.banner((info.bossName or "The boss") .. " is beaten!", GOLD)
	end
end

function E.bossescape(fx, info)
	round += 1
	ending = info
	if not fx.playing then
		local pos = info.pos or fx.at(0, 0, 0)
		fx.column(pos, FOAM, 26, 0.9)
		fx.sound("splash", 0.8, 0.8)
		fx.banner("The boss got away...", rgb(200, 200, 220))
	end
end

return Act
