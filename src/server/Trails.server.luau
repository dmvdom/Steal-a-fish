-- Swim trails (shared/Trails): buy with Seashells (cosmetic, so bought Seashells count), wear one.
-- Every request is checked here: known id, cooldown, owned or paid for.
-- Remote: ReplicatedStorage.Remotes.Trails, client -> server ("buy" | "equip", id); id "none" = off.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local Trails = require(ReplicatedStorage.Shared.Trails)

local RED, GREEN = Color3.fromRGB(255, 110, 110), Color3.fromRGB(110, 225, 140)

local remote = Instance.new("RemoteEvent")
remote.Name = "Trails"
remote.Parent = ReplicatedStorage:WaitForChild("Remotes")

local last: { [Player]: number } = {}

local function attach(player: Player, profile)
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	if not root then
		return
	end
	for _, n in { "SwimTrail", "SwimTrailA0", "SwimTrailA1" } do
		local old = root:FindFirstChild(n)
		if old then
			old:Destroy()
		end
	end
	local id = profile.trail
	local def = id and Trails.Defs[id]
	if not def or not (profile.trailsOwned and profile.trailsOwned[id]) then
		return
	end
	local a0 = Instance.new("Attachment")
	a0.Name, a0.Position, a0.Parent = "SwimTrailA0", Vector3.new(0, 0.8, 0.4), root
	local a1 = Instance.new("Attachment")
	a1.Name, a1.Position, a1.Parent = "SwimTrailA1", Vector3.new(0, -0.8, 0.4), root
	local t = Instance.new("Trail")
	t.Name = "SwimTrail"
	t.Attachment0, t.Attachment1 = a0, a1
	t.Color = Trails.sequence(def)
	t.LightEmission = def.light
	t.Lifetime = 0.7
	t.MinLength = 0.1
	t.Transparency = NumberSequence.new(0.2, 1)
	t.WidthScale = NumberSequence.new(1, 0.2)
	t.FaceCamera = true
	t.Parent = root
end

local function onRequest(player: Player, action: any, id: any)
	local profile = DataService.get(player)
	if not profile or type(action) ~= "string" or type(id) ~= "string" then
		return
	end
	local now = os.clock()
	if now - (last[player] or 0) < Trails.COOLDOWN then
		return
	end
	last[player] = now
	profile.trailsOwned = profile.trailsOwned or {}
	if action == "equip" and id == "none" then
		profile.trail = nil
	else
		local def = Trails.Defs[id]
		if not def then
			return
		end
		if not profile.trailsOwned[id] then
			if action ~= "buy" then
				return
			end
			if not Net.spendGems(profile, def.gems, true) then
				return Net.notify(player, string.format("You need %d Seashells for the %s", def.gems, def.name), RED)
			end
			profile.trailsOwned[id] = true
			Net.notify(player, def.glyph .. " " .. def.name .. " unlocked!", GREEN, "big")
		elseif action ~= "buy" and action ~= "equip" then
			return
		end
		profile.trail = id
	end
	attach(player, profile)
	Net.dirty(player)
end

remote.OnServerEvent:Connect(onRequest)

local function hook(player: Player, profile)
	player.CharacterAdded:Connect(function(char)
		char:WaitForChild("HumanoidRootPart", 10)
		local p = DataService.get(player)
		if p then
			attach(player, p)
		end
	end)
	if player.Character then
		attach(player, profile)
	end
end
DataService.onLoaded(hook)
Players.PlayerRemoving:Connect(function(player)
	last[player] = nil
end)
