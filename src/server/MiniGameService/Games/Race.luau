-- Current Run on the Kelp Current Course: a race along a glowing current through a kelp forest to
-- a lighthouse. Kelp slalom over side currents, coral stepping stones, a bubble elevator (or the
-- ramp) up to a whirlpool spinner, giant clams that snap shut, jellies in the kelp, a crosscurrent
-- beam and a ramp jump to the finish. Falling, a jelly sting or a shut clam sends you back to your
-- last checkpoint. Finish under par for gold.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Race = {} -- (Kelp Current Course)

local race = Layout.race
local rng = Random.new()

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

-- top shells by clam index
local function clamTops(): { [number]: BasePart }
	local tops = {}
	local folder = clamFolder()
	if folder then
		for _, part in folder:GetChildren() do
			if part.Name == "ClamTop" then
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

local OPENNESS = { open = 1, warn = 0.35, shut = 0 }
local MOVE_TIME = { open = 0.4, warn = race.clamWarn, shut = 0.1 }

function Race.prepare(round)
	for i, top in clamTops() do
		top.CFrame = race.clamTopCF(race.clams[i], 1)
	end
end

function Race.run(round)
	local tops = clamTops()
	local shown: { [number]: string } = {}
	local progress: { [Player]: number } = {}
	local checkpoint: { [Player]: number } = {}
	local finished: { [Player]: number } = {}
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

	local endAt = math.huge
	while round:timeLeft() > 0 and os.clock() < endAt do
		task.wait(0.08)
		local now = os.clock()
		-- clams open, warn (start closing), snap shut
		local clamNow = {}
		for i, c in race.clams do
			local st = clamState(c, now - round.t0)
			clamNow[i] = st
			local top = tops[i]
			if top and shown[i] ~= st then
				shown[i] = st
				TweenService:Create(top, TweenInfo.new(MOVE_TIME[st], if st == "shut" then Enum.EasingStyle.Back else Enum.EasingStyle.Sine), { CFrame = race.clamTopCF(c, OPENNESS[st]) }):Play()
			end
		end
		local racing = 0
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if not hrp or finished[p] then
				continue
			end
			racing += 1
			local rel = race.origin:PointToObjectSpace(hrp.Position)
			local d, x, y = -rel.Z, rel.X, rel.Y
			-- checkpoints
			local nextCp = race.checkpoints[checkpoint[p] + 1]
			if nextCp and d >= nextCp[1] - 4 and math.abs(y - nextCp[3]) < 8 then
				checkpoint[p] += 1
				Net.MiniGame:FireClient(p, "checkpoint", { index = checkpoint[p] })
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
				if clamNow[i] == "shut" and Vector2.new(d - c[1], x - c[2]).Magnitude < race.clamRadius + 0.5 and y > race.jellyY - 1 and y < race.jellyY + 6 then
					chomped = true
					break
				end
			end
			if chomped then
				Net.MiniGame:FireClient(p, "chomp", {})
				Powerups.emote(p, "Dizzy", 0.9)
				round:respawn(p, cpCFrame(checkpoint[p], 3))
				continue
			end
			if zapped then
				Net.MiniGame:FireClient(p, "zap", {})
				Powerups.emote(p, "Dizzy", 0.9)
				round:respawn(p, cpCFrame(checkpoint[p], 3))
				continue
			end
			if y < race.fallY then
				Powerups.emote(p, "Flail", 0.6)
				round:respawn(p, cpCFrame(checkpoint[p], 3))
				continue
			end
			progress[p] = math.max(progress[p], checkpoint[p] * 1000 + d)
			if d >= race.finishD and y >= race.finishY then
				finished[p] = now - round.t0
				table.insert(order, p)
				Powerups.emote(p, "Victory")
				round:fireNear("finish", { name = p.DisplayName, place = #order, time = finished[p] })
				Net.notify(p, string.format("FINISHED #%d in %.1fs!", #order, finished[p]), Color3.fromRGB(255, 230, 90), "banner")
				if #round.players >= 2 and #order == 1 then
					endAt = now + 30 -- everyone else gets 30 more seconds
				end
			end
		end
		if racing == 0 then
			break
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
			if p.Parent then
				local stat = if finished[p] then string.format("Finished in %.1fs!", finished[p]) else string.format("Checkpoint %d / %d", checkpoint[p], #race.checkpoints)
				Net.MiniGame:FireClient(p, "state", { timeLeft = math.min(round:timeLeft(), endAt - now), board = board, stat = stat, mine = string.format("Par for GOLD: %ds", race.par) })
			end
		end
	end
	for i, top in tops do
		top.CFrame = race.clamTopCF(race.clams[i], 1)
	end
	local results = {}
	for i, p in order do
		local t = finished[p]
		local tier = if t <= race.par or (i == 1 and #round.players >= 2) then "Gold" else "Silver"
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
