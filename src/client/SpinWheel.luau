-- Daily Spin (client): the prize wheel window, its HUD button and the big wheel on the beach.
-- The server (server/SpinService) rolls and grants; this only asks for a spin and then turns the
-- wheel onto the slice it was told. Prizes, odds and streak rules come from shared/DailySpin, so
-- the odds list in the window is the table the server really rolls.
--
-- One spin: press -> the wheel winds up backwards while the request is on its way -> it launches,
-- runs out over a few seconds and stops exactly on the slice -> prize card -> streak stamp.
-- While that goes on (`hold`) new state is kept back, so nothing gives the result away early.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local GuiService = game:GetService("GuiService")
local StarterGui = game:GetService("StarterGui")
local UserInputService = game:GetService("UserInputService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local DailySpin = require(Shared.DailySpin)
local Format = require(Shared.Format)
local Look = require(Shared.Look)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Effects = require(script.Parent.Effects)

-- Sound, music and impact effects are extras: without them the wheel still works, just quieter.
local function optional(name: string): any
	local m = script.Parent:FindFirstChild(name)
	if not m then
		return {}
	end
	local ok, mod = pcall(require, m)
	return if ok and type(mod) == "table" then mod else {}
end
local Sfx = optional("Sfx")
local Music = optional("Music")
local Impact = optional("Impact")

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local T = Ui.T
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local SLICES = DailySpin.SLICES
local STEP = DailySpin.STEP
local LOW = Look.isLowEnd()

local SpinWheel = {}

local function sfx(name: string, opts: { [string]: any }?)
	if Sfx.play then
		Sfx.play(name, opts or {})
	end
end

local function calm(): boolean
	if Impact.calm then
		return Impact.calm()
	end
	local settings = Store.state and Store.state.settings
	return (settings ~= nil and settings.calm == true) or GuiService.ReducedMotionEnabled
end

local function shake(magnitude: number, seconds: number)
	if Impact.shake and not calm() then
		Impact.shake(magnitude, seconds)
	end
end

---------------------------------------------------------------------------
-- State
---------------------------------------------------------------------------
local gui = Ui.new("ScreenGui", {
	Name = "SpinWheel",
	ResetOnSpawn = false,
	ScreenInsets = Enum.ScreenInsets.None, -- right to the edges, past the notch
	DisplayOrder = 7, -- over the menus (5-6), under the gift chest (8) and the egg reveal (10)
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Enabled = false,
	Parent = playerGui,
})

local view: any = nil -- the latest state.spin
local isOpen = false
local openId = 0 -- goes up on every open and close, so old animations know to stop
local hold = false -- a spin is playing out: don't redraw the window yet
local result: any = nil -- the server's answer for the spin in progress
local revealed = false -- the prize of that spin has been shown

-- the wheel: phase "idle" | "wind" (pressed, waiting for the server) | "run"
local phase = "idle"
local rot = 6 -- degrees, clockwise; the slice under the pointer is the one with (i-1) * STEP + rot = 0
local rest = 6 -- where the idle sway swings around
local phaseAt = 0
local fromRot, goalRot, topSpeed = 0, 0, 0
local speed = 0 -- degrees per second right now
local pointer, pointerVel = 0, 0
local lastPeg = 0
local lastTickAt = 0
local heartbeat = false
local bulbMode = "idle" -- "idle" | "spin" | "win"

local WIND = 0.55 -- seconds of pulling back before the launch
local ACCEL = 0.4
local COAST = DailySpin.SPIN_SECONDS - WIND - ACCEL
local POWER = 2.3 -- how long the wheel crawls at the end (higher = longer)

local function spinsLeft(): number
	return if view then (if view.free then 1 else 0) + (view.bonus or 0) else 0
end

---------------------------------------------------------------------------
-- Building the window (the first time it opens)
---------------------------------------------------------------------------
local W, H = 1080, 640 -- design size; a UIScale fits it to the screen
local RADIUS = 200 -- slices
local WHEEL = 470 -- outside of the rim
local CENTER = Vector2.new(276, 262) -- wheel centre on the stage

local ui: { [string]: any } = {} -- every part of the window the code below touches

local function round(parent: Instance)
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = parent })
end

-- a circle centred in its parent (or at `pos`)
local function disc(parent: Instance, size: number, color: Color3, z: number, pos: UDim2?): Frame
	local f = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = pos or UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = color,
		BorderSizePixel = 0,
		ZIndex = z,
		Parent = parent,
	})
	round(f)
	return f
end

local GOLD_A, GOLD_B = rgb(255, 200, 66), rgb(140, 44, 104)
local function sliceColor(i: number, golden: boolean): Color3
	if golden then
		return if i == 1 then rgb(255, 246, 226) elseif i % 2 == 0 then GOLD_B else GOLD_A
	end
	return SLICES[i].color
end

local function shade(c: Color3): ColorSequence
	-- bright near the rim, deeper towards the hub
	return ColorSequence.new({
		ColorSequenceKeypoint.new(0, c:Lerp(WHITE, 0.22)),
		ColorSequenceKeypoint.new(0.3, c),
		ColorSequenceKeypoint.new(1, c:Lerp(T.INK, 0.5)),
	})
end

local function buildWheel(stage: Frame)
	local holder = Ui.new("Frame", {
		Name = "Wheel",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromOffset(CENTER.X, CENTER.Y),
		Size = UDim2.fromOffset(WHEEL, WHEEL),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = stage,
	})
	ui.holder = holder
	ui.holderScale = Ui.new("UIScale", { Parent = holder })
	-- (behind everything: golden rays)
	ui.rayHost = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1.4, 1.4), BackgroundTransparency = 1, ZIndex = 0, Parent = holder })

	local shadow = disc(holder, WHEEL + 14, rgb(6, 14, 30), 1, UDim2.new(0.5, 0, 0.5, 12))
	shadow.BackgroundTransparency = 0.55
	local rim = disc(holder, WHEEL - 6, WHITE, 2)
	Ui.stroke(5).Parent = rim
	ui.rimGradient = Ui.new("UIGradient", { Rotation = 60, Parent = rim })
	local lip = disc(holder, RADIUS * 2 + 16, T.INK, 3)
	Ui.new("UIStroke", { Thickness = 2, Color = T.CREAM, Transparency = 0.35, Parent = lip })

	-- The turning part. A pie slice is a fan of thin blades, each with its own rim-to-hub shading;
	-- they overlap a touch so no gaps show. All of it turns by setting one Rotation.
	local spinner = Ui.new("Frame", {
		Name = "Spinner",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(RADIUS * 2, RADIUS * 2),
		BackgroundTransparency = 1,
		ZIndex = 4,
		Parent = holder,
	})
	ui.spinner = spinner
	local function onWheel(deg: number, r: number): UDim2
		local a = math.rad(deg)
		return UDim2.fromOffset(RADIUS + math.sin(a) * r, RADIUS - math.cos(a) * r)
	end
	local BLADES = if LOW then 9 else 12 -- per slice
	local bladeDeg = STEP / BLADES
	local bladeW = 2 * RADIUS * math.tan(math.rad(bladeDeg / 2)) * 1.14
	ui.blades = {}
	for i in SLICES do
		local list = {}
		for k = 1, BLADES do
			local deg = (i - 1) * STEP - STEP / 2 + (k - 0.5) * bladeDeg
			local blade = Ui.new("Frame", {
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = onWheel(deg, RADIUS / 2),
				Size = UDim2.fromOffset(bladeW, RADIUS),
				Rotation = deg,
				BackgroundColor3 = WHITE,
				BorderSizePixel = 0,
				ZIndex = 1,
				Parent = spinner,
			})
			table.insert(list, Ui.new("UIGradient", { Rotation = 90, Parent = blade }))
		end
		ui.blades[i] = list
	end
	-- lines between the slices, and a gold peg at the end of each
	for i in SLICES do
		local deg = (i - 0.5) * STEP
		for _, line in { { 8, T.INK, 2 }, { 3, T.CREAM, 3 } } do
			Ui.new("Frame", {
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = onWheel(deg, RADIUS / 2),
				Size = UDim2.fromOffset(line[1] :: number, RADIUS),
				Rotation = deg,
				BackgroundColor3 = line[2],
				BorderSizePixel = 0,
				ZIndex = line[3],
				Parent = spinner,
			})
		end
		local peg = disc(spinner, 15, T.GOLD, 6, onWheel(deg, RADIUS - 8))
		Ui.stroke(2.5).Parent = peg
		disc(peg, 5, WHITE, 7, UDim2.fromScale(0.38, 0.34))
	end
	-- what each slice holds: the amount near the rim, the picture under it
	ui.icons, ui.texts = {}, {}
	for i, s in SLICES do
		local deg = (i - 1) * STEP
		ui.icons[i] = Ui.icon({
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = onWheel(deg, 116),
			Size = UDim2.fromOffset(58, 58),
			Rotation = deg,
			ZIndex = 5,
			Parent = spinner,
		}, s.icon)
		ui.texts[i] = Ui.label({
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = onWheel(deg, 163),
			Size = UDim2.fromOffset(86, 27),
			Rotation = deg,
			StrokeThickness = 2.5,
			ZIndex = 5,
			Parent = spinner,
		})
	end
	-- glass over the wheel: a soft light from the top left, brighter while it is a blur
	local glass = disc(holder, RADIUS * 2, WHITE, 6)
	glass.BackgroundTransparency = 0.1
	Ui.new("UIGradient", {
		Rotation = 55,
		Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.55),
			NumberSequenceKeypoint.new(0.36, 0.88),
			NumberSequenceKeypoint.new(0.361, 1),
			NumberSequenceKeypoint.new(1, 1),
		}),
		Parent = glass,
	})
	ui.blur = disc(holder, RADIUS * 2, WHITE, 6)
	ui.blur.BackgroundTransparency = 1

	-- light bulbs round the rim
	ui.bulbs = {}
	local BULBS = 20
	local bulbR = (RADIUS + 8 + WHEEL / 2 - 3) / 2
	for k = 1, BULBS do
		local a = math.rad((k - 0.5) * 360 / BULBS)
		local bulb = disc(holder, 17, T.CREAM, 7, UDim2.new(0.5, math.sin(a) * bulbR, 0.5, -math.cos(a) * bulbR))
		Ui.stroke(2.5).Parent = bulb
		ui.bulbs[k] = bulb
	end

	-- the pearl in the middle is a button too: kids tap the wheel itself
	local ring = disc(holder, 124, T.GOLD, 8)
	Ui.stroke(4).Parent = ring
	Ui.gradient(rgb(255, 232, 150), rgb(226, 142, 40)).Parent = ring
	local pearl = Ui.new("TextButton", {
		Name = "Pearl",
		Text = "",
		AutoButtonColor = false,
		Selectable = false,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(96, 96),
		BackgroundColor3 = WHITE,
		BorderSizePixel = 0,
		ZIndex = 9,
		Parent = holder,
	})
	round(pearl)
	Ui.stroke(3).Parent = pearl
	Ui.new("UIGradient", {
		Rotation = 65,
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, rgb(255, 255, 255)),
			ColorSequenceKeypoint.new(0.45, rgb(255, 226, 238)),
			ColorSequenceKeypoint.new(0.75, rgb(206, 214, 250)),
			ColorSequenceKeypoint.new(1, rgb(170, 160, 214)),
		}),
		Parent = pearl,
	})
	disc(pearl, 24, WHITE, 1, UDim2.fromScale(0.33, 0.3)).BackgroundTransparency = 0.1
	disc(pearl, 9, WHITE, 1, UDim2.fromScale(0.54, 0.19)).BackgroundTransparency = 0.25
	ui.pearl = pearl

	-- the shell pointer. Gui objects turn round their own middle, so its frame is centred on the pivot.
	local pivot = Ui.new("Frame", {
		Name = "Pointer",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0, 8),
		Size = UDim2.fromOffset(130, 130),
		BackgroundTransparency = 1,
		ZIndex = 10,
		Parent = holder,
	})
	ui.pointer = pivot
	local tip = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0.5, 21),
		Size = UDim2.fromOffset(35, 35),
		Rotation = 45,
		BackgroundColor3 = WHITE,
		BorderSizePixel = 0,
		ZIndex = 1,
		Parent = pivot,
	})
	Ui.corner(5).Parent = tip
	Ui.stroke(4).Parent = tip
	Ui.new("UIGradient", { Color = ColorSequence.new(rgb(255, 150, 130), rgb(226, 72, 84)), Rotation = 45, Parent = tip })
	local shell = disc(pivot, 58, WHITE, 2)
	Ui.stroke(4).Parent = shell
	local ridges = {}
	for i = 0, 8 do
		table.insert(ridges, ColorSequenceKeypoint.new(i / 8, if i % 2 == 0 then rgb(255, 214, 200) else T.CORAL))
	end
	Ui.new("UIGradient", { Color = ColorSequence.new(ridges), Parent = shell })
	local boss = disc(pivot, 20, T.GOLD, 3)
	Ui.stroke(3).Parent = boss
end

-- the 7-day streak track under the wheel
local function buildTrack(stage: Frame)
	local track = Ui.new("Frame", { Name = "Streak", Position = UDim2.fromOffset(12, 516), Size = UDim2.fromOffset(528, 112), BackgroundTransparency = 1, ZIndex = 3, Parent = stage })
	ui.trackTitle = Ui.label({ Position = UDim2.fromOffset(4, 0), Size = UDim2.new(1, -8, 0, 23), Text = "", TextColor3 = T.SAND, Parent = track })
	ui.cells = {}
	for d = 1, DailySpin.STREAK_DAYS do
		local last = d == DailySpin.STREAK_DAYS
		local cell = Ui.new("Frame", {
			Name = "Day" .. d,
			Position = UDim2.fromOffset((d - 1) * 74, 28),
			Size = UDim2.fromOffset(if last then 84 else 68, 82),
			BackgroundColor3 = WHITE,
			BorderSizePixel = 0,
			Parent = track,
		})
		Ui.corner(14).Parent = cell
		local border = Ui.new("UIStroke", { Thickness = 3, Color = T.INK, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = cell })
		local grad = Ui.new("UIGradient", { Rotation = 90, Parent = cell })
		local name = Ui.label({ Position = UDim2.new(0, 4, 0, 4), Size = UDim2.new(1, -8, 0, 19), Text = if last then "GOLDEN" else "DAY " .. d, StrokeThickness = 2, ZIndex = 2, Parent = cell })
		local icon = Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 52), Size = UDim2.fromOffset(42, 42), ZIndex = 2, Parent = cell }, if last then "👑" else "🎡")
		-- the stamp: a shell seal with a tick
		local stamp = disc(cell, 56, WHITE, 4, UDim2.new(0.5, 0, 0, 50))
		stamp.Rotation = -14
		stamp.Visible = false
		Ui.stroke(3, rgb(150, 30, 60)).Parent = stamp
		Ui.gradient(rgb(255, 142, 126), rgb(222, 62, 88)).Parent = stamp
		local ring = disc(stamp, 44, WHITE, 1)
		ring.BackgroundTransparency = 1
		Ui.new("UIStroke", { Thickness = 2, Color = T.CREAM, Transparency = 0.2, Parent = ring })
		Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(32, 32), TextColor3 = T.CREAM, ZIndex = 2, Parent = stamp }, "✓")
		local scale = Ui.new("UIScale", { Parent = stamp })
		ui.cells[d] = { frame = cell, border = border, grad = grad, name = name, icon = icon, stamp = stamp, stampScale = scale, last = last }
	end
end

-- one "earn a bonus spin" row
local function goalRow(parent: Frame, y: number, glyph: string, text: string, color: Color3): any
	local row = Ui.new("Frame", { Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, 44), BackgroundColor3 = rgb(16, 52, 76), BackgroundTransparency = 0.1, BorderSizePixel = 0, ZIndex = 2, Parent = parent })
	Ui.corner(13).Parent = row
	local border = Ui.new("UIStroke", { Thickness = 2.5, Color = T.INK, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = row })
	Ui.icon({ Position = UDim2.fromOffset(9, 6), Size = UDim2.fromOffset(32, 32), Parent = row }, glyph)
	local label = Ui.label({ Position = UDim2.fromOffset(50, 5), Size = UDim2.new(1, -168, 0, 22), Text = text, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 2, Parent = row })
	local bar, set = Ui.progress({ Position = UDim2.fromOffset(50, 30), Size = UDim2.new(1, -168, 0, 8), Parent = row }, color)
	local tag = Ui.new("Frame", { AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -8, 0.5, 0), Size = UDim2.fromOffset(98, 32), BackgroundColor3 = WHITE, BorderSizePixel = 0, Parent = row })
	Ui.corner(10).Parent = tag
	Ui.stroke(2.5).Parent = tag
	local tagGrad = Ui.gradient(WHITE, WHITE)
	tagGrad.Parent = tag
	local tagText = Ui.label({ Position = UDim2.fromScale(0.06, 0.12), Size = UDim2.fromScale(0.88, 0.76), StrokeThickness = 2, ZIndex = 2, Parent = tag })
	return { label = label, bar = bar, set = set, border = border, tagGrad = tagGrad, tagText = tagText }
end

local function buildSide(stage: Frame)
	local side = Ui.new("Frame", { Name = "Side", Position = UDim2.fromOffset(586, 12), Size = UDim2.fromOffset(480, 616), BackgroundTransparency = 1, ZIndex = 2, Parent = stage })
	ui.title = Ui.label({ Position = UDim2.fromOffset(0, 0), Size = UDim2.new(1, -84, 0, 64), Text = "DAILY SPIN", TextColor3 = T.GOLD, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 5, Parent = side })
	ui.subtitle = Ui.label({ Position = UDim2.fromOffset(2, 66), Size = UDim2.new(1, -10, 0, 28), Text = "", TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 2.5, Parent = side })

	-- the odds: the same table the server rolls
	local odds = Ui.new("Frame", { Name = "Odds", Position = UDim2.fromOffset(0, 104), Size = UDim2.new(1, 0, 0, 262), BackgroundColor3 = WHITE, BorderSizePixel = 0, ZIndex = 2, Parent = side })
	Ui.corner(18).Parent = odds
	Ui.stroke(4).Parent = odds
	Ui.thick(odds, rgb(40, 122, 134), 7, 4)
	Ui.shadow(odds, { Name = "Gloss", Inset = true, Color = WHITE, Transparency = 0.55, Offset = UDim2.fromOffset(0, 3) })
	Ui.gradient(rgb(40, 122, 134), rgb(18, 66, 94)).Parent = odds
	ui.oddsTitle = Ui.label({ Position = UDim2.fromOffset(16, 8), Size = UDim2.new(1, -32, 0, 24), Text = "", TextColor3 = T.SAND, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 2, Parent = odds })
	ui.odds = {}
	for i, s in SLICES do
		local col, row = (i - 1) // 5, (i - 1) % 5
		local f = Ui.new("Frame", {
			Position = UDim2.fromOffset(12 + col * 231, 38 + row * 43),
			Size = UDim2.fromOffset(225, 38),
			BackgroundColor3 = rgb(12, 42, 64),
			BackgroundTransparency = 0.25,
			BorderSizePixel = 0,
			Parent = odds,
		})
		Ui.corner(11).Parent = f
		local border = Ui.new("UIStroke", { Thickness = 2, Color = s.color, Transparency = 0.25, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = f })
		local chip = disc(f, 31, s.color, 1, UDim2.new(0, 20, 0.5, 0))
		Ui.stroke(2).Parent = chip
		Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.72, 0.72), Parent = chip }, s.icon)
		local name = Ui.label({ Position = UDim2.new(0, 42, 0.5, -11), Size = UDim2.new(1, -94, 0, 22), TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 2, Parent = f })
		local pct = Ui.label({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -8, 0.5, 0), Size = UDim2.fromOffset(42, 24), TextColor3 = T.GOLD, TextXAlignment = Enum.TextXAlignment.Right, StrokeThickness = 2, Parent = f })
		ui.odds[i] = { name = name, pct = pct, chip = chip, border = border }
	end

	-- bonus spins you can earn today
	local goals = Ui.new("Frame", { Position = UDim2.fromOffset(0, 378), Size = UDim2.new(1, 0, 0, 98), BackgroundTransparency = 1, ZIndex = 2, Parent = side })
	ui.goalPlay = goalRow(goals, 0, "⏰", "Play 15 minutes", T.SKY)
	ui.goalEgg = goalRow(goals, 52, "🥚", "Bring an egg home from the sea", T.CORAL)

	-- the button (in a holder: Ui.button scales itself on hover, the holder does the pulse)
	local press = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 551), Size = UDim2.new(1, 0, 0, 112), BackgroundTransparency = 1, ZIndex = 3, Parent = side })
	ui.pressScale = Ui.new("UIScale", { Parent = press })
	local b = Ui.button({ Name = "SpinButton", Size = UDim2.fromScale(1, 1), Text = "" }, T.GREEN)
	b.Parent = press
	local pad = b:FindFirstChildOfClass("UIPadding")
	if pad then
		pad:Destroy()
	end
	local corner = b:FindFirstChildOfClass("UICorner")
	if corner then
		corner.CornerRadius = UDim.new(0, 26)
	end
	ui.spin = b
	ui.spinText = Ui.label({ Position = UDim2.new(0.05, 0, 0, 10), Size = UDim2.new(0.9, 0, 0, 58), Text = "SPIN!", StrokeThickness = 4, ZIndex = 2, Parent = b })
	ui.spinSub = Ui.label({ Position = UDim2.new(0.05, 0, 0, 71), Size = UDim2.new(0.9, 0, 0, 28), Text = "", StrokeThickness = 2.5, ZIndex = 2, Parent = b })

	local close = Ui.button({ Name = "Close", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 0, 0, 0), Size = UDim2.fromOffset(66, 66), Text = "X", ZIndex = 4 }, T.RED, function()
		SpinWheel.close()
	end)
	close.Parent = side
	local cc = close:FindFirstChildOfClass("UICorner")
	if cc then
		cc.CornerRadius = UDim.new(0.5, 0)
	end
end

local function fit()
	if not ui.fit then
		return
	end
	-- (the camera's size: a gui that is switched off keeps the size it had when it was last on)
	local cam = workspace.CurrentCamera
	local area = if cam then cam.ViewportSize else gui.AbsoluteSize
	if area.Y < 10 then
		return
	end
	local s = math.clamp(math.min((area.X - 24) / W, (area.Y - 14) / H), 0.35, 1.4)
	ui.scale = s
	ui.fit.Scale = s
	if ui.cardFit then
		ui.cardFit.Scale = s
	end
end

local function build()
	-- a dark sea behind the stage; it also catches clicks, so nothing underneath gets pressed
	local back = Ui.new("TextButton", { Name = "Back", Text = "", AutoButtonColor = false, Selectable = false, Modal = true, Size = UDim2.fromScale(1, 1), BackgroundColor3 = WHITE, BackgroundTransparency = 1, BorderSizePixel = 0, Parent = gui })
	Ui.new("UIGradient", { Color = ColorSequence.new(rgb(20, 74, 104), rgb(26, 12, 44)), Rotation = 90, Parent = back })
	ui.back = back
	ui.bubbles = {}
	for i = 1, if LOW then 6 else 14 do
		local size = 14 + (i * 37) % 46
		local bubble = disc(back, size, WHITE, 1)
		bubble.BackgroundTransparency = 0.94
		Ui.new("UIStroke", { Thickness = 2, Color = T.CREAM, Transparency = 0.7, Parent = bubble })
		ui.bubbles[i] = { frame = bubble, x = (i * 0.381) % 1, y = (i * 0.273) % 1, v = 0.03 + (i % 5) * 0.012 }
	end

	local stage = Ui.new("Frame", { Name = "Stage", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(W, H), BackgroundTransparency = 1, ZIndex = 2, Parent = back })
	ui.stage = stage
	ui.fit = Ui.new("UIScale", { Parent = stage })
	buildWheel(stage)
	buildTrack(stage)
	buildSide(stage)
	-- full-screen layer for the prize card, rays and confetti
	ui.fx = Ui.new("Frame", { Name = "Fx", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 5, Parent = back })
	fit()
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	ui.spin.Activated:Connect(function()
		SpinWheel.spin()
	end)
	ui.pearl.Activated:Connect(function()
		SpinWheel.spin()
	end)
end

---------------------------------------------------------------------------
-- Drawing the state
---------------------------------------------------------------------------
local paintedGolden: boolean? = nil
local stopRays: (() -> ())? = nil

local function paint(golden: boolean)
	if stopRays and (not golden or not isOpen) then
		stopRays()
		stopRays = nil
	end
	if golden and isOpen and not stopRays then
		stopRays = Effects.rays(ui.rayHost, rgb(255, 214, 96), 9)
	end
	if paintedGolden == golden then
		return
	end
	paintedGolden = golden
	for i in SLICES do
		local colors = shade(sliceColor(i, golden))
		for _, g in ui.blades[i] do
			g.Color = colors
		end
		ui.texts[i].TextColor3 = if golden and i == 1 then T.GOLD else T.CREAM
	end
	ui.rimGradient.Color = if golden
		then ColorSequence.new({
			ColorSequenceKeypoint.new(0, rgb(255, 250, 214)),
			ColorSequenceKeypoint.new(0.4, rgb(255, 202, 66)),
			ColorSequenceKeypoint.new(1, rgb(196, 112, 20)),
		})
		else ColorSequence.new({
			ColorSequenceKeypoint.new(0, rgb(255, 196, 172)),
			ColorSequenceKeypoint.new(0.45, T.CORAL),
			ColorSequenceKeypoint.new(1, rgb(190, 62, 96)),
		})
	ui.title.Text = if golden then "GOLDEN SPIN" else "DAILY SPIN"
	ui.oddsTitle.Text = if golden then "GOLDEN PRIZES AND CHANCES" else "PRIZES AND CHANCES"
end

local function setTag(row: any, text: string, color: Color3)
	row.tagText.Text = text
	row.tagGrad.Color = ColorSequence.new(color:Lerp(WHITE, 0.25), color:Lerp(T.INK, 0.18))
end

-- the parts that change every second: play time and the countdown
local function renderClock()
	local state = Store.state
	if not view or not state or not ui.stage then
		return
	end
	local now = Store.serverNow()
	local need = DailySpin.PLAY_SECONDS
	local played = math.clamp(view.play + now - state.serverTime, 0, need)
	if view.gotPlay then
		ui.goalPlay.label.Text = "Play 15 minutes"
		ui.goalPlay.set(1)
	else
		ui.goalPlay.label.Text = string.format("Play 15 minutes  (%s left)", Format.time(math.ceil(need - played)))
		ui.goalPlay.set(played / need)
	end
	if not hold and spinsLeft() == 0 then
		ui.spinSub.Text = "Next free spin in " .. Format.time(math.max(0, view.nextAt - now))
	end
end

local function render()
	local state = Store.state
	if not ui.stage or hold or not state or not view then
		return
	end
	local golden = view.free and view.golden
	paint(golden)
	for i, s in SLICES do
		local d = DailySpin.describe(i, golden, state.income or 0, state.rebirths or 0)
		ui.texts[i].Text = d.short
		local row = ui.odds[i]
		row.name.Text = if s.kind == "jackpot" then "JACKPOT" else d.name
		row.pct.Text = DailySpin.odds(i, golden) .. "%"
		row.name.TextColor3 = if s.kind == "jackpot" then T.GOLD else T.CREAM
	end

	-- the streak track
	local streak = view.streak
	local done = DailySpin.cycleDay(streak)
	if view.free and done == DailySpin.STREAK_DAYS then
		done = 0 -- a full week is behind you: a new track starts today
	end
	for d, cell in ui.cells do
		local isDone, isNext = d <= done, d == done + 1
		cell.stamp.Visible = isDone
		cell.stampScale.Scale = 1
		cell.icon.TextTransparency = if isDone then 0.75 else 0
		local c = if cell.last then rgb(255, 190, 60) elseif isDone then rgb(60, 150, 150) elseif isNext then T.CORAL else rgb(38, 88, 112)
		cell.grad.Color = ColorSequence.new(c:Lerp(WHITE, 0.2), c:Lerp(T.INK, 0.3))
		cell.border.Color = if isNext and view.free then T.CREAM else T.INK
		cell.border.Thickness = if isNext and view.free then 4 else 3
		cell.next = isNext and view.free
	end
	if streak > 0 then
		local left = DailySpin.STREAK_DAYS - done
		ui.trackTitle.Text = if left == 0
			then string.format("%d-DAY STREAK! A new week starts tomorrow", streak)
			else string.format("%d-DAY STREAK!  %s to the GOLDEN SPIN", streak, if left == 1 then "1 more day" else left .. " more days")
	else
		ui.trackTitle.Text = "Spin 7 days in a row for a GOLDEN SPIN"
	end

	-- headline
	local bonus = view.bonus
	if golden then
		ui.subtitle.Text = "Day 7! Much better prizes on this one."
	elseif view.free and view.lost > 1 then
		ui.subtitle.Text = string.format("Your %d-day streak swam away. Let's start a new one!", view.lost)
	elseif view.free then
		ui.subtitle.Text = string.format("Day %d: your free spin is ready!", done + 1)
	elseif bonus > 0 then
		ui.subtitle.Text = if bonus == 1 then "You have 1 bonus spin!" else "You have " .. bonus .. " bonus spins!"
	elseif done == DailySpin.STREAK_DAYS - 1 then
		ui.subtitle.Text = "Come back tomorrow for your GOLDEN SPIN!"
	else
		ui.subtitle.Text = "Come back tomorrow for the next one!"
	end

	-- the button
	local ready = spinsLeft() > 0
	Ui.tint(ui.spin, if not ready then T.GREY elseif golden then T.GOLD elseif view.free then rgb(84, 214, 112) else T.PURPLE)
	ui.spinText.Text = if ready then "SPIN!" else "SEE YOU SOON!"
	if golden then
		ui.spinSub.Text = "GOLDEN SPIN" .. (if bonus > 0 then "  +" .. bonus .. " bonus" else "")
	elseif view.free then
		ui.spinSub.Text = "FREE" .. (if bonus > 0 then "  +" .. bonus .. " bonus" else "")
	elseif bonus > 0 then
		ui.spinSub.Text = "BONUS SPIN x" .. bonus
	end

	-- bonus goals
	for _, g in { { ui.goalPlay, view.gotPlay }, { ui.goalEgg, view.gotEgg } } do
		local row, got = g[1], g[2]
		setTag(row, if got then "DONE ✓" else "+1 SPIN", if got then rgb(76, 186, 104) else T.PURPLE)
		row.border.Color = if got then rgb(76, 186, 104) else T.INK
	end
	ui.goalEgg.set(if view.gotEgg then 1 else 0)
	renderClock()
end

---------------------------------------------------------------------------
-- Every frame while the window is open
---------------------------------------------------------------------------
local shownBlur = -1
local shownBulbs = -1

local function setBlur(a: number)
	a = math.floor(a * 12 + 0.5) / 12 -- a few steps are enough, and most frames then write nothing
	if a == shownBlur then
		return
	end
	shownBlur = a
	ui.blur.BackgroundTransparency = 1 - a * 0.22
	for i in SLICES do
		ui.icons[i].TextTransparency = a * 0.5
		ui.texts[i].TextTransparency = a * 0.6
		local stroke = ui.texts[i]:FindFirstChildOfClass("UIStroke")
		if stroke then
			stroke.Transparency = a * 0.75
		end
	end
end

local function updateBulbs(now: number)
	local golden = paintedGolden == true
	local still = calm()
	local step
	if bulbMode == "win" then
		step = if still then 0 else math.floor((now - phaseAt) * 5) % 2 -- small lights: 2.5 blinks a second
	elseif bulbMode == "spin" then
		step = math.floor(now * (if still then 4 else 14)) % 60
	else
		step = math.floor(now * (if still then 2 else 5)) % 60
	end
	local key = step + (if golden then 1000 else 0) + (if bulbMode == "win" then 2000 elseif bulbMode == "spin" then 4000 else 0)
	if key == shownBulbs then
		return
	end
	shownBulbs = key
	local on = if golden then rgb(255, 255, 236) else rgb(255, 240, 150)
	local off = if golden then rgb(168, 92, 24) else rgb(150, 52, 84)
	for k, bulb in ui.bulbs do
		local lit
		if bulbMode == "win" then
			lit = still or (k + step) % 2 == 0
		elseif bulbMode == "spin" then
			lit = (k - step) % 5 < 2 -- pairs of lights running clockwise with the wheel
		else
			lit = (k - step) % 4 ~= 0 -- one dark gap wandering round
		end
		bulb.BackgroundColor3 = if lit then on else off
	end
end

-- how far the wheel has gone t seconds after launch, and how fast it is going
local function travel(t: number): (number, number)
	if t < ACCEL then
		return topSpeed * t * t / (2 * ACCEL), topSpeed * t / ACCEL
	end
	local left = 1 - math.min((t - ACCEL) / COAST, 1)
	return topSpeed * ACCEL / 2 + topSpeed * COAST / (POWER + 1) * (1 - left ^ (POWER + 1)), topSpeed * left ^ POWER
end

local function launch()
	local i = result.index
	-- where in the slice it stops, in degrees from its middle (a slice is +-18 wide). Next to the
	-- jackpot it often stops close to that side; the jackpot itself only just makes it in.
	local off
	if i == 1 then
		off = -13.5 + math.random() * 2
	elseif i == 2 and math.random() < 0.6 then
		off = 12.5 + math.random() * 2
	elseif i == #SLICES and math.random() < 0.6 then
		off = -12.5 - math.random() * 2
	else
		off = (math.random() - 0.5) * 24
	end
	local target = -(i - 1) * STEP + off
	local atLeast = rot + (if calm() then 720 else 2160)
	goalRot = target + 360 * math.ceil((atLeast - target) / 360)
	fromRot = rot
	topSpeed = (goalRot - fromRot) / (ACCEL / 2 + COAST / (POWER + 1))
	phase = "run"
	phaseAt = os.clock()
	bulbMode = "spin"
	heartbeat = false
	sfx("whoosh", { volume = 0.8 })
	if Music.duck then
		Music.duck(0.45, DailySpin.SPIN_SECONDS)
	end
end

local finish: () -> () -- below
local giveUp: () -> ()

local function step(dt: number)
	dt = math.min(dt, 1 / 20)
	local now = os.clock()
	local still = calm()

	-- 1) the wheel
	if phase == "wind" then
		local t = now - phaseAt
		local pull = 1 - math.cos(math.min(t / WIND, 1) * math.pi)
		rot = fromRot - pull * 12 -- 24 degrees back
		if t >= WIND then
			if not still then
				rot += math.sin(now * 46) * 0.35 -- straining against the spring
			end
			if result then
				launch()
			elseif t > 6 then
				giveUp()
			end
		end
	elseif phase == "run" then
		local t = now - phaseAt
		if t >= ACCEL + COAST then
			rot = goalRot
			speed = 0
			phase = "idle"
			rest = rot
			task.spawn(finish)
		else
			local gone, v = travel(t)
			rot = fromRot + gone
			speed = v
			-- the last slice before it stops: hold your breath
			if not heartbeat and goalRot - rot < 34 then
				heartbeat = true
				sfx("heartbeat", { volume = 0.7 })
			end
		end
	else
		speed = 0
		local sway = if hold or still then 0 else math.sin(now * 0.9) * 2.2
		rot += (rest + sway - rot) * (1 - math.exp(-dt * 3))
	end
	ui.spinner.Rotation = rot % 360

	-- 2) pegs: a tick for each one that passes, higher when it is fast
	local half = STEP / 2
	local peg = math.floor((rot + half) / STEP)
	if peg ~= lastPeg then
		lastPeg = peg
		if phase ~= "idle" and now - lastTickAt > 0.042 then
			lastTickAt = now
			local quick = math.clamp(speed / 1400, 0, 1)
			sfx("tick", { pitch = 0.85 + quick * 0.9, volume = 0.75 - quick * 0.3 })
		end
	end
	-- the peg pushes the pointer's tip along until it slips off, then the pointer springs back
	local since = (rot + half) % STEP -- degrees since the last peg was right under it
	local push = 0
	if since > STEP - 4 then
		push = (since - (STEP - 4)) / 9
	elseif since < 5 then
		push = (since + 4) / 9
	end
	local sub = dt / 2
	for _ = 1, 2 do
		pointerVel += (-pointer * 620 - pointerVel * 17) * sub
		pointer += pointerVel * sub
	end
	if push > 0 and pointer > -push * 27 then
		pointer = -push * 27
		pointerVel = 0
	end
	ui.pointer.Rotation = math.clamp(pointer, -34, 16)

	setBlur(if still then 0 else math.clamp((speed - 420) / 900, 0, 1))
	updateBulbs(now)

	-- 3) small stuff: bubbles, the pulsing button, today's cell on the track
	for _, b in ui.bubbles do
		b.y -= b.v * dt
		if b.y < -0.08 then
			b.y = 1.08
		end
		b.frame.Position = UDim2.fromScale(b.x + math.sin(now * 0.7 + b.x * 20) * 0.008, b.y)
	end
	local ready = phase == "idle" and not hold and spinsLeft() > 0
	ui.pressScale.Scale = if ready and not still then 1 + math.max(0, math.sin(now * 4.2)) * 0.035 else 1
	for _, cell in ui.cells do
		if cell.next then
			cell.border.Transparency = if still then 0 else 0.35 + math.sin(now * 4.2) * 0.35
		else
			cell.border.Transparency = 0
		end
	end
end

---------------------------------------------------------------------------
-- Winning
---------------------------------------------------------------------------
-- how big the moment is: 1 = nice, 2 = great, 3 = jackpot
local function grade(res: any): number
	local s = SLICES[res.index]
	if s.kind == "jackpot" then
		return 3
	elseif s.id == "bigCash" or s.id == "bigShells" or s.id == "bigGift" or (s.kind == "gift" and res.golden) then
		return 2
	end
	return 1
end

local BLURB = {
	Speed = "2x Speed from training for %d minutes",
	Luck = "2x roll luck for %d minutes",
	HatchRush = "Eggs you set hatch 25%% faster for %d minutes",
}

-- the headline and the line under it on the prize card
local function prizeText(res: any): (string, string)
	local s = SLICES[res.index]
	if s.kind == "cash" then
		return "+" .. Format.cash(res.amount), "Straight into your pocket!"
	elseif s.kind == "shells" then
		return "+" .. res.amount .. " Seashells", "Spend them on potions or faster hatching"
	elseif s.kind == "potion" then
		return s.name, string.format(BLURB[s.potion] or "%d minutes", math.floor(res.amount / 60))
	elseif s.kind == "gift" then
		return res.name, "What's inside? Let's see..."
	end
	return res.name, "The biggest prize on the wheel!"
end

local function wonToast(res: any)
	Hud.notify("Daily Spin: " .. res.name .. "!", SLICES[res.index].color:Lerp(WHITE, 0.3), "big")
end

-- The prize card. Yields until it is collected (or closes by itself).
local function showPrize(res: any, id: number)
	local s = SLICES[res.index]
	local g = grade(res)
	local color = if g == 3 or res.golden then T.GOLD else s.color
	local layer = Ui.new("TextButton", { Name = "Prize", Text = "", AutoButtonColor = false, Selectable = false, Size = UDim2.fromScale(1, 1), BackgroundColor3 = rgb(10, 10, 30), BackgroundTransparency = 1, BorderSizePixel = 0, Parent = ui.fx })
	TweenService:Create(layer, TweenInfo.new(0.2), { BackgroundTransparency = 0.35 }):Play()
	local stop = Effects.rays(layer, color:Lerp(WHITE, 0.15), 7 + g * 2)

	local card = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(470, 430), BackgroundTransparency = 1, ZIndex = 3, Parent = layer })
	ui.cardFit = Ui.new("UIScale", { Scale = ui.scale or 1, Parent = card })
	local body = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), BackgroundColor3 = WHITE, BorderSizePixel = 0, Parent = card })
	Ui.corner(28).Parent = body
	Ui.stroke(5).Parent = body
	Ui.new("UIGradient", { Color = ColorSequence.new(color:Lerp(rgb(34, 118, 130), 0.45), rgb(18, 58, 88)), Rotation = 90, Parent = body })
	local trim = Ui.new("Frame", { Position = UDim2.fromOffset(9, 9), Size = UDim2.new(1, -18, 1, -18), BackgroundTransparency = 1, Parent = body })
	Ui.corner(21).Parent = trim
	Ui.new("UIStroke", { Thickness = 3, Color = color:Lerp(WHITE, 0.4), Transparency = 0.15, Parent = trim })
	local title = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 6), Size = UDim2.new(1.12, 0, 0, 74), Text = if g == 3 then "JACKPOT!!!" elseif res.golden then "GOLDEN WIN!" elseif g == 2 then "BIG WIN!" else "YOU WON!", TextColor3 = T.GOLD, Rotation = -3, StrokeThickness = 6, ZIndex = 4, Parent = body })
	local art = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 142), Size = UDim2.fromOffset(190, 190), BackgroundTransparency = 1, ZIndex = 2, Parent = body })
	Ui.glow(art, color)
	local icon = Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.52), Size = UDim2.fromScale(0.66, 0.66), ZIndex = 2, Parent = art }, s.icon)
	local head, sub = prizeText(res)
	local name = Ui.label({ Position = UDim2.new(0.05, 0, 0, 238), Size = UDim2.new(0.9, 0, 0, 58), Text = head, StrokeThickness = 4, ZIndex = 2, Parent = body })
	Ui.label({ Position = UDim2.new(0.06, 0, 0, 298), Size = UDim2.new(0.88, 0, 0, 27), Text = sub, TextColor3 = T.SAND, StrokeThickness = 2, ZIndex = 2, Parent = body })

	local done = false
	local isGift = s.kind == "gift"
	if isGift then
		-- the server opens the chest on top of this in a moment, so there is nothing to press
		Ui.label({ Position = UDim2.new(0.1, 0, 0, 350), Size = UDim2.new(0.8, 0, 0, 34), Text = "Opening...", StrokeThickness = 2.5, ZIndex = 2, Parent = body })
	else
		local collect = Ui.button({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 338), Size = UDim2.fromOffset(270, 70), Text = "COLLECT", ZIndex = 3 }, rgb(84, 214, 112), function()
			done = true
		end)
		collect.Parent = body
		if UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
			GuiService.SelectedObject = collect
		end
	end

	-- entrance
	local pop = Ui.new("UIScale", { Scale = 0.3, Parent = body })
	TweenService:Create(pop, TweenInfo.new(0.42, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	Ui.pop(title)
	if not calm() then
		TweenService:Create(icon, TweenInfo.new(0.9, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Position = UDim2.fromScale(0.5, 0.46), Rotation = 7 }):Play()
	end
	local bits = ({ 26, 55, 120 })[g]
	Effects.confetti(layer, { color, WHITE, T.CORAL, T.GOLD, T.SKY }, bits)
	if g == 3 then
		task.delay(0.9, function()
			if layer.Parent then
				Effects.confetti(layer, { T.GOLD, WHITE, T.CORAL }, 70)
			end
		end)
	end
	-- cash counts up
	if s.kind == "cash" then
		task.spawn(function()
			local t0 = os.clock()
			while name.Parent and os.clock() - t0 < 0.7 do
				local k = (os.clock() - t0) / 0.7
				name.Text = "+" .. Format.cash(math.floor(res.amount * (1 - (1 - k) ^ 3)))
				RunService.RenderStepped:Wait()
			end
			if name.Parent then
				name.Text = head
				Ui.pop(name)
				sfx("coin")
			end
		end)
	end

	local t0 = os.clock()
	local closeAfter = if isGift then 2.4 else 14
	-- a tap anywhere also collects, once you have had a moment to read it
	layer.Activated:Connect(function()
		if not isGift and os.clock() - t0 > 0.8 then
			done = true
		end
	end)
	while not done and openId == id and os.clock() - t0 < closeAfter do
		task.wait(0.05)
	end
	ui.cardFit = nil
	stop()
	if openId == id then
		TweenService:Create(pop, TweenInfo.new(0.16, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Scale = 0 }):Play()
		TweenService:Create(layer, TweenInfo.new(0.2), { BackgroundTransparency = 1 }):Play()
		task.wait(0.2)
	end
	layer:Destroy()
end

-- a gift slice: the chest reveal (client/MiniGames) plays on top; wait for it to end
local function waitForChests(id: number)
	local games = playerGui:FindFirstChild("MiniGames")
	if not games then
		return
	end
	local t0, clearSince = os.clock(), os.clock()
	while openId == id and os.clock() - t0 < 25 do
		if games:FindFirstChild("ChestReveal") then
			clearSince = os.clock()
		elseif os.clock() - clearSince > (if clearSince - t0 < 0.1 then 2.5 else 0.7) then
			return
		end
		task.wait(0.1)
	end
end

-- THUNK: today's stamp lands on the streak track
local function stampDay(day: number, id: number)
	local cell = ui.cells[day]
	if not cell or not cell.stamp.Visible then
		return
	end
	local stamp, scale = cell.stamp, cell.stampScale
	cell.frame.ZIndex = 5
	stamp.Rotation = 24
	scale.Scale = 3.4
	stamp.BackgroundTransparency = 0.5
	local slam = TweenInfo.new(0.2, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	TweenService:Create(stamp, slam, { Rotation = -14, BackgroundTransparency = 0 }):Play()
	TweenService:Create(scale, slam, { Scale = 0.88 }):Play()
	task.wait(0.2)
	TweenService:Create(scale, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	sfx("thud")
	-- a ring of ink bursts out from under it
	local ring = disc(cell.frame, 56, WHITE, 3, stamp.Position)
	ring.BackgroundTransparency = 1
	local line = Ui.new("UIStroke", { Thickness = 6, Color = T.CREAM, Parent = ring })
	TweenService:Create(ring, TweenInfo.new(0.4, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = UDim2.fromOffset(130, 130) }):Play()
	TweenService:Create(line, TweenInfo.new(0.4), { Transparency = 1, Thickness = 1 }):Play()
	task.delay(0.45, function()
		ring:Destroy()
		cell.frame.ZIndex = 1
	end)
	if not calm() then
		for k = 5, 0, -1 do
			if openId ~= id then
				break
			end
			ui.stage.Position = UDim2.new(0.5, math.random(-k, k), 0.5, math.random(-k, k))
			task.wait(0.025)
		end
		ui.stage.Position = UDim2.fromScale(0.5, 0.5)
	end
	sfx("chime")
end

local function release()
	hold = false
	result = nil
	bulbMode = "idle"
	render()
end

-- the wheel has stopped
finish = function()
	local id = openId
	local res = result
	if not res then
		release()
		return
	end
	revealed = true
	Store.request("Sync") -- now the new cash / Seashells may show
	local g = grade(res)
	local s = SLICES[res.index]
	ui.texts[res.index].Text = res.short
	bulbMode = "win"
	phaseAt = os.clock()
	-- the slice lights up with a pulse, the wheel jumps
	local bright = shade(s.color:Lerp(WHITE, if res.golden then 0.65 else 0.5))
	local normal = shade(sliceColor(res.index, res.golden))
	sfx(if g == 3 then "jackpot" elseif g == 2 then "bigReward" else "reward")
	shake(0.25 * g, 0.25 + 0.15 * g)
	ui.holderScale.Scale = 1.05
	TweenService:Create(ui.holderScale, TweenInfo.new(0.5, Enum.EasingStyle.Elastic, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	if g == 3 and Impact.frames then
		-- the one time the wheel gets real impact frames
		if Impact.fovKick and not calm() then
			Impact.fovKick(-8, 0.5)
		end
		local size = ui.fx.AbsoluteSize
		local at = ui.holder.AbsolutePosition + ui.holder.AbsoluteSize / 2 - ui.fx.AbsolutePosition
		pcall(Impact.frames, ui.fx, { color = T.GOLD, center = UDim2.fromScale(at.X / math.max(size.X, 1), at.Y / math.max(size.Y, 1)), strength = 1 })
	end
	for k = 1, if calm() then 1 else 5 do
		if openId ~= id then
			break
		end
		for _, grad in ui.blades[res.index] do
			grad.Color = if k % 2 == 1 then bright else normal
		end
		task.wait(0.19)
	end
	if openId == id then
		showPrize(res, id)
	end
	-- back to the slice's own colour (unless the window was reopened and repainted meanwhile)
	if paintedGolden == res.golden then
		for _, grad in ui.blades[res.index] do
			grad.Color = normal
		end
	end
	if openId ~= id then
		return -- close() has already tidied up
	end
	if s.kind == "gift" then
		waitForChests(id)
		if openId ~= id then
			return
		end
	end
	release()
	if res.free then
		-- (the state with today's stamp arrived long ago, right after the wheel stopped)
		stampDay(DailySpin.cycleDay(res.streak), id)
	end
	if openId == id and UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
		GuiService.SelectedObject = ui.spin
	end
end

giveUp = function()
	phase = "idle"
	rest = fromRot
	sfx("error")
	Hud.notify("The wheel got stuck. Try again!", rgb(255, 200, 80))
	Store.request("Sync")
	release()
end

---------------------------------------------------------------------------
-- Pressing SPIN
---------------------------------------------------------------------------
local function refuse()
	sfx("error")
	-- a little "no" wiggle, and a nod to the goals that earn a spin
	local press = ui.pressScale.Parent
	task.spawn(function()
		for _, x in { -9, 8, -6, 4, 0 } do
			press.Position = UDim2.new(0.5, x, 0, 551)
			task.wait(0.04)
		end
	end)
	for _, row in { ui.goalPlay, ui.goalEgg } do
		row.border.Color = T.CREAM
	end
	task.delay(0.6, render)
end

function SpinWheel.spin()
	if not isOpen or hold or phase ~= "idle" then
		return
	end
	if spinsLeft() < 1 then
		refuse()
		return
	end
	hold = true
	result = nil
	revealed = false
	phase = "wind"
	phaseAt = os.clock()
	fromRot = rot
	bulbMode = "spin"
	ui.spinText.Text = "GOOD LUCK!"
	ui.spinSub.Text = "Round and round..."
	Ui.tint(ui.spin, T.GREY)
	sfx("spinStart")
	Store.request("Spin")
end

local function onResult(res: any)
	if type(res) ~= "table" then
		return
	end
	if res.error then
		if result or phase == "run" then
			return -- a doubled press: the real answer is already here
		end
		if phase == "wind" then
			phase = "idle"
			rest = fromRot
			release()
		end
		Hud.notify(res.error, rgb(255, 200, 80))
		return
	end
	if not SLICES[res.index] then
		return
	end
	if phase == "wind" then
		result = res
	else
		wonToast(res) -- the window was closed (or gave up) in the meantime: just say what it was
	end
end
-- (the server makes this remote after building the map: don't hold up the rest of the client)
task.spawn(function()
	Store.Remotes:WaitForChild("Spin", 300).OnClientEvent:Connect(onResult)
end)

---------------------------------------------------------------------------
-- Opening and closing
---------------------------------------------------------------------------
local frameConn: RBXScriptConnection? = nil
local playerListWasOn = false

local function closeOthers()
	Ui.closeWindows()
	for _, name in { "Panels", "PassShop", "HatchPanel", "Settings" } do
		local mod = optional(name)
		for _, fn in { "close", "closeEmotes" } do
			if type(mod[fn]) == "function" then
				pcall(mod[fn])
			end
		end
	end
end

function SpinWheel.open()
	if isOpen then
		return
	end
	if not ui.stage then
		build()
	end
	closeOthers()
	isOpen = true
	openId += 1
	gui.Enabled = true
	fit()
	hold = false
	phase = "idle"
	bulbMode = "idle"
	shownBulbs = -1
	rest = rot
	lastPeg = math.floor((rot + STEP / 2) / STEP)
	render()
	-- the player list sits where the close button is
	local ok, on = pcall(StarterGui.GetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.PlayerList)
	playerListWasOn = ok and on == true
	if playerListWasOn then
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.PlayerList, false)
	end

	ui.back.BackgroundTransparency = 1
	TweenService:Create(ui.back, TweenInfo.new(0.25), { BackgroundTransparency = 0.12 }):Play()
	ui.stage.Position = UDim2.fromScale(0.5, 0.5)
	-- the wheel rolls in from the left, the rest pops up
	if calm() then
		ui.holderScale.Scale = 1
	else
		ui.holderScale.Scale = 0.35
		TweenService:Create(ui.holderScale, TweenInfo.new(0.5, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
		rot = rest - 150 -- (the idle motion eases it back to `rest`)
		ui.fit.Scale = (ui.scale or 1) * 0.9
		TweenService:Create(ui.fit, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = ui.scale or 1 }):Play()
	end
	sfx("open")
	if frameConn then
		frameConn:Disconnect()
	end
	frameConn = RunService.RenderStepped:Connect(step)
	if UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
		GuiService.SelectedObject = ui.spin
	end
end

function SpinWheel.close()
	if not isOpen then
		return
	end
	isOpen = false
	openId += 1
	if frameConn then
		frameConn:Disconnect()
		frameConn = nil
	end
	-- left in the middle of a spin: the prize is already yours, so just say what it was
	if result and not revealed then
		wonToast(result)
	end
	result = nil
	hold = false
	phase = "idle"
	speed = 0
	rest = rot
	setBlur(0)
	if stopRays then
		stopRays()
		stopRays = nil
	end
	local selected = GuiService.SelectedObject
	if selected and selected:IsDescendantOf(gui) then
		GuiService.SelectedObject = nil
	end
	if playerListWasOn then
		playerListWasOn = false
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.PlayerList, true)
	end
	Store.request("Sync")
	sfx("close")
	gui.Enabled = false
end

function SpinWheel.toggle()
	if isOpen then
		SpinWheel.close()
	else
		SpinWheel.open()
	end
end

function SpinWheel.isOpen(): boolean
	return isOpen
end

UserInputService.InputBegan:Connect(function(input)
	if isOpen and input.KeyCode == Enum.KeyCode.ButtonB then
		SpinWheel.close()
	end
end)
player:GetAttributeChangedSignal("InMiniGame"):Connect(function()
	if player:GetAttribute("InMiniGame") then
		SpinWheel.close() -- a round is starting
	end
end)
-- prompts that open a window without an "Opens" attribute
local WINDOW_PROMPTS = { BigTankPrompt = true, SellPrompt = true, DecorShopPrompt = true, TankPrompt = true }
ProximityPromptService.PromptTriggered:Connect(function(prompt)
	local opens = prompt:GetAttribute("Opens")
	if opens == "Spin" then
		SpinWheel.open()
	elseif opens or WINDOW_PROMPTS[prompt.Name] then
		SpinWheel.close()
	end
end)

---------------------------------------------------------------------------
-- HUD button with a red "!" while a spin is waiting
---------------------------------------------------------------------------
local menuButton = Hud.menuButtons.Spin
if not menuButton then
	menuButton = Hud.addMenuButton("Spin", "Spin", rgb(255, 120, 150), SpinWheel.toggle)
	Ui.menuIcon(menuButton, "🎡")
end
-- the HUD draws the dot itself (Hud.setDot); without that, a small one of our own
local dot: Frame? = nil
if not Hud.setDot then
	dot = Ui.new("Frame", { Name = "Ready", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, -4, 0, 4), Size = UDim2.fromOffset(20, 20), BackgroundColor3 = rgb(255, 70, 70), BorderSizePixel = 0, Visible = false, ZIndex = 6, Parent = menuButton })
	round(dot :: Frame)
	Ui.stroke(2).Parent = dot
	Ui.label({ Size = UDim2.fromScale(1, 1), Text = "!", ZIndex = 7, Parent = dot })
end
local function setDot(left: number)
	if Hud.setDot then
		Hud.setDot("Spin", left > 0, if left > 1 then tostring(left) else "!")
	elseif dot then
		dot.Visible = left > 0
	end
end

---------------------------------------------------------------------------
-- The big wheel on the beach (server/Map/SpinWheelProp): turns slowly, its bulbs chase, and a
-- sign floats over it while you have a spin. It may stream out and back in at any time.
---------------------------------------------------------------------------
local prop: { model: Model, turn: BasePart, base: CFrame, pos: Vector3, bulbs: { { part: BasePart, n: number } }, sign: BillboardGui }? = nil
local propNear = false
local propBulbStep = -1
local PROP_FAR = if LOW then 170 else 300

local function findProp()
	if prop and prop.model:IsDescendantOf(workspace) and prop.turn.Parent then
		return
	end
	prop = nil
	local map = workspace:FindFirstChild("Map")
	local m = map and map:FindFirstChild("DailySpinWheel")
	local mount = m and m:FindFirstChild("Mount")
	local turn = m and m:FindFirstChild("Turn")
	if not (m and m:IsA("Model") and mount and mount:IsA("BasePart") and turn and turn:IsA("BasePart")) then
		return
	end
	local bulbs = {}
	for _, p in m:GetChildren() do
		if p.Name == "Bulb" and p:IsA("BasePart") then
			table.insert(bulbs, { part = p, n = p:GetAttribute("N") or 1 })
		end
	end
	local sign = Ui.new("BillboardGui", { Name = "SpinReady", Size = UDim2.fromScale(13, 2.6), StudsOffsetWorldSpace = Vector3.new(0, 17.5, 0), MaxDistance = 170, LightInfluence = 0, Enabled = false, Parent = mount })
	Ui.label({ Name = "T", Size = UDim2.fromScale(1, 1), Text = "FREE SPIN READY!", TextColor3 = T.GOLD, StrokeThickness = 3, Parent = sign })
	prop = { model = m, turn = turn, base = mount.CFrame, pos = mount.Position, bulbs = bulbs, sign = sign }
	propBulbStep = -1
end

RunService.Heartbeat:Connect(function()
	local p = prop
	if not p or not propNear or not p.turn.Parent then
		return
	end
	local now = os.clock()
	local still = calm()
	-- (its front is -Z, so this turns clockwise for someone standing in front of it)
	p.turn.CFrame = p.base * CFrame.Angles(0, 0, now * (if still then 0.12 else 0.35) % (math.pi * 2))
	local bulbStep = math.floor(now * (if still or LOW then 1.5 else 4))
	if bulbStep ~= propBulbStep then
		propBulbStep = bulbStep
		for _, b in p.bulbs do
			local lit = (b.n - bulbStep) % 4 ~= 0
			b.part.Color = if lit then (if b.n % 2 == 0 then rgb(255, 236, 160) else rgb(255, 150, 120)) else rgb(120, 50, 78)
		end
	end
end)

---------------------------------------------------------------------------
-- State, clock and opening by itself
---------------------------------------------------------------------------
Store.onChanged(function(state)
	if state.spin then
		view = state.spin
		if isOpen then
			render()
		end
	end
end)

local askedAt = 0
task.spawn(function()
	while true do
		task.wait(0.5)
		local ok, err = pcall(function()
			local left = spinsLeft()
			setDot(left)
			if isOpen then
				renderClock()
			end
			-- midnight: the server starts the new day by itself, ask once in case that was missed
			if view and not view.free and Store.serverNow() > view.nextAt + 6 and os.clock() - askedAt > 30 then
				askedAt = os.clock()
				Store.request("Sync")
			end
			findProp()
			local cam = workspace.CurrentCamera
			propNear = prop ~= nil and cam ~= nil and (cam.CFrame.Position - prop.pos).Magnitude < PROP_FAR
			if prop then
				prop.sign.Enabled = left > 0;
				(prop.sign :: any).T.Text = if view and view.free and view.golden then "GOLDEN SPIN READY!" elseif view and view.free then "FREE SPIN READY!" else "BONUS SPIN READY!"
			end
		end)
		if not ok then
			warn("[SpinWheel]", err)
		end
	end
end)

-- is anything else going on that a window should not cover?
local function busy(): boolean
	for _, name in { "InTitle", "Carrying", "InMiniGame", "Boating" } do
		if player:GetAttribute(name) then
			return true
		end
	end
	-- (the device may still be loading or showing an ad)
	local okP, here = pcall(function()
		return (player :: any).Presence == (Enum :: any).PlayerPresence.Connected
	end)
	if okP and not here then
		return true
	end
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not hum or hum.Health <= 0 or hum.SeatPart then
		return true
	end
	local cam = workspace.CurrentCamera
	if not cam or cam.CameraType ~= Enum.CameraType.Custom then
		return true -- a cinematic owns the camera
	end
	if not Hud.gui.Enabled then
		return true
	end
	local roll = playerGui:FindFirstChild("Roll")
	if roll and roll:IsA("ScreenGui") and roll.Enabled then
		return true
	end
	-- the gift chest, or any window made with Ui.window
	for _, g in playerGui:GetChildren() do
		if g:IsA("ScreenGui") and g ~= gui and g.Enabled then
			if g:FindFirstChild("ChestReveal") then
				return true
			end
			for _, f in g:GetChildren() do
				if f:IsA("Frame") and f.Visible and f:FindFirstChild("Fit") and f:FindFirstChild("Header") then
					return true
				end
			end
		end
	end
	return false
end

-- Once per visit, for players who know the basics: a returning player sees the wheel soon after
-- joining; someone new is left alone until the whole tutorial is done.
task.spawn(function()
	task.wait(5) -- (time for the title screen to come up)
	while not Store.state or not view do
		task.wait(0.5)
	end
	if not view.free then
		return -- today's spin is used up already
	end
	local need = if (Store.state.tutorial or 1) >= 3 then 3 else 7
	local quiet = 0
	while quiet < 3 do
		task.wait(0.5)
		if isOpen then
			return -- they found it themselves
		end
		if view.free and (Store.state.tutorial or 1) >= need and not busy() then
			quiet += 0.5
		else
			quiet = 0
		end
	end
	SpinWheel.open()
end)

return SpinWheel
