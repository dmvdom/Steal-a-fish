-- Shark Dodge on the Reef Ring: red warning circles appear, then giant sharks crash down on them.
-- 3 hearts each; more sharks the longer it goes, and some aim at survivors. Standing on a boulder
-- saves you from one slam, then the boulder cracks. The last 15 s are a frenzy: a line of sharks
-- sweeps across every wave. A Bubble Shield blocks a hit.
local TweenService = game:GetService("TweenService")

local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Dodge = {}

local rng = Random.new()
local HIT_RADIUS = 8
local WARN_TIME = 1.3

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
		hearts[p] = 3
	end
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
		safeUntil[p] = os.clock() + 1.5 -- a moment to recover after a hit
		Net.MiniGame:FireClient(p, "hit", { from = from, hearts = hearts[p] })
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
	while round:timeLeft() > 0 and round:activeCount() > 0 do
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
		task.wait(WARN_TIME)
		folder:ClearAllChildren()
		round:fireNear("slam", { targets = targets })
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
					if d <= HIT_RADIUS and math.abs(hrp.Position.Y - pos.Y) < 14 then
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
		-- falling off costs a heart and puts you back on
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if hrp and hrp.Position.Y < centre.Y - 25 then
				hit(p, hrp.Position)
				if round.active[p] then
					round:respawn(p, round:ringSpot(rng:NextInteger(1, 8), 8, 14))
				end
			end
		end
		local board = {}
		for _, p in round.players do
			table.insert(board, { name = p.DisplayName, value = if round.active[p] then string.rep("<3 ", hearts[p]) else "OUT" })
		end
		for _, p in round.players do
			if p.Parent then
				Net.MiniGame:FireClient(p, "state", { timeLeft = round:timeLeft(), board = board, hearts = hearts[p], stat = if round.active[p] then "Hearts: " .. string.rep("<3 ", hearts[p]) else "You're out - watch the rest!" })
			end
		end
		task.wait(0.35)
	end
	setBoulder(boulders, nil, true)
	-- results: survivors (most hearts first), then whoever lasted longest
	local results = {}
	for _, p in round.players do
		local alive = round.active[p]
		local tier = if alive and hearts[p] == 3 then "Gold" elseif alive then "Silver" else "Bronze"
		table.insert(results, { player = p, value = if alive then 1000 + hearts[p] else round.outAt[p] or 0, text = if alive then hearts[p] .. " hearts" else string.format("out at %ds", math.floor(round.outAt[p] or 0)), tier = tier })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	if #round.players >= 2 and results[1] and round.active[results[1].player] then
		results[1].tier = "Gold"
	end
	return results
end

return Dodge
