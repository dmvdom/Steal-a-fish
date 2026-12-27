-- Player aquariums: plot assignment, tanks (place/open clams, fish display), income,
-- the collect pad, selling/equipping fish and follower fish.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local FishBuilder = require(Shared.FishBuilder)
local FishSize = require(Shared.FishSize)
local FishLook = require(Shared.FishLook)
local ClamBuilder = require(Shared.ClamBuilder)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local ClamService = require(script.Parent.ClamService)
local BigTank = require(script.Parent.Map.BigTank)
local StoreService = require(script.Parent.StoreService) -- Robux store perks (store chat)

local PlotService = {}

local map = workspace:WaitForChild("Map")
local plotsFolder = map:WaitForChild("Plots")
local rng = Random.new()

local plotOf: { [Player]: Model } = {}
local tankModels: { [Model]: { [number]: { sig: string, model: Model? } } } = {}

---------------------------------------------------------------------------
-- Helpers
---------------------------------------------------------------------------
-- Is hatchery spot n usable? 1..profile.tanks are bought with cash; spots past MAX_TANKS come
-- with the +2 Hatcheries pass.
local function spotOpen(profile, n: number): boolean
	if n > Config.MAX_TANKS then
		return Net.hasPass(profile, "ExtraHatcheries")
	end
	return n <= profile.tanks
end

local function ownerOf(plot: Model): Player?
	local id = plot:GetAttribute("Owner")
	if not id or id == 0 then
		return nil
	end
	return Players:GetPlayerByUserId(id)
end

local function tankOf(plot: Model, n: number): Model?
	return plot.Tanks:FindFirstChild("Tank" .. n) :: Model?
end

local function advanceTutorial(player: Player, profile, fromStep: number)
	if profile.tutorial == fromStep then
		profile.tutorial += 1
		Net.dirty(player)
	end
end
PlotService.advanceTutorial = advanceTutorial

local function label(parent: Instance, name: string, pos: UDim2, size: UDim2, textSize: number): TextLabel
	local t = Instance.new("TextLabel")
	t.Name = name
	t.BackgroundTransparency = 1
	t.Position = pos
	t.Size = size
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextColor3 = Color3.new(1, 1, 1)
	t.TextStrokeTransparency = 0.2
	t.Text = ""
	local c = Instance.new("UITextSizeConstraint")
	c.MaxTextSize = textSize
	c.Parent = t
	t.Parent = parent
	return t
end

-- Lazily adds the prompt + billboard to a tank's Anchor part.
local function tankUi(tank: Model): (ProximityPrompt, BillboardGui)
	local anchor = tank:FindFirstChild("Anchor") :: BasePart
	local prompt = anchor:FindFirstChild("TankPrompt") :: ProximityPrompt?
	if not prompt then
		local p = Instance.new("ProximityPrompt")
		p.Name = "TankPrompt"
		p.RequiresLineOfSight = false
		p.MaxActivationDistance = 11
		p.HoldDuration = 0.4
		p.KeyboardKeyCode = Enum.KeyCode.E
		p.Parent = anchor
		p:SetAttribute("TankIndex", tank:GetAttribute("Index"))
		prompt = p
	end
	local gui = anchor:FindFirstChild("TankGui") :: BillboardGui?
	if not gui then
		local g = Instance.new("BillboardGui")
		g.Name = "TankGui"
		g.Size = UDim2.fromScale(11, 4)
		g.StudsOffsetWorldSpace = Vector3.new(0, 5.8, 0)
		g.MaxDistance = 80
		g.AlwaysOnTop = false
		g.LightInfluence = 0
		label(g, "Title", UDim2.fromScale(0, 0), UDim2.fromScale(1, 0.4), 30)
		label(g, "Sub", UDim2.fromScale(0, 0.4), UDim2.fromScale(1, 0.32), 24)
		label(g, "Extra", UDim2.fromScale(0, 0.72), UDim2.fromScale(1, 0.28), 20)
		g.Parent = anchor
		gui = g
	end
	return prompt :: ProximityPrompt, gui :: BillboardGui
end

local function fitModel(model: Model, maxSize: number)
	local _, size = model:GetBoundingBox()
	local biggest = math.max(size.X, size.Y, size.Z)
	if biggest > 0 then
		model:ScaleTo(model:GetScale() * (maxSize / biggest))
	end
end

---------------------------------------------------------------------------
-- Tank rendering
---------------------------------------------------------------------------
-- Bigger eggs and gigantic fish get a bigger tank. Returns (width factor, height factor);
-- width is capped so neighbouring tanks (12 studs apart) never overlap.
local RARITY_SIZE = { Common = 1, Uncommon = 1, Rare = 1.05, Epic = 1.12, Legendary = 1.22, Mythic = 1.32, Secret = 1.42 }
local function tankScaleFor(entry): (number, number)
	if not entry then
		return 1, 1
	end
	local f = 1
	if entry.kind == "clam" then
		f = RARITY_SIZE[entry.rarity] or 1
	else
		local spec = Config.FishByName[entry.name]
		if spec then
			f = (RARITY_SIZE[spec.rarity] or 1) * math.clamp(spec.scale or 1, 1, 1.8) ^ 0.35
		end
	end
	return math.min(f, 1.38), f
end

-- Resizes every part of a tank around the bottom-centre of its base. Original sizes are stored
-- on the parts, so this can be called any number of times.
local function resizeTank(tank: Model, h: number, v: number)
	if (tank:GetAttribute("ScaleH") or 1) == h and (tank:GetAttribute("ScaleV") or 1) == v then
		return
	end
	local base = tank:FindFirstChild("Base") :: BasePart?
	if not base then
		return
	end
	for _, p in tank:GetChildren() do
		if p:IsA("BasePart") and p:GetAttribute("OrigSize") == nil then
			p:SetAttribute("OrigSize", p.Size)
			p:SetAttribute("OrigCF", p.CFrame)
		end
	end
	local baseCF = base:GetAttribute("OrigCF") :: CFrame
	local origin = baseCF * CFrame.new(0, -(base:GetAttribute("OrigSize") :: Vector3).Y / 2, 0)
	for _, p in tank:GetChildren() do
		if p:IsA("BasePart") then
			local size = p:GetAttribute("OrigSize") :: Vector3
			local rel = origin:ToObjectSpace(p:GetAttribute("OrigCF") :: CFrame)
			local pos = rel.Position
			p.Size = Vector3.new(size.X * h, size.Y * v, size.Z * h)
			p.CFrame = origin * CFrame.new(pos.X * h, pos.Y * v, pos.Z * h) * rel.Rotation
		end
	end
	tank:SetAttribute("ScaleH", h)
	tank:SetAttribute("ScaleV", v)
	local gui = (tank:FindFirstChild("Anchor") :: BasePart):FindFirstChild("TankGui") :: BillboardGui?
	if gui then
		gui.StudsOffsetWorldSpace = Vector3.new(0, 5.8 * v, 0)
	end
end

local function setContentModel(plot: Model, n: number, sig: string, build: (() -> Model)?)
	tankModels[plot] = tankModels[plot] or {}
	local slot = tankModels[plot][n]
	if slot and slot.sig == sig then
		return
	end
	if slot and slot.model then
		slot.model:Destroy()
	end
	local model = nil
	if build then
		local tank = tankOf(plot, n) :: Model
		local anchor = tank:FindFirstChild("Anchor") :: BasePart
		model = build()
		local cf = anchor.CFrame * CFrame.new(0, model:GetAttribute("OffsetY") or 0, 0)
		local floor = plot:FindFirstChild("Floor") :: BasePart
		local leftSide = anchor.Position.X < floor.Position.X
		if model:GetAttribute("FaceOn") then
			-- turn the front of the model toward the middle of the aquarium
			cf *= CFrame.Angles(0, math.rad(if leftSide then -90 else 90), 0)
		elseif model:GetAttribute("TopView") then
			-- roll flat creatures (manta) so their back faces the middle of the aquarium
			cf *= CFrame.Angles(0, 0, math.rad(if leftSide then -70 else 70))
		end
		model:PivotTo(cf)
		model.Parent = tank
	end
	tankModels[plot][n] = { sig = sig, model = model }
end

-- Hatcheries you can't buy yet wait under the sand, so the rows grow as you unlock them: a free
-- base shows the starting ones, a claimed one shows yours plus the next one for sale.
local BURIED = Vector3.new(0, -60, 0)
local function setBuried(tank: Model, buried: boolean)
	if (tank:GetAttribute("Buried") == true) == buried then
		return
	end
	tank:SetAttribute("Buried", buried)
	tank:PivotTo(tank:GetPivot() + (if buried then BURIED else -BURIED))
end

local function hatcheryShown(profile, n: number): boolean
	if not profile then
		return n <= Config.START_TANKS
	end
	return n > Config.MAX_TANKS or n <= profile.tanks + 1
end

local renderOpen: (Model, Model, number, any) -> ()
local function renderTank(plot: Model, n: number, profile)
	local tank = tankOf(plot, n)
	if not tank then
		return
	end
	setBuried(tank, false) -- resizing works from the tank's real spot
	renderOpen(tank, plot, n, profile)
	setBuried(tank, not hatcheryShown(profile, n))
end

renderOpen = function(tank: Model, plot: Model, n: number, profile)
	local prompt, gui = tankUi(tank)
	local title = gui:FindFirstChild("Title") :: TextLabel
	local sub = gui:FindFirstChild("Sub") :: TextLabel
	local extra = gui:FindFirstChild("Extra") :: TextLabel
	local glass = tank:FindFirstChild("Glass") :: BasePart?
	local key = tostring(n)
	local entry = profile and profile.tankContent[key]
	local locked = not profile or not spotOpen(profile, n)
	local scaleH, scaleV = tankScaleFor(if locked then nil else entry)
	resizeTank(tank, scaleH, scaleV)
	if glass then
		glass.Transparency = if locked then 0.6 else 0.78
		glass.Color = if locked then Color3.fromRGB(90, 90, 110) else Color3.fromRGB(140, 220, 255)
		if entry and entry.kind == "fish" then
			local fishSpec = Config.FishByName[entry.name]
			if fishSpec and Config.gradeTier(fishSpec.rarity, entry.mutation) >= 2 then
				glass.Color = Config.gradeColor(fishSpec.rarity, entry.mutation):Lerp(Color3.new(1, 1, 1), 0.35)
				glass.Transparency = 0.7
			end
		end
	end
	title.TextColor3 = Color3.new(1, 1, 1)
	extra.Text = ""
	prompt.HoldDuration = 0.4
	if not profile then
		setContentModel(plot, n, "")
		title.Text = ""
		sub.Text = ""
		prompt.ActionText = "Locked"
		prompt.ObjectText = ""
	elseif locked and n > Config.MAX_TANKS then
		setContentModel(plot, n, "")
		title.Text = "Bonus Hatchery"
		title.TextColor3 = Color3.fromRGB(255, 210, 90)
		sub.Text = "+2 Hatcheries pass"
		prompt.ActionText = "See pass"
		prompt.ObjectText = "Hatchery " .. n
	elseif locked then
		setContentModel(plot, n, "")
		title.Text = "Locked"
		if n == profile.tanks + 1 then
			sub.Text = "Unlock for " .. Format.cash(Config.tankCost(n))
			prompt.ActionText = "Unlock " .. Format.cash(Config.tankCost(n))
		else
			sub.Text = ""
			prompt.ActionText = "Locked"
		end
		prompt.ObjectText = "Hatchery " .. n
	elseif not entry then
		setContentModel(plot, n, "")
		title.Text = "Empty Hatchery"
		sub.Text = "Place an egg here"
		prompt.ActionText = "Place Egg"
		prompt.ObjectText = "Hatchery " .. n
	elseif entry.kind == "clam" then
		setContentModel(plot, n, "clam:" .. entry.rarity .. entry.variant .. (entry.world or 1), function()
			local m = ClamBuilder.build(entry.rarity, entry.variant, 1.1 * scaleH, false, entry.world)
			-- tall eggs shrink a little, so they have room to hop under the lid (client/EggLife)
			local _, box = m:GetBoundingBox()
			local high = box.Y - 0.5 -- (the Root sticks out half a stud below the egg)
			if high > 5.9 * scaleV then
				m:ScaleTo(m:GetScale() * 5.9 * scaleV / high)
			end
			m:SetAttribute("OffsetY", -2.7 * scaleV)
			return m
		end)
		title.Text = ClamBuilder.displayName(entry.rarity, entry.variant, entry.world)
		title.TextColor3 = Config.Rarities[entry.rarity].color
		local left = Net.hatchEnd(profile, entry) - os.time()
		if left > 0 then
			sub.Text = "Opening in " .. Format.time(left)
			prompt.ActionText = "Speed up"
			if Net.hatchSlow(profile, entry) then
				extra.Text = "Slow: needs Hatchery Tier " .. Config.zoneTier(entry.biome)
			end
		else
			sub.Text = "READY! Hold to open"
			prompt.ActionText = "Open"
		end
		prompt.HoldDuration = 0.6
		prompt.ObjectText = title.Text
	else
		local spec = Config.FishByName[entry.name]
		setContentModel(plot, n, "fish:" .. entry.name .. entry.mutation, function()
			local m = FishBuilder.build(entry.name, entry.mutation)
			fitModel(m, 5.2 * scaleH)
			CollectionService:AddTag(m, "TankFish")
			return m
		end)
		local prefix = if entry.mutation ~= "Normal" then entry.mutation .. " " else ""
		title.Text = prefix .. entry.name
		title.TextColor3 = if spec then Config.Rarities[spec.rarity].color else title.TextColor3
		sub.Text = Format.cash(Net.fishIncome(entry)) .. "/s"
		extra.Text = if spec then spec.rarity else ""
		local equipped = table.find(profile.equipped, key) ~= nil
		if equipped then
			extra.Text ..= "  -  Following you"
		end
		prompt.ActionText = if equipped then "Unequip" else "Equip"
		prompt.ObjectText = title.Text
	end
end

function PlotService.renderAll(player: Player)
	local plot = plotOf[player]
	local profile = DataService.get(player)
	if not plot then
		return
	end
	for n = 1, Config.HATCHERY_SPOTS do
		renderTank(plot, n, profile)
	end
	PlotService.refreshBigTank(plot, profile)
end

-- Publishes the Big Tank's fish to clients (they draw and animate them locally) and
-- updates the header count.
function PlotService.refreshBigTank(plot: Model, profile)
	local tank = plot:FindFirstChild("BigTank")
	if not tank then
		return
	end
	local list = {}
	if profile then
		for id, f in profile.fish do
			if f.where == "tank" then
				table.insert(list, { id = id, n = f.name, m = f.mutation, s = f.size, k = f.look })
			end
		end
		table.sort(list, function(a, b)
			return Net.fishIncome(profile.fish[a.id]) > Net.fishIncome(profile.fish[b.id])
		end)
	end
	plot:SetAttribute("TankFish", HttpService:JSONEncode(list))
	local count = tank:FindFirstChild("Count", true) :: TextLabel?
	if count then
		count.Text = if profile then string.format("BIG TANK  %d/%d", #list, Net.capOf(profile, "tank")) else "BIG TANK"
	end
end

---------------------------------------------------------------------------
-- Followers (equipped fish swim next to the player)
---------------------------------------------------------------------------
local FOLLOW_OFFSETS = {
	CFrame.new(4, 1.5, 2.5),
	CFrame.new(-4, 1.5, 2.5),
	CFrame.new(0, 3.5, 5),
}

function PlotService.refreshFollowers(player: Player)
	local character = player.Character
	local profile = DataService.get(player)
	if not character or not profile then
		return
	end
	local hrp = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not hrp then
		return
	end
	local old = character:FindFirstChild("Followers")
	if old then
		old:Destroy()
	end
	local folder = Instance.new("Folder")
	folder.Name = "Followers"
	for i, id in profile.equipped do
		local entry = profile.fish[id]
		if entry and FOLLOW_OFFSETS[i] then
			local m = FishBuilder.build(entry.name, entry.mutation, nil, { look = entry.look, size = entry.size, most = 10 })
			fitModel(m, FishSize.followStuds(entry.name, entry.size))
			CollectionService:AddTag(m, "FollowerFish")
			local root = m.PrimaryPart :: BasePart
			root.Anchored = false
			m:PivotTo(hrp.CFrame * FOLLOW_OFFSETS[i])
			local weld = Instance.new("WeldConstraint")
			weld.Part0 = hrp
			weld.Part1 = root
			weld.Parent = root
			m.Parent = folder
		end
	end
	folder.Parent = character
end

---------------------------------------------------------------------------
-- Rolling
---------------------------------------------------------------------------
local function pickWeighted(weights: { [string]: number }): string
	local total = 0
	for _, w in weights do
		total += w
	end
	local r = rng:NextNumber() * total
	for k, w in weights do
		r -= w
		if r <= 0 then
			return k
		end
	end
	return next(weights) :: string
end

local function rollFish(clamRarity: string, world: number): string
	local group = pickWeighted(Config.ClamDrops[clamRarity])
	local weights = {}
	for _, f in Config.Fish do
		if f.rarity == group and f.world == world then
			weights[f.name] = f.weight
		end
	end
	return pickWeighted(weights)
end

local function rollMutation(luck: number): string
	for i = #Config.Mutations, 2, -1 do
		local m = Config.Mutations[i]
		if rng:NextNumber() < math.min(luck / m.odds, 0.85) then
			return m.name
		end
	end
	return "Normal"
end

local function variantLuck(variant: string): number
	for _, v in Config.ClamVariants do
		if v.name == variant then
			return v.luck
		end
	end
	return 1
end

-- What the client's reveal shows for one hatched fish. `clam` = the egg's rarity. Call it before the
-- fish counts as discovered. The Debug "roll" uses it too, so test shows match real ones.
function PlotService.rollInfo(profile, fishName: string, mutation: string, size: number, clam: string, clamWorld: number, luck: number, look: number?)
	local spec = Config.FishByName[fishName]
	local sizeTier = FishSize.tier(size)
	return {
		fish = fishName,
		rarity = spec.rarity,
		chance = Config.fishChance(clam, fishName),
		mutation = mutation,
		mutationOdds = Config.mutation(mutation).odds,
		luck = luck,
		clam = clam,
		clamWorld = clamWorld,
		isNew = not profile.discovered[fishName],
		income = Net.fishIncome({ name = fishName, mutation = mutation, size = size }),
		size = size,
		look = look,
		kg = FishSize.kg(fishName, size),
		sizeMult = sizeTier.mult,
		sizeOdds = if sizeTier.index > 0 then sizeTier.odds else nil, -- 1 in N
		isRecord = Net.isRecord(profile, fishName, size),
	}
end

-- Studio testing: the next real hatch of this player gets this size.
local nextSize: { [Player]: number } = {}
function PlotService.debugNextSize(player: Player, size: number?)
	nextSize[player] = size
end

---------------------------------------------------------------------------
-- Tank interactions
---------------------------------------------------------------------------
local function onTankPrompt(player: Player, plot: Model, n: number)
	if plotOf[player] ~= plot then
		Net.notify(player, "That's not your aquarium!", Color3.fromRGB(255, 90, 90))
		return
	end
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local key = tostring(n)
	local entry = profile.tankContent[key]
	if n > Config.MAX_TANKS and not spotOpen(profile, n) then
		StoreService.prompt(player, "pass", "ExtraHatcheries")
		return
	elseif not spotOpen(profile, n) then
		if n ~= profile.tanks + 1 then
			Net.notify(player, "Unlock the tanks in order!", Color3.fromRGB(255, 200, 80))
			return
		end
		local cost = Config.tankCost(n)
		if profile.cash < cost then
			Net.notify(player, "You need " .. Format.cash(cost) .. " to unlock this hatchery", Color3.fromRGB(255, 90, 90))
			return
		end
		profile.cash -= cost
		profile.tanks += 1
		Net.notify(player, "Hatchery unlocked!", Color3.fromRGB(120, 255, 140))
	elseif not entry then
		local carry = ClamService.getCarry(player)
		if not carry and profile.giftEggs and #profile.giftEggs > 0 then
			-- a gift egg won in a mini-game is waiting for a free hatchery
			local egg = table.remove(profile.giftEggs, 1)
			profile.tankContent[key] = { kind = "clam", rarity = egg.rarity, variant = egg.variant, world = egg.world or 1, placedAt = os.time() }
			player:SetAttribute("GiftEggs", #profile.giftEggs)
			Net.notify(player, "Gift egg placed!", Color3.fromRGB(255, 220, 90))
			PlotService.renderAll(player)
			Net.dirty(player)
			return
		end
		if not carry then
			Net.notify(player, "Steal an egg from the ocean first!", Color3.fromRGB(255, 200, 80))
			return
		end
		if carry.chased then
			Net.notify(player, "Escape the shark first!", Color3.fromRGB(255, 90, 90))
			return
		end
		ClamService.clearCarry(player)
		profile.tankContent[key] = {
			kind = "clam",
			rarity = carry.rarity,
			variant = carry.variant,
			world = carry.world or 1,
			biome = carry.biome, -- the zone it came from sets how long it takes (Net.hatchSecs)
			placedAt = os.time(),
			tut = if profile.tutorial == 3 then true else nil, -- the tutorial's first egg stays quick
		}
		advanceTutorial(player, profile, 3)
		if Net.hatchSlow(profile, profile.tankContent[key]) then
			local need = Config.zoneTier(carry.biome)
			Net.notify(player, string.format("Deep-zone egg: %s to hatch. Hatchery Tier %d hatches it fast!", Format.duration(Net.hatchSecs(profile, profile.tankContent[key])), need), Color3.fromRGB(255, 200, 120))
		end
	elseif entry.kind == "clam" then
		local left = Net.hatchEnd(profile, entry) - os.time()
		if left > 0 then
			return -- the client opens the hatch panel (Speed up / Hatch now) for this prompt
		end
		if not Net.hasRoom(profile, "tank") and not Net.hasRoom(profile, "inv") then
			Net.notify(player, "Your Big Tank and inventory are full! Sell fish or upgrade first.", Color3.fromRGB(255, 120, 90), "big")
			return
		end
		local luck = variantLuck(entry.variant)
		if Net.potionActive(profile, "Luck") then
			luck *= 2
		end
		local fishName = rollFish(entry.rarity, entry.world or 1)
		local mutation = rollMutation(luck)
		local size = nextSize[player] or FishSize.roll(rng)
		nextSize[player] = nil
		local sizeTier = FishSize.tier(size)
		local spec = Config.FishByName[fishName]
		local look = FishLook.new(rng)
		local _, where = Net.addFish(profile, fishName, mutation, size, look)
		profile.tankContent[key] = nil -- the hatchery is free again
		local info = PlotService.rollInfo(profile, fishName, mutation, size, entry.rarity, entry.world or 1, luck, look)
		info.where = where
		info.clamVariant = entry.variant -- Golden and Diamond eggs keep their colours while they hatch
		Net.noteBiggest(profile, fishName, size)
		profile.discovered[fishName] = true
		Net.Roll:FireClient(player, info)
		task.delay(4, function()
			if where == "tank" then
				local title = FishLook.title(look, size)
				Net.notify(player, (if title then title .. " " else "") .. fishName .. " swam into your Big Tank!", Color3.fromRGB(120, 220, 255))
			else
				Net.notify(player, "Big Tank full - " .. fishName .. " went to your inventory", Color3.fromRGB(255, 200, 80))
			end
		end)
		-- Titanic and World-Eater fish are news whatever their rarity
		local tier = Config.gradeTier(spec.rarity, mutation)
		local sizeNews = if sizeTier.index >= 5 then 4 elseif sizeTier.index >= 4 then 3 else 0
		local color = if sizeNews > tier then sizeTier.top else Config.gradeColor(spec.rarity, mutation)
		tier = math.max(tier, sizeNews)
		if tier >= 2 then
			-- light pillar + pixel burst over the tank that everyone can see
			local anchor = (tankOf(plot, n) :: Model):FindFirstChild("Anchor") :: BasePart
			task.delay(if tier >= 3 then 3.5 else 2.2, function()
				Net.Fx:FireAllClients("hatch", anchor.Position, color, tier)
			end)
			local prefix = if mutation ~= "Normal" then mutation .. " " else ""
			local style = if tier >= 4 then "banner" else "global"
			local rare = Config.rarityIndex(spec.rarity) >= Config.rarityIndex("Legendary")
			local big = if sizeTier.index >= 3 then sizeTier.shout .. " " else ""
			local what = big .. (if rare then string.upper(spec.rarity) .. " " else "") .. prefix .. fishName
			local article = if what:match("^[AEIOUaeiou]") then "an " else "a "
			-- lands as the hatcher's reveal finishes, so it doesn't spoil their own roll
			task.delay(if tier >= 3 then 5 else 3.5, function()
				Net.notifyAll(player.DisplayName .. " hatched " .. article .. what .. "!", color, style)
			end)
		end
		advanceTutorial(player, profile, 4)
	else
		return
	end
	PlotService.renderAll(player)
	Net.dirty(player)
end

---------------------------------------------------------------------------
-- Seashells on a hatching egg: "speed" takes SPEED_UP_SECONDS off, "now" finishes it (and opens
-- it). The client shows the price and asks first; the server re-checks everything.
---------------------------------------------------------------------------
function PlotService.hatchSkip(player: Player, n: number, action: string, maxCost: number?)
	local plot = plotOf[player]
	local profile = DataService.get(player)
	if not plot or not profile then
		return
	end
	local key = tostring(n)
	local entry = profile.tankContent[key]
	if not entry or entry.kind ~= "clam" then
		return
	end
	local left = Net.hatchEnd(profile, entry) - os.time()
	if left <= 0 then
		onTankPrompt(player, plot, n)
		return
	end
	local H = Config.Hatchery
	local cost, cut
	if action == "speed" then
		if left <= H.SPEED_UP_SECONDS then
			return -- the client offers Hatch now instead
		end
		cost, cut = H.SPEED_UP_SHELLS, H.SPEED_UP_SECONDS
	elseif action == "now" then
		cost, cut = Config.hatchNowCost(left), left
	else
		return
	end
	if maxCost and maxCost > 0 and cost > maxCost then
		-- the price went up since the player confirmed (a minute ticked over): ask again
		Net.notify(player, "The price changed to " .. cost .. " Seashells, tap again", Color3.fromRGB(255, 200, 80))
		Net.dirty(player)
		return
	end
	if not Net.spendGems(profile, cost, H.SKIP_USES_BOUGHT) then
		local msg = if not H.SKIP_USES_BOUGHT and profile.gems >= cost
			then "Skips need earned Seashells"
			else string.format("You need %d Seashells (you have %d)", cost, profile.gems)
		Net.notify(player, msg, Color3.fromRGB(255, 90, 90))
		return
	end
	entry.skip = (entry.skip or 0) + cut
	if action == "now" then
		entry.skip += 1 -- clock rounding: it must be ready this second
		Net.notify(player, "-" .. cost .. " Seashells  Hatched!", Color3.fromRGB(255, 200, 150))
		onTankPrompt(player, plot, n) -- open it right away (the roll animation plays)
	else
		Net.notify(player, string.format("-%d Seashells  %s faster!", cost, Format.duration(cut)), Color3.fromRGB(255, 200, 150))
		renderTank(plot, n, profile)
	end
	Net.dirty(player)
end

-- Hatchery tier upgrade (one per base, cash): deeper zones' eggs hatch at normal speed.
function PlotService.upgradeHatchery(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local tier = profile.hatchTier or 1
	if tier >= Config.Hatchery.MAX_TIER then
		Net.notify(player, "Your hatchery is already max tier!", Color3.fromRGB(255, 200, 80))
		return
	end
	local cost = Config.Hatchery.Cost[tier + 1]
	if profile.cash < cost then
		Net.notify(player, "You need " .. Format.cash(cost) .. " for Hatchery Tier " .. (tier + 1), Color3.fromRGB(255, 90, 90))
		return
	end
	profile.cash -= cost
	profile.hatchTier = tier + 1
	local zones = Config.zonesForTier(tier + 1, true)
	Net.notify(player, "Hatchery Tier " .. (tier + 1) .. "! Fast hatching for " .. table.concat(zones, ", "), Color3.fromRGB(120, 255, 200), "big")
	PlotService.renderAll(player)
	Net.dirty(player)
end

function PlotService.toggleEquip(player: Player, id: string)
	local profile = DataService.get(player)
	if not profile or not profile.fish[id] then
		return
	end
	local idx = table.find(profile.equipped, id)
	if idx then
		table.remove(profile.equipped, idx)
	else
		if #profile.equipped >= Config.MAX_EQUIPPED then
			Net.notify(player, "You can only have " .. Config.MAX_EQUIPPED .. " fish following you", Color3.fromRGB(255, 200, 80))
			return
		end
		table.insert(profile.equipped, id)
	end
	PlotService.refreshFollowers(player)
	PlotService.renderAll(player)
	Net.dirty(player)
end

-- Sells one fish by id and returns the cash earned (callers refresh the UI).
local function sellOne(profile, id: string): number
	local entry = profile.fish[id]
	if not entry or entry.locked then
		return 0
	end
	local value = Net.fishIncome(entry) * Config.SELL_MULT
	profile.cash += value
	profile.fish[id] = nil
	local idx = table.find(profile.equipped, id)
	if idx then
		table.remove(profile.equipped, idx)
	end
	return value
end

function PlotService.sell(player: Player, id: string)
	local profile = DataService.get(player)
	local entry = profile and profile.fish[id]
	if not entry then
		return
	end
	if entry.locked then
		Net.notify(player, entry.name .. " is locked - unlock it to sell", Color3.fromRGB(255, 200, 80))
		return
	end
	local wasEquipped = table.find(profile.equipped, id) ~= nil
	local value = sellOne(profile, id)
	if wasEquipped then
		PlotService.refreshFollowers(player)
	end
	Net.notify(player, "Sold " .. entry.name .. " for " .. Format.cash(value), Color3.fromRGB(120, 255, 140), "cash")
	PlotService.renderAll(player)
	Net.dirty(player)
end

-- Sells every fish that matches `filter` (equipped fish are never sold in bulk). keepBig: fish of
-- size Big or more stay, and the message says so.
function PlotService.sellWhere(player: Player, filter: (any) -> boolean, keepBig: boolean?)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local total, count, kept = 0, 0, 0
	for id, f in profile.fish do
		if not f.locked and not table.find(profile.equipped, id) and filter(f) then
			if keepBig and FishSize.tier(f.size).index > 0 then
				kept += 1
			else
				total += sellOne(profile, id)
				count += 1
			end
		end
	end
	if count == 0 then
		Net.notify(player, if kept > 0 then "Only big fish left! Sell those one by one" else "Nothing to sell", Color3.fromRGB(255, 200, 80))
		return
	end
	local note = if kept > 0 then string.format(" (kept %d big)", kept) else ""
	Net.notify(player, string.format("Sold %d fish for %s%s", count, Format.cash(total), note), Color3.fromRGB(120, 255, 140), "cash")
	PlotService.renderAll(player)
	Net.dirty(player)
end

-- Locks / unlocks a fish: locked fish can't be sold (single or bulk).
function PlotService.toggleLock(player: Player, id: string)
	local profile = DataService.get(player)
	local entry = profile and profile.fish[id]
	if not entry then
		return
	end
	entry.locked = if entry.locked then nil else true
	Net.dirty(player)
end

-- Moves a fish between the Big Tank and the inventory.
function PlotService.moveFish(player: Player, id: string)
	local profile = DataService.get(player)
	local entry = profile and profile.fish[id]
	if not entry then
		return
	end
	local to = if entry.where == "tank" then "inv" else "tank"
	if not Net.hasRoom(profile, to) then
		Net.notify(player, if to == "tank" then "Your Big Tank is full! Upgrade it for more space." else "Your inventory is full! Upgrade it for more space.", Color3.fromRGB(255, 120, 90))
		return
	end
	entry.where = to
	PlotService.renderAll(player)
	Net.dirty(player)
end

-- Buys the next Big Tank ("tank") or inventory ("inv") upgrade.
function PlotService.upgrade(player: Player, what: string)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local isTank = what == "tank"
	local level = if isTank then profile.bigTankLevel else profile.invLevel
	local maxLevel = if isTank then Config.BIG_TANK_MAX_LEVEL else Config.INV_MAX_LEVEL
	if level >= maxLevel then
		Net.notify(player, "Already maxed!", Color3.fromRGB(255, 200, 80))
		return
	end
	local cost = if isTank then Config.bigTankCost(level) else Config.invCost(level)
	if profile.cash < cost then
		Net.notify(player, "You need " .. Format.cash(cost) .. " for this upgrade", Color3.fromRGB(255, 90, 90))
		return
	end
	profile.cash -= cost
	if isTank then
		profile.bigTankLevel += 1
		Net.notify(player, "Big Tank upgraded! " .. Config.bigTankCap(profile.bigTankLevel) .. " fish slots", Color3.fromRGB(120, 220, 255), "big")
	else
		profile.invLevel += 1
		Net.notify(player, "Inventory upgraded! " .. Config.invCap(profile.invLevel) .. " slots", Color3.fromRGB(120, 220, 255), "big")
	end
	PlotService.renderAll(player)
	Net.dirty(player)
end

function PlotService.buyTank(player: Player)
	local profile = DataService.get(player)
	local plot = plotOf[player]
	if profile and plot and profile.tanks < Config.MAX_TANKS then
		onTankPrompt(player, plot, profile.tanks + 1)
	end
end

function PlotService.getPlot(player: Player): Model?
	return plotOf[player]
end

-- A teleport drags a seat along with whoever sits in it: stand up first (furniture only: boats are
-- BoatService's job).
function PlotService.unseat(character: Model)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local seat = humanoid and humanoid.SeatPart
	if not humanoid or not seat or not seat.Anchored then
		return
	end
	local weld = seat:FindFirstChild("SeatWeld")
	if weld then
		weld:Destroy()
	end
	humanoid.Sit = false
	task.wait(0.25) -- let the client see it stood up, or it can snap back (same as handlers.Home)
end

-- returns where it put you (nil = it couldn't)
function PlotService.teleportHome(player: Player): Vector3?
	local plot = plotOf[player]
	local character = player.Character
	if not plot then
		Net.notify(player, "Claim a base first!", Color3.fromRGB(255, 200, 80))
		return nil
	end
	if not character then
		return nil
	end
	local spawn = plot:FindFirstChild("Spawn") :: BasePart?
	if spawn then
		PlotService.unseat(character)
		if character.Parent then
			character:PivotTo(spawn.CFrame + Vector3.new(0, 3, 0))
			return spawn.Position
		end
	end
	return nil
end

---------------------------------------------------------------------------
-- Plot assignment
---------------------------------------------------------------------------
local function setSign(plot: Model, text: string)
	local sign = plot:FindFirstChild("Sign")
	local label = sign and sign:FindFirstChild("Owner", true)
	if label and label:IsA("TextLabel") then
		label.Text = text
	end
end

local function padUi(plot: Model): (TextLabel?, TextLabel?)
	local pad = plot:FindFirstChild("CollectPad") :: BasePart?
	if not pad then
		return nil, nil
	end
	local gui = pad:FindFirstChild("PadGui") :: BillboardGui?
	if not gui then
		local g = Instance.new("BillboardGui")
		g.Name = "PadGui"
		g.Size = UDim2.fromScale(10, 3.5)
		g.StudsOffsetWorldSpace = Vector3.new(0, 4, 0)
		g.MaxDistance = 120
		g.LightInfluence = 0
		local amount = label(g, "Amount", UDim2.fromScale(0, 0), UDim2.fromScale(1, 0.6), 48)
		amount.TextColor3 = Color3.fromRGB(120, 255, 120)
		label(g, "Hint", UDim2.fromScale(0, 0.6), UDim2.fromScale(1, 0.4), 26).Text = "Stand here to collect"
		g.Parent = pad
		gui = g
	end
	return (gui :: BillboardGui):FindFirstChild("Amount") :: TextLabel, (gui :: BillboardGui):FindFirstChild("Hint") :: TextLabel
end

local function onCharacter(player: Player, character: Model)
	local hrp = character:WaitForChild("HumanoidRootPart", 10)
	if not hrp then
		return
	end
	task.wait(0.1)
	-- everyone spawns in Shell Square, facing the sea (shared/HubLayout); the Home button still
	-- takes you to your base
	local sp = require(Shared.HubLayout).spawn
	character:PivotTo(sp * CFrame.new(math.random(-3, 3), 0, math.random(-2, 2)))
	PlotService.refreshFollowers(player)
end

---------------------------------------------------------------------------
-- Claiming a base: nobody gets a plot on join. Free bases show "CLAIM" and a hold-E prompt on
-- the claim sign out front (claimed ones show the owner's name there); claiming one moves your saved
-- aquarium (fish, hatcheries, decor) into it. Returning players who don't pick one within
-- AUTO_CLAIM_SECONDS get the nearest free base, so AFK players still earn.
---------------------------------------------------------------------------
local AUTO_CLAIM_SECONDS = 45
local CLAIM_RANGE = 18
local claimedEvent = Instance.new("BindableEvent")
local nameConn: { [Player]: RBXScriptConnection } = {}
PlotService.Claimed = claimedEvent.Event -- (player, plot)

-- The claim sign at the front of each base (Map/BaseKit): "CLAIM" + a hold-E prompt while the
-- base is free, the owner's display name once someone claims it.
local SIGN_CREAM = Color3.fromRGB(250, 236, 210)
local SIGN_TEAL = Color3.fromRGB(20, 110, 115)
local SIGN_CORAL = Color3.fromRGB(240, 96, 84)

local function claimFace(plot: Model): BasePart?
	local sign = plot:FindFirstChild("ClaimSign")
	return sign and sign:FindFirstChild("Face") :: BasePart?
end

local function claimUi(plot: Model): (BasePart?, ProximityPrompt?, SurfaceGui?)
	local face = claimFace(plot)
	if not face then
		return nil, nil, nil
	end
	if not face:FindFirstChild("ClaimPrompt") then
		local prompt = Instance.new("ProximityPrompt")
		prompt.Name = "ClaimPrompt"
		prompt.ActionText = "Claim Base"
		prompt.ObjectText = "Free Aquarium"
		prompt.HoldDuration = 0.5
		prompt.MaxActivationDistance = 12
		prompt.RequiresLineOfSight = false
		prompt.KeyboardKeyCode = Enum.KeyCode.E
		prompt.Parent = face
		local g = Instance.new("SurfaceGui")
		g.Name = "ClaimGui"
		g.Face = Enum.NormalId.Front
		g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		g.PixelsPerStud = 50
		g.LightInfluence = 0.15
		g.MaxDistance = 300
		local bg = Instance.new("Frame")
		bg.Name = "Bg"
		bg.Size = UDim2.fromScale(1, 1)
		bg.BackgroundColor3 = SIGN_CREAM
		bg.BorderSizePixel = 0
		bg.Parent = g
		local caption = label(bg, "Caption", UDim2.fromScale(0.05, 0.06), UDim2.fromScale(0.9, 0.24), 60)
		caption.TextStrokeTransparency = 1
		local title = label(bg, "Title", UDim2.fromScale(0.04, 0.3), UDim2.fromScale(0.92, 0.64), 200)
		title.TextStrokeTransparency = 1
		local stroke = Instance.new("UIStroke")
		stroke.Color = Color3.fromRGB(255, 255, 255)
		stroke.Thickness = 3
		stroke.Parent = title
		g.Parent = face
		-- a floating marker so free bases are easy to spot from the beach
		local b = Instance.new("BillboardGui")
		b.Name = "ClaimMarker"
		b.Size = UDim2.fromScale(10, 2.4)
		b.StudsOffsetWorldSpace = Vector3.new(0, 5.2, 0)
		b.MaxDistance = 250
		b.LightInfluence = 0
		local m = label(b, "Text", UDim2.fromScale(0, 0), UDim2.fromScale(1, 1), 48)
		m.Text = "FREE BASE"
		m.TextColor3 = Color3.fromRGB(255, 225, 90)
		b.Parent = face
	end
	return face, face:FindFirstChild("ClaimPrompt") :: ProximityPrompt?, face:FindFirstChild("ClaimGui") :: SurfaceGui?
end

-- Free: "CLAIM" + prompt. Claimed: the owner's display name.
local function showClaim(plot: Model, free: boolean, ownerName: string?)
	local face, prompt, gui = claimUi(plot)
	if not face or not gui then
		return
	end
	if prompt then
		prompt.Enabled = free
	end
	local marker = face:FindFirstChild("ClaimMarker") :: BillboardGui?
	if marker then
		marker.Enabled = free
	end
	local bg = gui:FindFirstChild("Bg") :: Frame
	local caption = bg:FindFirstChild("Caption") :: TextLabel
	local title = bg:FindFirstChild("Title") :: TextLabel
	if free then
		caption.Text = "FREE AQUARIUM"
		caption.TextColor3 = SIGN_TEAL
		title.Text = "CLAIM"
		title.TextColor3 = SIGN_CORAL
	else
		caption.Text = "THIS AQUARIUM BELONGS TO"
		caption.TextColor3 = SIGN_CORAL
		title.Text = ownerName or ""
		title.TextColor3 = SIGN_TEAL
	end
end

local function freePlots(): { Model }
	local out = {}
	for i = 1, #Config.PLOT_XS do
		local p = plotsFolder:FindFirstChild("Plot" .. i) :: Model?
		if p and (p:GetAttribute("Owner") or 0) == 0 then
			table.insert(out, p)
		end
	end
	return out
end

local function nearestFree(pos: Vector3): Model?
	local best, bestDist = nil, math.huge
	for _, p in freePlots() do
		local floor = p:FindFirstChild("Floor") :: BasePart?
		local d = if floor then (floor.Position - pos).Magnitude else math.huge
		if d < bestDist then
			best, bestDist = p, d
		end
	end
	return best
end

-- Gives `plot` to `player`: everything that used to happen on join.
local function claim(player: Player, plot: Model, profile): boolean
	if plotOf[player] or (plot:GetAttribute("Owner") or 0) ~= 0 then
		return false
	end
	plot:SetAttribute("Owner", player.UserId)
	plotOf[player] = plot
	player:SetAttribute("PlotIndex", plot:GetAttribute("Index"))
	setSign(plot, player.DisplayName .. "'s Aquarium")
	showClaim(plot, false, player.DisplayName)
	nameConn[player] = player:GetPropertyChangedSignal("DisplayName"):Connect(function()
		if plotOf[player] == plot then
			setSign(plot, player.DisplayName .. "'s Aquarium")
			showClaim(plot, false, player.DisplayName)
		end
	end)

	-- offline earnings
	if profile.lastOnline > 0 and not profile._offlinePaid then
		local elapsed = math.clamp(os.time() - profile.lastOnline, 0, Config.OFFLINE_MAX_SECONDS)
		local earned = math.floor(Net.totalIncome(profile) * elapsed * Config.OFFLINE_RATE)
		if earned > 0 then
			profile.pending += earned
			task.delay(2, function()
				Net.notify(player, "You earned " .. Format.cash(earned) .. " while you were away!", Color3.fromRGB(120, 255, 140), "big")
			end)
		end
	end
	profile._offlinePaid = true -- never saved: lets DataService.save move lastOnline on
	-- equipped keys must still point at fish
	for i = #profile.equipped, 1, -1 do
		if not profile.fish[profile.equipped[i]] then
			table.remove(profile.equipped, i)
		end
	end

	PlotService.renderAll(player)
	PlotService.refreshFollowers(player)
	Net.dirty(player)
	claimedEvent:Fire(player, plot)
	return true
end

-- Server-side checks for the claim prompt: one base each, only free bases, in range.
local function onClaimPrompt(player: Player, plot: Model)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	if plotOf[player] then
		Net.notify(player, "You already have a base!", Color3.fromRGB(255, 200, 80))
		return
	end
	if (plot:GetAttribute("Owner") or 0) ~= 0 then
		Net.notify(player, "Someone already claimed this base", Color3.fromRGB(255, 120, 90))
		return
	end
	local face = claimFace(plot)
	local hrp = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not face or not hrp or (hrp.Position - face.Position).Magnitude > CLAIM_RANGE then
		return
	end
	if claim(player, plot, profile) then
		Net.notify(player, "This base is yours! Now go steal your first egg", Color3.fromRGB(255, 225, 90), "big")
	end
end

DataService.onLoaded(function(player, profile)
	if #Players:GetPlayers() > #Config.PLOT_XS or #freePlots() == 0 then
		player:Kick("This server is full, please join another one!")
		return
	end
	player.CharacterAdded:Connect(function(c)
		onCharacter(player, c)
	end)
	if player.Character then
		task.spawn(onCharacter, player, player.Character)
	end
	Net.dirty(player)
	task.delay(4, function()
		if player.Parent and not plotOf[player] then
			Net.notify(player, "Walk to a free aquarium and hold E on its CLAIM sign!", Color3.fromRGB(255, 225, 90))
		end
	end)
	-- returning players who wander off or go AFK still get a base (and their income)
	task.delay(AUTO_CLAIM_SECONDS, function()
		if not player.Parent or plotOf[player] then
			return
		end
		-- only players who've played before (new players claim one as tutorial step 1)
		if profile.tutorial > 1 or next(profile.fish) ~= nil then
			local hrp = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
			local plot = nearestFree(if hrp then hrp.Position else Vector3.zero)
			if plot and claim(player, plot, profile) then
				Net.notify(player, "We gave you the nearest free base. Press Home to go there!", Color3.fromRGB(255, 225, 90), "big")
			end
		end
	end)
end)

Players.PlayerRemoving:Connect(function(player)
	nextSize[player] = nil
	local plot = plotOf[player]
	if not plot then
		return
	end
	plotOf[player] = nil
	if nameConn[player] then
		nameConn[player]:Disconnect()
		nameConn[player] = nil
	end
	plot:SetAttribute("Owner", 0)
	setSign(plot, "Empty Aquarium")
	showClaim(plot, true)
	for n = 1, Config.HATCHERY_SPOTS do
		renderTank(plot, n, nil)
	end
	PlotService.refreshBigTank(plot, nil)
	local amount, hint = padUi(plot)
	if amount and hint then
		amount.Text = ""
		hint.Text = ""
	end
end)

local function addPrompt(part: BasePart?, name: string, action: string, object: string, dist: number)
	if not part or part:FindFirstChild(name) then
		return
	end
	local p = Instance.new("ProximityPrompt")
	p.Name = name
	p.ActionText = action
	p.ObjectText = object
	p.RequiresLineOfSight = false
	p.MaxActivationDistance = dist
	p.HoldDuration = 0
	p.KeyboardKeyCode = Enum.KeyCode.E
	p.Parent = part
end

-- Bonus hatchery spots 13-14 (+2 Hatcheries pass): the saved map has 12, so copy Tank1 and
-- Tank7 one row nearer the entrance (z -40, the row before the collect-pad side of the fence).
local function ensureBonusSpots(plot: Model)
	for k = 1, Config.HATCHERY_SPOTS - Config.MAX_TANKS do
		local n = Config.MAX_TANKS + k
		local src = tankOf(plot, if k == 1 then 1 else 7)
		if src and not tankOf(plot, n) then
			local copy = src:Clone()
			copy.Name = "Tank" .. n
			copy:SetAttribute("Index", n)
			for _, c in copy:GetDescendants() do
				if c:IsA("ProximityPrompt") or c:IsA("BillboardGui") then
					c:Destroy() -- labels and prompts are rebuilt by tankUi for the new index
				end
			end
			-- one spot further along the row, away from the next hatchery (Tank2 / Tank8). The
			-- hatchery's own facing can point along the row, so step in world space.
			local nextTank = tankOf(plot, if k == 1 then 2 else 8)
			local step = if nextTank
				then src:GetPivot().Position - nextTank:GetPivot().Position
				else Vector3.new(0, 0, -12)
			copy:PivotTo(src:GetPivot() + step)
			copy.Parent = src.Parent
		end
	end
end

-- Wire every tank prompt once. (Clients open the Big Tank / Sell menus from these prompts.)
for _, plot in plotsFolder:GetChildren() do
	if plot:IsA("Model") then
		task.wait() -- one base per frame: see the note in init.server
		ensureBonusSpots(plot)
		BigTank.ensure(plot)
		local big = plot:FindFirstChild("BigTank")
		addPrompt(big and big:FindFirstChild("PromptPart") :: BasePart?, "BigTankPrompt", "Open Big Tank", "Big Tank", 14)
		local stand = plot:FindFirstChild("SellStand")
		addPrompt(stand and stand:FindFirstChild("PromptPart") :: BasePart?, "SellPrompt", "Sell Fish", "Sell Stand", 10)
		local decorStand = plot:FindFirstChild("DecorStand")
		addPrompt(decorStand and decorStand:FindFirstChild("PromptPart") :: BasePart?, "DecorShopPrompt", "Open Decor Shop", "Decor Shop", 10)
		PlotService.refreshBigTank(plot, nil)
		local _, claimPrompt = claimUi(plot)
		if claimPrompt then
			claimPrompt.Triggered:Connect(function(player)
				onClaimPrompt(player, plot)
			end)
		end
		showClaim(plot, true)
		plot:SetAttribute("Owner", 0)
		setSign(plot, "Empty Aquarium")
		for n = 1, Config.HATCHERY_SPOTS do
			local tank = tankOf(plot, n)
			if tank then
				local prompt = tankUi(tank)
				prompt.Triggered:Connect(function(player)
					onTankPrompt(player, plot, n)
				end)
				renderTank(plot, n, nil)
			end
		end
	end
end

---------------------------------------------------------------------------
-- Income + collect pad + hatch timers (1 second tick)
---------------------------------------------------------------------------
local function onPad(player: Player, plot: Model): boolean
	local pad = plot:FindFirstChild("CollectPad") :: BasePart?
	local character = player.Character
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not pad or not hrp then
		return false
	end
	local rel = pad.CFrame:PointToObjectSpace(hrp.Position)
	return math.abs(rel.X) <= pad.Size.X / 2 + 1 and math.abs(rel.Z) <= pad.Size.Z / 2 + 1 and rel.Y < 8
end

local function collect(player: Player, profile, auto: boolean?)
	if profile.pending < 1 then
		return
	end
	local amount = math.floor(profile.pending)
	profile.cash += amount
	profile.pending -= amount
	Net.notify(player, (if auto then "Auto-Collect +" else "+") .. Format.cash(amount), Color3.fromRGB(120, 255, 120), "cash")
	advanceTutorial(player, profile, 5)
	Net.dirty(player)
end

task.spawn(function()
	while true do
		task.wait(1)
		for player, plot in plotOf do
			local profile = DataService.get(player)
			if profile then
				profile.pending += Net.totalIncome(profile)
				if onPad(player, plot) then
					collect(player, profile)
				elseif Net.hasPass(profile, "AutoCollect") and os.time() % Config.Store.AUTO_COLLECT_EVERY == 0 then
					collect(player, profile, true) -- Auto-Collect pass: same income, no walk home
				end
				local amount, hint = padUi(plot)
				if amount and hint then
					amount.Text = Format.cash(math.floor(profile.pending))
					hint.Text = "Stand here to collect"
				end
				for key, entry in profile.tankContent do
					if entry.kind == "clam" then
						renderTank(plot, tonumber(key) :: number, profile)
					end
				end
			end
		end
	end
end)

-- Touch the pad for an instant collect.
for _, plot in plotsFolder:GetChildren() do
	local pad = plot:FindFirstChild("CollectPad")
	if pad and pad:IsA("BasePart") then
		pad.Touched:Connect(function(hit)
			local player = Players:GetPlayerFromCharacter(hit.Parent)
			if player and plotOf[player] == plot then
				local profile = DataService.get(player)
				if profile then
					collect(player, profile)
				end
			end
		end)
	end
end

StoreService.redrawHatchery = PlotService.renderAll

return PlotService
