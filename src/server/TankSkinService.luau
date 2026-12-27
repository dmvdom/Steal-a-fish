-- Big Tank skins (Base decorating step 4b): buy, switch and win skins for your Big Tank so
-- visitors see it. Cosmetic only. Saved in profile.tankSkin / profile.tankSkinsOwned.
--   TankSkinService.buy(player, id)            Decor Shop (cash or gems, Config.TankSkins.Prices)
--   TankSkinService.equip(player, id)          put an owned skin on show
--   TankSkinService.grantTrophy(player, boss)  Boss Lagoon win hook (boss = def.name)
-- Also shows the skin's shine on the base sign and fills the Fanciest Tank board in Shell
-- Square (any TextLabel named "FanciestList" under workspace.Map).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local TankSkins = require(ReplicatedStorage.Shared.TankSkins)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local BigTank = require(script.Parent.Map.BigTank)

local TankSkinService = {}

local RED = Color3.fromRGB(255, 110, 90)
local GREEN = Color3.fromRGB(120, 230, 140)
local cfg = Config.TankSkins
local shownOn: { [Player]: Model } = {}
local lastAction: { [Player]: number } = {}

local trophyOf: { [string]: string } = {} -- boss name -> skin id
for id, def in TankSkins do
	if def.trophy then
		trophyOf[def.trophy] = id
	end
end

local function owns(profile, id: string): boolean
	return id == cfg.DEFAULT or profile.tankSkinsOwned[id] == true
end

local function shineColor(shine: number): Color3
	if shine >= 7 then
		return Color3.fromRGB(255, 170, 60)
	elseif shine >= 4 then
		return Color3.fromRGB(220, 150, 255)
	elseif shine >= 1 then
		return Color3.fromRGB(120, 230, 255)
	end
	return Color3.fromRGB(210, 210, 210)
end

-- A strip under the base sign: "SHINE 7 - Clamjaw's Wreck" (blank on an empty base).
local function shineLabel(plot: Model): TextLabel?
	local sign = plot:FindFirstChild("Sign") :: BasePart?
	if not sign then
		return nil
	end
	local strip = plot:FindFirstChild("ShineSign") :: BasePart?
	if not strip then
		strip = Instance.new("Part")
		strip.Name = "ShineSign"
		strip.Anchored = true
		strip.CanCollide = false
		strip.CanQuery = false
		strip.CanTouch = false
		strip.Size = Vector3.new(sign.Size.X * 0.7, 1.8, 0.3)
		strip.CFrame = sign.CFrame * CFrame.new(0, -sign.Size.Y / 2 - 1.1, 0)
		strip.Color = sign.Color
		strip.Parent = plot
		local sg = Instance.new("SurfaceGui")
		sg.Name = "ShineGui"
		sg.Face = Enum.NormalId.Front
		sg.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		sg.PixelsPerStud = 30
		sg.LightInfluence = 0
		local t = Instance.new("TextLabel")
		t.Name = "Shine"
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundTransparency = 1
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextStrokeTransparency = 0
		t.Text = ""
		t.Parent = sg
		sg.Parent = strip
	end
	return strip:FindFirstChild("Shine", true) :: TextLabel?
end

local function showOn(plot: Model, id: string?, owner: Player?)
	local skin = if id and TankSkins[id] then id else cfg.DEFAULT
	local ok, err = pcall(BigTank.applySkin, plot, skin)
	if not ok then
		warn("[TankSkinService] couldn't apply skin", skin, err)
	end
	local shine = if owner then cfg.Shine[skin] or 0 else 0
	plot:SetAttribute("TankSkin", if owner then skin else nil)
	plot:SetAttribute("TankShine", if owner then shine else nil)
	local label = shineLabel(plot)
	if label then
		label.Text = if owner then string.format("TANK SHINE %d  -  %s", shine, TankSkins[skin].name) else ""
		label.TextColor3 = shineColor(shine)
		local strip = label:FindFirstAncestorWhichIsA("BasePart")
		if strip then
			strip.Transparency = if owner then 0 else 1
		end
	end
end

---------------------------------------------------------------------------
-- Fanciest Tank board (Shell Square)
---------------------------------------------------------------------------
local boardLabels: { TextLabel } = {}
local function findBoards()
	table.clear(boardLabels)
	local map = workspace:FindFirstChild("Map")
	if not map then
		return
	end
	for _, d in map:GetDescendants() do
		if d.Name == "FanciestList" and d:IsA("TextLabel") then
			table.insert(boardLabels, d)
		end
	end
end

function TankSkinService.ranking(n: number?): { { id: number, name: string, skin: string, shine: number, owned: number } }
	local list = {}
	for player in shownOn do
		local profile = DataService.get(player)
		if profile and player.Parent then
			local owned = 0
			for _ in profile.tankSkinsOwned do
				owned += 1
			end
			local skin = if TankSkins[profile.tankSkin] then profile.tankSkin else cfg.DEFAULT
			table.insert(list, { id = player.UserId, name = player.DisplayName, skin = skin, shine = cfg.Shine[skin] or 0, owned = owned })
		end
	end
	table.sort(list, function(a, b)
		if a.shine ~= b.shine then
			return a.shine > b.shine
		end
		if a.owned ~= b.owned then
			return a.owned > b.owned
		end
		return a.name < b.name
	end)
	if n then
		list = { table.unpack(list, 1, n) }
	end
	return list
end

local function refreshBoard()
	local top = TankSkinService.ranking(5)
	local lines = {}
	for i, e in top do
		table.insert(lines, string.format("%d. %s  -  %s  (Shine %d)", i, e.name, TankSkins[e.skin].name, e.shine))
	end
	local text = if #lines > 0 then table.concat(lines, "\n") else "No tanks yet!"
	ReplicatedStorage:SetAttribute("FanciestTanks", text)
	if #boardLabels == 0 then
		findBoards()
	end
	for _, label in boardLabels do
		if label.Parent then
			label.Text = text
		end
	end
end

---------------------------------------------------------------------------
-- Actions
---------------------------------------------------------------------------
local function refresh(player: Player)
	local plot = PlotService.getPlot(player)
	local profile = DataService.get(player)
	if not plot or not profile then
		return
	end
	if not owns(profile, profile.tankSkin) or not TankSkins[profile.tankSkin] then
		profile.tankSkin = cfg.DEFAULT
	end
	shownOn[player] = plot
	showOn(plot, profile.tankSkin, player)
	local tank = plot:FindFirstChild("BigTank")
	if tank then
		tank:SetAttribute("FishTheme", nil) -- a new skin has untinted glass: theme it again
	end
	pcall(BigTank.applyTheme, plot, Net.tankTheme(profile))
	refreshBoard()
end
TankSkinService.refresh = refresh

local function cooled(player: Player): boolean
	local now = os.clock()
	if now - (lastAction[player] or 0) < cfg.COOLDOWN then
		return false
	end
	lastAction[player] = now
	return true
end

function TankSkinService.equip(player: Player, id: any)
	local profile = DataService.get(player)
	if not profile or type(id) ~= "string" or not TankSkins[id] or not cooled(player) then
		return
	end
	if not owns(profile, id) then
		return Net.notify(player, "You don't own that tank skin yet", RED)
	end
	profile.tankSkin = id
	refresh(player)
	Net.dirty(player)
end

function TankSkinService.buy(player: Player, id: any)
	local profile = DataService.get(player)
	if not profile or type(id) ~= "string" or not TankSkins[id] then
		return
	end
	local price = cfg.Prices[id]
	if not price then
		return Net.notify(player, if TankSkins[id].trophy then "Win this one by beating " .. TankSkins[id].trophy .. " in the Boss Lagoon!" else "That skin isn't for sale", RED)
	end
	if owns(profile, id) or not cooled(player) then
		return
	end
	local name = TankSkins[id].name
	if price.gems then
		if not Net.spendGems(profile, price.gems, true) then -- cosmetic: bought gems spend first
			return Net.notify(player, string.format("You need %d Seashells for the %s skin", price.gems, name), RED)
		end
	else
		if profile.cash < price.cash then
			return Net.notify(player, "You need " .. Format.cash(price.cash) .. " for the " .. name .. " skin", RED)
		end
		profile.cash -= price.cash
	end
	profile.tankSkinsOwned[id] = true
	profile.tankSkin = id -- show it off straight away
	Net.notify(player, name .. " tank skin unlocked and on show!", GREEN, "big")
	refresh(player)
	Net.dirty(player)
end

-- Boss Lagoon hook: called by MiniGameService/Games/Boss.luau when a boss is beaten.
function TankSkinService.grantTrophy(player: Player, bossName: string)
	local id = trophyOf[bossName]
	local profile = DataService.get(player)
	if not id or not profile or profile.tankSkinsOwned[id] then
		return
	end
	profile.tankSkinsOwned[id] = true
	Net.notify(player, "Trophy tank skin won: " .. TankSkins[id].name .. "! Put it on in the Decor Shop.", Color3.fromRGB(255, 200, 80), "big")
	refresh(player)
	Net.dirty(player)
end

-- Studio testing: own every skin.
function TankSkinService.grantAll(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	for id in TankSkins do
		profile.tankSkinsOwned[id] = true
	end
	refresh(player)
	Net.dirty(player)
end

---------------------------------------------------------------------------
-- Every free base shows the default skin; claimed ones show the owner's.
---------------------------------------------------------------------------
local plots = workspace:WaitForChild("Map"):WaitForChild("Plots")
for _, plot in plots:GetChildren() do
	if plot:IsA("Model") then
		task.spawn(showOn, plot, nil, nil)
	end
end
PlotService.Claimed:Connect(refresh)
for _, player in Players:GetPlayers() do
	task.spawn(refresh, player)
end
Players.PlayerRemoving:Connect(function(player)
	lastAction[player] = nil
	local plot = shownOn[player]
	shownOn[player] = nil
	if plot then
		showOn(plot, nil, nil)
		pcall(BigTank.applyTheme, plot, nil)
	end
	refreshBoard()
end)

-- Fish tank themes follow what's in the Big Tank (applyTheme does nothing when it's unchanged).
task.spawn(function()
	while true do
		task.wait(2)
		for player, plot in shownOn do
			local profile = DataService.get(player)
			if profile and plot.Parent then
				pcall(BigTank.applyTheme, plot, Net.tankTheme(profile))
			end
		end
	end
end)

-- Big Tank menu toggle: show the fish theme or keep just the bought skin.
function TankSkinService.setFishTheme(player: Player, on: any)
	local profile = DataService.get(player)
	if not profile or type(on) ~= "boolean" then
		return
	end
	profile.fishTheme = on
	local plot = shownOn[player]
	if plot then
		pcall(BigTank.applyTheme, plot, Net.tankTheme(profile))
	end
	Net.dirty(player)
end
task.delay(5, refreshBoard)

return TankSkinService
