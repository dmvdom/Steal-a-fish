-- Fish perks (Shared/FishPerks): mirrors each player's capped perk totals onto player attributes
-- (PerkSpeed, PerkClaw, ... for client visuals like the claw reach ring) and refreshes their speed
-- when followed fish change. The values themselves are always read on the server via Net.perks.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FishPerks = require(ReplicatedStorage.Shared.FishPerks)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local SpeedService = require(script.Parent.SpeedService)

local PerkService = {}

local last: { [Player]: string } = {}

local function attrName(kind: string): string
	return "Perk" .. kind:sub(1, 1):upper() .. kind:sub(2)
end

function PerkService.update(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local perks = Net.perks(profile)
	local key = ""
	for _, kind in FishPerks.ORDER do
		key ..= kind .. "=" .. tostring(perks[kind] or 0) .. ";"
	end
	if last[player] == key then
		return
	end
	local speedChanged = last[player] == nil or (player:GetAttribute("PerkSpeed") or 0) ~= (perks.speed or 0)
	last[player] = key
	for _, kind in FishPerks.ORDER do
		player:SetAttribute(attrName(kind), perks[kind])
	end
	if speedChanged then
		SpeedService.refresh(player)
	end
	Net.dirty(player) -- income / hatch timers depend on perks too
end

task.spawn(function()
	while true do
		task.wait(1)
		for _, player in Players:GetPlayers() do
			task.spawn(PerkService.update, player)
		end
	end
end)

Players.PlayerRemoving:Connect(function(player)
	last[player] = nil
end)

return PerkService
