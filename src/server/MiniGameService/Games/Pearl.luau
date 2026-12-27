-- Keep the Pearl: grab the glowing pearl and hold it as long as you can. Tag the holder to steal
-- it. Crab thieves chase whoever has it (so it's fun alone too); tag a crab to take it back.
-- A Bubble Shield stops steals while it lasts. Points decide the gift: 1 a second while you hold it.
--   * The pearl heats up: after HOT_AFTER seconds in the same hands it burns and pays 1 more a second.
--   * PEARL FEVER: in the last FEVER_LAST seconds it pays 1 more again and the crabs get quicker.
--   * Taking the pearl off someone gives the thief a short burst of speed.
local CollectionService = game:GetService("CollectionService")

local Layout = require(game:GetService("ReplicatedStorage").Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Pearl = {}

local rng = Random.new()
local STEAL_RANGE = 5.5
local STEAL_COOLDOWN = 1.2
local CRAB_SPEED = 17
local CRAB_SCALE = 0.7
local HOT_AFTER = 6 -- seconds of holding until the pearl is HOT
local HOT_BONUS = 1 -- extra points a second while hot
local FEVER_LAST = 15 -- PEARL FEVER: the last seconds of the round
local FEVER_BONUS = 1 -- extra points a second in the fever
local FEVER_CRAB = 1.12 -- crabs are this much quicker in the fever (players run 26)
local THIEF_BOOST = 1.6 -- seconds of Turbo for whoever steals the pearl
local GOLD_AT, SILVER_AT = 38, 17 -- points

function Pearl.spawn(round, i: number, n: number): CFrame
	return round:ringSpot(i, n, 32)
end

local function host(round, name: string, prop: string, clip: string, scale: number, cf: CFrame): BasePart
	local part = Instance.new("Part")
	part.Name = name
	part.Size = Vector3.new(1, 1, 1)
	part.Transparency = 1
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CFrame = cf
	part:SetAttribute("FollowProp", prop)
	part:SetAttribute("FollowClip", clip)
	part:SetAttribute("FollowScale", scale)
	part:SetAttribute("FollowSmooth", 14)
	part.Parent = round.folder
	CollectionService:AddTag(part, "MGFollow")
	return part
end

function Pearl.run(round)
	local zone = round.zone
	local centre = zone.arena.Position
	local R = zone.arenaRadius
	local PL = Layout.pearl
	local arena = zone.arena
	local home = Layout.pearlHome() -- floating over the dais
	local points: { [Player]: number } = {}
	for _, p in round.players do
		points[p] = 0
	end
	Powerups.startSpawner(round, { "Turbo", "Spring", "Shield", "Ink" }, function()
		return round:floorPoint(0.25, 0.85)
	end, 5, 4)

	-- crabs walk the courtyard (and climb the dais); pillars and the temple wall are in the way
	local function keepOut(p: Vector3): Vector3
		local rel = arena:PointToObjectSpace(p)
		local x, z = rel.X, rel.Z
		local flat = Vector2.new(x, z)
		if flat.Magnitude > R - 6 then
			flat = flat.Unit * (R - 6)
			x, z = flat.X, flat.Y
		end
		z = math.max(z, PL.templeZ + 6)
		for _, pl in PL.pillars do
			local d = Vector2.new(x - pl[1], z - pl[2])
			if d.Magnitude < 5 then
				d = (if d.Magnitude > 0.1 then d.Unit else Vector2.new(1, 0)) * 5
				x, z = pl[1] + d.X, pl[2] + d.Y
			end
		end
		local y = if Vector2.new(x, z).Magnitude <= PL.daisRadius + 0.5 then PL.daisHeight else 0
		return arena:PointToWorldSpace(Vector3.new(x, y, z))
	end

	local orb = host(round, "Pearl", "PearlOrb", "Idle", 0.9, CFrame.new(home))
	orb:SetAttribute("FollowSmooth", 20)
	local crabs = {}
	local nCrabs = math.clamp(1 + math.ceil(#round.players / 2), 2, 4)
	for k = 1, nCrabs do
		-- out of the temple doors
		local door = PL.doors[(k - 1) % #PL.doors + 1]
		local pos = keepOut(arena:PointToWorldSpace(Vector3.new(door + (k - 1) * 1.5, 0, PL.templeZ + 8)))
		table.insert(crabs, { part = host(round, "Crab", "CrabThief", "Walk", CRAB_SCALE, CFrame.lookAt(pos, centre)), pos = pos })
	end

	local holder: any = nil -- a Player, a crab table, or nil (loose)
	local lastChange = 0
	local heldFor = 0 -- seconds the current holder has had it
	local hot = false
	local fever = false
	local pearlPos: Vector3 = home

	local function setHolder(h: any)
		local old = holder
		if typeof(old) == "Instance" then
			Powerups.emote(old, nil)
			old:SetAttribute("HasPearl", nil)
		elseif type(old) == "table" then
			old.part:SetAttribute("FollowClip", "Walk")
		end
		holder = h
		lastChange = os.clock()
		heldFor = 0
		hot = false
		if typeof(h) == "Instance" then
			Powerups.emote(h, "PearlCarry")
			h:SetAttribute("HasPearl", true)
			local stolen = old ~= nil
			if stolen then
				local t = workspace:GetServerTimeNow()
				h:SetAttribute("PU_Turbo", math.max(h:GetAttribute("PU_Turbo") or 0, t + THIEF_BOOST))
			end
			round:fireNear("pearl", { holder = h.DisplayName, id = h.UserId, pos = pearlPos, stolen = stolen, from = if typeof(old) == "Instance" then old.UserId else 0 })
		elseif type(h) == "table" then
			h.part:SetAttribute("FollowClip", "Cheer")
			if typeof(old) == "Instance" then
				Net.notify(old, "A crab thief stole your pearl! Tag it to get it back!", Color3.fromRGB(255, 130, 120), "big")
			end
			round:fireNear("pearl", { holder = "a crab thief", id = 0, pos = pearlPos, stolen = typeof(old) == "Instance", crab = true, from = if typeof(old) == "Instance" then old.UserId else 0 })
		end
	end

	local last = os.clock()
	while round:timeLeft() > 0 do
		task.wait(0.1)
		local now = os.clock()
		local dt = now - last
		last = now
		if not fever and round:timeLeft() <= FEVER_LAST then
			fever = true
			round:fireNear("pearlfever", { seconds = FEVER_LAST, pos = pearlPos })
		end
		-- holder gone / fell
		if typeof(holder) == "Instance" and (not round.active[holder] or not Powerups.hrp(holder)) then
			setHolder(nil)
		end
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and hrp.Position.Y < centre.Y - 25 then
				if holder == p then
					setHolder(nil)
				end
				round:respawn(p, round:ringSpot(rng:NextInteger(1, 8), 8, 30))
			end
		end
		-- where the pearl is
		local mult = 1 + (if fever then FEVER_BONUS else 0)
		if typeof(holder) == "Instance" then
			local hrp = Powerups.hrp(holder) :: BasePart
			heldFor += dt
			if not hot and heldFor >= HOT_AFTER then
				hot = true
				round:fireNear("pearlhot", { holder = holder.DisplayName, id = holder.UserId, pos = hrp.Position })
			end
			if hot then
				mult += HOT_BONUS
			end
			points[holder] += dt * mult
			pearlPos = hrp.Position + Vector3.new(0, 4.3, 0)
		elseif type(holder) == "table" then
			pearlPos = holder.pos + Vector3.new(0, 5.2, 0)
		else
			pearlPos = home + Vector3.new(0, math.sin(now * 2) * 0.6, 0)
		end
		orb.CFrame = CFrame.new(pearlPos)
		-- players grab / steal
		if now - lastChange > STEAL_COOLDOWN then
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp and p ~= holder then
					local shielded = typeof(holder) == "Instance" and Powerups.has(holder, "Shield")
					local target = if typeof(holder) == "Instance" then (Powerups.hrp(holder) :: BasePart).Position elseif type(holder) == "table" then holder.pos + Vector3.new(0, 2, 0) else pearlPos
					if not shielded and (hrp.Position - target).Magnitude < STEAL_RANGE + (if type(holder) == "table" then 1.5 else 0) then
						if typeof(holder) == "Instance" then
							Net.notify(holder, p.DisplayName .. " stole the pearl!", Color3.fromRGB(255, 120, 120))
						end
						setHolder(p)
						break
					end
				end
			end
		end
		-- crabs
		for _, crab in crabs do
			local target: Vector3?
			local speed = CRAB_SPEED * (if fever then FEVER_CRAB else 1)
			if holder == crab then
				-- run away from the nearest player
				local nearest, best = nil, math.huge
				for _, p in round.players do
					local hrp = round.active[p] and Powerups.hrp(p)
					if hrp then
						local d = (hrp.Position - crab.pos).Magnitude
						if d < best then
							nearest, best = hrp, d
						end
					end
				end
				if nearest then
					local away = Vector3.new(crab.pos.X - nearest.Position.X, 0, crab.pos.Z - nearest.Position.Z)
					if away.Magnitude < 0.1 then
						away = Vector3.new(1, 0, 0)
					end
					-- slide along the rim instead of getting stuck on it
					local toCentre = Vector3.new(centre.X - crab.pos.X, 0, centre.Z - crab.pos.Z)
					local edge = math.clamp((toCentre.Magnitude - (R - 20)) / 14, 0, 1)
					local inward = if toCentre.Magnitude > 0.1 then toCentre.Unit else Vector3.zero -- (a crab on the very middle)
					target = crab.pos + (away.Unit * (1 - edge) + inward * edge) * 10
					speed *= 0.9
				end
			elseif typeof(holder) == "Instance" then
				target = (Powerups.hrp(holder) :: BasePart).Position
			elseif holder == nil then
				target = home
			end
			if target then
				local flat = Vector3.new(target.X - crab.pos.X, 0, target.Z - crab.pos.Z)
				local step = math.min(flat.Magnitude, speed * dt)
				local nextPos = if flat.Magnitude > 0.05 then keepOut(crab.pos + flat.Unit * step) else crab.pos
				local face = if (nextPos - crab.pos).Magnitude > 0.01 then nextPos + (nextPos - crab.pos) else crab.pos + crab.part.CFrame.LookVector
				crab.pos = nextPos
				crab.part.CFrame = CFrame.lookAt(nextPos, Vector3.new(face.X, nextPos.Y, face.Z))
			end
			-- crab steals
			if holder ~= crab and now - lastChange > STEAL_COOLDOWN then
				if typeof(holder) == "Instance" then
					local hrp = Powerups.hrp(holder) :: BasePart
					local close = Vector3.new(hrp.Position.X - crab.pos.X, 0, hrp.Position.Z - crab.pos.Z).Magnitude < 4.5 and math.abs(hrp.Position.Y - crab.pos.Y) < 6
					if close and not Powerups.has(holder, "Shield") then
						setHolder(crab)
					end
				elseif holder == nil and Vector3.new(home.X - crab.pos.X, 0, home.Z - crab.pos.Z).Magnitude < 6 then
					setHolder(crab)
				end
			end
		end
		-- HUD
		local board = {}
		for p, s in points do
			table.insert(board, { name = p.DisplayName, value = math.floor(s), sort = s })
		end
		table.sort(board, function(a, b)
			return a.sort > b.sort
		end)
		local who = if typeof(holder) == "Instance" then holder.DisplayName elseif type(holder) == "table" then "a crab thief!" else "nobody - grab it!"
		local pid = if typeof(holder) == "Instance" then holder.UserId else 0
		local heat = if pid ~= 0 then math.min(heldFor / HOT_AFTER, 1) else 0
		for _, p in round.players do
			if p.Parent and not round.left[p] then
				local s = points[p]
				local goal = if s >= GOLD_AT then "GOLD gift!" elseif s >= SILVER_AT then string.format("%d more for GOLD", math.ceil(GOLD_AT - s)) else string.format("%d more for SILVER", math.ceil(SILVER_AT - s))
				Net.MiniGame:FireClient(p, "state", {
					g = round.id,
					timeLeft = round:timeLeft(),
					board = board,
					stat = "Pearl: " .. who,
					mine = string.format("%d points - %s", math.floor(s), goal),
					holder = pid,
					pearl = pearlPos,
					heat = heat,
					mult = mult,
					points = s,
				})
			end
		end
	end
	setHolder(nil)
	round.finale = { reason = "The pearl has a new keeper!", pos = home }
	local results = {}
	for _, p in round.players do
		local s = points[p]
		local tier = if s >= GOLD_AT then "Gold" elseif s >= SILVER_AT then "Silver" else "Bronze"
		table.insert(results, { player = p, value = s, text = math.floor(s) .. " pts", tier = tier })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	if #round.players >= 2 and results[1] and results[1].value > 0 and results[1].tier == "Bronze" then
		results[1].tier = "Silver"
	end
	return results
end

return Pearl
