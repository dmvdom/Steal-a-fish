-- Main HUD: currency plates, menu tiles (with a "More" drawer), objective ribbon, egg timer, chase
-- track, carrying bar, and every notification (toasts, big banners, the server feed).
-- Layout: plates + menu on the left, goal / chase stack at the top, carrying bar at the bottom.
-- Everything moves with tweens; nothing here runs per frame while idle.
local Players = game:GetService("Players")
local GuiService = game:GetService("GuiService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local TextChatService = game:GetService("TextChatService")
local TextService = game:GetService("TextService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local ShopTour = require(game:GetService("ReplicatedStorage").Shared.ShopTour)
local Format = require(ReplicatedStorage.Shared.Format)
local BuildPath = require(ReplicatedStorage.Shared.BuildPath)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local ShopTips = require(script.Parent.ShopTips)

local player = Players.LocalPlayer
local Hud = {}
local T = Ui.T
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local LIP = rgb(44, 18, 40)

local gui = Ui.new("ScreenGui", {
	Name = "HUD",
	ResetOnSpawn = false,
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Parent = player:WaitForChild("PlayerGui"),
})
Hud.gui = gui

-- messages sit above the menu windows (5-6), so "Not enough cash!" shows while the Shop is open
local messages = Ui.new("ScreenGui", {
	Name = "HudMessages",
	ResetOnSpawn = false,
	DisplayOrder = 9, -- also over the Daily Spin (7) and gift chests (8), under the egg reveal (10)
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Parent = player.PlayerGui,
})

local function ease(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local t = TweenService:Create(inst, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), goal)
	t:Play()
	return t
end

-- fewer flashes: the player's Calm mode, or the device's own "reduce motion"
local function calm(): boolean
	local state = Store.state
	return GuiService.ReducedMotionEnabled or (state ~= nil and state.settings ~= nil and state.settings.calm == true)
end

local function round(g: Instance)
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = g })
end

-- a round coin with an icon: rim, shine and a dark outline
local function coin(props: { [string]: any }, color: Color3, art: string, artColor: Color3?): Frame
	local f = Ui.new("Frame", { BackgroundColor3 = WHITE, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	round(f)
	Ui.stroke(3).Parent = f
	Ui.gradient(color:Lerp(WHITE, 0.55), color:Lerp(T.INK, 0.12)).Parent = f
	Ui.shadow(f, { Name = "Lip", Color = LIP, Offset = UDim2.fromOffset(0, 3), Spread = UDim2.fromOffset(3, 3) })
	local ring = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -9, 1, -9), BackgroundTransparency = 1, ZIndex = f.ZIndex, Parent = f })
	round(ring)
	Ui.new("UIStroke", { Thickness = 2, Color = color:Lerp(WHITE, 0.7), Transparency = 0.15, Parent = ring })
	local spot = { Name = "Art", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.66, 0.66), ZIndex = f.ZIndex + 1, Parent = f }
	if string.sub(art, 1, 13) == "rbxassetid://" then
		spot.Image = art
		spot.ScaleType = Enum.ScaleType.Fit
		Ui.new("ImageLabel", spot)
	else
		spot.Text = art
		spot.TextColor3 = artColor or WHITE
		spot.StrokeThickness = if #art == 1 then 2 else 0 -- outlines look wrong on emoji
		Ui.label(spot)
	end
	return f
end

-- dark sea glass behind text that has to read over any view
local function glass(props: { [string]: any }, radius: number, rim: Color3?): Frame
	local f = Ui.new("Frame", { BackgroundColor3 = WHITE, BackgroundTransparency = 0.12, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(radius).Parent = f
	Ui.stroke(3, rim).Parent = f
	Ui.gradient(rgb(30, 92, 116), rgb(12, 38, 66)).Parent = f
	Ui.shadow(f, { Name = "Drop", Color = LIP, Transparency = 0.35, Offset = UDim2.fromOffset(0, 4), Spread = UDim2.fromOffset(2, 2), BlurRadius = UDim.new(0, 3) })
	Ui.shadow(f, { Name = "Gloss", Inset = true, Color = WHITE, Transparency = 0.7, Offset = UDim2.fromOffset(0, 2) })
	return f
end

---------------------------------------------------------------------------
-- Currency plates (top-left): icon coin, bold number that counts up, small side note
---------------------------------------------------------------------------
local PLATE_W, PLATE_H, PLATE_GAP = 226, 44, 7
local stats = Ui.new("Frame", {
	Name = "Stats",
	BackgroundTransparency = 1,
	Size = UDim2.fromOffset(PLATE_W, PLATE_H * 3 + PLATE_GAP * 2),
	Parent = gui,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, PLATE_GAP), SortOrder = Enum.SortOrder.LayoutOrder, Parent = stats })

type Plate = {
	frame: Frame,
	set: (number) -> number, -- show a value (counts up to it); returns the change
	note: TextLabel,
	fly: (number) -> (), -- "+$123" floats off the plate
}

local flyTag = "" -- put in front of the next cash fly-up ("Auto ")
local function plate(name: string, order: number, color: Color3, art: string, format: (number) -> string): Plate
	local frame = Ui.new("Frame", { Name = name, LayoutOrder = order, BackgroundTransparency = 1, Size = UDim2.fromOffset(PLATE_W, PLATE_H), Parent = stats })
	glass({ Name = "Pill", Position = UDim2.fromOffset(20, 3), Size = UDim2.new(1, -20, 1, -6), Parent = frame }, 19)
	local icon = coin({ Name = "Coin", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0, 23, 0.5, 0), Size = UDim2.fromOffset(46, 46), ZIndex = 3, Parent = frame }, color, art)
	local bump = Ui.new("UIScale", { Parent = icon })
	local value = Ui.label({
		Name = "Value",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 54, 0.5, 0),
		Size = UDim2.fromOffset(94, 27),
		TextXAlignment = Enum.TextXAlignment.Left,
		TextColor3 = WHITE,
		StrokeThickness = 2.5,
		ZIndex = 2,
		Text = "...",
		Parent = frame,
	})
	local note = Ui.label({
		Name = "Note",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -12, 0.5, 1),
		Size = UDim2.fromOffset(66, 17),
		TextXAlignment = Enum.TextXAlignment.Right,
		TextColor3 = color:Lerp(WHITE, 0.45),
		StrokeThickness = 1.5,
		ZIndex = 2,
		Parent = frame,
	})

	local number = Instance.new("NumberValue")
	local target: number? = nil
	local counting: Tween? = nil
	number.Changed:Connect(function(v)
		value.Text = format(if v == target then v else math.floor(v))
	end)

	local lastBump = 0
	local function set(v: number): number
		if target == nil then
			target = v
			number.Value = v
			value.Text = format(v)
			return 0
		end
		local change = v - target
		if change == 0 then
			return 0
		end
		target = v
		if counting then
			counting:Cancel()
		end
		counting = ease(number, 0.6, { Value = v })
		if change > 0 then
			if os.clock() - lastBump > 0.25 then
				lastBump = os.clock()
				bump.Scale = 1.2
				ease(bump, 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
			end
		else
			-- spent: the number blinks coral as it runs down
			value.TextColor3 = T.CORAL
			ease(value, 0.7, { TextColor3 = WHITE })
		end
		return change
	end

	-- quick gains are added together, so there's never a pile of labels
	local sum, waiting, last = 0, false, 0
	local function fly(amount: number)
		sum += amount
		if waiting then
			return
		end
		waiting = true
		task.delay(math.max(0.05, last + 0.45 - os.clock()), function()
			waiting = false
			last = os.clock()
			local n = sum
			sum = 0
			if n <= 0 or not gui.Enabled then
				return
			end
			local l = Ui.label({
				Name = "Gain",
				AnchorPoint = Vector2.new(0, 0.5),
				Position = UDim2.new(1, 8, 0.5, 6),
				Size = UDim2.fromOffset(150, 28),
				Text = flyTag .. "+" .. format(n),
				TextXAlignment = Enum.TextXAlignment.Left,
				TextColor3 = color:Lerp(WHITE, 0.3),
				StrokeThickness = 2.5,
				ZIndex = 5,
				Parent = frame,
			})
			flyTag = ""
			Ui.pop(l)
			ease(l, 1.1, { Position = UDim2.new(1, 8, 0.5, -34) })
			task.delay(0.65, function()
				ease(l, 0.45, { TextTransparency = 1 })
				local s = l:FindFirstChildOfClass("UIStroke")
				if s then
					ease(s, 0.45, { Transparency = 1 })
				end
			end)
			task.delay(1.15, function()
				l:Destroy()
			end)
		end)
	end
	return { frame = frame, set = set, note = note, fly = fly }
end

local cashPlate = plate("Cash", 1, T.CASH, "$", Format.cash)
local shellPlate = plate("Shells", 2, T.SHELL, Ui.SHELL, Format.short)
local speedPlate = plate("Speed", 3, rgb(255, 178, 60), Ui.ICONS.energy, Format.short)

-- active potions: small chips, made the first time each one is used
local boosts = Ui.new("Frame", { Name = "Boosts", BackgroundTransparency = 1, Size = UDim2.fromOffset(150, 130), Parent = gui })
Ui.new("UIListLayout", { Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = boosts })
local BOOSTS = {
	Luck = { "🍀", "Luck x2", rgb(140, 240, 140) },
	Speed = { "🌊", "Speed x2", rgb(120, 215, 255) },
	Repel = { "🦈", "Repel", rgb(200, 190, 255) },
	HatchRush = { "🥚", "Hatch Rush", rgb(255, 205, 140) },
}
local boostChips: { [string]: { frame: Frame, label: TextLabel, name: string } } = {}
local function showBoost(id: string, left: number)
	local c = boostChips[id]
	if left <= 0 then
		if c then
			c.frame.Visible = false
		end
		return
	end
	if not c then
		local look = BOOSTS[id] or { "🧪", id .. " x2", rgb(235, 190, 255) }
		local f, l = Ui.chip({ Name = id, Size = UDim2.fromOffset(150, 27), Visible = false, Parent = boosts }, look[1], "", look[3])
		c = { frame = f, label = l, name = look[2] }
		boostChips[id] = c
	end
	c.label.Text = c.name .. "  " .. Format.time(left)
	if not c.frame.Visible then
		c.frame.Visible = true
		Ui.pop(c.frame)
	end
end

---------------------------------------------------------------------------
-- Menu tiles (left): the five most used, then "More", which opens a drawer with the rest
---------------------------------------------------------------------------
local TILE, GAP = 78, 13
local PRIMARY = { Fish = 1, Shop = 2, Home = 3, Store = 4, Spin = 5 }
local TUCKED = { Index = 1, DailyChest = 2, Locker = 3, Emote = 4, Settings = 5 }

local menu = Ui.new("Frame", {
	Name = "Menu",
	BackgroundTransparency = 1,
	Size = UDim2.fromOffset(TILE * 3 + GAP * 2, TILE * 2 + GAP),
	Parent = gui,
})
local function tileGrid(parent: Instance)
	Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(TILE, TILE), CellPadding = UDim2.fromOffset(GAP, GAP), FillDirectionMaxCells = 3, SortOrder = Enum.SortOrder.LayoutOrder, Parent = parent })
end
tileGrid(menu)

-- the drawer opens beside the menu. The outer frame fits the screen, the inner one pops.
local drawer = Ui.new("Frame", { Name = "MoreDrawer", BackgroundTransparency = 1, Size = UDim2.fromOffset(TILE * 3 + GAP * 2 + 32, 10), Visible = false, ZIndex = 8, Parent = gui })
local drawerPanel = Ui.panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = drawer })
local drawerPop = Ui.new("UIScale", { Parent = drawerPanel })
local drawerGrid = Ui.new("Frame", { Name = "Grid", BackgroundTransparency = 1, Position = UDim2.fromOffset(16, 15), Size = UDim2.new(1, -32, 1, -30), Parent = drawerPanel })
tileGrid(drawerGrid)

local drawerOpen = false
local drawerToken = 0
local function setDrawer(open: boolean)
	if open == drawerOpen then
		return
	end
	drawerOpen = open
	drawerToken += 1
	local my = drawerToken
	if open then
		drawer.Visible = true
		drawerPop.Scale = 0.6
		ease(drawerPop, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
		Ui.sound("open", { volume = 0.6 })
	else
		ease(drawerPop, 0.12, { Scale = 0.6 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		task.delay(0.12, function()
			if my == drawerToken then
				drawer.Visible = false
			end
		end)
	end
end
-- a click or tap out in the world puts it away
UserInputService.InputBegan:Connect(function(input, processed)
	if drawerOpen and not processed and (input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch) then
		setDrawer(false)
	end
end)

local function tile(name: string, text: string, color: Color3, order: number, parent: Instance, onClick: (() -> ())?): TextButton
	local b = Ui.button({ Name = name, LayoutOrder = order, Size = UDim2.fromOffset(TILE, TILE), Text = text, Parent = parent }, color, onClick, 4)
	for _, c in b:GetChildren() do
		if c:IsA("UIPadding") or c.Name == "Lip" or c.Name == "Gloss" then
			c:Destroy() -- the tile has its own, a size bigger and in its own colour
		end
	end
	local corner = b:FindFirstChildOfClass("UICorner")
	if corner then
		corner.CornerRadius = UDim.new(0, 23)
	end
	local h, s, v = color:ToHSV()
	Ui.shadow(b, { Name = "Lip", Color = Color3.fromHSV(h, math.min(s * 1.1, 1), v * 0.42), Offset = UDim2.fromOffset(0, 5), Spread = UDim2.fromOffset(3, 3) })
	Ui.shadow(b, { Name = "Halo", Color = Color3.fromHSV(h, s, v * 0.8), Transparency = 0.45, Offset = UDim2.fromOffset(0, 9), BlurRadius = UDim.new(0, 14), ZIndex = -2 })
	Ui.shadow(b, { Name = "Gloss", Inset = true, Color = WHITE, Transparency = 0.45, Offset = UDim2.fromOffset(0, 4), BlurRadius = UDim.new(0, 4) })
	return b
end

---- notification dots: Hud.setDot("Spin", true) shows a "!", or give a short text ("3") ----
local dots: { [string]: string } = {}
local moreBtn: TextButton
local function paintDot(b: GuiObject, text: string?)
	local dot = b:FindFirstChild("Dot") :: Frame?
	if not text then
		if dot then
			dot.Visible = false
		end
		return
	end
	if not dot then
		dot = Ui.new("Frame", { Name = "Dot", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, -5, 0, 5), Size = UDim2.fromOffset(28, 28), BackgroundColor3 = WHITE, BorderSizePixel = 0, Visible = false, ZIndex = 6, Parent = b })
		round(dot :: Frame)
		Ui.stroke(3).Parent = dot
		Ui.gradient(rgb(255, 120, 110), rgb(226, 40, 60)).Parent = dot
		Ui.label({ Name = "Text", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.76, 0.76), TextColor3 = WHITE, ZIndex = 7, Parent = dot })
	end
	local label = (dot :: Frame):FindFirstChild("Text") :: TextLabel?
	if label then
		label.Text = text
	end
	if not (dot :: Frame).Visible then
		(dot :: Frame).Visible = true
		Ui.pop(dot :: Frame)
	end
end
local function paintMore()
	local n = 0
	for name in dots do
		if Hud.menuButtons[name] and not PRIMARY[name] then
			n += 1
		end
	end
	paintDot(moreBtn, if n == 0 then nil elseif n == 1 then "!" else tostring(n))
end
function Hud.setDot(name: string, on: boolean, text: string?)
	local want = if on then text or "!" else nil
	if dots[name] == want then
		return
	end
	dots[name] = want
	local b = Hud.menuButtons[name]
	if b then
		paintDot(b, want)
		paintMore()
	end -- otherwise it is painted when the button is added
end

Hud.menuButtons = {} :: { [string]: TextButton }
local tucked = 0
function Hud.addMenuButton(name: string, text: string, color: Color3, onClick: () -> ())
	local count = 0
	for _ in Hud.menuButtons do
		count += 1
	end
	local primary = PRIMARY[name]
	local b = tile(name, text, color, primary or TUCKED[name] or 50 + count, if primary then menu else drawerGrid, onClick)
	b.Activated:Connect(function()
		setDrawer(false)
	end)
	Hud.menuButtons[name] = b
	if not primary then
		tucked += 1
		local rows = math.ceil(tucked / 3)
		drawer.Size = UDim2.fromOffset(TILE * 3 + GAP * 2 + 32, rows * TILE + (rows - 1) * GAP + 36)
	end
	if dots[name] then
		paintDot(b, dots[name])
	end
	paintMore()
	return b
end

moreBtn = tile("MoreButton", "", rgb(60, 150, 165), 40, menu, function()
	setDrawer(not drawerOpen)
end)
do
	-- its icon: four little tiles
	local art = Ui.new("Frame", { Name = "MenuIcon", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.4), Size = UDim2.fromScale(0.5, 0.5), Parent = moreBtn })
	for i, c in { T.CORAL, T.GOLD, T.GREEN, T.SKY } do
		local f = Ui.new("Frame", { Position = UDim2.fromScale(if i % 2 == 1 then 0 else 0.56, if i <= 2 then 0 else 0.56), Size = UDim2.fromScale(0.44, 0.44), BackgroundColor3 = c, BorderSizePixel = 0, Parent = art })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.3, 0), Parent = f })
		Ui.stroke(2).Parent = f
	end
	Ui.label({ Name = "Caption", Text = "More", TextColor3 = WHITE, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.86), Size = UDim2.fromScale(1.08, 0.29), StrokeThickness = 2.5, ZIndex = 3, Parent = moreBtn })
end

---------------------------------------------------------------------------
-- Daily Chest tile: a free Silver gift every 20 hours; the server keeps the timer
-- (LobbyService.claimDaily, attribute DailyChestAt). Click it when it's ready to open it;
-- on cooldown it shows the odds and the time left.
---------------------------------------------------------------------------
local DAILY_SECONDS = 20 * 3600
local function chestLeft(): number
	return (player:GetAttribute("DailyChestAt") or 0) + DAILY_SECONDS - Store.serverNow()
end
local function hms(left: number): string
	return string.format("%d:%02d:%02d", left // 3600, (left % 3600) // 60, left % 60)
end

local chestWin: any = nil
local chestTimer: TextLabel
local function openChestInfo()
	if not chestWin then
		local g = Ui.new("ScreenGui", { Name = "DailyChestInfo", ResetOnSpawn = false, DisplayOrder = 6, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = player.PlayerGui })
		chestWin = Ui.window(g, { name = "DailyChestInfo", title = "Daily Chest", subtitle = "A free gift every 20 hours", glyph = "🎁", accent = rgb(225, 145, 70), size = Vector2.new(500, 292), minHeight = 292 })
		local well = Ui.well({ Size = UDim2.new(1, 0, 0, 92), Parent = chestWin.body })
		-- matches LobbyService.claimDaily's roll; better chests give better prizes
		Ui.label({ Position = UDim2.fromOffset(14, 12), Size = UDim2.new(1, -28, 0, 30), Text = "Silver 80%     Gold 20%", Parent = well })
		Ui.label({ Position = UDim2.fromOffset(14, 50), Size = UDim2.new(1, -28, 0, 24), Text = "Gold chests can hold Legendary and Mythic eggs!", TextColor3 = T.GOLD, Parent = well })
		Ui.label({ Position = UDim2.fromOffset(0, 104), Size = UDim2.new(1, 0, 0, 22), Text = "Refills in", TextColor3 = T.SAND, Parent = chestWin.body })
		chestTimer = Ui.label({ Position = UDim2.fromOffset(0, 128), Size = UDim2.new(1, 0, 0, 46), Text = "", TextColor3 = rgb(170, 230, 255), StrokeThickness = 3, Parent = chestWin.body })
	end
	chestTimer.Text = hms(math.max(0, math.floor(chestLeft())))
	chestWin.open()
	task.spawn(function()
		while chestWin.isOpen() do
			local left = chestLeft()
			if left <= 0 then
				chestWin.close() -- it's ready: the tile lights up
				break
			end
			chestTimer.Text = hms(math.floor(left))
			task.wait(0.5)
		end
	end)
end

local chestBtn = Hud.addMenuButton("DailyChest", "Chest", rgb(215, 140, 70), function()
	if chestLeft() <= 0 then
		if chestWin then
			chestWin.close()
		end
		Store.request("DailyChest")
	elseif chestWin and chestWin.isOpen() then
		chestWin.close()
	else
		openChestInfo()
	end
end)
Ui.menuIcon(chestBtn, Ui.ICONS.gift, "...")
local chestText = chestBtn:FindFirstChild("Caption") :: TextLabel
local chestStroke = chestBtn:FindFirstChildOfClass("UIStroke") :: UIStroke
task.spawn(function()
	while true do
		local at = player:GetAttribute("DailyChestAt")
		local left = chestLeft()
		local ready = at ~= nil and left <= 0
		Hud.setDot("DailyChest", ready)
		chestText.Text = if ready then "OPEN!" elseif at == nil then "..." else hms(math.max(0, math.floor(left)))
		chestText.TextColor3 = if ready then T.GREEN else T.CREAM
		chestStroke.Color = if ready then T.GOLD else T.INK
		task.wait(1)
	end
end)

---------------------------------------------------------------------------
-- Top stack: objective ribbon, egg timer, chase track (a list, so nothing can overlap)
---------------------------------------------------------------------------
local TOP_W = 480
local top = Ui.new("Frame", {
	Name = "Top",
	BackgroundTransparency = 1,
	AnchorPoint = Vector2.new(0.5, 0),
	Size = UDim2.fromOffset(TOP_W, 200),
	Parent = gui,
})
local topList = Ui.new("UIListLayout", { Padding = UDim.new(0, 9), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = top })

local banner = Ui.new("Frame", { Name = "Objective", LayoutOrder = 1, BackgroundTransparency = 1, Size = UDim2.fromOffset(TOP_W, 58), Visible = false, Parent = top })
local ribbon = glass({ Name = "Ribbon", Size = UDim2.fromScale(1, 1), Parent = banner }, 18)
local bannerIcon = coin({ Name = "Icon", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0, 22, 0.5, 0), Size = UDim2.fromOffset(54, 54), ZIndex = 3, Parent = ribbon }, T.GOLD, "🥚")
local bannerArt = bannerIcon:FindFirstChild("Art") :: TextLabel
local bannerTitle = Ui.label({ Name = "Title", Position = UDim2.fromOffset(60, 5), Size = UDim2.new(1, -76, 0, 25), TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = rgb(255, 224, 110), StrokeThickness = 2.5, ZIndex = 2, Parent = ribbon })
local bannerSub = Ui.label({ Name = "Sub", Position = UDim2.fromOffset(60, 31), Size = UDim2.new(1, -76, 0, 17), TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, TextWrapped = true, StrokeThickness = 1.5, ZIndex = 2, Parent = ribbon })
Ui.new("UITextSizeConstraint", { MaxTextSize = 17, MinTextSize = 8, Parent = bannerSub })
local barBack = Ui.new("Frame", { Name = "Bar", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 60, 1, -9), Size = UDim2.new(1, -78, 0, 11), BackgroundColor3 = rgb(10, 28, 48), BorderSizePixel = 0, ZIndex = 2, Parent = ribbon })
round(barBack)
Ui.stroke(2).Parent = barBack
local barFill = Ui.new("Frame", { Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundColor3 = T.GOLD, BorderSizePixel = 0, ZIndex = 3, Parent = barBack })
round(barFill)
Ui.shadow(barFill, { Name = "Gloss", Inset = true, Color = WHITE, Transparency = 0.45, Offset = UDim2.fromOffset(0, 3) })

type Goal = { kind: string, icon: string, title: string, sub: string, progress: number?, color: Color3? }
local wantBanner = false
local chasing = false
local shownKind = ""
local seenTitle: { [string]: string } = {} -- the last title of each kind of goal
local barShown = -1
local function setGoal(goal: Goal?)
	wantBanner = goal ~= nil
	banner.Visible = wantBanner and not chasing
	if not goal then
		shownKind = ""
		return
	end
	bannerArt.Text = goal.icon
	bannerTitle.Text = goal.title
	bannerSub.Text = Ui.keyText(goal.sub)
	local wide = #goal.sub > 62
	bannerSub.Size = UDim2.new(1, -76, 0, if wide then 36 else 18)
	barBack.Visible = goal.progress ~= nil
	banner.Size = UDim2.fromOffset(TOP_W, 36 + (if wide then 36 else 20) + (if goal.progress then 15 else 0))
	if goal.progress then
		local p = math.clamp(goal.progress, 0, 1)
		barFill.BackgroundColor3 = goal.color or T.GOLD
		barFill.Visible = p > 0.015
		if p ~= barShown then
			barShown = p
			ease(barFill, 0.5, { Size = UDim2.fromScale(p, 1) })
		end
	end
	-- a new goal drops in with a shine; two goals taking turns only nudge
	local fresh = seenTitle[goal.kind] ~= goal.title
	if fresh then
		seenTitle[goal.kind] = goal.title
		ribbon.Position = UDim2.fromOffset(0, -110)
		ease(ribbon, 0.5, { Position = UDim2.new() }, Enum.EasingStyle.Back)
		Ui.pop(bannerIcon)
		task.delay(0.35, function()
			if banner.Visible and gui.Enabled then
				Ui.shine(ribbon, 18, 0.7, 0.55)
			end
		end)
	elseif goal.kind ~= shownKind then
		ribbon.Position = UDim2.fromOffset(0, -9)
		ease(ribbon, 0.3, { Position = UDim2.new() }, Enum.EasingStyle.Back)
	end
	shownKind = goal.kind
end

local TUTORIAL = {
	{ "STEAL YOUR FIRST EGG", "Walk into the sea to launch your boat, sail over a glowing egg and press GRAB", "🥚" },
	{ "SAIL HOME!", "Get back to the beach before the guardian catches your boat", "⛵" },
	{ "PLACE YOUR EGG", "Go into your aquarium and hold E at an empty hatchery", "🐣" },
	{ "OPEN YOUR EGG", "When the timer ends, hold E on the hatchery - your fish swims into the Big Tank", "✨" },
	{ "COLLECT YOUR CASH", "Your fish earn money! Stand on the green pad to collect it", "💰" },
	{ "GET A FASTER BOAT", "Run on your Boat Workshop's runway to gain Speed", "🚤" },
}

-- egg reset timer: a chip under the ribbon that turns coral for the last seconds
local resetChip = Ui.new("Frame", { Name = "EggTimer", LayoutOrder = 2, BackgroundColor3 = rgb(14, 40, 66), BackgroundTransparency = 0.2, BorderSizePixel = 0, Size = UDim2.fromOffset(164, 27), Visible = false, Parent = top })
round(resetChip)
local resetStroke = Ui.stroke(2.5)
resetStroke.Parent = resetChip
Ui.icon({ Position = UDim2.fromOffset(9, 3), Size = UDim2.fromOffset(21, 21), Parent = resetChip }, "🥚")
local resetLabel = Ui.label({ Position = UDim2.fromOffset(34, 4), Size = UDim2.new(1, -46, 1, -8), TextColor3 = rgb(180, 232, 255), StrokeThickness = 1.5, Parent = resetChip })

---------------------------------------------------------------------------
-- Chase: a red banner over a track. The beach is on the left; your boat runs for it with the
-- guardian closing in from the right.
---------------------------------------------------------------------------
local chase = Ui.new("Frame", { Name = "Chase", LayoutOrder = 3, BackgroundTransparency = 1, Size = UDim2.fromOffset(TOP_W, 108), Visible = false, Parent = top })
local chaseBand = Ui.new("Frame", { Name = "Band", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.new(1, 0, 0, 40), BackgroundColor3 = rgb(150, 18, 44), BorderSizePixel = 0, Parent = chase })
Ui.new("UIGradient", {
	Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.18, 0.12), NumberSequenceKeypoint.new(0.82, 0.12), NumberSequenceKeypoint.new(1, 1) }),
	Parent = chaseBand,
})
local chaseLabel = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(0.86, 0, 0, 31), Text = "RUN HOME!", TextColor3 = rgb(255, 235, 200), StrokeThickness = 3, ZIndex = 2, Parent = chaseBand })
local chaseBeat = Ui.new("UIScale", { Parent = chaseLabel })

local track = glass({ Name = "Track", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 55), Size = UDim2.new(1, -36, 0, 18), Parent = chase }, 9)
local trail = Ui.new("Frame", { Name = "Trail", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5), Size = UDim2.fromScale(0, 0.66), BackgroundColor3 = T.GREEN, BorderSizePixel = 0, ZIndex = 2, Parent = track })
round(trail)
local beachIcon = coin({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.fromOffset(42, 42), ZIndex = 3, Parent = track }, T.SAND, "🏖️")
local boatIcon = Ui.icon({ Name = "Boat", AnchorPoint = Vector2.new(0.5, 0.6), Position = UDim2.fromScale(0.75, 0.5), Size = UDim2.fromOffset(40, 40), ZIndex = 5, Parent = track }, "🚤")
local hunterIcon = Ui.icon({ Name = "Hunter", AnchorPoint = Vector2.new(0.5, 0.6), Position = UDim2.fromScale(0.97, 0.5), Size = UDim2.fromOffset(44, 44), ZIndex = 4, Parent = track }, "🦈")
local homeText = Ui.label({ Position = UDim2.fromOffset(20, 83), Size = UDim2.new(0.5, -20, 0, 20), TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 2, Parent = chase })
local hunterText = Ui.label({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -20, 0, 83), Size = UDim2.new(0.5, -20, 0, 20), TextXAlignment = Enum.TextXAlignment.Right, StrokeThickness = 2, Parent = chase })

-- first match wins; anything else is a plain fish
local HUNTERS = {
	{ "shark", "🦈" }, { "megamouth", "🦈" }, { "crab", "🦀" }, { "lobster", "🦞" }, { "turtle", "🐢" }, { "squid", "🦑" }, { "octopus", "🐙" },
	{ "kraken", "🐙" }, { "watcher", "🐙" }, { "puffer", "🐡" }, { "whale", "🐋" }, { "orca", "🐋" }, { "loch ness", "🦕" }, { "wyrm", "🐉" }, { " eel", "🐍" },
}
local chaserName = "Guardian" -- the species chasing you, set by Hud.setChase
local homeShown, hunterShown = -1, -1

-- home: studs left to the beach, shark: studs between you and the shark, total: distance at the start.
-- Called every frame of a chase, so texts only change when the number does.
function Hud.updateChaseMeter(home: number, shark: number, total: number)
	local done = math.clamp(1 - home / math.max(total, 1), 0, 1)
	local boatX = 0.76 - 0.7 * done
	local gap = math.clamp(shark / 70, 0, 1)
	boatIcon.Position = UDim2.fromScale(boatX, 0.5)
	hunterIcon.Position = UDim2.fromScale(math.min(boatX + 0.07 + gap * 0.17, 1), 0.5)
	trail.Size = UDim2.fromScale(1 - boatX, 0.66)
	local color = if shark < 25 then rgb(255, 80, 80) elseif shark < 50 then rgb(255, 200, 60) else rgb(90, 230, 120)
	trail.BackgroundColor3 = color
	if not calm() then
		local t = os.clock()
		boatIcon.Rotation = math.sin(t * 7) * 6
		hunterIcon.Rotation = math.sin(t * 9) * (4 + 8 * (1 - gap))
	end
	local h, s = math.max(0, math.floor(home)), math.max(0, math.floor(shark))
	if h ~= homeShown then
		homeShown = h
		homeText.Text = h .. "m to the beach"
	end
	if s ~= hunterShown then
		hunterShown = s
		hunterText.Text = chaserName .. ": " .. s .. "m"
		hunterText.TextColor3 = color
	end
end

-- soft red edges while you're being chased
local vignette = Ui.new("Frame", {
	Name = "ChaseVignette",
	BackgroundColor3 = rgb(255, 0, 0),
	BackgroundTransparency = 1,
	BorderSizePixel = 0,
	Position = UDim2.fromOffset(0, -100), -- up under the top bar
	Size = UDim2.new(1, 0, 1, 200),
	ZIndex = 0,
	Parent = gui,
})
Ui.new("UIGradient", {
	Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(0.1, 0.55),
		NumberSequenceKeypoint.new(0.25, 1),
		NumberSequenceKeypoint.new(0.75, 1),
		NumberSequenceKeypoint.new(0.9, 0.55),
		NumberSequenceKeypoint.new(1, 0),
	}),
	Parent = vignette,
})

local pulses: { Tween } = {}
function Hud.setChase(active: boolean, species: string?)
	if species then
		chaserName = species
		chaseLabel.Text = "RUN HOME! THE " .. string.upper(species) .. " WOKE UP!"
		local low, icon = string.lower(species), "🐟"
		for _, h in HUNTERS do
			if string.find(low, h[1], 1, true) then
				icon = h[2]
				break
			end
		end
		hunterIcon.Text = icon
		hunterShown = -1 -- the name changed: write the text again
	end
	if active == chasing then
		return
	end
	chasing = active
	chase.Visible = active
	banner.Visible = wantBanner and not active -- the chase takes the goal's place
	if active then
		resetChip.Visible = false -- the timer loop brings it back
	end
	for _, t in pulses do
		t:Cancel()
	end
	table.clear(pulses)
	if active then
		boatIcon.Rotation, hunterIcon.Rotation = 0, 0
		chaseBand.Size = UDim2.new(0.1, 0, 0, 40)
		ease(chaseBand, 0.35, { Size = UDim2.new(1, 0, 0, 40) }, Enum.EasingStyle.Back)
		chaseBeat.Scale = 1
		if calm() then
			ease(vignette, 0.5, { BackgroundTransparency = 0.8 })
		else
			local beat = TweenInfo.new(0.4, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true)
			vignette.BackgroundTransparency = 0.88
			table.insert(pulses, TweenService:Create(vignette, beat, { BackgroundTransparency = 0.6 }))
			table.insert(pulses, TweenService:Create(chaseBeat, beat, { Scale = 1.06 }))
			for _, t in pulses do
				t:Play()
			end
		end
	else
		ease(vignette, 0.3, { BackgroundTransparency = 1 })
	end
end

---------------------------------------------------------------------------
-- Carrying bar
---------------------------------------------------------------------------
local carryBar = Ui.new("Frame", {
	Name = "Carry",
	AnchorPoint = Vector2.new(0.5, 1),
	BackgroundTransparency = 1,
	Size = UDim2.fromOffset(380, 60),
	Visible = false,
	Parent = gui,
})
local carryGlass = glass({ Size = UDim2.fromScale(1, 1), Parent = carryBar }, 22, T.INK)
coin({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0, 26, 0.5, 0), Size = UDim2.fromOffset(56, 56), ZIndex = 3, Parent = carryGlass }, T.GOLD, "🥚")
Ui.label({ Position = UDim2.fromOffset(64, 7), Size = UDim2.new(1, -206, 0, 16), Text = "Carrying", TextColor3 = T.SAND, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 1.5, ZIndex = 2, Parent = carryGlass })
local carryLabel = Ui.label({ Position = UDim2.fromOffset(64, 25), Size = UDim2.new(1, -206, 0, 27), TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 2, Parent = carryGlass })
local function dropCarried()
	if player:GetAttribute("Carrying") then
		Store.request("DropClam")
	end
end
local dropBtn = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -10, 0.5, -1), Size = UDim2.fromOffset(124, 42), Text = "DROP IT", ZIndex = 2, Parent = carryGlass }, rgb(230, 80, 60), dropCarried)

-- Drop hotkey: F (or Backspace) on a keyboard, Y on a gamepad. Works on foot and in a boat (the
-- boat binds E / Space / Q / Ctrl, not these). G is the Mini-Games key, R / Q are decor keys.
local DROP_KEYS = { [Enum.KeyCode.F] = true, [Enum.KeyCode.Backspace] = true, [Enum.KeyCode.ButtonY] = true }
UserInputService.InputBegan:Connect(function(input, processed)
	if processed or not DROP_KEYS[input.KeyCode] or not player:GetAttribute("Carrying") then
		return
	end
	Ui.pop(dropBtn)
	dropCarried()
end)
-- show the key for whatever the player is using
local function dropHint()
	local input = UserInputService.PreferredInput
	dropBtn.Text = if input == Enum.PreferredInput.Touch then "DROP IT" elseif input == Enum.PreferredInput.Gamepad then "DROP (Y)" else "DROP [F]"
end
dropHint()
UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(dropHint)

local function updateCarry()
	local carrying = player:GetAttribute("Carrying")
	local was = carryBar.Visible
	carryBar.Visible = carrying ~= nil
	if carrying then
		carryLabel.Text = tostring(carrying)
		if not was then
			carryGlass.Position = UDim2.fromOffset(0, 90)
			ease(carryGlass, 0.4, { Position = UDim2.new() }, Enum.EasingStyle.Back)
		end
	end
end
player:GetAttributeChangedSignal("Carrying"):Connect(updateCarry)
updateCarry()

---------------------------------------------------------------------------
-- Notifications
---------------------------------------------------------------------------
local toastHolder = Ui.new("Frame", { Name = "Toasts", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Size = UDim2.fromOffset(620, 260), Parent = messages })
Ui.new("UIListLayout", { Padding = UDim.new(0, 9), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = toastHolder })
local toastScale = Ui.new("UIScale", { Parent = toastHolder })

local feed = Ui.new("Frame", { Name = "Feed", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Size = UDim2.fromOffset(420, 220), Parent = messages })
Ui.new("UIListLayout", { Padding = UDim.new(0, 6), HorizontalAlignment = Enum.HorizontalAlignment.Right, SortOrder = Enum.SortOrder.LayoutOrder, Parent = feed })
local feedScale = Ui.new("UIScale", { Parent = feed })
local feedMax = 6
local ribbonScale = 1

-- server-wide news ("global"/"banner") also goes into the chat log as a system line
local function chatLine(text: string, color: Color3)
	task.spawn(function()
		local channels = TextChatService:FindFirstChild("TextChannels")
		local general = channels and channels:FindFirstChild("RBXGeneral")
		if general and general:IsA("TextChannel") then
			local safe = text:gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;")
			general:DisplaySystemMessage(string.format('<font color="#%s"><b>%s</b></font>', color:ToHex(), safe))
		end
	end)
end

local function fadeOut(root: GuiObject, seconds: number)
	local all = root:GetDescendants()
	table.insert(all, root)
	for _, d in all do
		if d:IsA("TextLabel") then
			ease(d, seconds, { TextTransparency = 1, BackgroundTransparency = 1 })
		elseif d:IsA("Frame") then
			ease(d, seconds, { BackgroundTransparency = 1 })
		elseif d:IsA("UIStroke") or d.ClassName == "UIShadow" then
			ease(d, seconds, { Transparency = 1 })
		end
	end
	task.delay(seconds, function()
		root:Destroy()
	end)
end

-- a pill that grows with its text, or wraps at maxWidth when the text is very long
local pillCount = 0
local function pill(parent: Instance, text: string, color: Color3, size: number, maxWidth: number): TextLabel
	pillCount += 1
	local wide = TextService:GetTextSize(text, size, Ui.FONT, Vector2.new(4000, 1000)).X > maxWidth - size * 1.6
	local l = Ui.new("TextLabel", {
		Name = "Pill",
		LayoutOrder = pillCount,
		AutomaticSize = if wide then Enum.AutomaticSize.Y else Enum.AutomaticSize.XY,
		Size = UDim2.fromOffset(if wide then maxWidth else 0, 0),
		BackgroundColor3 = rgb(14, 40, 66),
		BackgroundTransparency = 0.12,
		BorderSizePixel = 0,
		Font = Ui.FONT,
		Text = text,
		TextColor3 = color:Lerp(WHITE, 0.25),
		TextSize = size,
		TextWrapped = wide,
	})
	Ui.new("UIPadding", { PaddingLeft = UDim.new(0, size * 0.8), PaddingRight = UDim.new(0, size * 0.8), PaddingTop = UDim.new(0, size * 0.32), PaddingBottom = UDim.new(0, size * 0.36), Parent = l })
	Ui.corner(size).Parent = l
	Ui.textStroke(2).Parent = l
	Ui.stroke(2.5, color:Lerp(T.INK, 0.12)).Parent = l -- the coloured edge
	Ui.shadow(l, { Name = "Drop", Color = LIP, Transparency = 0.45, Offset = UDim2.fromOffset(0, 5), BlurRadius = UDim.new(0, 5), Spread = UDim2.fromOffset(2, 2) })
	l.Parent = parent
	return l
end

local function trim(parent: Instance, keep: number)
	local pills = {}
	for _, c in parent:GetChildren() do
		if c:IsA("TextLabel") then
			table.insert(pills, c)
		end
	end
	table.sort(pills, function(a, b)
		return a.LayoutOrder < b.LayoutOrder
	end)
	for i = 1, #pills - keep do
		pills[i]:Destroy()
	end
end

local function expire(l: GuiObject, after: number)
	task.delay(after, function()
		if l.Parent then
			fadeOut(l, 0.4)
		end
	end)
end

local lastToast: TextLabel? = nil
local lastToastAt = 0
local function toast(text: string, color: Color3)
	-- the same line twice in a row (a held button) bounces instead of stacking up
	if lastToast and lastToast.Parent and lastToast.Text == text and os.clock() - lastToastAt < 1.2 then
		Ui.pop(lastToast)
		return
	end
	local l = pill(toastHolder, text, color, 23, 600)
	Ui.pop(l)
	lastToast, lastToastAt = l, os.clock()
	expire(l, 2.8)
	trim(toastHolder, 4)
end

-- Big notices are ribbons across the screen: the band stretches out, the words pop in, a shine
-- runs over it, and it folds away. Several at once (escape reward + "SAFE ZONE") stack.
local MAX_ROWS = 4
local bigRows: { [number]: { frame: Frame, at: number } } = {}
local placeToasts: () -> ()
local function bigRibbon(text: string, color: Color3, large: boolean)
	local row: number? = nil
	local oldest = 0
	for i = 0, MAX_ROWS - 1 do
		local r = bigRows[i]
		if not (r and r.frame.Parent) then
			row = i
			break
		elseif r.at < bigRows[oldest].at then
			oldest = i
		end
	end
	if not row then
		bigRows[oldest].frame:Destroy()
		row = oldest
	end
	local height = if large then 70 else 54
	local holder = Ui.new("Frame", {
		Name = "BigNotice",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0.3, math.floor((row :: number) * 66 * ribbonScale)),
		Size = UDim2.fromOffset(if large then 860 else 760, height),
		BackgroundTransparency = 1,
		Parent = messages,
	})
	Ui.new("UIScale", { Scale = ribbonScale, Parent = holder })
	bigRows[row :: number] = { frame = holder, at = os.clock() }
	placeToasts()
	holder.Destroying:Connect(function()
		task.defer(placeToasts)
	end)

	local ends = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.2, 0), NumberSequenceKeypoint.new(0.8, 0), NumberSequenceKeypoint.new(1, 1) })
	local band = Ui.new("Frame", { Name = "Band", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.05, 0.12), BackgroundColor3 = color:Lerp(rgb(20, 14, 46), 0.78), BackgroundTransparency = 0.15, BorderSizePixel = 0, Parent = holder })
	Ui.new("UIGradient", { Transparency = ends, Parent = band })
	for _, y in { 0, 1 } do
		local line = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, y), Size = UDim2.new(1, 0, 0, if large then 5 else 4), BackgroundColor3 = color:Lerp(WHITE, 0.15), BorderSizePixel = 0, ZIndex = 2, Parent = band })
		Ui.new("UIGradient", { Transparency = ends, Parent = line })
	end
	local label = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.84, 0.7), Text = text, TextColor3 = color, StrokeThickness = 3, ZIndex = 4, Parent = holder })
	local pop = Ui.new("UIScale", { Scale = 0.4, Parent = label })
	ease(band, 0.34, { Size = UDim2.fromScale(1, 1) }, Enum.EasingStyle.Back)
	ease(pop, 0.42, { Scale = 1 }, Enum.EasingStyle.Back)
	Ui.sound("whoosh", { volume = 0.35 })
	task.delay(0.3, function()
		if holder.Parent then
			local sheen = Ui.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.66, 0.9), ZIndex = 4, Parent = band })
			Ui.shine(sheen, 4, 0.6, 0.4)
		end
	end)
	task.delay(3, function()
		if holder.Parent then
			ease(band, 0.35, { Size = UDim2.fromScale(1.2, 0) }, Enum.EasingStyle.Quint, Enum.EasingDirection.In)
			ease(pop, 0.35, { Scale = 0.85 })
			fadeOut(holder, 0.35)
		end
	end)
end

-- Messages that arrive behind the title screen wait and are shown after PLAY.
local waitingRoom: { { any } } = {}

function Hud.notify(text: string, color: Color3?, style: string?)
	text = Ui.keyText(tostring(text))
	local c = color or WHITE
	if player:GetAttribute("InTitle") then
		table.insert(waitingRoom, { text, c, style })
		if #waitingRoom > 6 then
			table.remove(waitingRoom, 1)
		end
		return
	end
	if style == "global" then
		local l = pill(feed, text, c, 19, 400)
		l.TextXAlignment = Enum.TextXAlignment.Right
		Ui.pop(l)
		expire(l, 8)
		trim(feed, feedMax)
	elseif style == "cash" then
		-- collecting shows as "+$123" flying off the cash plate (from the new state, see refresh)
		if string.sub(text, 1, 2) == "+$" then
			return
		elseif string.sub(text, 1, 12) == "Auto-Collect" then
			flyTag = "Auto "
			return
		end
		toast(text, c)
	elseif style == "banner" or style == "big" then
		bigRibbon(text, c, style == "banner")
	else
		toast(text, c)
	end
end

-- Messages that arrive while eggs are being opened wait too: they would give the fish away, or play
-- out unseen behind the show.
local held: { any } = {}
local releasing = false
local function show(text: string, color: Color3?, style: string?)
	if style == "global" or style == "banner" then
		chatLine(text, color or WHITE)
	end
	Hud.notify(text, color, style)
end
local function hatching(): boolean
	local roll = player.PlayerGui:FindFirstChild("Roll")
	return roll ~= nil and roll:GetAttribute("Busy") == true
end
Store.Remotes:WaitForChild("Notify").OnClientEvent:Connect(function(text: string, color: Color3?, style: string?)
	if style == "cash" or not (releasing or hatching()) then
		show(text, color, style)
		return
	end
	table.insert(held, { text = text, color = color, style = style })
	if releasing then
		return
	end
	releasing = true
	while #held > 0 do
		if hatching() then
			task.wait(0.2)
		else
			local m = table.remove(held, 1)
			show(m.text, m.color, m.style)
			task.wait(0.35)
		end
	end
	releasing = false
end)

---------------------------------------------------------------------------
-- Fit the screen. Phones get tiles big enough for a thumb and stay clear of the thumbstick
-- (bottom-left) and the boat's GRAB buttons (right).
---------------------------------------------------------------------------
local home: { [GuiObject]: UDim2 } = {} -- resting place of each group, for the slide-in
local function fit(g: GuiObject, scale: number, pos: UDim2)
	local sc = g:FindFirstChild("HudScale") or Ui.new("UIScale", { Name = "HudScale", Parent = g })
	sc.Scale = scale
	g.Position = pos
	home[g] = pos
end

local topScale = 1
placeToasts = function()
	-- just under whatever the top stack is showing, and under any big ribbon
	local used = if gui.Enabled then topList.AbsoluteContentSize.Y else 0
	local y = math.max(used, 70 * topScale) + 24 * topScale
	for i, r in bigRows do
		if r.frame.Parent then
			y = math.max(y, messages.AbsoluteSize.Y * 0.3 + (i * 66 + 44) * ribbonScale)
		end
	end
	toastHolder.Position = UDim2.new(0.5, 0, 0, math.floor(y))
end

local function applyScale()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local vpY = cam.ViewportSize.Y
	local phone = vpY < 500
	local s = math.clamp(vpY / 760, 0.55, 1)
	local plateS = if phone then math.max(s, 0.6) else s
	local tileS = if phone then math.max(s, 0.58) else s
	topScale = if phone then 0.68 else s

	local x = if phone then 6 else 12
	local y = if phone then 3 else math.floor(52 * s)
	local menuY = y + math.floor((PLATE_H * 3 + PLATE_GAP * 2) * plateS) + math.floor(16 * tileS)
	fit(stats, plateS, UDim2.fromOffset(x, y))
	fit(menu, tileS, UDim2.fromOffset(x, menuY))
	local right = x + math.floor((TILE * 3 + GAP * 2) * tileS)
	fit(drawer, tileS, UDim2.fromOffset(right + math.floor(16 * tileS), menuY - math.floor(15 * tileS)))
	-- potions: beside the plates, or beside the menu on a phone (the goal ribbon is close by there)
	if phone then
		fit(boosts, plateS, UDim2.fromOffset(right + 8, menuY))
	else
		fit(boosts, plateS, UDim2.fromOffset(x + math.floor((PLATE_W + 14) * plateS), y + 6))
	end
	fit(top, topScale, UDim2.new(0.5, 0, 0, if phone then 3 else math.floor(8 * s)))
	fit(carryBar, if phone then 0.74 else s, UDim2.new(0.5, 0, 1, if phone then -10 else -math.floor(18 * s)))

	toastScale.Scale = if phone then 0.66 else s
	feedScale.Scale = if phone then 0.62 else s
	feedMax = if phone then 3 else 6
	feed.Position = UDim2.new(1, -10, 0, if phone then 3 else 150) -- under the perk chips on big screens
	ribbonScale = if phone then 0.64 else s
	placeToasts()
end
applyScale()
do
	-- the camera object itself can be swapped
	local conn: RBXScriptConnection? = nil
	local function watch()
		if conn then
			conn:Disconnect()
			conn = nil
		end
		local cam = workspace.CurrentCamera
		if cam then
			conn = cam:GetPropertyChangedSignal("ViewportSize"):Connect(applyScale)
			applyScale()
		end
	end
	watch()
	workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watch)
end
topList:GetPropertyChangedSignal("AbsoluteContentSize"):Connect(placeToasts)

-- the HUD slides in from the edges (after the title screen)
local function slideIn()
	applyScale()
	for g, from in { [stats] = Vector2.new(-320, 0), [menu] = Vector2.new(-340, 0), [top] = Vector2.new(0, -190) } do
		local rest = home[g]
		g.Position = rest + UDim2.fromOffset(from.X, from.Y)
		ease(g, if g == menu then 0.75 else 0.6, { Position = rest }, Enum.EasingStyle.Back)
	end
end

player:GetAttributeChangedSignal("InTitle"):Connect(function()
	if player:GetAttribute("InTitle") then
		return
	end
	slideIn()
	table.clear(seenTitle) -- the first goal drops in once the HUD is on screen
	ribbon.Position = UDim2.fromOffset(0, -260)
	task.delay(0.5, function()
		Hud.refresh()
	end)
	local queued = waitingRoom
	waitingRoom = {}
	task.spawn(function()
		task.wait(0.9)
		for _, n in queued do
			Hud.notify(n[1], n[2], n[3])
			task.wait(0.35)
		end
	end)
end)

---------------------------------------------------------------------------
-- State -> HUD
---------------------------------------------------------------------------
local function nextBiome(state)
	for _, b in Config.Biomes do
		if state.speed < b.recSpeed and Config.worldUnlocked(state, b.world) then
			return b
		end
	end
	return nil
end

local potionExpiry: { [string]: number } = {}

-- the next tycoon piece for the banner, and whether you can afford it
local function buildGoal(state): (Goal?, boolean)
	local piece = BuildPath.nextPieces(state.build, 1)[1]
	if not piece then
		return nil, false
	end
	local step = string.format("%s  %d/%d", BuildPath.Stages[piece.stage].name, BuildPath.count(state.build), #BuildPath.Pieces)
	if state.cash >= piece.cost then
		return { kind = "build", icon = "🔨", title = "READY TO BUILD: " .. string.upper(piece.name), sub = "Step on the green pad in your aquarium  (" .. step .. ")", progress = 1, color = T.GREEN }, true
	end
	return {
		kind = "build",
		icon = "🔨",
		title = "NEXT BUILD: " .. string.upper(piece.name),
		sub = string.format("%s of %s   (%s)", Format.cash(state.cash), Format.cash(piece.cost), step),
		progress = state.cash / math.max(piece.cost, 1),
		color = T.GOLD,
	}, false
end

local tip: Goal? = nil -- "Show tips" in Settings takes the ribbon over for a while

local function refresh(state)
	local rebirths = state.rebirths or 0
	local earned = cashPlate.set(state.cash or 0)
	if earned > 0 then
		cashPlate.fly(earned)
	end
	local shells = shellPlate.set(state.gems or 0)
	if shells > 0 then
		shellPlate.fly(shells)
	end
	speedPlate.set(state.speed or 0)
	cashPlate.note.Text = "+" .. Format.cash(state.income or 0) .. "/s"
	speedPlate.note.Text = "+" .. Format.short(state.stepGain or 0) .. "/step"
	shellPlate.note.Text = if rebirths > 0 then "Rebirth " .. rebirths else ""
	for id, left in state.potions or {} do
		-- counted from when the state arrived: the banner refreshes on an old state too
		potionExpiry[id] = state.serverTime - Store.timeOffset + left
	end

	if tip then
		setGoal(tip)
		return
	end
	-- step 0 of the tutorial: you need a base before anything else (the server refuses eggs until then)
	if state.plot == nil then
		setGoal({ kind = "tutorial", icon = "🚩", title = "CLAIM A BASE", sub = "Walk to a free aquarium and hold E on its CLAIM sign" })
		return
	end
	local tut = TUTORIAL[state.tutorial]
	if tut then
		setGoal({ kind = "tutorial", icon = tut[3], title = tut[1], sub = tut[2] })
		return
	end
	-- the shop tour takes turns with the other goals
	local stop, toured = ShopTips.stop()
	if stop and os.time() // 8 % 2 == 0 then
		setGoal({
			kind = "tour",
			icon = stop.glyph,
			title = (if stop.id == "Sail" then "VISIT THE " else "MEET ") .. string.upper(stop.keeper),
			sub = "Follow the arrows: " .. stop.why,
			progress = toured / #ShopTour.Tour,
			color = stop.color,
		})
		return
	end
	local nb = nextBiome(state)
	local build, ready = buildGoal(state)
	if build and (ready or not nb or os.time() // 8 % 2 == 0) then
		setGoal(build)
	elseif nb then
		setGoal({
			kind = "area",
			icon = "🧭",
			title = "NEXT AREA: " .. string.upper(nb.name),
			sub = "Get " .. Format.short(nb.recSpeed) .. " Speed to outrun its guardians  (" .. Format.short(state.speed) .. " now)",
			progress = state.speed / math.max(nb.recSpeed, 1),
			color = rgb(255, 178, 60),
		})
	else
		setGoal(nil)
	end
end
function Hud.refresh()
	if Store.state then
		refresh(Store.state)
	end
end
Store.onChanged(refresh)

-- Settings > Show tips: runs through the how-to-play steps on the goal ribbon
local tipRun = 0
function Hud.replayTips()
	tipRun += 1
	local my = tipRun
	task.spawn(function()
		for i, t in TUTORIAL do
			tip = { kind = "tip", icon = t[3], title = string.format("TIP %d/%d: %s", i, #TUTORIAL, t[1]), sub = t[2], progress = i / #TUTORIAL, color = T.SKY }
			setGoal(tip)
			task.wait(6)
			if my ~= tipRun then
				return
			end
		end
		tip = nil
		Hud.refresh()
	end)
end

-- Potions and the egg timer tick down locally.
local urgent = false
task.spawn(function()
	while true do
		local nextReset = workspace:GetAttribute("NextReset")
		resetChip.Visible = nextReset ~= nil and not chasing
		if nextReset then
			local left = nextReset - Store.serverNow()
			resetLabel.Text = "New eggs " .. Format.time(left)
			local soon = left <= 10
			if soon ~= urgent then
				urgent = soon
				resetLabel.TextColor3 = if soon then rgb(255, 170, 150) else rgb(180, 232, 255)
				resetStroke.Color = if soon then T.CORAL else T.INK
			end
			if soon and left >= 0 and not chasing then
				Ui.pop(resetChip)
			end
		end
		for id, expiry in potionExpiry do
			showBoost(id, expiry - os.time())
		end
		if Store.state and os.time() % 8 == 0 then
			refresh(Store.state) -- the goals take turns
		end
		task.wait(1)
	end
end)

-- In a mini-game the round panel, hearts and boss bar stand where the menu and the goal bar are
local function roundView()
	local free = player:GetAttribute("InMiniGame") == nil
	menu.Visible, boosts.Visible, top.Visible = free, free, free and not player:GetAttribute("ChestOpen")
	if not free then
		drawer.Visible = false
	end
end
player:GetAttributeChangedSignal("InMiniGame"):Connect(roundView)
player:GetAttributeChangedSignal("ChestOpen"):Connect(roundView)
roundView()

return Hud
