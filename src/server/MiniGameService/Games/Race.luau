-- Current Run on the Kelp Current Course: a race along a glowing current through a kelp forest to
-- a lighthouse. Kelp slalom over side currents, coral stepping stones, a bubble elevator (or the
-- ramp) up to a whirlpool spinner, giant clams that snap shut, jellies in the kelp, a crosscurrent
-- beam and a ramp jump to the finish. Falling, a jelly sting or a shut clam sends you back to your
-- last checkpoint. Finish under par for gold.
--   * CURRENT SERPENT: creeps up the course behind the last racer for as long as the clock runs. If it
--     catches you between checkpoints it drags you into the sea: you are out of the race. Then it drops
--     well back again.
--   * Boost Rings: run through one for a burst of speed.
--   * Your best time on this server is remembered: beat it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Race = {} -- (Kelp Current Course)

local race = Layout.race
local rng = Random.new()

local PAR = race.par - 3 -- the Boost Rings save about that much
local BOOST_TIME = 1.2 -- seconds of Turbo from a ring
local BOOST_AGAIN = 5 -- seconds until the same ring works for you again
-- rings you run through: d, x, floor height. None right before a hop: the burst is over by then.
local BOOST_RINGS = { { 34, 0, 0 }, { 154, -2, 0 }, { 181, 0, 18 }, { 322, 0, 18 }, { 441, 0, 21 } }
local RING_RADIUS = 5
local SERPENT_WAIT = 3 -- seconds before it shows up
local SERPENT_START = -55 -- where (d) it starts
-- It never stops coming while the clock runs: studs/s when it is this far behind the last racer. Close
-- behind you it creeps, and it creeps faster as the time runs out.
local SERPENT_PACE = { { 100, 24 }, { 55, 12 } }
local SERPENT_CREEP, SERPENT_HURRY = 4.5, 3
local SERPENT_WATCH = 11 -- near a checkpoint it waits this close behind you, jaws open
local SERPENT_GAP = 50 -- it drops back this far behind you after a catch, a fall or a sting
local SERPENT_REACH = 7 -- it catches you this far ahead of its nose
local SERPENT_SAFE = 14 -- nobody is caught this close to their checkpoint
local SINK_TIME = 0.75 -- seconds in the water before you are back at your checkpoint
local CATCH_TIME = 4 -- seconds of the scene where it drags you under (client/MiniActs/Race.caught)
local SERPENT_REST = 8 -- seconds it stays harmless after a catch
local best: { [number]: number } = {} -- best time by user id, this server

local function cpCFrame(idx: number, spread: number?): CFrame
	local cp = race.checkpoints[idx]
	local s = spread or 0
	return race.cf(cp[1], cp[2] + rng:NextNumber(-s, s), cp[3] + 3) * CFrame.Angles(0, 0, 0)
end

function Race.spawn(round, i: number, n: number): CFrame
	local cols = 6
	local x = ((i - 1) % cols - (cols - 1) / 2) * 4.5
	local d = 8 + math.floor((i - 1) / cols) * 5
	local _ = n
	return race.cf(d, x, 3)
end

function Race.inBounds(round, pos: Vector3): boolean
	local rel = race.origin:PointToObjectSpace(pos)
	return -rel.Z > -60 and -rel.Z < 560 and math.abs(rel.X) < 120
end

local function clamFolder(): Folder?
	local island = workspace:FindFirstChild("Map") and workspace.Map:FindFirstChild("MiniGameIsland")
	local course = island and island:FindFirstChild("RaceCourse")
	return course and course:FindFirstChild("Clams") :: Folder?
end

-- top shells (or another part) by clam index
local function clamTops(name: string?): { [number]: BasePart }
	local tops = {}
	local folder = clamFolder()
	if folder then
		for _, part in folder:GetChildren() do
			if part.Name == (name or "ClamTop") then
				tops[part:GetAttribute("Index")] = part
			end
		end
	end
	return tops
end

-- "open" | "warn" | "shut" for clam c at time t
local function clamState(c, t: number): string
	local u = (t / race.clamCycle + c[3]) % 1
	local shutFrom = 1 - race.clamShut / race.clamCycle
	local warnFrom = shutFrom - race.clamWarn / race.clamCycle
	return if u >= shutFrom then "shut" elseif u >= warnFrom then "warn" else "open"
end

local OPENNESS = { open = 1, warn = 0.6, shut = 0 }
local MOVE_TIME = { open = 0.6, warn = race.clamWarn, shut = race.clamSnap }
local CLAM_GLOW = { open = Color3.fromRGB(255, 225, 240), warn = Color3.fromRGB(255, 120, 90), shut = Color3.fromRGB(255, 70, 70) } -- the inside turns red in time

function Race.prepare(round)
	-- the opening flight and the photo finish look at the far end: have it there in time
	for _, p in round.players do
		task.spawn(function()
			pcall(function()
				p:RequestStreamAroundAsync(Layout.race.cf(Layout.race.finishD, 0, 30).Position, 3)
			end)
		end)
	end
	for i, top in clamTops() do
		top.CFrame = race.clamTopCF(race.clams[i], 1)
	end
end

function Race.run(round)
	local tops, inners = clamTops(), clamTops("ClamInner")
	local shown: { [number]: string } = {}
	local shutAt: { [number]: number } = {}
	local progress: { [Player]: number } = {}
	local checkpoint: { [Player]: number } = {}
	local finished: { [Player]: number } = {}
	local sinking: { [Player]: number } = {} -- in the water: when they go back
	local caught: { [Player]: number } = {} -- in its jaws: when they are out
	local anyCaught = false
	local order: { Player } = {}
	for _, p in round.players do
		progress[p] = 0
		checkpoint[p] = 0
	end
	-- power-ups wait at the checkpoints
	local spots = { race.at(16, -9, 0), race.at(16, 9, 0), race.at(160, 8, 0), race.at(246, -6, 18), race.at(388, 6, 18) }
	Powerups.startSpawner(round, { "Turbo", "Spring", "Turbo", "Shield" }, function()
		return spots[rng:NextInteger(1, #spots)]
	end, 7, 4)

	-- the serpent
	local snake = { d = SERPENT_START, x = 0, goal = nil :: number?, rest = round.t0 + SERPENT_WAIT, seen = false }
	local function dropBack(d: number)
		local behind = d - SERPENT_GAP
		if snake.d > behind then
			snake.goal = math.min(snake.goal or math.huge, behind)
		end
	end
	local ringList = {}
	for i, ring in BOOST_RINGS do
		ringList[i] = race.at(ring[1], ring[2], ring[3] + 4.5)
	end
	round:fireNear("boostrings", { list = ringList })
	local ringAt: { [Player]: { [number]: number } } = {}
	local leader: Player? = nil
	local leadAt = 0
	local lastTick = os.clock()

	local endAt = math.huge
	while round:timeLeft() > 0 and os.clock() < endAt do
		task.wait(0.08)
		local now = os.clock()
		local dt = math.min(now - lastTick, 0.3)
		lastTick = now
		local lastD, lastX = math.huge, 0 -- the racer furthest behind
		local lastSafe = false -- ... who is still at a checkpoint
		-- clams open, warn (start closing), snap shut
		local clamNow = {}
		for i, c in race.clams do
			local st = clamState(c, now - round.t0)
			clamNow[i] = st
			local top = tops[i]
			if top and shown[i] ~= st then
				shown[i] = st
				shutAt[i] = now
				if inners[i] then
					inners[i].Color = CLAM_GLOW[st]
				end
				TweenService:Create(top, TweenInfo.new(MOVE_TIME[st], if st == "shut" then Enum.EasingStyle.Quad else Enum.EasingStyle.Sine, if st == "shut" then Enum.EasingDirection.In else Enum.EasingDirection.Out), { CFrame = race.clamTopCF(c, OPENNESS[st]) }):Play()
			end
		end
		local racing = 0
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and finished[p] and race.inSea(hrp.Position) then
				round:respawn(p, race.cf(race.finishD + 6, 0, race.finishY + 7)) -- jumped off the finish
			end
			if not hrp or finished[p] then
				continue
			end
			racing += 1
			if caught[p] then
				if now >= caught[p] then
					caught[p] = nil
					racing -= 1
					round:hold(p, false)
					round:eliminate(p, nil, 0)
				end
				continue
			end
			if sinking[p] then
				if now >= sinking[p] then
					sinking[p] = nil
					round:respawn(p, cpCFrame(checkpoint[p], 3))
					Net.MiniGame:FireClient(p, "raceback", { g = round.id, index = checkpoint[p] })
				end
				continue
			end
			local rel = race.origin:PointToObjectSpace(hrp.Position)
			local d, x, y = -rel.Z, rel.X, rel.Y
			-- checkpoints
			local nextCp = race.checkpoints[checkpoint[p] + 1]
			if nextCp and d >= nextCp[1] - 4 and math.abs(y - nextCp[3]) < 8 then
				checkpoint[p] += 1
				Net.MiniGame:FireClient(p, "checkpoint", { g = round.id, index = checkpoint[p] })
			end
			-- jellyfish
			local zapped = false
			for _, j in race.jellies do
				local dd = Vector2.new(d - j[1], x - j[2]).Magnitude
				if dd < race.jellyRadius and y > race.jellyY - 1 and y < race.jellyY + 7 then
					zapped = true
					break
				end
			end
			local chomped = false
			for i, c in race.clams do
				if clamNow[i] == "shut" and now - (shutAt[i] or 0) >= race.clamSnap and Vector2.new(d - c[1], x - c[2]).Magnitude < race.clamBite and y > race.jellyY - 1 and y < race.jellyY + 6 then
					chomped = true
					break
				end
			end
			local cpD = race.checkpoints[checkpoint[p]][1]
			if chomped then
				Net.MiniGame:FireClient(p, "chomp", { g = round.id, pos = hrp.Position })
				Powerups.emote(p, "Dizzy", 0.9)
				dropBack(cpD)
				round:respawn(p, cpCFrame(checkpoint[p], 3))
				continue
			end
			if zapped then
				Net.MiniGame:FireClient(p, "zap", { g = round.id, pos = hrp.Position })
				Powerups.emote(p, "Dizzy", 0.9)
				dropBack(cpD)
				round:respawn(p, cpCFrame(checkpoint[p], 3))
				continue
			end
			if y < race.fallY then
				-- into the sea: everyone sees the splash
				round:fireNear("racefall", { id = p.UserId, pos = race.at(d, x, race.seaY) })
				Powerups.emote(p, "Flail", SINK_TIME)
				dropBack(cpD)
				sinking[p] = now + SINK_TIME
				continue
			end
			-- the serpent's jaws
			if now >= snake.rest and not snake.goal and d > cpD + SERPENT_SAFE and snake.d + SERPENT_REACH >= d then
				if Powerups.has(p, "Shield") then
					Powerups.consume(p, "Shield")
					Net.notify(p, "Your Bubble Shield popped - the serpent let go!", Color3.fromRGB(140, 225, 255))
					dropBack(d)
				else
					-- got you: into the sea with you, no way back
					anyCaught = true
					caught[p] = now + CATCH_TIME
					round:hold(p, true)
					round:fireNear("serpentbite", { id = p.UserId, name = p.DisplayName, pos = hrp.Position, seconds = CATCH_TIME })
					Powerups.emote(p, "Flail", CATCH_TIME)
					dropBack(d)
				end
				snake.rest = now + SERPENT_REST
				continue
			end
			if d < lastD then
				lastD, lastX = d, x
				lastSafe = d <= cpD + SERPENT_SAFE
			end
			-- boost rings
			for i, ring in BOOST_RINGS do
				if math.abs(d - ring[1]) < 3.5 and math.abs(x - ring[2]) < RING_RADIUS and y > ring[3] - 1 and y < ring[3] + 11 then
					local mine = ringAt[p] or {}
					ringAt[p] = mine
					if now >= (mine[i] or 0) then
						mine[i] = now + BOOST_AGAIN
						p:SetAttribute("PU_Turbo", math.max(p:GetAttribute("PU_Turbo") or 0, workspace:GetServerTimeNow() + BOOST_TIME))
						Net.MiniGame:FireClient(p, "boostring", { g = round.id, index = i, pos = ringList[i] })
					end
				end
			end
			progress[p] = math.max(progress[p], checkpoint[p] * 1000 + d)
			if d >= race.finishD and y >= race.finishY then
				finished[p] = now - round.t0
				table.insert(order, p)
				Powerups.emote(p, "Victory")
				local before = best[p.UserId]
				local record = before ~= nil and finished[p] < before
				if not before or record then
					best[p.UserId] = finished[p]
				end
				round:fireNear("finish", { id = p.UserId, name = p.DisplayName, place = #order, time = finished[p], record = record, before = before, gold = finished[p] <= PAR, pos = hrp.Position })
				Net.notify(p, string.format("FINISHED #%d in %.1fs!", #order, finished[p]), Color3.fromRGB(255, 230, 90), "banner")
				if #round.players >= 2 and #order == 1 then
					endAt = now + 30 -- everyone else gets 30 more seconds
				end
			end
		end
		if racing == 0 then
			break
		end
		-- the serpent swims (or drops back)
		if snake.goal then
			snake.d = math.max(snake.goal, snake.d - 70 * dt)
			if snake.d <= snake.goal then
				snake.goal = nil
			end
		elseif lastD < math.huge and now >= round.t0 + SERPENT_WAIT then
			if not snake.seen then
				snake.seen = true
				round:fireNear("serpent", { pos = race.at(snake.d, 0, 0) })
			end
			local gap = lastD - snake.d
			-- never on top of somebody while it is harmless
			local stop = if now < snake.rest then 25 elseif lastSafe then SERPENT_WATCH else 0
			local pace = SERPENT_CREEP + SERPENT_HURRY * math.clamp((now - round.t0) / round.duration, 0, 1)
			for _, step in SERPENT_PACE do
				if gap > step[1] then
					pace = step[2]
					break
				end
			end
			snake.d += math.clamp(gap - stop, 0, pace * dt)
			snake.x += math.clamp(lastX - snake.x, -10 * dt, 10 * dt)
		end
		-- who leads
		if #round.players >= 2 and #order == 0 and now - leadAt > 5 then
			local top, far = nil, 60
			for _, p in round.players do
				if round.active[p] and progress[p] > far then
					top, far = p, progress[p]
				end
			end
			if top and top ~= leader then
				leader = top
				leadAt = now
				round:fire("lead", { id = top.UserId, name = top.DisplayName })
			end
		end
		local board = {}
		for i, p in order do
			table.insert(board, { name = p.DisplayName, value = string.format("#%d %.1fs", i, finished[p]), sort = 1e7 - i })
		end
		for _, p in round.players do
			if not finished[p] then
				table.insert(board, { name = p.DisplayName, value = "CP " .. checkpoint[p], sort = progress[p] })
			end
		end
		table.sort(board, function(a, b)
			return a.sort > b.sort
		end)
		for _, p in round.players do
			if p.Parent and not round.left[p] then
				local hrp = if finished[p] or not round.active[p] then nil else Powerups.hrp(p)
				local rel = if hrp then race.origin:PointToObjectSpace(hrp.Position) else nil
				local stat = if finished[p] then string.format("Finished in %.1fs!", finished[p]) else string.format("Checkpoint %d / %d", checkpoint[p], #race.checkpoints)
				Net.MiniGame:FireClient(p, "state", {
					g = round.id,
					timeLeft = math.min(round:timeLeft(), endAt - now),
					board = board,
					stat = stat,
					mine = string.format("Par for GOLD: %ds", PAR) .. (if best[p.UserId] then string.format("  Best: %.1fs", best[p.UserId]) else ""),
					sd = if snake.seen then snake.d else nil,
					sx = snake.x,
					sdive = snake.goal ~= nil or now < snake.rest,
					d = if rel then -rel.Z else nil,
					cp = checkpoint[p],
					gap = if rel and snake.seen then -rel.Z - snake.d else nil,
				})
			end
		end
	end
	for p in caught do -- the clock ran out in the middle of it
		round:hold(p, false)
	end
	for i, top in tops do
		top.CFrame = race.clamTopCF(race.clams[i], 1)
		if inners[i] then
			inners[i].Color = CLAM_GLOW.open
		end
	end
	local close = #order >= 2 and finished[order[2]] - finished[order[1]] < 1.5
	round.finale = {
		won = #order > 0,
		reason = if close then string.format("PHOTO FINISH! %.2fs apart", finished[order[2]] - finished[order[1]]) elseif #order > 0 then string.format("Home in %.1fs!", finished[order[1]]) elseif anyCaught then "The serpent got everyone!" else "The current wins this time!",
		pos = race.at(race.finishD, 0, 31),
	}
	local results = {}
	for i, p in order do
		local t = finished[p]
		local tier = if t <= PAR or (i == 1 and #round.players >= 2) then "Gold" else "Silver"
		table.insert(results, { player = p, value = 1e7 - i, text = string.format("%.1fs", t), tier = tier })
	end
	local rest = {}
	for _, p in round.players do
		if not finished[p] then
			table.insert(rest, { player = p, value = progress[p], text = "CP " .. checkpoint[p], tier = "Bronze" })
		end
	end
	table.sort(rest, function(a, b)
		return a.value > b.value
	end)
	for _, r in rest do
		table.insert(results, r)
	end
	return results
end

return Race
