-- The catch: a short, funny or cool moment for every Common to Legendary fish, between the egg and the
-- growing reveal (client/SizeUp). Mythics and Secrets have whole films instead (client/RareCatch).
--   CatchMoves.play(show, { quick })   show = CatchStage.open(data). Yields; returns when over or skipped.
--                                      true = it played (also when you skipped it), false = it could not
--   CatchMoves.force = "Crab"          the next catches all play this fish's move, or a style by its name
--                                      ("coil"); nil = normal. In Studio the player attribute "CatchMove"
--                                      does the same.
--   CatchMoves.small(name, kind, calm)  a tiny trick for the overlay, when the stage can't open
--   CatchMoves.styles, CatchMoves.fish the lists, for looking and testing
--
-- A STYLE (client/CatchMoveSets/Water, Tricks, You) is one kind of move: { peak, view, look, go }.
--   (room = how much further away the slow close-up stays, for the ones with big props)
--   go(m, p) sets things up and returns fn(k, t) -> CFrame?, speed?, turn? : where the fish is at k = 0..1
--   (nil = not to be seen). m = the tools below, p = the numbers of this fish. m.cue(k, fn) = once, then.
-- A FISH (client/CatchMoveSets/Fish) picks a style and its numbers, and has a voice and little icons
-- that pop off it at the peak. `first` = a move before that one (Legendaries).
--
-- Every move ends the same way (`toss`): the fish shoots up out of the picture, you put your hands up and
-- the camera glides to where SizeUp starts. There it falls out of the sky: one shot, no cut.
--
-- Time: k runs on the scene's own clock, so the slow moment of a Legendary slows everything at once.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local FishPerks = require(ReplicatedStorage.Shared.FishPerks)
local FishSize = require(ReplicatedStorage.Shared.FishSize)
local CatchKit = require(script.Parent.CatchKit)
local Music = require(script.Parent.Music)
local Sets = script.Parent.CatchMoveSets
local Fish = require(Sets.Fish)
local Icons = require(Sets.Icons)

local CatchMoves = {}

local V = Vector3.new
local mix, smooth = CatchKit.mix, CatchKit.smooth
local TAU = math.pi * 2
local UP = Vector3.yAxis

-- seconds of the move and of the toss after it, how many icons
local PLAN: { [string]: any } = {
	Common = { move = 0.64, toss = 0.27, icons = 1 },
	Uncommon = { move = 0.84, toss = 0.27, icons = 2 },
	Rare = { move = 1.3, toss = 0.3, icons = 3 },
	Epic = { move = 1.88, toss = 0.32, icons = 4 },
	Legendary = { move = 3.15, toss = 0.36, icons = 5 },
}
-- another egg waits
local QUICK = { Common = 0.32, Uncommon = 0.32, Rare = 0.32, Epic = 1.1, Legendary = 2.2 }
-- Length of the fish in a move, in studs: by its kind, like in the reveal (FishSize.showStuds: 3.6 to 14),
-- but closer together, so a krill is still easy to see and a whale still fits in the picture.
local SMALLEST, SPREAD = 4.2, 0.74
local function filmStuds(name: string): number
	return math.clamp(SMALLEST * (FishSize.showStuds(name, 1) / 3.6) ^ SPREAD, SMALLEST, 11.5)
end

local SLOW, SLOW_FOR = 0.2, 0.75 -- the slow moment of a Legendary: how slow, how long

CatchMoves.force = nil :: string?
CatchMoves.fish = Fish.List

local styles: { [string]: any } = {}
for _, name in { "Water", "Tricks", "You" } do
	for key, style in require(Sets[name]) :: any do
		styles[key] = style
	end
end
CatchMoves.styles = styles

---------------------------------------------------------------------------
-- Where SizeUp's camera will stand in its first moment, and how long the fish is then (the same sums as
-- in SizeUp.perform)
---------------------------------------------------------------------------
local function landing(show: any): (CFrame, number, number)
	local data, fish = show.data, show.fish
	local ratio = FishSize.clean(data.size) or 1
	local L = FishSize.showStuds(data.fish, if FishSize.tier(ratio).index == 0 then ratio * 0.3 else 0.45)
	local size: Vector3 = fish.size / math.max(fish.size.X, fish.size.Y, fish.size.Z, 0.01)
	local tall, wide, near = size.Y, size.X, size.Z / 2
	if fish.kind == "side" then
		wide, near = size.Z * 0.9 + size.X * 0.4, size.Z * 0.2 + size.X * 0.45
	elseif fish.kind == "top" then
		tall, wide, near = 0.75, 0.9, 0.35
	end
	local cam = workspace.CurrentCamera
	local view = if cam then cam.ViewportSize else Vector2.new(16, 9)
	local aspect = view.X / math.max(view.Y, 1)
	local big = math.clamp(math.log(math.max(L, 7) / 7) / math.log(15), 0, 1)
	local fov = mix(48, 60, big) + (if aspect < 1 then 10 else 0)
	local h = math.tan(math.rad(fov) / 2)
	local floor: number = show.top
	local over, under = floor + 7.5 + tall * L * 0.95, floor + 1.8
	local counter = math.clamp(math.min(view.X / 720, view.Y / 640), 0.35, 1.5) * 146 / math.max(view.Y, 1)
	local high, low = 1 - (counter + (if aspect < 1 then 0.065 else 0.02)) - 0.01, 0.05
	local share = math.clamp(0.58 * math.sqrt(1.78 / aspect), 0.5, 0.84)
	local d = (math.max(wide * L / (2 * h * aspect * share), (over - under) / (2 * h * (high - low)), 9) + near * L * 0.5) * 0.71
	d = math.max(d, near * L + 5)
	local a = math.rad(if show.calm then 0 else -10)
	local spot: Vector3 = show.spot.Position
	local pos = V(spot.X + math.sin(a) * d, floor + 2.2 + d * 0.13, spot.Z - math.cos(a) * d)
	return CFrame.lookAt(pos, V(spot.X, (under + over) / 2 - (high + low - 1) * h * d, spot.Z)), fov, L
end

---------------------------------------------------------------------------
-- The tools of a move
---------------------------------------------------------------------------
local function newTools(s: any, L: number): any
	local show = s.show
	local at = s.at
	local m: any = {
		s = s, show = show, at = at, L = L, T = 1, k = 0, t = 0, long = 1, d = 1, p = {}, cues = {}, undo = {},
		calm = s.calm, low = s.low, kind = s.kind, top = s.top, paint = s.paint, colors = s.colors,
		mix = mix, smooth = smooth, along = CatchKit.along, ease = CatchKit.ease, shade = CatchKit.shade,
		you = at(0, s.top + 0.05, s.R), -- your feet, and your face
		face = at(0, s.top + 4.7, s.R),
		lens = at(0, 5, 8),
	}
	-- half its height, and the middle of it when it stands on the stone
	m.half = L * (if s.kind == "top" then 0.32 else s.shape.Y / 2)
	m.stone = s.top + 0.1 + m.half
	-- how much room it needs in the picture: a round one more than a slim one
	m.see = L * math.clamp(0.6 + 0.6 * s.shape.Y, 0.85, 1.2)

	-- a direction on the stage (x = to the left of the picture)
	function m.go(x: number, y: number, z: number): Vector3
		return s.C:VectorToWorldSpace(V(x, y, z))
	end
	-- 0..1 while k runs from a to b
	function m.seg(k: number, a: number, b: number): number
		return math.clamp((k - a) / math.max(b - a, 1e-3), 0, 1)
	end
	-- whole turns: calm mode never spins more than once
	function m.turns(n: number): number
		return (if m.calm then math.clamp(n, -1, 1) else n) * TAU
	end
	function m.cue(k: number, fn: () -> ())
		table.insert(m.cues, { k = k, fn = fn })
	end
	-- fn runs at the end, also after a skip
	function m.later(fn: () -> ())
		table.insert(m.undo, fn)
	end

	---- how it lies ----
	function m.pose(pos: Vector3, dir: Vector3, bank: number?): CFrame
		return s.pose(pos, dir, m.lens, bank)
	end
	-- its side to the camera, swimming the way of the move (or `way` = -1: back); lift = nose up, radians
	function m.side(pos: Vector3, way: number?, lift: number?): CFrame
		local a = lift or 0
		return m.pose(pos, m.go(-m.d * (way or 1) * math.cos(a), math.sin(a), -0.25))
	end
	-- turned to the camera, so you see its face; much = 1 straight at you, 0 = from the side
	function m.front(pos: Vector3, much: number?): CFrame
		local to = (m.lens - pos) * V(1, 0.3, 1)
		return m.pose(pos, (m.go(-m.d, 0, 0):Lerp(to.Unit, much or 0.7) + V(0, 0.01, 0)).Unit)
	end
	-- turns it where it is: like a top, over its nose, round its nose
	function m.yaw(cf: CFrame, a: number): CFrame
		return CFrame.new(cf.Position) * CFrame.Angles(0, a, 0) * cf.Rotation
	end
	function m.flip(cf: CFrame, a: number): CFrame
		return if m.kind == "front" then cf * CFrame.Angles(0, 0, a) else cf * CFrame.Angles(a, 0, 0)
	end
	function m.roll(cf: CFrame, a: number): CFrame
		return if m.kind == "front" then cf * CFrame.Angles(0, a, 0) else cf * CFrame.Angles(0, 0, a)
	end
	-- follows fn(k) -> Vector3 with its nose
	function m.track(fn: (number) -> Vector3, k: number, bank: number?): CFrame
		local a, b = fn(math.max(k - 0.015, 0)), fn(math.min(k + 0.015, 1))
		local dir = b - a
		return m.pose(fn(k), if dir.Magnitude > 1e-3 then dir.Unit else m.go(-m.d, 0, 0), bank)
	end
	-- a jump: start, top of the bend, end
	function m.jump(k: number, a: Vector3, b: Vector3, c: Vector3, bank: number?): CFrame
		local pos, dir = CatchKit.bezier({ a, b, c }, math.clamp(k, 0, 1))
		return m.pose(pos, dir, bank)
	end

	---- what it does to the world ----
	m.sound = s.sound
	-- in or out of the water at x, z
	function m.splash(x: number, z: number, size: number?)
		local big = math.clamp(size or L * 0.5, 1.5, 9) * (if m.calm then 0.75 else 1)
		s.splash(at(x, 0.6, z), big)
		s.sound("splash", math.clamp(0.35 + big * 0.09, 0.4, 1.1), math.clamp(1.35 - big * 0.06, 0.8, 1.3))
	end
	function m.puff(pos: Vector3, count: number, o: any?)
		s.puff(pos, count, o)
	end
	-- something heavy on the stone
	function m.thump(pos: Vector3, much: number?)
		s.sound("thud", 0.6 * (much or 1), 1.1)
		s.shake(0.5 * (much or 1), 0.25)
		s.puff(pos - V(0, m.half * 0.9, 0), 10, { color = Color3.fromRGB(214, 202, 186), size = 0.5, speed = 9, life = 0.5, reach = L * 0.4 })
	end
	-- a prop: hidden until prop.show() or a move of it
	function m.prop(art: { any }, o: any?): any
		local opts = table.clone(o or {})
		opts.hidden = true
		return s.voxels(art, opts)
	end
	function m.act(pose: string, seconds: number?)
		s.act(pose, seconds or 0.12)
	end
	-- moves you; the toss brings you home
	function m.put(cf: CFrame)
		m.moved = true
		show.actor.place(cf)
	end
	-- you on your spot, moved a bit and turned
	function m.shift(x: number, y: number, z: number, turn: number?)
		m.put(show.spot * CFrame.new(-x, y, -z) * CFrame.Angles(0, turn or 0, 0))
	end
	-- you pull on a line that ends at `to` (Vector3 or fn(t))
	function m.hook(to: any)
		s.hook({ to = to, sound = false, open = 0.14 })
		if not m.bars then
			show.bars(false)
		end
	end
	-- see-through: 0 = solid, 1 = gone
	local clear = 0
	function m.fade(alpha: number)
		if show.closed then
			return -- (the fish is gone)
		end
		if math.abs(alpha - clear) > 0.04 or (alpha == 0 and clear ~= 0) then
			clear = alpha
			for _, p in show.fish.parts do
				p.LocalTransparencyModifier = alpha
			end
		end
	end
	m.later(function()
		m.fade(0)
	end)
	-- its length, 1 = as long as at the start
	local long = 1
	function m.size(times: number)
		if math.abs(times - long) > 0.006 then
			long, m.long = times, times
			s.resize(L * times)
		end
	end
	return m
end

---------------------------------------------------------------------------
-- The camera: far enough for the fish, turned a bit towards it, never inside it
---------------------------------------------------------------------------
-- goOn = the second move of a Legendary: the camera glides over from where it is
local function filming(m: any, style: any, goOn: boolean)
	local s, L = m.s, m.see
	local view: Vector3, look: Vector3 = style.view or V(-2.5, 5.4, 1), style.look or V(0, 5, 21)
	local far = (9.2 + L * 0.95) * view.Z
	local follow: number = style.follow or 0.3
	local aim = s.at(look.X * m.d, look.Y, look.Z)
	local function base(k: number): (Vector3, Vector3)
		local d = far * mix(1.05, 0.97, k) * s.fit(1.6)
		local pos = s.at(view.X * m.d * mix(1.25, 0.6, smooth(k)), view.Y, look.Z + 3 - d)
		return pos, aim
	end
	m.lens = base(0)
	local fish = s.at(look.X * m.d, look.Y, look.Z)
	local seen, before = false, 0
	local near: Vector3? = nil
	local cam = workspace.CurrentCamera
	local was, wasFov = cam.CFrame, cam.FieldOfView
	s.shot(1, function(t: number)
		local pos, to = base(m.k)
		if m.last and s.cf then
			local p: Vector3 = s.cf.Position
			-- it only leads the camera while it is on the stage
			local q = V(math.clamp(p.X, aim.X - 9, aim.X + 9), math.clamp(p.Y, s.C.Y + 2, s.C.Y + 13), math.clamp(p.Z, s.C.Z + 8, s.C.Z + 30))
			fish = if seen then fish:Lerp(q, 0.25) else aim:Lerp(q, 0.5)
			seen = true
			to = to:Lerp(fish, follow)
			local gap = pos - p
			local least = L * m.long * 0.62 + 2.5
			if gap.Magnitude < least then
				pos = p + (if gap.Magnitude > 0.1 then gap.Unit else -m.go(0, 0, 1)) * least
			end
		end
		local fov = style.fov or 56
		-- the slow moment: right beside it
		local w: number = m.close and m.close() or 0
		if w > 0 then
			-- (it glides after the fish, and waits where it was when the fish dives)
			if m.last then
				local p: Vector3 = s.cf.Position
				local spot = V(p.X, math.max(p.Y, s.C.Y), p.Z)
				near = if near then near:Lerp(spot, 1 - math.exp(-9 * math.clamp(t - before, 0, 0.1))) else fish:Lerp(spot, 0.5)
			end
			local p: Vector3 = near or fish
			local out = (pos - p) * V(1, 0.45, 1)
			local dir = CFrame.Angles(0, 0.45 * m.d, 0):VectorToWorldSpace(out.Unit)
			pos = pos:Lerp(p + dir * (L * math.max(m.long, 1) * 1.1 + 3.2) * (style.room or 1) * s.fit(1.5), w)
			to = to:Lerp(p, w)
			fov = mix(fov, 50, w)
		end
		before = t
		local roll = if m.calm then 0 else 0.07 * w * m.d
		local cf = CFrame.lookAt(s.dry(pos), to) * CFrame.Angles(0, 0, roll)
		if goOn and t < 0.35 then
			local e = smooth(t / 0.35)
			return was:Lerp(cf, e), mix(wasFov, fov, e)
		end
		return cf, fov
	end)
end

---------------------------------------------------------------------------
-- One move
---------------------------------------------------------------------------
-- little pixel pictures that pop off it
local function newIcons(m: any, p: any, count: number): () -> ()
	local s = m.s
	local icon = Icons[p.icon or ""]
	if not icon or count <= 0 then
		return function() end
	end
	local rigs = {}
	for i = 1, count do
		rigs[i] = s.voxels(icon.art, { key = icon.key, neon = icon.neon, cell = (0.2 + m.L * 0.012) * (icon.size or 1), hidden = true })
	end
	return function()
		if not s.cf then
			return
		end
		local from: Vector3 = s.cf.Position
		local reach = 1.6 + m.L * 0.42
		for i, rig in rigs do
			local a = if count == 1 then 0.35 * m.d else mix(-1.25, 1.25, (i - 1) / (count - 1)) + 0.1
			local out = m.go(math.sin(a), math.cos(a) * 0.85 + 0.25, -0.25) * reach * (0.9 + 0.2 * (i % 2))
			rig.show()
			s.over(if m.calm then 1.1 else 0.75, function(k)
				local e = 1 - (1 - math.min(k * 2.2, 1)) ^ 3
				rig.scale(math.max(m.ease("back", k * 3) * (1 - smooth((k - 0.72) / 0.28)), 0.02))
				rig.place(CFrame.new(s.dry(from + out * e + V(0, k * 1.2, 0))) * CFrame.Angles(0, math.sin(k * 7 + i) * 0.5, math.sin(k * 5 + i * 2) * 0.2))
			end, rig.stop)
		end
	end
end

local function perform(m: any, style: any, p: any, seconds: number, icons: number, slow: boolean, from: CFrame?): boolean
	local s = m.s
	m.p, m.k, m.t, m.T, m.cues, m.last = p, 0, 0, seconds, {}, nil
	m.d = p.d or m.way
	filming(m, style, from ~= nil)
	local fn = style.go(m, p)
	local peak: number = p.peak or style.peak or 0.5
	local pop = newIcons(m, p, icons)
	m.cue(peak, function()
		local voice = p.voice
		if voice then
			s.sound(voice[1], voice[2] or 0.8, voice[3] or 1)
		end
		if p.bits ~= false and s.cf then
			s.puff(s.cf.Position, 10 + icons * 5, { kind = p.kind, color = p.bits or s.paint.hot, color2 = if p.bits then nil else s.paint.main, size = 0.35 + m.L * 0.035, speed = 8 + m.L, life = 0.7, pull = p.pull or 14, reach = m.L * 0.4 })
		end
		pop()
	end)
	if slow then
		-- the moment starts a little before the peak; what it takes from the clock is taken off the length
		seconds -= SLOW_FOR * (1 - SLOW)
		m.cue(math.max(peak - SLOW_FOR * SLOW * 0.4 / seconds, 0.02), function()
			local t0 = os.clock()
			s.slow(SLOW, 0.05)
			s.lights(1.25, 1.6, nil, 0.1)
			s.sound("whoosh", 0.9, 0.5)
			s.sound("reveal", 0.6)
			s.after(SLOW_FOR * 0.4, function()
				if s.cf then
					s.twinkle(s.parts().eye + s.parts().out * 0.4, 2.6)
				end
			end)
			s.after(SLOW_FOR, function()
				s.slow(1, 0.08)
				s.lights(1, 1, nil, 0.3)
			end)
			m.close = function()
				local t = os.clock() - t0
				return smooth(t / 0.18) * (1 - smooth((t - SLOW_FOR) / 0.22))
			end
		end)
	end
	table.sort(m.cues, function(a, b)
		return a.k < b.k
	end)

	local cue = 1
	s.swim(function(_, dt: number)
		m.t += dt
		m.k = math.clamp(m.t / seconds, 0, 1)
		while m.cues[cue] and m.cues[cue].k <= m.k do
			local ok, err = pcall(m.cues[cue].fn)
			if not ok then
				warn("[CatchMoves] " .. tostring(err))
			end
			cue += 1
		end
		local cf: CFrame?, speed: number?, turn: number? = fn(m.k, m.t)
		if from and m.k < 0.2 and cf then
			cf = from:Lerp(cf, smooth(m.k / 0.2)) -- on from where the move before ended
		end
		if cf and p.upside then
			cf = m.roll(cf, math.pi)
		end
		m.last = cf
		if not cf then
			return s.C * CFrame.new(0, -200, 0), 0, 0 -- (it has to be somewhere: far under the sea floor)
		end
		return cf, speed or 6, turn or 0
	end)
	local taps = s.show.taps
	local late = os.clock() + seconds + (if slow then SLOW_FOR else 0) + 1.5
	while m.k < 1 and s.path and os.clock() < late do
		if not s.show.wait(0.004) then
			return false
		end
		-- a tap goes on to the size (a Legendary is too good to miss by a stray tap)
		if s.show.taps ~= taps and not m.bars then
			break
		end
	end
	return s.alive()
end

-- Up it goes, up go your hands, and the camera glides to where the reveal starts
local function toss(m: any, seconds: number)
	local s, show = m.s, m.show
	m.close = nil
	s.slow(1)
	s.lights(1, 1, 1, 0.2)
	s.tint(nil, 0, 0.2)
	s.letGo()
	m.fade(0)
	show.bars(false)
	for _, rig in s.rigs do
		if not rig.dead and not rig.hidden then
			rig.grow(seconds * 0.7, 0.01)
		end
	end
	for _, chain in s.chains do
		chain.reach(seconds * 0.7, 0)
	end
	for _, column in s.loose do
		if column.stop then
			column.stop()
		end
	end
	local cam = workspace.CurrentCamera
	local home, fov, startL = landing(show)
	local long, last = m.long, startL / m.L -- it leaves as long as it will come down
	local eye, eyeFov = cam.CFrame, cam.FieldOfView
	local from: CFrame = m.last or CFrame.new(m.at(0, -3, 18))
	if from.Position.Y < s.C.Y + 0.4 then
		-- it is under water: out it comes, right in front of you
		local dir = m.go(0, 1, 0.02).Unit
		from = m.pose(m.at(0.5 * m.d, -m.L * 0.4, 17.6), dir)
		m.splash(0.5 * m.d, 17.6, m.L * 0.3)
	end
	local start: Vector3 = from.Position
	local goal = m.pose(start, m.go(0.02, 1, 0.05).Unit)
	local high = s.C.Y + 34
	local you: CFrame = show.actor.at
	s.sound("whoosh", 0.7, 1.25)
	s.act("hold", 0.16)
	s.swim(function(t)
		local k = math.clamp(t / seconds, 0, 1)
		local q = from:Lerp(goal, smooth(k * 2.4))
		m.size(mix(long, last, smooth(k * 1.4)))
		return CFrame.new(start.X * (1 - 0.6 * k), mix(start.Y, high, k ^ 1.35), start.Z) * q.Rotation, 10, 0
	end)
	if m.moved then
		s.over(seconds * 0.7, function(k)
			show.actor.place(you:Lerp(show.spot, smooth(k)))
		end)
	end
	s.shot(seconds, function(_, k)
		return eye:Lerp(home, smooth(k)), mix(eyeFov, fov, smooth(k))
	end)
	if s.show.wait(seconds) then
		if m.moved then
			show.actor.place(show.spot)
		end
		s.home = true -- (CatchKit.finish leaves you and the camera as they are: SizeUp takes over from here)
	end
end

-- { style name, parameters } of a fish: from the list, or a guess by its body and ability
local function moveOf(name: string, kind: string): (any, any)
	local want = CatchMoves.force
	if not want and RunService:IsStudio() then
		want = Players.LocalPlayer:GetAttribute("CatchMove") :: any
	end
	if type(want) == "string" and want ~= "" then
		if styles[want] then
			return styles[want], { style = want, icon = "star" }
		end
		name = want
	end
	local p = Fish.List[name] or Fish.guess(Config.FishByName[name] or { name = name }, kind, FishPerks.ByFish[name])
	return styles[p.style] or styles.leap, p
end
CatchMoves.moveOf = moveOf

local function run(s: any, m: any, plan: any, quick: boolean)
	local show, data = s.show, s.data
	local style, p = moveOf(data.fish, s.kind)
	local count = if s.low then math.ceil(plan.icons / 2) else plan.icons
	m.way = if #data.fish % 2 == 0 then 1 else -1
	m.bars = data.rarity == "Legendary"
	if m.bars then
		show.bars(true)
	end
	Music.duck(if m.bars then 0.3 else 0.6, 20)
	s.act("stand", 0)
	s.opened = true
	show.fade(show.cover.BackgroundColor3, 1, 0.16)
	local seconds: number = if quick then QUICK[data.rarity] or 0.32 else plan.move
	local ok
	if quick and seconds < 0.5 then
		-- no time for a story: out it jumps, turning its own way
		ok = perform(m, styles.quick, { spin = p.spin or style.spin, voice = p.voice, icon = p.icon, bits = p.bits, kind = p.kind }, seconds, 1, false)
	elseif p.first and m.bars then
		local first = p.first
		ok = perform(m, styles[first.style] or styles.leap, first, seconds * (first.share or 0.42), if s.low then 1 else 2, false)
		if ok then
			-- (its props make room for the next ones)
			for _, rig in s.rigs do
				if rig.hidden and not rig.dead then
					rig.stop()
				end
			end
			m.fade(0)
			m.size(1)
			ok = perform(m, style, p, seconds * (1 - (first.share or 0.42)), count, not s.calm, m.last)
		end
	else
		ok = perform(m, style, p, seconds, count, m.bars and not s.calm)
	end
	if ok then
		toss(m, if quick then 0.22 else plan.toss)
	end
end

function CatchMoves.play(show: any, opts: { quick: boolean? }?): boolean
	if show.skipped or show.closed then
		return true
	end
	local data = show.data
	local plan = PLAN[data.rarity]
	if not plan or not show.fish then
		return false
	end
	local L: number = filmStuds(data.fish) * (if show.fish.kind == "side" then 1 else 0.88)
	local good, s = pcall(CatchKit.begin, show, { rarity = data.rarity, act = { length = L } })
	if not good then
		warn("[CatchMoves] " .. tostring(s))
		pcall(function()
			show.folder:FindFirstChild("RareCatch"):Destroy()
		end)
		return false
	end
	s.cap = if show.low then 26 else 56 -- (phones hatch these all the time)
	s.warned = true
	local m = newTools(s, L)
	local ok, err = pcall(run, s, m, plan, opts ~= nil and opts.quick == true)
	if not ok then
		warn("[CatchMoves] " .. tostring(data.fish) .. ": " .. tostring(err))
	end
	for _, fn in m.undo do
		pcall(fn)
	end
	CatchKit.finish(s)
	return true
end

---------------------------------------------------------------------------
-- Away from home there is no stage: one little trick in the overlay (client/Roll)
---------------------------------------------------------------------------
local SMALL: { [string]: { string } } = {
	spin = { "corkscrew", "whirl", "coin", "screw", "coil", "dance", "disc", "orbit", "ride", "loop", "juggle", "portal" },
	puff = { "puff", "pulse", "roar", "breath", "bubble", "float", "zoom", "sleep", "kiss" },
	shiver = { "zap", "glitch", "shake", "freeze", "crate", "ghost", "cloud", "boost", "lamp" },
}

-- Returns fn(k 0..1) -> size, roll, turn. It ends small (0.55) and straight: there the growing starts.
function CatchMoves.small(name: string, kind: string, calm: boolean): (number) -> (number, number, number)
	local _, p = moveOf(name, kind)
	local how = "wag"
	for key, list in SMALL do
		if table.find(list, p.style) then
			how = key
		end
	end
	return function(k: number)
		local size = 1 - 0.45 * smooth(k)
		local on = math.sin(k * math.pi)
		if calm then
			return size, 0, 0
		elseif how == "spin" then
			return size, smooth(k) * TAU, 0
		elseif how == "puff" then
			return size + 0.45 * on * on, 0, 0
		elseif how == "shiver" then
			return size, math.sin(k * 40) * 0.16 * on, math.sin(k * 33) * 0.12 * on
		end
		return size, math.sin(k * TAU * 1.5) * 0.35 * on, math.sin(k * TAU) * 0.5 * on
	end
end

return CatchMoves
