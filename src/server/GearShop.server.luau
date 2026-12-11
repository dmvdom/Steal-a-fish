-- Old Barnacle's shop, server side (the fisherman stall in Shell Square, Map/FishermanStall).
-- Swimming Gear (shared/SwimGear): buy with cash or earned Seashells, wear one piece; the worn
-- piece's multiplier goes on the player as the "BoatMult" attribute, which BoatService (speed cap)
-- and client/Boats (top speed) multiply into the boat's cap. Every buy / switch is checked here:
-- known id, cooldown, owned or paid for, in range of the stall. The Decorations tab reuses the
-- existing boat / tank skin requests (BoatService.skin, TankSkinService), which check themselves.
-- Remote: ReplicatedStorage.Remotes.GearShop, client -> server ("buy" | "equip", id) ; id "none" = take it off.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Server = script.Parent
local DataService = require(Server.DataService)
local Net = require(Server.Net)
local SwimGear = require(ReplicatedStorage.Shared.SwimGear)
local Format = require(ReplicatedStorage.Shared.Format)

local RED, GREEN = Color3.fromRGB(255, 110, 110), Color3.fromRGB(110, 225, 140)
local REACH = 24 -- studs from the stall you may shop from (the prompt opens at 12; some slack)

local remote = Instance.new("RemoteEvent")
remote.Name = "GearShop"
remote.Parent = ReplicatedStorage:WaitForChild("Remotes")

local last: { [Player]: number } = {}

local function apply(player: Player, profile)
	if profile.gear and not (profile.gearOwned and profile.gearOwned[profile.gear]) then
		profile.gear = nil -- never wear what you don't own
	end
	player:SetAttribute("BoatMult", SwimGear.mult(profile.gear))
	player:SetAttribute("BoatGear", profile.gear)
end

local function nearStall(player: Player): boolean
	local map = workspace:FindFirstChild("Map")
	local sq = map and map:FindFirstChild("ShellSquare")
	local stall = sq and sq:FindFirstChild("FishermanStall")
	local anchor = stall and stall:FindFirstChild("TalkAnchor") :: BasePart?
	local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	return anchor ~= nil and root ~= nil and (root.Position - anchor.Position).Magnitude <= REACH
end

local function onRequest(player: Player, action: any, id: any)
	local profile = DataService.get(player)
	if not profile or type(action) ~= "string" or type(id) ~= "string" then
		return
	end
	local now = os.clock()
	if now - (last[player] or 0) < SwimGear.COOLDOWN then
		return
	end
	last[player] = now
	profile.gearOwned = profile.gearOwned or {}
	if action == "equip" and id == "none" then
		profile.gear = nil
		apply(player, profile)
		Net.dirty(player)
		return
	end
	local def = SwimGear.Defs[id]
	if not def then
		return
	end
	if not profile.gearOwned[id] then
		if action ~= "buy" then
			return
		end
		if not nearStall(player) then
			return Net.notify(player, "Talk to Old Barnacle at his stall to buy gear", RED)
		end
		local price = def.price
		if price.gems then
			if not Net.spendGems(profile, price.gems, false) then
				return Net.notify(player, string.format("You need %d earned Seashells for %s", price.gems, def.name), RED)
			end
		else
			if (profile.cash or 0) < price.cash then
				return Net.notify(player, "You need " .. Format.cash(price.cash) .. " for " .. def.name, RED)
			end
			profile.cash -= price.cash
		end
		profile.gearOwned[id] = true
		Net.notify(player, string.format("%s %s! Your boat is %gx faster", def.glyph, def.name, def.mult), GREEN, "big")
	elseif action ~= "buy" and action ~= "equip" then
		return
	end
	profile.gear = id
	apply(player, profile)
	Net.dirty(player)
end

remote.OnServerEvent:Connect(onRequest)
DataService.onLoaded(apply)
Players.PlayerRemoving:Connect(function(player)
	last[player] = nil
end)
