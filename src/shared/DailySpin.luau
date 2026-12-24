-- Daily Spin: the one shared source for the prize wheel. The server (server/SpinService) rolls from
-- these tables and the client (client/SpinWheel) draws the same tables, so the odds players see are
-- always the real ones. Free only: spins are never sold.
--   * one FREE spin per UTC day; days in a row build a streak
--   * day 7 of the streak turns the free spin into a GOLDEN spin (the `golden` column)
--   * bonus spins (normal wheel): play 15 minutes today, bring an egg home today
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)

local DailySpin = {}

local rgb = Color3.fromRGB

DailySpin.DAY = 86400
DailySpin.STREAK_DAYS = 7 -- the golden spin comes on this day of the streak
DailySpin.PLAY_SECONDS = 15 * 60 -- time in the game today for the first bonus spin
DailySpin.MAX_BONUS = 4 -- bonus spins you can hold (two days' worth)
DailySpin.SPIN_SECONDS = 5.7 -- how long the client's wheel turns; the server holds its news back this long

-- Where the big wheel stands on the beach (server/Map/SpinWheelProp): the open sand just right of
-- the "STEAL A FISH" arch as you leave spawn. Its stand (9.4 studs round) just fits between the
-- plaza deck, the curved boardwalk (Map/Dressing), the base walk at x = 50 and that walk's torch,
-- so measure again before moving it.
DailySpin.WHEEL_POS = Vector3.new(34.5, 0, 43.5)
DailySpin.WHEEL_LOOK = Vector3.new(0, 0, 56) -- it faces the spawn pad

---------------------------------------------------------------------------
-- BALANCE. Ten slices, in order round the wheel (clockwise from the top). Each has a normal and a
-- golden version. weight = chance in percent (each column adds up to 100).
--   cash   : the bigger of `min` (x1 + rebirths, so a new player still gets something real) and
--            `minutes` of your income (so it stays worth it when you're rich)
--   shells : earned Seashells (a potion costs 120-150; the Daily Chest gives 25-150)
--   potion : `minutes` of a Config.GemShop potion, added on top of what's left
--   gift   : a Config.MiniGames gift chest (cash, Seashells or an egg), `count` of them
--   jackpot: cash as above + shells
-- For scale: 100 starting cash, hatchery tiers cost 1.5K / 12K / 90K / 600K, a Gold gift is 5
-- minutes of income. An average normal spin pays about 4 minutes of income in cash, a golden one 16.
---------------------------------------------------------------------------
DailySpin.SLICES = {
	{
		id = "jackpot", kind = "jackpot", icon = "👑", color = rgb(255, 196, 52),
		normal = { weight = 1, min = 30000, minutes = 90, shells = 150 },
		golden = { weight = 4, min = 60000, minutes = 180, shells = 300 },
	},
	{
		id = "cash", kind = "cash", icon = "💵", color = rgb(72, 190, 104),
		normal = { weight = 22, min = 1500, minutes = 5 },
		golden = { weight = 10, min = 8000, minutes = 15 },
	},
	{
		id = "shells", kind = "shells", icon = "🐚", color = rgb(255, 128, 122),
		normal = { weight = 18, shells = 30 },
		golden = { weight = 10, shells = 90 },
	},
	{
		id = "speed", kind = "potion", icon = "⚡", color = rgb(56, 160, 240), potion = "Speed", name = "Speed Potion", short = "SPEED",
		normal = { weight = 12, minutes = 10 },
		golden = { weight = 9, minutes = 20 },
	},
	{
		id = "bigCash", kind = "cash", icon = "💰", color = rgb(24, 150, 124),
		normal = { weight = 9, min = 6000, minutes = 15 },
		golden = { weight = 16, min = 25000, minutes = 45 },
	},
	{
		id = "gift", kind = "gift", icon = "🎁", color = rgb(150, 168, 200),
		normal = { weight = 14, tier = "Silver", count = 1 },
		golden = { weight = 18, tier = "Gold", count = 1 },
	},
	{
		id = "luck", kind = "potion", icon = "🍀", color = rgb(150, 98, 236), potion = "Luck", name = "Luck Potion", short = "LUCK",
		normal = { weight = 9, minutes = 10 },
		golden = { weight = 10, minutes = 20 },
	},
	{
		id = "bigShells", kind = "shells", icon = "🐚", color = rgb(238, 82, 128),
		normal = { weight = 5, shells = 90 },
		golden = { weight = 12, shells = 220 },
	},
	{
		id = "hatch", kind = "potion", icon = "🥚", color = rgb(32, 178, 196), potion = "HatchRush", name = "Hatch Rush", short = "HATCH",
		normal = { weight = 7, minutes = 10 },
		golden = { weight = 6, minutes = 20 },
	},
	{
		id = "bigGift", kind = "gift", icon = "🎁", color = rgb(255, 146, 48),
		normal = { weight = 3, tier = "Gold", count = 1 },
		golden = { weight = 5, tier = "Gold", count = 2 },
	},
}
DailySpin.STEP = 360 / #DailySpin.SLICES -- degrees per slice

function DailySpin.odds(index: number, golden: boolean): number
	local s = DailySpin.SLICES[index]
	return if golden then s.golden.weight else s.normal.weight
end

-- Picks a slice. `r` = a random number from 0 up to (not including) 1.
function DailySpin.pick(golden: boolean, r: number): number
	local total = 0
	for i in DailySpin.SLICES do
		total += DailySpin.odds(i, golden)
	end
	local left = r * total
	for i in DailySpin.SLICES do
		left -= DailySpin.odds(i, golden)
		if left < 0 then
			return i
		end
	end
	return 2
end

function DailySpin.cash(prize: any, income: number, rebirths: number): number
	return math.floor(math.max(prize.min * (1 + rebirths), income * prize.minutes * 60))
end

-- What a slice is worth for this player: { slice, prize, amount, short (on the wheel), name (list, prize card) }
function DailySpin.describe(index: number, golden: boolean, income: number, rebirths: number): any
	local s = DailySpin.SLICES[index]
	local prize = if golden then s.golden else s.normal
	local d = { slice = s, prize = prize, amount = 0, short = "", name = "" }
	if s.kind == "cash" then
		d.amount = DailySpin.cash(prize, income, rebirths)
		d.short = Format.cash(d.amount)
		d.name = d.short
	elseif s.kind == "shells" then
		d.amount = prize.shells
		d.short = tostring(prize.shells)
		d.name = prize.shells .. " Seashells"
	elseif s.kind == "potion" then
		d.amount = prize.minutes * 60
		d.short = s.short
		d.name = s.name .. " " .. prize.minutes .. "m"
	elseif s.kind == "gift" then
		d.amount = prize.count
		d.short = string.upper(prize.tier) .. (if prize.count > 1 then " x" .. prize.count else "")
		d.name = prize.tier .. (if prize.count > 1 then " Gifts x" .. prize.count else " Gift")
	else
		d.amount = DailySpin.cash(prize, income, rebirths)
		d.short = "JACKPOT"
		d.name = Format.cash(d.amount) .. " + " .. prize.shells .. " Seashells"
	end
	return d
end

---------------------------------------------------------------------------
-- profile.spin = {
--   day = UTC day number of the last free spin, streak = days in a row up to then,
--   today = the day the counters below belong to, play = seconds played that day,
--   gotPlay / gotEgg = that day's bonus spins given, esc = profile.escapes when the day began,
--   bonus = bonus spins waiting }
-- Every field may be missing (new player, old save).
---------------------------------------------------------------------------
function DailySpin.dayOf(now: number): number
	return math.floor(now / DailySpin.DAY)
end

function DailySpin.freeReady(spin: any, now: number): boolean
	return DailySpin.dayOf(now) > (spin.day or 0)
end

-- days in a row that still count (0 once a whole day was missed)
function DailySpin.streakOf(spin: any, now: number): number
	if (spin.day or 0) >= DailySpin.dayOf(now) - 1 then
		return spin.streak or 0
	end
	return 0
end

-- which day of the 7 a streak of n days is on (1..7; 0 for no streak)
function DailySpin.cycleDay(streak: number): number
	return if streak <= 0 then 0 else (streak - 1) % DailySpin.STREAK_DAYS + 1
end

-- The part of the state snapshot the client draws (state.spin).
function DailySpin.view(profile: any, now: number): any
	local spin = profile.spin or {}
	local today = DailySpin.dayOf(now)
	local streak = DailySpin.streakOf(spin, now)
	local free = DailySpin.freeReady(spin, now)
	local same = spin.today == today -- the counters are today's
	return {
		free = free,
		golden = free and DailySpin.cycleDay(streak + 1) == DailySpin.STREAK_DAYS,
		bonus = spin.bonus or 0,
		streak = streak,
		lost = if streak == 0 then (spin.streak or 0) else 0, -- the streak a missed day ended
		play = if same then math.floor(spin.play or 0) else 0,
		gotPlay = same and spin.gotPlay == true,
		gotEgg = same and spin.gotEgg == true,
		nextAt = (today + 1) * DailySpin.DAY, -- when the next free spin comes
	}
end

function DailySpin.potion(id: string): any
	for _, item in Config.GemShop do
		if item.id == id then
			return item
		end
	end
	return nil
end

return DailySpin
