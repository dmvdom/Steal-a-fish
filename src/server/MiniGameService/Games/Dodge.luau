-- Shark Dodge on the Reef Ring: red warning circles appear, then giant sharks crash down on them.
-- 3 hearts each; more sharks the longer it goes, and some aim at survivors. Standing on a boulder
-- saves you from one slam, then the boulder cracks. The last 15 s are a frenzy: a line of sharks
-- sweeps across every wave. A Bubble Shield blocks a hit.
--   * CLOSE CALL: a shark that lands right beside you without touching you adds to your streak; a
--     hit ends it. Close calls decide between players with the same hearts.
--   * MEGA JAW, twice a round: a giant shadow in the middle (get out!), the bite, then one shock
--     ring runs outwards: jump over it (or stand on a boulder).
--   * GOLDEN HEART: appears when somebody has lost a heart; gives one back, to a hurt player only.
local TweenService = game:GetService("TweenService")

local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Dodge = {}

local rng = Random.new()
local HIT_RADIUS = 8
local WARN_TIME = 1.3
local CLOSE = 5 -- this near the edge of a slam (outside it) is a close call
local MAX_HEARTS = 3
local JAW = { radius = 17, delay = 2.6, speed = 30 }
local RING_HIGH = 4.6 -- your root this far above the floor is over the ring (standing it is about 3)
local HEART_TIME = 12

function Dodge.spawn(round, i: number, n: number): CFrame
	return round:ringSpot(i, n, 22)
end

-- boulders live in the map (DodgeArena/Boulders); every part carries its boulder's Index
local function boulderFolder(): Folder?
	local island = workspace:FindFirstChild("Map") and workspace.Map:FindFirstChild("MiniGameIsland")
	local arena = island and island:FindFirstChild("DodgeArena")
	return arena and arena:FindFirstChild("Boulders") :: Folder?
end

local function setBoulder(folder: Folder?, index: number?, intact: boolean)
	if not folder then
		return
	end
	for _, part in folder:GetChildren() do
		if part:IsA("BasePart") and (index == nil or part:GetAttribute("Index") == index) then
			part.CanCollide = intact
			if intact then
				part.Transparency = 0
			else
				TweenService:Create(part, TweenInfo.new(0.4), { Transparency = 1 }):Play()
			end
		end
	end
end

function Dodge.prepare(round)
	setBoulder(boulderFolder(), nil, true)
end

function Dodge.run(round)
	local hearts: { [Player]: number } = {}
	for _, p in round.players do
		hearts[p] = MAX_HEARTS
	end
	local streak: { [Player]: number } = {}
	local calls: { [Player]: number } = {} -- close calls all round long
	local zone = round.zone
	local centre = zone.arena.Position
	local R = zone.arenaRadius
	Powerups.startSpawner(round, { "Shield", "Turbo", "Shield", "Spring" }, function()
		return round:floorPoint(0.1, 0.8)
	end, 6, 3)

	local safeUntil: { [Player]: number } = {}
	local function hit(p: Player, from: Vector3)
		if not round.active[p] or os.clock() < (safeUntil[p] or 0) then
			return
		end
		if Powerups.has(p, "Shield") then
			Powerups.consume(p, "Shield")
			Net.notify(p, "POP! Your Bubble Shield saved you!", Color3.fromRGB(140, 225, 255), "big")
			return
		end
		hearts[p] -= 1
		streak[p] = 0
		safeUntil[p] = os.clock() + 1.5 -- a moment to recover after a hit
		Net.MiniGame:FireClient(p, "hit", { g = round.id, from = from, hearts = hearts[p] })
		Powerups.emote(p, "Dizzy", 1.1)
		if hearts[p] <= 0 then
			round:eliminate(p, "The shark got you! You're out.")
		end
	end

	local boulders = boulderFolder()
	local intact: { [number]: BasePart } = {}
	if boulders then
		for _, part in boulders:GetChildren() do
			if part.Name == "Boulder" then
				intact[part:GetAttribute("Index")] = part
			end
		end
	end
	-- which intact boulder (if any) the player is standing on
	local function standingOn(hrp: BasePart): number?
		for i, b in intact do
			local rel = b.CFrame:PointToObjectSpace(hrp.Position)
			if math.abs(rel.X) < b.Size.X / 2 + 0.8 and math.abs(rel.Z) < b.Size.Z / 2 + 0.8 and rel.Y > b.Size.Y / 2 - 0.5 and rel.Y < b.Size.Y / 2 + 7 then
				return i
			end
		end
		return nil
	end

	local folder = Instance.new("Folder")
	folder.Name = "Warnings"
	folder.Parent = round.folder

	-- falling off costs a heart and puts you back on
	local function catchFallers()
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and hrp.Position.Y < centre.Y - 25 then
				hit(p, hrp.Position)
				if round.active[p] then
					round:respawn(p, round:ringSpot(rng:NextInteger(1, 8), 8, 30))
				end
			end
		end
	end
	local function sendState()
		local board = {}
		for _, p in round.players do
			if not round.left[p] then
				table.insert(board, { name = p.DisplayName, value = if round.active[p] then string.rep("<3 ", hearts[p]) else "OUT" })
			end
		end
		for _, p in round.players do
			if p.Parent and not round.left[p] then
				Net.MiniGame:FireClient(p, "state", {
					g = round.id,
					timeLeft = round:timeLeft(),
					board = board,
					hearts = hearts[p],
					stat = if round.active[p] then "Hearts: " .. string.rep("<3 ", hearts[p]) else "You're out - watch the rest!",
					mine = "Close calls: " .. (calls[p] or 0),
				})
			end
		end
	end

	---- golden heart ----
	local heart: { pos: Vector3, untilT: number }? = nil
	local heartsLeft, nextHeart = 2, round.duration * 0.62 -- seconds left on the clock when it may come
	local function tickHeart()
		local now = os.clock()
		if heart then
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp and hearts[p] < MAX_HEARTS and Vector3.new(hrp.Position.X - heart.pos.X, 0, hrp.Position.Z - heart.pos.Z).Magnitude < 5.5 and math.abs(hrp.Position.Y - heart.pos.Y) < 10 then
					hearts[p] += 1
					round:fireNear("hearttaken", { pos = heart.pos, by = p.DisplayName, userId = p.UserId })
					Net.MiniGame:FireClient(p, "heartgot", { g = round.id, hearts = hearts[p] })
					heart = nil
					return
				end
			end
			if now > (heart :: any).untilT then
				round:fireNear("heartgone", {})
				heart = nil
			end
		elseif heartsLeft > 0 and round:timeLeft() < nextHeart and round:timeLeft() > 6 then
			for _, p in round.players do
				if round.active[p] and hearts[p] < MAX_HEARTS then
					heartsLeft -= 1
					nextHeart = round:timeLeft() - 18
					heart = { pos = round:floorPoint(0.35, 0.75), untilT = now + HEART_TIME }
					round:fireNear("heart", { pos = (heart :: any).pos, seconds = HEART_TIME })
					return
				end
			end
		end
	end

	---- mega jaw ----
	-- up[p] = the last moment p was above the ring; asked a little late, so a jump made in time on
	-- a slow connection still counts
	local up: { [Player]: number } = {}
	local function pauseFor(seconds: number, each: ((number) -> ())?)
		local untilT = os.clock() + seconds
		while os.clock() < untilT and round:activeCount() > 0 do
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp and hrp.Position.Y - centre.Y > RING_HIGH then
					up[p] = os.clock()
				end
			end
			if each then
				each(os.clock())
			end
			tickHeart()
			task.wait(0.05)
		end
	end
	local function megaJaw()
		round:fireNear("jawwarn", { pos = centre, radius = JAW.radius, delay = JAW.delay })
		sendState()
		pauseFor(JAW.delay)
		round:fireNear("jawbite", { pos = centre, radius = JAW.radius, speed = JAW.speed, reach = R })
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and Vector3.new(hrp.Position.X - centre.X, 0, hrp.Position.Z - centre.Z).Magnitude <= JAW.radius and math.abs(hrp.Position.Y - centre.Y) < 16 then
				hit(p, centre)
			end
		end
		sendState()
		local t0 = os.clock()
		local crossed: { [Player]: number } = {}
		local judged: { [Player]: boolean } = {}
		pauseFor((R - JAW.radius) / JAW.speed + 0.35, function(now)
			local r = JAW.radius + (now - t0) * JAW.speed
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if not hrp or judged[p] then
					continue
				end
				if crossed[p] then
					if now - crossed[p] >= 0.2 then
						judged[p] = true
						if now - (up[p] or 0) > 0.4 and not standingOn(hrp) then
							hit(p, centre)
						elseif os.clock() >= (safeUntil[p] or 0) then
							Net.MiniGame:FireClient(p, "ringclear", { g = round.id })
						end
					end
				elseif Vector3.new(hrp.Position.X - centre.X, 0, hrp.Position.Z - centre.Z).Magnitude <= r then
					crossed[p] = now
				end
			end
		end)
		catchFallers()
	end
	-- before the frenzy, at a different moment every round (counted in seconds left)
	local jaws = { round.duration * rng:NextNumber(0.56, 0.64), round.duration * rng:NextNumber(0.32, 0.38) }

	while round:timeLeft() > 0 and round:activeCount() > 0 do
		if jaws[1] and round:timeLeft() <= jaws[1] then
			table.remove(jaws, 1)
			megaJaw()
			sendState()
			pauseFor(0.4)
			continue
		end
		local elapsed = round.duration - round:timeLeft()
		local count = 4 + math.floor(elapsed / 9)
		local targets = {}
		for _ = 1, count do
			table.insert(targets, round:floorPoint(0, 0.92))
		end
		-- sweeping lines of sharks later on, every wave in the final frenzy
		local frenzy = round:timeLeft() <= 15
		if frenzy then
			round:fire("frenzy", {})
		end
		if (elapsed > 25 and rng:NextNumber() < 0.35) or frenzy then
			local a = rng:NextNumber(0, math.pi * 2)
			local dir = Vector3.new(math.cos(a), 0, math.sin(a))
			local side = Vector3.new(-dir.Z, 0, dir.X)
			local off = rng:NextNumber(-R * 0.5, R * 0.5)
			for k = -4, 4 do
				table.insert(targets, centre + side * off + dir * (k * 14))
			end
		end
		local aimed = 0
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and aimed < 3 and rng:NextNumber() < 0.55 then
				aimed += 1
				table.insert(targets, Vector3.new(hrp.Position.X, centre.Y, hrp.Position.Z))
			end
		end
		for _, pos in targets do
			local w = Instance.new("Part")
			w.Name = "Warning"
			w.Shape = Enum.PartType.Cylinder
			w.Size = Vector3.new(0.3, HIT_RADIUS * 2, HIT_RADIUS * 2)
			w.CFrame = CFrame.new(pos + Vector3.new(0, 0.25, 0)) * CFrame.Angles(0, 0, math.rad(90))
			w.Color = Color3.fromRGB(255, 50, 50)
			w.Material = Enum.Material.Neon
			w.Transparency = 0.4
			w.Anchored = true
			w.CanCollide = false
			w.CanQuery = false
			w.CanTouch = false
			w.Parent = folder
		end
		round:fireNear("warn", { targets = targets, delay = WARN_TIME })
		pauseFor(WARN_TIME)
		folder:ClearAllChildren()
		round:fireNear("slam", { targets = targets })
		local near: { [Player]: boolean } = {}
		local struck: { [Player]: boolean } = {}
		for _, pos in targets do
			-- a slam that lands on a boulder cracks it, and whoever stands on it is spared
			local cracked: number? = nil
			for i, b in intact do
				if Vector3.new(b.Position.X - pos.X, 0, b.Position.Z - pos.Z).Magnitude <= HIT_RADIUS + 2 then
					cracked = i
					break
				end
			end
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp then
					local d = Vector3.new(hrp.Position.X - pos.X, 0, hrp.Position.Z - pos.Z).Magnitude
					local on = standingOn(hrp)
					if d > HIT_RADIUS and d <= HIT_RADIUS + CLOSE and not on then
						near[p] = true
					end
					if d <= HIT_RADIUS and math.abs(hrp.Position.Y - pos.Y) < 14 then
						struck[p] = true
						if on then
							cracked = on
							Net.notify(p, "The boulder took the hit! It cracked...", Color3.fromRGB(255, 220, 120))
						else
							hit(p, pos)
						end
					end
				end
			end
			if cracked and intact[cracked] then
				round:fireNear("crack", { pos = intact[cracked].Position })
				intact[cracked] = nil
				setBoulder(boulders, cracked, false)
			end
		end
		for p in near do
			if round.active[p] and not struck[p] and os.clock() >= (safeUntil[p] or 0) then
				streak[p] = (streak[p] or 0) + 1
				calls[p] = (calls[p] or 0) + 1
				Net.MiniGame:FireClient(p, "close", { g = round.id, n = streak[p] })
			end
		end
		catchFallers()
		sendState()
		pauseFor(0.35)
	end
	setBoulder(boulders, nil, true)
	-- results: survivors (most hearts first, then close calls), then whoever lasted longest
	local results = {}
	for _, p in round.players do
		local alive = round.active[p]
		local n = calls[p] or 0
		local tier = if alive and hearts[p] == MAX_HEARTS then "Gold" elseif alive then "Silver" else "Bronze"
		local heartText = if hearts[p] == 1 then "1 heart" else hearts[p] .. " hearts"
		table.insert(results, {
			player = p,
			value = if alive then 1000 + hearts[p] * 100 + math.min(n, 99) else round.outAt[p] or 0,
			text = if alive then heartText .. (if n > 0 then " +" .. n else "") else string.format("out at %ds", math.floor(round.outAt[p] or 0)),
			tier = tier,
		})
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	local first = results[1]
	local won = first ~= nil and round.active[first.player] == true
	if #round.players >= 2 and won then
		first.tier = "Gold"
	end
	round.finale = { won = won, reason = if won then "SURVIVED!" else "CHOMP!" }
	return results
end

return Dodge
