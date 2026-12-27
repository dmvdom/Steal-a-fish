-- World portals: portals on the home beach lead to the Cosmic Depths, Dream Rift (locked behind
-- rebirths) and The Lost Dimension (a rebirth, plus an egg brought home from every zone of The Ocean:
-- Config.worldUnlocked); a portal on each world's beach leads back home.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)
local DimensionService = require(script.Parent.DimensionService)
local ClamService = require(script.Parent.ClamService)

local WorldService = {}

local cooldown: { [Player]: number } = {}

function WorldService.spawnFor(world: number): CFrame
	local w = Config.Worlds[world]
	-- on Dragonbone Beach you arrive at the back, looking out to sea through the dragon's ribs
	local back = if w.beach then 146 else 30
	return CFrame.lookAt(Vector3.new(0, 4, w.safeZ + back), Vector3.new(0, 4, w.safeZ - 100))
end

function WorldService.travel(player: Player, world: number)
	local profile = DataService.get(player)
	local character = player.Character
	if not profile or not character then
		return
	end
	local carry = ClamService.getCarry(player)
	if carry and (carry :: any).chased then
		Net.notify(player, "You can't use a portal while being chased!", Color3.fromRGB(255, 90, 90))
		return
	end
	if world == 1 then
		PlotService.teleportHome(player)
		return
	end
	local w = Config.Worlds[world]
	if not w then
		return
	end
	local open, why = Config.worldUnlocked(profile, world)
	if not open then
		Net.notify(player, why :: string, Color3.fromRGB(255, 90, 90))
		return
	end
	character:PivotTo(WorldService.spawnFor(world))
	if w.needs and DimensionService.firstVisit(profile) then
		DimensionService.arriving(player) -- the big arrival scene shows the name
		return
	end
	Net.notify(player, w.name, w.color, "banner")
end

local function hookPortal(part: Instance)
	if not part:IsA("BasePart") then
		return
	end
	part.Touched:Connect(function(hit)
		local player = Players:GetPlayerFromCharacter(hit.Parent)
		if not player then
			return
		end
		local now = os.clock()
		if now - (cooldown[player] or 0) < 2 then
			return
		end
		cooldown[player] = now
		WorldService.travel(player, part:GetAttribute("World") or 1)
	end)
end

task.spawn(function()
	local portals = workspace:WaitForChild("Map"):WaitForChild("Portals")
	for _, p in portals:GetDescendants() do
		if p.Name == "PortalCore" then
			hookPortal(p)
		end
	end
end)

-- Anyone who ends up in a world they haven't unlocked goes home.
task.spawn(function()
	while true do
		task.wait(2)
		for _, player in Players:GetPlayers() do
			local profile = DataService.get(player)
			local character = player.Character
			local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if profile and hrp and hrp.Position.Y > -200 and hrp.Position.Y < 300 then
				local w = Config.worldAtZ(hrp.Position.Z)
				if not Config.worldUnlocked(profile, w) then
					PlotService.teleportHome(player)
				end
			end
		end
	end
end)

Players.PlayerRemoving:Connect(function(player)
	cooldown[player] = nil
end)

return WorldService
