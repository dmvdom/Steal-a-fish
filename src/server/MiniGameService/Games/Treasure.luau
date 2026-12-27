-- Treasure Rush in Wreck Cove: coins (1) rain onto the sand and the deck, gems (3) appear up the
-- mast, and every 15 s a gold chest (10) turns up in the hold with a beam of light over it. Run
-- them over to collect. Pearl Magnet pulls treasure in, Double Points doubles it, Ink Bomb slows
-- rivals. The stern cannon fires you to the bow.
--   * Streak: keep picking things up without a pause and coins and gems pay x2, then x3.
--   * Once a round the GHOST GALLEON sails past the far side and fires gold: every shot has a
--     marked landing spot on the sand (it hurts nobody) and bursts into treasure.
local CollectionService = game:GetService("CollectionService")
local TweenService = game:GetService("TweenService")

local Layout = require(game:GetService("ReplicatedStorage").Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Treasure = {}

local rng = Random.new()
local GOLD_AT, SILVER_AT = 90, 38
local STREAK_WINDOW = 1.5 -- seconds you have for the next pick-up
local STREAK_X2, STREAK_X3 = 8, 18 -- pick-ups in a row
local GALLEON_AT = { 24, 29 } -- seconds into the round (random between the two)
local GALLEON_TIME = 10 -- seconds she takes to sail past
local GALLEON_FIRST = 2.6 -- seconds until her first shot
local GALLEON_GAP = 0.5 -- seconds between shots
local GALLEON_FLIGHT = 1.4 -- seconds the landing spot is marked before the shot lands
local GALLEON_SHOTS, GALLEON_PER_PLAYER, GALLEON_MAX = 5, 0.6, 11
local LIFETIME = 14
local KINDS = {
	coin = { prop = "Coin", points = 1, scale = 1, lift = 1.6 },
	gem = { prop = "Gem", points = 3, scale = 1.1, lift = 1.8 },
	chest = { prop = "GiftChest", points = 10, scale = 0.6, lift = 0 },
}
local W = Layout.wreck

function Treasure.spawn(round, i: number, n: number): CFrame
	return round:ringSpot(i, n, 50)
end

local function inHull(round, p: Vector3): boolean
	local rel = round.zone.arena:PointToObjectSpace(p)
	return rel.X > -35 and rel.X < 39 and math.abs(rel.Z - W.shipZ) < W.beam / 2 + 3
end

-- where a treasure of this kind turns up, and how far it falls in from
local function spot(round, kind: string): (Vector3, number)
	local half = W.beam / 2 - 1.5
	if kind == "chest" then
		-- in the hold, clear of the hatch ladder
		local x = rng:NextNumber(-26, 24)
		if math.abs(x - W.hatch[1]) < 4 then
			x += 9
		end
		return Layout.shipAt(x, 0.4, rng:NextNumber(-half + 1, half - 1)), 3
	elseif kind == "gem" and rng:NextNumber() < 0.6 then
		-- up the mast: the yard or the crow's nest
		if rng:NextNumber() < 0.6 then
			return Layout.shipAt(W.mastX + rng:NextNumber(-3, 3), W.yardY, rng:NextNumber(-3, 3)), 3
		end
		return Layout.shipAt(W.mastX + rng:NextNumber(-2.4, 2.4), W.nestY, rng:NextNumber(-2.4, 2.4)), 3
	end
	if rng:NextNumber() < 0.35 then
		-- on deck (quarterdeck sometimes)
		if rng:NextNumber() < 0.2 then
			return Layout.shipAt(rng:NextNumber(-30, -22), W.sternDeckY, rng:NextNumber(-half, half)), 25
		end
		local x = rng:NextNumber(-18, 27)
		if math.abs(x - W.hatch[1]) < 4 then
			x = W.hatch[1] + 6
		end
		return Layout.shipAt(x, W.deckY, rng:NextNumber(-half, half)), 25
	end
	for _ = 1, 12 do
		local p = round:floorPoint(0.15, 0.88)
		if not inHull(round, p) then
			return p, 30
		end
	end
	return round:floorPoint(0.7, 0.88), 30
end

local function streakMult(n: number): number
	return if n >= STREAK_X3 then 3 elseif n >= STREAK_X2 then 2 else 1
end

function Treasure.run(round)
	local score: { [Player]: number } = {}
	local streak: { [Player]: number } = {}
	local pickedAt: { [Player]: number } = {}
	for _, p in round.players do
		score[p] = 0
		streak[p] = 0
		pickedAt[p] = 0
	end
	local items: { [BasePart]: { kind: string, born: number, ready: number } } = {}
	local chestOut = false
	Powerups.startSpawner(round, { "Magnet", "Double", "Turbo", "Ink" }, function()
		local p = spot(round, "coin")
		return p
	end, 5, 4)

	-- `base` + `from`: a treasure that pops out of a galleon shot instead of raining down
	local function drop(kind: string, base: Vector3?, from: Vector3?)
		local k = KINDS[kind]
		local fall = 0
		if not base then
			base, fall = spot(round, kind)
		end
		local at = (base :: Vector3) + Vector3.new(0, k.lift, 0)
		local start = from or (at + Vector3.new(0, fall, 0))
		local flight = if from then 0.4 else 0.9
		local part = Instance.new("Part")
		part.Name = "Treasure"
		part.Size = Vector3.new(2, 2, 2)
		part.Transparency = 1
		part.Anchored = true
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.CFrame = CFrame.new(start) * CFrame.Angles(0, rng:NextNumber(0, 6.28), 0)
		part:SetAttribute("FollowProp", k.prop)
		part:SetAttribute("FollowClip", if kind == "chest" then "Idle" else "Idle")
		part:SetAttribute("FollowScale", k.scale)
		part:SetAttribute("FollowSmooth", 25)
		part.Parent = round.folder
		CollectionService:AddTag(part, "MGFollow")
		TweenService:Create(part, TweenInfo.new(flight, Enum.EasingStyle.Quad, if from then Enum.EasingDirection.Out else Enum.EasingDirection.In), { CFrame = CFrame.new(at) * part.CFrame.Rotation }):Play()
		items[part] = { kind = kind, born = os.clock(), ready = os.clock() + flight }
		if kind == "chest" then
			chestOut = true
			-- a beam of light so everyone can see where it is
			local beam = Instance.new("Part")
			beam.Name = "ChestBeam"
			beam.Shape = Enum.PartType.Cylinder
			beam.Size = Vector3.new(60, 3, 3)
			beam.CFrame = CFrame.new(at + Vector3.new(0, 30, 0)) * CFrame.Angles(0, 0, math.rad(90))
			beam.Color = Color3.fromRGB(255, 220, 90)
			beam.Material = Enum.Material.Neon
			beam.Transparency = 0.45
			beam.Anchored = true
			beam.CanCollide = false
			beam.CanQuery = false
			beam.CanTouch = false
			beam.CastShadow = false
			beam.Parent = part
			round:fireNear("chest", { pos = at })
		end
	end

	-- the Ghost Galleon: works out all her shots when she turns up
	local galleonAt = os.clock() + rng:NextNumber(GALLEON_AT[1], GALLEON_AT[2])
	local shots: { { fire: number, land: number, pos: Vector3, from: Vector3, fired: boolean } } = {}
	local function callGalleon(now: number)
		local side = if rng:NextNumber() < 0.5 then 1 else -1
		local a = Layout.arenaAt("Treasure", -150 * side, 2, -104)
		local b = Layout.arenaAt("Treasure", 150 * side, 2, -104)
		local n = math.min(GALLEON_MAX, math.floor(GALLEON_SHOTS + #round.players * GALLEON_PER_PLAYER))
		local spots: { Vector3 } = {}
		for i = 1, n do
			local p = round:floorPoint(0.3, 0.85)
			for _ = 1, 25 do
				local clear = not inHull(round, p)
				for _, o in spots do
					clear = clear and (o - p).Magnitude > 13
				end
				if clear then
					break
				end
				p = round:floorPoint(0.3, 0.85)
			end
			if inHull(round, p) then
				continue
			end
			table.insert(spots, p)
			local fire = GALLEON_FIRST + (i - 1) * GALLEON_GAP
			table.insert(shots, { fire = now + fire, land = now + fire + GALLEON_FLIGHT, pos = p, from = a:Lerp(b, fire / GALLEON_TIME) + Vector3.new(0, 9, 0), fired = false })
		end
		round:fireNear("galleon", { from = a, to = b, seconds = GALLEON_TIME, shots = #shots })
	end

	local nextDrop = 0
	local nextChest = os.clock() + 12
	local last = os.clock()
	while round:timeLeft() > 0 do
		task.wait(0.1)
		local now = os.clock()
		local dt = now - last
		last = now
		if now >= nextDrop then
			nextDrop = now + 1
			for _ = 1, 3 + #round.players do
				drop(if rng:NextNumber() < 0.22 then "gem" else "coin")
			end
		end
		if not chestOut and now >= nextChest then
			nextChest = now + 15
			drop("chest")
		end
		if now >= galleonAt then
			galleonAt = math.huge
			callGalleon(now)
		end
		for i = #shots, 1, -1 do
			local s = shots[i]
			if not s.fired and now >= s.fire then
				s.fired = true
				round:fireNear("goldshot", { from = s.from, pos = s.pos, seconds = math.max(0.1, s.land - now) })
			elseif now >= s.land then
				table.remove(shots, i)
				for k = 0, 3 do
					local a = k * math.pi / 2 + rng:NextNumber(0, 1.2)
					local at = s.pos + Vector3.new(math.cos(a), 0, math.sin(a)) * rng:NextNumber(2.5, 4.5)
					drop(if k == 0 then "gem" else "coin", at, s.pos + Vector3.new(0, 1, 0))
				end
			end
		end
		-- collect (Magnet pulls things in first)
		for part, info in items do
			if not part.Parent or now - info.born > LIFETIME then
				items[part] = nil
				if info.kind == "chest" then
					chestOut = false
				end
				part:Destroy()
				continue
			end
			if now < info.ready then
				continue -- still falling
			end
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if not hrp then
					continue
				end
				local d = (hrp.Position - part.Position).Magnitude
				if Powerups.has(p, "Magnet") and d < 20 and d > 4 then
					part.CFrame = CFrame.new(part.Position + (hrp.Position - part.Position).Unit * math.min(d, 45 * dt)) * part.CFrame.Rotation
					d = (hrp.Position - part.Position).Magnitude
				end
				if d < (if info.kind == "chest" then 6 else 4.5) then
					streak[p] = if now - pickedAt[p] <= STREAK_WINDOW then streak[p] + 1 else 1
					pickedAt[p] = now
					local mult = streakMult(streak[p])
					local pts = KINDS[info.kind].points * (if Powerups.has(p, "Double") then 2 else 1)
					if info.kind ~= "chest" then
						pts *= mult -- a chest is always worth the same
					end
					score[p] += pts
					items[part] = nil
					if info.kind == "chest" then
						chestOut = false
						Net.notify(p, "TREASURE CHEST! +" .. pts, Color3.fromRGB(255, 220, 90), "big")
					end
					Net.MiniGame:FireClient(p, "collect", { g = round.id, pos = part.Position, points = pts, kind = info.kind, streak = streak[p], mult = mult })
					part:Destroy()
					break
				end
			end
		end
		-- fell off: back onto the sand
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and hrp.Position.Y < round.zone.arena.Position.Y - 25 then
				round:respawn(p, round:ringSpot(rng:NextInteger(1, 8), 8, 50))
			end
		end
		local board = {}
		for p, s in score do
			table.insert(board, { name = p.DisplayName, value = s })
		end
		table.sort(board, function(a, b)
			return a.value > b.value
		end)
		for _, p in round.players do
			if p.Parent and not round.left[p] then
				local goal = if score[p] >= GOLD_AT then "GOLD gift!" elseif score[p] >= SILVER_AT then string.format("%d more for GOLD", GOLD_AT - score[p]) else string.format("%d more for SILVER", SILVER_AT - score[p])
				Net.MiniGame:FireClient(p, "state", { g = round.id, timeLeft = round:timeLeft(), board = board, stat = "Points: " .. score[p], mine = goal, points = score[p] })
			end
		end
	end
	round.finale = { reason = "The tide takes the rest!", pos = Layout.shipAt(W.bowTarget[1], W.deckY, 0) }
	local results = {}
	for _, p in round.players do
		local s = score[p]
		table.insert(results, { player = p, value = s, text = s .. " pts", tier = if s >= GOLD_AT then "Gold" elseif s >= SILVER_AT then "Silver" else "Bronze" })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	if #round.players >= 2 and results[1] and results[1].value > 0 and results[1].tier == "Bronze" then
		results[1].tier = "Silver"
	end
	return results
end

return Treasure
