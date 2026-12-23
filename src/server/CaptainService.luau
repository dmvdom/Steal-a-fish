-- Creature Boats + captain outfits (shared/CaptainKit): checks what each player has unlocked, wears
-- it, and builds the pieces onto boats (BoatService calls dress / weld) and characters.
-- Boosts go on the player as attributes PartsSpeed, PartsClaw and PartsDive (fractions): BoatService
-- caps speed and claw reach with them, client/Boats drives with them.
-- Request: "Captain", "wear" | "off", itemId (init.server handlers.Captain).
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local CaptainKit = require(ReplicatedStorage.Shared.CaptainKit)
local CaptainModels = require(ReplicatedStorage.Shared.CaptainModels)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)

local CaptainService = {}
local changed = Instance.new("BindableEvent")
CaptainService.BoatChanged = changed.Event -- (player): BoatService puts the new parts on

local GOLD = Color3.fromRGB(255, 225, 90)

-- the locker's previews need the models on the client too
local kit = ServerStorage:FindFirstChild("CaptainKit")
if kit then
	local copy = kit:Clone()
	copy.Name = "CaptainKitView"
	copy.Parent = ReplicatedStorage
end

---------------------------------------------------------------------------
-- Building pieces
---------------------------------------------------------------------------
-- A piece's model scaled and set with its mount point at `at`. Without the kit,
-- plain blocks stand in while testing in Studio and nothing shows in the live game.
local function piece(name: string, at: CFrame, scale: number): Model?
	local info = CaptainModels[name]
	if not info then
		return nil
	end
	local tpl = kit and kit:FindFirstChild(name)
	local m: Model
	if tpl then
		m = tpl:Clone() :: Model
	elseif not RunService:IsStudio() then
		return nil
	else
		m = Instance.new("Model")
		local set = CaptainKit.Sets[name:match("^%u%l+") or ""]
		local p = Instance.new("Part")
		p.Name = "Skin"
		p.Size = Vector3.new(info.size[1], info.size[2], info.size[3]) * 0.7
		p.CFrame = CFrame.new(0, info.size[2] / 2, 0)
		p.Color = if set then Color3.fromRGB(set.color[1], set.color[2], set.color[3]) else Color3.fromRGB(60, 110, 180)
		p.Material = Enum.Material.SmoothPlastic
		p.Anchored = true
		p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
		p.Parent = m
		m.WorldPivot = CFrame.new()
	end
	m.Name = name
	if scale ~= 1 then
		m:ScaleTo(m:GetScale() * scale)
	end
	m:PivotTo(at * CFrame.new(-info.mount[1] * scale, -info.mount[2] * scale, -info.mount[3] * scale))
	return m
end

-- Puts a player's parts on a hull standing at `pivot` (bottom centre, bow = -Z). `def` is
-- BoatService's hull data. Everything goes in one "CreatureParts" folder model; replaces the old one.
function CaptainService.dress(model: Model, def: any, pivot: CFrame, profile)
	local old = model:FindFirstChild("CreatureParts")
	if old then
		old:Destroy()
	end
	local worn = profile.kit or {}
	local size, k = def.size, math.clamp(def.size.Z / 10, 0.8, 1.5)
	local mounts = {
		Bow = { CFrame.new(0, def.waterline + 0.3, -size.Z / 2 + 0.7 * k) },
		Fins = { CFrame.new(-size.X / 2 + 0.35, def.waterline + 0.35, 0.2), CFrame.new(size.X / 2 - 0.35, def.waterline + 0.35, 0.2) },
		Tail = { CFrame.new(0, def.waterline + 0.2, size.Z / 2 - 0.4) },
		Mast = { CFrame.new(0, def.crane.Y, size.Z / 2 - 1.8 * k) },
	}
	local folder = Instance.new("Model")
	folder.Name = "CreatureParts"
	for _, slot in CaptainKit.BoatSlots do
		local id = worn[slot]
		if not id or not CaptainKit.Items[id] then
			continue
		end
		for i, name in CaptainKit.models(id) do
			local at = pivot * mounts[slot][i]
			local m = piece(name, at, k)
			if m then
				m:SetAttribute("Slot", slot)
				m:SetAttribute("Side", if slot == "Fins" then (if i == 1 then -1 else 1) else 0)
				m:SetAttribute("Mount", at)
				m.Parent = folder
			end
		end
	end
	-- the hull's own bow eyes would stare out of the creature's cheeks
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and (p.Name == "EyeWhite" or p.Name == "Pupil") then
			p.Transparency = if worn.Bow then 1 else 0
		end
	end
	-- a full set colours the bubble trail
	local stern = model:FindFirstChild("Bubbles")
	local trail = stern and stern:FindFirstChild("Trail") :: ParticleEmitter?
	if trail then
		local full = CaptainKit.fullSet(worn)
		local b = full and CaptainKit.Sets[full].bubbles
		trail.Color = if b then ColorSequence.new(Color3.fromRGB(b[1][1], b[1][2], b[1][3]), Color3.fromRGB(b[2][1], b[2][2], b[2][3])) else ColorSequence.new(Color3.fromRGB(220, 250, 255))
		trail.Rate = if b then 40 else 18
		trail.LightEmission = if b then 0.8 else 0.3
		trail.Size = NumberSequence.new(if b then 0.5 else 0.25, if b then 1.1 else 0.6)
	end
	folder.Parent = model
end

-- Joins the parts to a sailing boat: each piece hangs on its own weld, which client/BoatParts swings.
function CaptainService.weld(model: Model, root: BasePart, group: string)
	local folder = model:FindFirstChild("CreatureParts")
	for _, m in folder and folder:GetChildren() or {} do
		local at = m:GetAttribute("Mount") :: CFrame
		local joint = Instance.new("Part")
		joint.Name = "Joint"
		joint.Size = Vector3.new(0.2, 0.2, 0.2)
		joint.Transparency = 1
		joint.CFrame = at
		joint.Parent = m
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
				p.Massless = true
				p.CollisionGroup = group
				if p ~= joint then
					local w = Instance.new("WeldConstraint")
					w.Part0, w.Part1 = joint, p
					w.Parent = p
				end
			end
		end
		local w = Instance.new("Weld")
		w.Name = "Swing"
		w.Part0, w.Part1 = root, joint
		w.C0 = root.CFrame:ToObjectSpace(at)
		w.Parent = joint
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.Anchored = false
			end
		end
	end
	if folder then
		CollectionService:AddTag(folder, "CreatureParts")
	end
end

---------------------------------------------------------------------------
-- Outfits
---------------------------------------------------------------------------
local HAIR = { [Enum.AccessoryType.Hat] = true, [Enum.AccessoryType.Hair] = true }

-- a hood swallows the whole head: hide the player's own hats and hair while it's on
local function hideHair(character: Model, hair: boolean, hats: boolean)
	for _, a in character:GetChildren() do
		if a:IsA("Accessory") and HAIR[a.AccessoryType] then
			local handle = a:FindFirstChild("Handle") :: BasePart?
			if handle then
				local hide = if a.AccessoryType == Enum.AccessoryType.Hair then hair else hats
				local was = handle:GetAttribute("KitT") -- how see-through it was before we hid it
				if hide then
					if was == nil then
						handle:SetAttribute("KitT", handle.Transparency)
					end
					handle.Transparency = 1
				elseif was ~= nil then
					handle.Transparency = was
					handle:SetAttribute("KitT", nil)
				end
			end
		end
	end
end

local function dressCharacter(player: Player)
	local character = player.Character
	local profile = DataService.get(player)
	if not character or not profile then
		return
	end
	local old = character:FindFirstChild("CaptainOutfit")
	if old then
		old:Destroy()
	end
	local worn = profile.kit or {}
	local head = character:FindFirstChild("Head") :: BasePart?
	local torso = (character:FindFirstChild("UpperTorso") or character:FindFirstChild("Torso")) :: BasePart?
	local folder = Instance.new("Model")
	folder.Name = "CaptainOutfit"
	local function wear(id: string, to: BasePart, at: CFrame, scale: number)
		local m = piece(id, at, scale)
		if not m then
			return
		end
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
				p.Massless = true
				p.CastShadow = false
				local w = Instance.new("WeldConstraint")
				w.Part0, w.Part1 = to, p
				w.Parent = p
				p.Anchored = false
			end
		end
		m.Parent = folder
	end
	-- the top thief's crown wins the spot on your head
	local hat = if character:FindFirstChild("ThiefHat") then nil else worn.Hat
	if hat and head then
		wear(hat, head, head.CFrame * CFrame.new(0, head.Size.Y / 2, 0), math.clamp(head.Size.X / 1.2, 0.8, 1.6))
	end
	if worn.Back and torso then
		wear(worn.Back, torso, torso.CFrame * CFrame.new(0, 0, torso.Size.Z / 2), math.clamp(torso.Size.X / 2, 0.75, 1.5))
	end
	hideHair(character, hat ~= nil and not CaptainKit.Items[hat].keepHair, hat ~= nil)
	folder.Parent = character
end

---------------------------------------------------------------------------
-- Wearing
---------------------------------------------------------------------------
local function apply(player: Player, profile)
	local b = CaptainKit.boosts(profile.kit)
	player:SetAttribute("PartsSpeed", b.speed)
	player:SetAttribute("PartsClaw", b.claw)
	player:SetAttribute("PartsDive", b.dive)
end

local function isBoatSlot(slot: string): boolean
	return table.find(CaptainKit.BoatSlots, slot) ~= nil
end

local last: { [Player]: number } = {}
function CaptainService.request(player: Player, action: any, id: any)
	local profile = DataService.get(player)
	local item = type(id) == "string" and CaptainKit.Items[id]
	if not profile or not item then
		return
	end
	local now = os.clock()
	if now - (last[player] or 0) < CaptainKit.COOLDOWN then
		return
	end
	last[player] = now
	profile.kit = profile.kit or {}
	if action == "off" then
		if profile.kit[item.slot] ~= id then
			return
		end
		profile.kit[item.slot] = nil
	elseif action == "wear" then
		if not CaptainKit.unlocked(id, CaptainKit.stats(profile)) and not (profile.kitGot and profile.kitGot[id]) then
			return Net.notify(player, CaptainKit.needText(id) .. " to unlock " .. item.name, GOLD)
		end
		local before = CaptainKit.fullSet(profile.kit)
		profile.kit[item.slot] = id
		local full = CaptainKit.fullSet(profile.kit)
		if full and full ~= before then
			local set = CaptainKit.Sets[full]
			Net.notify(player, string.upper(set.name) .. " SET COMPLETE!  " .. CaptainKit.boostText(CaptainKit.boosts(profile.kit)), Color3.fromRGB(set.color[1], set.color[2], set.color[3]), "banner")
		end
	else
		return
	end
	if isBoatSlot(item.slot) then
		apply(player, profile)
		changed:Fire(player)
	else
		dressCharacter(player)
		if action == "wear" and item.slot == "Hat" and player.Character and player.Character:FindFirstChild("ThiefHat") then
			Net.notify(player, "Your Top Thief crown is covering your hat for now", GOLD)
		end
	end
	Net.dirty(player)
end

-- New unlocks: tell the player, and bolt a boat part on by itself if that spot is still empty.
local function checkUnlocks(player: Player, profile)
	profile.kitGot = profile.kitGot or {} -- [itemId] = true: unlocked for good
	profile.kit = profile.kit or {}
	local stats = CaptainKit.stats(profile)
	local new, boat = {}, false
	for _, list in { CaptainKit.BoatOrder, CaptainKit.OutfitOrder } do
		for _, id in list do
			if not profile.kitGot[id] and CaptainKit.unlocked(id, stats) then
				profile.kitGot[id] = true
				table.insert(new, id)
				local slot = CaptainKit.Items[id].slot
				if isBoatSlot(slot) and not profile.kit[slot] then
					profile.kit[slot] = id
					boat = true
				end
			end
		end
	end
	if #new == 0 then
		return
	end
	if boat then
		apply(player, profile)
		changed:Fire(player)
	end
	local text = if #new == 1 then CaptainKit.Items[new[1]].name .. " unlocked!" else #new .. " new captain pieces unlocked!"
	Net.notify(player, text .. "  See your Locker", GOLD, "big")
	Net.dirty(player)
end

function CaptainService.debugUnlockAll(player: Player) -- Studio tests only (init.server handlers.Debug)
	local profile = DataService.get(player)
	if profile then
		profile.kitGot = profile.kitGot or {}
		for id in CaptainKit.Items do
			profile.kitGot[id] = true
		end
	end
end

DataService.onLoaded(function(player, profile)
	-- never wear something that doesn't exist (any more)
	for slot, id in profile.kit or {} do
		local item = CaptainKit.Items[id]
		if not item or item.slot ~= slot then
			profile.kit[slot] = nil
		end
	end
	apply(player, profile)
	local function onCharacter(character: Model)
		-- after the avatar's own hats have arrived
		if not player:HasAppearanceLoaded() then
			player.CharacterAppearanceLoaded:Wait()
		end
		if player.Character ~= character then
			return
		end
		dressCharacter(player)
		local function crown(c: Instance)
			if c.Name == "ThiefHat" then
				task.defer(dressCharacter, player)
			end
		end
		character.ChildAdded:Connect(crown)
		character.ChildRemoved:Connect(crown)
	end
	player.CharacterAdded:Connect(onCharacter)
	if player.Character then
		task.spawn(onCharacter, player.Character)
	end
end)

Players.PlayerRemoving:Connect(function(player)
	last[player] = nil
end)

task.spawn(function()
	while true do
		task.wait(3)
		for _, player in Players:GetPlayers() do
			local profile = DataService.get(player)
			if profile and player:GetAttribute("PlotIndex") then
				local ok, err = pcall(checkUnlocks, player, profile)
				if not ok then
					warn("[CaptainService]", err)
				end
			end
		end
	end
end)

return CaptainService
