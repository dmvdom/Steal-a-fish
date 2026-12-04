-- Shell Square's live boards (Fun lobby step 2):
--   * TOP THIEVES: eggs stolen this server (since each player joined) + all-time (an
--     OrderedDataStore of profile.stolen; ClamService counts each steal)
--   * RICHEST: cash per second, FASTEST: Speed (players in this server)
--   * WHAT'S ON: the next boss, the featured mini-game, the Loch Ness Monster's lair eggs
--   * the server's top thief wears a pirate hat
-- The boards are built by Map/Plaza.luau; this only writes their rows.
local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Format = require(ReplicatedStorage.Shared.Format)
local Config = require(ReplicatedStorage.Shared.Config)
local ClamBuilder = require(ReplicatedStorage.Shared.ClamBuilder)
local DataService = require(script.Parent.DataService)
local ClamService = require(script.Parent.ClamService)
local Net = require(script.Parent.Net)
local MiniGameService = require(script.Parent.MiniGameService)

local LobbyService = {}

local REFRESH = 5 -- seconds between board updates
local ALL_TIME_EVERY = 60 -- seconds between all-time saves/reads

local joinStolen: { [Player]: number } = {}
DataService.onLoaded(function(player, profile)
	joinStolen[player] = profile.stolen or 0
end)
Players.PlayerRemoving:Connect(function(player)
	joinStolen[player] = nil
end)

local function sessionStolen(p: Player): number
	local profile = DataService.get(p)
	return if profile and joinStolen[p] then (profile.stolen or 0) - joinStolen[p] else 0
end

---------------------------------------------------------------------------
-- board rows
---------------------------------------------------------------------------
local function rowsOf(name: string): { TextLabel }?
	local map = workspace:FindFirstChild("Map")
	local sq = map and map:FindFirstChild("ShellSquare")
	local b = sq and sq:FindFirstChild(name)
	local screen = b and b:FindFirstChild("Screen")
	local gui = screen and screen:FindFirstChild("Gui")
	if not gui then
		return nil
	end
	local rows = {}
	local i = 1
	while gui:FindFirstChild("Row" .. i) do
		table.insert(rows, gui:FindFirstChild("Row" .. i) :: TextLabel)
		i += 1
	end
	return rows
end

local HEADER = Color3.fromRGB(150, 210, 255)
local GOLD = Color3.fromRGB(255, 215, 90)
local WHITE = Color3.new(1, 1, 1)

local function write(name: string, lines: { { string | Color3 } })
	local rows = rowsOf(name)
	if not rows then
		return
	end
	for i, row in rows do
		local l = lines[i]
		row.Text = if l then l[1] :: string else ""
		row.TextColor3 = if l and l[2] then l[2] :: Color3 else WHITE
	end
end

-- top `n` players by `value(p)`, formatted
local function top(n: number, value: (Player) -> number, fmt: (number) -> string): { { string | Color3 } }
	local list = {}
	for _, p in Players:GetPlayers() do
		if DataService.get(p) then
			table.insert(list, { p = p, v = value(p) })
		end
	end
	table.sort(list, function(a, b)
		return a.v > b.v
	end)
	local out = {}
	for i = 1, math.min(n, #list) do
		table.insert(out, { string.format("%d. %s   %s", i, list[i].p.DisplayName, fmt(list[i].v)), if i == 1 then GOLD else WHITE })
	end
	if #out == 0 then
		table.insert(out, { "Nobody yet!", WHITE })
	end
	return out
end

---------------------------------------------------------------------------
-- all-time thieves (OrderedDataStore; quietly off when saving isn't available)
---------------------------------------------------------------------------
local allTime: { { string | Color3 } } = { { "(loading...)", WHITE } }
local store: OrderedDataStore? = nil
pcall(function()
	store = DataStoreService:GetOrderedDataStore("StolenAllTime_v1")
end)
local saved: { [number]: number } = {}
local names: { [number]: string } = {}

local function refreshAllTime()
	if not store then
		allTime = { { "(saving is off here)", WHITE } }
		return
	end
	for _, p in Players:GetPlayers() do
		local profile = DataService.get(p)
		local n = profile and profile.stolen or 0
		if profile and n > 0 and saved[p.UserId] ~= n then
			local ok = pcall(function()
				(store :: OrderedDataStore):SetAsync(tostring(p.UserId), n)
			end)
			if ok then
				saved[p.UserId] = n
			end
			names[p.UserId] = p.DisplayName
		end
	end
	local ok, pages = pcall(function()
		return (store :: OrderedDataStore):GetSortedAsync(false, 4)
	end)
	if not ok then
		allTime = { { "(saving is off here)", WHITE } }
		return
	end
	local out = {}
	for i, entry in (pages :: DataStorePages):GetCurrentPage() do
		local id = tonumber(entry.key) or 0
		if not names[id] then
			local okName, nm = pcall(function()
				return Players:GetNameFromUserIdAsync(id)
			end)
			names[id] = if okName then nm else "?"
		end
		table.insert(out, { string.format("%d. %s   %d eggs", i, names[id], entry.value), if i == 1 then GOLD else WHITE })
	end
	allTime = if #out > 0 then out else { { "Be the first thief!", WHITE } }
end

---------------------------------------------------------------------------
-- the pirate hat for the top thief in this server
---------------------------------------------------------------------------
local hatOn: Player? = nil

local function makeHat(head: BasePart): Model
	local m = Instance.new("Model")
	m.Name = "ThiefHat"
	local function part(size: Vector3, off: CFrame, color: Color3): BasePart
		local p = Instance.new("Part")
		p.Size = size
		p.CFrame = head.CFrame * CFrame.new(0, 1.9, 0) * off
		p.Color = color
		p.Material = Enum.Material.SmoothPlastic
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.Massless = true
		p.Parent = m
		local w = Instance.new("WeldConstraint")
		w.Part0 = head
		w.Part1 = p
		w.Parent = p
		return p
	end
	local black, gold = Color3.fromRGB(30, 28, 35), Color3.fromRGB(255, 205, 50)
	part(Vector3.new(2.6, 0.3, 1.8), CFrame.new(), black)
	part(Vector3.new(1.7, 0.9, 1.3), CFrame.new(0, 0.55, 0), black)
	part(Vector3.new(1.75, 0.22, 1.35), CFrame.new(0, 0.25, 0), gold)
	part(Vector3.new(0.5, 0.5, 0.12), CFrame.new(0, 0.55, -0.68), Color3.new(1, 1, 1))
	part(Vector3.new(0.5, 0.3, 1.9), CFrame.new(1.2, 0.15, 0) * CFrame.Angles(0, 0, math.rad(25)), black)
	part(Vector3.new(0.5, 0.3, 1.9), CFrame.new(-1.2, 0.15, 0) * CFrame.Angles(0, 0, math.rad(-25)), black)
	local bb = Instance.new("BillboardGui")
	bb.Size = UDim2.fromOffset(140, 30)
	bb.StudsOffset = Vector3.new(0, 1.6, 0)
	bb.MaxDistance = 120
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextColor3 = gold
	t.TextStrokeTransparency = 0
	t.Text = "TOP THIEF"
	t.Parent = bb
	bb.Parent = m:GetChildren()[2]
	m.Parent = head.Parent
	return m
end

local function setHat(p: Player?)
	if hatOn and hatOn ~= p and hatOn.Character then
		local old = hatOn.Character:FindFirstChild("ThiefHat")
		if old then
			old:Destroy()
		end
	end
	hatOn = p
	if p and p.Character and not p.Character:FindFirstChild("ThiefHat") then
		local head = p.Character:FindFirstChild("Head") :: BasePart?
		if head then
			makeHat(head)
		end
	end
end

---------------------------------------------------------------------------
-- What's On
---------------------------------------------------------------------------
local function mmss(s: number): string
	s = math.max(0, math.floor(s))
	return string.format("%d:%02d", s // 60, s % 60)
end

local function lairEggs(): number
	local n = 0
	local clams = workspace:FindFirstChild("Clams")
	if clams then
		for _, m in clams:GetChildren() do
			if m:GetAttribute("Lair") then
				n += 1
			end
		end
	end
	return n
end

local function whatsOn(): { { string | Color3 } }
	local s = MiniGameService.status()
	local boss
	if s.boss == "running" then
		boss = string.format("%s: fight on! %s left", s.bossName, mmss(s.fightLeft or 0))
	elseif s.boss == "countdown" then
		boss = string.format("%s is up! Join in %s", s.bossName, mmss(s.callLeft or 0))
	else
		boss = string.format("%s in %s", s.bossName, mmss(s.bossIn))
	end
	local featured = if s.featured then s.featured .. ": 2X GIFTS now!" else "Next featured game in " .. mmss(s.featuredIn)
	local eggs = lairEggs()
	local lair = if eggs > 0 then string.format("%d Mythic/Secret egg%s waiting!", eggs, if eggs == 1 then "" else "s") else "All taken - they come back soon"
	return {
		{ "BOSS LAGOON", HEADER },
		{ boss, GOLD },
		{ "MINI-GAME ISLAND", HEADER },
		{ featured, WHITE },
		{ "LOCH NESS LAIR (Abyssal Trench)", HEADER },
		{ lair, WHITE },
		{ "", WHITE },
		{ "Press G or Mini-Games to play!", Color3.fromRGB(255, 160, 200) },
	}
end

---------------------------------------------------------------------------
-- stalls (Fun lobby step 4): Gem Shop + Decor Shop huts and the Rebirth Statue open their
-- panels on the client (client/Lobby reads the prompt's Opens attribute); the Daily Chest is a
-- free Silver gift once every 20 hours, with its odds printed on the dock
---------------------------------------------------------------------------
local DAILY = 20 * 3600
local Gifts = require(script.Parent.MiniGameService.Gifts)
local MG = Config.MiniGames

local function promptAt(model: Model, action: string, object: string, opens: string?): ProximityPrompt
	local cf, size = model:GetBoundingBox()
	local front = cf.Position + model:GetPivot().LookVector * (size.Z / 2 + 1)
	local anchor = Instance.new("Part")
	anchor.Name = "PromptAnchor"
	anchor.Size = Vector3.new(1, 1, 1)
	anchor.Transparency = 1
	anchor.Anchored = true
	anchor.CanCollide = false
	anchor.CanQuery = false
	anchor.CanTouch = false
	anchor.Position = Vector3.new(front.X, model:GetPivot().Position.Y + 3, front.Z)
	anchor.Parent = model
	local pp = Instance.new("ProximityPrompt")
	pp.ActionText = action
	pp.ObjectText = object
	pp.MaxActivationDistance = 12
	pp.RequiresLineOfSight = false
	pp.HoldDuration = 0
	if opens then
		pp:SetAttribute("Opens", opens)
	end
	pp.Parent = anchor
	return pp
end

local function dailyOdds(): string
	local t = MG.gifts.Silver
	local total = t.cash + t.gems + t.egg
	local eggTotal = 0
	for _, w in t.eggs do
		eggTotal += w
	end
	local eggs = {}
	for _, r in Config.RarityOrder do
		local w = t.eggs[r]
		if w then
			table.insert(eggs, string.format("%s %d%%", r, math.floor(w / eggTotal * 100 + 0.5)))
		end
	end
	return string.format("FREE DAILY CHEST\nCash %d%%  Seashells %d%%  Egg %d%%\nEggs: %s", math.floor(t.cash / total * 100 + 0.5), math.floor(t.gems / total * 100 + 0.5), math.floor(t.egg / total * 100 + 0.5), table.concat(eggs, ", "))
end

local function setupStalls()
	local sq = workspace:WaitForChild("Map"):WaitForChild("ShellSquare")
	local function spot(name: string): Model?
		local m = sq:WaitForChild(name, 10)
		return if m and m:IsA("Model") then m else nil
	end
	local gem, decor, statue, chest = spot("GemHut"), spot("DecorHut"), spot("RebirthStatue"), spot("DailyChest")
	if gem then
		promptAt(gem, "Shop", "Seashell Shop", "Shop")
	end
	if decor then
		promptAt(decor, "Shop", "Decor Shop", "Decor")
	end
	if statue then
		statue:SetAttribute("Statue", true)
		promptAt(statue, "Rebirth", "Rebirth Statue", "Shop")
	end
	if chest then
		local pp = promptAt(chest, "Open", "Daily Chest")
		-- the odds, printed on a little board by the dock
		local cf, size = chest:GetBoundingBox()
		local board = Instance.new("Part")
		board.Name = "OddsBoard"
		board.Anchored = true
		board.CanCollide = false
		board.Size = Vector3.new(7, 3.4, 0.3)
		board.Color = Color3.fromRGB(30, 40, 70)
		board.CFrame = chest:GetPivot() * CFrame.new(0, size.Y + 2.4, -size.Z / 2) * CFrame.Angles(0, math.pi, 0)
		board.Parent = chest
		for _, face in { Enum.NormalId.Front, Enum.NormalId.Back } do
			local g = Instance.new("SurfaceGui")
			g.Face = face
			g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
			g.PixelsPerStud = 40
			g.LightInfluence = 0
			local t = Instance.new("TextLabel")
			t.Size = UDim2.fromScale(1, 1)
			t.BackgroundTransparency = 1
			t.Font = Enum.Font.FredokaOne
			t.TextScaled = true
			t.TextColor3 = Color3.fromRGB(255, 230, 150)
			t.Text = dailyOdds()
			t.Parent = g
			g.Parent = board
		end
		local _ = cf
		pp.Triggered:Connect(function(player)
			local profile = DataService.get(player)
			if not profile then
				return
			end
			local left = (profile.dailyChestAt or 0) + DAILY - os.time()
			if left > 0 then
				Net.notify(player, string.format("The Daily Chest refills in %d:%02d", left // 3600, (left % 3600) // 60), Color3.fromRGB(255, 200, 80))
				return
			end
			profile.dailyChestAt = os.time()
			player:SetAttribute("DailyChestAt", profile.dailyChestAt)
			local g = Gifts.grant(player, "Silver")
			if g then
				Net.MiniGame:FireClient(player, "gift", { gifts = { g }, tier = "Silver" })
			end
		end)
	end
end
task.spawn(function()
	local ok, err = pcall(setupStalls)
	if not ok then
		warn("[LobbyService] stalls:", err)
	end
end)
DataService.onLoaded(function(player, profile)
	player:SetAttribute("DailyChestAt", profile.dailyChestAt or 0)
end)

---------------------------------------------------------------------------
-- the Golden Egg Fountain: the rarest egg anyone in the server is carrying or hatching
---------------------------------------------------------------------------
local VARIANT_RANK = { Normal = 0, Shiny = 1, Golden = 2, Diamond = 3 }
local shownKey: string? = nil

local function rarestEgg(): { rarity: string, variant: string, world: number, who: Player, what: string }?
	local best, bestScore = nil, -1
	local function consider(rarity: any, variant: any, world: any, who: Player, what: string)
		if type(rarity) ~= "string" or not Config.Rarities[rarity] then
			return
		end
		local v = if type(variant) == "string" then variant else "Normal"
		local score = Config.rarityIndex(rarity) * 10 + (VARIANT_RANK[v] or 0) + (if what == "carrying" then 0.5 else 0)
		if score > bestScore then
			best, bestScore = { rarity = rarity, variant = v, world = tonumber(world) or 1, who = who, what = what }, score
		end
	end
	for _, p in Players:GetPlayers() do
		local c = ClamService.getCarry(p)
		if c then
			consider(c.rarity, c.variant, c.world, p, "carrying")
		end
		local profile = DataService.get(p)
		if profile and type(profile.tankContent) == "table" then
			for _, e in profile.tankContent do
				if type(e) == "table" and e.kind == "clam" then
					consider(e.rarity, e.variant, e.world, p, "hatching")
				end
			end
		end
	end
	return best
end

local function updateFountain()
	local map = workspace:FindFirstChild("Map")
	local sq = map and map:FindFirstChild("ShellSquare")
	local fountain = sq and sq:FindFirstChild("GoldenEggFountain")
	local pillar = fountain and fountain:FindFirstChild("Pillar") :: BasePart?
	if not fountain or not pillar then
		return
	end
	local best = rarestEgg()
	local key = if best then table.concat({ best.rarity, best.variant, best.world, best.who.UserId, best.what }, "|") else "none"
	if key == shownKey then
		return
	end
	shownKey = key
	local old = fountain:FindFirstChild("ShowEgg")
	local info = fountain:FindFirstChild("EggInfo")
	local gui = info and info:FindFirstChild("Gui")
	local line = gui and gui:FindFirstChild("Line") :: TextLabel?
	local glow = fountain:FindFirstChild("EggGlow")
	local light = glow and glow:FindFirstChildOfClass("PointLight")
	local goldEgg = fountain:FindFirstChild("GoldEgg")
	-- only rebuild the egg model when the egg itself changes (not just who has it)
	local eggKey = if best then best.rarity .. "|" .. best.variant .. "|" .. best.world else nil
	if old and old:GetAttribute("EggKey") ~= eggKey then
		old:Destroy()
		old = nil
	end
	if best then
		if not old then
			local egg = ClamBuilder.build(best.rarity, best.variant, 1.5, false, best.world)
			egg.Name = "ShowEgg"
			egg:SetAttribute("EggKey", eggKey)
			for _, d in egg:GetDescendants() do
				if d:IsA("BasePart") then
					d.Anchored = true
					d.CanCollide = false
					d.CanQuery = false
					d.CanTouch = false
				end
			end
			egg:PivotTo(CFrame.new(pillar.Position + Vector3.new(0, pillar.Size.Y / 2 + 0.3, 0)))
			egg.Parent = fountain
		end
		if goldEgg then
			for _, d in goldEgg:GetDescendants() do
				if d:IsA("BasePart") then
					d.Transparency = 1
				end
			end
		end
		local color = ClamBuilder.shellColor(best.rarity, best.variant)
		if line then
			line.Text = string.format("%s (%s) - %s is %s it!", ClamBuilder.displayName(best.rarity, best.variant, best.world), best.rarity, best.who.DisplayName, best.what)
			line.TextColor3 = color
		end
		if light then
			light.Color = color
		end
	else
		if goldEgg then
			for _, d in goldEgg:GetDescendants() do
				if d:IsA("BasePart") then
					d.Transparency = 0
				end
			end
		end
		if line then
			line.Text = "No eggs out yet - go steal one!"
			line.TextColor3 = WHITE
		end
		if light then
			light.Color = GOLD
		end
	end
end

task.spawn(function()
	while true do
		task.wait(2)
		local ok, err = pcall(updateFountain)
		if not ok then
			warn("[LobbyService] fountain:", err)
		end
	end
end)

---------------------------------------------------------------------------
task.spawn(function()
	local lastAllTime = -math.huge
	while true do
		task.wait(REFRESH)
		local ok, err = pcall(function()
			if os.clock() - lastAllTime >= ALL_TIME_EVERY then
				lastAllTime = os.clock()
				refreshAllTime()
			end
			local server = top(4, sessionStolen, function(v)
				return v .. (if v == 1 then " egg" else " eggs")
			end)
			local thieves = { { "THIS SERVER", HEADER } }
			for _, l in server do
				table.insert(thieves, l)
			end
			table.insert(thieves, { "ALL-TIME", HEADER })
			for _, l in allTime do
				table.insert(thieves, l)
			end
			write("LeaderThieves", thieves)
			write("LeaderRich", top(8, function(p)
				local profile = DataService.get(p)
				return if profile then Net.totalIncome(profile) else 0
			end, function(v)
				return Format.cash(v) .. "/s"
			end))
			write("LeaderFast", top(8, function(p)
				local profile = DataService.get(p)
				return if profile then profile.speed else 0
			end, Format.short))
			write("WhatsOn", whatsOn())
			-- Fanciest Tank (Big Tank skins): best skin shine, then skins owned
			local svc = script.Parent:FindFirstChild("TankSkinService")
			if svc then
				local Skins = require(ReplicatedStorage.Shared.TankSkins)
				local lines = {}
				for i, r in require(svc).ranking(8) do
					local skin = Skins[r.skin]
					table.insert(lines, { string.format("%d. %s   %s", i, r.name, if skin then skin.name else r.skin), if i == 1 then GOLD else WHITE })
				end
				if #lines == 0 then
					lines = { { "Nobody yet!", WHITE } }
				end
				write("LeaderTank", lines)
			end
			-- hat for the top thief in this server (needs at least one steal)
			local best, bestN = nil, 0
			for _, p in Players:GetPlayers() do
				local n = sessionStolen(p)
				if n > bestN then
					best, bestN = p, n
				end
			end
			setHat(best)
		end)
		if not ok then
			warn("[LobbyService]", err)
		end
	end
end)

-- the hat comes back after a respawn
Players.PlayerAdded:Connect(function(p)
	p.CharacterAdded:Connect(function()
		task.wait(1)
		if hatOn == p then
			hatOn = nil
			setHat(p)
		end
	end)
end)

LobbyService.sessionStolen = sessionStolen
return LobbyService
