-- Clam opening animation: shaking clam, fish reveal with rarity + odds, quality reel.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local FishBuilder = require(Shared.FishBuilder)
local ClamBuilder = require(Shared.ClamBuilder)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Effects = require(script.Parent.Effects)

local OVERLAY_COLOR = Color3.fromRGB(5, 15, 35)
local EXPLOSION = "rbxasset://sounds/impact_explosion_03.mp3"
local SPLASH = "rbxasset://sounds/impact_water.mp3"
local stopRays: (() -> ())? = nil
local RARITY_SHOUT = { Epic = "EPIC!", Legendary = "LEGENDARY!", Mythic = "MYTHIC!!", Secret = "SECRET!!!" }

local Roll = {}

local gui = Ui.new("ScreenGui", {
	Name = "Roll",
	ResetOnSpawn = false,
	DisplayOrder = 10,
	Enabled = false,
	IgnoreGuiInset = true,
	Parent = Players.LocalPlayer:WaitForChild("PlayerGui"),
})
local overlay = Ui.new("Frame", { BackgroundColor3 = Color3.fromRGB(5, 15, 35), BackgroundTransparency = 0.25, Size = UDim2.fromScale(1, 1), Parent = gui })

local viewport = Ui.new("ViewportFrame", {
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.52),
	Size = UDim2.fromScale(0.42, 0.6),
	BackgroundTransparency = 1,
	Ambient = Color3.fromRGB(200, 200, 200),
	LightColor = Color3.new(1, 1, 1),
	Parent = overlay,
})
local camera = Ui.new("Camera", { FieldOfView = 40, Parent = viewport })
viewport.CurrentCamera = camera

local rarityLabel = Ui.label({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0.06, 0.34), Size = UDim2.fromScale(0.3, 0.09), Parent = overlay })
local nameLabel = Ui.label({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0.06, 0.44), Size = UDim2.fromScale(0.3, 0.1), Parent = overlay })
local oddsLabel = Ui.label({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0.06, 0.53), Size = UDim2.fromScale(0.3, 0.06), Parent = overlay })
local incomeLabel = Ui.label({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0.06, 0.6), Size = UDim2.fromScale(0.3, 0.05), TextColor3 = Color3.fromRGB(120, 255, 120), Parent = overlay })
local newLabel = Ui.label({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0.06, 0.26), Size = UDim2.fromScale(0.12, 0.06), Text = "NEW!", TextColor3 = Color3.fromRGB(255, 230, 60), Rotation = -8, Parent = overlay })

-- quality reel
local luckLabel = Ui.label({ AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.82, 0.3), Size = UDim2.fromScale(0.16, 0.06), TextColor3 = Color3.fromRGB(255, 230, 60), Parent = overlay })
local reel = Ui.panel({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.82, 0.48), Size = UDim2.fromScale(0.16, 0.32), ClipsDescendants = true, Parent = overlay }, Color3.fromRGB(20, 35, 60))
local strip = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = reel })
local highlight = Ui.new("Frame", {
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.5),
	Size = UDim2.new(1, -8, 0.2, 0),
	BackgroundTransparency = 1,
	ZIndex = 3,
	Parent = reel,
})
Ui.stroke(4, Color3.fromRGB(255, 220, 60)).Parent = highlight
Ui.corner(8).Parent = highlight

local ROW = 0.2 -- each reel row is 20% of the reel height
local REPEATS = 8
local rows: { TextLabel } = {}
for r = 0, REPEATS - 1 do
	for i, m in Config.Mutations do
		local idx = r * #Config.Mutations + (i - 1)
		local l = Ui.label({
			Position = UDim2.fromScale(0.05, idx * ROW),
			Size = UDim2.fromScale(0.9, ROW * 0.85),
			Text = m.name,
			TextColor3 = m.color,
			ZIndex = 2,
			Parent = strip,
		})
		table.insert(rows, l)
	end
end

local skipButton = Ui.button({ AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.5, 0.95), Size = UDim2.fromOffset(160, 50), Text = "SKIP" }, Color3.fromRGB(90, 110, 140))
skipButton.Parent = overlay

local current: Model? = nil
local spinConn: RBXScriptConnection? = nil
local token = 0

local function showModel(model: Model)
	if current then
		current:Destroy()
	end
	current = model
	model:PivotTo(CFrame.new())
	model.Parent = viewport
	local _, size = model:GetBoundingBox()
	local dist = math.max(size.X, size.Y, size.Z) * 1.9 + 2
	camera.CFrame = CFrame.lookAt(Vector3.new(0, size.Y * 0.15, -dist), Vector3.zero)
end

local function close()
	token += 1
	gui.Enabled = false
	if stopRays then
		stopRays()
		stopRays = nil
	end
	if spinConn then
		spinConn:Disconnect()
		spinConn = nil
	end
	if current then
		current:Destroy()
		current = nil
	end
end
skipButton.Activated:Connect(close)

function Roll.play(data)
	token += 1
	local my = token
	gui.Enabled = true
	for _, l in { rarityLabel, nameLabel, oddsLabel, incomeLabel, newLabel, luckLabel } do
		l.Visible = false
	end
	reel.Visible = false
	strip.Position = UDim2.fromScale(0, 0)
	overlay.BackgroundColor3 = OVERLAY_COLOR
	viewport.LightColor = Color3.new(1, 1, 1)
	if stopRays then
		stopRays()
		stopRays = nil
	end
	local rarityTier = Config.rarityTier(data.rarity)
	local mut = Config.mutation(data.mutation)
	local tier = math.max(rarityTier, mut.tier)
	local gradeColor = Config.gradeColor(data.rarity, data.mutation)
	local suspense = 1.1 + tier * 0.6

	-- 1) shaking egg (longer and wilder for special grades)
	local clam = ClamBuilder.build(data.clam, "Normal", 1, false)
	showModel(clam)
	local t0 = os.clock()
	if tier >= 2 then
		rarityLabel.Text = if tier >= 4 then "SOMETHING INSANE IS HATCHING..." elseif tier >= 3 then "SOMETHING RARE IS HATCHING..." else "Ooh, it's glowing..."
		rarityLabel.TextColor3 = gradeColor
		rarityLabel.Visible = true
	end
	if spinConn then
		spinConn:Disconnect()
	end
	spinConn = RunService.RenderStepped:Connect(function()
		if not current then
			return
		end
		local t = os.clock() - t0
		if current == clam then
			local ramp = math.min(t / suspense, 1)
			local shake = ramp * 0.25 * (1 + tier * 0.4)
			if tier >= 2 then
				-- the screen pulses in the grade colour as the egg gets ready to burst
				local pulse = (math.sin(t * (6 + ramp * 14)) + 1) / 2
				overlay.BackgroundColor3 = OVERLAY_COLOR:Lerp(gradeColor, pulse * ramp * 0.35)
				viewport.LightColor = Color3.new(1, 1, 1):Lerp(gradeColor, ramp)
			end
			current:PivotTo(CFrame.Angles(0, math.rad(200), 0) * CFrame.new(math.sin(t * 50) * shake, 0, 0) * CFrame.Angles(0, 0, math.sin(t * 40) * shake))
		elseif current:GetAttribute("TopView") then
			current:PivotTo(CFrame.Angles(math.rad(-65), math.sin(t * 1.2) * 0.5, 0))
		else
			current:PivotTo(CFrame.Angles(0, math.rad(90) + t * 0.8, 0))
		end
	end)
	task.wait(suspense)
	if my ~= token then
		return
	end

	-- 2) fish reveal
	local rarityColor = Config.Rarities[data.rarity].color
	overlay.BackgroundColor3 = OVERLAY_COLOR
	viewport.LightColor = Color3.new(1, 1, 1)
	Effects.sound(SPLASH, 0.6)
	if rarityTier >= 1 then
		Effects.flash(overlay, rarityColor)
		stopRays = Effects.rays(overlay, rarityColor, 8 + rarityTier * 2)
	end
	if rarityTier >= 2 then
		Effects.confetti(overlay, { rarityColor, Color3.new(1, 1, 1), rarityColor:Lerp(Color3.new(1, 1, 1), 0.5) }, 30 * rarityTier)
		Effects.shake(0.8, rarityTier * 0.6)
		if rarityTier >= 3 then
			Effects.sound(EXPLOSION, 0.5)
		end
	end
	showModel(FishBuilder.build(data.fish, data.mutation))
	rarityLabel.Text = RARITY_SHOUT[data.rarity] or string.upper(data.rarity)
	rarityLabel.TextColor3 = rarityColor
	nameLabel.Text = data.fish
	oddsLabel.Text = Format.odds(data.chance)
	oddsLabel.TextColor3 = rarityColor:Lerp(Color3.new(1, 1, 1), 0.4)
	incomeLabel.Text = Format.cash(data.income) .. "/s"
	for _, l in { rarityLabel, nameLabel, oddsLabel } do
		l.Visible = true
		Ui.pop(l)
	end
	newLabel.Visible = data.isNew
	task.wait(0.6)
	if my ~= token then
		return
	end

	-- 3) quality reel
	luckLabel.Text = "ROLL LUCK x" .. Format.short(data.luck)
	luckLabel.Visible = true
	reel.Visible = true
	local targetIndex = 0
	for i, m in Config.Mutations do
		if m.name == data.mutation then
			targetIndex = i - 1
		end
	end
	local landing = (REPEATS - 2) * #Config.Mutations + targetIndex
	local goalY = -(landing * ROW) + 0.5 - ROW * 0.425
	local tween = TweenService:Create(strip, TweenInfo.new(2.4, Enum.EasingStyle.Quint, Enum.EasingDirection.Out), { Position = UDim2.fromScale(0, goalY) })
	tween:Play()
	tween.Completed:Wait()
	if my ~= token then
		return
	end
	local m = Config.mutation(data.mutation)
	if data.mutation ~= "Normal" then
		nameLabel.Text = data.mutation .. " " .. data.fish
		oddsLabel.Text = string.format("%s  -  %s %s", Format.odds(data.chance), data.mutation, Format.odds(1 / math.max(1, data.mutationOdds / data.luck)))
		nameLabel.TextColor3 = m.color
		Ui.pop(nameLabel)
		Hud.notify(string.upper(data.mutation) .. "!", m.color, "big")
		if m.tier >= 2 then
			Effects.flash(overlay, m.color)
			if stopRays then
				stopRays()
			end
			stopRays = Effects.rays(overlay, m.color, 8 + m.tier * 2)
			local colors = if data.mutation == "Rainbow"
				then { Color3.fromRGB(255, 80, 80), Color3.fromRGB(255, 200, 60), Color3.fromRGB(90, 230, 120), Color3.fromRGB(80, 170, 255), Color3.fromRGB(200, 100, 255) }
				else { m.color, Color3.new(1, 1, 1) }
			Effects.confetti(overlay, colors, 25 * m.tier)
			if m.tier >= 3 then
				Effects.shake(0.9, m.tier * 0.6)
				Effects.sound(EXPLOSION, 0.5)
			end
		end
	else
		nameLabel.TextColor3 = Color3.new(1, 1, 1)
	end
	incomeLabel.Visible = true
	Ui.pop(incomeLabel)
	task.wait(2.2 + tier * 0.7)
	if my == token then
		close()
	end
end

Store.Remotes:WaitForChild("Roll").OnClientEvent:Connect(function(data)
	Roll.play(data)
end)

return Roll
