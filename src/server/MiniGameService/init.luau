-- Mini-games on the Mini-Game Island (map: Map/MiniGameIsland, layout: shared/MGLayout).
--   * Five zones, each with a queue pad. Stand on it: a countdown starts, everyone on the pad
--     when it ends plays. Zones run independently, so several games can go at once.
--   * A round: "intro" (cutscene) -> "start" (3-2-1-GO) -> the game -> "finale" -> "results" (podium)
--     -> "ended" + "gift". Everyone is held still and safe while a cutscene has their camera.
--   * In a game everyone runs at the same speed; power-ups (Powerups.luau) spawn in the arena.
--   * Afterwards the top three stand on the podium, then everyone gets a random gift
--     (Gifts.luau: cash, gems or an egg, tier from how well they did).
--   * Every few minutes one zone is "featured": double gifts + an invite for everyone.
-- Each game is a module in Games/ with run(round) -> results (best first). It may set
-- round.finale = { won = bool?, reason = string?, pos = Vector3? } for the finale scene, and have
-- introInfo(round) -> extra fields for the "intro" event (its `key` = remembered separately).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Net)
local DataService = require(script.Parent.DataService)
local PlotService = require(script.Parent.PlotService)
local ClamService = require(script.Parent.ClamService)
local SpeedService = require(script.Parent.SpeedService)
local Island = require(script.Parent.Map.MiniGameIsland)
local Powerups = require(script.Powerups)
local Gifts = require(script.Gifts)

local MG = Config.MiniGames
local MiniGameService = {}

local GAMES = {
	Dodge = require(script.Games.Dodge),
	Pearl = require(script.Games.Pearl),
	Treasure = require(script.Games.Treasure),
	Tiles = require(script.Games.Tiles),
	Race = require(script.Games.Race),
	Boss = require(script.Games.Boss),
}

local rng = Random.new()
local hrpOf = Powerups.hrp

local COUNTDOWN = 3 -- 3-2-1-GO on the client
local FINALE = 2.4
local PODIUM = 7
local INTRO, BOSS_INTRO, SHORT_INTRO = 6, 8, 2.5
-- which intros each player has watched in this server
local seenIntro: { [Player]: { [string]: boolean } } = {}

-- build the island (also safe when the place already has it)
local mapFolder = workspace:WaitForChild("Map")
local island = Island.ensure(mapFolder)
local runtime = workspace:FindFirstChild("MiniGameRuntime") or Instance.new("Folder")
runtime.Name = "MiniGameRuntime"
runtime.Parent = workspace

do
	local board = island:FindFirstChild("OddsBoard", true)
	local text = board and board:FindFirstChild("OddsText", true) :: TextLabel?
	if text then
		text.Text = Gifts.oddsText()
		text.TextXAlignment = Enum.TextXAlignment.Left
	end
end

---------------------------------------------------------------------------
-- zones
---------------------------------------------------------------------------
type ZoneState = {
	id: string,
	status: string, -- idle | countdown | running
	countdownEnd: number,
	featured: boolean,
	label: TextLabel?,
	round: any,
}
local zones: { [string]: ZoneState } = {}
local zoneIds = table.clone(Layout.order)
table.insert(zoneIds, Layout.bossId)
local nextBossAt = os.clock() + MG.boss.first
local nextFeaturedAt = os.clock() + MG.featuredInterval
for _, id in zoneIds do
	local lobby = island:FindFirstChild(id .. "Lobby")
	local status = lobby and lobby:FindFirstChild("PadStatus")
	local bb = status and status:FindFirstChild("Status")
	zones[id] = { id = id, status = "idle", countdownEnd = 0, featured = false, label = bb and bb:FindFirstChild("Text") :: TextLabel?, round = nil }
end

function MiniGameService.inGame(p: Player): boolean
	return p:GetAttribute("InMiniGame") ~= nil
end

local function teleport(p: Player, cf: CFrame, stream: boolean?)
	local c = p.Character
	local hrp = hrpOf(p)
	if not c or not hrp then
		return
	end
	if stream then
		pcall(function()
			p:RequestStreamAroundAsync(cf.Position, 3)
		end)
	end
	PlotService.unseat(c)
	if not c.Parent then
		return
	end
	c:PivotTo(cf)
	hrp.AssemblyLinearVelocity = Vector3.zero
end
MiniGameService.teleport = teleport

local function canEnter(p: Player): (boolean, string?)
	local carry = ClamService.getCarry(p)
	if carry then
		return false, if (carry :: any).chased then "You can't leave while being chased!" else "Put your egg down first!"
	end
	return true, nil
end

function MiniGameService.goToIsland(p: Player)
	if MiniGameService.inGame(p) then
		return
	end
	local ok, why = canEnter(p)
	if not ok then
		Net.notify(p, why :: string, Color3.fromRGB(255, 200, 80))
		return
	end
	task.spawn(function()
		teleport(p, Layout.spawn * CFrame.new(rng:NextNumber(-6, 6), 0, rng:NextNumber(-3, 3)), true)
		Net.notify(p, "MINI-GAME ISLAND", Color3.fromRGB(255, 230, 90), "banner")
	end)
end

local function setLabel(z: ZoneState)
	if not z.label then
		return
	end
	local name = MG.games[z.id].name
	local star = if z.featured then "\n2X GIFTS!" else ""
	if z.status == "running" and z.round and not z.round.playing then
		z.label.Text = string.format("%s\n%s", string.upper(name), if z.round.ended then "FINISHED!" else "GET READY...") .. star
	elseif z.status == "running" and z.round then
		local left = math.max(0, math.ceil(z.round.duration - (os.clock() - z.round.t0)))
		z.label.Text = string.format("%s\nIN PROGRESS  %ds", string.upper(name), left) .. star
	elseif z.status == "countdown" then
		z.label.Text = string.format("%s\nStarting in %ds", string.upper(name), math.max(0, math.ceil(z.countdownEnd - os.clock()))) .. star
	elseif z.id == Layout.bossId then
		local left = math.max(0, math.ceil(nextBossAt - os.clock()))
		z.label.Text = string.format("BOSS LAGOON\nNext boss in %d:%02d", left // 60, left % 60)
	else
		z.label.Text = string.upper(name) .. "\nSTAND HERE TO PLAY" .. star
	end
end

local function onPad(z: ZoneState): { Player }
	local zone = Layout.zones[z.id]
	local list = {}
	for _, p in Players:GetPlayers() do
		local hrp = hrpOf(p)
		if hrp and not MiniGameService.inGame(p) then
			local rel = zone.pad:PointToObjectSpace(hrp.Position)
			if Vector2.new(rel.X, rel.Z).Magnitude <= zone.padRadius + 0.5 and rel.Y > -2 and rel.Y < 9 and not ClamService.getCarry(p) then
				table.insert(list, p)
				if #list >= MG.maxPlayers then
					break
				end
			end
		end
	end
	return list
end

---------------------------------------------------------------------------
-- rounds
---------------------------------------------------------------------------
local Round = {}
Round.__index = Round

-- every event says which game it is from (g), so clients can tell rounds apart
local function stamped(self, info: any): any
	local copy = if type(info) == "table" then table.clone(info) else {}
	copy.g = self.id
	return copy
end

function Round:fire(kind: string, info: any)
	info = stamped(self, info)
	for _, p in self.players do
		if p.Parent and not self.left[p] then
			Net.MiniGame:FireClient(p, kind, info)
		end
	end
end

-- Everyone near the arena (players + spectators in the lobby) sees world effects.
function Round:fireNear(kind: string, info: any)
	info = stamped(self, info)
	local centre = self.zone.arena.Position
	for _, p in Players:GetPlayers() do
		local hrp = hrpOf(p)
		if hrp and (hrp.Position - centre).Magnitude < 700 then
			Net.MiniGame:FireClient(p, kind, info)
		end
	end
end

function Round:timeLeft(): number
	return self.duration - (os.clock() - self.t0)
end

function Round:activeCount(): number
	local n = 0
	for _, p in self.players do
		if self.active[p] then
			n += 1
		end
	end
	return n
end

-- Hold someone perfectly still (cutscenes): no walking, falling, belts or pushes.
function Round:hold(p: Player, on: boolean)
	if on == (self.held[p] ~= nil) then
		return
	end
	local root = if on then hrpOf(p) else self.held[p]
	self.held[p] = if on then root else nil
	if root and root.Parent then
		if on then
			root.AssemblyLinearVelocity = Vector3.zero
			root.AssemblyAngularVelocity = Vector3.zero
		end
		root.Anchored = on
	end
end

function Round:respawn(p: Player, cf: CFrame)
	teleport(p, cf)
end

-- Out of this round (lost / fell): kept in the results, sent back to the lobby.
-- `after` = seconds until they are back there.
function Round:eliminate(p: Player, text: string?, after: number?)
	if not self.active[p] then
		return
	end
	self.active[p] = false
	self.outAt[p] = os.clock() - self.t0
	if text then
		Net.notify(p, text, Color3.fromRGB(255, 120, 110), "big")
	end
	Net.MiniGame:FireClient(p, "out", { g = self.id })
	task.delay(after or 1.2, function()
		if p.Parent and not self.ended and not self.left[p] then
			Powerups.emote(p, nil)
			teleport(p, self.zone.exit * CFrame.new(rng:NextNumber(-8, 8), 0, rng:NextNumber(-3, 3)))
			p:SetAttribute("Frozen", nil)
			local h = p.Character and p.Character:FindFirstChildOfClass("Humanoid")
			if h then
				h.WalkSpeed = MG.walkSpeed
			end
		end
	end)
end

-- Left the game (quit, reset, teleported away): no gift.
function Round:leave(p: Player)
	if self.left[p] then
		return
	end
	self:hold(p, false)
	self.left[p] = true
	self.active[p] = false
	self.outAt[p] = self.outAt[p] or (os.clock() - self.t0)
	p:SetAttribute("InMiniGame", nil)
	Powerups.clearPlayer(p)
	Powerups.emote(p, nil)
	if p.Parent then
		Net.MiniGame:FireClient(p, "ended", {})
		SpeedService.refresh(p)
	end
end

-- The game itself is over and they reset, or went away, before the podium was done: let them go,
-- but the gift they earned still comes.
function Round:release(p: Player)
	if self.left[p] or self.gone[p] then
		return
	end
	self:hold(p, false)
	self.gone[p] = true
	p:SetAttribute("InMiniGame", nil)
	Powerups.clearPlayer(p)
	Powerups.emote(p, nil)
	if p.Parent then
		Net.MiniGame:FireClient(p, "ended", {})
		SpeedService.refresh(p)
	end
end

-- still here for the show
function Round:here(p: Player): boolean
	return p.Parent ~= nil and not self.left[p] and not self.gone[p]
end

-- A random point on the arena floor (radius fraction lo..hi of the arena).
function Round:floorPoint(lo: number?, hi: number?): Vector3
	local zone = self.zone
	local r = zone.arenaRadius * math.sqrt(rng:NextNumber((lo or 0) ^ 2, (hi or 0.85) ^ 2))
	local a = rng:NextNumber(0, math.pi * 2)
	return zone.arena.Position + Vector3.new(math.cos(a) * r, 0, math.sin(a) * r)
end

-- Spawn spots in a ring facing the middle.
function Round:ringSpot(i: number, n: number, r: number): CFrame
	local c = self.zone.arena.Position
	local a = (i / math.max(n, 1)) * math.pi * 2
	local p = c + Vector3.new(math.cos(a) * r, 3, math.sin(a) * r)
	return CFrame.lookAt(p, c + Vector3.new(0, 3, 0))
end

local function rankRows(results)
	local rows = {}
	for i, r in results do
		table.insert(rows, { rank = i, name = r.player.DisplayName, value = r.text or tostring(r.value), tier = r.tier, userId = r.player.UserId })
	end
	return rows
end

-- Long the first time someone meets a game, short once everybody knows it.
local function playIntro(round, game_)
	local extra: any = nil
	if game_.introInfo then
		local ok, result = pcall(game_.introInfo, round)
		extra = if ok and type(result) == "table" then result else nil
		if not ok then
			warn("[MiniGame] " .. round.id .. " introInfo:", result)
		end
	end
	local key = round.id .. ":" .. tostring(extra and extra.key or "")
	local short = true
	local ids = {}
	for _, p in round.players do
		if round.active[p] then
			table.insert(ids, p.UserId)
			local seen = seenIntro[p]
			if not seen then
				seen = {}
				seenIntro[p] = seen
			end
			if not seen[key] then
				short = false
				seen[key] = true
			end
		end
	end
	local seconds = if short then SHORT_INTRO elseif round.id == Layout.bossId then BOSS_INTRO else INTRO
	local info = if extra then table.clone(extra) else {}
	info.game, info.name, info.goal, info.duration = round.id, round.def.name, round.def.goal, round.def.duration
	info.featured, info.players, info.short, info.seconds = round.featured, ids, short, seconds
	round.t0 = os.clock() + seconds + COUNTDOWN
	round.phase = "intro"
	round:fire("intro", info)
	local untilT = os.clock() + seconds
	while os.clock() < untilT do
		local waiting = false
		for _, p in round.players do
			if round.active[p] and not round.skipped[p] then
				waiting = true
				break
			end
		end
		if not waiting then
			break
		end
		task.wait(0.05)
	end
end

local function playFinale(round, results)
	local own = if type(round.finale) == "table" then round.finale else {}
	local best = nil
	for _, r in results do
		if round:here(r.player) then
			best = r
			break
		end
	end
	local won = own.won
	if type(won) ~= "boolean" then
		won = best ~= nil and best.tier ~= "Bronze"
	end
	round.won = won
	local root = best and hrpOf(best.player)
	local podium = round.zone.podium.Position
	for _, p in round.players do
		if round:here(p) then
			p:SetAttribute("Frozen", true)
			Powerups.movement(p)
			round:hold(p, true)
			-- the podium can be far away (the race): have it there in time
			task.spawn(function()
				pcall(function()
					p:RequestStreamAroundAsync(podium, 2)
				end)
			end)
		end
	end
	if best and won and round.id ~= Layout.bossId then
		Powerups.emote(best.player, "Victory")
	end
	-- the game's own fields go along (the bosses send who, where and how long)
	local seconds = if type(own.seconds) == "number" then math.clamp(own.seconds, 1, 6) else FINALE
	local info = table.clone(own)
	info.game = round.id
	info.players = {}
	for _, p in round.players do
		if round:here(p) then
			table.insert(info.players, p.UserId)
		end
	end
	info.winner = if best and round.id ~= Layout.bossId then best.player.UserId else nil
	info.won = won
	info.reason = if type(own.reason) == "string" then own.reason else nil
	info.pos = if typeof(own.pos) == "Vector3" then own.pos elseif root then root.Position else round.zone.arena.Position
	info.seconds = seconds
	round:fire("finale", info)
	task.wait(seconds)
end

-- leavers, resets, movement and power-ups; runs next to the game until the round is closed
local function watch(round, game_)
	while not round.closed do
		for _, p in round.players do
			if round.left[p] or round.gone[p] then
				continue
			end
			local hrp = hrpOf(p)
			local h = p.Character and p.Character:FindFirstChildOfClass("Humanoid")
			local lost = not p.Parent or not hrp or not h or h.Health <= 0
			if not round.ended then
				-- players still in play must stay near the arena (the Home button counts as quitting)
				local far = false
				if hrp and round.active[p] then
					if game_.inBounds then
						far = not game_.inBounds(round, hrp.Position)
					else
						far = (hrp.Position - round.zone.arena.Position).Magnitude > round.zone.arenaRadius + 250
					end
				end
				if lost or far then
					round:leave(p)
				end
			elseif not p.Parent then
				round:leave(p)
			elseif lost or (round.phase == "podium" and hrp and (hrp.Position - round.zone.podium.Position).Magnitude > 250) then
				round:release(p)
			end
		end
		if not round.ended then
			if round.playing and os.clock() >= round.t0 then
				for _, p in round.players do
					if p:GetAttribute("Frozen") and round.active[p] then
						p:SetAttribute("Frozen", nil)
					end
				end
			end
			Powerups.tick(round)
		end
		task.wait(0.1)
	end
end

local function runRound(z: ZoneState, players: { Player })
	local id = z.id
	local def = MG.games[id]
	local game_ = GAMES[id]
	local folder = Instance.new("Folder")
	folder.Name = id
	folder.Parent = runtime
	local round = setmetatable({
		id = id,
		def = def,
		zone = Layout.zones[id],
		players = players,
		active = {},
		left = {}, -- quit: no gift
		gone = {}, -- finished, but went away before the end of the podium scene
		held = {}, -- player -> the part we anchored
		skipped = {},
		outAt = {},
		folder = folder,
		duration = def.duration,
		t0 = os.clock() + INTRO + COUNTDOWN,
		phase = "setup", -- setup | intro | play | finale | podium
		playing = false, -- the countdown or the game runs
		ended = false, -- the game is over: nothing scores or hurts any more
		closed = false,
		finale = nil :: any,
		won = nil :: any,
		featured = z.featured,
	}, Round)
	z.round = round
	z.status = "running"
	for _, p in players do
		round.active[p] = true
		p:SetAttribute("InMiniGame", id)
		p:SetAttribute("Frozen", true)
		Powerups.movement(p)
	end
	if game_.prepare then
		game_.prepare(round)
	end
	for i, p in players do
		teleport(p, game_.spawn(round, i, #players))
		round:hold(p, true)
	end
	task.spawn(function()
		while not round.closed do
			local ok, err = pcall(watch, round, game_)
			if not ok then
				warn("[MiniGame] " .. id .. " watch:", err)
				task.wait(0.5)
			end
		end
	end)
	playIntro(round, game_)

	round.t0 = os.clock() + COUNTDOWN
	round.phase = "play"
	round.playing = true
	for _, p in players do
		round:hold(p, false)
	end
	round:fire("start", { game = id, name = def.name, goal = def.goal, duration = def.duration, featured = z.featured, players = round:activeCount() })
	task.wait(COUNTDOWN)
	local ok, results = true, {}
	if round:activeCount() > 0 then
		ok, results = pcall(game_.run, round)
	end
	round.ended = true
	round.playing = false
	if not ok or type(results) ~= "table" then
		warn("[MiniGame] " .. id .. " error:", results)
		results = {}
		round.finale = nil
	end
	-- anyone the game didn't rank gets bronze
	local ranked = {}
	for i = #results, 1, -1 do
		local r = results[i]
		if type(r) == "table" and r.player and not ranked[r.player] then
			ranked[r.player] = true
		else
			table.remove(results, i)
		end
	end
	for _, p in players do
		if not ranked[p] then
			table.insert(results, { player = p, value = 0, text = "-", tier = "Bronze" })
		end
	end
	round.phase = "finale"
	local anyone = false
	for _, p in players do
		anyone = anyone or round:here(p)
	end
	if anyone then
		playFinale(round, results)
	end
	local final = {}
	for _, r in results do
		if not round.left[r.player] and r.player.Parent then
			table.insert(final, r)
		end
	end
	folder:Destroy()
	-- podium
	local podium = Layout.zones[id].podium
	round.phase = "podium"
	round.skipped = {}
	local userIds = {}
	for _, r in final do
		table.insert(userIds, r.player.UserId)
	end
	round:fireNear("roundover", {})
	local place = 0
	for i, r in final do
		local p = r.player
		if not round:here(p) then
			continue
		end
		place += 1
		round:hold(p, false)
		Powerups.clearPlayer(p)
		p:SetAttribute("Frozen", true) -- until the podium scene is over (or skipped)
		if i <= 3 then
			local spot = Layout.podiumSpots[i]
			teleport(p, podium * CFrame.new(spot + Vector3.new(0, 3, 0))) -- facing the front of the podium
			Powerups.emote(p, if i == 1 and round.won then "Victory" else "Cheer")
		else
			teleport(p, round.zone.exit * CFrame.new(rng:NextNumber(-8, 8), 0, rng:NextNumber(-3, 3)))
			Powerups.emote(p, "Cheer", 3)
		end
		Powerups.movement(p)
	end
	if place > 0 then
		round:fire("results", { game = id, name = def.name, rows = rankRows(final), userIds = userIds, won = round.won, featured = round.featured, seconds = PODIUM })
		if final[1] and #final >= 2 and id ~= Layout.bossId then
			Net.notifyAll(final[1].player.DisplayName .. " won " .. def.name .. "!", Color3.fromRGB(255, 220, 90), "global")
		end
		local untilT = os.clock() + PODIUM
		while os.clock() < untilT do
			task.wait(0.1)
			local watching = false
			for _, r in final do
				local p = r.player
				if round:here(p) then
					if not round.skipped[p] then
						watching = true
					elseif p:GetAttribute("Frozen") then
						p:SetAttribute("Frozen", nil)
						Powerups.movement(p)
					end
				end
			end
			if not watching then
				break
			end
		end
	end
	round.closed = true
	for i, r in final do
		local p = r.player
		if round.left[p] or not p.Parent then
			continue
		end
		if round:here(p) then
			Powerups.emote(p, nil)
			p:SetAttribute("InMiniGame", nil)
			Powerups.clearPlayer(p)
			SpeedService.refresh(p)
			Net.MiniGame:FireClient(p, "ended", {})
			-- step the podium players down
			local hrp = hrpOf(p)
			if i <= 3 and hrp and (hrp.Position - podium.Position).Magnitude < 14 then
				teleport(p, round.zone.exit * CFrame.new(-6 + i * 3, 0, 0))
			end
		end
		local gifts = { Gifts.grant(p, r.tier) }
		if round.featured then
			table.insert(gifts, Gifts.grant(p, r.tier))
		end
		Net.MiniGame:FireClient(p, "gift", { gifts = gifts, tier = r.tier })
	end
	z.round = nil
	z.status = "idle"
	z.featured = false
end

local function startZone(z: ZoneState, players: { Player })
	if #players == 0 then
		z.status = "idle"
		z.featured = false
		return
	end
	z.status = "running"
	task.spawn(function()
		local ok, err = pcall(runRound, z, players)
		if not ok then
			warn("[MiniGame] round failed:", err)
			local round = z.round
			if round then
				round.ended = true
				round.closed = true
				round.folder:Destroy()
			end
			for _, p in players do
				if round then
					round:hold(p, false)
				end
				if p.Parent and p:GetAttribute("InMiniGame") == z.id then
					Powerups.emote(p, nil)
					teleport(p, Layout.zones[z.id].exit * CFrame.new(rng:NextNumber(-8, 8), 0, rng:NextNumber(-3, 3)))
					p:SetAttribute("InMiniGame", nil)
					Powerups.clearPlayer(p)
					SpeedService.refresh(p)
					Net.MiniGame:FireClient(p, "ended", {})
				end
			end
			z.status = "idle"
			z.round = nil
			z.featured = false
		end
	end)
end

-- queue pads
task.spawn(function()
	local lastHint: { [Player]: string } = {}
	while true do
		task.wait(0.25)
		local now = os.clock()
		for _, z in zones do
			if z.status ~= "running" then
				local list = onPad(z)
				local isBoss = z.id == Layout.bossId
				if z.status == "idle" and #list > 0 and not isBoss then
					z.status = "countdown"
					z.countdownEnd = now + MG.queueTime
				elseif z.status == "countdown" and #list == 0 and not z.featured and not isBoss then
					z.status = "idle"
				elseif z.status == "countdown" and now >= z.countdownEnd then
					startZone(z, list)
				end
				if z.status == "countdown" then
					local secs = math.max(0, math.ceil(z.countdownEnd - now))
					for _, p in list do
						local key = z.id .. secs
						if lastHint[p] ~= key then
							lastHint[p] = key
							Net.MiniGame:FireClient(p, "queue", { name = MG.games[z.id].name, seconds = secs, count = #list, featured = z.featured })
						end
					end
				end
			end
			setLabel(z)
		end
	end
end)

-- featured game + invite
Net.MiniGame.OnServerEvent:Connect(function(player, action, arg)
	if action == "join" and type(arg) == "string" then
		local z = zones[arg]
		if not z or z.status ~= "countdown" or MiniGameService.inGame(player) then
			return
		end
		local ok, why = canEnter(player)
		if not ok then
			Net.notify(player, why :: string, Color3.fromRGB(255, 200, 80))
			return
		end
		local pad = Layout.zones[arg].pad
		task.spawn(teleport, player, pad * CFrame.new(rng:NextNumber(-3, 3), 3, rng:NextNumber(-3, 3)), true)
	elseif action == "skipIntro" then
		-- only counts once, and only for the round this player is in, while a scene plays
		local id = player:GetAttribute("InMiniGame")
		local z = if type(id) == "string" then zones[id] else nil
		local round = z and z.round
		if round and (round.phase == "intro" or round.phase == "podium") and table.find(round.players, player) and round:here(player) then
			round.skipped[player] = true
		end
	elseif action == "emote" and arg == "Flip" then
		local c = player.Character
		local last = c and c:GetAttribute("EmoteAt")
		if c and (not last or workspace:GetServerTimeNow() - last > 0.6) then
			Powerups.emote(player, "Flip", 0.8)
		end
	end
end)

-- New players aren't invited to anything (featured game, boss) until they've stolen their first
-- egg or been in the server a few minutes, so the "steal your first egg" quest comes first. They
-- can still walk to any zone themselves.
local INVITE_AFTER = 180
local joinedAt: { [Player]: number } = {}
local ready: { [Player]: boolean } = {}
Players.PlayerAdded:Connect(function(p)
	joinedAt[p] = os.clock()
end)
for _, p in Players:GetPlayers() do
	joinedAt[p] = joinedAt[p] or os.clock()
end

local function invitable(p: Player): boolean
	if not ready[p] then
		local profile = DataService.get(p)
		local stole = profile ~= nil and (profile.tutorial or 1) >= 2 -- the tutorial moves past 1 on the first steal
		if stole or os.clock() - (joinedAt[p] or os.clock()) >= INVITE_AFTER then
			ready[p] = true
		end
	end
	return ready[p] == true
end
MiniGameService.invitable = invitable

local soonestHatch: (Player) -> number?

-- the invite for an open zone (featured game or boss), with the seconds left on it
local function sendInvite(p: Player, z: ZoneState)
	local left = math.max(1, math.ceil(z.countdownEnd - os.clock()))
	if z.id == Layout.bossId then
		Net.MiniGame:FireClient(p, "invite", { zone = z.id, name = "A BOSS SURFACED", boss = true, seconds = left, eggs = soonestHatch(p) })
	else
		Net.MiniGame:FireClient(p, "invite", { zone = z.id, name = MG.games[z.id].name, seconds = left })
	end
end

local function inviteAll(z: ZoneState)
	for _, p in Players:GetPlayers() do
		if invitable(p) then
			sendInvite(p, z)
		end
	end
end

-- someone who becomes ready while a featured game or boss is calling still gets that invite
task.spawn(function()
	while true do
		task.wait(2)
		for _, p in Players:GetPlayers() do
			if not ready[p] and invitable(p) then
				for _, z in zones do
					if z.status == "countdown" and (z.featured or z.id == Layout.bossId) and z.countdownEnd - os.clock() > 3 then
						sendInvite(p, z)
					end
				end
			end
		end
	end
end)

Players.PlayerRemoving:Connect(function(p)
	seenIntro[p] = nil
	joinedAt[p] = nil
	ready[p] = nil
end)

task.spawn(function()
	while true do
		nextFeaturedAt = os.clock() + MG.featuredInterval
		task.wait(MG.featuredInterval)
		if #Players:GetPlayers() == 0 then
			continue
		end
		local idle = {}
		for _, z in zones do
			if z.status == "idle" and z.id ~= Layout.bossId then
				table.insert(idle, z)
			end
		end
		if #idle > 0 then
			local z = idle[rng:NextInteger(1, #idle)]
			z.featured = true
			z.status = "countdown"
			z.countdownEnd = os.clock() + MG.featuredWindow
			inviteAll(z)
		end
	end
end)

-- the boss timer: a boss surfaces every few minutes and everyone gets an invite (players with
-- eggs hatching are told how long they have)
function soonestHatch(p: Player): number?
	local profile = DataService.get(p)
	local best: number? = nil
	if profile then
		for _, e in profile.tankContent do
			if e.kind == "clam" and Config.Rarities[e.rarity] then
				local left = e.placedAt + Config.Rarities[e.rarity].hatch - os.time()
				if left > 0 and (not best or left < best) then
					best = left
				end
			end
		end
	end
	return best
end

function MiniGameService.callBoss()
	local z = zones[Layout.bossId]
	if z.status ~= "idle" then
		return
	end
	nextBossAt = os.clock() + MG.boss.interval
	z.status = "countdown"
	z.countdownEnd = os.clock() + MG.boss.callWindow
	inviteAll(z)
end

task.spawn(function()
	while true do
		task.wait(1)
		if os.clock() >= nextBossAt and #Players:GetPlayers() > 0 then
			MiniGameService.callBoss()
		end
	end
end)

---------------------------------------------------------------------------
-- island upkeep: portal home, falling off, Studio debug
---------------------------------------------------------------------------
do
	local core = island:FindFirstChild("HomePortalCore", true) :: BasePart?
	local cooldown: { [Player]: number } = {}
	if core then
		core.Touched:Connect(function(hit)
			local p = Players:GetPlayerFromCharacter(hit.Parent)
			if not p or MiniGameService.inGame(p) then
				return
			end
			local now = os.clock()
			if now - (cooldown[p] or 0) < 2 then
				return
			end
			cooldown[p] = now
			PlotService.teleportHome(p)
		end)
	end
end

task.spawn(function()
	local c = Layout.center
	while true do
		task.wait(0.5)
		for _, p in Players:GetPlayers() do
			local hrp = hrpOf(p)
			if hrp and not MiniGameService.inGame(p) then
				local pos = hrp.Position
				local flat = Vector2.new(pos.X - c.X, pos.Z - c.Z).Magnitude
				if (pos.Y < Layout.killY and pos.Y > 150 and flat < 1200) or Layout.race.inSea(pos) then
					teleport(p, Layout.spawn)
				end
			end
		end
	end
end)

-- Studio: start a zone's game right away with the asking player (and anyone on its pad).
function MiniGameService.debugStart(player: Player, which: any)
	if not RunService:IsStudio() then
		return
	end
	if which == "forget" then
		seenIntro[player] = nil
		return
	end
	if which == "BossCall" then
		MiniGameService.callBoss()
		return
	end
	-- "Boss:Matriarch" / "Boss:Clamjaw": fight that boss next
	if type(which) == "string" and string.sub(which, 1, 5) == "Boss:" then
		require(script.Games.Boss).forceNext(string.sub(which, 6))
		which = "Boss"
	end
	local id = if type(which) == "string" and zones[which] then which elseif which == "pearl" then "Pearl" else "Dodge"
	local z = zones[id]
	if z.status == "running" or MiniGameService.inGame(player) then
		return
	end
	local ok, why = canEnter(player)
	if not ok then
		Net.notify(player, why :: string, Color3.fromRGB(255, 200, 80))
		return
	end
	local list = onPad(z)
	if not table.find(list, player) then
		table.insert(list, player)
	end
	startZone(z, list)
end

-- (older callers)
function MiniGameService.run(gameName: string)
	for id, def in MG.games do
		if def.name == gameName then
			local z = zones[id]
			if z.status == "idle" then
				z.status = "countdown"
				z.countdownEnd = os.clock() + MG.featuredWindow
				z.featured = true
				inviteAll(z)
			end
		end
	end
end

Players.PlayerRemoving:Connect(function(p)
	for _, z in zones do
		if z.round and table.find(z.round.players, p) then
			z.round:leave(p)
		end
	end
end)

DataService.onLoaded(function(player, profile)
	if profile.giftEggs and #profile.giftEggs > 0 then
		player:SetAttribute("GiftEggs", #profile.giftEggs)
	end
end)

-- What's going on, for the lobby's What's On board (LobbyService).
function MiniGameService.status()
	local z = zones[Layout.bossId]
	local featured = nil
	for _, zz in zones do
		if zz.featured then
			featured = zz
		end
	end
	return {
		boss = z.status, -- idle | countdown | running
		bossName = GAMES.Boss.nextName(),
		bossIn = math.max(0, nextBossAt - os.clock()),
		callLeft = if z.status == "countdown" then math.max(0, z.countdownEnd - os.clock()) else nil,
		fightLeft = if z.round then math.max(0, z.round:timeLeft()) else nil,
		featured = if featured then MG.games[featured.id].name else nil,
		featuredIn = math.max(0, nextFeaturedAt - os.clock()),
	}
end

MiniGameService.Gifts = Gifts
MiniGameService.zones = zones
return MiniGameService
