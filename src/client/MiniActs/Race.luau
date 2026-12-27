-- Current Run, the show: a speed ride. Low, wide, tilting camera and speed lines.
-- Intro: a flight over the whole course to the finish arch, then the CURRENT SERPENT comes up
-- behind the racers. While you play: the serpent swims the course behind the last racer, the edge
-- of the screen goes dark when it is close, Boost Rings fire you off. (Rules: Games/Race.)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Layout = require(ReplicatedStorage.Shared.MGLayout)

local V = Vector3.new
local rgb = Color3.fromRGB
local CYAN, SEA, GOLD, RED, PURPLE, WHITE = rgb(90, 235, 255), rgb(50, 170, 200), rgb(255, 220, 90), rgb(255, 80, 80), rgb(230, 160, 255), Color3.new(1, 1, 1)
local race = Layout.race
local JOINT = 7.6 -- studs from joint to joint of the serpent model
local SEGMENTS = 8
local ARCH_WIDE = 38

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

-- floor height of the course at distance d (well under it behind the start: the serpent comes up)
local HEIGHTS = { { -90, -40 }, { -30, -16 }, { -8, 0 }, { 160, 0 }, { 182, 18 }, { 436, 18 }, { 452, 30 }, { 500, 30 } }
local function heightAt(d: number): number
	for i = 2, #HEIGHTS do
		local a, b = HEIGHTS[i - 1], HEIGHTS[i]
		if d <= b[1] then
			return a[2] + (b[2] - a[2]) * math.clamp((d - a[1]) / (b[1] - a[1]), 0, 1)
		end
	end
	return HEIGHTS[#HEIGHTS][2]
end

---------------------------------------------------------------------------
-- the serpent: a head with a chain of body pieces along any line
---------------------------------------------------------------------------
-- line(behind) -> the point that many studs behind the head. Returns { draw(line), jaw(open), destroy() }
local function serpent(fx: any, scale: number): any
	local head = fx.model("Current Serpent", CFrame.new(0, -500, 0), scale)
	local model: Model = head.model
	local pieces: { { part: BasePart, turn: CFrame } } = {}
	local pivot = model:GetPivot()
	for i = 1, SEGMENTS + 1 do
		local part = model:FindFirstChild(if i > SEGMENTS then "Tail" else "Seg" .. i, true)
		if part and part:IsA("BasePart") then
			table.insert(pieces, { part = part, turn = pivot:ToObjectSpace(part:GetPivot()).Rotation })
		end
	end
	if #pieces < SEGMENTS + 1 then
		-- the stand-in is only a head: blocks for the body
		table.clear(pieces)
		for i = 1, SEGMENTS + 1 do
			local w = (if i > SEGMENTS then 2.4 else 5.4 - i * 0.28) * scale
			local part = fx.part({ Name = "Body" .. i, Color = if i % 2 == 0 then SEA else rgb(35, 125, 155), Size = V(w, w, (JOINT - 0.6) * scale), CFrame = CFrame.new(0, -500, 0) })
			table.insert(pieces, { part = part, turn = CFrame.identity })
		end
	end
	local snake: any = { head = head, gone = false }
	local open = 0
	function snake.jaw(k: number)
		open = k
	end
	function snake.draw(line: (number) -> Vector3)
		if snake.gone or not fx.alive() then
			return
		end
		local nose, neck = line(0), line(4 * scale)
		if (nose - neck).Magnitude < 0.05 then
			return
		end
		head.place(CFrame.lookAt(nose, nose + (nose - neck)))
		if head.has("Jaw") then
			head.pose("Jaw", CFrame.Angles(math.rad(-26 * open), 0, 0))
		end
		-- (after place: that moves the whole model as one piece)
		for i, piece in pieces do
			local at = line(((i - 1) * JOINT - 0.6) * scale)
			local nextAt = line((i * JOINT - 0.6) * scale)
			if (at - nextAt).Magnitude > 0.05 then
				-- a joint sits at its front end and points at the one before
				local cf = CFrame.lookAt(at, at + (at - nextAt)) * piece.turn
				if piece.turn == CFrame.identity and piece.part.Name == "Body" .. i then
					cf = CFrame.lookAt((at + nextAt) / 2, at)
				end
				piece.part:PivotTo(cf)
			end
		end
	end
	function snake.destroy()
		snake.gone = true
		head.destroy()
		for _, piece in pieces do
			piece.part:Destroy()
		end
	end
	return snake
end

-- swimming up the course with its nose at distance d
local function swim(d: number, x: number, dip: number, t: number): (number) -> Vector3
	return function(behind: number): Vector3
		local at = d - 7 - behind
		local wave = at * 0.085 - t * 2.2
		local free = math.clamp(behind / 25, 0.25, 1)
		return race.at(at, x * math.clamp(1 - behind / 60, 0, 1) + math.sin(wave) * 5 * free, heightAt(at) + 5.5 + math.cos(wave * 0.8) * 1.8 * free - dip)
	end
end

---------------------------------------------------------------------------
-- scenes
---------------------------------------------------------------------------
local function finishLine(s: any): any
	local arch, size = sized(s, "Finish Arch", race.cf(race.finishD, 0, 30), "X", ARCH_WIDE)
	s.over(0.35, function(k)
		arch.scale(size * (0.5 + 0.5 * k))
	end)
	-- the map's own posts and checker board would poke through the arch
	local map = workspace:FindFirstChild("Map")
	local island = map and map:FindFirstChild("MiniGameIsland")
	local course = island and island:FindFirstChild("RaceCourse")
	if course and s.trash then
		local hidden = {}
		for _, d in course:GetChildren() do
			if d:IsA("BasePart") and (d.Name == "FinishPost" or d.Name == "Checker") then
				d.LocalTransparencyModifier = 1
				table.insert(hidden, d)
			end
		end
		table.insert(s.trash, function()
			for _, d in hidden do
				d.LocalTransparencyModifier = 0
			end
		end)
	end
	return arch
end

function Act.intro(s: any)
	-- 1. the whole course in one breath
	s.speedLines(0.7, 2.2)
	s.sound("whoosh", 0.8, 0.9)
	s.cam(2.5, {
		path = { race.at(-22, 7, 8), race.at(60, -9, 7), race.at(150, 8, 14), race.at(240, -10, 27), race.at(330, 10, 30), race.at(425, -4, 34) },
		look = function(k)
			return race.at(40 + 440 * k * k * (3 - 2 * k), 0, 2 + 30 * k)
		end,
		fov = 92,
		fovTo = 70,
		roll = -10,
		rollTo = 8,
		ease = "inout",
	})
	finishLine(s)
	if not s.beat(0.4) then
		return
	end
	s.title("CURRENT RUN", "First through the arch wins!", CYAN, 1.5)
	if not s.beat(2.1) then
		return
	end
	-- 2. the goal
	local cup = sized(s, "Champion Cup", race.cf(466, 0, 31), "Y", 7)
	cup.spin(90)
	s.cam(1, { from = race.at(416, -9, 37), to = race.at(429, 5, 40), look = race.at(460, 0, 39), fov = 62, fovTo = 54, ease = "out" })
	s.fireworks(race.at(468, 0, 44), { GOLD, CYAN, RED }, 3)
	s.impact(race.at(race.finishD, 0, 30), { size = 1.2, color = GOLD, sound = "fanfare" })
	if not s.beat(0.95) then
		return
	end
	-- 3. back at the start: something is behind you
	s.mood("deep", 0.15)
	s.sound("rumble", 0.8)
	local snake = serpent(s, 1.5)
	s.tick(function(_, t)
		local up = 1 - (1 - math.clamp(t / 0.9, 0, 1)) ^ 3
		-- it rears up out of the deep behind the start line and bends down over you
		local rear = race.at(-20 + 6 * up, math.sin(t * 2) * 1.5, -26 + 44 * up)
		snake.jaw(math.clamp((t - 0.7) / 0.2, 0, 1))
		snake.draw(function(behind)
			local k = behind / 30
			return rear + (race.at(-6 * math.min(behind, 9) / 9 - 14 * k * k, math.sin(behind * 0.12 - t * 3) * 3 * math.min(k, 1), -behind * math.clamp(behind / 14, 0.35, 0.95)) - race.at(0, 0, 0))
		end)
		return false
	end)
	-- (in front of the first kelp stalk, that is at 30)
	s.cam(2.55, { from = race.at(26, 10, 3), to = race.at(20, 6, 4), look = race.at(-12, 0, 6), lookTo = race.at(-16, 0, 17), fov = 78, fovTo = 66, roll = 4, rollTo = -5, ease = "out" })
	if not s.beat(0.85) then
		return
	end
	s.title("CURRENT SERPENT", "Keep moving: it catches slowpokes!", RED, 1.5)
	s.sound("roar", 0.8)
	s.impact(race.at(-4, 0, 1), { size = 1.7, color = CYAN, frame = true, sound = "splash" })
	s.vignette(RED, 0.6, 1.4)
	s.kick(-8, 0.5)
	s.beat(1.75)
end

function Act.short(s: any)
	s.speedLines(0.5, 1)
	s.sound("whoosh", 0.7)
	s.cam(2.5, { path = { race.at(66, -17, 19), race.at(44, 12, 9), race.at(22, 14, 6) }, look = race.at(10, 0, 3), fov = 84, fovTo = 62, roll = 9, rollTo = -2, ease = "out" })
	local snake = serpent(s, 0.9)
	s.tick(function(_, t)
		snake.draw(swim(-34 + math.min(t, 1.4) * 14, 0, -4, t))
		return false
	end)
	if not s.beat(0.3) then
		return
	end
	s.title("CURRENT RUN", "Go go go! Don't let it catch you!", CYAN)
	if not s.beat(0.7) then
		return
	end
	snake.jaw(1)
	s.sound("roar", 0.5)
	s.beat(1.5)
end

function Act.finale(s: any, info: any)
	local one = nil
	for _, p in s.players do
		if p.player.UserId == info.winner then
			one = p
		end
	end
	if info.won == false or not one then
		-- nobody made it: the serpent takes a lap of honour round the lighthouse
		local snake = serpent(s, 1)
		local lh = race.at(race.lighthouse[1], race.lighthouse[2], 48)
		s.mood("deep", 0.3)
		s.tick(function(_, t)
			snake.draw(function(behind)
				local a = t * 1.5 - behind / 13
				return lh + V(math.cos(a) * 13, math.sin(a * 1.4) * 4 - behind * 0.12, math.sin(a) * 13)
			end)
			return false
		end)
		s.cam(2.4, { from = race.at(425, -24, 52), to = race.at(432, -14, 59), look = lh, fov = 62, fovTo = 52, ease = "out" })
		s.title("THE CURRENT WINS!", "So close! Try again", CYAN)
		s.sound("roar", 0.5)
		s.beat(2.4)
		return
	end
	-- the photo finish: across the line, click, a still picture
	local root = one.root
	finishLine(s)
	s.mood("gold", 0.2)
	s.cam(0.7, { from = race.at(race.finishD - 16, -13, 33), to = race.at(race.finishD - 3, -15, 34), look = root, fov = 82, fovTo = 60, roll = -8, rollTo = -3, ease = "in" })
	s.speedLines(0.6, 0.6)
	s.sound("whoosh", 0.7)
	if not s.beat(0.65) then
		return
	end
	local look = openSide(one, { { 11, 0, 5 }, { 9.5, 0, 5.4 } })
	s.flash(WHITE, 0.55, 0.35)
	s.sound("snip", 0.9)
	s.cam(1.8, { from = root.Position + look * 11 + V(0, 2, 0), to = root.Position + look * 9.5 + V(0, 2.4, 0), look = root.Position + V(0, 1, 0), fov = 52, fovTo = 47, roll = 4, rollTo = 4, ease = "out" })
	s.after(0.12, function()
		s.freeze(0.1)
	end)
	s.title(string.upper(one.name), info.reason or "wins the race!", GOLD)
	s.confetti({ GOLD, CYAN, WHITE }, 45)
	s.fireworks(root.Position - look * 14, { GOLD, CYAN, RED }, 3)
	s.beat(1.75)
end

---------------------------------------------------------------------------
-- while you play
---------------------------------------------------------------------------
type State = { rings: { [number]: any }, snake: any, d: number, x: number, goalD: number, goalX: number, dive: boolean, dip: number, bite: number, beatAt: number }
local states: { [any]: State } = setmetatable({}, { __mode = "k" }) :: any
local function stateOf(fx: any): State
	local st = states[fx]
	if not st then
		st = { rings = {}, snake = nil, d = 0, x = 0, goalD = 0, goalX = 0, dive = false, dip = 14, bite = -10, beatAt = 0 }
		states[fx] = st
	end
	return st
end

local function isMe(fx: any, id: number?): boolean
	return fx.playing and id == Players.LocalPlayer.UserId
end

-- thrown back to the checkpoint: every way has its own look
local function back(fx: any, pos: Vector3, words: string, color: Color3, sound: string)
	fx.banner(words, color)
	fx.impact(pos, { size = 1.1, color = color, frame = true, sound = sound })
	fx.vignette(color, 0.7, 0.9)
	fx.freeze(0.07)
	fx.shake(0.45, 0.4)
end

Act.events = {
	-- the rings pop up at GO
	boostrings = function(fx: any, info: any)
		local st = stateOf(fx)
		for i, pos in info.list do
			if st.rings[i] then
				continue
			end
			local ring, size = sized(fx, "Boost Ring", CFrame.new(pos) * race.origin.Rotation, "X", 11)
			st.rings[i] = ring
			fx.over(0.5, function(k)
				ring.scale(size * (0.1 + 0.9 * (1 - (1 - k) ^ 3)))
			end)
			local turn = 0
			fx.tick(function(dt)
				turn += dt * (if fx.calm then 0.4 else 1.2)
				ring.place(CFrame.new(pos) * race.origin.Rotation * CFrame.Angles(0, 0, turn))
				return false
			end)
		end
	end,
	boostring = function(fx: any, info: any)
		fx.ring(info.pos - V(0, 4, 0), 9, CYAN, 0.45)
		fx.burst(info.pos, CYAN, 12)
		fx.banner("BOOST!", CYAN)
		fx.speedLines(0.9, 1.2)
		fx.kick(12, 1)
		fx.sound("whoosh", 0.8, 1.15)
		fx.sound("levelUp", 0.35, 1.3)
	end,
	checkpoint = function(fx: any, info: any)
		local cp = race.checkpoints[info.index]
		if cp then
			local at = race.at(cp[1], cp[2], cp[3])
			fx.ring(at, 14, CYAN, 0.6)
			for _, side in { -1, 1 } do
				fx.column(race.at(cp[1], side * 11, cp[3]), CYAN, 40, 1.1)
			end
		end
		fx.banner("CHECKPOINT " .. info.index .. "!", CYAN)
		fx.sound("reward", 0.5, 0.9 + info.index * 0.1)
		fx.kick(5, 0.4)
	end,
	zap = function(fx: any, info: any)
		back(fx, info.pos or fx.at(0, 0, 0), "ZAP! Back to the checkpoint", PURPLE, "zap")
	end,
	chomp = function(fx: any, info: any)
		back(fx, info.pos or fx.at(0, 0, 0), "CHOMP! The clam got you", PURPLE, "chomp")
	end,
	-- into the sea under the course: a crown of water, then you sink until you are put back
	racefall = function(fx: any, info: any)
		local pos: Vector3 = info.pos
		local top = pos + V(0, 0.4, 0)
		fx.impact(top, { size = 1.1, color = CYAN, sound = "splash" })
		fx.burst(top, WHITE, 18)
		fx.column(pos, CYAN, 16, 0.6)
		fx.after(0.16, function()
			fx.ring(top, 15, WHITE, 0.7)
		end)
		if not isMe(fx, info.id) then
			return
		end
		fx.banner("SPLASH! Back to the checkpoint", SEA)
		fx.vignette(SEA, 0.85, 1)
		fx.shake(0.4, 0.3)
		-- the water slows you down
		local char = Players.LocalPlayer.Character
		local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
		if root then
			root.AssemblyLinearVelocity = V(root.AssemblyLinearVelocity.X * 0.25, -9, root.AssemblyLinearVelocity.Z * 0.25)
		end
	end,
	raceback = function(fx: any, info: any)
		local cp = race.checkpoints[info.index]
		if cp then
			local at = race.at(cp[1], cp[2], cp[3])
			fx.ring(at, 9, CYAN, 0.5)
			fx.burst(at + V(0, 2, 0), CYAN, 12)
		end
		fx.sound("whoosh", 0.5, 1.2)
	end,
	serpent = function(fx: any, info: any)
		if fx.playing then
			fx.banner("THE SERPENT IS COMING! RUN!", RED)
			fx.vignette(RED, 0.6, 1.4)
			fx.shake(0.4, 0.8)
		end
		fx.sound("roar", 0.6)
		fx.impact(info.pos, { size = 1.6, color = CYAN, sound = "splash" })
	end,
	serpentbite = function(fx: any, info: any)
		stateOf(fx).bite = os.clock()
		if isMe(fx, info.id) then
			back(fx, info.pos, "GULP! The serpent spat you back", RED, "gulp")
		else
			fx.impact(info.pos, { size = 1.2, color = CYAN, sound = "chomp" })
			fx.float(info.pos, info.name .. " got caught!", RED)
		end
	end,
	lead = function(fx: any, info: any)
		if isMe(fx, info.id) then
			fx.banner("YOU TAKE THE LEAD!", GOLD)
			fx.sound("fanfare", 0.4)
			fx.kick(5, 0.4)
		else
			fx.score(info.name .. " leads!", CYAN)
		end
	end,
	finish = function(fx: any, info: any)
		fx.fireworks(race.at(race.finishD + 6, 0, 34), { GOLD, CYAN, RED }, if info.place == 1 then 4 else 2)
		fx.impact(info.pos, { size = 1.3, color = GOLD, frame = isMe(fx, info.id), sound = "impact" })
		if isMe(fx, info.id) then
			fx.score(string.format("%.1fs", info.time), GOLD)
			fx.banner(if info.record then "NEW BEST TIME!" elseif info.place == 1 then "FIRST PLACE!" else "FINISHED #" .. info.place .. "!", GOLD)
			fx.confetti({ GOLD, CYAN, WHITE }, if info.gold or info.record then 60 else 30)
			fx.sound("jackpot", 0.5)
			fx.flash(GOLD, 0.35, 0.4)
		else
			fx.banner(string.format("%s: #%d in %.1fs", info.name, info.place, info.time), WHITE)
		end
	end,
}

function Act.update(fx: any, info: any)
	if not info.sd then
		return
	end
	local st = stateOf(fx)
	st.goalD, st.goalX, st.dive = info.sd, info.sx or 0, info.sdive == true
	if not st.snake then
		st.d, st.x = st.goalD, st.goalX
		st.snake = serpent(fx, 1)
		fx.tick(function(dt, t)
			if not st.snake then
				return true
			end
			local k = math.min(1, dt * 7)
			st.d += (st.goalD - st.d) * k
			st.x += (st.goalX - st.x) * k
			-- harmless = it swims low, under the course
			st.dip += ((if st.dive then 15 else 0) - st.dip) * math.min(1, dt * 3)
			local since = os.clock() - st.bite
			st.snake.jaw(if since < 0.4 then 1 - since / 0.4 elseif st.dive then 0 else 0.45 + 0.3 * math.sin(t * 3))
			st.snake.draw(swim(st.d, st.x, st.dip, t))
			return false
		end)
	end
	-- close behind you: the edges close in and your heart beats
	local gap = info.gap
	if gap and gap < 34 and not st.dive and os.clock() - st.beatAt > 0.9 then
		st.beatAt = os.clock()
		fx.vignette(RED, 0.75 - gap / 60, 0.9)
		fx.sound("heartbeat", 0.6)
	end
end

function Act.stop(fx: any)
	local st = states[fx]
	if st then
		if st.snake then
			st.snake.destroy()
			st.snake = nil
		end
		states[fx] = nil
	end
end

return Act
