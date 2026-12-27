-- Shark Dodge: falling torpedo sharks, close-call streaks, the Mega Jaw in the middle and the
-- golden heart. Only pictures and sounds; the server (Games/Dodge) decides every hit.
local V = Vector3.new
local rgb = Color3.fromRGB
local RED = rgb(255, 60, 60)
local GOLD = rgb(255, 220, 90)
local FOAM = rgb(190, 240, 255)
local SAND = rgb(240, 224, 180)
local FLAT = CFrame.Angles(0, 0, math.pi / 2)
local DOWN = CFrame.Angles(-math.pi / 2, 0, 0) -- nose to the ground

-- what is out in the arena right now, per effects kit
type Out = { sharks: { any }, frenzy: boolean, heart: any }
local outs: { [any]: Out } = setmetatable({}, { __mode = "k" }) :: any
local function outOf(fx: any): Out
	local o = outs[fx]
	if not o then
		o = { sharks = {}, frenzy = false, heart = nil }
		outs[fx] = o
	end
	return o
end

local function takeShark(fx: any, length: number): any
	local free = table.remove(outOf(fx).sharks)
	if free then
		free.fade(0)
		return free
	end
	local shark = fx.model("Slam Shark", CFrame.new(0, -500, 0), 1)
	local size = shark.size
	shark.scale(length / math.max(size.X, size.Y, size.Z, 1))
	return shark
end

-- one shark drops onto pos and lands after `delay` seconds
local function drop(fx: any, pos: Vector3, delay: number, height: number?, length: number?)
	local fall = 0.42
	fx.after(math.max(delay - fall, 0), function()
		local shark = takeShark(fx, length or 12)
		local turn = CFrame.Angles(0, math.random() * math.pi * 2, 0) * DOWN
		local from = height or 52
		fx.over(fall, function(k)
			shark.place(CFrame.new(pos + V(0, from + (3.5 - from) * k * k, 0)) * turn * CFrame.Angles(0, 0, k * 2.5))
		end, function()
			-- stuck in the sand: the tail wags, then it dives away
			fx.over(0.62, function(k)
				local wag = math.sin(k * 26) * 0.22 * (1 - k)
				local sink = math.clamp((k - 0.45) / 0.55, 0, 1)
				shark.place(CFrame.new(pos + V(0, 3.5 - 17 * sink * sink, 0)) * turn * CFrame.Angles(0, wag, 2.5))
			end, function()
				shark.place(CFrame.new(0, -500, 0))
				if length then
					shark.destroy()
				else
					table.insert(outOf(fx).sharks, shark)
				end
			end)
		end)
	end)
end

-- a circle on the floor that fills up until something lands
local function mark(fx: any, pos: Vector3, radius: number, seconds: number)
	local shade = fx.part({ Name = "Shadow", Shape = Enum.PartType.Cylinder, Color = rgb(25, 20, 40), Transparency = 0.65, CFrame = CFrame.new(pos + V(0, 0.45, 0)) * FLAT, Size = V(0.2, 1, 1), life = seconds + 0.05 })
	fx.tween(shade, seconds, { Size = V(0.2, radius * 1.9, radius * 1.9), Transparency = 0.25 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
end

local function byDistance(targets: { Vector3 }): { Vector3 }
	local cam = workspace.CurrentCamera
	local eye = if cam then cam.CFrame.Position else Vector3.zero
	local list = table.clone(targets)
	table.sort(list, function(a, b)
		return (a - eye).Magnitude < (b - eye).Magnitude
	end)
	return list
end

-- the giant head: up out of the floor, snap, and down again
local function bite(fx: any, pos: Vector3, width: number, stay: number)
	local jaw = fx.model("Mega Jaw", CFrame.new(pos - V(0, 60, 0)), 1)
	local k0 = width / math.max(jaw.size.X, jaw.size.Z, 1)
	jaw.scale(k0)
	local tall = jaw.size.Y * k0 + 6
	local base = CFrame.new(pos) * CFrame.Angles(0, math.rad(20), 0)
	fx.over(0.24, function(k)
		jaw.place(base * CFrame.new(0, -tall * (1 - k) ^ 2, 0))
	end, function()
		fx.over(stay, function(k)
			local open = math.max(0, 1 - k * 5)
			jaw.pose("Jaw", CFrame.Angles(math.rad(38) * (1 - open), 0, 0)) -- the model rests wide open
			jaw.place(base * CFrame.new(0, math.sin(k * 30) * 0.5 * (1 - k), 0))
		end, function()
			fx.over(0.7, function(k)
				jaw.place(base * CFrame.new(0, -tall * k * k, 0))
			end, jaw.destroy)
		end)
	end)
end

-- the wave that runs out from the bite; r is worked out like on the server
local function wave(fx: any, pos: Vector3, from: number, speed: number, reach: number)
	local n = if fx.low then 22 else 44
	local blocks = {}
	for i = 1, n do
		blocks[i] = fx.part({ Name = "Wave", Material = Enum.Material.Neon, Color = if i % 2 == 0 then FOAM else rgb(90, 200, 255), Transparency = 0.15 })
	end
	local last = (reach - from) / speed
	fx.tick(function(_, t)
		local r = from + t * speed
		local gone = math.clamp((t - last) / 0.3, 0, 1)
		for i, b in blocks do
			local high = 2.1 + math.sin(t * 16 + i * 1.7) * 0.45
			b.Size = V(r * math.pi * 2 / n * 0.92, high, 1.1)
			b.CFrame = CFrame.new(pos) * CFrame.Angles(0, i / n * math.pi * 2, 0) * CFrame.new(0, high / 2, -r)
			b.Transparency = 0.15 + 0.85 * gone
		end
		if gone >= 1 then
			for _, b in blocks do
				b:Destroy()
			end
			return true
		end
		return false
	end)
end

local function dropHeart(fx: any)
	local o = outOf(fx)
	if o.heart then
		o.heart.destroy()
		o.heart = nil
	end
end

local Dodge = {}

---------------------------------------------------------------------------
-- Scenes
---------------------------------------------------------------------------
function Dodge.intro(s: any, info: any)
	-- the ring from above
	s.cam(1.7, { path = { s.at(70, 74, 60), s.at(40, 46, 58), s.at(10, 20, 52) }, look = s.at(0, 4, 0), fov = 66, fovTo = 58, roll = 6, rollTo = 0, ease = "out" })
	s.title("SHARK DODGE", if info.featured then "2X GIFTS!" else "Survive the shark rain!", nil, 1.5)
	s.sound("whoosh", 0.6)
	if not s.beat(1.35) then
		return
	end
	-- three of them come down, the last right in front of the lens
	mark(s, s.at(-13, 0, 20), 8, 0.55)
	drop(s, s.at(-13, 0, 20), 0.55)
	mark(s, s.at(11, 0, 24), 8, 0.85)
	drop(s, s.at(11, 0, 24), 0.85)
	mark(s, s.at(0, 0, 33), 8, 1.2)
	drop(s, s.at(0, 0, 33), 1.2, 60, 16)
	s.words("DODGE THE RED CIRCLES", 1.7, rgb(255, 130, 120))
	s.cam(1.7, { from = s.at(4, 4, 56), to = s.at(2, 3.4, 52), look = s.at(0, 9, 26), lookTo = s.at(0, 5, 32), fov = 62 })
	if not s.beat(0.55) then
		return
	end
	s.impact(s.at(-13, 0, 20), { size = 1, color = SAND })
	if not s.beat(0.3) then
		return
	end
	s.impact(s.at(11, 0, 24), { size = 1, color = SAND })
	if not s.beat(0.35) then
		return
	end
	s.impact(s.at(0, 0, 33), { size = 1.8, color = SAND, frame = true })
	s.kick(8, 0.4)
	if not s.beat(0.5) then
		return
	end
	-- something much bigger is under the sand
	s.mood("deep", 0.3)
	mark(s, s.at(0, 0, 0), 20, 1.2)
	s.sound("heartbeat", 1)
	s.shake(0.45, 1.1)
	s.words("Beware of... MEGA JAW", 1.4, rgb(170, 210, 255))
	s.cam(1.3, { from = s.at(0, 46, 26), to = s.at(0, 36, 18), look = s.at(0, 0, 0), fov = 56, rollTo = 8, ease = "in" })
	if not s.beat(1.25) then
		return
	end
	-- and here you are
	s.mood(nil, 0.3)
	local me = s.me or s.players[1]
	if me then
		s.orbit(s.left() + 0.2, { at = me.root, radius = 13, radiusTo = 10, height = 4, a = -30, b = 20, lift = 1.5, fov = 58 })
	end
	s.words("3 HEARTS. DON'T LOSE THEM ALL!", 3, GOLD)
	s.beat(s.left())
end

function Dodge.short(s: any, info: any)
	s.orbit(s.left(), { radius = 62, radiusTo = 46, height = 30, heightTo = 12, a = -20, b = 35 })
	s.title("SHARK DODGE", if info.featured then "2X GIFTS!" else info.goal)
	local spot = s.at(4, 0, 22)
	mark(s, spot, 8, 1)
	drop(s, spot, 1, nil, 15)
	if s.beat(1) then
		s.impact(spot, { size = 1.5, color = SAND })
	end
	s.beat(s.left())
end

function Dodge.finale(s: any, info: any)
	if info.won then
		local winner = nil
		for _, one in s.players do
			if one.player.UserId == info.winner then
				winner = one
			end
		end
		local at = if winner then winner.root else info.pos
		local foot = (if winner then winner.root.Position else info.pos) - V(0, 3, 0)
		s.mood("gold", 0.3)
		s.orbit(s.left(), { at = at, radius = 16, radiusTo = 9, height = 3, heightTo = 5, a = -45, b = 35, lift = 1, fov = 60, fovTo = 52 })
		s.title(info.reason or "SURVIVED!", if winner and #(info.players or {}) > 1 then winner.name .. " stands tall" else nil)
		s.column(foot, GOLD, 60, 1.8)
		s.ring(foot, 16, GOLD, 0.7)
		s.sound("fanfare", 0.7)
		-- the sharks that missed
		for i, a in { 0.6, 2.2, 3.9, 5.3 } do
			local pos = foot + V(math.cos(a) * 15, 0, math.sin(a) * 15)
			drop(s, pos, 0.45 + i * 0.18)
			s.after(0.45 + i * 0.18, function()
				s.impact(pos, { size = 0.7, color = SAND })
			end)
		end
		s.fireworks(foot + V(0, 6, -14), nil, 3)
	else
		-- everyone is out: the Mega Jaw takes the camera
		s.mood("deep", 0.2)
		s.cam(1.5, { from = s.at(0, 40, 14), to = s.at(0, 27, 6), look = s.at(0, 0, 0), fov = 62, rollTo = 10, ease = "in" })
		mark(s, s.at(0, 0, 0), 20, 1)
		s.title(info.reason or "CHOMP!", nil, rgb(255, 120, 110))
		s.shake(0.4, 1)
		if not s.beat(1.05) then
			return
		end
		bite(s, s.at(0, 6, 0), 34, 0.8)
		if not s.beat(0.2) then
			return
		end
		s.impact(s.at(0, 1, 0), { size = 2.4, color = FOAM, frame = true })
		s.black(1, 0.45)
	end
	s.beat(s.left())
end

---------------------------------------------------------------------------
-- While you play
---------------------------------------------------------------------------
Dodge.events = {}

function Dodge.events.warn(fx: any, info: any)
	local delay = info.delay or 1.3
	local real = if fx.low then 6 else 14 -- the closest ones are real models
	for i, pos in byDistance(info.targets or {}) do
		mark(fx, pos, 8, delay)
		if i <= real then
			drop(fx, pos, delay)
		else
			fx.after(delay - 0.35, function()
				local dart = fx.part({ Name = "FarShark", Color = rgb(110, 130, 165), Size = V(3, 9, 3), life = 0.5 })
				fx.over(0.35, function(k)
					dart.CFrame = CFrame.new(pos + V(0, 46 - 43 * k * k, 0))
				end)
			end)
		end
	end
end

function Dodge.events.slam(fx: any, info: any)
	local strong = if fx.low then 1 else 3
	for i, pos in byDistance(info.targets or {}) do
		if i <= strong then
			fx.impact(pos, { size = 0.9, color = SAND, debris = 9, sound = if i == 1 then "thud" else false })
		elseif i <= (if fx.low then 5 else 12) then
			fx.ring(pos, 8, FOAM, 0.4)
		end
	end
end

function Dodge.events.close(fx: any, info: any)
	local n = info.n or 1
	fx.combo(n, if n >= 5 then "SHARK DANCER!" elseif n >= 3 then "SO CLOSE!" else "CLOSE CALL!")
	fx.kick(-5, 0.25)
	fx.sound("coin", 0.5, 0.9 + math.min(n, 8) * 0.08)
	fx.sound("whoosh", 0.4, 1.3)
	if n >= 3 then
		fx.speedLines(0.5, 0.35)
	end
end

function Dodge.events.frenzy(fx: any)
	local o = outOf(fx)
	if o.frenzy then
		return
	end
	o.frenzy = true
	fx.banner("SHARK FRENZY!", rgb(255, 90, 80))
	fx.mood("danger", 0.8)
	fx.shake(0.6, 0.9)
	fx.sound("alarm", 0.7)
	fx.speedLines(0.7, 0.8)
end

function Dodge.events.crack(fx: any, info: any)
	fx.impact(info.pos, { size = 1.1, color = rgb(165, 155, 140), debris = 14, sound = "crack2" })
	fx.float(info.pos + V(0, 3, 0), "CRACK!", rgb(255, 225, 140))
end

function Dodge.events.jawwarn(fx: any, info: any)
	local pos, r, delay = info.pos, info.radius or 17, info.delay or 2.6
	fx.banner("MEGA JAW! OUT OF THE MIDDLE!", rgb(255, 110, 90))
	fx.sound("alarm", 0.7, 0.8)
	fx.mood("deep", 0.5)
	mark(fx, pos, r, delay)
	-- the edge you have to get out of
	local rim = {}
	local n = if fx.low then 16 else 30
	for i = 1, n do
		local a = i / n * math.pi * 2
		rim[i] = fx.part({ Name = "Rim", Material = Enum.Material.Neon, Color = RED, Size = V(r * math.pi * 2 / n * 0.6, 0.5, 0.9), CFrame = CFrame.new(pos) * CFrame.Angles(0, a, 0) * CFrame.new(0, 0.5, -r), life = delay })
	end
	local nextBeat = 0
	fx.tick(function(_, t)
		if t >= delay then
			return true
		end
		if t >= nextBeat then
			local k = t / delay
			nextBeat = t + 0.62 - 0.3 * k -- faster and faster
			fx.sound("heartbeat", 0.9, 1 + k * 0.3)
			fx.shake(0.12 + 0.4 * k, 0.35)
			for _, b in rim do
				if b.Parent then
					b.Transparency = 0
					fx.tween(b, 0.28, { Transparency = 0.6 })
				end
			end
			-- sand jumps where it will come up
			fx.burst(pos + V(math.random(-9, 9), 0.5, math.random(-9, 9)), SAND, 5)
		end
		return false
	end)
end

function Dodge.events.jawbite(fx: any, info: any)
	local pos, r = info.pos, info.radius or 17
	bite(fx, pos, r * 1.9, 0.75)
	fx.impact(pos, { size = 2.4, color = FOAM, frame = true, debris = 34 })
	fx.sound("roar", 0.8, nil, pos)
	fx.kick(10, 0.5)
	fx.column(pos, FOAM, 50, 0.9)
	wave(fx, pos, r, info.speed or 30, info.reach or 64)
	fx.banner("JUMP OVER THE WAVE!", rgb(120, 230, 255))
	fx.after(2.2, function()
		fx.mood(if outOf(fx).frenzy then "danger" else nil, 0.8)
	end)
end

function Dodge.events.ringclear(fx: any)
	fx.score("NICE!", rgb(130, 255, 170))
	fx.sound("coin", 0.6, 1.3)
end

function Dodge.events.heart(fx: any, info: any)
	dropHeart(fx)
	local pos = info.pos + V(0, 3.6, 0)
	local heart = fx.model("Golden Heart", CFrame.new(pos), 1)
	local fitTo = 4 / math.max(heart.size.X, heart.size.Y, 1)
	heart.scale(fitTo)
	heart.spin(120)
	outOf(fx).heart = heart
	fx.column(info.pos, GOLD, 60, 1.6)
	fx.ring(info.pos, 8, GOLD, 0.7)
	fx.sound("chime", 0.7, nil, pos)
	if fx.playing then
		fx.banner("GOLDEN HEART!", GOLD)
	end
	local beam = fx.beam(info.pos, info.pos + V(0, 40, 0), GOLD, nil, 0.7)
	fx.tick(function(_, t)
		if heart.gone then
			beam.stop()
			return true
		end
		heart.place(CFrame.new(pos + V(0, math.sin(t * 3) * 0.6, 0)))
		-- blinks before it goes
		local left = (info.seconds or 12) - t
		if left < 3 then
			heart.fade(if math.floor(left * 4) % 2 == 0 then 0 else 0.55)
		end
		return false
	end)
end

function Dodge.events.heartgone(fx: any)
	dropHeart(fx)
end

function Dodge.events.hearttaken(fx: any, info: any)
	dropHeart(fx)
	fx.burst(info.pos + V(0, 3, 0), GOLD, 20)
	fx.ring(info.pos, 7, GOLD, 0.5)
	fx.float(info.pos + V(0, 3, 0), "+1 <3", GOLD)
end

function Dodge.events.heartgot(fx: any)
	fx.score("+1 HEART!", GOLD)
	fx.flash(GOLD, 0.3, 0.4)
	fx.sound("bigReward", 0.7)
end

return Dodge
