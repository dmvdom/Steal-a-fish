-- Robux store (store chat): game passes and developer products from Config.Store.
-- Cosmetic or convenience only (Brain: 20 Plans/Game passes.md). The perks themselves live where
-- they act: Net (VIP income, Fast Hatch, Big Backpack, gem split), PlotService (Auto-Collect,
-- hatchery spots 13-14). This service owns ownership, receipts, and the small social perks:
-- the VIP base-sign trim, the radio, emotes and fireworks.
--
-- Ownership: profile.passes[key] = true, refreshed from UserOwnsGamePassAsync on join (cached
-- for the session; a failed check keeps what the save says) and set on a purchase.
-- Developer products: ProcessReceipt, idempotent through profile.receipts[PurchaseId], and only
-- confirmed after the profile is saved (a failed save rolls the grant back and Roblox retries).
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local EffectSets = require(ReplicatedStorage.Shared.EffectSets)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)

local StoreService = {}

local S = Config.Store
local RECEIPT_KEEP = 60 * 86400 -- receipts older than this are pruned from the save

local plotsFolder = workspace:WaitForChild("Map"):WaitForChild("Plots")

local passById: { [number]: string } = {}
for key, p in S.Passes do
	if p.id ~= 0 then
		passById[p.id] = key
	end
end
local productById: { [number]: string } = {}
for key, p in S.Products do
	if p.id ~= 0 then
		productById[p.id] = key
	end
end

local function plotOf(player: Player): Model?
	for _, plot in plotsFolder:GetChildren() do
		if plot:GetAttribute("Owner") == player.UserId then
			return plot :: Model
		end
	end
	return nil
end

---------------------------------------------------------------------------
-- VIP: gold trim round the owner's base sign
---------------------------------------------------------------------------
local function setSignTrim(plot: Model, on: boolean)
	local sign = plot:FindFirstChild("Sign") :: BasePart?
	if not sign then
		return
	end
	local old = plot:FindFirstChild("VipTrim")
	if old then
		old:Destroy()
	end
	if not on then
		return
	end
	local m = Instance.new("Model")
	m.Name = "VipTrim"
	local gold = Color3.fromRGB(255, 200, 70)
	local w, h = sign.Size.X, sign.Size.Y
	local function bar(size: Vector3, offset: Vector3)
		local p = Instance.new("Part")
		p.Name = "Trim"
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.Size = size
		p.CFrame = sign.CFrame * CFrame.new(offset)
		p.Color = gold
		p.Material = Enum.Material.Neon
		p.Parent = m
	end
	bar(Vector3.new(w + 1.2, 0.6, 0.7), Vector3.new(0, h / 2 + 0.3, 0))
	bar(Vector3.new(w + 1.2, 0.6, 0.7), Vector3.new(0, -h / 2 - 0.3, 0))
	bar(Vector3.new(0.6, h, 0.7), Vector3.new(w / 2 + 0.3, 0, 0))
	bar(Vector3.new(0.6, h, 0.7), Vector3.new(-w / 2 - 0.3, 0, 0))
	-- a little VIP crest on top
	local crest = Instance.new("Part")
	crest.Name = "Crest"
	crest.Anchored = true
	crest.CanCollide = false
	crest.CanQuery = false
	crest.Size = Vector3.new(6, 2.2, 0.5)
	crest.CFrame = sign.CFrame * CFrame.new(0, h / 2 + 1.7, 0)
	crest.Color = gold
	crest.Material = Enum.Material.SmoothPlastic
	crest.Parent = m
	local g = Instance.new("SurfaceGui")
	g.Face = Enum.NormalId.Front
	g.CanvasSize = Vector2.new(300, 110)
	g.LightInfluence = 0
	g.Parent = crest
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.Font = Enum.Font.DenkOne
	t.TextScaled = true
	t.Text = "VIP"
	t.TextColor3 = Color3.fromRGB(90, 40, 60)
	t.Parent = g
	m.Parent = plot
end

local function refreshPlotPerks(player: Player)
	local profile = DataService.get(player)
	local plot = plotOf(player)
	if plot then
		setSignTrim(plot, Net.hasPass(profile, "VIP"))
	end
end

-- When a base is freed or claimed, fix its trim (the sign belongs to whoever owns it now).
for _, plot in plotsFolder:GetChildren() do
	plot:GetAttributeChangedSignal("Owner"):Connect(function()
		local owner = Players:GetPlayerByUserId(plot:GetAttribute("Owner") or 0)
		local profile = owner and DataService.get(owner)
		setSignTrim(plot :: Model, owner ~= nil and Net.hasPass(profile, "VIP"))
	end)
end

---------------------------------------------------------------------------
-- Effect sets: every client draws the set named in the player's "Effect" attribute
---------------------------------------------------------------------------
local function showEffect(player: Player, profile)
	local id = profile.effect
	local ok = type(id) == "string" and EffectSets.Defs[id] ~= nil and EffectSets.owned(profile.passes, id)
	player:SetAttribute("Effect", if ok then id else nil)
end

function StoreService.effect(player: Player, id: any)
	local profile = DataService.get(player)
	if not profile or type(id) ~= "string" then
		return
	end
	if id == "none" then
		profile.effect = nil
	elseif EffectSets.Defs[id] and EffectSets.owned(profile.passes, id) then
		profile.effect = id
	else
		return
	end
	showEffect(player, profile)
	Net.dirty(player)
end

---------------------------------------------------------------------------
-- Pass ownership
---------------------------------------------------------------------------
local function applyPass(player: Player, profile, key: string)
	player:SetAttribute("Pass_" .. key, true) -- other clients read this (VIP chat tag, cabana)
	local gift = S.Passes[key].gems
	if gift and not profile.passGifts[key] then
		profile.passGifts[key] = true
		profile.gems += gift
		profile.gemsBought = (profile.gemsBought or 0) + gift
	end
	if key == "TideSkins" then
		local ok, TankSkins = pcall(require, ReplicatedStorage.Shared.TankSkins)
		for _, id in S.TideSkins do
			if ok and TankSkins[id] then -- only once the skin's model exists
				profile.tankSkinsOwned[id] = true
			end
		end
	elseif key == "SunsetDecor" then
		local ok, Decor = pcall(require, ReplicatedStorage.Shared.Decor)
		for _, id in S.SunsetDecor do
			if ok and Decor.Items[id] and (profile.decorOwned[id] or 0) < 1 then
				profile.decorOwned[id] = 1 -- one of each, never taken back if you place it
			end
		end
	end
end

function StoreService.owns(player: Player, key: string): boolean
	return Net.hasPass(DataService.get(player), key)
end

local function grantPass(player: Player, key: string, announce: boolean)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local was = profile.passes[key] == true
	profile.passes[key] = true
	applyPass(player, profile, key)
	local set = EffectSets.fromPass(key) or (if key == EffectSets.VAULT and not profile.effect then EffectSets.Order[1] else nil)
	if set and not was then
		profile.effect = set -- you see what you bought straight away
	end
	showEffect(player, profile)
	refreshPlotPerks(player)
	Net.dirty(player)
	if announce and not was then
		local p = S.Passes[key]
		Net.notify(player, "Thanks! " .. p.name .. " is yours.", Color3.fromRGB(255, 210, 90), "banner")
		task.spawn(DataService.save, player)
	end
end

DataService.onLoaded(function(player, profile)
	profile.passes = profile.passes or {}
	for key in profile.passes do
		if S.Passes[key] then
			applyPass(player, profile, key)
		end
	end
	showEffect(player, profile)
	for key, p in S.Passes do
		if p.id ~= 0 and not profile.passes[key] then
			local ok, owns = pcall(MarketplaceService.UserOwnsGamePassAsync, MarketplaceService, player.UserId, p.id)
			if ok and owns and player.Parent then
				profile.passes[key] = true
				applyPass(player, profile, key)
			end
		end
	end
	if player.Parent then
		showEffect(player, profile) -- again: a pass bought on the website is only known now
	end
	-- prune old receipts
	local now = os.time()
	for id, t in profile.receipts do
		if type(t) ~= "number" or now - t > RECEIPT_KEEP then
			profile.receipts[id] = nil
		end
	end
	refreshPlotPerks(player)
	Net.dirty(player)
end)

-- the base may be claimed after the profile loads
Players.PlayerAdded:Connect(function(player)
	player:GetAttributeChangedSignal("PlotIndex"):Connect(function()
		refreshPlotPerks(player)
	end)
end)
for _, player in Players:GetPlayers() do
	player:GetAttributeChangedSignal("PlotIndex"):Connect(function()
		refreshPlotPerks(player)
	end)
end

MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player, passId, purchased)
	local key = passById[passId]
	if purchased and key then
		grantPass(player, key, true)
	end
end)

---------------------------------------------------------------------------
-- Fireworks (developer product): queued so two shows never overlap
---------------------------------------------------------------------------
local fireQueue: { { player: Player, name: string } } = {}
local fireBusy = false

local function runFireworks()
	if fireBusy then
		return
	end
	fireBusy = true
	task.spawn(function()
		while #fireQueue > 0 do
			local job = table.remove(fireQueue, 1)
			local plot = if job.player.Parent then plotOf(job.player) else nil
			local floor = plot and plot:FindFirstChild("Floor") :: BasePart?
			local pos = if floor then floor.Position + Vector3.new(0, 60, 0) else Vector3.new(0, 70, 70)
			Net.Fx:FireAllClients("fireworks", pos, job.name)
			Net.notifyAll(job.name .. " lit up the sky with Sunset Fireworks!", Color3.fromRGB(255, 170, 110), "global")
			task.wait(S.FIREWORKS_COOLDOWN)
		end
		fireBusy = false
	end)
end

---------------------------------------------------------------------------
-- Hatch Everything, Seashell Shower and Giant Parade (developer products)
---------------------------------------------------------------------------
-- PlotService sets this (it requires this file): draws a player's hatcheries again.
StoreService.redrawHatchery = nil :: ((Player) -> ())?

-- Eggs still hatching: { entry = seconds left }
local function slowEggs(profile): { [any]: number }
	local list = {}
	for _, entry in profile.tankContent do
		if entry.kind == "clam" then
			local left = Net.hatchEnd(profile, entry) - os.time()
			if left > 0 then
				list[entry] = left
			end
		end
	end
	return list
end

local function giveBought(profile, n: number)
	profile.gems += n
	profile.gemsBought = (profile.gemsBought or 0) + n
end

local function takeBought(profile, n: number)
	profile.gems = math.max(0, profile.gems - n)
	profile.gemsBought = math.min(math.max(0, (profile.gemsBought or 0) - n), profile.gems)
end

-- After the buyer's save: everyone else on the server gets their share.
local function shower(buyer: Player)
	for _, other in Players:GetPlayers() do
		local profile = other ~= buyer and DataService.get(other)
		if profile then
			giveBought(profile, S.SHOWER_OTHERS)
			Net.notify(other, buyer.DisplayName .. " gave you " .. S.SHOWER_OTHERS .. " Seashells!", Color3.fromRGB(200, 140, 255), "big")
			Net.dirty(other)
		end
	end
	Net.Fx:FireAllClients("shellshower")
	Net.notifyAll(buyer.DisplayName .. " made it rain Seashells!", Color3.fromRGB(255, 190, 220), "global")
end

local lastParade = -math.huge
local function parade(buyer: Player)
	-- one at a time: a second buyer's parade starts when the first has swum off
	local start = math.max(os.clock(), lastParade + S.PARADE_SECONDS)
	lastParade = start
	local name = buyer.DisplayName
	task.delay(start - os.clock(), function()
		Net.Fx:FireAllClients("parade", nil, name)
		Net.notifyAll("Look up! " .. name .. "'s Giant Parade is swimming over the beach", Color3.fromRGB(120, 220, 255), "global")
	end)
end

-- What everyone sees once the purchase is safely saved.
local function afterProduct(player: Player, key: string)
	if key == "Fireworks" then
		table.insert(fireQueue, { player = player, name = player.DisplayName })
		runFireworks()
	elseif key == "HatchAll" then
		if StoreService.redrawHatchery then
			StoreService.redrawHatchery(player)
		end
		Net.notify(player, "Your eggs are ready. Go open them!", Color3.fromRGB(255, 205, 140), "big")
	elseif key == "ShellShower" then
		Net.notify(player, "+" .. S.SHOWER_YOU .. " Seashells! Thanks!", Color3.fromRGB(200, 140, 255), "big")
		shower(player)
	elseif key == "GiantParade" then
		parade(player)
	end
end

---------------------------------------------------------------------------
-- Developer products
---------------------------------------------------------------------------
-- Applies a product to the profile and returns an undo function (used if the save fails).
local function applyProduct(player: Player, profile, key: string): (() -> ())?
	local p = S.Products[key]
	if p.gems then
		profile.gems += p.gems
		profile.gemsBought = (profile.gemsBought or 0) + p.gems
		return function()
			profile.gems = math.max(0, profile.gems - p.gems)
			profile.gemsBought = math.min(math.max(0, (profile.gemsBought or 0) - p.gems), profile.gems)
		end
	elseif key == "Fireworks" or key == "GiantParade" then
		return function() end -- nothing kept in the save; the show runs after the save
	elseif key == "HatchAll" then
		local eggs = slowEggs(profile)
		if next(eggs) == nil then
			giveBought(profile, S.HATCH_ALL_FALLBACK) -- they all finished meanwhile: never nothing for Robux
			return function()
				takeBought(profile, S.HATCH_ALL_FALLBACK)
			end
		end
		for entry, left in eggs do
			entry.skip = (entry.skip or 0) + left + 1
		end
		return function()
			for entry, left in eggs do
				entry.skip -= left + 1
			end
		end
	elseif key == "ShellShower" then
		giveBought(profile, S.SHOWER_YOU)
		return function()
			takeBought(profile, S.SHOWER_YOU)
		end
	end
	return nil
end

MarketplaceService.ProcessReceipt = function(info)
	local key = productById[info.ProductId]
	if not key then
		warn("[StoreService] unknown product", info.ProductId)
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	local player = Players:GetPlayerByUserId(info.PlayerId)
	local profile = player and DataService.get(player)
	if not player or not profile then
		return Enum.ProductPurchaseDecision.NotProcessedYet -- retried when they're back
	end
	if profile.receipts[info.PurchaseId] then
		return Enum.ProductPurchaseDecision.PurchaseGranted -- already granted and saved
	end
	local undo = applyProduct(player, profile, key)
	if not undo then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	profile.receipts[info.PurchaseId] = os.time()
	local saved = DataService.save(player)
	if not saved and profile._noSave and RunService:IsStudio() then
		saved = true -- Studio test purchase with DataStores off: nothing to save to
	end
	if not saved then
		profile.receipts[info.PurchaseId] = nil
		undo()
		Net.dirty(player)
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	local p = S.Products[key]
	if p.gems then
		Net.notify(player, "+" .. p.gems .. " Seashells! Thanks!", Color3.fromRGB(200, 140, 255), "big")
	else
		afterProduct(player, key)
	end
	Net.dirty(player)
	return Enum.ProductPurchaseDecision.PurchaseGranted
end

---------------------------------------------------------------------------
-- Emotes (free wheel + Emote Pack) and the Lagoon Radio
---------------------------------------------------------------------------
local Anims = require(ReplicatedStorage.Shared.BlenderAnims)
local lastEmote: { [Player]: number } = {}

function StoreService.emote(player: Player, name: any)
	local character = player.Character
	if not character then
		return
	end
	if name == "" or name == nil then
		character:SetAttribute("Emote", "")
		return
	end
	if type(name) ~= "string" or not Anims[name] then
		return
	end
	local free = table.find(S.FreeEmotes, name) ~= nil
	local paid = table.find(S.PassEmotes, name) ~= nil
	if not free and not (paid and StoreService.owns(player, "Emotes")) then
		return
	end
	if player:GetAttribute("Carrying") or player:GetAttribute("InMiniGame") then
		return -- no emoting with an egg in your arms or mid mini-game
	end
	local now = os.clock()
	if now - (lastEmote[player] or 0) < 1 then
		return
	end
	lastEmote[player] = now
	local clip = Anims[name]
	character:SetAttribute("Emote", name)
	character:SetAttribute("EmoteAt", workspace:GetServerTimeNow())
	local at = character:GetAttribute("EmoteAt")
	task.delay(if clip.Loop then 6 else clip.Frames / clip.Fps, function()
		if character.Parent and character:GetAttribute("EmoteAt") == at then
			character:SetAttribute("Emote", "")
		end
	end)
end

-- Radio: the owner picks a track (index into Config.Store.RadioTracks, 0 = off). Clients near the
-- base play it, and every listener can mute other people's radios.
function StoreService.radio(player: Player, index: any)
	if not StoreService.owns(player, "Radio") then
		return
	end
	local i = tonumber(index) or 0
	if i ~= i or i < 0 or i > #S.RadioTracks then
		return
	end
	player:SetAttribute("RadioTrack", math.floor(i))
end

-- The client asks to see a purchase prompt; the server only checks the key exists and is on sale
-- (purchases themselves are always granted by Roblox's callbacks above).
function StoreService.prompt(player: Player, kind: any, key: any)
	if kind == "pass" and type(key) == "string" and S.Passes[key] then
		local p = S.Passes[key]
		if p.id == 0 then
			Net.notify(player, p.name .. " is coming soon!", Color3.fromRGB(255, 220, 140))
		elseif not StoreService.owns(player, key) then
			MarketplaceService:PromptGamePassPurchase(player, p.id)
		end
	elseif kind == "product" and type(key) == "string" and S.Products[key] then
		local p = S.Products[key]
		if p.id == 0 then
			Net.notify(player, p.name .. " is coming soon!", Color3.fromRGB(255, 220, 140))
		elseif key == "HatchAll" and (not DataService.get(player) or next(slowEggs(DataService.get(player))) == nil) then
			Net.notify(player, "You have no eggs hatching right now", Color3.fromRGB(255, 220, 140))
		else
			MarketplaceService:PromptProductPurchase(player, p.id)
		end
	end
end

-- Studio-only: grant or remove a pass for testing (Debug "pass", key, on).
function StoreService.debugPass(player: Player, key: any, on: any)
	if not RunService:IsStudio() or type(key) ~= "string" or not S.Passes[key] then
		return
	end
	local profile = DataService.get(player)
	if not profile then
		return
	end
	if on == false then
		profile.passes[key] = nil
		player:SetAttribute("Pass_" .. key, nil)
		showEffect(player, profile)
		refreshPlotPerks(player)
		Net.dirty(player)
	else
		grantPass(player, key, true)
	end
end

-- Studio-only: run a product grant through the same path as a real receipt.
function StoreService.debugProduct(player: Player, key: any)
	if not RunService:IsStudio() or type(key) ~= "string" or not S.Products[key] then
		return
	end
	local profile = DataService.get(player)
	if not profile then
		return
	end
	if applyProduct(player, profile, key) then
		afterProduct(player, key)
	end
	Net.dirty(player)
end

Players.PlayerRemoving:Connect(function(player)
	lastEmote[player] = nil
end)

return StoreService
