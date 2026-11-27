-- Mini-games on a floating sky arena. Every few minutes everyone gets an invite; players who
-- accept are teleported in for a 60 second round, then sent home with gems.
--   Shark Dodge   - red warning circles appear, a giant shark slams down on them. 3 hearts each;
--                   everyone still standing at the end wins.
--   Keep the Pearl - grab the glowing pearl and hold it as long as you can; touching the holder
--                   steals it. Longest holders win.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local ClamService = require(script.Parent.ClamService)

local MiniGameService = {}

local MG = Config.MiniGames
local ARENA_RADIUS = 42
local GAMES = { "Shark Dodge", "Keep the Pearl" }

local joining: { [Player]: boolean } = {}
local inviteOpen = false
local rng = Random.new()

local function hrpOf(player: Player): BasePart?
	local c = player.Character
	return c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function arenaPoint(radius: number, angle: number): Vector3
	return MG.arena + Vector3.new(math.cos(angle) * radius, 0, math.sin(angle) * radius)
end

local function sendHome(player: Player)
	player:SetAttribute("InMiniGame", nil)
	if player.Parent then
		PlotService.teleportHome(player)
	end
end

local function reward(player: Player, gems: number, text: string)
	local profile = DataService.get(player)
	if profile then
		profile.gems += gems
		Net.dirty(player)
		Net.notify(player, text .. "  +" .. gems .. " Gems", Color3.fromRGB(110, 230, 255), "big")
	end
end

Net.MiniGame.OnServerEvent:Connect(function(player, action)
	if action == "join" and inviteOpen then
		if ClamService.getCarry(player) then
			Net.notify(player, "Put your egg down first!", Color3.fromRGB(255, 200, 80))
			return
		end
		joining[player] = true
		Net.MiniGame:FireClient(player, "joined", {})
	end
end)

---------------------------------------------------------------------------
-- Shark Dodge
---------------------------------------------------------------------------
local function runDodge(players: { Player })
	local hearts: { [Player]: number } = {}
	for _, p in players do
		hearts[p] = 3
	end
	local alive = #players
	local t0 = os.clock()
	local folder = Instance.new("Folder")
	folder.Name = "DodgeWarnings"
	folder.Parent = workspace

	local function hit(p: Player, from: Vector3)
		if not hearts[p] or hearts[p] <= 0 then
			return
		end
		hearts[p] -= 1
		Net.MiniGame:FireClient(p, "hit", { from = from, hearts = hearts[p] })
		if hearts[p] <= 0 then
			alive -= 1
			Net.notify(p, "You're out! The shark got you.", Color3.fromRGB(255, 90, 90), "big")
			reward(p, MG.participationReward, "Thanks for playing!")
			sendHome(p)
		end
	end

	while os.clock() - t0 < MG.duration and alive > 0 do
		local elapsed = os.clock() - t0
		local count = 3 + math.floor(elapsed / 12)
		local targets = {}
		for _ = 1, count do
			table.insert(targets, arenaPoint(rng:NextNumber(0, ARENA_RADIUS - 6), rng:NextNumber(0, math.pi * 2)))
		end
		-- one slam always aims at a random survivor
		local survivors = {}
		for p, h in hearts do
			if h > 0 and p.Parent then
				table.insert(survivors, p)
			end
		end
		if #survivors > 0 then
			local hrp = hrpOf(survivors[rng:NextInteger(1, #survivors)])
			if hrp then
				table.insert(targets, Vector3.new(hrp.Position.X, MG.arena.Y, hrp.Position.Z))
			end
		end
		for _, pos in targets do
			local w = Instance.new("Part")
			w.Shape = Enum.PartType.Cylinder
			w.Size = Vector3.new(0.3, 16, 16)
			w.CFrame = CFrame.new(pos + Vector3.new(0, 0.7, 0)) * CFrame.Angles(0, 0, math.rad(90))
			w.Color = Color3.fromRGB(255, 50, 50)
			w.Material = Enum.Material.Neon
			w.Transparency = 0.4
			w.Anchored = true
			w.CanCollide = false
			w.CanQuery = false
			w.CanTouch = false
			w.Parent = folder
		end
		Net.MiniGame:FireAllClients("warn", { targets = targets, delay = 1.4 })
		task.wait(1.4)
		folder:ClearAllChildren()
		Net.MiniGame:FireAllClients("slam", { targets = targets })
		for _, pos in targets do
			for p, h in hearts do
				local hrp = hrpOf(p)
				if h > 0 and hrp then
					local d = Vector3.new(hrp.Position.X - pos.X, 0, hrp.Position.Z - pos.Z).Magnitude
					if d <= 8 and math.abs(hrp.Position.Y - pos.Y) < 12 then
						hit(p, pos)
					end
				end
			end
		end
		-- falling off the arena costs a heart and puts you back on
		for p, h in hearts do
			local hrp = hrpOf(p)
			if h > 0 and hrp and hrp.Position.Y < MG.arena.Y - 25 then
				hit(p, hrp.Position)
				if hearts[p] > 0 then
					p.Character:PivotTo(CFrame.new(arenaPoint(10, rng:NextNumber(0, 6)) + Vector3.new(0, 4, 0)))
				end
			end
		end
		local state = {}
		for p, h in hearts do
			table.insert(state, { name = p.DisplayName, value = h })
		end
		for p, h in hearts do
			if h > 0 then
				Net.MiniGame:FireClient(p, "state", { game = "Shark Dodge", timeLeft = MG.duration - (os.clock() - t0), board = state, hearts = h })
			end
		end
		task.wait(0.5)
	end
	folder:Destroy()
	for p, h in hearts do
		if h > 0 and p.Parent then
			reward(p, MG.dodgeReward, "You survived Shark Dodge!")
			sendHome(p)
		end
	end
end

---------------------------------------------------------------------------
-- Keep the Pearl
---------------------------------------------------------------------------
local function runPearl(players: { Player })
	local hold: { [Player]: number } = {}
	for _, p in players do
		hold[p] = 0
	end
	local pearl = Instance.new("Part")
	pearl.Name = "GamePearl"
	pearl.Shape = Enum.PartType.Ball
	pearl.Size = Vector3.new(3, 3, 3)
	pearl.Color = Color3.fromRGB(255, 245, 220)
	pearl.Material = Enum.Material.Neon
	pearl.Anchored = true
	pearl.CanCollide = false
	local light = Instance.new("PointLight")
	light.Range = 18
	light.Brightness = 3
	light.Parent = pearl
	pearl.CFrame = CFrame.new(MG.arena + Vector3.new(0, 3, 0))
	pearl.Parent = workspace

	local holder: Player? = nil
	local lastSteal = 0

	local function setHolder(p: Player?)
		if holder then
			holder:SetAttribute("HasPearl", nil)
		end
		holder = p
		lastSteal = os.clock()
		if p then
			p:SetAttribute("HasPearl", true)
			Net.MiniGame:FireAllClients("pearl", { holder = p.DisplayName })
		else
			pearl.CFrame = CFrame.new(MG.arena + Vector3.new(0, 3, 0))
		end
	end

	local t0 = os.clock()
	local last = os.clock()
	while os.clock() - t0 < MG.duration do
		task.wait(0.1)
		local now = os.clock()
		local dt = now - last
		last = now
		if holder and (not holder.Parent or not hrpOf(holder)) then
			setHolder(nil)
		end
		if holder then
			local hrp = hrpOf(holder) :: BasePart
			hold[holder] = (hold[holder] or 0) + dt
			pearl.CFrame = CFrame.new(hrp.Position + Vector3.new(0, 4.5, 0))
			if hrp.Position.Y < MG.arena.Y - 25 then
				local fallen = holder
				setHolder(nil)
				fallen.Character:PivotTo(CFrame.new(arenaPoint(30, rng:NextNumber(0, 6)) + Vector3.new(0, 4, 0)))
			end
		end
		-- grab the loose pearl, or tag the holder to steal it
		for p in hold do
			local hrp = hrpOf(p)
			if hrp and p ~= holder then
				local target = if holder then (hrpOf(holder) :: BasePart).Position else pearl.Position
				if (hrp.Position - target).Magnitude < 5 and now - lastSteal > 1.2 then
					local thief = p
					if holder then
						Net.notify(holder, thief.DisplayName .. " stole the pearl!", Color3.fromRGB(255, 120, 120))
					end
					setHolder(thief)
					break
				end
			elseif hrp and hrp.Position.Y < MG.arena.Y - 25 then
				p.Character:PivotTo(CFrame.new(arenaPoint(30, rng:NextNumber(0, 6)) + Vector3.new(0, 4, 0)))
			end
		end
		local board = {}
		for p, h in hold do
			table.insert(board, { name = p.DisplayName, value = math.floor(h * 10) / 10 })
		end
		table.sort(board, function(a, b)
			return a.value > b.value
		end)
		for p in hold do
			if p.Parent then
				Net.MiniGame:FireClient(p, "state", { game = "Keep the Pearl", timeLeft = MG.duration - (now - t0), board = board, holder = if holder then holder.DisplayName else nil })
			end
		end
	end
	setHolder(nil)
	pearl:Destroy()
	local ranking = {}
	for p, h in hold do
		table.insert(ranking, { player = p, value = h })
	end
	table.sort(ranking, function(a, b)
		return a.value > b.value
	end)
	for i, r in ranking do
		if r.player.Parent then
			local gems = MG.pearlRewards[i] or MG.participationReward
			reward(r.player, gems, string.format("Keep the Pearl: #%d (%.1fs)", i, r.value))
			sendHome(r.player)
		end
	end
end

---------------------------------------------------------------------------
-- Scheduler
---------------------------------------------------------------------------
function MiniGameService.run(gameName: string)
	joining = {}
	inviteOpen = true
	Net.MiniGame:FireAllClients("invite", { game = gameName, seconds = MG.joinWindow })
	task.wait(MG.joinWindow)
	inviteOpen = false
	local players = {}
	for p in joining do
		if p.Parent and hrpOf(p) and not ClamService.getCarry(p) then
			table.insert(players, p)
		end
	end
	Net.MiniGame:FireAllClients("closed", {})
	if #players == 0 then
		return
	end
	for i, p in players do
		p:SetAttribute("InMiniGame", gameName)
		local angle = (i / #players) * math.pi * 2
		local pos = arenaPoint(if gameName == "Keep the Pearl" then 28 else 18, angle)
		p.Character:PivotTo(CFrame.lookAt(pos + Vector3.new(0, 4, 0), MG.arena + Vector3.new(0, 4, 0)))
	end
	for _, p in players do
		Net.MiniGame:FireClient(p, "start", { game = gameName, duration = MG.duration })
	end
	task.wait(3) -- countdown
	if gameName == "Shark Dodge" then
		runDodge(players)
	else
		runPearl(players)
	end
	for _, p in players do
		if p.Parent then
			p:SetAttribute("InMiniGame", nil)
			Net.MiniGame:FireClient(p, "ended", {})
		end
	end
end

task.spawn(function()
	local index = 0
	while true do
		task.wait(MG.interval)
		if #Players:GetPlayers() > 0 then
			index = index % #GAMES + 1
			local ok, err = pcall(MiniGameService.run, GAMES[index])
			if not ok then
				warn("[MiniGame] error:", err)
			end
		end
	end
end)

return MiniGameService
