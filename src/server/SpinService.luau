-- Daily Spin (server): keeps the day, streak and bonus spins in profile.spin, rolls the wheel and
-- hands out the prize. The client only asks for a spin and draws the result (client/SpinWheel).
-- Odds, prizes and the save layout live in shared/DailySpin. The clock is always the server's (UTC).
--
-- A spin is used up and its prize added in one go, with no yield in between, on the same profile
-- table. So spamming or doubled requests can never spend one spin twice, and a save always holds
-- both the used spin and its prize (leaving in the middle of the animation loses nothing).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local DailySpin = require(ReplicatedStorage.Shared.DailySpin)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local Gifts = require(script.Parent.MiniGameService.Gifts)

local SpinService = {}

local TICK = 5 -- seconds between playtime / midnight / egg checks
local COOLDOWN = 3 -- seconds between two spins (the wheel's animation is longer than this)
local GOLD = Color3.fromRGB(255, 215, 90)

local rng = Random.new()
local lastSpin: { [Player]: number } = {}
local forced: { [Player]: number } = {} -- Studio Debug: the slice the next spin lands on

-- server -> client: the result of a spin ({ index, golden, free, streak, ... }) or { error = text }
local remote = Instance.new("RemoteEvent")
remote.Name = "Spin"
remote.Parent = ReplicatedStorage:WaitForChild("Remotes")

-- The player's spin data, with the daily counters started fresh when a new day has begun.
-- Second result: true when that just happened.
local function today(profile): (any, boolean)
	local spin = profile.spin
	if type(spin) ~= "table" then
		spin = {}
		profile.spin = spin
	end
	local day = DailySpin.dayOf(os.time())
	if day <= (spin.today or 0) then
		return spin, false
	end
	spin.today = day
	spin.play = 0
	spin.gotPlay = false
	spin.gotEgg = false
	spin.esc = profile.escapes or 0
	return spin, true
end

local function earn(player: Player, spin, flag: string, text: string)
	if spin[flag] or (spin.bonus or 0) >= DailySpin.MAX_BONUS then
		return -- (with a full pouch it waits until you've used a spin)
	end
	spin[flag] = true
	spin.bonus = (spin.bonus or 0) + 1
	Net.notify(player, text, GOLD, "big")
	Net.dirty(player)
end

local function check(player: Player, profile, dt: number)
	local spin, newDay = today(profile)
	spin.play = (spin.play or 0) + dt
	if newDay then
		Net.dirty(player) -- the wheel lights up again at midnight
	end
	if spin.play >= DailySpin.PLAY_SECONDS then
		earn(player, spin, "gotPlay", "You earned a BONUS SPIN for playing today!")
	end
	if (profile.escapes or 0) > (spin.esc or 0) then
		earn(player, spin, "gotEgg", "First egg home today: BONUS SPIN!")
	end
end

DataService.onLoaded(function(player, profile)
	check(player, profile, 0)
end)

task.spawn(function()
	local last = os.clock()
	while true do
		task.wait(TICK)
		local now = os.clock()
		local dt = now - last
		last = now
		for _, player in Players:GetPlayers() do
			local profile = DataService.get(player)
			if profile then
				local ok, err = pcall(check, player, profile, dt)
				if not ok then
					warn("[SpinService] check:", err)
				end
			end
		end
	end
end)

-- Adds the prize to the profile right away. Returns the gifts to unwrap (gift slices only).
local function grant(player: Player, profile, d): { any }?
	local kind = d.slice.kind
	if kind == "cash" then
		profile.cash += d.amount
	elseif kind == "shells" then
		profile.gems += d.amount -- earned Seashells: gemsBought stays the same, so they buy potions too
	elseif kind == "potion" then
		local id = d.slice.potion
		profile.potions[id] = math.max(profile.potions[id] or 0, os.time()) + d.amount
	elseif kind == "jackpot" then
		profile.cash += d.amount
		profile.gems += d.prize.shells
	elseif kind == "gift" then
		local gifts = {}
		for _ = 1, d.amount do
			local g = Gifts.grant(player, d.prize.tier, true) -- shown when the wheel has stopped
			if g then
				table.insert(gifts, g)
			end
		end
		return gifts
	end
	return nil
end

function SpinService.spin(player: Player)
	local profile = DataService.get(player)
	if not profile then
		remote:FireClient(player, { error = "Still loading your save. Try again in a moment!" })
		return
	end
	if os.clock() - (lastSpin[player] or -COOLDOWN) < COOLDOWN then
		-- (after a doubled press the client already has the real answer and ignores this)
		remote:FireClient(player, { error = "The wheel is still turning. One moment!" })
		return
	end
	local now = os.time()
	local spin = today(profile)
	local free = DailySpin.freeReady(spin, now)
	if not free and (spin.bonus or 0) < 1 then
		remote:FireClient(player, { error = "No spins left. Come back tomorrow!" })
		Net.dirty(player)
		return
	end
	lastSpin[player] = os.clock()

	-- 1) use up the spin
	local golden = false
	if free then
		local streak = DailySpin.streakOf(spin, now) + 1 -- a missed day starts again at 1
		spin.streak = streak
		spin.day = DailySpin.dayOf(now)
		golden = DailySpin.cycleDay(streak) == DailySpin.STREAK_DAYS
	else
		spin.bonus -= 1
	end

	-- 2) roll, 3) grant
	local index = forced[player] or DailySpin.pick(golden, rng:NextNumber())
	forced[player] = nil
	local d = DailySpin.describe(index, golden, Net.totalIncome(profile), profile.rebirths or 0)
	local ok, gifts = pcall(grant, player, profile, d)
	if not ok then
		-- (a gift couldn't be made: never leave a spin empty-handed)
		warn("[SpinService] grant:", gifts)
		profile.gems += 60
		gifts = nil
		Net.notify(player, "Your gift got lost at sea. Here are 60 Seashells!", GOLD)
	end

	remote:FireClient(player, {
		index = index,
		golden = golden,
		free = free,
		streak = spin.streak or 0,
		amount = d.amount,
		name = d.name,
		short = d.short,
	})

	-- everything that would give the result away waits until the wheel has stopped (the client also
	-- asks for a Sync the moment it lands)
	task.delay(DailySpin.SPIN_SECONDS + 1, function()
		if not player.Parent then
			return
		end
		Net.dirty(player)
		if d.slice.kind == "jackpot" then
			Net.notifyAll(player.DisplayName .. " hit the JACKPOT on the Daily Spin!", GOLD, "global")
		end
		if gifts and #gifts > 0 then
			task.wait(1.6) -- the prize card has its moment, then the chest opens on top of it
			if player.Parent then
				Net.MiniGame:FireClient(player, "gift", { gifts = gifts, tier = d.prize.tier })
				local p = DataService.get(player)
				if p then
					player:SetAttribute("GiftEggs", if p.giftEggs then #p.giftEggs else 0)
				end
			end
		end
	end)
end

-- Studio only (handlers.Debug "spin"): today's free spin and both bonus goals are ready again.
-- arg = 1..10: the next spin lands on that slice; "gold": the next free spin is the golden one;
-- "miss": as if you missed a few days; "bonus": one more bonus spin.
function SpinService.debugReset(player: Player, arg: any)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local spin = today(profile)
	local day = DailySpin.dayOf(os.time())
	lastSpin[player] = nil
	if arg == "bonus" then
		spin.bonus = math.min((spin.bonus or 0) + 1, DailySpin.MAX_BONUS)
		Net.dirty(player)
		return
	end
	spin.day = day - 1
	spin.play = 0
	spin.gotPlay = false
	spin.gotEgg = false
	spin.esc = profile.escapes or 0
	if arg == "gold" then
		spin.streak = DailySpin.STREAK_DAYS - 1
	elseif arg == "miss" then
		spin.day = day - 3
		spin.streak = math.max(spin.streak or 0, 4)
	end
	local n = tonumber(arg)
	forced[player] = if n and DailySpin.SLICES[n] then n else nil
	Net.dirty(player)
end

Players.PlayerRemoving:Connect(function(player)
	lastSpin[player] = nil
	forced[player] = nil
end)

return SpinService
