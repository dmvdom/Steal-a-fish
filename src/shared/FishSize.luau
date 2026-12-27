--!strict
-- Fish sizes. Every fish that hatches gets a `size`: a ratio, 1 = normal for its kind. Fish from
-- before this have none, which counts as 1. The server rolls it (PlotService) and saves it on the
-- fish; bigger tiers earn more. Weights are only for show: a kind's normal weight x the ratio.
-- How long and heavy a normal one of each kind is stands in FishLengths.
local Config = require(script.Parent.Config)
local FishLengths = require(script.Parent.FishLengths)

local rgb = Color3.fromRGB

local FishSize = {}

export type Tier = {
	index: number, -- 0..5
	name: string,
	shout: string?, -- the big word in the reveal (none for Regular)
	min: number, -- ratios from min up to (not including) max
	max: number,
	mult: number, -- income x this
	odds: number, -- "1 in N" to roll this tier OR better (exact, see FishSize.roll)
	top: Color3, -- its gradient
	bottom: Color3,
}

-- The only place the size odds are written: the roll, the reveal and the Egg Odds Wall read them here.
FishSize.Tiers = {
	{ index = 0, name = "Regular", min = 0.5, max = 1.5, mult = 1, odds = 1, top = rgb(255, 255, 255), bottom = rgb(200, 220, 235) },
	{ index = 1, name = "Big", shout = "BIG", min = 1.5, max = 3, mult = 1.25, odds = 4, top = rgb(255, 232, 80), bottom = rgb(255, 150, 30) },
	{ index = 2, name = "Huge", shout = "HUGE", min = 3, max = 6, mult = 1.6, odds = 15, top = rgb(255, 170, 40), bottom = rgb(255, 60, 50) },
	{ index = 3, name = "Giant", shout = "GIANT", min = 6, max = 12, mult = 2.2, odds = 75, top = rgb(90, 255, 235), bottom = rgb(40, 110, 255) },
	{ index = 4, name = "Titanic", shout = "TITANIC", min = 12, max = 30, mult = 3.5, odds = 500, top = rgb(170, 100, 255), bottom = rgb(255, 110, 210) },
	{ index = 5, name = "World-Eater", shout = "WORLD-EATER", min = 30, max = 60, mult = 6, odds = 5000, top = rgb(255, 220, 70), bottom = rgb(255, 50, 30) },
} :: { Tier }

FishSize.MIN = FishSize.Tiers[1].min
FishSize.MAX = FishSize.Tiers[#FishSize.Tiers].max

-- A saved or typed size made safe: a number inside MIN..MAX, or nil when it isn't one.
function FishSize.clean(value: any): number?
	if type(value) ~= "number" or value ~= value or math.abs(value) == math.huge then
		return nil
	end
	return math.clamp(value, FishSize.MIN, FishSize.MAX)
end

-- One throw decides the tier, tried from the top down, so "1 in N or better" is exactly true.
-- Inside a tier the small end is the likely one.
function FishSize.roll(rng: Random): number
	local throw = rng:NextNumber()
	local tier = FishSize.Tiers[1]
	for i = #FishSize.Tiers, 2, -1 do
		if throw < 1 / FishSize.Tiers[i].odds then
			tier = FishSize.Tiers[i]
			break
		end
	end
	local lean = if tier.index == 0 then 1.3 else 2
	local ratio = tier.min + (tier.max - tier.min) * rng:NextNumber() ^ lean
	-- 2 decimals, and rounding never lifts it into the next tier
	return math.clamp(math.floor(ratio * 100 + 0.5) / 100, tier.min, tier.max - 0.01)
end

function FishSize.tier(ratio: number?): Tier
	local r = ratio or 1
	for i = #FishSize.Tiers, 2, -1 do
		if r >= FishSize.Tiers[i].min then
			return FishSize.Tiers[i]
		end
	end
	return FishSize.Tiers[1]
end

---------------------------------------------------------------------------
-- Weight and length in real units (only words on cards: nothing of this is saved)
---------------------------------------------------------------------------
type Measures = { number } -- { studs in the tank, metres, kg } of a normal one
-- for a kind that isn't in FishLengths
local FALLBACK: { [string]: Measures } = {
	Common = { 2.1, 0.25, 0.3 },
	Uncommon = { 2.7, 0.5, 2 },
	Rare = { 3.6, 0.95, 16 },
	Epic = { 4.5, 1.7, 100 },
	Legendary = { 5.4, 2.9, 460 },
	Mythic = { 6.5, 5, 2000 },
	Secret = { 7.5, 7.5, 7000 },
}

local function measures(fishName: string): Measures
	local known = FishLengths[fishName]
	if known then
		return known
	end
	local spec = Config.FishByName[fishName] :: any
	return FALLBACK[if spec then spec.rarity else "Common"] or FALLBACK.Common
end

-- Normal weight of a kind.
function FishSize.baseKg(fishName: string): number
	return measures(fishName)[3]
end

function FishSize.kg(fishName: string, ratio: number?): number
	return math.floor(FishSize.baseKg(fishName) * (ratio or 1) * 1000 + 0.5) / 1000
end

-- Twice as heavy = the cube root of 2 as long.
function FishSize.metres(fishName: string, ratio: number?): number
	return measures(fishName)[2] * (ratio or 1) ^ (1 / 3)
end

-- "12 g", "0.4 kg", "32 kg", "12,000 kg"
function FishSize.text(kg: number): string
	if kg < 0.0995 then
		return string.format("%.0f g", math.max(kg * 1000, 1))
	elseif kg < 9.95 then
		return string.format("%.1f kg", kg)
	end
	local s = string.format("%.0f", kg)
	local n
	repeat
		s, n = string.gsub(s, "^(%d+)(%d%d%d)", "%1,%2")
	until n == 0
	return s .. " kg"
end

-- "9 cm", "2.4 m", "14 m"
function FishSize.lengthText(metres: number): string
	if metres < 0.995 then
		return string.format("%.0f cm", math.max(metres * 100, 1))
	elseif metres < 9.95 then
		return string.format("%.1f m", metres)
	end
	return string.format("%.0f m", metres)
end

---------------------------------------------------------------------------
-- How big it is drawn
---------------------------------------------------------------------------
-- 0 for a normal one up to 1 for the biggest World-Eater. Every size tier starts with a jump, so you
-- see the tier; inside a tier it only grows a little.
local INSIDE = 0.25
local STEPS = #FishSize.Tiers - 1 + INSIDE
local function growth(ratio: number): number
	local tier = FishSize.tier(ratio)
	local from = math.max(tier.min, 1)
	local share = math.clamp(math.log(ratio / from) / math.log(tier.max / from), 0, 1)
	return (tier.index + INSIDE * share) / STEPS
end

local GROW = 6.5 -- the biggest one is up to this many times as long as a normal one

-- In the Big Tank: longest side in studs. `most` = the longest that fits (FishSize.roomFor). A small kind
-- grows up to GROW times; a big one has less room, so its tiers share what there is and still all differ.
function FishSize.tankStuds(fishName: string, ratio: number?, most: number?): number
	local r = math.clamp(ratio or 1, FishSize.MIN, FishSize.MAX)
	local limit = most or 12
	local normal = math.min(measures(fishName)[1], limit)
	if r < 1 then
		return normal * r ^ (1 / 3) -- babies
	end
	return normal * math.min(limit / normal, GROW) ^ growth(r)
end

-- The longest a fish with this box can be in this water. `wide` = its limbs or wings reach out to the sides
-- (rays, turtles); `face` = it always looks out through the glass (jellies, octopuses, crabs). A long fish may be
-- longer than the tank is deep: it is folded a little while it turns round (BigTankView).
function FishSize.roomFor(box: Vector3, water: Vector3, wide: boolean?, face: boolean?): number
	local long = math.max(box.X, box.Y, box.Z, 0.01)
	local deep = water.Z / 2 - 0.45
	local tall = math.max(box.Y / long / 2, if wide or face then 0.4 else 0)
	local most = math.min(water.X * 0.46, water.Y * 0.4 / math.max(tall, 0.01))
	if face then
		return math.min(most, deep / math.max(box.Z / long / 2 + 0.17 * box.X / long, 0.1))
	elseif wide then
		return math.min(most, deep * 1.15 / math.max(box.X / long / 2, 0.52))
	end
	return math.min(most, deep / math.max(box.X / long / 2, 0.29))
end

-- Beside its owner: longest side in studs, never so long that it swims into them.
function FishSize.followStuds(fishName: string, ratio: number?): number
	return 5 * (1 - math.exp(-(FishSize.tankStuds(fishName, ratio) + 0.7) / 6))
end

-- On cards: times the usual size.
function FishSize.look(ratio: number?): number
	return math.clamp((ratio or 1) ^ (1 / 3), 0.8, 1.7)
end

-- On cards: the same for the kind, so a krill looks small and a whale fills its frame.
function FishSize.kindLook(fishName: string): number
	return math.clamp((measures(fishName)[1] / 4) ^ 0.2, 0.8, 1.2)
end

-- In the hatch reveal: length in studs. A normal one is SHOW_MIN to SHOW_MAX long.
local SHOW_MIN, SHOW_MAX = 3.6, 14
function FishSize.showStuds(fishName: string, ratio: number?): number
	return math.clamp(2.9 * measures(fishName)[1] ^ 0.7, SHOW_MIN, SHOW_MAX) * (ratio or 1) ^ 0.5
end

return FishSize
