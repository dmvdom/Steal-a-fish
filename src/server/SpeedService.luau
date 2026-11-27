-- Speed stat: treadmill steps, treadmill upgrades, walk speed, biome unlocks and leaderstats.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)

local SpeedService = {}

local MAX_TREADMILL = 40
local lastStep: { [Player]: number } = {}

function SpeedService.refresh(player: Player)
	local profile = DataService.get(player)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not profile or not humanoid then
		return
	end
	if player:GetAttribute("InMiniGame") then
		return -- mini-games give everyone the same speed (MiniGameService/Powerups)
	end
	local ws = Config.walkSpeed(profile.speed)
	if player:GetAttribute("Carrying") then
		ws *= Config.CARRY_SLOW
	end
	humanoid.WalkSpeed = ws
	player:SetAttribute("WalkSpeed", ws)
end

---------------------------------------------------------------------------
-- Treadmill upgrade board
---------------------------------------------------------------------------
local function boardLabel(plot: Model): TextLabel?
	local treadmill = plot:FindFirstChild("Treadmill")
	local board = treadmill and treadmill:FindFirstChild("UpgradeBoard") :: BasePart?
	if not board then
		return nil
	end
	local gui = board:FindFirstChild("BoardGui") :: SurfaceGui?
	if not gui then
		local g = Instance.new("SurfaceGui")
		g.Name = "BoardGui"
		g.Face = Enum.NormalId.Front
		g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		g.PixelsPerStud = 40
		g.LightInfluence = 0
		local t = Instance.new("TextLabel")
		t.Name = "Text"
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundColor3 = Color3.fromRGB(20, 60, 90)
		t.TextColor3 = Color3.new(1, 1, 1)
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.Text = "Current Treadmill"
		local pad = Instance.new("UIPadding")
		pad.PaddingTop = UDim.new(0.08, 0)
		pad.PaddingBottom = UDim.new(0.08, 0)
		pad.PaddingLeft = UDim.new(0.05, 0)
		pad.PaddingRight = UDim.new(0.05, 0)
		pad.Parent = t
		t.Parent = g
		g.Parent = board
		gui = g
		local prompt = Instance.new("ProximityPrompt")
		prompt.Name = "UpgradePrompt"
		prompt.ActionText = "Upgrade Treadmill"
		prompt.ObjectText = "Current Treadmill"
		prompt.HoldDuration = 0.3
		prompt.RequiresLineOfSight = false
		prompt.MaxActivationDistance = 12
		prompt.Parent = board
		prompt.Triggered:Connect(function(player)
			if PlotService.getPlot(player) == plot then
				SpeedService.upgradeTreadmill(player)
			else
				Net.notify(player, "That's not your treadmill!", Color3.fromRGB(255, 90, 90))
			end
		end)
	end
	return (gui :: SurfaceGui):FindFirstChild("Text") :: TextLabel
end

function SpeedService.updateBoard(player: Player)
	local plot = PlotService.getPlot(player)
	local profile = DataService.get(player)
	if not plot or not profile then
		return
	end
	local t = boardLabel(plot)
	if not t then
		return
	end
	local lvl = profile.treadmill
	if lvl >= MAX_TREADMILL then
		t.Text = string.format("CURRENT TREADMILL\nLevel %d (MAX)\n+%s Speed/step", lvl, Format.short(Config.treadmillGain(lvl)))
	else
		t.Text = string.format(
			"CURRENT TREADMILL\nLevel %d > %d\n+%s > +%s /step\nUpgrade: %s",
			lvl,
			lvl + 1,
			Format.short(Config.treadmillGain(lvl)),
			Format.short(Config.treadmillGain(lvl + 1)),
			Format.cash(Config.treadmillCost(lvl))
		)
	end
end

function SpeedService.upgradeTreadmill(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	if profile.treadmill >= MAX_TREADMILL then
		Net.notify(player, "Your treadmill is maxed out!", Color3.fromRGB(255, 200, 80))
		return
	end
	local cost = Config.treadmillCost(profile.treadmill)
	if profile.cash < cost then
		Net.notify(player, "You need " .. Format.cash(cost) .. " to upgrade", Color3.fromRGB(255, 90, 90))
		return
	end
	profile.cash -= cost
	profile.treadmill += 1
	Net.notify(player, "Treadmill upgraded to Level " .. profile.treadmill .. "!", Color3.fromRGB(120, 255, 140))
	SpeedService.updateBoard(player)
	Net.dirty(player)
end

---------------------------------------------------------------------------
-- Steps
---------------------------------------------------------------------------
local function onBelt(player: Player, plot: Model): boolean
	local treadmill = plot:FindFirstChild("Treadmill")
	local belt = treadmill and treadmill:FindFirstChild("Belt") :: BasePart?
	local character = player.Character
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not belt or not hrp then
		return false
	end
	local rel = belt.CFrame:PointToObjectSpace(hrp.Position)
	return math.abs(rel.X) <= belt.Size.X / 2 + 2 and math.abs(rel.Z) <= belt.Size.Z / 2 + 2 and rel.Y > -2 and rel.Y < 9
end

Net.Step.OnServerEvent:Connect(function(player)
	local now = os.clock()
	if now - (lastStep[player] or 0) < Config.STEP_INTERVAL * 0.8 then
		return
	end
	local profile = DataService.get(player)
	local plot = PlotService.getPlot(player)
	if not profile or not plot or not onBelt(player, plot) then
		return
	end
	lastStep[player] = now
	local before = profile.speed
	profile.speed += Net.stepGain(profile)
	if profile.tutorial == 6 then
		profile.tutorial = 7
	end
	for i, biome in Config.Biomes do
		if i > 1 and before < biome.recSpeed and profile.speed >= biome.recSpeed then
			local reward = 25 * i * i
			profile.gems += reward
			Net.notify(player, "+" .. reward .. " Gems - You can now outrun the guardians of " .. biome.name .. "!", biome.accent, "big")
		end
	end
	SpeedService.refresh(player)
	Net.dirty(player)
end)

---------------------------------------------------------------------------
-- Player setup + leaderstats
---------------------------------------------------------------------------
local function setupLeaderstats(player: Player)
	local ls = Instance.new("Folder")
	ls.Name = "leaderstats"
	local cash = Instance.new("StringValue")
	cash.Name = "Cash"
	cash.Value = "$0"
	cash.Parent = ls
	local speed = Instance.new("StringValue")
	speed.Name = "Speed"
	speed.Value = "0"
	speed.Parent = ls
	ls.Parent = player
end

DataService.onLoaded(function(player, profile)
	setupLeaderstats(player)
	SpeedService.updateBoard(player)
	SpeedService.refresh(player)
	player.CharacterAdded:Connect(function(character)
		character:WaitForChild("Humanoid", 10)
		SpeedService.refresh(player)
	end)
	player:GetAttributeChangedSignal("Carrying"):Connect(function()
		SpeedService.refresh(player)
	end)
end)

Players.PlayerRemoving:Connect(function(player)
	lastStep[player] = nil
end)

task.spawn(function()
	while true do
		task.wait(1)
		for _, player in Players:GetPlayers() do
			local profile = DataService.get(player)
			local ls = player:FindFirstChild("leaderstats")
			if profile and ls then
				local stats = ls :: any
				stats.Cash.Value = Format.cash(profile.cash)
				stats.Speed.Value = Format.short(profile.speed)
			end
		end
	end
end)

return SpeedService
