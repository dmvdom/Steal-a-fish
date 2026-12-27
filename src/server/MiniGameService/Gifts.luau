-- Random gifts handed out after a mini-game: cash, gems or an egg. The tier (Bronze / Silver /
-- Gold) comes from how well the player did; Config.MiniGames.gifts holds the odds, which are also
-- shown on the island's odds board. Gift eggs go straight into a free hatchery, or wait in
-- profile.giftEggs until one is free (press an empty hatchery to place it).
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ClamBuilder = require(ReplicatedStorage.Shared.ClamBuilder)
local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local DataService = require(script.Parent.Parent.DataService)
local Net = require(script.Parent.Parent.Net)
local PlotService = require(script.Parent.Parent.PlotService)

local MG = Config.MiniGames
local Gifts = {}

local rng = Random.new()

local function pick(weights: { [string]: number }): string
	local total = 0
	for _, w in weights do
		total += w
	end
	local r = rng:NextNumber(0, total)
	local last
	for k, w in weights do
		last = k
		r -= w
		if r <= 0 then
			return k
		end
	end
	return last
end

local function bestWorld(profile): number
	local best = 1
	for i, w in Config.Worlds do
		if w.rank > Config.Worlds[best].rank and Config.worldUnlocked(profile, i) then
			best = i
		end
	end
	return best
end

function Gifts.roll(profile, tier: string)
	local t = MG.gifts[tier] or MG.gifts.Bronze
	local kind = pick({ cash = t.cash, gems = t.gems, egg = t.egg })
	if kind == "cash" then
		local amount = math.max(t.minCash * (1 + (profile.rebirths or 0)), Net.totalIncome(profile) * t.cashSeconds)
		return { tier = tier, kind = "cash", amount = math.floor(amount) }
	elseif kind == "gems" then
		return { tier = tier, kind = "gems", amount = rng:NextInteger(t.gemsMin, t.gemsMax) }
	end
	local variant = "Normal"
	local v = rng:NextNumber()
	if tier == "Gold" then
		variant = if v < 0.02 then "Golden" elseif v < 0.1 then "Shiny" else "Normal"
	elseif tier == "Silver" then
		variant = if v < 0.05 then "Shiny" else "Normal"
	end
	return { tier = tier, kind = "egg", rarity = pick(t.eggs), variant = variant, world = bestWorld(profile) }
end

local function freeHatchery(profile): string?
	for n = 1, profile.tanks do
		local key = tostring(n)
		if not profile.tankContent[key] then
			return key
		end
	end
	return nil
end

-- Places the next waiting gift egg into a free hatchery. Returns true if one was placed.
function Gifts.placeWaiting(player: Player, profile): boolean
	local list = profile.giftEggs
	if not list or #list == 0 then
		return false
	end
	local key = freeHatchery(profile)
	if not key then
		return false
	end
	local egg = table.remove(list, 1)
	profile.tankContent[key] = { kind = "clam", rarity = egg.rarity, variant = egg.variant, world = egg.world, placedAt = os.time() }
	player:SetAttribute("GiftEggs", #list)
	PlotService.renderAll(player)
	return true
end

-- quiet = true: the caller sends the new state and the waiting-egg count itself, later
function Gifts.grant(player: Player, tier: string, quiet: boolean?)
	local profile = DataService.get(player)
	if not profile then
		return nil
	end
	local g = Gifts.roll(profile, tier)
	if g.kind == "cash" then
		profile.cash += g.amount
		g.text = "+" .. Format.cash(g.amount)
	elseif g.kind == "gems" then
		profile.gems += g.amount
		g.text = "+" .. g.amount .. " Seashells"
	else
		profile.giftEggs = profile.giftEggs or {}
		table.insert(profile.giftEggs, { rarity = g.rarity, variant = g.variant, world = g.world })
		local placed = Gifts.placeWaiting(player, profile)
		if not quiet then
			player:SetAttribute("GiftEggs", #profile.giftEggs)
		end
		local name = ClamBuilder.displayName(g.rarity, nil, g.world)
		local prefix = if g.variant ~= "Normal" then g.variant .. " " else ""
		g.text = prefix .. g.rarity .. " " .. name .. "!"
		g.where = if placed then "It's hatching at your base!" else "Hatcheries full: press an empty hatchery to place it"
	end
	if not quiet then
		Net.dirty(player)
	end
	return g
end

-- Text for the odds board.
function Gifts.oddsText(): string
	local lines = { "GIFT ODDS" }
	for _, tier in MG.tierOrder do
		local t = MG.gifts[tier]
		local total = t.cash + t.gems + t.egg
		local eggTotal = 0
		for _, w in t.eggs do
			eggTotal += w
		end
		local eggs = {}
		for _, r in Config.RarityOrder do
			if t.eggs[r] then
				table.insert(eggs, string.format("%s %d%%", r, math.floor(t.eggs[r] / eggTotal * 100 + 0.5)))
			end
		end
		local function pct(w: number): number
			return math.floor(w / total * 100 + 0.5)
		end
		table.insert(lines, string.format("%s: Cash %d%% / Seashells %d%% / Egg %d%%", string.upper(tier), pct(t.cash), pct(t.gems), pct(t.egg)))
		table.insert(lines, "   Egg: " .. table.concat(eggs, ", "))
	end
	table.insert(lines, "Featured game = 2 gifts!")
	table.insert(lines, "Boss fights: the tier goes by your weak-spot hits. All gifts are free.")
	return table.concat(lines, "\n")
end

return Gifts
