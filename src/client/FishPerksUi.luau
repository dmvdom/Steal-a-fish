-- Fish perks UI (Shared/FishPerks): the HUD row of active perks from your followed fish, a
-- "Perk fish!" banner after a hatch reveal, and the shield glow. Values come from the server
-- snapshot (state.perks); this only displays them.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishPerks = require(Shared.FishPerks)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Roll = require(script.Parent.Roll)

local player = Players.LocalPlayer

local gui = Ui.new("ScreenGui", {
	Name = "FishPerks",
	ResetOnSpawn = false,
	DisplayOrder = 3,
	IgnoreGuiInset = false,
	Parent = player:WaitForChild("PlayerGui"),
})

---------------------------------------------------------------------------
-- HUD row: one chip per active perk (max 7 kinds, usually 1-3)
---------------------------------------------------------------------------
local row = Ui.new("Frame", {
	Name = "ActivePerks",
	BackgroundTransparency = 1,
	AnchorPoint = Vector2.new(1, 0),
	Position = UDim2.new(1, -12, 0, 64),
	Size = UDim2.fromOffset(170, 200),
	Parent = gui,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, 4), HorizontalAlignment = Enum.HorizontalAlignment.Right, SortOrder = Enum.SortOrder.LayoutOrder, Parent = row })

local shown = ""
local function render(state)
	local perks = state.perks or {}
	local key = ""
	for _, kind in FishPerks.ORDER do
		key ..= tostring(perks[kind] or 0) .. ","
	end
	if key == shown then
		return
	end
	shown = key
	for _, c in row:GetChildren() do
		if c:IsA("TextLabel") then
			c:Destroy()
		end
	end
	for i, kind in FishPerks.ORDER do
		local v = perks[kind]
		if v and v > 0 then
			local t = FishPerks.Types[kind]
			local capped = v >= t.cap
			local chip = Ui.new("TextLabel", {
				LayoutOrder = i,
				Size = UDim2.fromOffset(170, 24),
				BackgroundColor3 = Color3.fromRGB(15, 25, 45),
				BackgroundTransparency = 0.2,
				Font = Enum.Font.FredokaOne,
				Text = FishPerks.describe(kind, v) .. (if capped then " (max)" else ""),
				TextColor3 = if capped then Color3.fromRGB(255, 200, 60) else Color3.fromRGB(255, 240, 200),
				TextScaled = true,
				Parent = row,
			})
			Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = chip })
			Ui.new("UIPadding", { PaddingLeft = UDim.new(0, 8), PaddingRight = UDim.new(0, 8), PaddingTop = UDim.new(0, 3), PaddingBottom = UDim.new(0, 3), Parent = chip })
			local stroke = Instance.new("UIStroke")
			stroke.Color = Color3.fromRGB(255, 220, 90)
			stroke.Transparency = 0.4
			stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
			stroke.Parent = chip
		end
	end
end

Store.Changed:Connect(render)
if Store.state then
	render(Store.state)
end

---------------------------------------------------------------------------
-- After a hatch reveal: show the new fish's perk / tank theme
---------------------------------------------------------------------------
local banner = Ui.new("TextLabel", {
	Name = "PerkBanner",
	AnchorPoint = Vector2.new(0.5, 1),
	Position = UDim2.new(0.5, 0, 1, -150),
	Size = UDim2.fromOffset(420, 44),
	BackgroundColor3 = Color3.fromRGB(15, 25, 45),
	BackgroundTransparency = 0.15,
	Font = Enum.Font.FredokaOne,
	TextColor3 = Color3.fromRGB(255, 220, 90),
	TextScaled = true,
	Visible = false,
	Parent = gui,
})
Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = banner })
Ui.new("UIPadding", { PaddingLeft = UDim.new(0, 14), PaddingRight = UDim.new(0, 14), PaddingTop = UDim.new(0, 6), PaddingBottom = UDim.new(0, 6), Parent = banner })
local bannerStroke = Instance.new("UIStroke")
bannerStroke.Color = Color3.fromRGB(255, 220, 90)
bannerStroke.Thickness = 2
bannerStroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
bannerStroke.Parent = banner

local bannerToken = 0
local function showBanner(spec)
	local parts = {}
	local perk = FishPerks.label(spec)
	if perk then
		table.insert(parts, "Follow it: " .. perk)
	end
	local theme = FishPerks.themeLabel(spec)
	if theme then
		table.insert(parts, theme .. " in your Big Tank")
	end
	if #parts == 0 then
		return
	end
	bannerToken += 1
	local my = bannerToken
	banner.Text = "✨ Perk fish!  " .. table.concat(parts, "  ·  ")
	banner.Visible = true
	Ui.pop(banner)
	task.delay(5, function()
		if my == bannerToken then
			banner.Visible = false
		end
	end)
end

-- Roll.play yields until its reveal is done; wrap it so the banner follows the reveal.
-- Banners wait until no other egg is next in line (it would cover them) and show one after another.
local play = Roll.play
local bannerQueue: { any } = {}
local bannerRunning = false
local function queueBanner(spec: any)
	table.insert(bannerQueue, spec)
	if bannerRunning then
		return
	end
	bannerRunning = true
	local rollGui = player.PlayerGui:FindFirstChild("Roll")
	while #bannerQueue > 0 do
		while rollGui and rollGui:GetAttribute("Busy") do
			task.wait(0.2)
		end
		showBanner(table.remove(bannerQueue, 1))
		task.wait(if #bannerQueue > 0 then 3 else 0)
	end
	bannerRunning = false
end
Roll.play = function(data, ...)
	local spec = data and Config.FishByName[data.fish]
	if spec and (FishPerks.ByFish[spec.name] or FishPerks.ThemeByFish[spec.name]) then
		task.spawn(function()
			play(data)
			queueBanner(spec)
		end)
		return
	end
	return play(data, ...)
end

---------------------------------------------------------------------------
-- Shield glow: the server sets ShieldUntil (server time) when the Shield perk blocks a hit
---------------------------------------------------------------------------
player:GetAttributeChangedSignal("ShieldUntil"):Connect(function()
	local untilT = player:GetAttribute("ShieldUntil") :: number?
	local char = player.Character
	if not untilT or not char then
		return
	end
	local secs = untilT - workspace:GetServerTimeNow()
	if secs <= 0 then
		return
	end
	local h = Instance.new("Highlight")
	h.Name = "PerkShield"
	h.FillColor = Color3.fromRGB(130, 230, 255)
	h.OutlineColor = Color3.fromRGB(220, 250, 255)
	h.FillTransparency = 0.5
	h.Parent = char
	TweenService:Create(h, TweenInfo.new(secs, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { FillTransparency = 1, OutlineTransparency = 1 }):Play()
	task.delay(secs, function()
		h:Destroy()
	end)
end)

return {}
