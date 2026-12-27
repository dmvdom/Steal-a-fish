-- The rare catch: the film a special fish gets between the egg and the growing reveal.
--   RareCatch.play(show)   Mythic and Secret. show = CatchStage.open(data); yields, returns when over or skipped
--   RareCatch.leap(show)   Legendary: three seconds, one leap out of the water with a slow moment beside it
--                          (only the spare: Legendaries have their own moves in client/CatchMoves)
-- Every Mythic and Secret has a scene of its own (an "act") in client/CatchActs: plain modules that return
-- { [fishName] = act }, written with the tools of client/CatchKit. They are loaded when the first one is
-- needed. A fish without an act, or with one that can't start, gets the film in this file; an act that
-- breaks on the way goes straight to the quiet end, so the reveal always comes.
--
-- The film in this file: one pull on a line of light, a leap over the camera, and time stops: the picture
-- goes grey and the camera walks round the frozen fish. Then straight down from above: the ring lights up
-- while a sign draws itself in the water. On the last mark the colours burst back, the fish races round
-- the ring while the sun comes up and sets, dives, and the sea goes still.
--   * Secret ~14 s, Mythic ~9 s (TIMES). Calm mode: fewer, slower shots, one sunset, no flash or shake.
-- SizeUp starts from there: the fish hidden, you on your spot looking at the camera, no grey, nothing of
-- this left (CatchKit.finish sees to that).
local CatchKit = require(script.Parent.CatchKit)

local RareCatch = {}

type Scene = CatchKit.Scene

local V = Vector3.new
local mix, smooth = CatchKit.mix, CatchKit.smooth

-- seconds of every shot; 0 = left out
local TIMES = {
	Secret = { wide = 1, strain = 0.75, boil = 0.75, leap = 0.75, gasp = 1, eye = 0.75, badge = 0.75, spine = 0.75, above = 2.5, swoop = 0.75, pass = 1, ride = 1.25, dive = 0.55, still = 1.5 },
	Mythic = { wide = 0.9, strain = 0, boil = 0.5, leap = 0.65, gasp = 0.75, eye = 0.6, badge = 0.5, spine = 0, above = 1.75, swoop = 0.6, pass = 0.75, ride = 0, dive = 0.5, still = 1.1 },
}
local CALM_TIMES = {
	Secret = { wide = 2.2, leap = 1.5, look = 2, above = 2.6, race = 3, dive = 0.9, still = 1.6 },
	Mythic = { wide = 1.2, leap = 1.1, look = 1.1, above = 1.8, race = 1.6, dive = 0.8, still = 1.2 },
}

-- the line at the end and the sign, by the fish's world
local WORDS = { "THE WHOLE SEA WENT QUIET...", "THE STARS LINED UP...", "YOU WOKE THE DREAM...", "A LOST LEGEND RETURNS...", "THE GALAXY IS WATCHING..." }
local WORLD_SIGIL = { "trident", "stars", "eye", "dragon", "orbits" }

---------------------------------------------------------------------------
-- The film for a fish without an act
---------------------------------------------------------------------------
-- the picture while you pull: from low over the water up to you
local function hookShot(s: Scene, seconds: number)
	local at, R, top = s.at, s.R, s.top
	local fit = s.fit()
	s.shot(seconds, function(_, k)
		local e = smooth(k)
		local pos = at(mix(-15, -8.5, e), top + mix(5.5, 2.4, e), mix(-19, 3, e) * (if fit > 1.2 then 1.3 else 1))
		return CFrame.lookAt(s.dry(pos), at(0, top + 1.8, R * 0.62)), mix(64, 54, e)
	end)
end

local function film(s: Scene)
	local T = TIMES[s.rarity] or TIMES.Mythic
	local at, R, top = s.at, s.R, s.top
	local secret = s.rarity == "Secret"
	local fit = s.fit()

	-- 1  THE PULL: something enormous is on the line
	s.hook()
	s.darken(T.wide + T.strain + T.boil)
	s.after(0.12, function()
		s.remember(if s.low then {} else { 1.5 })
	end)
	hookShot(s, T.wide)
	s.beats("heartbeat", 2, 0.5, 1, 1, 0.06)
	s.shake(0.25, T.wide + T.strain)
	if not s.beat(T.wide) then
		return
	end
	if T.strain > 0 then
		local head = s.head()
		s.sound("whoosh", 0.5, 0.7)
		s.shot(T.strain, function(t, k)
			local pos = head + V(mix(-3.6, -2.6, k), -1, -mix(5.4, 4, k) * math.min(fit, 1.4))
			return CFrame.lookAt(s.dry(pos), head + V(0, -0.7, 0)) * CFrame.Angles(0, 0, 0.13 + math.sin(t * 31) * 0.012), 44
		end)
		s.sound("heartbeat", 1.3, 1.12)
		if not s.beat(T.strain) then
			return
		end
	end
	-- the water boils
	s.boil(2.8)
	s.sound("bubble", 1, 0.7)
	s.sound("riser", 1, 1.35 / math.max(T.boil * 1.5, 0.9))
	s.shake(0.7, T.boil * 1.6)
	s.shot(T.boil, function(_, k)
		return CFrame.lookAt(at(mix(-5, -3, k), 2.4, -mix(15, 10, k * k) * math.min(fit, 1.5)), at(0, 2 + k, 4)), mix(58, 46, k)
	end)
	for i = 0, 2 do
		s.after(T.boil * (0.1 + i * 0.28), function()
			local a = i * 2.4
			s.splash(at(math.sin(a) * 3.4, 0.6, math.cos(a) * 3.4), 1.6 + i * 0.7)
		end)
	end
	if not s.beat(T.boil) then
		return
	end

	-- 2  THE LEAP: a hit, then right over the lens
	s.letGo()
	s.sound("impact", 1.1)
	s.sound("splash", 1.3, 0.85)
	s.sound(if secret then "roar" else "boom", if secret then 0.8 else 0.9)
	s.flash(nil, 0.7, 0.3)
	s.shake(2.6, 0.7)
	s.wave({ color = s.colors.cool, from = 3, to = 60, seconds = 0.8 })
	s.kick(14, 0.7)
	s.leap(T.leap)
	s.act("shock", 0.25)
	s.splash(s.LEAP_AT, 7)
	s.shot(T.leap, function(_, k)
		local eye = at(-4, 2.4, -R - 7 * fit)
		local aim = at(7, 5, 3):Lerp(s.cf.Position, smooth(k * 1.7))
		return CFrame.lookAt(eye, aim) * CFrame.Angles(0, 0, -0.1 * k), 80 - 6 * k
	end)
	if not s.beat(T.leap) then
		return
	end

	-- 3  TIME STOPS
	s.swim(nil)
	s.grey(1, 0.12)
	local crown = s.splash(s.LEAP_AT, 7, true)
	s.hang(s.cf.Position, s.head())
	s.sound("whoosh", 1, 0.45)
	s.sound("thud", 1, 0.6)
	s.kick(-8, 0.3)
	s.after(0.3, function()
		s.remember(if secret or s.low then { 2.3 } else { 5.2 }) -- you, amazed
	end)
	s.gaspShot(T.gasp)
	if not s.beat(T.gasp) then
		return
	end
	s.sound("heartbeat", 1.5, 0.95)
	s.sound("chime", 0.5, 0.55)
	s.eyeShot(T.eye)
	if not s.beat(T.eye) then
		return
	end
	s.sound("heartbeat", 1.5, 0.95)
	s.sound(if s.spec.name == "Chronosail" then "spinStart" else "thud", 0.9, 0.8)
	s.sideShot(T.badge)
	if not s.beat(T.badge) then
		return
	end
	if T.spine > 0 then
		s.sound("whoosh", 0.9, 0.6)
		s.sound("heartbeat", 1.5, 0.95)
		s.backShot(T.spine)
		if not s.beat(T.spine) then
			return
		end
	end

	-- 4  FROM ABOVE: the ring counts round, the sign draws itself, everything winds up
	s.hover()
	s.sky("night", 0.3)
	s.grey(0.3, 0.35)
	s.sound("impact", 0.6, 0.7)
	s.marks(T.above * 0.72)
	s.draw(T.above * 0.8)
	s.fromAbove(T.above, 0.2)
	s.after(0.48, function()
		s.beats("heartbeat", math.floor(T.above / 0.5), 0.5, 1.1, 1.05, 0.05)
	end)
	s.after(T.above - 1.32, function()
		s.sound("riser", 1.1)
	end)
	if not s.beat(T.above) then
		return
	end

	-- 5  THE BURST: colour, noise and a whole day in seconds
	s.quiet("heartbeat")
	s.flash(nil, 0.85, 0.45)
	s.grey(0, 0.05)
	s.sound("impact", 1.2)
	s.sound("boom", 1)
	s.sound("reveal", 0.9)
	s.sound("fanfare", 1)
	s.shake(3, 0.9)
	s.wave({ color = s.colors.hot, from = 19, to = 110, seconds = 1, width = 3 })
	s.kick(18, 0.8)
	crown.release()
	s.letFall()
	s.haunt(T.swoop + T.pass + T.ride)
	s.resize(s.studs)
	local lens = at(-4, top + 2.4, -R - 6.5 * math.min(fit, 1.8))
	-- it comes past the lens a little before the middle of the second shot
	s.race({ lens = lens, fromMiddle = true, speed = 5, angle = math.pi - 5 * (T.swoop + T.pass * 0.5) })
	s.ribbon(true)
	s.skies(if secret then { { 0, "morning", 0.3 }, { 0.3, "day", 0.7 }, { 1.5, "sunset", 0.7 } } else { { 0, "day", 0.5 }, { 1, "sunset", 0.6 } })
	local high: CFrame = workspace.CurrentCamera.CFrame
	local passCF = CFrame.lookAt(lens, at(1, top + 4.2, 2))
	s.shot(T.swoop, function(_, k)
		local e = smooth(k ^ 0.8)
		return high:Lerp(passCF, e), mix(50, 72, e)
	end)
	if not s.beat(T.swoop) then
		return
	end
	s.shot(T.pass, function(t)
		-- the lens is pulled along a little when it shoots past
		local x = s.C:PointToObjectSpace(s.cf.Position).X
		local near = if math.cos(s.angle) < 0 then 1 else 0
		return passCF * CFrame.Angles(0, -math.clamp(x / R, -1, 1) * 0.16 * near, 0) * CFrame.new(0, 0, -t * 1.5), 72
	end)
	s.after(T.pass * 0.38, function()
		s.sound("whoosh", 1.3, 0.75)
	end)
	s.after(T.pass * 0.5, function()
		s.shake(1.4, 0.35)
	end)
	if not s.beat(T.pass) then
		return
	end
	if T.ride > 0 then
		-- slow motion, side by side from inside the ring
		s.sound("whoosh", 0.8, 0.5)
		s.sound("starship", 0.6, 0.8)
		local wide = if fit > 1.2 then 92 else 76
		s.shot(T.ride, function(t, k)
			s.speed = mix(5, 1.25, smooth(t / 0.22)) + 3 * smooth((k - 0.8) / 0.2)
			local eyeAt = s.round(s.angle + mix(0.75, 0.2, smooth(k)), 3.5, s.cf.Position.Y - s.C.Y + mix(-1.5, 1.5, k))
			return CFrame.lookAt(s.dry(eyeAt), s.cf.Position + s.cf.LookVector * s.length * 0.06) * CFrame.Angles(0, 0, 0.1), wide - 6 * k
		end)
		if not s.beat(T.ride) then
			return
		end
	end

	-- 6  IT DIVES, and the sea goes still
	s.dive(T.dive)
	s.sound("whoosh", 1, 1.1)
	s.shot(T.dive, function(_, k)
		return CFrame.lookAt(at(-6, 7.5, -R - 5 * fit), at(0, mix(13, 3, smooth(k * 1.15)), 0)), 70
	end)
	if not s.beat(T.dive + 0.2) then -- (and the splash falls back)
		return
	end
	s.calmSea(T.still)
	s.beat(T.still)
end

-- Calm mode: the same story in seven slow pictures, one sunset, nothing that flashes or shakes
local function calmFilm(s: Scene)
	local T = CALM_TIMES[s.rarity] or CALM_TIMES.Mythic
	local at, R, top = s.at, s.R, s.top
	local fit = s.fit()

	s.hook()
	s.sky(0.6, T.wide)
	s.shot(T.wide, function(_, k)
		return CFrame.lookAt(s.dry(at(mix(-12, -9.5, k), top + 3.6, mix(-10, -3, k) * (if fit > 1.2 then 1.6 else 1))), at(0, top + 1.8, R * 0.62)), 58
	end)
	if not s.beat(T.wide) then
		return
	end

	s.letGo()
	s.sound("splash", 1, 0.9)
	s.leap(T.leap)
	s.act("shock", 0.4)
	s.splash(s.LEAP_AT, 5)
	s.shot(T.leap, function()
		return CFrame.lookAt(at(-2, 4, -R - 16 * fit), at(0, 9, 0)), 64
	end)
	if not s.beat(T.leap) then
		return
	end

	-- time stops: one slow push along its side
	s.swim(nil)
	s.grey(0.7, 0.6)
	local f = s.parts()
	s.hang(f.mid)
	s.sound("chime", 0.6, 0.6)
	s.shot(T.look, function(_, k)
		return CFrame.lookAt(s.dry(f.mid + f.out * s.length * mix(1.25, 0.95, smooth(k)) * fit), f.mid), 48
	end)
	if not s.beat(T.look) then
		return
	end

	s.hover()
	s.grey(0.3, 0.8)
	s.marks(T.above * 0.75)
	s.draw(T.above * 0.85)
	s.fromAbove(T.above, 0)
	if not s.beat(T.above) then
		return
	end

	s.grey(0, 0.8)
	s.sound("reveal", 0.8)
	s.sound("fanfare", 0.7)
	s.letFall()
	s.resize(s.studs)
	local lens = at(0, 13, -R - 20 * fit)
	s.race({ lens = lens, speed = 1.5, angle = math.pi - 1.5 * T.race * 0.5 })
	s.ribbon(true)
	s.sky("dusk", T.race + T.dive)
	s.shot(T.race, function()
		return CFrame.lookAt(lens, at(0, 3, 0)), 62
	end)
	if not s.beat(T.race) then
		return
	end
	s.dive(T.dive)
	if not s.beat(T.dive + 0.3) then
		return
	end
	s.calmSea(T.still)
	s.beat(T.still)
end

---------------------------------------------------------------------------
-- Legendary: one leap
---------------------------------------------------------------------------
local function leapFilm(s: Scene)
	local at, R, top = s.at, s.R, s.top
	local fit = s.fit(1.6)
	local calm: boolean = s.calm

	-- the line pulls tight
	s.hook({ open = 0.2, sound = false })
	s.boil(2)
	s.sound("heartbeat", 1)
	s.sound("bubble", 0.8, 0.8)
	s.sound("riser", 0.8, 1.9)
	s.shake(0.4, 0.8)
	s.cam(0.7, { from = at(-10, top + 3.4, -4), to = at(-7, top + 2, 4), look = at(0, top + 2, R * 0.65), fov = 60, fovTo = 50 })
	if not s.beat(0.7) then
		return
	end

	-- it bursts out: an arc from the left to the right of the picture
	s.letGo()
	s.act("shock", 0.2)
	s.sound("impact", 0.9)
	s.sound("splash", 1.2, 0.9)
	s.flash(nil, 0.4, 0.25)
	s.shake(1.6, 0.5)
	s.splash(at(9, 0.6, 3), 7)
	s.wave({ from = 3, to = 50, seconds = 0.8 })
	local lens = at(-3, 6, -R - 2)
	local arc = { at(10, -8, 4), at(0, 27, 0), at(-12, -9, -5) }
	local long = if calm then 1.6 else 1.1 -- (on the scene's clock)
	s.swim(function(t)
		local pos, dir = CatchKit.bezier(arc, math.clamp(t / long, 0, 1))
		return s.pose(pos, dir, lens, 0.1), 8, 0
	end)
	s.ribbon(true)
	local back = 30 * (fit - 1) -- (on tall phones it stands behind the ring, higher)
	local wide = at(-3, 3.4 + back * 0.35, 6 - R - back)
	if calm then
		s.shot(long, function()
			return CFrame.lookAt(at(-1, 6 + back * 0.4, 4 - R - back), at(0, 7, 0)), 78
		end)
		if not s.beat(1.45) then
			return
		end
	else
		s.shot(0.4, function(_, k)
			return CFrame.lookAt(wide, at(8, 3, 3):Lerp(s.cf.Position, smooth(k * 1.6))), 72
		end)
		if not s.beat(0.4) then
			return
		end
		-- a slow moment right beside it
		s.slow(0.25, 0.06)
		s.lights(1.2, 1.5, nil, 0.1)
		s.sound("whoosh", 0.9, 0.5)
		s.sound("reveal", 0.7)
		s.puff(s.cf.Position, 40, { color2 = s.paint.main, size = 0.9, speed = 18, reach = s.length * 0.4, pull = 6, life = 1.3 })
		local front = s.kind == "front"
		s.ride(0.75, if front then V(0.3, 0.1, -1.3) else V(0.88, 0.05, 0.05), { to = if front then V(-0.1, 0.2, -1.15) else V(0.74, 0.14, -0.22), fov = 62, fovTo = 56, roll = 0.06 })
		if not s.beat(0.75) then
			return
		end
		s.slow(1, 0.05)
		s.lights(1, 1, nil, 0.3)
		s.shot(0.5, function()
			return CFrame.lookAt(wide, s.dry(s.cf.Position)), 68
		end)
		if not s.beat(0.42) then
			return
		end
	end

	-- and in again
	s.ribbon(false)
	s.splash(at(-10.5, 0.6, -4), if calm then 5 else 8)
	s.sound("splash", 1, 0.8)
	s.sound("thud", 0.8)
	s.shake(1.2, 0.4)
	s.act("stand", 0.4)
	s.wave({ at = at(-10.5, 0.6, -4), from = 2, to = 34, seconds = 0.7 })
	s.cam(0.7, { from = at(-1, 4.4, -R + 7), to = at(0, 5.6, -R + 12), look = at(-7, 3.5, -3), lookTo = at(0, top + 2.5, R), fov = 70, fovTo = 54 })
	s.beat(0.65)
end

---------------------------------------------------------------------------
-- The acts
---------------------------------------------------------------------------
local loaded: { [Instance]: any } = {}

local function actOf(name: string, rarity: string): any?
	local folder = script.Parent:FindFirstChild("CatchActs")
	if not folder then
		return nil
	end
	local list = {}
	for _, m in folder:GetChildren() do
		if m:IsA("ModuleScript") then
			table.insert(list, m)
		end
	end
	-- SecretsA... for a Secret: the likely ones first, so the others are not loaded for nothing
	local function rank(m: Instance): number
		return if m.Name:sub(1, #rarity) == rarity then 0 else 1
	end
	table.sort(list, function(a, b)
		local x, y = rank(a), rank(b)
		return if x ~= y then x < y else a.Name < b.Name
	end)
	for _, m in list do
		if loaded[m] == nil then
			local ok, group = pcall(require, m)
			if not ok or type(group) ~= "table" then
				warn("[RareCatch] " .. m.Name .. ": " .. tostring(group))
				group = {}
			end
			loaded[m] = group
		end
		local act = loaded[m][name]
		if type(act) == "table" and type(act.film) == "function" then
			return act
		end
	end
	return nil
end

local function begin(show: any, opts: any): Scene?
	local ok, s = pcall(CatchKit.begin, show, opts)
	if ok then
		return s
	end
	warn("[RareCatch] " .. tostring(s))
	pcall(function() -- whatever it had built
		show.folder:FindFirstChild("RareCatch"):Destroy()
	end)
	return nil
end

local function run(s: Scene, fn: (Scene) -> ())
	local ok, err = pcall(fn, s)
	if not ok then
		warn("[RareCatch] " .. tostring(s.data.fish) .. ": " .. tostring(err))
	end
	CatchKit.finish(s)
end

function RareCatch.play(show: any)
	if show.skipped or show.closed then
		return
	end
	local data = show.data
	local act = actOf(data.fish, data.rarity)
	local s = if act then begin(show, { act = act }) else nil
	if s and act then
		run(s, function()
			(if s.calm then act.calm or calmFilm else act.film)(s)
			if s.alive() and not s.home then
				s.calmSea(0.9)
				s.beat(0.9)
			end
		end)
		return
	end
	local spec: any = show.fish and CatchKit.specOf(data.fish)
	local world = spec and spec.world or 1
	local secret = data.rarity == "Secret"
	s = begin(show, {
		sigil = if data.fish == "Chronosail" then "clock" elseif secret then WORLD_SIGIL[world] or "trident" else "compass",
		words = if data.fish == "Chronosail" then "TIME STANDS STILL..." elseif secret then WORDS[world] or WORDS[1] else "THE COMPASS FOUND YOU...",
	})
	if s then
		run(s, if s.calm then calmFilm else film)
	end
end

function RareCatch.leap(show: any)
	if show.skipped or show.closed then
		return
	end
	local s = begin(show, { rarity = "Legendary" })
	if s then
		run(s, leapFilm)
	end
end

return RareCatch
