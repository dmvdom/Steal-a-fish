-- The Lost Dimension's opening show, server side (client/Dimension plays it).
--   profile.dimension  0 = nothing seen yet, 1 = saw the gate open (and got the gift), 2 = saw the arrival
-- The gift is given once, when the gate opens. While someone flies over the new ocean, two extra
-- streaming points load it for them; they go away when the flight ends (or after a while).
local Players = game:GetService("Players")

local Config = require(game.ReplicatedStorage.Shared.Config)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local Gifts = require(script.Parent.MiniGameService.Gifts)

local DimensionService = {}

local WORLD = 4
local LONGEST = 50 -- seconds a flight may take before the extra loading stops by itself

---------------------------------------------------------------------------
-- The gift
---------------------------------------------------------------------------
local function give(player: Player, profile)
	local G = Config.DimensionGift
	profile.gems += G.gems
	profile.giftEggs = profile.giftEggs or {}
	table.insert(profile.giftEggs, { rarity = G.egg, variant = "Normal", world = Config.GALACTIC })
	Gifts.placeWaiting(player, profile) -- straight into a free hatchery if there is one
	player:SetAttribute("GiftEggs", #profile.giftEggs)
end

-- the gate has opened on their screen
function DimensionService.unlocked(player: Player)
	local profile = DataService.get(player)
	if not profile or (profile.dimension or 0) >= 1 or not Config.worldUnlocked(profile, WORLD) then
		return
	end
	profile.dimension = 1
	give(player, profile)
	Net.dirty(player)
end

---------------------------------------------------------------------------
-- The flight
---------------------------------------------------------------------------
local foci: { [Player]: { BasePart } } = {}
local flight: { [Player]: number } = {}

local function clear(player: Player)
	local list = foci[player]
	foci[player] = nil
	for _, part in list or {} do
		pcall(function()
			player:RemoveReplicationFocus(part)
		end)
		part:Destroy()
	end
	if player.Parent then
		player:SetAttribute("Arriving", nil)
	end
end

-- They are on Dragonbone Beach: load the ocean ahead and tell their client to start.
function DimensionService.arriving(player: Player)
	clear(player)
	local w = Config.Worlds[WORLD]
	local parts = {}
	for _, share in { 0.42, 0.8 } do
		local part = Instance.new("Part")
		part.Name = "FlightFocus"
		part.Size = Vector3.one
		part.Transparency = 1
		part.Anchored = true
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.Position = Vector3.new(0, -20, w.originZ + (w.zBottom - w.originZ) * share)
		part.Parent = workspace
		pcall(function()
			player:AddReplicationFocus(part)
		end)
		table.insert(parts, part)
	end
	foci[player] = parts
	local id = (flight[player] or 0) + 1
	flight[player] = id
	player:SetAttribute("Arriving", true)
	task.delay(LONGEST, function()
		if flight[player] == id and foci[player] then
			clear(player)
		end
	end)
end

-- first visit? (WorldService.travel asks)
function DimensionService.firstVisit(profile): boolean
	return (profile.dimension or 0) < 2
end

function DimensionService.arrived(player: Player)
	clear(player)
	local profile = DataService.get(player)
	if not profile or (profile.dimension or 0) >= 2 or not Config.worldUnlocked(profile, WORLD) then
		return
	end
	if (profile.dimension or 0) < 1 then
		give(player, profile) -- walked in before the gate scene could play: the gift still counts
	end
	profile.dimension = 2
	Net.dirty(player)
end

-- the explorer's log on Dragonbone Beach plays it again
function DimensionService.replay(player: Player)
	local profile = DataService.get(player)
	local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if profile and root and not foci[player] and Config.worldUnlocked(profile, WORLD) and Config.worldAtZ(root.Position.Z) == WORLD and not Config.biomeAtZ(root.Position.Z) then
		DimensionService.arriving(player)
	end
end

Players.PlayerRemoving:Connect(function(player)
	clear(player)
	flight[player] = nil
end)

return DimensionService
