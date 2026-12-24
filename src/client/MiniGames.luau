-- Mini-game client: featured-game invite, queue hint, round panel (timer, goal, leaderboard),
-- countdown, power-up timers, results, the gift chest reveal, jump pads, and the Blender props
-- that ride on server parts tagged "MGFollow" (pickups, coins, the pearl, crab thieves).
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")
local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local ClamBuilder = require(Shared.ClamBuilder)
local Mobs = require(Shared.Mobs)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Effects = require(script.Parent.Effects)
local PropAnim = require(script.Parent.PropAnim)
local CharAnims = require(script.Parent.CharAnims)

local MG = Config.MiniGames
local player = Players.LocalPlayer
local remote = Store.Remotes:WaitForChild("MiniGame") :: RemoteEvent

local SFX = {
	coin = "rbxasset://sounds/electronicpingshort.wav",
	jump = "rbxasset://sounds/action_jump.mp3",
	slam = "rbxasset://sounds/impact_explosion_03.mp3",
	hit = "rbxasset://sounds/ouch.ogg",
	splash = "rbxasset://sounds/impact_water.mp3",
}

local gui = Ui.new("ScreenGui", { Name = "MiniGames", ResetOnSpawn = false, DisplayOrder = 8, IgnoreGuiInset = false, Parent = player:WaitForChild("PlayerGui") })

-- Our own button (works with either HUD layout): bottom-right corner, out of the way. Key G.
-- (its own low ScreenGui so the Shop and other panels draw over it)
local buttonGui = Ui.new("ScreenGui", { Name = "MiniGamesButton", ResetOnSpawn = false, DisplayOrder = 1, IgnoreGuiInset = false, Parent = player:WaitForChild("PlayerGui") })
local gamesHolder = Ui.new("Frame", { Name = "GamesHolder", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -16, 1, -20), Size = UDim2.fromOffset(84, 70), Parent = buttonGui })
local gamesButton = Ui.button({
	Name = "GamesButton",
	Size = UDim2.fromScale(1, 1),
	Text = "",
	Parent = gamesHolder,
}, Color3.fromRGB(255, 90, 140), function()
	Store.request("MiniGames")
end)
Ui.label({ Position = UDim2.new(0, 0, 0, 2), Size = UDim2.new(1, 0, 0, 34), Text = "🎮", Parent = gamesButton })
Ui.label({ Position = UDim2.new(0, 0, 0, 38), Size = UDim2.new(1, 0, 0, 18), Text = "Mini-Games", Parent = gamesButton })
local UserInputService = game:GetService("UserInputService")
UserInputService.InputBegan:Connect(function(input, processed)
	if not processed and input.KeyCode == Enum.KeyCode.G and not player:GetAttribute("InTitle") then
		Ui.pop(gamesButton)
		Store.request("MiniGames")
	end
end)
do
	local function fit()
		local cam = workspace.CurrentCamera
		local s = if cam then math.clamp(cam.ViewportSize.Y / 760, 0.55, 1) else 1
		local sc = gamesHolder:FindFirstChild("Fit") or Ui.new("UIScale", { Name = "Fit", Parent = gamesHolder })
		sc.Scale = s
		-- on a touch screen the jump button lives in this corner: sit to the left of it
		local side = 16 * s
		if cam and UserInputService.PreferredInput == Enum.PreferredInput.Touch and not player:GetAttribute("Boating") then
			side = if math.min(cam.ViewportSize.X, cam.ViewportSize.Y) <= 500 then 108 else 184
		end
		gamesHolder.Position = UDim2.new(1, -math.floor(side), 1, -math.floor(20 * s))
	end
	fit()
	player:GetAttributeChangedSignal("Boating"):Connect(fit)
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(fit)
	workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(fit)
end

---------------------------------------------------------------------------
-- invite (featured game)
---------------------------------------------------------------------------
-- the invite sits in a holder that hides while a menu panel (Shop, Fish...) is open,
-- so it never covers that panel's buttons; the invite's own countdown keeps running
local inviteHolder = Ui.new("Frame", { Name = "InviteHolder", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = gui })
local invite = Ui.panel({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -16, 0.55, 0), Size = UDim2.fromOffset(310, 160), Visible = false, Parent = inviteHolder }, Color3.fromRGB(40, 30, 90))
-- small on small screens, and up above the boat's GRAB button while you sail
do
	local scale = Ui.new("UIScale", { Name = "Fit", Parent = invite })
	local function place()
		local cam = workspace.CurrentCamera
		local h = if cam then cam.ViewportSize.Y else 760
		scale.Scale = math.clamp(h / 760, 0.58, 1)
		invite.Position = UDim2.new(1, -16, if player:GetAttribute("Boating") then 0.36 else 0.55, 0)
	end
	place()
	player:GetAttributeChangedSignal("Boating"):Connect(place)
	workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(place)
end
task.spawn(function()
	local panels = player:WaitForChild("PlayerGui"):WaitForChild("Panels", 30)
	if not panels then
		return
	end
	local decorating: GuiObject? = nil
	local function update()
		local wheel = player.PlayerGui:FindFirstChild("SpinWheel")
		local open = (wheel ~= nil and wheel:IsA("ScreenGui") and wheel.Enabled) or (decorating ~= nil and decorating.Visible)
		for _, p in panels:GetChildren() do
			if p:IsA("GuiObject") and p.Visible then
				open = true
				break
			end
		end
		inviteHolder.Visible = not open
	end
	local function watch(p: Instance)
		if p:IsA("GuiObject") then
			p:GetPropertyChangedSignal("Visible"):Connect(update)
		end
		update()
	end
	panels.ChildAdded:Connect(watch)
	for _, p in panels:GetChildren() do
		watch(p)
	end
	local decorate = player.PlayerGui:WaitForChild("Decorate", 60) -- and so does Decorate mode
	local list = decorate and decorate:FindFirstChildWhichIsA("Frame")
	if list then
		decorating = list
		watch(list)
	end
	local wheel = player.PlayerGui:WaitForChild("SpinWheel", 60) -- the Daily Spin window has its own gui
	if wheel then
		wheel:GetPropertyChangedSignal("Enabled"):Connect(update)
		update()
	end
end)
local inviteTitle = Ui.label({ Position = UDim2.new(0, 12, 0, 8), Size = UDim2.new(1, -24, 0, 30), TextColor3 = Color3.fromRGB(255, 220, 90), Parent = invite })
local inviteSub = Ui.label({ Position = UDim2.new(0, 12, 0, 40), Size = UDim2.new(1, -24, 0, 50), Parent = invite })
local inviteZone: string? = nil
local yes = Ui.button({ Position = UDim2.new(0, 12, 1, -58), Size = UDim2.new(0.5, -18, 0, 46), Text = "JOIN" }, Color3.fromRGB(80, 200, 90), function()
	if inviteZone then
		remote:FireServer("join", inviteZone)
		invite.Visible = false
	end
end)
yes.Parent = invite
Ui.button({ Position = UDim2.new(0.5, 6, 1, -58), Size = UDim2.new(0.5, -18, 0, 46), Text = "NO" }, Color3.fromRGB(220, 80, 70), function()
	invite.Visible = false
end).Parent = invite
local inviteToken = 0
local frenzyShown = false -- Shark Dodge frenzy banner shown this round

---------------------------------------------------------------------------
-- queue hint, round panel, countdown
---------------------------------------------------------------------------
local queueLabel = Ui.label({ AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -90), Size = UDim2.fromOffset(560, 40), TextColor3 = Color3.fromRGB(255, 240, 160), Visible = false, Parent = gui })
local queueToken = 0

local panel = Ui.panel({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 16, 0.62, 0), Size = UDim2.fromOffset(250, 290), Visible = false, Parent = gui }, Color3.fromRGB(25, 35, 70))
local gameTitle = Ui.label({ Position = UDim2.new(0, 10, 0, 6), Size = UDim2.new(1, -20, 0, 28), TextColor3 = Color3.fromRGB(255, 220, 90), Parent = panel })
local timer = Ui.label({ Position = UDim2.new(0, 10, 0, 34), Size = UDim2.new(1, -20, 0, 24), Parent = panel })
local statLabel = Ui.label({ Position = UDim2.new(0, 10, 0, 58), Size = UDim2.new(1, -20, 0, 24), TextColor3 = Color3.fromRGB(255, 120, 140), Parent = panel })
local mineLabel = Ui.label({ Position = UDim2.new(0, 10, 0, 82), Size = UDim2.new(1, -20, 0, 20), TextColor3 = Color3.fromRGB(170, 230, 255), Parent = panel })
local board = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.new(0, 10, 0, 108), Size = UDim2.new(1, -20, 1, -116), Parent = panel })
Ui.new("UIListLayout", { Padding = UDim.new(0, 2), Parent = board })

local goalLabel = Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 150), Size = UDim2.fromOffset(640, 34), TextColor3 = Color3.fromRGB(255, 255, 255), Visible = false, Parent = gui })
local big = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.4), Size = UDim2.fromOffset(420, 130), TextColor3 = Color3.fromRGB(255, 230, 90), StrokeThickness = 4, Visible = false, Parent = gui })

-- boss progress bar (Boss Lagoon): pinned to the top of the screen, fills left to right as the
-- team lands hits (a loading bar toward beating the boss), with a marker where phase 2 starts
local bossBar =Ui.panel({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 6), Size = UDim2.new(0.6, 0, 0, 58), Visible = false, ZIndex = 5, Parent = gui }, Color3.fromRGB(30, 18, 28))
Ui.new("UISizeConstraint", { MinSize = Vector2.new(320, 58), MaxSize = Vector2.new(760, 58), Parent = bossBar })
local bossLabel = Ui.label({ Position = UDim2.fromOffset(12, 2), Size = UDim2.new(1, -24, 0, 22), TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(255, 220, 90), ZIndex = 6, Parent = bossBar })
local bossPct = Ui.label({ Position = UDim2.fromOffset(12, 2), Size = UDim2.new(1, -24, 0, 22), TextXAlignment = Enum.TextXAlignment.Right, ZIndex = 6, Parent = bossBar })
local bossTrack = Ui.new("Frame", { BackgroundColor3 = Color3.fromRGB(60, 40, 55), BorderSizePixel = 0, Position = UDim2.new(0, 10, 0, 27), Size = UDim2.new(1, -20, 0, 22), ZIndex = 6, Parent = bossBar })
Ui.corner(11).Parent = bossTrack
local bossFill = Ui.new("Frame", { BackgroundColor3 = Color3.fromRGB(255, 255, 255), BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), ZIndex = 7, Parent = bossTrack })
Ui.corner(11).Parent = bossFill
Ui.new("UIGradient", { Color = ColorSequence.new(Color3.fromRGB(80, 220, 120), Color3.fromRGB(255, 215, 70)), Parent = bossFill })
Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0), BackgroundColor3 = Color3.fromRGB(255, 120, 60), BorderSizePixel = 0, Position = UDim2.new(0.5, 0, 0, -3), Size = UDim2.new(0, 3, 1, 6), ZIndex = 8, Parent = bossTrack }) -- phase 2
local bossText = Ui.label({ Size = UDim2.fromScale(1, 1), TextSize = 16, TextScaled = false, ZIndex = 9, Parent = bossTrack })
local bossDone = -1

---------------------------------------------------------------------------
-- hearts (Shark Dodge): pixel hearts above the round panel; a lost heart shakes, cracks,
-- splits in two and falls apart in pixel shards; the last one left beats red
---------------------------------------------------------------------------
local HEART = { ".XX..XX.", "XXXXXXXX", "XXXXXXXX", ".XXXXXX.", "..XXXX..", "...XX..." }
local PX = 6 -- pixel size
local RED, RED_D, SHINE = Color3.fromRGB(255, 60, 80), Color3.fromRGB(190, 25, 50), Color3.fromRGB(255, 200, 210)
local heartBar = Ui.new("Frame", { Name = "Hearts", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 0, -8), Size = UDim2.fromOffset(250, 6 * PX), Visible = false, Parent = panel })
type HeartSlot = { holder: Frame, halves: { Frame }, empty: Frame, scale: UIScale, alive: boolean }
local hearts: { HeartSlot } = {}

local function heartPixels(parent: Instance, c0: number, c1: number, color: Color3?, offsetCol: number)
	for row, line in HEART do
		for col = c0, c1 do
			if line:sub(col, col) == "X" then
				local c = color or (if row == 2 and col == 2 then SHINE elseif row >= 4 then RED_D else RED)
				Ui.new("Frame", {
					Position = UDim2.fromOffset((col - 1 - offsetCol) * PX, (row - 1) * PX),
					Size = UDim2.fromOffset(PX, PX),
					BackgroundColor3 = c,
					BorderSizePixel = 0,
					Parent = parent,
				})
			end
		end
	end
end

for i = 1, 3 do
	local holder = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(4 + (i - 1) * (8 * PX + 10), 0), Size = UDim2.fromOffset(8 * PX, 6 * PX), Parent = heartBar })
	local scale = Ui.new("UIScale", { Parent = holder })
	local empty = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Visible = false, Parent = holder })
	heartPixels(empty, 1, 8, Color3.fromRGB(70, 75, 95), 0)
	local left = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(4 * PX, 6 * PX), Parent = holder })
	local right = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(4 * PX, 0), Size = UDim2.fromOffset(4 * PX, 6 * PX), Parent = holder })
	heartPixels(left, 1, 4, nil, 0)
	heartPixels(right, 5, 8, nil, 4)
	hearts[i] = { holder = holder, halves = { left, right }, empty = empty, scale = scale, alive = true }
end

local function resetHeart(h: HeartSlot, alive: boolean)
	h.alive = alive
	h.empty.Visible = not alive
	h.holder.Rotation = 0
	h.scale.Scale = 1
	for k, half in h.halves do
		half.Visible = alive
		half.Rotation = 0
		half.Position = UDim2.fromOffset((k - 1) * 4 * PX, 0)
		for _, px in half:GetChildren() do
			if px:IsA("Frame") then
				px.BackgroundTransparency = 0
			end
		end
	end
end

local function breakHeart(h: HeartSlot)
	if not h.alive then
		return
	end
	h.alive = false
	task.spawn(function()
		-- shake
		for _, r in { -16, 14, -10, 8, 0 } do
			h.holder.Rotation = r
			task.wait(0.04)
		end
		-- crack: flash white for a moment
		for _, half in h.halves do
			for _, px in half:GetChildren() do
				if px:IsA("Frame") then
					px.BackgroundColor3 = Color3.new(1, 1, 1)
				end
			end
		end
		task.wait(0.06)
		for _, half in h.halves do
			for _, px in half:GetChildren() do
				if px:IsA("Frame") then
					px.BackgroundColor3 = RED
				end
			end
		end
		-- split: the halves tip apart and fall, fading out
		h.empty.Visible = true
		for k, half in h.halves do
			local dir = if k == 1 then -1 else 1
			TweenService:Create(half, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.In), {
				Rotation = dir * 35,
				Position = UDim2.fromOffset((k - 1) * 4 * PX + dir * 18, 70),
			}):Play()
			for _, px in half:GetChildren() do
				if px:IsA("Frame") then
					TweenService:Create(px, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { BackgroundTransparency = 1 }):Play()
				end
			end
		end
		-- pixel shards
		for _ = 1, 8 do
			local shard = Ui.new("Frame", {
				Position = UDim2.fromOffset(4 * PX - 3, 2 * PX),
				Size = UDim2.fromOffset(5, 5),
				BackgroundColor3 = if math.random() < 0.5 then RED else SHINE,
				BorderSizePixel = 0,
				Parent = h.holder,
			})
			TweenService:Create(shard, TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
				Position = UDim2.fromOffset(4 * PX + math.random(-40, 40), 2 * PX + math.random(-30, 40)),
				Rotation = math.random(-180, 180),
				BackgroundTransparency = 1,
			}):Play()
			Debris:AddItem(shard, 0.55)
		end
		task.wait(0.75)
		for _, half in h.halves do
			half.Visible = false
		end
	end)
end

local heartCount = 3
local function setHearts(n: number, animate: boolean)
	for i, h in hearts do
		if i <= n then
			if not h.alive then
				resetHeart(h, true)
			end
		elseif h.alive then
			if animate then
				breakHeart(h)
			else
				resetHeart(h, false)
			end
		end
	end
	heartCount = n
end

-- the last heart beats
task.spawn(function()
	while true do
		task.wait(0.05)
		local beat = heartBar.Visible and heartCount == 1
		for i, h in hearts do
			if beat and i == 1 and h.alive then
				local t = os.clock() % 0.8
				h.scale.Scale = if t < 0.12 then 1.25 elseif t < 0.24 then 1.05 elseif t < 0.36 then 1.18 else 1
			elseif h.alive then
				h.scale.Scale = 1
			end
		end
	end
end)

local function setBoard(rows)
	for _, c in board:GetChildren() do
		if c:IsA("TextLabel") then
			c:Destroy()
		end
	end
	for i, r in rows do
		if i > 7 then
			break
		end
		Ui.label({ Size = UDim2.new(1, 0, 0, 22), TextXAlignment = Enum.TextXAlignment.Left, Text = string.format("%d. %s  %s", i, r.name, tostring(r.value)), TextColor3 = if r.name == player.DisplayName then Color3.fromRGB(255, 240, 140) else Color3.new(1, 1, 1), Parent = board })
	end
end

---------------------------------------------------------------------------
-- power-up timers (player attributes PU_<Kind> = server time it ends)
---------------------------------------------------------------------------
local chips = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -140), Size = UDim2.fromOffset(520, 40), BackgroundTransparency = 1, Parent = gui })
Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Center, Padding = UDim.new(0, 8), Parent = chips })
local chipLabels: { [string]: TextLabel } = {}
for kind, def in MG.powerups do
	if def.duration > 0 then
		local chip = Ui.panel({ Size = UDim2.fromOffset(150, 36), Visible = false, Parent = chips }, def.color:Lerp(Color3.new(0, 0, 0), 0.35))
		chipLabels[kind] = Ui.label({ Size = UDim2.new(1, -12, 1, -6), Position = UDim2.fromOffset(6, 3), Parent = chip })
	end
end

local giftEggLabel = Ui.label({ AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 16, 1, -16), Size = UDim2.fromOffset(420, 26), TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(255, 220, 90), Visible = false, Parent = gui })
local function updateGiftEggs()
	local n = player:GetAttribute("GiftEggs") or 0
	giftEggLabel.Visible = n > 0
	giftEggLabel.Text = Ui.keyText(string.format("%d gift egg%s waiting: press E on an empty hatchery", n, if n == 1 then "" else "s"))
end
player:GetAttributeChangedSignal("GiftEggs"):Connect(updateGiftEggs)
updateGiftEggs()

task.spawn(function()
	while true do
		local now = workspace:GetServerTimeNow()
		for kind, label in chipLabels do
			local left = (player:GetAttribute("PU_" .. kind) or 0) - now
			local chip = label.Parent :: Frame
			chip.Visible = left > 0
			if left > 0 then
				label.Text = string.format("%s  %ds", MG.powerups[kind].name, math.ceil(left))
			end
		end
		task.wait(0.2)
	end
end)

---------------------------------------------------------------------------
-- props riding on server parts
---------------------------------------------------------------------------
local followers: { [BasePart]: { model: Model, ring: BasePart? } } = {}

local function attach(host: Instance)
	if not host:IsA("BasePart") or followers[host] then
		return
	end
	local name = host:GetAttribute("FollowProp")
	if not name then
		return
	end
	local ok, model = pcall(PropAnim.spawn, name, host.CFrame, { scale = host:GetAttribute("FollowScale") or 1, clip = host:GetAttribute("FollowClip"), shadow = false, parent = PropAnim.localFolder() })
	if not ok then
		warn("[MiniGames] prop", name, model)
		return
	end
	PropAnim.follow(model, host, nil, host:GetAttribute("FollowSmooth") or 0)
	local clip = host:GetAttribute("FollowClip")
	if clip then
		PropAnim.play(model, clip)
	end
	local ring
	if host:GetAttribute("FollowRing") then
		local kind = host:GetAttribute("Powerup")
		local def = kind and MG.powerups[kind]
		ring = Instance.new("Part")
		ring.Name = "PickupRing"
		ring.Shape = Enum.PartType.Cylinder
		ring.Size = Vector3.new(0.2, 4.6, 4.6)
		ring.Material = Enum.Material.Neon
		ring.Color = if def then def.color else Color3.new(1, 1, 1)
		ring.Transparency = 0.35
		ring.Anchored = true
		ring.CanCollide = false
		ring.CanQuery = false
		ring.CanTouch = false
		ring.CastShadow = false
		ring.Parent = model
	end
	followers[host] = { model = model, ring = ring }
	host:GetAttributeChangedSignal("FollowClip"):Connect(function()
		local c = host:GetAttribute("FollowClip")
		if c and model.Parent then
			PropAnim.play(model, c)
		end
	end)
	host.AncestryChanged:Connect(function(_, parent)
		if parent == nil then
			local f = followers[host]
			followers[host] = nil
			if f and f.model.Parent then
				local pos = f.model:GetPivot().Position
				f.model:Destroy()
				if host:GetAttribute("Powerup") or host.Name == "Treasure" then
					local c = if f.ring then f.ring.Color else Color3.fromRGB(255, 220, 90)
					for _ = 1, 6 do
						local bit = Instance.new("Part")
						bit.Size = Vector3.new(0.5, 0.5, 0.5)
						bit.Color = c
						bit.Material = Enum.Material.Neon
						bit.Anchored = true
						bit.CanCollide = false
						bit.CanQuery = false
						bit.CanTouch = false
						bit.CFrame = CFrame.new(pos)
						bit.Parent = PropAnim.localFolder()
						local dir = Vector3.new(math.random() - 0.5, math.random(), math.random() - 0.5).Unit
						TweenService:Create(bit, TweenInfo.new(0.5), { CFrame = CFrame.new(pos + dir * 4), Transparency = 1 }):Play()
						Debris:AddItem(bit, 0.6)
					end
				end
			end
		end
	end)
end
CollectionService:GetInstanceAddedSignal("MGFollow"):Connect(function(h)
	task.defer(attach, h)
end)
for _, h in CollectionService:GetTagged("MGFollow") do
	task.defer(attach, h)
end

RunService.RenderStepped:Connect(function()
	local t = os.clock()
	for host, f in followers do
		if f.ring and host.Parent then
			f.ring.CFrame = CFrame.new(host.Position - Vector3.new(0, 2.4, 0)) * CFrame.Angles(0, t * 2, math.rad(90))
		end
	end
end)

---------------------------------------------------------------------------
-- jump pads (detected here so the launch feels instant)
---------------------------------------------------------------------------
local padParams = RaycastParams.new()
padParams.FilterType = Enum.RaycastFilterType.Include
local function refreshPads()
	padParams.FilterDescendantsInstances = CollectionService:GetTagged("JumpPad")
end
CollectionService:GetInstanceAddedSignal("JumpPad"):Connect(refreshPads)
CollectionService:GetInstanceRemovedSignal("JumpPad"):Connect(refreshPads)
refreshPads()
local lastLaunch = 0
-- The Humanoid brakes sideways speed in the air when no key is held, so a launch keeps its
-- sideways speed until you land; your keys still steer a little.
local flight: { vel: Vector3, started: number }? = nil

RunService.Heartbeat:Connect(function()
	local c = player.Character
	local root = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
	local h = c and c:FindFirstChildOfClass("Humanoid")
	if flight and root and h then
		local air = os.clock() - flight.started
		if air > 3 or (air > 0.25 and h.FloorMaterial ~= Enum.Material.Air) then
			flight = nil
		else
			local v = root.AssemblyLinearVelocity
			local steer = h.MoveDirection * 10
			root.AssemblyLinearVelocity = Vector3.new(flight.vel.X + steer.X, v.Y, flight.vel.Z + steer.Z)
		end
	end
	if not root or not h or os.clock() - lastLaunch < 0.7 then
		return
	end
	local hit = workspace:Raycast(root.Position, Vector3.new(0, -4.2, 0), padParams)
	if not hit then
		return
	end
	local pad = hit.Instance
	lastLaunch = os.clock()
	local power = pad:GetAttribute("Power") or 80
	local forward = pad:GetAttribute("Forward") or 20
	h:ChangeState(Enum.HumanoidStateType.Jumping)
	task.defer(function()
		root.AssemblyLinearVelocity = pad.CFrame.LookVector * forward + Vector3.new(0, power, 0)
		local look = pad.CFrame.LookVector
		flight = { vel = Vector3.new(look.X, 0, look.Z).Unit * forward, started = os.clock() }
	end)
	local model = pad.Parent
	if model and model:IsA("Model") then
		PropAnim.play(model, "Boing", nil, "Idle")
	end
	CharAnims.playLocal(c :: Model, "Flip")
	remote:FireServer("emote", "Flip")
	Effects.sound(SFX.jump, 0.6)
end)

-- bubble elevators: rising columns (tag "BubbleLift") carry you up, then nudge you off the top
local lifts: { BasePart } = {}
local function refreshLifts()
	lifts = CollectionService:GetTagged("BubbleLift")
end
CollectionService:GetInstanceAddedSignal("BubbleLift"):Connect(refreshLifts)
CollectionService:GetInstanceRemovedSignal("BubbleLift"):Connect(refreshLifts)
refreshLifts()
RunService.Heartbeat:Connect(function()
	local c = player.Character
	local root = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		return
	end
	for _, lift in lifts do
		local height = lift:GetAttribute("Height") or lift.Size.X
		local radius = lift:GetAttribute("Radius") or lift.Size.Y / 2
		local base = lift.Position - Vector3.new(0, height / 2, 0)
		local rel = root.Position - base
		if rel.Y > -1 and rel.Y < height and Vector2.new(rel.X, rel.Z).Magnitude < radius then
			local v = root.AssemblyLinearVelocity
			local up = lift:GetAttribute("Lift") or 40
			if rel.Y > height - 5 then
				-- near the top: drift out of the column toward the ledge and keep going till you land
				local dir = lift:GetAttribute("PushDir") or Vector3.zero
				local push = Vector3.new(dir.X, 0, dir.Z) * (lift:GetAttribute("Push") or 14)
				root.AssemblyLinearVelocity = Vector3.new(push.X, math.max(v.Y, up * 0.4), push.Z)
				flight = { vel = push, started = os.clock() }
			else
				root.AssemblyLinearVelocity = Vector3.new(v.X, math.max(v.Y, up), v.Z)
			end
		end
	end
end)

---------------------------------------------------------------------------
-- world effects
---------------------------------------------------------------------------
local function fallingShark(target: Vector3)
	local ok, m = pcall(FishBuilder.buildSpec, Mobs.spec("Great White Shark"), "Normal", 1.4)
	if not ok or not m then
		return
	end
	local root = m.PrimaryPart :: BasePart
	local start = CFrame.new(target + Vector3.new(0, 45, 0)) * CFrame.Angles(math.rad(-80), math.random() * 6, 0)
	m:PivotTo(start)
	root.Anchored = true
	m.Parent = PropAnim.localFolder()
	local cfv = Instance.new("CFrameValue")
	cfv.Value = start
	cfv.Changed:Connect(function(cf)
		m:PivotTo(cf)
	end)
	local tween = TweenService:Create(cfv, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Value = CFrame.new(target + Vector3.new(0, 3, 0)) * start.Rotation })
	tween:Play()
	tween.Completed:Connect(function()
		local ring = Instance.new("Part")
		ring.Anchored = true
		ring.CanCollide = false
		ring.CanQuery = false
		ring.Material = Enum.Material.Neon
		ring.Color = Color3.fromRGB(200, 240, 255)
		ring.Size = Vector3.new(2, 0.3, 2)
		ring.CFrame = CFrame.new(target + Vector3.new(0, 0.5, 0))
		ring.Parent = PropAnim.localFolder()
		TweenService:Create(ring, TweenInfo.new(0.5), { Size = Vector3.new(18, 0.3, 18), Transparency = 1 }):Play()
		Debris:AddItem(ring, 0.6)
		task.delay(0.4, function()
			cfv:Destroy()
			m:Destroy()
		end)
	end)
end

local function floatText(pos: Vector3, text: string, color: Color3)
	local a = Instance.new("Part")
	a.Anchored = true
	a.CanCollide = false
	a.CanQuery = false
	a.Transparency = 1
	a.Size = Vector3.new(0.2, 0.2, 0.2)
	a.CFrame = CFrame.new(pos + Vector3.new(0, 2, 0))
	a.Parent = PropAnim.localFolder()
	local bb = Instance.new("BillboardGui")
	bb.Size = UDim2.fromOffset(160, 50)
	bb.AlwaysOnTop = false
	bb.LightInfluence = 0
	bb.Parent = a
	local l = Ui.label({ Size = UDim2.fromScale(1, 1), Text = text, TextColor3 = color, Parent = bb })
	TweenService:Create(a, TweenInfo.new(0.9), { CFrame = a.CFrame + Vector3.new(0, 5, 0) }):Play()
	TweenService:Create(l, TweenInfo.new(0.9), { TextTransparency = 1 }):Play()
	Debris:AddItem(a, 1)
end

local inkFrame = Ui.new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 30, Parent = gui })
local function inkSplat(seconds: number)
	for _ = 1, 9 do
		local s = math.random(120, 300)
		local blob = Ui.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(math.random(), math.random()),
			Size = UDim2.fromOffset(s, s),
			BackgroundColor3 = Color3.fromRGB(35, 15, 55),
			BackgroundTransparency = 0.05,
			ZIndex = 30,
			Parent = inkFrame,
		})
		Ui.corner(s // 2).Parent = blob
		task.delay(seconds * 0.6, function()
			TweenService:Create(blob, TweenInfo.new(seconds * 0.4), { BackgroundTransparency = 1 }):Play()
		end)
		Debris:AddItem(blob, seconds + 0.1)
	end
end

---------------------------------------------------------------------------
-- results + gift chest
---------------------------------------------------------------------------
local resultsPanel = Ui.panel({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.45), Size = UDim2.fromOffset(420, 330), Visible = false, Parent = gui }, Color3.fromRGB(30, 40, 85))
local resultsTitle = Ui.label({ Position = UDim2.new(0, 12, 0, 8), Size = UDim2.new(1, -24, 0, 34), TextColor3 = Color3.fromRGB(255, 220, 90), Parent = resultsPanel })
local resultsList = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.new(0, 16, 0, 50), Size = UDim2.new(1, -32, 1, -60), Parent = resultsPanel })
Ui.new("UIListLayout", { Padding = UDim.new(0, 3), Parent = resultsList })

local function showResults(info)
	resultsTitle.Text = string.upper(info.name) .. " RESULTS"
	for _, c in resultsList:GetChildren() do
		if c:IsA("TextLabel") then
			c:Destroy()
		end
	end
	for i, r in info.rows do
		if i > 9 then
			break
		end
		local tier = MG.gifts[r.tier]
		Ui.label({ Size = UDim2.new(1, 0, 0, 26), TextXAlignment = Enum.TextXAlignment.Left, Text = string.format("%d. %s - %s   [%s gift]", r.rank, r.name, r.value, string.upper(r.tier)), TextColor3 = if tier then tier.color else Color3.new(1, 1, 1), Parent = resultsList })
	end
	resultsPanel.Visible = true
	Ui.pop(resultsPanel)
	task.delay(5, function()
		resultsPanel.Visible = false
	end)
end

-- Gift chest reveal: an on-screen overlay (the character is never moved or frozen). A voxel chest
-- styled by tier shakes, pops its lid and shows the prize. Several gifts play one after another.
local CHEST_STYLE = {
	Bronze = { body = Color3.fromRGB(140, 85, 45), trim = Color3.fromRGB(205, 125, 70), gem = nil, shakes = 1, rays = 8, confetti = 25, label = "BRONZE CHEST" },
	Silver = { body = Color3.fromRGB(70, 90, 125), trim = Color3.fromRGB(215, 225, 240), gem = Color3.fromRGB(110, 200, 255), shakes = 2, rays = 12, confetti = 40, label = "SILVER CHEST" },
	Gold = { body = Color3.fromRGB(235, 175, 40), trim = Color3.fromRGB(255, 245, 200), gem = Color3.fromRGB(255, 70, 120), shakes = 3, rays = 16, confetti = 70, label = "GOLD CHEST" },
}

local function chestPart(parent: Instance, size: Vector3, cf: CFrame, color: Color3, material: Enum.Material?): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = material or Enum.Material.SmoothPlastic
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = parent
	return p
end

-- Builds the chest at the origin (front faces -Z). Returns the model and the lid parts with
-- their offsets from the hinge (back top edge), so the lid can swing open.
local function buildChest(style): (Model, { { part: BasePart, rel: CFrame } }, CFrame)
	local m = Instance.new("Model")
	local W, H, D, LH = 4, 2.2, 2.6, 1.1
	chestPart(m, Vector3.new(W, H, D), CFrame.new(0, H / 2, 0), style.body, Enum.Material.WoodPlanks)
	for _, x in { -W / 2 + 0.25, W / 2 - 0.25 } do
		chestPart(m, Vector3.new(0.35, H + 0.04, D + 0.08), CFrame.new(x, H / 2, 0), style.trim, Enum.Material.Metal)
	end
	chestPart(m, Vector3.new(W + 0.06, 0.3, D + 0.06), CFrame.new(0, 0.15, 0), style.trim, Enum.Material.Metal)
	local hinge = CFrame.new(0, H, D / 2)
	local lid = {}
	local function lidPart(size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material?)
		local p = chestPart(m, size, cf, color, mat)
		table.insert(lid, { part = p, rel = hinge:Inverse() * cf })
	end
	lidPart(Vector3.new(W, LH, D), CFrame.new(0, H + LH / 2, 0), style.body, Enum.Material.WoodPlanks)
	lidPart(Vector3.new(W - 0.4, 0.35, D - 0.4), CFrame.new(0, H + LH + 0.17, 0), style.body:Lerp(Color3.new(1, 1, 1), 0.1), Enum.Material.WoodPlanks)
	for _, x in { -W / 2 + 0.25, W / 2 - 0.25 } do
		lidPart(Vector3.new(0.35, LH + 0.04, D + 0.08), CFrame.new(x, H + LH / 2, 0), style.trim, Enum.Material.Metal)
	end
	-- lock plate on the front, half on the lid
	lidPart(Vector3.new(0.8, 0.6, 0.15), CFrame.new(0, H + 0.1, -D / 2 - 0.08), style.trim, Enum.Material.Metal)
	chestPart(m, Vector3.new(0.8, 0.7, 0.15), CFrame.new(0, H - 0.4, -D / 2 - 0.08), style.trim, Enum.Material.Metal)
	if style.gem then
		lidPart(Vector3.new(0.4, 0.4, 0.15), CFrame.new(0, H + 0.1, -D / 2 - 0.18), style.gem, Enum.Material.Neon)
		for _, x in { -1.1, 1.1 } do
			chestPart(m, Vector3.new(0.35, 0.35, 0.1), CFrame.new(x, H / 2, -D / 2 - 0.06), style.gem, Enum.Material.Neon)
		end
	end
	-- glow inside, seen when the lid opens
	chestPart(m, Vector3.new(W - 0.5, 0.1, D - 0.5), CFrame.new(0, H - 0.02, 0), style.trim:Lerp(Color3.new(1, 1, 0.8), 0.5), Enum.Material.Neon)
	return m, lid, hinge
end

local revealQueue = {}
local revealing = false

local function playReveal(gift)
	local tier = if CHEST_STYLE[gift.tier] then gift.tier else "Bronze"
	local style = CHEST_STYLE[tier]
	local tierColor = (MG.gifts[tier] or MG.gifts.Bronze).color

	local overlay = Ui.new("TextButton", { Name = "ChestReveal", Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromRGB(8, 18, 40), BackgroundTransparency = 1, ZIndex = 40, Parent = gui })
	TweenService:Create(overlay, TweenInfo.new(0.25), { BackgroundTransparency = 0.35 }):Play()
	local stage = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.47), Size = UDim2.fromScale(0.6, 0.6), SizeConstraint = Enum.SizeConstraint.RelativeYY, BackgroundTransparency = 1, ZIndex = 41, Parent = overlay })
	local title = Ui.label({ AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -6), Size = UDim2.new(1.4, 0, 0, 44), Text = style.label, TextColor3 = tierColor, ZIndex = 45, Parent = stage })
	Ui.pop(title)

	local model, lid, hinge = buildChest(style)
	local vp = Ui.viewport({ Size = UDim2.fromScale(1, 1), ZIndex = 43, Parent = stage }, model, { yaw = 0, zoom = 2.3, lift = 0.45 })
	vp.Ambient = Color3.fromRGB(200, 200, 210)
	local cam = vp.CurrentCamera :: Camera
	cam.CFrame = CFrame.lookAt(Vector3.new(0, 4.6, -12), Vector3.new(0, 2.6, 0))
	-- re-anchor the lid around the hinge (Ui.viewport pivoted the model at the origin, no change)
	local base = model:GetPivot()
	local pieces = {}
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") then
			pieces[p] = base:Inverse() * p.CFrame
		end
	end

	local open = 0 -- lid angle 0..1
	local shake = 0
	local bob = 0
	local conn = RunService.RenderStepped:Connect(function(dt)
		bob += dt
		local wob = CFrame.Angles(0, math.sin(bob * 0.8) * 0.15, shake * math.sin(bob * 60) * 0.08)
		for p, rel in pieces do
			p.CFrame = wob * rel
		end
		local hingeNow = wob * hinge * CFrame.Angles(-open * math.rad(110), 0, 0)
		for _, l in lid do
			l.part.CFrame = hingeNow * l.rel
		end
	end)

	-- build-up: hop in, then shake (more shakes for better chests)
	local scaleObj = Ui.new("UIScale", { Scale = 0.3, Parent = stage })
	TweenService:Create(scaleObj, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	task.wait(0.45)
	for i = 1, style.shakes do
		shake = 0.6 + i * 0.25
		Effects.sound(SFX.jump, 0.35)
		TweenService:Create(scaleObj, TweenInfo.new(0.12), { Scale = 1.06 + i * 0.03 }):Play()
		task.wait(0.32)
		shake = 0
		TweenService:Create(scaleObj, TweenInfo.new(0.12), { Scale = 1 }):Play()
		task.wait(0.18)
	end

	-- open!
	local stopRays = Effects.rays(stage, tierColor, style.rays)
	Ui.glow(stage, tierColor, 42)
	Effects.flash(overlay, tierColor)
	Effects.sound(SFX.coin, 0.5)
	Effects.sound(SFX.splash, 0.4)
	Effects.confetti(overlay, { tierColor, Color3.fromRGB(255, 255, 255), Color3.fromRGB(120, 230, 255) }, style.confetti)
	local lidOpen = Instance.new("NumberValue")
	lidOpen.Changed:Connect(function(v)
		open = v
	end)
	TweenService:Create(lidOpen, TweenInfo.new(0.45, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Value = 1 }):Play()

	-- the prize: an egg rises out of the chest, or a big label for cash / seashells
	if gift.kind == "egg" then
		local okE, egg = pcall(ClamBuilder.build, gift.rarity, gift.variant, 0.8)
		if okE and egg then
			for _, d in egg:GetDescendants() do
				if d:IsA("BasePart") then
					d.Anchored = true
				end
			end
			egg:PivotTo(CFrame.new(0, 1.6, -0.8))
			egg.Parent = vp
			local rise = Instance.new("NumberValue")
			rise.Changed:Connect(function(v)
				if egg.Parent then
					egg:PivotTo(CFrame.new(0, 1.6 + v * 1.5, -0.8) * CFrame.Angles(0, math.pi + bob * 1.5, 0))
				end
			end)
			TweenService:Create(rise, TweenInfo.new(0.8, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Value = 1 }):Play()
		end
	end
	if gift.kind ~= "egg" then
		-- reward sprite (cash or Seashells) rises out of the open chest, grows and glows
		local sprite = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.6), Size = UDim2.fromScale(0.12, 0.12), BackgroundTransparency = 1, ZIndex = 44, Parent = stage })
		Ui.new("UIAspectRatioConstraint", { AspectRatio = 1, Parent = sprite })
		local halo = Ui.glow(sprite, tierColor, 44)
		halo.Size = UDim2.fromScale(1.8, 1.8)
		halo.AnchorPoint = Vector2.new(0.5, 0.5)
		halo.Position = UDim2.fromScale(0.5, 0.5)
		Ui.icon({ Size = UDim2.fromScale(1, 1), ZIndex = 45, Parent = sprite }, if gift.kind == "cash" then "💵" else "🐚")
		TweenService:Create(sprite, TweenInfo.new(0.8, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = UDim2.fromScale(0.5, 0.2), Size = UDim2.fromScale(0.34, 0.34) }):Play()
		task.delay(0.8, function()
			if sprite.Parent then
				TweenService:Create(sprite, TweenInfo.new(0.9, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Position = UDim2.fromScale(0.5, 0.16), Rotation = 6 }):Play()
			end
		end)
	end
	local prize = Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 4), Size = UDim2.new(1.6, 0, 0, 52), Text = gift.text, TextColor3 = tierColor, ZIndex = 45, Parent = stage })
	Ui.pop(prize)
	Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 58), Size = UDim2.new(1.2, 0, 0, 24), Text = (if gift.where then gift.where .. "  -  " else "") .. "tap to continue", TextColor3 = Color3.fromRGB(230, 235, 245), ZIndex = 45, Parent = stage })

	-- close on tap or after a few seconds
	local done = false
	task.wait(0.6)
	overlay.Activated:Connect(function()
		done = true
	end)
	local t0 = os.clock()
	while not done and os.clock() - t0 < 4 do
		task.wait(0.05)
	end
	stopRays()
	conn:Disconnect()
	TweenService:Create(scaleObj, TweenInfo.new(0.2), { Scale = 0 }):Play()
	TweenService:Create(overlay, TweenInfo.new(0.25), { BackgroundTransparency = 1 }):Play()
	task.wait(0.25)
	overlay:Destroy()
end

local function giftChest(gift, _index: number)
	table.insert(revealQueue, gift)
	if revealing then
		return
	end
	revealing = true
	task.spawn(function()
		while #revealQueue > 0 do
			local g = table.remove(revealQueue, 1)
			local ok, err = pcall(playReveal, g)
			if not ok then
				warn("[ChestReveal]", err)
				Hud.notify(g.text, Color3.fromRGB(255, 220, 90), "big")
			end
		end
		revealing = false
	end)
end

---------------------------------------------------------------------------
-- server events
---------------------------------------------------------------------------
remote.OnClientEvent:Connect(function(kind, info)
	info = info or {}
	if kind == "invite" then
		inviteToken += 1
		local my = inviteToken
		inviteZone = info.zone
		invite.Visible = not player:GetAttribute("InMiniGame")
		inviteTitle.Text = if info.boss then "A BOSS SURFACED!" else "FEATURED: " .. string.upper(info.name)
		if info.boss then
			Hud.notify("A boss surfaced in the Boss Lagoon!", Color3.fromRGB(255, 140, 60), "banner")
			Effects.sound(SFX.slam, 0.4)
		end
		task.spawn(function()
			for t = info.seconds, 1, -1 do
				if my ~= inviteToken or not invite.Visible then
					return
				end
				if info.boss then
					local eggs = info.eggs and (info.eggs - (info.seconds - t))
					inviteSub.Text = (if eggs and eggs > 0 then string.format("Your eggs hatch in %d:%02d - fight while you wait! ", eggs // 60, eggs % 60) else "Team up and beat it! ") .. t .. "s"
				else
					inviteSub.Text = "Double gifts! Join now - starts in " .. t .. "s"
				end
				task.wait(1)
			end
			if my == inviteToken then
				invite.Visible = false
			end
		end)
	elseif kind == "queue" then
		queueToken += 1
		local my = queueToken
		queueLabel.Visible = true
		queueLabel.Text = string.format("%s starts in %ds  -  %d player%s%s", info.name, info.seconds, info.count, if info.count == 1 then "" else "s", if info.featured then "  -  2X GIFTS" else "")
		task.delay(1.5, function()
			if my == queueToken then
				queueLabel.Visible = false
			end
		end)
	elseif kind == "start" then
		frenzyShown = false
		invite.Visible = false
		queueLabel.Visible = false
		panel.Visible = true
		gameTitle.Text = string.upper(info.name)
		heartBar.Visible = info.game == "Dodge"
		setHearts(3, false)
		timer.Text = string.format("Time left: %ds", info.duration)
		statLabel.Text = ""
		mineLabel.Text = ""
		setBoard({})
		goalLabel.Text = info.goal .. (if info.featured then "  (2X GIFTS!)" else "")
		goalLabel.Visible = true
		task.delay(8, function()
			goalLabel.Visible = false
		end)
		task.spawn(function()
			big.Visible = true
			for _, t in { "3", "2", "1", "GO!" } do
				big.Text = t
				Ui.pop(big)
				task.wait(0.75)
			end
			big.Visible = false
		end)
	elseif kind == "state" then
		if info.hearts and info.hearts ~= heartCount then
			setHearts(info.hearts, info.hearts < heartCount)
		end
		if info.bossHp then
			local maxHp = math.max(info.bossMax or 1, 1)
			local done = math.clamp(maxHp - info.bossHp, 0, maxHp)
			if not bossBar.Visible then
				bossBar.Visible = true
				bossDone = -1
			end
			if done ~= bossDone then
				local grew = bossDone >= 0 and done > bossDone
				bossDone = done
				TweenService:Create(bossFill, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = UDim2.fromScale(done / maxHp, 1) }):Play()
				if grew then -- a little pulse on every hit
					local sc = bossBar:FindFirstChildOfClass("UIScale") or Ui.new("UIScale", { Parent = bossBar })
					sc.Scale = 1.08
					TweenService:Create(sc, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
				end
			end
			bossLabel.Text = "DEFEAT " .. string.upper(info.bossName or "THE BOSS")
			bossPct.Text = string.format("%d%%", math.floor(done / maxHp * 100 + 0.5))
			bossText.Text = string.format("%d / %d hits", done, maxHp)
		end
		timer.Text = string.format("Time left: %ds", math.max(0, math.ceil(info.timeLeft or 0)))
		statLabel.Text = info.stat or ""
		mineLabel.Text = info.mine or ""
		setBoard(info.board or {})
	elseif kind == "warn" then
		-- the shark's shadow grows under each warning circle until it lands
		for _, pos in info.targets do
			local shadow = Instance.new("Part")
			shadow.Name = "SharkShadow"
			shadow.Shape = Enum.PartType.Cylinder
			shadow.Size = Vector3.new(0.2, 1, 1)
			shadow.CFrame = CFrame.new(pos + Vector3.new(0, 0.45, 0)) * CFrame.Angles(0, 0, math.rad(90))
			shadow.Color = Color3.fromRGB(20, 20, 35)
			shadow.Material = Enum.Material.SmoothPlastic
			shadow.Transparency = 0.6
			shadow.Anchored = true
			shadow.CanCollide = false
			shadow.CanQuery = false
			shadow.CanTouch = false
			shadow.CastShadow = false
			shadow.Parent = PropAnim.localFolder()
			TweenService:Create(shadow, TweenInfo.new(info.delay or 1.3, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Size = Vector3.new(0.2, 15, 15), Transparency = 0.25 }):Play()
			Debris:AddItem(shadow, (info.delay or 1.3) + 0.1)
		end
	elseif kind == "frenzy" then
		if not frenzyShown then
			frenzyShown = true
			Hud.notify("SHARK FRENZY! Jump the fin line!", Color3.fromRGB(255, 80, 80), "banner")
			Effects.shake(0.5, 1)
		end
	elseif kind == "crack" then
		Hud.notify("A boulder cracked!", Color3.fromRGB(255, 220, 120))
		Effects.burst(info.pos, Color3.fromRGB(160, 150, 135), 0)
	elseif kind == "melt" then
		Hud.notify("The edge is melting! Move to the middle!", Color3.fromRGB(255, 140, 220), "big")
	elseif kind == "boss" then
		Hud.notify(string.upper(info.name) .. "!", Color3.fromRGB(255, 140, 60), "banner")
	elseif kind == "cannon" then
		-- cannonballs arc out of the portholes onto the red circles
		Effects.sound(SFX.slam, 0.2)
		for _, pos in info.targets do
			local ball = Instance.new("Part")
			ball.Shape = Enum.PartType.Ball
			ball.Size = Vector3.new(2.6, 2.6, 2.6)
			ball.Color = Color3.fromRGB(35, 35, 45)
			ball.Material = Enum.Material.Metal
			ball.Anchored = true
			ball.CanCollide = false
			ball.CanQuery = false
			ball.CanTouch = false
			ball.CFrame = CFrame.new(info.from)
			ball.Parent = PropAnim.localFolder()
			local mid = (info.from + pos) / 2 + Vector3.new(0, 14, 0)
			TweenService:Create(ball, TweenInfo.new(info.fall * 0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { CFrame = CFrame.new(mid) }):Play()
			task.delay(info.fall * 0.5, function()
				TweenService:Create(ball, TweenInfo.new(info.fall * 0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { CFrame = CFrame.new(pos + Vector3.new(0, 1.3, 0)) }):Play()
			end)
			Debris:AddItem(ball, info.fall + 0.1)
		end
	elseif kind == "spin" then
		Hud.notify("IT'S SPINNING! JUMP OVER IT!", Color3.fromRGB(255, 90, 60), "banner")
	elseif kind == "dizzy" then
		Hud.notify("It's dizzy! Hit the barnacles on its back!", Color3.fromRGB(255, 230, 90), "big")
	elseif kind == "thieves" then
		Hud.notify("Thief crabs! Tag them before they steal your power-up!", Color3.fromRGB(170, 160, 255), "big")
	elseif kind == "tagged" then
		Effects.sound(SFX.coin, 0.4)
		floatText(info.pos, "TAGGED!", Color3.fromRGB(170, 160, 255))
	elseif kind == "bossslam" then
		Effects.sound(SFX.slam, 0.3)
		Effects.shake(0.25, 0.8)
		for _, pos in info.targets do
			local ring = Instance.new("Part")
			ring.Anchored = true
			ring.CanCollide = false
			ring.CanQuery = false
			ring.Material = Enum.Material.Neon
			ring.Color = Color3.fromRGB(255, 200, 150)
			ring.Size = Vector3.new(2, 0.4, 2)
			ring.CFrame = CFrame.new(pos + Vector3.new(0, 0.6, 0))
			ring.Parent = PropAnim.localFolder()
			TweenService:Create(ring, TweenInfo.new(0.45), { Size = Vector3.new(18, 0.4, 18), Transparency = 1 }):Play()
			Debris:AddItem(ring, 0.5)
		end
	elseif kind == "stun" then
		Hud.notify(info.msg or "It's stuck! Hit the glowing weak spot!", Color3.fromRGB(255, 230, 90), "big")
	-- the Lantern Matriarch -------------------------------------------------
	elseif kind == "lurepulse" then
		Hud.notify("Her lure is pulling you in! Hide behind a rock!", Color3.fromRGB(150, 255, 240), "banner")
		-- glowing rings swell out of the lure, then the pull starts
		for k = 0, 2 do
			task.delay(k * 0.4, function()
				local ring = Instance.new("Part")
				ring.Shape = Enum.PartType.Ball
				ring.Anchored = true
				ring.CanCollide = false
				ring.CanQuery = false
				ring.CanTouch = false
				ring.Material = Enum.Material.Neon
				ring.Color = Color3.fromRGB(150, 255, 240)
				ring.Transparency = 0.5
				ring.Size = Vector3.new(2, 2, 2)
				ring.CFrame = CFrame.new(info.from)
				ring.Parent = PropAnim.localFolder()
				TweenService:Create(ring, TweenInfo.new(1.2), { Size = Vector3.new(40, 40, 40), Transparency = 1 }):Play()
				Debris:AddItem(ring, 1.3)
			end)
		end
		task.delay(info.delay, function()
			local t0 = os.clock()
			local params = RaycastParams.new()
			params.FilterType = Enum.RaycastFilterType.Include
			params.FilterDescendantsInstances = CollectionService:GetTagged("ShelterRock")
			local conn
			conn = RunService.Heartbeat:Connect(function()
				if os.clock() - t0 > info.seconds then
					conn:Disconnect()
					return
				end
				local c = player.Character
				local root = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
				if not root or player:GetAttribute("OnRock") or not player:GetAttribute("InMiniGame") then
					return
				end
				if workspace:Raycast(info.from, root.Position - info.from, params) then
					return -- behind a rock: safe
				end
				local d = Vector3.new(info.from.X - root.Position.X, 0, info.from.Z - root.Position.Z)
				if d.Magnitude < 6 then
					return
				end
				local v = root.AssemblyLinearVelocity
				local pull = d.Unit * info.pull
				root.AssemblyLinearVelocity = Vector3.new(pull.X + v.X * 0.5, v.Y, pull.Z + v.Z * 0.5)
			end)
		end)
	elseif kind == "lunge" then
		Hud.notify("SHE'S LUNGING! Get out of the red line!", Color3.fromRGB(255, 90, 60), "big")
	elseif kind == "fry" then
		Hud.notify("Lantern fry! They knock you back and make you drop your jelly!", Color3.fromRGB(255, 240, 120), "big")
	elseif kind == "lurefed" then
		Effects.sound(SFX.coin, 0.5)
		if info.count >= info.need then
			Hud.notify(info.by .. " fed her lure! STUNNED!", Color3.fromRGB(150, 255, 240), "banner")
		else
			Hud.notify(string.format("%s fed her a jelly! %d / %d - one more to stun her!", info.by, info.count, info.need), Color3.fromRGB(150, 255, 240), "big")
		end
	elseif kind == "matstun" then
		Effects.shake(0.3, 0.8)
	elseif kind == "jellythrow" then
		-- the jelly arcs up into her lure
		local ball = Instance.new("Part")
		ball.Shape = Enum.PartType.Ball
		ball.Size = Vector3.new(2.6, 2.6, 2.6)
		ball.Color = Color3.fromRGB(150, 255, 240)
		ball.Material = Enum.Material.Neon
		ball.Anchored = true
		ball.CanCollide = false
		ball.CanQuery = false
		ball.CanTouch = false
		ball.CFrame = CFrame.new(info.from)
		ball.Parent = PropAnim.localFolder()
		local mid = (info.from + info.to) / 2 + Vector3.new(0, 8, 0)
		TweenService:Create(ball, TweenInfo.new(0.3, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { CFrame = CFrame.new(mid) }):Play()
		task.delay(0.3, function()
			TweenService:Create(ball, TweenInfo.new(0.3, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { CFrame = CFrame.new(info.to), Size = Vector3.new(1, 1, 1) }):Play()
		end)
		task.delay(0.6, function()
			Effects.burst(info.to, Color3.fromRGB(150, 255, 240), 1)
		end)
		Debris:AddItem(ball, 0.65)
	-- Old Tidewyrm ----------------------------------------------------------
	elseif kind == "tailsweep" then
		Hud.notify("TAIL SWEEP! Jump over its tail!", Color3.fromRGB(255, 90, 60), "banner")
	elseif kind == "waverings" then
		Hud.notify("Waves! Jump each ring as it reaches you!", Color3.fromRGB(140, 210, 255), "big")
		Effects.sound(SFX.slam, 0.3)
		-- each ring = a circle of foam blocks rolling outward
		for i = 1, info.count do
			task.delay((i - 1) * info.gap, function()
				local N = 48
				local blocks = {}
				for k = 1, N do
					local b = Instance.new("Part")
					b.Anchored = true
					b.CanCollide = false
					b.CanQuery = false
					b.CanTouch = false
					b.Material = Enum.Material.Neon
					b.Color = Color3.fromRGB(200, 235, 255)
					b.Transparency = 0.25
					b.Size = Vector3.new(1, 1.6, 2)
					b.Parent = PropAnim.localFolder()
					blocks[k] = b
				end
				local t0 = os.clock()
				local conn
				conn = RunService.RenderStepped:Connect(function()
					local r = info.start + info.speed * (os.clock() - t0)
					if r > info.maxR then
						conn:Disconnect()
						for _, b in blocks do
							b:Destroy()
						end
						return
					end
					local w = math.max(1, 2 * math.pi * r / N)
					for k, b in blocks do
						local a = k / N * math.pi * 2
						local pos = info.centre + Vector3.new(math.cos(a) * r, 0.8, math.sin(a) * r)
						b.Size = Vector3.new(1.2, 1.6, w)
						b.CFrame = CFrame.lookAt(pos, info.centre + Vector3.new(0, 0.8, 0))
					end
				end)
			end)
		end
	elseif kind == "lightwarn" then
		Hud.notify("Lightning! Get out of the glowing puddles!", Color3.fromRGB(255, 240, 90), "big")
	elseif kind == "lightning" then
		Effects.sound(SFX.slam, 0.4)
		Effects.shake(0.25, 0.7)
		for _, pos in info.targets do
			local bolt = Instance.new("Part")
			bolt.Anchored = true
			bolt.CanCollide = false
			bolt.CanQuery = false
			bolt.CanTouch = false
			bolt.Material = Enum.Material.Neon
			bolt.Color = Color3.fromRGB(255, 250, 200)
			bolt.Size = Vector3.new(1.4, 80, 1.4)
			bolt.CFrame = CFrame.new(pos + Vector3.new(0, 40, 0)) * CFrame.Angles(0, 0, math.rad(math.random(-6, 6)))
			bolt.Parent = PropAnim.localFolder()
			local l = Instance.new("PointLight")
			l.Range = 40
			l.Brightness = 6
			l.Color = Color3.fromRGB(255, 250, 220)
			l.Parent = bolt
			TweenService:Create(bolt, TweenInfo.new(0.35), { Transparency = 1 }):Play()
			Debris:AddItem(bolt, 0.4)
			Effects.burst(pos, Color3.fromRGB(255, 240, 120), 1)
		end
	elseif kind == "bell" then
		Effects.sound(SFX.coin, 0.8)
		Effects.shake(0.3, 0.6)
		Hud.notify(if info.top then (info.by or "Someone") .. " rang the top bell! STUNNED!" else "DONG! All three bells rang! STUNNED!", Color3.fromRGB(255, 215, 70), "banner")
	elseif kind == "twclimb" then
		Hud.notify("It's climbing the lighthouse! Ride the bubble elevator up and ring the top bell!", Color3.fromRGB(150, 225, 255), "banner")
	elseif kind == "knock" then
		-- a lantern fry bumped into you
		Effects.sound(SFX.hit, 0.5)
		Effects.shake(0.2, 0.6)
		local c = player.Character
		local root = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
		local humanoid = c and c:FindFirstChildOfClass("Humanoid")
		if root and humanoid then
			local away = Vector3.new(root.Position.X - info.from.X, 0, root.Position.Z - info.from.Z)
			if away.Magnitude < 0.1 then
				away = Vector3.new(1, 0, 0)
			end
			humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
			task.defer(function()
				root.AssemblyLinearVelocity = away.Unit * 32 + Vector3.new(0, 22, 0)
			end)
		end
	elseif kind == "bosshit" then
		Effects.sound(SFX.coin, 0.5)
		floatText(info.pos, "HIT!", Color3.fromRGB(255, 230, 90))
	elseif kind == "rock" then
		Hud.notify("Ouch! Back in " .. info.seconds .. "s...", Color3.fromRGB(255, 120, 110), "big")
		Effects.shake(0.3, 1)
	elseif kind == "phase2" then
		Hud.notify(string.upper(info.name) .. " IS ANGRY!", Color3.fromRGB(255, 80, 60), "banner")
	elseif kind == "bossdown" then
		Hud.notify("BOSS DEFEATED!", Color3.fromRGB(255, 230, 90), "banner")
		Effects.confetti(gui, { Color3.fromRGB(255, 220, 90), Color3.fromRGB(255, 120, 60), Color3.new(1, 1, 1) }, 50)
	elseif kind == "bossescape" then
		Hud.notify("The boss got away...", Color3.fromRGB(200, 200, 220), "banner")
	elseif kind == "chomp" then
		Hud.notify("CHOMP! A giant clam snapped shut - back to the checkpoint", Color3.fromRGB(230, 170, 255), "big")
		Effects.shake(0.3, 1)
	elseif kind == "slam" then
		Effects.sound(SFX.slam, 0.25)
		for _, pos in info.targets do
			fallingShark(pos)
		end
	elseif kind == "hit" then
		setHearts(info.hearts, true)
		Hud.notify(if info.hearts == 1 then "OUCH! Last heart!" elseif info.hearts == 0 then "OUCH!" else "OUCH! " .. info.hearts .. " hearts left", Color3.fromRGB(255, 90, 90), "big")
		Effects.sound(SFX.hit, 0.8)
		Effects.shake(0.3, 1.2)
		local c = player.Character
		local root = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
		local humanoid = c and c:FindFirstChildOfClass("Humanoid")
		if root and humanoid and info.from then
			local away = Vector3.new(root.Position.X - info.from.X, 0, root.Position.Z - info.from.Z)
			if away.Magnitude < 0.1 then
				away = Vector3.new(1, 0, 0)
			end
			humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
			task.defer(function()
				root.AssemblyLinearVelocity = away.Unit * 45 + Vector3.new(0, 35, 0)
			end)
		end
	elseif kind == "pearl" then
		Hud.notify(info.holder .. " has the pearl!", Color3.fromRGB(255, 245, 200))
	elseif kind == "collect" then
		Effects.sound(SFX.coin, 0.35)
		floatText(info.pos, "+" .. info.points, if info.kind == "gem" then Color3.fromRGB(120, 230, 255) else Color3.fromRGB(255, 220, 90))
	elseif kind == "chest" then
		Hud.notify("A treasure chest dropped! (+10)", Color3.fromRGB(255, 220, 90))
	elseif kind == "powerup" then
		local def = MG.powerups[info.kind]
		if def then
			Hud.notify(string.upper(def.name) .. "!  " .. def.desc, def.color, "big")
		end
		Effects.sound(SFX.coin, 0.6)
	elseif kind == "inkblast" then
		for _ = 1, 14 do
			local blob = Instance.new("Part")
			blob.Shape = Enum.PartType.Ball
			blob.Size = Vector3.new(3, 3, 3)
			blob.Color = Color3.fromRGB(40, 20, 60)
			blob.Material = Enum.Material.SmoothPlastic
			blob.Anchored = true
			blob.CanCollide = false
			blob.CanQuery = false
			blob.CFrame = CFrame.new(info.pos)
			blob.Parent = PropAnim.localFolder()
			local dir = Vector3.new(math.random() - 0.5, math.random() * 0.4, math.random() - 0.5).Unit
			TweenService:Create(blob, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { CFrame = CFrame.new(info.pos + dir * MG.inkRadius * 0.6), Size = Vector3.new(7, 7, 7), Transparency = 1 }):Play()
			Debris:AddItem(blob, 0.8)
		end
	elseif kind == "inked" then
		inkSplat(info.seconds)
		Hud.notify(info.by .. " inked you!", Color3.fromRGB(200, 140, 255), "big")
	elseif kind == "checkpoint" then
		Hud.notify("Checkpoint " .. info.index .. "!", Color3.fromRGB(120, 230, 255), "big")
	elseif kind == "zap" then
		Hud.notify("ZAP! A jellyfish stung you - back to the checkpoint", Color3.fromRGB(255, 140, 230), "big")
		Effects.shake(0.3, 1)
	elseif kind == "finish" then
		Hud.notify(string.format("%s finished #%d (%.1fs)", info.name, info.place, info.time), Color3.fromRGB(255, 230, 90))
	elseif kind == "out" then
		statLabel.Text = "You're out - watch the rest!"
	elseif kind == "results" then
		showResults(info)
	elseif kind == "ended" then
		panel.Visible = false
		bossBar.Visible = false
		heartBar.Visible = false
		goalLabel.Visible = false
	elseif kind == "gift" then
		for i, g in info.gifts do
			task.delay((i - 1) * 0.6, giftChest, g, i)
		end
	end
end)

return {}
