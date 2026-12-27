-- Loads, caches and saves player profiles with DataStoreService.
-- Falls back to an unsaved session profile when DataStores are unavailable
-- (e.g. an unpublished place, or Studio API access turned off).
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Config = require(game.ReplicatedStorage.Shared.Config)
local FishSize = require(game.ReplicatedStorage.Shared.FishSize)
local FishLook = require(game.ReplicatedStorage.Shared.FishLook)

local DataService = {}

local STORE_NAME = "StealAFish_v1"
local AUTOSAVE = 120

local store: DataStore? = nil
do
	local ok, result = pcall(function()
		return DataStoreService:GetDataStore(STORE_NAME)
	end)
	if ok then
		store = result
	else
		warn("[DataService] DataStores unavailable, progress will not save:", result)
	end
end

local profiles: { [Player]: any } = {}
local loadedCallbacks: { (Player, any) -> () } = {}

local function defaultProfile()
	return {
		cash = Config.START_CASH,
		gems = 0,
		speed = 0,
		pending = 0,
		tanks = Config.START_TANKS,
		treadmill = 1,
		tankContent = {}, -- hatcheries: ["1"] = {kind="clam", rarity=, variant=, placedAt=, world=, biome=?, skip=?, tut=?}
		fish = {}, -- ["f12"] = {name=, mutation=, where="tank"|"inv", locked=?, size=?, look=?} (size: shared/FishSize; none = 1; look: shared/FishLook)
		nextFish = 1,
		bigTankLevel = 1,
		invLevel = 1,
		equipped = {}, -- list of fish ids
		decor = {}, -- placed base decor: { {k, id, zone, x, z, rot}, ... } (see shared/Decor.luau)
		decorOwned = {}, -- [decorId] = how many the player owns
		decorNext = 1,
		tankSkin = "BambooHut", -- Big Tank skin on show (Config.TankSkins)
		tankSkinsOwned = {}, -- [skinId] = true (bought or won from a boss)
		boatSkin = "Classic", -- boat skin on show (Config.BoatSkins)
		boatSkinsOwned = {}, -- [skinId] = true (bought; pass skins come with the pass)
		discovered = {}, -- [fishName] = true
		biggest = {}, -- [fishName] = the biggest size ratio hatched (shared/FishSize)
		potions = {}, -- [id] = expiry unix time
		streak = 0,
		bestStreak = 0,
		escapes = 0,
		tutorial = 1,
		shopTour = {}, -- [stand id] = true: shops you have opened (shared/ShopTour); paid = tour gift given
		rebirths = 0,
		zonesDone = {}, -- ["3"] = true: brought an egg home from area 3 (opens The Lost Dimension; Config.worldUnlocked)
		dimension = 0, -- The Lost Dimension's opening show: 1 = saw the gate open, 2 = saw the arrival (DimensionService)
		lastOnline = 0,
		passes = {}, -- [passKey] = true (Config.Store; refreshed from MarketplaceService on join)
		passGifts = {}, -- [passKey] = true: the one-time Seashells of a pass were given
		gemsBought = 0, -- how many of `gems` came from Robux (cosmetics only; see Net.spendGems)
		receipts = {}, -- [PurchaseId] = unix time granted (developer products, kept 60 days)
		hatchTier = 1, -- hatchery tier: eggs from zones up to this tier hatch at normal speed
		shellDay = 0, -- day number (unix / 86400) of shellToday
		shellToday = 0, -- Seashells picked up in the sea today (capped)
		gear = nil, -- Swimming Gear worn on the boat (shared/SwimGear; GearShop.server)
		gearOwned = {}, -- [gearId] = true
		trail = nil, -- swim trail worn (shared/Trails; Trails.server)
		trailsOwned = {}, -- [trailId] = true
		effect = nil, -- effect set worn (shared/EffectSets; StoreService.effect)
		kit = {}, -- [slot] = item worn: creature boat parts + outfit (shared/CaptainKit; CaptainService)
		kitGot = {}, -- [itemId] = true: unlocked for good
		settings = {}, -- { music = 0..1, sfx = 0..1, calm = true } (calm = fewer flashes and shakes); client Settings
		spin = {}, -- Daily Spin: day, streak, bonus spins (shared/DailySpin; SpinService)
		-- build = { [pieceId] = true }: tycoon base (shared/BuildPath); BuildService creates it, so it can
		-- tell a base from before the build path from a new one
	}
end

local function reconcile(data)
	local def = defaultProfile()
	for k, v in def do
		if data[k] == nil then
			data[k] = v
		end
	end
	return data
end

-- Old saves kept hatched fish inside the small tanks: move them into the Big Tank (or the
-- inventory once the Big Tank is full) and point equipped fish at their new ids.
local function migrate(data)
	local remap = {}
	local inTank = 0
	for _, f in data.fish do
		if f.where == "tank" then
			inTank += 1
		end
	end
	for key, entry in data.tankContent do
		if entry.kind == "fish" then
			local id = "f" .. data.nextFish
			data.nextFish += 1
			local where = if inTank < Config.bigTankCap(data.bigTankLevel) then "tank" else "inv"
			if where == "tank" then
				inTank += 1
			end
			data.fish[id] = { name = entry.name, mutation = entry.mutation, where = where, size = entry.size }
			remap[key] = id
			data.tankContent[key] = nil
		end
	end
	for i = #data.equipped, 1, -1 do
		local id = remap[data.equipped[i]] or data.equipped[i]
		if data.fish[id] then
			data.equipped[i] = id
		else
			table.remove(data.equipped, i)
		end
	end
	return data
end

-- Saved sizes are multiplied into income: anything that isn't a sane number is taken off (= size 1).
local function checkSizes(data)
	for id, f in data.fish do
		f.size = FishSize.clean(f.size)
		-- fish from before looks existed get theirs now
		f.look = FishLook.clean(f.look) or FishLook.of(tostring(data.nextFish) .. id .. tostring(f.name))
	end
	if type(data.biggest) ~= "table" then
		data.biggest = {}
	end
	for name, ratio in data.biggest do
		data.biggest[name] = FishSize.clean(ratio)
	end
	return data
end

local function retry<T>(fn: () -> T): (boolean, T | string)
	local lastErr
	for attempt = 1, 3 do
		local ok, result = pcall(fn)
		if ok then
			return true, result
		end
		lastErr = result
		task.wait(attempt)
	end
	return false, lastErr
end

function DataService.get(player: Player)
	return profiles[player]
end

function DataService.onLoaded(cb: (Player, any) -> ())
	table.insert(loadedCallbacks, cb)
	for player, profile in profiles do
		task.spawn(cb, player, profile)
	end
end

local function key(player: Player)
	return "u_" .. player.UserId
end

-- Returns true only when the profile really reached the DataStore (purchases wait for it).
function DataService.save(player: Player): boolean
	local profile = profiles[player]
	if not profile or profile._noSave or not store then
		return false
	end
	local copy = table.clone(profile)
	-- The saved time only moves on once the offline earnings have been paid (PlotService.claim), so
	-- leaving before you claim a base doesn't lose them. The copy in memory keeps the old time.
	copy.lastOnline = if profile._offlinePaid then os.time() else profile.lastOnline
	copy._offlinePaid = nil
	copy._noSave = nil
	local ok, err = retry(function()
		return (store :: DataStore):UpdateAsync(key(player), function()
			return copy
		end)
	end)
	if not ok then
		warn("[DataService] save failed for", player.Name, err)
	end
	return ok
end

local function load(player: Player)
	local data
	local noSave = false
	if store then
		local ok, result = retry(function()
			return (store :: DataStore):GetAsync(key(player))
		end)
		if ok then
			data = result
		else
			warn("[DataService] load failed for", player.Name, result, "- this session will not save")
			noSave = true
		end
	else
		noSave = true
	end
	if not player.Parent then
		return
	end
	local profile = checkSizes(migrate(reconcile(if type(data) == "table" then data else defaultProfile())))
	profile._noSave = noSave
	profiles[player] = profile
	for _, cb in loadedCallbacks do
		task.spawn(cb, player, profile)
	end
end

Players.PlayerAdded:Connect(load)
for _, p in Players:GetPlayers() do
	task.spawn(load, p)
end

Players.PlayerRemoving:Connect(function(player)
	DataService.save(player)
	profiles[player] = nil
end)

game:BindToClose(function()
	if RunService:IsStudio() and not store then
		return
	end
	-- wait until every save has really finished (Roblox gives us 30 seconds)
	local left = 0
	for player in profiles do
		left += 1
		task.spawn(function()
			pcall(DataService.save, player)
			left -= 1
		end)
	end
	local stop = os.clock() + 25
	while left > 0 and os.clock() < stop do
		task.wait(0.1)
	end
	task.wait(1) -- players who left just now save on their own thread
end)

task.spawn(function()
	while true do
		task.wait(AUTOSAVE)
		for player in profiles do
			task.spawn(DataService.save, player)
		end
	end
end)

return DataService
