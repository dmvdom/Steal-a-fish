-- The shop tour (shared/ShopTour): opening a stand for the first time marks it as learned in
-- profile.shopTour, and the last stop of the tour pays a few Seashells, once. Also runs the Boat Dock's
-- "Set Sail" prompt. Client: ShopTips (cards, goal ribbon, arrows).
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ShopTour = require(ReplicatedStorage.Shared.ShopTour)
local BoatService = require(script.Parent.BoatService)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)

local ShopTourService = {}

local GOLD = Color3.fromRGB(255, 200, 80)

local function learned(player: Player, id: string)
	local profile = DataService.get(player)
	if not profile or not ShopTour.ById[id] then
		return
	end
	local tour = profile.shopTour or {}
	profile.shopTour = tour
	if tour[id] then
		return
	end
	tour[id] = true
	local _, left = ShopTour.progress(tour)
	if not left and table.find(ShopTour.Tour, id) then
		if tour.paid then
			Net.notify(player, "Shop tour done!", GOLD, "big")
		else
			tour.paid = true
			profile.gems += ShopTour.REWARD -- earned Seashells (gemsBought untouched)
			Net.notify(player, "You know every shop! +" .. ShopTour.REWARD .. " Seashells", GOLD, "big")
		end
	end
	Net.dirty(player)
end

-- the Boat Dock's prompt and the Set Sail button in Rivet's window
function ShopTourService.sail(player: Player)
	if BoatService.launch(player) then
		learned(player, "Sail")
	end
end

ProximityPromptService.PromptTriggered:Connect(function(prompt, player)
	local opens = prompt:GetAttribute("Opens")
	if type(opens) ~= "string" or prompt:FindFirstAncestor("RebirthStatue") then -- (the statue opens the Shop too)
		return
	end
	if opens == "Sail" then
		ShopTourService.sail(player)
	else
		learned(player, opens)
	end
end)

-- Settings > Show tips: take the tour again (the Seashells are only paid once)
function ShopTourService.replay(player: Player)
	local profile = DataService.get(player)
	if profile then
		profile.shopTour = { paid = profile.shopTour and profile.shopTour.paid or nil }
		Net.dirty(player)
	end
end

return ShopTourService
