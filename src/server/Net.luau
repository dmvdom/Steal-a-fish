-- Creates the RemoteEvents shared by client and server, and pushes state snapshots.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local FishPerks = require(ReplicatedStorage.Shared.FishPerks)
local FishSize = require(ReplicatedStorage.Shared.FishSize)
local FishLook = require(ReplicatedStorage.Shared.FishLook)
local BuildPath = require(ReplicatedStorage.Shared.BuildPath)
local CaptainKit = require(ReplicatedStorage.Shared.CaptainKit)
local DailySpin = require(ReplicatedStorage.Shared.DailySpin)
local DataService = require(script.Parent.DataService)

local Net = {}

local folder = Instance.new("Folder")
folder.Name = "Remotes"
local function remote(name: string): RemoteEvent
	local r = Instance.new("RemoteEvent")
	r.Name = name
	r.Parent = folder
	return r
end

Net.State = remote("State") -- server -> client: full snapshot
Net.Notify = remote("Notify") -- server -> client: (text, color, style)
Net.Roll = remote("Roll") -- server -> client: roll result for the opening animation
Net.Chase = remote("Chase") -- server -> client: ("start"|"escaped"|"caught"|"end", info)
Net.Request = remote("Request") -- client -> server: (action, ...)
Net.Step = remote("Step") -- client -> server: treadmill step
Net.Fx = remote("Fx") -- server -> clients: world effects ("hatch", position, color, tier)
Net.MiniGame = remote("MiniGame") -- both ways: invites, state updates, join answers
folder.Parent = ReplicatedStorage

---------------------------------------------------------------------------
-- Economy helpers used by several services
---------------------------------------------------------------------------
function Net.fishIncome(entry): number
	if not entry or not entry.name or (entry.kind and entry.kind ~= "fish") then
		return 0
	end
	local spec = Config.FishByName[entry.name]
	if not spec then
		return 0
	end
	return spec.income * Config.mutation(entry.mutation).mult * FishSize.tier(entry.size).mult
end

-- Fish storage: the Big Tank (earns cash) and the inventory (kept aside).
function Net.fishCount(profile, where: string): number
	local n = 0
	for _, f in profile.fish do
		if f.where == where then
			n += 1
		end
	end
	return n
end

-- Robux store passes (Config.Store). profile.passes is filled by StoreService.
function Net.hasPass(profile, key: string): boolean
	return profile ~= nil and profile.passes ~= nil and profile.passes[key] == true
end

-- Capped perk totals from the player's followed fish (Shared/FishPerks). Server-authoritative.
function Net.perks(profile): { [string]: number }
	local specs = {}
	if profile and profile.equipped then
		for _, id in profile.equipped do
			local entry = profile.fish[id]
			local spec = entry and Config.FishByName[entry.name]
			if spec then
				table.insert(specs, spec)
			end
		end
	end
	return FishPerks.total(specs)
end

-- The Big Tank theme from the fish in it (nil when none, or the player turned themes off).
function Net.tankTheme(profile): string?
	if not profile or profile.fishTheme == false then
		return nil
	end
	local specs = {}
	for _, f in profile.fish do
		local spec = f.where == "tank" and Config.FishByName[f.name]
		if spec then
			table.insert(specs, spec)
		end
	end
	return FishPerks.themeOf(specs)
end

-- Seconds an egg of this rarity takes to hatch for this player (Fast Hatch halves it).
function Net.hatchTime(profile, rarity: string): number
	local t = Config.Rarities[rarity].hatch
	if Net.hasPass(profile, "FastHatch") then
		t = math.ceil(t * Config.Store.HATCH_MULT)
	end
	if Net.potionActive(profile, "HatchRush") then
		t = math.ceil(t * Config.HATCH_RUSH_MULT)
	end
	local cut = Net.perks(profile).hatch
	if cut then
		t = math.ceil(t * (1 - cut))
	end
	return t
end

-- Is this hatchery egg slow for this player? (from a zone above their hatchery tier; eggs with
-- no zone, i.e. gifts and old saves, and the tutorial's first egg never are)
function Net.hatchSlow(profile, entry): boolean
	return entry.biome ~= nil and not entry.tut and (profile.hatchTier or 1) < Config.zoneTier(entry.biome)
end

-- Seconds this hatchery egg takes in total (zone + hatchery tier, then Fast Hatch).
function Net.hatchSecs(profile, entry): number
	local t = Config.Rarities[entry.rarity].hatch
	if Net.hatchSlow(profile, entry) then
		t = math.max(t, Config.slowHatch(entry.biome, entry.rarity))
	end
	if Net.hasPass(profile, "FastHatch") then
		t = math.ceil(t * Config.Store.HATCH_MULT)
	end
	if Net.potionActive(profile, "HatchRush") then
		t = math.ceil(t * Config.HATCH_RUSH_MULT)
	end
	local cut = Net.perks(profile).hatch
	if cut then
		t = math.ceil(t * (1 - cut))
	end
	return t
end

-- Unix time the egg is ready (Seashell skips are saved on the entry as `skip` seconds).
function Net.hatchEnd(profile, entry): number
	return entry.placedAt + Net.hatchSecs(profile, entry) - (entry.skip or 0)
end

function Net.capOf(profile, where: string): number
	if where == "tank" then
		return Config.bigTankCap(profile.bigTankLevel)
	end
	return Config.invCap(profile.invLevel) + (if Net.hasPass(profile, "BigBackpack") then Config.Store.BACKPACK_SLOTS else 0)
end

-- Gems from escapes are "earned"; gems bought with Robux are tracked in profile.gemsBought and
-- only buy cosmetics, so Robux never buys potions (Speed, luck, slower sharks).
-- cosmetic = true: spends bought gems first. Returns false (and spends nothing) if short.
function Net.earnedGems(profile): number
	return math.max(0, profile.gems - math.min(profile.gemsBought or 0, profile.gems))
end

function Net.spendGems(profile, amount: number, cosmetic: boolean): boolean
	if cosmetic then
		if profile.gems < amount then
			return false
		end
		profile.gems -= amount
		profile.gemsBought = math.max(0, (profile.gemsBought or 0) - amount)
	else
		if Net.earnedGems(profile) < amount then
			return false
		end
		profile.gems -= amount
	end
	profile.gemsBought = math.min(profile.gemsBought or 0, profile.gems)
	return true
end

function Net.hasRoom(profile, where: string): boolean
	return Net.fishCount(profile, where) < Net.capOf(profile, where)
end

local looks = Random.new()

-- Adds a fish to the Big Tank, or to the inventory when the tank is full.
-- `size` is its ratio (shared/FishSize); nil = normal. Returns (id, where), or nil when both are full.
-- `look` = what makes this one different from others of its kind (shared/FishLook); nil = a new one.
function Net.addFish(profile, name: string, mutation: string, size: number?, look: number?): (string?, string?)
	local where = if Net.hasRoom(profile, "tank") then "tank" elseif Net.hasRoom(profile, "inv") then "inv" else nil
	if not where then
		return nil, nil
	end
	local id = "f" .. profile.nextFish
	profile.nextFish += 1
	profile.fish[id] = { name = name, mutation = mutation, where = where, size = FishSize.clean(size), look = FishLook.clean(look) or FishLook.new(looks) }
	return id, where
end

-- Is this size the heaviest of its kind for this player? The very first of a kind is no record.
-- One hatched before sizes existed counts as a normal one (ratio 1).
function Net.isRecord(profile, name: string, size: number): boolean
	return profile.discovered[name] == true and size > (profile.biggest[name] or 1)
end

-- Remembers the biggest of each kind. Call before the fish is marked as discovered.
function Net.noteBiggest(profile, name: string, size: number)
	local before = profile.biggest[name] or (if profile.discovered[name] then 1 else 0)
	profile.biggest[name] = math.max(before, size)
end

function Net.totalIncome(profile): number
	local total = 0
	for _, f in profile.fish do
		if f.where == "tank" then
			total += Net.fishIncome(f)
		end
	end
	local mult = Config.rebirthIncomeMult(profile.rebirths or 0)
	if Net.hasPass(profile, "VIP") then
		mult *= 1 + Config.Store.VIP_INCOME
	end
	mult *= 1 + (Net.perks(profile).cash or 0)
	mult *= 1 + BuildPath.bonus(profile.build) -- the built-up base (BuildService)
	return total * mult
end

function Net.potionActive(profile, id: string): boolean
	return (profile.potions[id] or 0) > os.time()
end

function Net.equipBonus(profile): number
	local bonus = 0
	for _, id in profile.equipped do
		local entry = profile.fish[id]
		if entry then
			local spec = Config.FishByName[entry.name]
			if spec then
				bonus += Config.Rarities[spec.rarity].equipBonus * Config.mutation(entry.mutation).mult
			end
		end
	end
	return bonus
end

function Net.stepGain(profile): number
	local gain = Config.treadmillGain(profile.treadmill) * (1 + Net.equipBonus(profile)) * Config.rebirthSpeedMult(profile.rebirths or 0)
	if Net.potionActive(profile, "Speed") then
		gain *= 2
	end
	return gain
end

function Net.notify(player: Player, text: string, color: Color3?, style: string?)
	Net.Notify:FireClient(player, text, color, style)
end

function Net.notifyAll(text: string, color: Color3?, style: string?)
	Net.Notify:FireAllClients(text, color, style)
end

---------------------------------------------------------------------------
-- State snapshots (batched: at most one per player per frame)
---------------------------------------------------------------------------
local dirty: { [Player]: boolean } = {}

local function snapshot(player: Player, profile)
	local tanks = {}
	for key, entry in profile.tankContent do
		local e = table.clone(entry)
		if entry.kind == "clam" then
			e.hatchEnd = Net.hatchEnd(profile, entry)
			e.hatchSecs = Net.hatchSecs(profile, entry)
			e.slow = Net.hatchSlow(profile, entry)
			e.needTier = Config.zoneTier(entry.biome)
		end
		tanks[key] = e
	end
	local fish = {}
	for id, f in profile.fish do
		local income = Net.fishIncome(f)
		fish[id] = {
			name = f.name,
			mutation = f.mutation,
			where = f.where,
			locked = f.locked == true,
			income = income,
			sell = income * Config.SELL_MULT,
			size = f.size, -- nil on fish from before sizes
			look = f.look,
			kg = FishSize.kg(f.name, f.size),
		}
	end
	local tl, il = profile.bigTankLevel, profile.invLevel
	local potions = {}
	for id, expiry in profile.potions do
		potions[id] = math.max(0, expiry - os.time())
	end
	return {
		cash = profile.cash,
		gems = profile.gems,
		gemsBought = math.min(profile.gemsBought or 0, profile.gems),
		hatchTier = profile.hatchTier or 1,
		shellsToday = if profile.shellDay == math.floor(os.time() / 86400) then profile.shellToday or 0 else 0,
		passes = profile.passes,
		speed = profile.speed,
		pending = profile.pending,
		tanks = profile.tanks,
		treadmill = profile.treadmill,
		stepGain = Net.stepGain(profile),
		income = Net.totalIncome(profile),
		tankContent = tanks,
		fish = fish,
		decor = profile.decor,
		decorOwned = profile.decorOwned,
		tankSkin = profile.tankSkin,
		tankSkinsOwned = profile.tankSkinsOwned,
		boatSkin = profile.boatSkin,
		boatSkinsOwned = profile.boatSkinsOwned,
		gear = profile.gear,
		kit = profile.kit or {}, -- creature boat parts + outfit worn (shared/CaptainKit)
		kitGot = profile.kitGot or {},
		kitStats = CaptainKit.stats(profile),
		gearOwned = profile.gearOwned,
		trail = profile.trail,
		trailsOwned = profile.trailsOwned,
		effect = profile.effect,
		boatTier = Config.boatTier(profile.speed),
		bigTankLevel = tl,
		bigTankCap = Config.bigTankCap(tl),
		bigTankCost = if tl < Config.BIG_TANK_MAX_LEVEL then Config.bigTankCost(tl) else nil,
		invLevel = il,
		invCap = Net.capOf(profile, "inv"),
		invBonus = Net.capOf(profile, "inv") - Config.invCap(il), -- Big Backpack slots
		invCost = if il < Config.INV_MAX_LEVEL then Config.invCost(il) else nil,
		equipped = profile.equipped,
		perks = Net.perks(profile),
		fishTheme = profile.fishTheme ~= false,
		keybinds = profile.keybinds ~= false, -- on-screen keybind list (client Keybinds)
		tankTheme = Net.tankTheme(profile),
		discovered = profile.discovered,
		biggest = profile.biggest, -- [fishName] = best size ratio
		potions = potions,
		settings = profile.settings or {},
		spin = DailySpin.view(profile, os.time()), -- Daily Spin: spins ready, streak, bonus goals
		streak = profile.streak,
		tutorial = profile.tutorial,
		shopTour = profile.shopTour or {},
		rebirths = profile.rebirths or 0,
		zonesDone = profile.zonesDone or {},
		dimension = profile.dimension or 0,
		build = profile.build or {}, -- tycoon base pieces (shared/BuildPath)
		rebirthCost = Config.rebirthCost(profile.rebirths or 0),
		plot = player:GetAttribute("PlotIndex"),
		serverTime = os.time(),
	}
end

function Net.dirty(player: Player)
	if dirty[player] then
		return
	end
	dirty[player] = true
	task.defer(function()
		dirty[player] = nil
		local profile = DataService.get(player)
		if profile and player.Parent then
			Net.State:FireClient(player, snapshot(player, profile))
		end
	end)
end

return Net
