-- The hatch panel: opens when you use the prompt on one of your hatching eggs. Shows the time
-- left, whether the egg is slow (its zone is above your hatchery tier) with the tier upgrade,
-- and two Seashell skips, each behind a confirm step: Speed up (-10 min) and Hatch now (price
-- scales with the time left). Also lists which zones each hatchery tier hatches at full speed.
-- The server re-checks every price (PlotService.hatchSkip / upgradeHatchery).
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local ClamBuilder = require(Shared.ClamBuilder)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Panels = require(script.Parent.Panels)
local PassShop = require(script.Parent.PassShop)

local HatchPanel = {}

local player = Players.LocalPlayer
local H = Config.Hatchery
local SHELL = "🐚"
local SHELL_C = Color3.fromRGB(255, 150, 140) -- coral pink: the Seashell colour everywhere
local CASH_C = Color3.fromRGB(80, 200, 90)
local GREY = Color3.fromRGB(110, 115, 135)

local gui = Ui.new("ScreenGui", {
	Name = "HatchPanel",
	ResetOnSpawn = false,
	DisplayOrder = 6,
	IgnoreGuiInset = false,
	Parent = player:WaitForChild("PlayerGui"),
})

local W, HGT = 440, 500
local frame = Ui.panel({
	Name = "Hatch",
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.5),
	Size = UDim2.fromOffset(W, HGT),
	Visible = false,
	Parent = gui,
})
local scale = Ui.new("UIScale", { Parent = frame })
local function applyScale()
	local cam = workspace.CurrentCamera
	if cam then
		local v = cam.ViewportSize
		-- fit under Roblox's top bar (the gui sits below its inset) with a little margin
		scale.Scale = math.clamp(math.min((v.Y - 70) / (HGT + 20), (v.X - 20) / W), 0.4, 1.15)
	end
end
applyScale()
workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(applyScale)

local title = Ui.label({ Position = UDim2.fromOffset(16, 10), Size = UDim2.new(1, -84, 0, 34), TextXAlignment = Enum.TextXAlignment.Left, Parent = frame })
local zoneLabel = Ui.label({ Position = UDim2.fromOffset(16, 44), Size = UDim2.new(1, -84, 0, 22), TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Ui.T.SAND, Parent = frame })
Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 10), Size = UDim2.fromOffset(48, 44), Text = "X" }, Color3.fromRGB(230, 70, 70), function()
	HatchPanel.close()
end).Parent = frame

-- countdown + progress bar
local timeLabel = Ui.label({ Position = UDim2.fromOffset(16, 72), Size = UDim2.new(1, -32, 0, 40), Text = "", TextColor3 = Ui.T.CREAM, Parent = frame })
local barBack = Ui.new("Frame", { Position = UDim2.fromOffset(20, 116), Size = UDim2.new(1, -40, 0, 18), BackgroundColor3 = Ui.T.GLASS_DEEP, BorderSizePixel = 0, Parent = frame })
Ui.corner(9).Parent = barBack
Ui.stroke(2).Parent = barBack
local barFill = Ui.new("Frame", { Size = UDim2.fromScale(0, 1), BackgroundColor3 = SHELL_C, BorderSizePixel = 0, Parent = barBack })
Ui.corner(9).Parent = barFill
Ui.gradient(Color3.fromRGB(255, 210, 190), SHELL_C).Parent = barFill

-- tier status: "Slow: needs Tier 6" + upgrade button, or "Full speed"
local status = Ui.panel({ Position = UDim2.fromOffset(14, 144), Size = UDim2.new(1, -28, 0, 64) }, Color3.fromRGB(60, 40, 80))
status.Parent = frame
local statusText = Ui.label({ Position = UDim2.fromOffset(10, 6), Size = UDim2.new(1, -190, 1, -12), TextXAlignment = Enum.TextXAlignment.Left, TextWrapped = true, Parent = status })
local upgradeBtn = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -8, 0.5, 0), Size = UDim2.fromOffset(170, 48), Text = "" }, CASH_C)
upgradeBtn.Parent = status

-- Seashell skips (buttons) and the confirm step (same spot)
local skipRow = Ui.new("Frame", { Position = UDim2.fromOffset(14, 218), Size = UDim2.new(1, -28, 0, 64), BackgroundTransparency = 1, Parent = frame })
local speedBtn = Ui.button({ Size = UDim2.new(0.5, -5, 1, 0), Text = "" }, Color3.fromRGB(60, 180, 200))
speedBtn.Parent = skipRow
local nowBtn = Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.new(0.5, -5, 1, 0), Text = "" }, SHELL_C)
nowBtn.Parent = skipRow

local confirm = Ui.panel({ Position = UDim2.fromOffset(14, 212), Size = UDim2.new(1, -28, 0, 76), Visible = false }, Color3.fromRGB(120, 60, 70))
confirm.Parent = frame
local confirmText = Ui.label({ Position = UDim2.fromOffset(10, 4), Size = UDim2.new(1, -20, 0, 28), Parent = confirm })
local yesBtn = Ui.button({ Position = UDim2.new(0, 10, 0, 34), Size = UDim2.new(0.5, -15, 0, 36), Text = "Yes" }, Ui.T.GREEN)
yesBtn.Parent = confirm
local noBtn = Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 34), Size = UDim2.new(0.5, -15, 0, 36), Text = "Cancel" }, GREY)
noBtn.Parent = confirm

local balance = Ui.label({ Position = UDim2.fromOffset(16, 290), Size = UDim2.new(1, -32, 0, 22), TextColor3 = Ui.T.SAND, Parent = frame })

-- tier ladder
Ui.label({ Position = UDim2.fromOffset(16, 318), Size = UDim2.new(1, -32, 0, 24), Text = "Hatchery tiers: zones hatched at full speed", TextXAlignment = Enum.TextXAlignment.Left, Parent = frame })
local ladder = Ui.new("ScrollingFrame", {
	Position = UDim2.fromOffset(14, 346),
	Size = UDim2.new(1, -28, 1, -358),
	BackgroundTransparency = 1,
	BorderSizePixel = 0,
	ScrollBarThickness = 6,
	AutomaticCanvasSize = Enum.AutomaticSize.Y,
	CanvasSize = UDim2.new(),
	Parent = frame,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, 4), SortOrder = Enum.SortOrder.LayoutOrder, Parent = ladder })
local ladderRows: { { row: Frame, label: TextLabel } } = {}
for t = 1, H.MAX_TIER do
	local row = Ui.panel({ LayoutOrder = t, Size = UDim2.new(1, -10, 0, 34) }, Color3.fromRGB(45, 30, 75))
	row.Parent = ladder
	local label = Ui.label({ Position = UDim2.fromOffset(8, 4), Size = UDim2.new(1, -16, 1, -8), TextXAlignment = Enum.TextXAlignment.Left, Parent = row })
	ladderRows[t] = { row = row, label = label }
end

---------------------------------------------------------------------------
local current: number? = nil -- hatchery number on show
local pending: string? = nil -- "speed" | "now" while confirming
local pendingCost = 0

local function setButton(b: TextButton, text: string, color: Color3, enabled: boolean)
	b.Text = text
	b.Active = enabled
	b.AutoButtonColor = false
	local g = b:FindFirstChildOfClass("UIGradient")
	if g then
		local h, s, v = (if enabled then color else GREY):ToHSV()
		g.Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromHSV(h, s * 0.55, math.min(v * 1.25, 1))),
			ColorSequenceKeypoint.new(0.45, Color3.fromHSV(h, s * 0.85, math.min(v * 1.05, 1))),
			ColorSequenceKeypoint.new(1, Color3.fromHSV(h, s, v * 0.75)),
		})
	end
end

local function entryOf(n: number?): any
	local state = Store.state
	if not n or not state or not state.tankContent then
		return nil
	end
	local e = state.tankContent[tostring(n)]
	return if e and e.kind == "clam" then e else nil
end

local function refresh()
	local state = Store.state
	local e = entryOf(current)
	if not state or not e then
		HatchPanel.close()
		return
	end
	local left = math.max(0, (e.hatchEnd or 0) - Store.serverNow())
	local total = math.max(1, e.hatchSecs or 1)
	local tier = state.hatchTier or 1
	local need = e.needTier or 1
	local shells = state.gems or 0

	title.Text = ClamBuilder.displayName(e.rarity, e.variant, e.world)
	title.TextColor3 = Config.Rarities[e.rarity].color
	zoneLabel.Text = if e.biome and Config.Biomes[e.biome] then "From " .. Config.Biomes[e.biome].name .. "  -  Hatchery " .. current else "Hatchery " .. current
	barFill.Size = UDim2.fromScale(math.clamp(1 - left / total, 0, 1), 1)

	if left <= 0 then
		timeLabel.Text = "READY! Hold E on the egg to open it"
		timeLabel.TextColor3 = Ui.T.GREEN
	else
		timeLabel.Text = "Opening in " .. Format.time(left)
		timeLabel.TextColor3 = Ui.T.CREAM
	end

	-- tier status
	if e.slow then
		statusText.Text = string.format("Slow hatch: %s eggs need Hatchery Tier %d (yours: %d)", if e.biome then Config.Biomes[e.biome].name else "These", need, tier)
		statusText.TextColor3 = Color3.fromRGB(255, 210, 170)
	elseif need > 1 then
		statusText.Text = "Full speed: your Tier " .. tier .. " hatchery handles this zone"
		statusText.TextColor3 = Ui.T.GREEN
	else
		statusText.Text = "Full speed for this egg"
		statusText.TextColor3 = Ui.T.GREEN
	end
	if tier >= H.MAX_TIER then
		setButton(upgradeBtn, "Max tier", GREY, false)
	else
		local cost = H.Cost[tier + 1]
		setButton(upgradeBtn, "Tier " .. (tier + 1) .. "  " .. Format.cash(cost), CASH_C, (state.cash or 0) >= cost)
	end

	-- skips
	local nowCost = Config.hatchNowCost(left)
	local canSpeed = left > H.SPEED_UP_SECONDS
	if left <= 0 then
		setButton(speedBtn, "Speed up", GREY, false)
		setButton(nowBtn, "Open it!", Ui.T.GREEN, true)
	else
		setButton(speedBtn, if canSpeed then string.format("Speed up -%s\n%s %d", Format.duration(H.SPEED_UP_SECONDS), SHELL, H.SPEED_UP_SHELLS) else "Speed up\n(under 10m)", Color3.fromRGB(60, 180, 200), canSpeed and shells >= H.SPEED_UP_SHELLS)
		setButton(nowBtn, string.format("Hatch now\n%s %d", SHELL, nowCost), SHELL_C, shells >= nowCost)
	end
	if pending == "now" then
		pendingCost = nowCost
		confirmText.Text = string.format("Hatch now for %s %d Seashells?", SHELL, nowCost)
		if left <= 0 then
			pending = nil
		end
	end
	confirm.Visible = pending ~= nil
	skipRow.Visible = pending == nil
	balance.Text = string.format("You have %s %s Seashells", SHELL, Format.short(shells))

	for t, r in ladderRows do
		local zones = Config.zonesForTier(t, true)
		local cost = if t > 1 then "  (" .. Format.cash(H.Cost[t]) .. ")" else ""
		r.label.Text = string.format("Tier %d%s:  %s", t, cost, table.concat(zones, ", "))
		local mine = t <= tier
		r.label.TextColor3 = if t == need then Ui.T.GOLD elseif mine then Ui.T.GREEN else Ui.T.CREAM
		r.row.BackgroundTransparency = if t == tier then 0 else 0.06
	end
end

-- Short on Seashells: show the Lagoon Store's Seashell packs.
local function needShells()
	HatchPanel.close()
	PassShop.open("Gems150")
end

speedBtn.Activated:Connect(function()
	local e = entryOf(current)
	if not e or (e.hatchEnd or 0) - Store.serverNow() <= H.SPEED_UP_SECONDS then
		return
	end
	if not speedBtn.Active then
		needShells()
		return
	end
	pending = "speed"
	pendingCost = H.SPEED_UP_SHELLS
	confirmText.Text = string.format("Speed up %s for %s %d Seashells?", Format.duration(H.SPEED_UP_SECONDS), SHELL, H.SPEED_UP_SHELLS)
	refresh()
end)
nowBtn.Activated:Connect(function()
	local e = entryOf(current)
	if not e then
		return
	end
	if (e.hatchEnd or 0) - Store.serverNow() <= 0 then
		Store.request("HatchSkip", current, "now", 0) -- already ready: just opens it
		HatchPanel.close()
		return
	end
	if not nowBtn.Active then
		needShells()
		return
	end
	pending = "now"
	refresh()
end)
yesBtn.Activated:Connect(function()
	if pending and current then
		Store.request("HatchSkip", current, pending, pendingCost)
		local wasNow = pending == "now"
		pending = nil
		if wasNow then
			HatchPanel.close() -- the opening animation takes over
		end
	end
end)
noBtn.Activated:Connect(function()
	pending = nil
	refresh()
end)
upgradeBtn.Activated:Connect(function()
	if upgradeBtn.Active then
		Store.request("UpgradeHatchery")
	end
end)

function HatchPanel.open(n: number)
	if not entryOf(n) then
		return
	end
	Panels.close()
	current = n
	pending = nil
	applyScale() -- the camera (and its viewport signal) can change after this script starts
	frame.Visible = true
	-- pop in to the fitted scale (Ui.pop would tween the UIScale to 1 and undo the fit)
	local fit = scale.Scale
	scale.Scale = fit * 0.6
	TweenService:Create(scale, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = fit }):Play()
	refresh()
end

function HatchPanel.close()
	current = nil
	pending = nil
	frame.Visible = false
end

-- Your own hatchery's prompt on a hatching egg opens the panel (the server ignores it).
ProximityPromptService.PromptTriggered:Connect(function(prompt)
	if prompt.Name ~= "TankPrompt" then
		return
	end
	local tank = prompt.Parent and prompt.Parent.Parent
	local plot = tank and tank.Parent and tank.Parent.Parent
	if not tank or not plot or plot:GetAttribute("Owner") ~= player.UserId then
		return
	end
	local n = tonumber(string.match(tank.Name, "^Tank(%d+)$"))
	local e = entryOf(n)
	if n and e and (e.hatchEnd or 0) > Store.serverNow() then
		HatchPanel.open(n)
	end
end)

Store.onChanged(function()
	if current then
		refresh()
	end
end)

-- tick the countdown; close if you walk away from the egg
local acc = 0
RunService.Heartbeat:Connect(function(dt)
	if not current then
		return
	end
	acc += dt
	if acc < 0.25 then
		return
	end
	acc = 0
	refresh()
	local hrp = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local idx = player:GetAttribute("PlotIndex")
	local plots = workspace:FindFirstChild("Map") and workspace.Map:FindFirstChild("Plots")
	if hrp and idx and plots then
		for _, plot in plots:GetChildren() do
			if plot:GetAttribute("Owner") == player.UserId then
				local tank = plot:FindFirstChild("Tanks") and plot.Tanks:FindFirstChild("Tank" .. tostring(current))
				local anchor = tank and tank:FindFirstChild("Anchor") :: BasePart?
				if anchor and (anchor.Position - hrp.Position).Magnitude > 30 then
					HatchPanel.close()
				end
			end
		end
	end
end)

return HatchPanel
