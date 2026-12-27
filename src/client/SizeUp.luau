-- "How big is it?": you hold the new fish over your head and it grows while the scale climbs. Every size
-- it reaches (BIG, HUGE, GIANT...) slams in and the fish swells in one burst; the camera is thrown back
-- until you, the stage and the beach are tiny under it. Then the card: name, weight, odds, income.
--   SizeUp.play(show, { afterScene, quick })   on the catch stage (client/CatchStage). Yields; it ends
--                                              when over or skipped and leaves closing to the caller.
--   SizeUp.small(parent, opts)                 the same climb on a flat screen (client/Roll uses it when
--                                              the stage can't open): only the counter, the caller draws
--                                              the fish. opts: data, quick, alive(), grow(times)
--   SizeUp.oddsText(data)                      "1 in 1,204,332": kind x quality x size
-- One tick draws everything from the table `s`; `climb` is the script and only changes values in it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishSize = require(Shared.FishSize)
local FishLook = require(Shared.FishLook)
local Format = require(Shared.Format)
local Impact = require(script.Parent.Impact)
local Music = require(script.Parent.Music)
local Sfx = require(script.Parent.Sfx)
local Ui = require(script.Parent.Ui)

local SizeUp = {}

local rgb = Color3.fromRGB
local V = Vector3.new
local WHITE = Color3.new(1, 1, 1)
local NIGHT = rgb(10, 22, 46)
local TOP_TALL, CARD_TALL = 146, 224 -- how high the counter and the card are, in their own pixels

local function mix(a: number, b: number, k: number): number
	return a + (b - a) * k
end

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?)
	TweenService:Create(inst, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, Enum.EasingDirection.Out), goal):Play()
end

local function sound(name: string, volume: number?, pitch: number?)
	Sfx.play(name, { volume = volume or 1, pitch = pitch })
end

---------------------------------------------------------------------------
-- Numbers
---------------------------------------------------------------------------
local function commas(n: number): string
	if n >= 1e15 then
		return Format.short(n)
	end
	local text = string.format("%.0f", n)
	local more
	repeat
		text, more = string.gsub(text, "^(%d+)(%d%d%d)", "%1,%2")
	until more == 0
	return text
end

-- one fish in how many: the kind out of this egg x the quality (luck helps) x the size
local function oddsOf(data: any): number?
	local chance = data.chance
	if type(chance) ~= "number" or not (chance > 0) then
		return nil
	end
	local quality = 1
	if data.mutation and data.mutation ~= "Normal" then
		quality = math.max(1, (data.mutationOdds or Config.mutation(data.mutation).odds) / math.max(data.luck or 1, 0.01))
	end
	return math.max(1, quality * (data.sizeOdds or 1) / chance)
end

function SizeUp.oddsText(data: any): string
	local n = oddsOf(data)
	return if n then "1 in " .. commas(math.floor(n + 0.5)) else "1 in ???"
end

---------------------------------------------------------------------------
-- The climb: from a fraction of its weight up through every size below its own
---------------------------------------------------------------------------
type Plan = { ratio: number, tier: FishSize.Tier, start: number, base: number, kg: number, phases: { any } }

local function planOf(data: any, quick: boolean): Plan
	local ratio = FishSize.clean(data.size) or 1
	local tier = FishSize.tier(ratio)
	local base = FishSize.baseKg(data.fish)
	local start = if tier.index == 0 then ratio * 0.3 else 0.45
	local pace = if quick then 0.6 else 1
	local phases = {}
	local from = start
	for i = 1, tier.index do
		local nextTier = FishSize.Tiers[i + 1]
		-- every size takes a bit longer than the one before: hope needs time
		table.insert(phases, { from = from, to = nextTier.min, tier = nextTier, seconds = (0.62 + 0.13 * i) * pace })
		from = nextTier.min
	end
	local last = if tier.index == 0 then (if quick then 0.42 else 1) else (0.7 + 0.12 * tier.index) * pace
	table.insert(phases, { from = from, to = ratio, seconds = last })
	return { ratio = ratio, tier = tier, start = start, base = base, kg = data.kg or FishSize.kg(data.fish, ratio), phases = phases }
end

-- hooks: alive(), set(weight ratio, size ratio, 0..1 of this size, k), hush(), name(tier)
-- Returns false when it was broken off. The last jump (to the real size) is up to the caller.
local function climb(plan: Plan, hooks: any): boolean
	for _, phase in plan.phases do
		local up = phase.to / phase.from
		local t0 = os.clock()
		while true do
			if not hooks.alive() then
				return false
			end
			local k = math.min(1, (os.clock() - t0) / phase.seconds)
			if phase.tier then
				-- slow, then it rushes at the next size; the body only gives away half of it
				hooks.set(phase.from * up ^ (k ^ 2.4), phase.from * up ^ (0.45 * k ^ 1.6), k ^ 2, k)
			else
				local e = 1 - (1 - k) ^ 2.4
				local r = phase.from * up ^ e
				local share = (r - plan.tier.min) / (plan.tier.max - plan.tier.min)
				hooks.set(r, phase.from * up ^ (e * 0.6), math.clamp(share, 0, 1), k)
			end
			if k >= 1 then
				break
			end
			RunService.Heartbeat:Wait()
		end
		if phase.tier then
			-- right at the edge: one breath of nothing
			hooks.hush()
			local untilT = os.clock() + 0.15
			while os.clock() < untilT do
				if not hooks.alive() then
					return false
				end
				RunService.Heartbeat:Wait()
			end
			hooks.name(phase.tier)
		end
	end
	return hooks.alive()
end

-- little clicks that speed up; one maker per climb
local function ticker(): (number, number) -> ()
	local nextAt = 0
	return function(k: number, step: number)
		local now = os.clock()
		if now >= nextAt then
			nextAt = now + mix(0.12, 0.055, k)
			sound("tick", 0.32 + 0.25 * k, 0.8 + 0.7 * k + 0.07 * step)
		end
	end
end

---------------------------------------------------------------------------
-- The counter on top: the size in big letters, the weight under it
---------------------------------------------------------------------------
local function newCounter(parent: Instance): any
	local box = Ui.new("Frame", { Name = "SizeCounter", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0.02), Size = UDim2.fromOffset(700, TOP_TALL), ZIndex = 9, Parent = parent })
	local fit = Ui.new("UIScale", { Parent = box })
	local word = Ui.label({ Name = "Word", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(350, 40), Size = UDim2.fromOffset(680, 78), Text = "HOW BIG?", TextColor3 = WHITE, StrokeThickness = 5, ZIndex = 2, Parent = box })
	local paint = Ui.gradient(WHITE, rgb(200, 220, 235))
	paint.Parent = word
	local wordScale = Ui.new("UIScale", { Scale = 0.62, Parent = word })
	local number = Ui.label({ Name = "Weight", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(350, 110), Size = UDim2.fromOffset(680, 58), Text = "", TextColor3 = WHITE, StrokeThickness = 4, ZIndex = 1, Parent = box })
	local numberScale = Ui.new("UIScale", { Parent = number })

	local counter = { box = box, number = number, scale = 1, bottom = 0, shake = 0 }
	-- `view` = the size of the screen (or of the frame it sits in)
	function counter.fit(view: Vector2)
		counter.scale = math.clamp(math.min(view.X / 720, view.Y / 640), 0.35, 1.5)
		fit.Scale = counter.scale
		local y = view.Y * (if view.X < view.Y then 0.065 else 0.02)
		box.Position = UDim2.new(0.5, 0, 0, y)
		counter.bottom = y + TOP_TALL * counter.scale
	end
	function counter.kg(kg: number)
		number.Text = FishSize.text(kg)
	end
	-- a new size slams in from the front
	function counter.name(tier: FishSize.Tier, calm: boolean)
		word.Text = tier.shout or string.upper(tier.name)
		paint.Color = ColorSequence.new(tier.top, tier.bottom)
		number.TextColor3 = tier.top:Lerp(WHITE, 0.45)
		wordScale.Scale = if calm then 0.85 else 2.5
		tween(wordScale, if calm then 0.3 else 0.24, { Scale = 1 }, if calm then Enum.EasingStyle.Quad else Enum.EasingStyle.Quart)
		counter.shake = if calm then 0 else 1
	end
	function counter.bump(much: number)
		numberScale.Scale = much
		tween(numberScale, 0.4, { Scale = 1 }, Enum.EasingStyle.Back)
	end
	function counter.step(dt: number)
		if counter.shake > 0 then
			counter.shake = math.max(0, counter.shake - dt * 3.2)
			local m = counter.shake ^ 2 * 9
			word.Position = UDim2.fromOffset(350 + (math.random() - 0.5) * 2 * m, 40 + (math.random() - 0.5) * 2 * m)
			word.Rotation = (math.random() - 0.5) * m * 0.5
		end
	end
	return counter
end

---------------------------------------------------------------------------
-- The card at the end
---------------------------------------------------------------------------
local function newCard(parent: Instance, data: any, plan: Plan): any
	local special = data.mutation ~= nil and data.mutation ~= "Normal"
	local rarityColor = Config.Rarities[data.rarity].color
	local color = if special then Config.mutation(data.mutation).color else rarityColor
	local box = Ui.new("Frame", { Name = "SizeCard", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -8), Size = UDim2.fromOffset(700, CARD_TALL), ZIndex = 9, Visible = false, Parent = parent })
	local fit = Ui.new("UIScale", { Parent = box })
	local rows: { GuiObject } = {}

	local name = Ui.label({ Name = "FishName", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(350, 62), Size = UDim2.fromOffset(690, 58), Text = (if special then data.mutation .. " " else "") .. data.fish, TextColor3 = WHITE, StrokeThickness = 5, ZIndex = 3, Parent = box })
	Ui.gradient(color:Lerp(WHITE, 0.55), color:Lerp(WHITE, 0.08)).Parent = name
	table.insert(rows, name)
	local info = {}
	if plan.tier.index > 0 then
		table.insert(info, string.upper(plan.tier.name))
	end
	table.insert(info, string.upper(data.rarity))
	local own = FishLook.title(data.look, plan.ratio)
	if own then -- what makes this one different from others of its kind
		table.insert(info, 1, "✨ " .. own)
	end
	table.insert(info, FishSize.lengthText(FishSize.metres(data.fish, plan.ratio)))
	table.insert(info, FishSize.text(plan.kg))
	table.insert(rows, Ui.label({ Name = "Info", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(350, 107), Size = UDim2.fromOffset(690, 30), Text = table.concat(info, "  •  "), TextColor3 = rarityColor:Lerp(WHITE, 0.5), StrokeThickness = 3, ZIndex = 2, Parent = box }))

	local function pill(x: number, caption: string, text: string, textColor: Color3): TextLabel
		local p = Ui.new("Frame", { Name = "Pill", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x, 161), Size = UDim2.fromOffset(338, 66), BackgroundColor3 = rgb(16, 30, 58), BackgroundTransparency = 0.12, BorderSizePixel = 0, ZIndex = 2, Parent = box })
		Ui.corner(16).Parent = p
		Ui.stroke(3, color:Lerp(rgb(16, 30, 58), 0.25)).Parent = p
		Ui.label({ Name = "Caption", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 5), Size = UDim2.new(1, -24, 0, 19), Text = caption, TextColor3 = rgb(176, 208, 236), StrokeThickness = 1.5, ZIndex = 3, Parent = p })
		local l = Ui.label({ Name = "Value", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -5), Size = UDim2.new(1, -20, 0, 36), Text = text, TextColor3 = textColor, StrokeThickness = 3, ZIndex = 3, Parent = p })
		table.insert(rows, p)
		return l
	end
	local odds = pill(176, "HOW LUCKY?", "1 in 1", rgb(255, 232, 110))
	local mult = data.sizeMult or plan.tier.mult
	pill(524, if mult > 1 then "x" .. string.format("%g", mult) .. " SIZE BONUS" else "EARNS YOU", "+" .. Format.cash(data.income or 0) .. "/s", rgb(130, 255, 130))
	local hint = Ui.label({ Name = "Hint", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromOffset(350, CARD_TALL), Size = UDim2.fromOffset(300, 22), Text = "tap to go on", TextTransparency = 0.2, StrokeThickness = 2, ZIndex = 2, Visible = false, Parent = box })

	local tag: Frame? = nil
	if data.isNew or data.isRecord then
		local text = if data.isNew then "NEW!" else "NEW RECORD!"
		local t = Ui.tag({ Name = "Tag", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(if data.isNew then 86 else 112, 17), Size = UDim2.fromOffset(if data.isNew then 104 else 190, 34), Rotation = -6, ZIndex = 6, Visible = false }, text, if data.isNew then rgb(255, 190, 40) else rgb(255, 86, 96))
		t.Parent = box
		tag = t
	end
	for _, row in rows do
		row.Visible = false
	end

	local goal, spin = oddsOf(data), 0.8
	local card = { box = box, spinAt = nil :: number?, tall = 0 }
	function card.fit(scale: number, bottom: number)
		fit.Scale = scale
		box.Position = UDim2.new(0.5, 0, 1, -8 - bottom)
		card.tall = CARD_TALL * scale + 8 + bottom
	end
	-- row by row; `after` runs something a bit later
	function card.show(after: (number, () -> ()) -> (), quick: boolean)
		box.Visible = true
		spin = if quick then 0.3 else 0.8
		local gap = if quick then 0.03 else 0.09
		for i, row in rows do
			after((i - 1) * gap, function()
				row.Visible = true
				Ui.pop(row)
				if i == 3 then
					card.spinAt = os.clock()
				end
				sound(if i == 4 then "coin" else "bubble", 0.45, 0.9 + i * 0.08)
			end)
		end
		after(#rows * gap + 0.12, function()
			if tag then
				tag.Visible = true
				Ui.pop(tag)
				sound("chime", 0.6)
			end
			hint.Visible = true
		end)
	end
	function card.step()
		local from = card.spinAt
		if not from then
			return
		end
		if not goal then
			odds.Text = "1 in ???"
			card.spinAt = nil
			return
		end
		local k = math.min(1, (os.clock() - from) / spin)
		-- through all the powers of ten, so the big ones race past
		odds.Text = "1 in " .. commas(math.max(1, math.floor(goal ^ (1 - (1 - k) ^ 2.2) + 0.5)))
		if k >= 1 then
			card.spinAt = nil
		end
	end
	return card
end

---------------------------------------------------------------------------
-- How each kind is held: turned so the camera (at -Z, looking at +Z) sees its best side
---------------------------------------------------------------------------
local function holdTurn(fish: any): CFrame
	local size: Vector3 = fish.size
	if fish.kind == "top" then
		-- rays and turtles show their back, nose up to the right; thick ones lie flatter
		local tip = math.rad(if size.Y > math.max(size.X, size.Z) * 0.24 then 32 else 46)
		local side = math.rad(55)
		local back = V(0, math.cos(tip), -math.sin(tip))
		local away = V(0, math.sin(tip), math.cos(tip))
		return CFrame.lookAt(Vector3.zero, away * math.cos(side) + V(-1, 0, 0) * math.sin(side), back)
	elseif fish.kind == "front" then
		-- jellies, octopuses, crabs look at you (the pixel ones are built the other way round)
		local flip = if fish.model:GetAttribute("Mesh") then 0 else math.pi
		return CFrame.Angles(math.rad(-4), 0.2 + flip, 0)
	end
	-- nose to the right and a bit towards you; round ones more, or you'd only see a cheek
	local round = math.clamp((size.X / math.max(size.Z, 0.1) - 0.6) / 0.4, 0, 1)
	return CFrame.Angles(0, math.rad(90 - 24 - 34 * round), 0) * CFrame.Angles(math.rad(5), 0, 0)
end

---------------------------------------------------------------------------
-- On the catch stage
---------------------------------------------------------------------------
local function perform(show: any, quick: boolean, afterScene: boolean, clean: (() -> ()) -> ())
	local data = show.data
	local calm: boolean = show.calm
	local plan = planOf(data, quick)
	local tier = plan.tier
	local colors = show.colors -- the fish's own tones: for everything that glows in the world
	local fish, actor, ring = show.fish, show.actor, show.ring
	local spot: Vector3 = show.spot.Position
	local floor: number = show.top
	local turn = holdTurn(fish)
	local shape = fish.measure(turn)
	local plain = tier.index == 0 and Config.rarityIndex(data.rarity) <= Config.rarityIndex("Uncommon")
	local function alive(): boolean
		return not show.skipped and not show.closed
	end
	local function studs(ratio: number): number
		return FishSize.showStuds(data.fish, ratio)
	end

	local s = {
		len = studs(plan.start), -- how long it is now, how fast that changes, and what it wants to be
		vel = 0,
		goal = studs(plan.start),
		eye = studs(plan.start), -- the length the camera thinks it has: it is always a bit late
		fall = 26, -- how high over your hands it still is
		dropAt = nil :: number?,
		grip = floor + 7.5, -- height of the hands, smoothed
		wild = 0, -- how hard it wriggles
		kick = 0, -- the view opens for a moment
		near = 0.7, -- under 1 = closer
		low = 0.05, -- the part of the screen the picture may use, bottom and top
		high = 0.78,
		lowGoal = 0.05,
		lit = 0,
		t = 0,
		view = Vector2.zero,
	}
	local dropFor = if quick then 0.24 else 0.36

	local fx = Ui.new("Frame", { Name = "SizeFx", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 5, Parent = show.gui })
	local counter = newCounter(show.gui)
	local card = newCard(show.gui, data, plan)
	clean(function()
		for _, c in fx:GetChildren() do
			c.Parent = nil -- speed lines go back to Impact's pool, they must not die in here
		end
		fx:Destroy()
		counter.box:Destroy()
		card.box:Destroy()
	end)

	---- sparks that fly off it when it swells ----
	local heart = Instance.new("Part")
	heart.Name = "Sparks"
	heart.Anchored = true
	heart.CanCollide, heart.CanQuery, heart.CanTouch = false, false, false
	heart.Transparency = 1
	heart.Size = V(2, 2, 2)
	heart.CFrame = CFrame.new(spot + V(0, 8, 0))
	local sparks = Instance.new("ParticleEmitter")
	sparks.Enabled = false
	sparks.Texture = "rbxasset://textures/particles/SquareParticle.png"
	sparks.Lifetime = NumberRange.new(0.45, 0.95)
	sparks.SpreadAngle = Vector2.new(180, 180)
	sparks.Drag = 2.5
	sparks.LightEmission = 0.3
	sparks.RotSpeed = NumberRange.new(-180, 180)
	sparks.Parent = heart
	heart.Parent = show.folder
	clean(function()
		heart:Destroy()
	end)
	local function burst(color: Color3, count: number)
		local L = s.len
		heart.Size = V(L * 0.7, L * 0.3, L * 0.3)
		sparks.Color = ColorSequence.new(color:Lerp(WHITE, 0.45), color)
		sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, math.clamp(L * 0.06, 0.45, 5)), NumberSequenceKeypoint.new(1, 0) })
		sparks.Speed = NumberRange.new(L * 0.9, L * 2.2)
		sparks:Emit(if show.low then math.ceil(count / 2) else count)
	end

	---- things that happen a bit later ----
	local timers: { { at: number, fn: () -> () } } = {}
	local function after(seconds: number, fn: () -> ())
		table.insert(timers, { at = os.clock() + seconds, fn = fn })
	end
	local function brace(give: number, back: number)
		actor.pose("brace", 0.07)
		after(give, function()
			actor.pose("hold", back)
		end)
	end
	local stopLines: (() -> ())? = nil
	local function lines(color: Color3, seconds: number)
		if calm then
			return
		end
		if stopLines then
			stopLines()
		end
		local stop = Impact.speedLines(fx, { color = color, inner = 0.78, transparency = 0.35, density = 0.7 })
		stopLines = stop
		after(seconds, function()
			stop()
			if stopLines == stop then
				stopLines = nil
			end
		end)
	end
	clean(function()
		if stopLines then
			stopLines()
		end
	end)

	---- the 60 lamps of the ring are the gauge ----
	-- (a pale one on every fifth, two of the fish's tones in between; every size changes the pair)
	local pairs2 = { { colors.main, colors.hot }, { colors.hot, colors.cool }, { colors.cool, colors.main } }
	local pair = pairs2[1]
	local function gauge(share: number)
		local want = math.floor(share * #ring.marks + 0.01)
		while s.lit < want do
			s.lit += 1
			ring.light(s.lit, if (s.lit - 1) % 5 == 0 then colors.pale else pair[s.lit % 2 + 1])
		end
	end
	-- two columns of water, left and right behind you
	local function jets(x: number, z: number, height: number, width: number, seconds: number)
		for _, side in { 1, -1 } do
			show.geyser(V(spot.X + x * side, 0, spot.Z + z), height, width, seconds)
		end
	end

	---- where it hangs ----
	-- on the palms by its belly, but never with its tail in the stone
	local function middleY(L: number): number
		return math.max(s.grip - shape.belly * L - 0.02 * L, floor + 0.6 - shape.low * L)
	end

	clean(show.tick(function(dt: number)
		s.t += dt
		local now = os.clock()
		-- what is due, the earliest first: after a slow frame there are several
		for _ = 1, #timers do
			local first: number? = nil
			for i, timer in timers do
				if now >= timer.at and (not first or timer.at < timers[first].at) then
					first = i
				end
			end
			if not first then
				break
			end
			(table.remove(timers, first) :: any).fn()
		end
		local view = show.gui.AbsoluteSize
		if view ~= s.view and view.Y > 0 then
			s.view = view
			counter.fit(view)
			local _, _, bottom = Ui.safeGap(fx)
			card.fit(counter.scale, bottom)
			s.high = 1 - counter.bottom / view.Y - 0.01
		end
		counter.step(dt)
		card.step()

		-- it grows on a spring: every jump goes too far first and swings back
		local steps = math.ceil(dt / 0.012)
		local h = dt / math.max(steps, 1)
		local stiff, damp = 170, 2 * math.sqrt(170) * (if calm then 1 else 0.36)
		for _ = 1, steps do
			s.vel += ((s.goal - s.len) * stiff - s.vel * damp) * h
			s.len += s.vel * h
		end
		s.len = math.clamp(s.len, s.goal * 0.4, s.goal * 1.6)
		s.eye += (s.len - s.eye) * (1 - math.exp(-dt * (if calm then 3 else 4.6)))
		s.kick *= math.exp(-dt * 5)
		s.wild *= math.exp(-dt * 2)

		-- the drop
		if s.dropAt then
			local k = math.min(1, (now - s.dropAt) / dropFor)
			s.fall = 26 * (1 - k * k)
		end
		local hands: Vector3 = actor.hands()
		s.grip += (hands.Y - s.grip) * (1 - math.exp(-dt * 16))
		fish.setLength(s.len)
		local bob = math.sin(s.t * 1.9) * 0.012 * s.len
		local sway = if calm then 0 else math.sin(s.t * 0.9) * 0.05
		local at = V(spot.X, middleY(s.len) + math.max(bob, 0) + s.fall, spot.Z)
		fish.place(CFrame.new(at) * CFrame.Angles(0, sway, 0) * turn, 3 + s.wild * 5, 0)
		heart.CFrame = CFrame.new(at)
	end))

	---- the camera ----
	show.shoot(function(t: number, dt: number): (CFrame, number)
		local cam = workspace.CurrentCamera
		local view = if cam then cam.ViewportSize else Vector2.new(16, 9)
		local aspect = view.X / math.max(view.Y, 1)
		local settle = 1 - math.exp(-dt * 4)
		s.low += (s.lowGoal - s.low) * settle
		s.near += ((if s.dropAt then 1 else 0.86) - s.near) * (1 - math.exp(-dt * 3.2))
		local L = s.eye
		local big = math.clamp(math.log(math.max(L, 7) / 7) / math.log(15), 0, 1)
		local fov = mix(48, 60, big) + (if aspect < 1 then 10 else 0) + s.kick
		local h = math.tan(math.rad(mix(48, 60, big) + (if aspect < 1 then 10 else 0)) / 2)
		-- the box that has to be in the picture: up to its back, and down to your waist (your shoulders
		-- once the card covers the rest) while it is small, to the ring when it is big
		local carded = math.clamp((s.low - 0.05) / math.max(s.lowGoal - 0.05, 0.01), 0, 1)
		local under = floor + mix(mix(1.8, 4.3, carded), mix(-0.8, 0.2, carded), math.clamp((L - 8) / mix(12, 26, carded), 0, 1))
		local over = middleY(L) + shape.high * L
		local share = math.clamp(0.58 * math.sqrt(1.78 / aspect), 0.5, 0.84)
		local high, low = s.high, math.min(s.low, s.high - 0.28)
		local wide = (shape.right - shape.left) * L / (2 * h * aspect * share)
		local tall = (over - under) / (2 * h * (high - low))
		local d = (math.max(wide, tall, 9) + shape.near * L * 0.5) * s.near
		d = math.clamp(d, shape.near * L + 5, 210) -- never inside it, and not out into the next sea
		-- slowly round you, and up as it goes back
		local a = math.rad(if calm then 3 * smooth(t / 8) else mix(-10, 8, smooth(t / 10)))
		local y = floor + 2.2 + d * 0.13
		local pos = V(spot.X + math.sin(a) * d, y, spot.Z - math.cos(a) * d)
		-- the middle of the box goes to the middle of the free part of the screen
		local aim = (under + over) / 2 - (high + low - 1) * h * d
		return CFrame.lookAt(pos, V(spot.X, aim, spot.Z)), fov
	end)

	---- 1) down it comes ----
	actor.place(show.spot)
	actor.pose("hold", 0)
	actor.strain = 0
	ring.dark()
	counter.kg(plan.base * plan.start)
	Music.duck(if plain then 0.6 else 0.35, 40)
	if tier.index >= 3 or Config.rarityIndex(data.rarity) >= Config.rarityIndex("Mythic") then
		show.sky(0.645, if afterScene then 1 else 3.5)
	end
	s.dropAt = os.clock()
	if afterScene and not calm then
		show.fade(rgb(255, 250, 238), 0.45, 0)
	end
	show.fade(show.cover.BackgroundColor3, 1, if quick then 0.15 else 0.25)
	sound("whoosh", 0.6, 0.8)
	if not show.wait(dropFor) then
		return
	end
	s.wild = 1
	s.vel -= s.len * 3 -- squashed for a moment
	brace(0.16, 0.3)
	burst(colors.hot, 14)
	sound("thud", 0.9)
	sound("splash", 0.55)
	show.jolt(0.8, 0.3)
	jets(13, 5, if quick then 7 else 11, 2.6, if quick then 0.25 else 0.7)
	show.pulse({ color = colors.pale, pos = V(spot.X, floor + 0.15, spot.Z), from = 1.5, to = 7, seconds = 0.4, height = 0.3, width = 0.8 })

	---- 2) up and up ----
	local click = ticker()
	local step = 0
	local done = climb(plan, {
		alive = alive,
		set = function(kgRatio: number, sizeRatio: number, share: number, k: number)
			counter.kg(plan.base * kgRatio)
			s.goal = studs(sizeRatio)
			gauge(share)
			click(k, step)
			actor.strain = math.clamp(step * 0.12 + k * 0.25, 0, 1)
		end,
		hush = function()
			actor.strain = 1
			Music.duck(0.08, 40)
		end,
		name = function(now: FishSize.Tier)
			step = now.index
			counter.name(now, calm)
			s.goal = studs(now.min)
			s.vel += s.goal * (if calm then 0 else 1.5)
			s.wild = 1
			s.kick = if calm then 0 else 5 + step
			s.lit = 0
			ring.dark()
			pair = pairs2[step % 3 + 1]
			brace(0.2, 0.3)
			burst(pair[1]:Lerp(now.top, 0.5), 12 + step * 4)
			lines(now.top:Lerp(WHITE, 0.4), 0.3)
			show.jolt(0.7 + step * 0.4, 0.3 + step * 0.05)
			show.pulse({ color = pair[1], from = 28, to = 44 + step * 14, seconds = 0.75, height = 0.5 + step * 0.25, width = 1.4 + step * 0.7 })
			if step >= 2 then
				jets(15 + step * 5, 2 - step * 3, 8 + step * 5, 2.4 + step * 0.9, 0.35)
				sound("splash", 0.6, 0.95 - step * 0.05)
			end
			sound("impact", 0.55 + step * 0.08, 0.85 + step * 0.1)
			sound("chime", 0.5, 0.8 + step * 0.16)
			if step >= 3 then
				sound("boom", 0.55, 1.15 - step * 0.05)
			end
			Music.duck(0.35, 40)
		end,
	})
	if not done then
		return
	end

	---- 3) that's it ----
	local top = tier.index
	counter.kg(plan.kg)
	if top == 0 then
		counter.name(tier, true)
		counter.number.TextColor3 = Config.Rarities[data.rarity].color:Lerp(WHITE, 0.4)
	end
	counter.bump(if calm then 1.12 else 1.5)
	s.goal = studs(plan.ratio)
	s.vel += s.goal * (if calm then 0 else 0.8 + top * 0.25)
	s.wild = 1
	s.kick = if calm then 0 else 3 + top * 1.5
	gauge(1)
	actor.strain = math.min(1, top * 0.12)
	brace(0.24, 0.45)
	burst(if top == 0 then colors.hot else colors.hot:Lerp(tier.top, 0.5), 16 + top * 6)
	show.jolt(0.7 + top * 0.55, 0.35 + top * 0.13)
	show.pulse({ color = colors.main, from = 28, to = 52 + top * 26, seconds = 0.8 + top * 0.12, height = 0.5 + top * 0.45, width = 1.6 + top })
	sound("thud", 1)
	sound(if top >= 1 then "bigReward" else "reward", 0.75)
	if top >= 3 then
		sound("boom", 0.8, 1.1 - top * 0.04)
		sound("fanfare", 0.8)
		if not calm then
			show.fade(rgb(255, 250, 238), 0.5, 0)
			show.fade(rgb(255, 250, 238), 1, 0.4)
		end
	end
	if top >= 2 then
		-- the sea jumps all round the stage, left and right of the pier
		for i = 1, top do
			local a = math.rad(28 + 78 * (i - 0.5) / top)
			after((i - 1) * 0.07, function()
				if i % 2 == 1 and i < 4 then -- columns and crowns by turns
					jets(math.sin(a) * 36, math.cos(a) * 36 - ring.radius, 10 + top * 4, 2.6 + top * 0.6, 0.5)
					return
				end
				for _, x in { 1, -1 } do
					show.splash(show.center.Position + V(math.sin(a) * 34 * x, 0, math.cos(a) * 34), 7 + top * 3)
				end
			end)
		end
		sound("splash", 0.9, 0.8)
	end

	---- 4) the card ----
	if not show.wait(if quick then 0.08 elseif plain then 0.14 else 0.45) then
		return
	end
	show.skipButton.Visible = false -- (it would lie on the card; a tap does the same now)
	if s.view.Y > 0 then
		s.lowGoal = card.tall / s.view.Y + 0.015
	end
	card.show(after, quick)
	Music.duck(0.6, 40)
	local taps = show.taps
	local since = os.clock()
	local grade = math.max(top, Config.rarityTier(data.rarity), Config.mutation(data.mutation or "Normal").tier)
	local stay = if quick then 0.55 + grade * 0.25 elseif plain then 1.05 else 2.4 + grade * 0.6
	while alive() and os.clock() - since < stay do
		if show.taps ~= taps and os.clock() - since > 0.15 then
			break
		end
		RunService.Heartbeat:Wait()
	end
	if alive() then
		sound("whoosh", 0.5)
		show.fade(NIGHT, 0, 0.2)
		show.wait(0.2)
	end
end

function SizeUp.play(show: any, opts: { afterScene: boolean?, quick: boolean? }?)
	if show.skipped or show.closed then
		return
	end
	local o = opts or {} :: any
	local undo: { () -> () } = {}
	local ok, err = pcall(perform, show, o.quick == true, o.afterScene == true, function(fn: () -> ())
		table.insert(undo, fn)
	end)
	for i = #undo, 1, -1 do
		pcall(undo[i])
	end
	if not ok then
		warn("[SizeUp] " .. tostring(err))
	end
end

---------------------------------------------------------------------------
-- Without the stage: the counter on top of the egg show
---------------------------------------------------------------------------
-- Yields until the number has landed; false = broken off. Whatever is made goes into `parent`; the
-- second value is the counter's frame, for the caller to throw away.
function SizeUp.small(parent: GuiObject, opts: { data: any, quick: boolean?, alive: () -> boolean, grow: (number) -> () }): (boolean, Frame)
	local data = opts.data
	local calm = Impact.calm()
	local plan = planOf(data, opts.quick == true)
	local counter = newCounter(parent)
	counter.box.ZIndex = 20
	local kind = math.min(FishSize.kindLook(data.fish), 1) -- small kinds stay smaller (big ones fill the frame already)
	local first, last = 0.55 * kind, (1 + plan.tier.index * 0.07) * kind
	local span = math.max(math.log(plan.ratio / plan.start), 0.01)
	local function times(ratio: number): number
		return mix(first, last, math.clamp(math.log(ratio / plan.start) / span, 0, 1))
	end
	local now, vel, goal = first, 0, first
	local view = Vector2.zero
	local conn
	conn = RunService.RenderStepped:Connect(function(dt)
		if not opts.alive() or not counter.box.Parent then
			conn:Disconnect()
			return
		end
		dt = math.min(dt, 0.05)
		if parent.AbsoluteSize ~= view then
			view = parent.AbsoluteSize
			counter.fit(view)
		end
		counter.step(dt)
		vel += ((goal - now) * 170 - vel * 2 * math.sqrt(170) * (if calm then 1 else 0.4)) * dt
		now = math.clamp(now + vel * dt, 0.3, 2)
		opts.grow(now)
	end)
	local click, step = ticker(), 0
	counter.kg(plan.base * plan.start)
	local ok, done = pcall(climb, plan, {
		alive = opts.alive,
		set = function(kgRatio: number, sizeRatio: number, _: number, k: number)
			counter.kg(plan.base * kgRatio)
			goal = times(sizeRatio)
			click(k, step)
		end,
		hush = function() end,
		name = function(tier: FishSize.Tier)
			step = tier.index
			counter.name(tier, calm)
			goal = times(tier.min)
			vel += if calm then 0 else 1.6
			sound("impact", 0.55 + step * 0.07, 0.85 + step * 0.1)
		end,
	})
	if not ok then
		warn("[SizeUp] " .. tostring(done))
	end
	if opts.alive() then
		counter.kg(plan.kg)
		if plan.tier.index == 0 then
			counter.name(plan.tier, true)
		end
		counter.bump(if calm then 1.12 else 1.5)
		goal = last
		vel += if calm then 0 else 1.6
		sound("thud", 0.9)
		sound(if plan.tier.index >= 1 then "bigReward" else "reward", 0.7)
	end
	return ok and done == true, counter.box
end

return SizeUp
