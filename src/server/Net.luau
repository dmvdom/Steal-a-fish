-- Creates the RemoteEvents shared by client and server, and pushes state snapshots.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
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
	return spec.income * Config.mutation(entry.mutation).mult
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

function Net.capOf(profile, where: string): number
	if where == "tank" then
		return Config.bigTankCap(profile.bigTankLevel)
	end
	return Config.invCap(profile.invLevel)
end

function Net.hasRoom(profile, where: string): boolean
	return Net.fishCount(profile, where) < Net.capOf(profile, where)
end

-- Adds a fish to the Big Tank, or to the inventory when the tank is full.
-- Returns (id, where), or nil when both are full.
function Net.addFish(profile, name: string, mutation: string): (string?, string?)
	local where = if Net.hasRoom(profile, "tank") then "tank" elseif Net.hasRoom(profile, "inv") then "inv" else nil
	if not where then
		return nil, nil
	end
	local id = "f" .. profile.nextFish
	profile.nextFish += 1
	profile.fish[id] = { name = name, mutation = mutation, where = where }
	return id, where
end

function Net.totalIncome(profile): number
	local total = 0
	for _, f in profile.fish do
		if f.where == "tank" then
			total += Net.fishIncome(f)
		end
	end
	return total * Config.rebirthIncomeMult(profile.rebirths or 0)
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
			e.hatchEnd = entry.placedAt + Config.Rarities[entry.rarity].hatch
		end
		tanks[key] = e
	end
	local fish = {}
	for id, f in profile.fish do
		local income = Net.fishIncome(f)
		fish[id] = { name = f.name, mutation = f.mutation, where = f.where, income = income, sell = income * Config.SELL_MULT }
	end
	local tl, il = profile.bigTankLevel, profile.invLevel
	local potions = {}
	for id, expiry in profile.potions do
		potions[id] = math.max(0, expiry - os.time())
	end
	return {
		cash = profile.cash,
		gems = profile.gems,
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
		bigTankLevel = tl,
		bigTankCap = Config.bigTankCap(tl),
		bigTankCost = if tl < Config.BIG_TANK_MAX_LEVEL then Config.bigTankCost(tl) else nil,
		invLevel = il,
		invCap = Config.invCap(il),
		invCost = if il < Config.INV_MAX_LEVEL then Config.invCost(il) else nil,
		equipped = profile.equipped,
		discovered = profile.discovered,
		potions = potions,
		streak = profile.streak,
		tutorial = profile.tutorial,
		rebirths = profile.rebirths or 0,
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
