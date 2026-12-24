-- Steal a Fish server entry point: loads services and routes client requests.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)

-- Build the map first (no-op if Workspace.Map was already built and saved in the place).
require(script.Map).build()
require(script.Map.Plaza).ensure(workspace:WaitForChild("Map")) -- Shell Square at spawn (mini-games chat)
require(script.Map.VipCabana).ensure(workspace.Map) -- VIP pass hangout by Shell Square (store chat)
require(script.Map.SpinWheelProp).ensure(workspace.Map) -- the Daily Spin wheel on the sand by the arch
require(script.SkyClock) -- the day cycle's clock (shared/Look, client/Sky)
-- boardwalk, beach spots, sea set pieces, lighthouse: after the wheel (it is routed round it); it yields
task.spawn(function()
	require(script.Map.Dressing).ensure(workspace.Map)
end)

local DataService = require(script.DataService)
local Net = require(script.Net)
local ClamService = require(script.ClamService)
local PlotService = require(script.PlotService)
local SpeedService = require(script.SpeedService)
local Format = require(ReplicatedStorage.Shared.Format)
local WorldService = require(script.WorldService)
local MiniGameService = require(script.MiniGameService)
local LobbyService = require(script.LobbyService) -- Shell Square boards, top-thief hat, Daily Chest
local DecorService = require(script.DecorService)
local TankSkinService = require(script.TankSkinService) -- Big Tank skins (skins chat)
local StoreService = require(script.StoreService) -- Robux store: passes + products (store chat)
local SeashellService = require(script.SeashellService) -- rare Seashell pickups in the sea
local BoatService = require(script.BoatService) -- boats, claw grabs, boat skins (boats chat)
local PerkService = require(script.PerkService) -- fish perks (perks chat)
require(script.TankTierService) -- Big Tank look tiers + upgrade pad (tank tiers chat)
local CaptainService = require(script.CaptainService) -- creature boat parts + captain outfits (shared/CaptainKit)
local BuildService = require(script.BuildService) -- tycoon base: buy pads + pieces (shared/BuildPath)
local SpinService = require(script.SpinService) -- Daily Spin wheel (shared/DailySpin)
local RunService = game:GetService("RunService")

local lastRequest: { [Player]: number } = {}

local handlers = {}

function handlers.Equip(player: Player, key: any)
	if type(key) == "string" then
		PlotService.toggleEquip(player, key)
		PerkService.update(player) -- followed fish changed: perks + speed now
	end
end

function handlers.Sell(player: Player, key: any)
	if type(key) == "string" then
		PlotService.sell(player, key)
	end
end

function handlers.SellAllCommon(player: Player)
	PlotService.sellWhere(player, function(f)
		local spec = Config.FishByName[f.name]
		return spec ~= nil and spec.rarity == "Common" and f.mutation == "Normal"
	end)
end

-- Sells every unlocked, unfollowed fish below `rarity` (e.g. "Rare" sells Commons + Uncommons).
function handlers.SellBelow(player: Player, rarity: any)
	if type(rarity) ~= "string" or not Config.Rarities[rarity] then
		return
	end
	local cap = Config.rarityIndex(rarity)
	PlotService.sellWhere(player, function(f)
		local spec = Config.FishByName[f.name]
		return spec ~= nil and Config.rarityIndex(spec.rarity) < cap
	end)
end

function handlers.LockFish(player: Player, id: any)
	if type(id) == "string" then
		PlotService.toggleLock(player, id)
	end
end

function handlers.SellInventory(player: Player)
	PlotService.sellWhere(player, function(f)
		return f.where == "inv"
	end)
end

function handlers.MoveFish(player: Player, id: any)
	if type(id) == "string" then
		PlotService.moveFish(player, id)
	end
end

function handlers.Upgrade(player: Player, what: any)
	if what == "tank" or what == "inv" then
		PlotService.upgrade(player, what)
	end
end

-- Seashells on a hatching egg: (hatchery number, "speed" | "now", price the player confirmed)
function handlers.HatchSkip(player: Player, n: any, action: any, maxCost: any)
	if type(n) == "number" and n >= 1 and n <= Config.HATCHERY_SPOTS and n % 1 == 0 and type(action) == "string" then
		PlotService.hatchSkip(player, n, action, if type(maxCost) == "number" then maxCost else nil)
	end
end

function handlers.UpgradeHatchery(player: Player)
	PlotService.upgradeHatchery(player)
end

function handlers.BuyTank(player: Player)
	PlotService.buyTank(player)
end

function handlers.UpgradeTreadmill(player: Player)
	SpeedService.upgradeTreadmill(player)
end

-- the on-screen keybind list: shown or hidden (client Keybinds.luau)
function handlers.Keybinds(player: Player, on: any)
	local profile = DataService.get(player)
	if profile and type(on) == "boolean" then
		profile.keybinds = on
		Net.dirty(player)
	end
end

-- sound and effects settings (client Settings): music / sfx = volume 0..1, calm = true / false
function handlers.Setting(player: Player, name: any, value: any)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	profile.settings = profile.settings or {}
	if (name == "music" or name == "sfx") and type(value) == "number" and value == value then
		profile.settings[name] = math.clamp(value, 0, 1)
	elseif name == "calm" and type(value) == "boolean" then
		profile.settings.calm = value
	else
		return
	end
	Net.dirty(player)
end

function handlers.DropClam(player: Player)
	ClamService.drop(player)
end

-- the HUD Daily Chest button (LobbyService keeps the 20-hour timer)
function handlers.DailyChest(player: Player)
	LobbyService.claimDaily(player)
end

-- the Daily Spin wheel: the server checks for a free or bonus spin, rolls and grants
function handlers.Spin(player: Player)
	SpinService.spin(player)
end

function handlers.MiniGames(player: Player)
	if not ClamService.getCarry(player) then
		BoatService.remove(player) -- step off your boat before teleporting
	end
	MiniGameService.goToIsland(player) -- refuses, with a message, while you carry an egg
end

function handlers.Home(player: Player)
	if ClamService.getCarry(player) and (ClamService.getCarry(player) :: any).chased then
		Net.notify(player, "You can't teleport while being chased!", Color3.fromRGB(255, 90, 90))
		return
	end
	local onBoat = BoatService.get(player) ~= nil
	BoatService.remove(player)
	if onBoat then
		-- the client still simulates the seated character for a moment after the boat goes;
		-- teleporting at once gets snapped straight back to the sea
		task.wait(0.25)
	end
	PlotService.teleportHome(player)
end

function handlers.BuyPotion(player: Player, id: any)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	for _, item in Config.GemShop do
		if item.id == id then
			-- potions take earned gems only (Robux gems are for cosmetics; see Net.spendGems)
			if not Net.spendGems(profile, item.price, false) then
				local msg = if profile.gems >= item.price then "Potions need earned Seashells (bought Seashells are for decor, skins and hatching)" else "You need " .. item.price .. " Seashells"
				Net.notify(player, msg, Color3.fromRGB(255, 90, 90))
				return
			end
			local now = os.time()
			profile.potions[id] = math.max(profile.potions[id] or 0, now) + item.duration
			Net.notify(player, item.name .. " activated!", Color3.fromRGB(200, 140, 255))
			Net.dirty(player)
			return
		end
	end
end

function handlers.Rebirth(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local cost = Config.rebirthCost(profile.rebirths or 0)
	if profile.cash < cost then
		Net.notify(player, "You need " .. Format.cash(cost) .. " to rebirth", Color3.fromRGB(255, 90, 90))
		return
	end
	if ClamService.getCarry(player) then
		Net.notify(player, "Put your egg down before rebirthing!", Color3.fromRGB(255, 200, 80))
		return
	end
	profile.rebirths = (profile.rebirths or 0) + 1
	profile.cash = Config.START_CASH
	profile.pending = 0
	profile.speed = 0
	profile.treadmill = 1
	SpeedService.refresh(player)
	SpeedService.updateBoard(player)
	local r = profile.rebirths
	Net.notifyAll(player.DisplayName .. " reached Rebirth " .. r .. "!", Color3.fromRGB(255, 220, 90), "global")
	Net.notify(player, string.format("REBIRTH %d!  x%.1f cash, x%.2f Speed gains", r, Config.rebirthIncomeMult(r), Config.rebirthSpeedMult(r)), Color3.fromRGB(255, 220, 90), "banner")
	for _, w in Config.Worlds do
		if w.rebirths == r then
			task.delay(1.5, function()
				Net.notify(player, "New world unlocked: " .. w.name .. "! Find its portal on the beach.", w.color, "big")
			end)
		end
	end
	Net.dirty(player)
end

-- Studio-only testing helpers (ignored in a published game)
function handlers.Debug(player: Player, what: any, arg: any)
	if not RunService:IsStudio() then
		return
	end
	local profile = DataService.get(player)
	if not profile then
		return
	end
	if what == "cash" then
		profile.cash += tonumber(arg) or 10000000
	elseif what == "gems" then
		profile.gems += tonumber(arg) or 1000
	elseif what == "shell" then
		-- arg = zone index: a Seashell pickup next to you
		local hrp = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		SeashellService.debugSpawn(tonumber(arg) or 1, hrp and hrp.Position)
	elseif what == "hatchTier" then
		profile.hatchTier = math.clamp(tonumber(arg) or 1, 1, Config.Hatchery.MAX_TIER)
		PlotService.renderAll(player)
	elseif what == "build" then
		BuildService.debugSet(player, tonumber(arg) or 0) -- arg = how many build path pieces to own
	elseif what == "escapes" then
		profile.escapes = tonumber(arg) or 50
	elseif what == "kit" then
		CaptainService.debugUnlockAll(player)
	elseif what == "spin" then
		SpinService.debugReset(player, arg) -- arg = slice 1-10 to land on, "gold", "miss" or "bonus"
	elseif what == "speed" then
		profile.speed += tonumber(arg) or 1000000
		SpeedService.refresh(player)
	elseif what == "world" then
		WorldService.travel(player, tonumber(arg) or 1)
	elseif what == "minigame" then
		MiniGameService.debugStart(player, arg) -- arg = "Dodge" | "Pearl" | "Treasure" | "Tiles" | "Race"
	elseif what == "tank" and type(arg) == "table" then
		-- arg = { n, "fish", fishName } or { n, "clam", rarity }
		local n = tonumber(arg[1]) or 1
		profile.tanks = math.max(profile.tanks, n)
		if arg[2] == "clam" then
			-- arg[5] = zone index (Config.Biomes) for zone hatch times
			local biome = tonumber(arg[5])
			profile.tankContent[tostring(n)] = { kind = "clam", rarity = arg[3], variant = "Normal", placedAt = os.time() - (tonumber(arg[4]) or 0), world = if biome then Config.Biomes[biome].world else 1, biome = biome }
		elseif arg[2] == "fish" then
			Net.addFish(profile, arg[3], arg[4] or "Normal")
		else
			profile.tankContent[tostring(n)] = nil
		end
		PlotService.renderAll(player)
	elseif what == "decor" then
		DecorService.grantAll(player, tonumber(arg))
	elseif what == "decorRebuild" then
		DecorService.render(player) -- the same rebuild that runs when you join
	elseif what == "skins" then
		TankSkinService.grantAll(player)
	elseif what == "pass" then
		StoreService.debugPass(player, arg, true) -- arg = pass key, e.g. "VIP"
	elseif what == "unpass" then
		StoreService.debugPass(player, arg, false)
	elseif what == "product" then
		StoreService.debugProduct(player, arg) -- arg = product key, e.g. "Gems150"
	elseif what == "roll" then
		-- arg = fish name: plays the hatch reveal for that fish (perks chat testing)
		-- (or arg = { fish name, quality } for a special quality, e.g. { "Clownfish", "Rainbow" })
		local mut = if type(arg) == "table" and type(arg[2]) == "string" then arg[2] else "Normal"
		local spec = Config.FishByName[tostring(if type(arg) == "table" then arg[1] else arg)]
		if spec then
			Net.Roll:FireClient(player, { fish = spec.name, rarity = spec.rarity, chance = Config.fishChance(spec.rarity, spec.name), mutation = mut, mutationOdds = Config.mutation(mut).odds or 1, luck = 1, clam = spec.rarity, clamWorld = spec.world or 1, isNew = false, income = spec.income })
		end
	elseif what == "steal" then
		-- steals the egg nearest the player (or arg = world position table) and starts a real chase
		local hrp = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if hrp then
			local spot, eggPos = ClamService.findGrabbable(hrp.Position, tonumber(arg) or 4000)
			if spot and eggPos then
				hrp.CFrame = CFrame.new(eggPos + Vector3.new(0, 3, 0))
				ClamService.trySteal(player, spot)
			end
		end
	elseif what == "trophy" then
		TankSkinService.grantTrophy(player, tostring(arg)) -- arg = boss name, e.g. "Captain Clamjaw"
	end
	Net.dirty(player)
end

-- Base decorating: ("place", id, zone, x, z, rot) | ("move", key, x, z, rot) | ("store", key)
function handlers.Decor(player: Player, action: any, ...)
	DecorService.request(player, action, ...)
end

-- Decor Shop: buy one item into your Decor storage
function handlers.DecorBuy(player: Player, id: any)
	DecorService.buy(player, id)
end

-- Boats: drop the claw on the egg under your boat
function handlers.Grab(player: Player)
	BoatService.grab(player)
end

-- Boat skins: ("buy", id) | ("equip", id); buying one you own just puts it on
function handlers.BoatSkin(player: Player, action: any, id: any)
	BoatService.skin(player, action, id)
end

-- Creature boat parts + outfits: ("wear", id) | ("off", id)
function handlers.Captain(player: Player, action: any, id: any)
	CaptainService.request(player, action, id)
end

-- Big Tank skins: ("buy", id) | ("equip", id)
function handlers.TankSkin(player: Player, action: any, id: any)
	if action == "buy" then
		TankSkinService.buy(player, id)
	elseif action == "equip" then
		TankSkinService.equip(player, id)
	elseif action == "fishTheme" then
		TankSkinService.setFishTheme(player, id) -- id = true/false
	end
end

-- Robux store: ("pass" | "product", key) shows Roblox's purchase prompt (store chat)
function handlers.StorePrompt(player: Player, kind: any, key: any)
	StoreService.prompt(player, kind, key)
end

function handlers.Emote(player: Player, name: any)
	StoreService.emote(player, name)
end

function handlers.Radio(player: Player, index: any)
	StoreService.radio(player, index)
end

function handlers.Sync(player: Player)
	Net.dirty(player)
end

Net.Request.OnServerEvent:Connect(function(player, action, ...)
	local now = os.clock()
	if now - (lastRequest[player] or 0) < 0.15 then
		return
	end
	lastRequest[player] = now
	local handler = type(action) == "string" and handlers[action]
	if handler then
		handler(player, ...)
	end
end)

game:GetService("Players").PlayerRemoving:Connect(function(player)
	lastRequest[player] = nil
end)

print("[Steal a Fish] server ready")
