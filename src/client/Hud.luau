-- Main HUD: stats, menu buttons, objective banner, notifications, carrying bar, chase alert.
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local BuildPath = require(ReplicatedStorage.Shared.BuildPath)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)

local player = Players.LocalPlayer
local Hud = {}

local gui = Ui.new("ScreenGui", {
	Name = "HUD",
	ResetOnSpawn = false,
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Parent = player:WaitForChild("PlayerGui"),
})
Hud.gui = gui

---------------------------------------------------------------------------
-- Stats (bottom-left)
---------------------------------------------------------------------------
local stats = Ui.new("Frame", {
	Name = "Stats",
	BackgroundTransparency = 1,
	Position = UDim2.fromOffset(12, 64),
	Size = UDim2.fromOffset(260, 130),
	Parent = gui,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = stats })
Ui.new("UIPadding", { PaddingLeft = UDim.new(0, 6), PaddingTop = UDim.new(0, 4), Parent = stats })
stats.Size = UDim2.fromOffset(260, 150)

-- Sunset Lagoon: each stat sits on a shell badge (shell colour = the stat's colour)
local function statRow(order: number, color: Color3, icon: string): TextLabel
	local value = Ui.shellBadge({ LayoutOrder = order, Size = UDim2.fromOffset(214, 30), Parent = stats }, icon, color)
	return value
end
local cashLabel = statRow(1, Color3.fromRGB(90, 200, 110), "$")
local speedLabel = statRow(2, Color3.fromRGB(255, 170, 60), ">")
local gemsLabel = statRow(3, Color3.fromRGB(255, 150, 140), "🐚") -- Seashells (the gems currency)
local potionLabel = Ui.label({
	LayoutOrder = 4,
	Size = UDim2.new(1, 0, 0, 20),
	TextXAlignment = Enum.TextXAlignment.Left,
	TextColor3 = Color3.fromRGB(235, 190, 255),
	Parent = stats,
})

---------------------------------------------------------------------------
-- Menu buttons (left): a 3-wide grid; the Daily Chest is the last cell
---------------------------------------------------------------------------
local menu = Ui.new("Frame", {
	Name = "Menu",
	BackgroundTransparency = 1,
	Position = UDim2.fromOffset(12, 206),
	Size = UDim2.fromOffset(268, 196), -- 3 columns, so the Daily Chest fits beside Store / Emote
	Parent = gui,
})
Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(84, 60), CellPadding = UDim2.fromOffset(8, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = menu })
Hud.menuButtons = {}
function Hud.addMenuButton(name: string, text: string, color: Color3, onClick: () -> ())
	local count = 0
	for _ in Hud.menuButtons do
		count += 1
	end
	local b = Ui.button({ Name = name, LayoutOrder = count, Size = UDim2.fromOffset(84, 60), Text = text, Parent = menu }, color, onClick)
	Hud.menuButtons[name] = b
	return b
end

---------------------------------------------------------------------------
-- Daily Chest button: the last cell of the menu grid. A free Silver gift every 20 hours; the
-- server keeps the timer (LobbyService.claimDaily, attribute DailyChestAt). Click it when it's
-- ready to open it; on cooldown it shows the odds and the time left.
---------------------------------------------------------------------------
local DAILY_SECONDS = 20 * 3600
local CHEST_C = Color3.fromRGB(205, 130, 60)
local chestPopup: Frame? = nil
local chestBtn = Ui.button({ Name = "DailyChest", LayoutOrder = 999, Size = UDim2.fromOffset(84, 60), Text = "", Parent = menu }, CHEST_C)
chestBtn:FindFirstChildOfClass("UIPadding"):Destroy()
-- the gift icon from the Game UI Icon Pack (see Ui.ICONS)
Ui.new("ImageLabel", {
	Name = "Icon",
	BackgroundTransparency = 1,
	Image = Ui.ICONS.gift,
	ScaleType = Enum.ScaleType.Fit,
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 2),
	Size = UDim2.fromOffset(34, 32),
	Parent = chestBtn,
})
local chestText = Ui.label({ Name = "Timer", Position = UDim2.new(0, 3, 1, -21), Size = UDim2.new(1, -6, 0, 17), Text = "", Parent = chestBtn })
local chestDot = Ui.new("Frame", { Name = "Ready", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, -4, 0, 4), Size = UDim2.fromOffset(20, 20), BackgroundColor3 = Color3.fromRGB(255, 70, 70), Visible = false, ZIndex = 6, Parent = chestBtn })
Ui.corner(10).Parent = chestDot
Ui.stroke(2).Parent = chestDot
Ui.label({ Size = UDim2.fromScale(1, 1), Text = "!", ZIndex = 7, Parent = chestDot })
local chestStroke = chestBtn:FindFirstChildOfClass("UIStroke") :: UIStroke

local function chestLeft(): number
	return (player:GetAttribute("DailyChestAt") or 0) + DAILY_SECONDS - Store.serverNow()
end
local function hms(left: number): string
	return string.format("%d:%02d:%02d", left // 3600, (left % 3600) // 60, left % 60)
end

-- the odds of the Silver gift (the same table the server rolls)
local function chestOdds(): string
	-- matches LobbyService.claimDaily's roll; better chests give better prizes
	return "Chest: Silver 80%   Gold 20%\nGold chests can hold Legendary and Mythic eggs!"
end

local function closeChestPopup()
	if chestPopup then
		chestPopup:Destroy()
		chestPopup = nil
	end
end
local function openChestPopup()
	closeChestPopup()
	local p = Ui.panel({ Name = "DailyChestInfo", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(380, 200), ZIndex = 20, Parent = gui }, Color3.fromRGB(25, 55, 95))
	chestPopup = p
	Ui.label({ Position = UDim2.new(0, 14, 0, 10), Size = UDim2.new(1, -70, 0, 34), Text = "DAILY CHEST", TextColor3 = Ui.T.GOLD, TextXAlignment = Enum.TextXAlignment.Left, Parent = p })
	Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 8), Size = UDim2.fromOffset(44, 40), Text = "X", Parent = p }, Color3.fromRGB(230, 70, 70), closeChestPopup)
	Ui.label({ Position = UDim2.new(0, 14, 0, 54), Size = UDim2.new(1, -28, 0, 56), Text = "A free gift every 20 hours!\n" .. chestOdds(), TextWrapped = true, Parent = p })
	local timer = Ui.label({ Position = UDim2.new(0, 14, 1, -66), Size = UDim2.new(1, -28, 0, 50), Text = "", TextColor3 = Color3.fromRGB(170, 230, 255), Parent = p })
	local sc = Ui.new("UIScale", { Parent = p })
	sc.Scale = math.clamp(workspace.CurrentCamera.ViewportSize.Y / 760, 0.7, 1)
	task.spawn(function()
		while chestPopup == p do
			local left = chestLeft()
			if left <= 0 then
				closeChestPopup() -- it's ready: the button lights up
				break
			end
			timer.Text = "Refills in " .. hms(math.floor(left))
			task.wait(0.5)
		end
	end)
end

chestBtn.Activated:Connect(function()
	if chestLeft() <= 0 then
		closeChestPopup()
		Store.request("DailyChest")
	elseif chestPopup then
		closeChestPopup()
	else
		openChestPopup()
	end
end)

task.spawn(function()
	local pulse = 0
	while true do
		local left = chestLeft()
		local ready = player:GetAttribute("DailyChestAt") ~= nil and left <= 0
		chestDot.Visible = ready
		if ready then
			pulse += 1
			chestText.Text = "OPEN!"
			chestText.TextColor3 = Ui.T.GREEN
			chestStroke.Color = if pulse % 2 == 0 then Ui.T.GOLD else Ui.T.INK
			chestStroke.Thickness = if pulse % 2 == 0 then 4 else 3
		else
			chestText.Text = if player:GetAttribute("DailyChestAt") == nil then "..." else hms(math.max(0, math.floor(left)))
			chestText.TextColor3 = Ui.T.CREAM
			chestStroke.Color = Ui.T.INK
			chestStroke.Thickness = 3
		end
		task.wait(0.5)
	end
end)

---------------------------------------------------------------------------
-- Objective banner (top)
---------------------------------------------------------------------------
local banner = Ui.panel({
	Name = "Objective",
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 8),
	Size = UDim2.fromOffset(440, 64),
	Parent = gui,
}, Color3.fromRGB(25, 55, 95))
local bannerTitle = Ui.label({ Position = UDim2.new(0, 12, 0, 4), Size = UDim2.new(1, -24, 0, 30), TextColor3 = Color3.fromRGB(255, 220, 90), Parent = banner })
local bannerSub = Ui.label({ Position = UDim2.new(0, 12, 0, 34), Size = UDim2.new(1, -24, 0, 22), Parent = banner })

local TUTORIAL = {
	{ "STEAL YOUR FIRST EGG", "Walk into the sea to launch your boat, sail over a glowing egg and press GRAB" },
	{ "SAIL HOME!", "Get back to the beach before the guardian catches your boat" },
	{ "PLACE YOUR EGG", "Go into your aquarium and hold E at an empty hatchery" },
	{ "OPEN YOUR EGG", "When the timer ends, hold E on the hatchery - your fish swims into the Big Tank" },
	{ "COLLECT YOUR CASH", "Your fish earn money! Stand on the green pad to collect it" },
	{ "GET A FASTER BOAT", "Run on your Boat Workshop's runway to gain Speed" },
}

local resetLabel = Ui.label({
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 76),
	Size = UDim2.fromOffset(240, 22),
	TextColor3 = Color3.fromRGB(170, 230, 255),
	Parent = gui,
})

---------------------------------------------------------------------------
-- Carrying bar + chase alert
---------------------------------------------------------------------------
local carryBar = Ui.panel({
	Name = "Carry",
	AnchorPoint = Vector2.new(0.5, 1),
	Position = UDim2.new(0.5, 0, 1, -16),
	Size = UDim2.fromOffset(340, 56),
	Visible = false,
	Parent = gui,
}, Color3.fromRGB(30, 60, 100))
local carryLabel = Ui.label({ Position = UDim2.new(0, 12, 0, 8), Size = UDim2.new(1, -140, 1, -16), TextXAlignment = Enum.TextXAlignment.Left, Parent = carryBar })
local function dropCarried()
	if player:GetAttribute("Carrying") then
		Store.request("DropClam")
	end
end
local dropBtn = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -8, 0.5, 0), Size = UDim2.fromOffset(118, 40), Text = "DROP IT", Parent = carryBar }, Color3.fromRGB(230, 80, 60), dropCarried)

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
	local t = UserInputService:GetLastInputType()
	if t == Enum.UserInputType.Touch then
		dropBtn.Text = "DROP IT"
	elseif string.find(t.Name, "Gamepad") then
		dropBtn.Text = "DROP (Y)"
	else
		dropBtn.Text = "DROP [F]"
	end
end
dropHint()
UserInputService.LastInputTypeChanged:Connect(dropHint)

local vignette = Ui.new("Frame", {
	Name = "ChaseVignette",
	BackgroundColor3 = Color3.fromRGB(255, 0, 0),
	BackgroundTransparency = 1,
	Size = UDim2.fromScale(1, 1),
	ZIndex = 0,
	Parent = gui,
})
Ui.new("UIGradient", {
	Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(0.25, 1),
		NumberSequenceKeypoint.new(0.75, 1),
		NumberSequenceKeypoint.new(1, 0),
	}),
	Parent = vignette,
})
local chaseLabel = Ui.label({
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 102),
	Size = UDim2.fromOffset(520, 40),
	Text = "RUN HOME! THE SHARK IS COMING!",
	TextColor3 = Color3.fromRGB(255, 80, 80),
	Visible = false,
	Parent = gui,
})

local meter = Ui.panel({
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 144),
	Size = UDim2.fromOffset(360, 26),
	Visible = false,
	Parent = gui,
}, Color3.fromRGB(20, 30, 50))
local meterFill = Ui.new("Frame", { BackgroundColor3 = Color3.fromRGB(90, 230, 120), BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), Parent = meter })
Ui.corner(12).Parent = meterFill
local meterText = Ui.label({ Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = meter })

local chaserName = "Guardian" -- the species chasing you, set by Hud.setChase

-- home: studs left to the beach, shark: studs between you and the shark, total: distance at the start
function Hud.updateChaseMeter(home: number, shark: number, total: number)
	meterFill.Size = UDim2.fromScale(math.clamp(1 - home / math.max(total, 1), 0, 1), 1)
	meterFill.BackgroundColor3 = if shark < 25 then Color3.fromRGB(255, 80, 80) elseif shark < 50 then Color3.fromRGB(255, 200, 60) else Color3.fromRGB(90, 230, 120)
	meterText.Text = string.format("Beach: %dm   %s: %dm", math.max(0, math.floor(home)), chaserName, math.max(0, math.floor(shark)))
end

local chasing = false
function Hud.setChase(active: boolean, species: string?)
	chasing = active
	if species then
		chaserName = species
		chaseLabel.Text = "RUN HOME! THE " .. string.upper(species) .. " WOKE UP!"
	end
	chaseLabel.Visible = active
	meter.Visible = active
	if active then
		task.spawn(function()
			while chasing do
				TweenService:Create(vignette, TweenInfo.new(0.4), { BackgroundTransparency = 0.55 }):Play()
				task.wait(0.4)
				TweenService:Create(vignette, TweenInfo.new(0.4), { BackgroundTransparency = 0.85 }):Play()
				task.wait(0.4)
			end
			TweenService:Create(vignette, TweenInfo.new(0.3), { BackgroundTransparency = 1 }):Play()
		end)
	end
end

local function updateCarry()
	local carrying = player:GetAttribute("Carrying")
	carryBar.Visible = carrying ~= nil
	if carrying then
		carryLabel.Text = "Carrying: " .. tostring(carrying)
	end
end
player:GetAttributeChangedSignal("Carrying"):Connect(updateCarry)
updateCarry()

---------------------------------------------------------------------------
-- Notifications
---------------------------------------------------------------------------
local toastHolder = Ui.new("Frame", {
	BackgroundTransparency = 1,
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 176),
	Size = UDim2.fromOffset(600, 300),
	Parent = gui,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, 4), HorizontalAlignment = Enum.HorizontalAlignment.Center, Parent = toastHolder })

local feed = Ui.new("Frame", {
	BackgroundTransparency = 1,
	AnchorPoint = Vector2.new(1, 0),
	Position = UDim2.new(1, -12, 0, 80),
	Size = UDim2.fromOffset(360, 200),
	Parent = gui,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, 2), HorizontalAlignment = Enum.HorizontalAlignment.Right, Parent = feed })

local function fadeAndDestroy(l: TextLabel, delay: number)
	task.delay(delay, function()
		local t = TweenService:Create(l, TweenInfo.new(0.5), { TextTransparency = 1 })
		local s = l:FindFirstChildOfClass("UIStroke")
		if s then
			TweenService:Create(s, TweenInfo.new(0.5), { Transparency = 1 }):Play()
		end
		t:Play()
		t.Completed:Wait()
		l:Destroy()
	end)
end

local TextChatService = game:GetService("TextChatService")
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

local bigRows: { [number]: TextLabel } = {} -- big notices on screen, by row

function Hud.notify(text: string, color: Color3?, style: string?)
	color = color or Color3.new(1, 1, 1)
	if style == "global" then
		local l = Ui.label({ Size = UDim2.new(1, 0, 0, 22), Text = text, TextColor3 = color, TextXAlignment = Enum.TextXAlignment.Right, Parent = feed })
		fadeAndDestroy(l, 8)
		if #feed:GetChildren() > 8 then
			for _, c in feed:GetChildren() do
				if c:IsA("TextLabel") then
					c:Destroy()
					break
				end
			end
		end
	elseif style == "cash" then
		local l = Ui.label({
			Position = UDim2.new(0, 24, 1, -200),
			Size = UDim2.fromOffset(220, 40),
			Text = text,
			TextColor3 = color,
			TextXAlignment = Enum.TextXAlignment.Left,
			Parent = gui,
		})
		TweenService:Create(l, TweenInfo.new(1.2), { Position = UDim2.new(0, 24, 1, -260) }):Play()
		fadeAndDestroy(l, 0.8)
	elseif style == "banner" or style == "big" then
		-- two big notices at once (escape reward + "SAFE ZONE") stack instead of overlapping
		local row = 0
		while bigRows[row] and bigRows[row].Parent do
			row += 1
		end
		local l = Ui.label({
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.new(0.5, 0, 0.3, row * 54),
			Size = UDim2.fromOffset(if style == "banner" then 700 else 640, if style == "banner" then 70 else 46),
			Text = text,
			TextColor3 = color,
			StrokeThickness = 3,
			Parent = gui,
		})
		bigRows[row] = l
		Ui.pop(l)
		fadeAndDestroy(l, 3)
	else
		local l = Ui.label({ Size = UDim2.new(1, 0, 0, 32), Text = text, TextColor3 = color, Parent = toastHolder })
		Ui.pop(l)
		fadeAndDestroy(l, 2.5)
	end
end

Store.Remotes:WaitForChild("Notify").OnClientEvent:Connect(function(text: string, color: Color3?, style: string?)
	if style == "global" or style == "banner" then
		chatLine(text, color or Color3.new(1, 1, 1))
	end
	Hud.notify(text, color, style)
end)

---------------------------------------------------------------------------
-- Scale the HUD down on small (phone) screens
---------------------------------------------------------------------------
local scaled = { stats, menu, banner, carryBar, chaseLabel, meter, resetLabel }
local function applyScale()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local s = math.clamp(cam.ViewportSize.Y / 760, 0.55, 1)
	for _, g in scaled do
		local sc = g:FindFirstChild("HudScale") or Ui.new("UIScale", { Name = "HudScale", Parent = g })
		sc.Scale = s
	end
	menu.Position = UDim2.fromOffset(12, 64 + math.floor(136 * s))
	banner.Position = UDim2.new(0.5, 0, 0, math.floor(8 * s))
	resetLabel.Position = UDim2.new(0.5, 0, 0, math.floor(76 * s))
	chaseLabel.Position = UDim2.new(0.5, 0, 0, math.floor(102 * s))
	meter.Position = UDim2.new(0.5, 0, 0, math.floor(144 * s))
end
applyScale()
workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(applyScale)

---------------------------------------------------------------------------
-- State -> HUD
---------------------------------------------------------------------------
local function nextBiome(speed: number, rebirths: number)
	for _, b in Config.Biomes do
		if Config.Worlds[b.world].rebirths <= rebirths and speed < b.recSpeed then
			return b
		end
	end
	return nil
end

local potionExpiry: { [string]: number } = {}

-- the next tycoon piece for the banner: title, subtitle, can you afford it
local function nextBuild(state): (string?, string?, boolean)
	local piece = BuildPath.nextPieces(state.build, 1)[1]
	if not piece then
		return nil, nil, false
	end
	local step = string.format("%s  %d/%d", BuildPath.Stages[piece.stage].name, BuildPath.count(state.build), #BuildPath.Pieces)
	if state.cash >= piece.cost then
		return "READY TO BUILD: " .. string.upper(piece.name), "Step on the green pad in your aquarium   (" .. step .. ")", true
	end
	return "NEXT BUILD: " .. string.upper(piece.name), string.format("%s of %s   (%s)", Format.cash(state.cash), Format.cash(piece.cost), step), false
end

local function refresh(state)
	gemsLabel.Text = "Seashells: " .. Format.short(state.gems) .. (if (state.rebirths or 0) > 0 then "   Rebirth " .. state.rebirths else "")
	speedLabel.Text = string.format("Speed: %s  (+%s/step)", Format.short(state.speed), Format.short(state.stepGain))
	cashLabel.Text = Format.cash(state.cash) .. "  (" .. Format.cash(state.income) .. "/s)"
	for id, left in state.potions do
		-- counted from when the state arrived: the banner refreshes on an old state too
		potionExpiry[id] = state.serverTime - Store.timeOffset + left
	end

	-- step 0 of the tutorial: you need a base before anything else (the server refuses eggs until then)
	local tut = if state.plot == nil then { "CLAIM A BASE", "Walk to a free aquarium and hold E on its CLAIM sign" } else TUTORIAL[state.tutorial]
	if tut then
		bannerTitle.Text = tut[1]
		bannerSub.Text = tut[2]
		banner.Visible = true
	else
		local nb = nextBiome(state.speed, state.rebirths or 0)
		local title, sub, ready = nextBuild(state)
		if title and (ready or not nb or os.time() // 8 % 2 == 0) then
			bannerTitle.Text = title
			bannerSub.Text = sub :: string
			banner.Visible = true
		elseif nb then
			bannerTitle.Text = "NEXT AREA: " .. string.upper(nb.name)
			bannerSub.Text = "Recommended " .. Format.short(nb.recSpeed) .. " Speed to outrun its guardians (" .. Format.short(state.speed) .. " now)"
			banner.Visible = true
		else
			banner.Visible = false
		end
	end
end
Store.onChanged(refresh)

-- Potions and reset timer tick down locally.
task.spawn(function()
	while true do
		local nextReset = workspace:GetAttribute("NextReset")
		if nextReset then
			resetLabel.Text = "Eggs reset in " .. Format.time(nextReset - Store.serverNow())
		end
		local potionText = {}
		for id, expiry in potionExpiry do
			local left = expiry - os.time()
			if left > 0 then
				table.insert(potionText, (if id == "HatchRush" then "Hatch Rush " elseif id == "Repel" then "Repel " else id .. " x2 ") .. Format.time(left))
			end
		end
		potionLabel.Text = table.concat(potionText, "   ")
		if Store.state and os.time() % 8 == 0 then
			refresh(Store.state) -- the banner takes turns
		end
		task.wait(1)
	end
end)

return Hud
