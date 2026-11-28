-- Boss Lagoon: a co-op boss fight (3 minutes, up to 12 players). Nobody has weapons: you dodge
-- the boss's moves, then hit its weak spot while it's stunned. Health is shared; getting hit
-- sends you to the respawn rock for a few seconds (nobody is knocked out). Gifts go by how much
-- you helped (weak-spot hits).
--
-- Like the guardians, the server moves an invisible boss root and decides every warning and
-- hit; clients draw the model on it (MGFollow). This file is the framework plus a stand-in
-- boss; the real bosses (Clamjaw, the Lantern Matriarch, the Tidewyrm) plug in as `BOSSES`.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")

local Config = require(ReplicatedStorage.Shared.Config)
local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local B = Config.MiniGames.boss
local Boss = {}
local rng = Random.new()
local HIT_RADIUS = 8

-- A boss = how it looks + how it fights. `brain(fight)` runs one attack cycle.
local BOSSES = {
	StandIn = {
		name = "The Big Crab (stand-in)",
		prop = "CrabHost",
		scale = 3,
		hp = function(players: number): number
			return 10 + 6 * players
		end,
	},
}
Boss.order = { "StandIn" } -- surfaces in turn
local nextIndex = 1

function Boss.spawn(round, i: number, n: number): CFrame
	return round:ringSpot(i, n, 44)
end

function Boss.prepare(round)
	local id = Boss.order[nextIndex]
	nextIndex = nextIndex % #Boss.order + 1
	round.bossDef = BOSSES[id]
end

local function host(round, name: string, prop: string, scale: number, cf: CFrame): BasePart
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
	part:SetAttribute("FollowClip", "Idle")
	part:SetAttribute("FollowScale", scale)
	part:SetAttribute("FollowSmooth", 10)
	part.Parent = round.folder
	CollectionService:AddTag(part, "MGFollow")
	return part
end

local function warnCircle(folder: Instance, pos: Vector3, radius: number)
	local w = Instance.new("Part")
	w.Name = "Warning"
	w.Shape = Enum.PartType.Cylinder
	w.Size = Vector3.new(0.3, radius * 2, radius * 2)
	w.CFrame = CFrame.new(pos + Vector3.new(0, 0.3, 0)) * CFrame.Angles(0, 0, math.rad(90))
	w.Color = Color3.fromRGB(255, 50, 50)
	w.Material = Enum.Material.Neon
	w.Transparency = 0.4
	w.Anchored = true
	w.CanCollide = false
	w.CanQuery = false
	w.CanTouch = false
	w.Parent = folder
end

function Boss.run(round)
	local def = round.bossDef or BOSSES.StandIn
	local zone = round.zone
	local arena = zone.arena
	local centre = arena.Position
	local R = zone.arenaRadius
	local maxHp = def.hp(#round.players)
	local fight = {
		hp = maxHp,
		maxHp = maxHp,
		phase = 1,
		hits = {} :: { [Player]: number },
		onRock = {} :: { [Player]: number },
		lastHit = {} :: { [Player]: number },
		pos = centre,
	}
	for _, p in round.players do
		fight.hits[p] = 0
	end
	local root = host(round, "BossRoot", def.prop, def.scale, CFrame.lookAt(centre, centre + Vector3.new(0, 0, 1)))
	local weak: BasePart? = nil
	local folder = Instance.new("Folder")
	folder.Name = "Warnings"
	folder.Parent = round.folder
	Powerups.startSpawner(round, { "Shield", "Turbo", "Spring" }, function()
		return round:floorPoint(0.3, 0.85)
	end, 7, 3)
	round:fire("boss", { name = def.name, hp = maxHp, maxHp = maxHp })

	-- hit -> the respawn rock for a few seconds (a Bubble Shield blocks it)
	local function toRock(p: Player, from: Vector3?)
		if not round.active[p] or fight.onRock[p] then
			return
		end
		if Powerups.has(p, "Shield") then
			Powerups.consume(p, "Shield")
			Net.notify(p, "POP! Your Bubble Shield saved you!", Color3.fromRGB(140, 225, 255), "big")
			return
		end
		fight.onRock[p] = os.clock() + B.respawn
		p:SetAttribute("OnRock", true)
		Powerups.emote(p, "Dizzy", B.respawn)
		round:respawn(p, Layout.bossRockCF() * CFrame.new(rng:NextNumber(-3, 3), 0, rng:NextNumber(-2, 2)))
		Net.MiniGame:FireClient(p, "rock", { seconds = B.respawn, from = from })
	end

	local function slam(targets: { Vector3 }, delay: number)
		for _, pos in targets do
			warnCircle(folder, pos, HIT_RADIUS)
		end
		round:fireNear("warn", { targets = targets, delay = delay })
		root:SetAttribute("FollowClip", "Cheer")
		task.wait(delay)
		folder:ClearAllChildren()
		round:fireNear("bossslam", { targets = targets })
		for _, pos in targets do
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp and not fight.onRock[p] then
					local d = Vector3.new(hrp.Position.X - pos.X, 0, hrp.Position.Z - pos.Z).Magnitude
					if d <= HIT_RADIUS and math.abs(hrp.Position.Y - pos.Y) < 12 then
						toRock(p, pos)
					end
				end
			end
		end
	end

	local function walkTo(target: Vector3, seconds: number)
		local t0 = os.clock()
		local speed = if fight.phase == 2 then 18 else 13
		while os.clock() - t0 < seconds and fight.hp > 0 and round:timeLeft() > 0 do
			local flat = Vector3.new(target.X - fight.pos.X, 0, target.Z - fight.pos.Z)
			if flat.Magnitude < 1 then
				break
			end
			local step = flat.Unit * math.min(flat.Magnitude, speed * 0.1)
			fight.pos += step
			root.CFrame = CFrame.lookAt(fight.pos, fight.pos + step)
			task.wait(0.1)
		end
	end

	-- the stand-in brain: wander toward the players, slam, then get stuck with the weak spot out
	local function cycle()
		local alive = {}
		for _, p in round.players do
			local hrp = round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
			if hrp then
				table.insert(alive, hrp.Position)
			end
		end
		local goal = if #alive > 0 then alive[rng:NextInteger(1, #alive)] else round:floorPoint(0, 0.5)
		local flat = Vector3.new(goal.X - centre.X, 0, goal.Z - centre.Z)
		if flat.Magnitude > R - 12 then
			goal = centre + flat.Unit * (R - 12)
		end
		walkTo(Vector3.new(goal.X, centre.Y, goal.Z), 2.5)
		local targets = {}
		for _, pos in alive do
			table.insert(targets, Vector3.new(pos.X, centre.Y, pos.Z))
		end
		for _ = 1, (if fight.phase == 2 then 5 else 3) do
			table.insert(targets, round:floorPoint(0, 0.9))
		end
		slam(targets, if fight.phase == 2 then 1.1 else 1.4)
		-- stunned: the weak spot glows at its feet
		root:SetAttribute("FollowClip", "Idle")
		local look = root.CFrame.LookVector
		local spot = fight.pos + Vector3.new(look.X, 0, look.Z).Unit * 9 + Vector3.new(0, 2.5, 0)
		local w = Instance.new("Part")
		w.Name = "WeakSpot"
		w.Shape = Enum.PartType.Ball
		w.Size = Vector3.new(3.4, 3.4, 3.4)
		w.CFrame = CFrame.new(spot)
		w.Color = Color3.fromRGB(255, 230, 90)
		w.Material = Enum.Material.Neon
		w.Anchored = true
		w.CanCollide = false
		w.CanQuery = false
		w.CanTouch = false
		w.Parent = round.folder
		weak = w
		round:fireNear("stun", { pos = spot, seconds = if fight.phase == 2 then 2.6 else 3.5 })
		local t0 = os.clock()
		while os.clock() - t0 < (if fight.phase == 2 then 2.6 else 3.5) and fight.hp > 0 do
			task.wait(0.1)
		end
		w:Destroy()
		weak = nil
	end

	-- referee: rock timers, weak-spot touches, falls, the HUD
	task.spawn(function()
		while not round.ended and fight.hp > 0 and round:timeLeft() > 0 do
			local now = os.clock()
			for p, untilT in fight.onRock do
				if now >= untilT then
					fight.onRock[p] = nil
					p:SetAttribute("OnRock", nil)
					if round.active[p] then
						round:respawn(p, round:ringSpot(rng:NextInteger(1, 12), 12, 46))
					end
				end
			end
			for _, p in round.players do
				local hrp = round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
				if not hrp then
					continue
				end
				if hrp.Position.Y < centre.Y - 25 then
					toRock(p)
				elseif weak and (hrp.Position - weak.Position).Magnitude < 5.5 and now - (fight.lastHit[p] or 0) >= B.hitCooldown then
					fight.lastHit[p] = now
					fight.hits[p] += 1
					fight.hp -= 1
					round:fireNear("bosshit", { pos = weak.Position, by = p.DisplayName })
					if fight.phase == 1 and fight.hp <= fight.maxHp / 2 then
						fight.phase = 2
						round:fireNear("phase2", { name = def.name })
					end
				end
			end
			local board = {}
			for p, h in fight.hits do
				table.insert(board, { name = p.DisplayName, value = h .. " hits", sort = h })
			end
			table.sort(board, function(a, b)
				return a.sort > b.sort
			end)
			for _, p in round.players do
				if p.Parent then
					Net.MiniGame:FireClient(p, "state", {
						timeLeft = round:timeLeft(),
						board = board,
						bossHp = math.max(0, fight.hp),
						bossMax = fight.maxHp,
						bossName = def.name,
						stat = if fight.onRock[p] then "On the respawn rock..." else "Dodge, then hit the weak spot!",
						mine = "Your hits: " .. fight.hits[p],
					})
				end
			end
			task.wait(0.15)
		end
	end)

	while round:timeLeft() > 0 and fight.hp > 0 do
		cycle()
	end
	folder:ClearAllChildren()
	local won = fight.hp <= 0
	round:fireNear(if won then "bossdown" else "bossescape", { name = def.name })
	for p in fight.onRock do
		p:SetAttribute("OnRock", nil)
	end
	-- gifts by how much you helped
	local results = {}
	for _, p in round.players do
		local h = fight.hits[p]
		local tier = if won then (if h >= 3 then "Gold" elseif h >= 1 then "Silver" else "Bronze") else (if h >= 3 then "Silver" else "Bronze")
		table.insert(results, { player = p, value = h, text = h .. " hits", tier = tier })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	return results
end

return Boss
