-- Robux store panel + the client side of the store perks (store chat):
--   the Lagoon Store panel (game passes, gem packs, fireworks) in the sea-glass style,
--   the VIP chat tag, the VIP Cabana gate, the emote wheel, the Lagoon Radio and fireworks.
-- Purchases: the server shows Roblox's prompt (Request "StorePrompt") and grants on its callbacks.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextChatService = game:GetService("TextChatService")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")

local Config = require(ReplicatedStorage.Shared.Config)
local Anims = require(ReplicatedStorage.Shared.BlenderAnims)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Panels = require(script.Parent.Panels)
local CharAnims = require(script.Parent.CharAnims)

local S = Config.Store
local player = Players.LocalPlayer
local T = Ui.T
local rgb = Color3.fromRGB

local PassShop = {}

-- what each card shows (an emoji-free glyph keeps it readable on every device)
local LOOK = {
	VIP = { glyph = "VIP", color = rgb(255, 196, 70) },
	FastHatch = { glyph = "2x", color = rgb(255, 150, 90) },
	AutoCollect = { glyph = "$", color = rgb(110, 225, 140) },
	ExtraHatcheries = { glyph = "+2", color = rgb(90, 200, 255) },
	BigBackpack = { glyph = "+30", color = rgb(200, 160, 110) },
	Radio = { glyph = "~", color = rgb(255, 120, 170) },
	Emotes = { glyph = ":D", color = rgb(255, 210, 110) },
	TideSkins = { glyph = "3", color = rgb(120, 230, 230) },
	SunsetDecor = { glyph = "6", color = rgb(255, 140, 100) },
	Gems150 = { glyph = "150", color = rgb(150, 120, 255) },
	Gems650 = { glyph = "650", color = rgb(150, 120, 255) },
	Gems1400 = { glyph = "1.4K", color = rgb(150, 120, 255) },
	Gems3600 = { glyph = "3.6K", color = rgb(150, 120, 255) },
	Fireworks = { glyph = "*", color = rgb(255, 120, 90) },
}

local function owns(key: string): boolean
	local st = Store.state
	return st ~= nil and st.passes ~= nil and st.passes[key] == true
end

---------------------------------------------------------------------------
-- The panel
---------------------------------------------------------------------------
local gui = Ui.new("ScreenGui", {
	Name = "PassShop",
	ResetOnSpawn = false,
	DisplayOrder = 6,
	Parent = player:WaitForChild("PlayerGui"),
})

local frame = Ui.panel({
	Name = "Store",
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.52),
	Size = UDim2.fromScale(0.62, 0.7),
	Visible = false,
	Parent = gui,
})
Ui.new("UISizeConstraint", { MinSize = Vector2.new(340, 300), MaxSize = Vector2.new(920, 640), Parent = frame })
Ui.label({ Position = UDim2.new(0, 16, 0, 8), Size = UDim2.new(0.5, -16, 0, 40), Text = "Lagoon Store", TextXAlignment = Enum.TextXAlignment.Left, Parent = frame })
Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 8), Size = UDim2.fromOffset(44, 40), Text = "X", Parent = frame }, rgb(230, 70, 70), function()
	PassShop.close()
end)
Ui.label({
	Position = UDim2.new(0, 16, 1, -30),
	Size = UDim2.new(1, -32, 0, 22),
	Text = "Everything here is cosmetic or a time-saver. Nothing makes you faster or slows the guardians.",
	TextColor3 = T.SAND,
	StrokeThickness = 1.5,
	Parent = frame,
})

local tabBar = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.new(0.5, 0, 0, 10), Size = UDim2.new(0.5, -64, 0, 38), Parent = frame })
Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = tabBar })

local scroll = Ui.new("ScrollingFrame", {
	Position = UDim2.new(0, 12, 0, 58),
	Size = UDim2.new(1, -24, 1, -94),
	BackgroundTransparency = 1,
	BorderSizePixel = 0,
	ScrollBarThickness = 8,
	AutomaticCanvasSize = Enum.AutomaticSize.Y,
	CanvasSize = UDim2.new(),
	Parent = frame,
})
Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(196, 228), CellPadding = UDim2.fromOffset(12, 12), SortOrder = Enum.SortOrder.LayoutOrder, HorizontalAlignment = Enum.HorizontalAlignment.Center, Parent = scroll })
Ui.new("UIPadding", { PaddingTop = UDim.new(0, 4), PaddingBottom = UDim.new(0, 8), Parent = scroll })

local tab = "passes"
local cards: { [string]: { button: TextButton, kind: string } } = {}

local function clearCards()
	for _, c in scroll:GetChildren() do
		if c:IsA("GuiObject") then
			c:Destroy()
		end
	end
	table.clear(cards)
end

local function card(order: number, kind: string, key: string, item: any)
	local look = LOOK[key] or { glyph = "?", color = T.CORAL }
	local f = Ui.panel({ LayoutOrder = order, Parent = scroll }, look.color)
	-- icon: the uploaded pass icon when Config has one, else a shell-coloured glyph
	local icon: GuiObject
	if item.icon and item.icon ~= 0 then
		icon = Ui.new("ImageLabel", { BackgroundTransparency = 1, Image = "rbxassetid://" .. item.icon, ScaleType = Enum.ScaleType.Fit })
	else
		icon = Ui.new("Frame", { BackgroundColor3 = look.color, BorderSizePixel = 0 })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = icon })
		Ui.stroke(3).Parent = icon
		Ui.gradient(look.color:Lerp(Color3.new(1, 1, 1), 0.4), look.color).Parent = icon
		Ui.label({ Size = UDim2.fromScale(1, 1), Text = look.glyph, Parent = icon })
	end
	icon.AnchorPoint = Vector2.new(0.5, 0)
	icon.Position = UDim2.new(0.5, 0, 0, 10)
	icon.Size = UDim2.fromOffset(70, 70)
	icon.Parent = f
	Ui.label({ Position = UDim2.new(0, 8, 0, 86), Size = UDim2.new(1, -16, 0, 28), Text = item.name, Parent = f })
	Ui.label({
		Name = "Desc",
		Position = UDim2.new(0, 10, 0, 116),
		Size = UDim2.new(1, -20, 0, 54),
		Text = item.desc or "",
		TextWrapped = true,
		TextColor3 = T.CREAM,
		StrokeThickness = 1.5,
		Parent = f,
	})
	if key == "Radio" and kind == "pass" and owns("Radio") then
		-- owners get the radio controls in place of the description
		Ui.button({ Position = UDim2.new(0, 10, 0, 120), Size = UDim2.new(0.5, -14, 0, 40), Text = "Next song", Parent = f }, T.CORAL, function()
			PassShop.radioNext()
		end)
		Ui.button({ Position = UDim2.new(0.5, 4, 0, 120), Size = UDim2.new(0.5, -14, 0, 40), Text = "Mute others", Parent = f }, T.GLASS_DEEP, function()
			PassShop.setMuteOthers(not PassShop.muteOthers)
			Hud.notify(if PassShop.muteOthers then "Other radios muted" else "Other radios on", T.SAND)
		end)
		f:FindFirstChild("Desc"):Destroy()
	end
	local b = Ui.button({ AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -10), Size = UDim2.new(1, -24, 0, 42), Text = "", Parent = f }, T.GOLD, function()
		if kind == "pass" and owns(key) then
			return
		end
		Store.request("StorePrompt", kind, key)
	end)
	cards[key] = { button = b, kind = kind }
end

local function refreshCards()
	for key, c in cards do
		local item = if c.kind == "pass" then S.Passes[key] else S.Products[key]
		if c.kind == "pass" and owns(key) then
			c.button.Text = "OWNED"
		elseif item.id == 0 then
			c.button.Text = "SOON  R$" .. item.price
		else
			c.button.Text = "R$ " .. item.price
		end
	end
end

local function build()
	clearCards()
	if tab == "passes" then
		for i, key in S.PassOrder do
			card(i, "pass", key, S.Passes[key])
		end
	else
		for i, key in S.ProductOrder do
			local item = table.clone(S.Products[key])
			if item.gems then
				item.desc = "Seashells for decor, tank skins and hatching eggs faster. (Potions use Seashells you earn.)"
			end
			card(i, "product", key, item)
		end
	end
	refreshCards()
end

local tabButtons = {}
for i, t in { { "passes", "Passes" }, { "extras", "Seashells & Extras" } } do
	tabButtons[t[1]] = Ui.button({ LayoutOrder = i, Size = UDim2.new(0.5, -4, 1, 0), Text = t[2], Parent = tabBar }, if i == 1 then T.CORAL else T.GLASS_DEEP, function()
		tab = t[1]
		for id, b in tabButtons do
			b.BackgroundTransparency = if id == tab then 0 else 0.35
		end
		build()
	end)
end
tabButtons.extras.BackgroundTransparency = 0.35

function PassShop.open(focusKey: string?)
	Panels.close()
	tab = if focusKey and S.Products[focusKey] then "extras" else "passes"
	for id, b in tabButtons do
		b.BackgroundTransparency = if id == tab then 0 else 0.35
	end
	build()
	frame.Visible = true
	Ui.pop(frame)
	if focusKey and cards[focusKey] then
		Ui.pop(cards[focusKey].button)
	end
end

function PassShop.close()
	frame.Visible = false
end

local ownedSig = ""
Store.onChanged(function(state)
	local sig = ""
	for _, key in S.PassOrder do
		sig ..= if state.passes and state.passes[key] then "1" else "0"
	end
	if frame.Visible and sig ~= ownedSig then
		build() -- a pass was just bought: rebuild (the Radio card gains its controls)
	elseif frame.Visible then
		refreshCards()
	end
	ownedSig = sig
end)

Hud.addMenuButton("Store", "Store", T.GOLD, function()
	if frame.Visible then
		PassShop.close()
	else
		PassShop.open()
	end
end)

-- The other panels close this one (they share the middle of the screen).
for _, b in Hud.menuButtons do
	if b.Name ~= "Store" then
		b.Activated:Connect(PassShop.close)
	end
end

-- Bonus hatchery prompts open the store at the +2 Hatcheries card.
game:GetService("ProximityPromptService").PromptTriggered:Connect(function(prompt, who)
	if who == player and prompt.Name == "TankPrompt" and (prompt:GetAttribute("TankIndex") or 0) > Config.MAX_TANKS and not owns("ExtraHatcheries") then
		PassShop.open("ExtraHatcheries")
	end
end)

---------------------------------------------------------------------------
-- VIP chat tag
---------------------------------------------------------------------------
TextChatService.OnIncomingMessage = function(message: TextChatMessage)
	local props = Instance.new("TextChatMessageProperties")
	local src = message.TextSource
	local who = src and Players:GetPlayerByUserId(src.UserId)
	if who and who:GetAttribute("Pass_VIP") then
		props.PrefixText = '<font color="#FFC846">[VIP]</font> ' .. message.PrefixText
	end
	return props
end

---------------------------------------------------------------------------
-- VIP Cabana gate: solid for everyone, open (on this client) for VIP owners
---------------------------------------------------------------------------
local function refreshGate()
	local map = workspace:FindFirstChild("Map")
	local cabana = map and map:FindFirstChild("VipCabana", true)
	if not cabana then
		return
	end
	local vip = player:GetAttribute("Pass_VIP") == true
	for _, d in cabana:GetDescendants() do
		if d:IsA("BasePart") and d.Name == "VipGate" then
			d.CanCollide = not vip
			d.Transparency = if vip then 0.85 else 0.35
		end
	end
end
player:GetAttributeChangedSignal("Pass_VIP"):Connect(refreshGate)
task.spawn(function()
	-- the cabana may stream in later
	for _ = 1, 30 do
		refreshGate()
		task.wait(2)
	end
end)
workspace.DescendantAdded:Connect(function(d)
	if d.Name == "VipGate" then
		task.defer(refreshGate)
	end
end)

---------------------------------------------------------------------------
-- Emote wheel (free emotes for everyone + the Emote Pack's)
---------------------------------------------------------------------------
local emoteFrame = Ui.panel({
	Name = "Emotes",
	AnchorPoint = Vector2.new(0, 1),
	Position = UDim2.new(0, 200, 1, -16),
	Size = UDim2.fromOffset(330, 150),
	Visible = false,
	Parent = gui,
})
Ui.label({ Position = UDim2.new(0, 12, 0, 6), Size = UDim2.new(1, -24, 0, 26), Text = "Emotes", TextXAlignment = Enum.TextXAlignment.Left, Parent = emoteFrame })
local emoteGrid = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.new(0, 10, 0, 36), Size = UDim2.new(1, -20, 1, -44), Parent = emoteFrame })
Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(72, 46), CellPadding = UDim2.fromOffset(6, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = emoteGrid })

local function pretty(name: string): string
	return (name:gsub("(%l)(%u)", "%1 %2"))
end

local function buildEmotes()
	for _, c in emoteGrid:GetChildren() do
		if c:IsA("GuiObject") then
			c:Destroy()
		end
	end
	local order = 0
	local function add(name: string, locked: boolean)
		if not Anims[name] then
			return -- clip not made yet
		end
		order += 1
		Ui.button({ LayoutOrder = order, Text = (if locked then "[L] " else "") .. pretty(name), Parent = emoteGrid }, if locked then rgb(120, 120, 140) else T.CORAL, function()
			if locked then
				emoteFrame.Visible = false
				PassShop.open("Emotes")
				return
			end
			local c = player.Character
			if c and not player:GetAttribute("Carrying") then
				CharAnims.playLocal(c, name)
			end
			Store.request("Emote", name)
		end)
	end
	for _, n in S.FreeEmotes do
		add(n, false)
	end
	for _, n in S.PassEmotes do
		add(n, not owns("Emotes"))
	end
end

Hud.addMenuButton("Emote", "Emote", rgb(255, 150, 120), function()
	emoteFrame.Visible = not emoteFrame.Visible
	if emoteFrame.Visible then
		buildEmotes()
		Ui.pop(emoteFrame)
	end
end)

---------------------------------------------------------------------------
-- Lagoon Radio: plays near the owner's base; a mute switch for other people's radios
---------------------------------------------------------------------------
PassShop.muteOthers = false
local radios: { [Player]: Sound } = {}

local function plotOf(p: Player): Model?
	local map = workspace:FindFirstChild("Map")
	local plots = map and map:FindFirstChild("Plots")
	if not plots then
		return nil
	end
	for _, plot in plots:GetChildren() do
		if plot:GetAttribute("Owner") == p.UserId then
			return plot :: Model
		end
	end
	return nil
end

local function refreshRadio(p: Player)
	local index = p:GetAttribute("RadioTrack") or 0
	local track = S.RadioTracks[index]
	local plot = plotOf(p)
	local floor = plot and plot:FindFirstChild("Floor") :: BasePart?
	local sound = radios[p]
	if not track or not floor then
		if sound then
			sound:Destroy()
			radios[p] = nil
		end
		return
	end
	if not sound or sound.Parent ~= floor then
		if sound then
			sound:Destroy()
		end
		sound = Instance.new("Sound")
		sound.Name = "LagoonRadio"
		sound.Looped = true
		sound.RollOffMaxDistance = 90
		sound.RollOffMinDistance = 12
		sound.Parent = floor
		radios[p] = sound
	end
	local id = "rbxassetid://" .. track.id
	if sound.SoundId ~= id then
		sound.SoundId = id
		sound:Play()
	end
	sound.Volume = if p ~= player and PassShop.muteOthers then 0 else 0.45
end

local function watchRadio(p: Player)
	p:GetAttributeChangedSignal("RadioTrack"):Connect(function()
		refreshRadio(p)
	end)
	refreshRadio(p)
end
Players.PlayerAdded:Connect(watchRadio)
for _, p in Players:GetPlayers() do
	watchRadio(p)
end
Players.PlayerRemoving:Connect(function(p)
	if radios[p] then
		radios[p]:Destroy()
		radios[p] = nil
	end
end)

function PassShop.radioNext()
	local n = #S.RadioTracks
	if n == 0 then
		Hud.notify("Radio tracks are coming soon!", T.SAND)
		return
	end
	local cur = player:GetAttribute("RadioTrack") or 0
	local nextIndex = (cur + 1) % (n + 1)
	Store.request("Radio", nextIndex)
	Hud.notify(if nextIndex == 0 then "Radio off" else "Now playing: " .. S.RadioTracks[nextIndex].name, T.SAND)
end

function PassShop.setMuteOthers(on: boolean)
	PassShop.muteOthers = on
	for p in radios do
		refreshRadio(p)
	end
end

---------------------------------------------------------------------------
-- Sunset Fireworks (a developer product): bursts over the buyer's base + their name
---------------------------------------------------------------------------
local COLORS = { rgb(255, 120, 90), rgb(255, 205, 95), rgb(120, 230, 230), rgb(255, 140, 200), rgb(170, 140, 255) }

local function burst(pos: Vector3, color: Color3)
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.Transparency = 1
	p.Size = Vector3.one
	p.Position = pos
	p.Parent = workspace
	local e = Instance.new("ParticleEmitter")
	e.Color = ColorSequence.new(color, color:Lerp(Color3.new(1, 1, 1), 0.5))
	e.LightEmission = 1
	e.Brightness = 3
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1.4), NumberSequenceKeypoint.new(1, 0) })
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.7, 0.2), NumberSequenceKeypoint.new(1, 1) })
	e.Lifetime = NumberRange.new(1.4, 2.2)
	e.Speed = NumberRange.new(26, 34)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Acceleration = Vector3.new(0, -14, 0)
	e.Drag = 1.5
	e.Rate = 0
	e.Parent = p
	local light = Instance.new("PointLight")
	light.Color = color
	light.Range = 40
	light.Brightness = 4
	light.Parent = p
	e:Emit(140)
	TweenService:Create(light, TweenInfo.new(1.6), { Brightness = 0 }):Play()
	Debris:AddItem(p, 3)
end

local function fireworks(pos: Vector3, name: string)
	local tag = Instance.new("Part")
	tag.Anchored = true
	tag.CanCollide = false
	tag.CanQuery = false
	tag.Transparency = 1
	tag.Size = Vector3.one
	tag.Position = pos + Vector3.new(0, 10, 0)
	tag.Parent = workspace
	local bb = Instance.new("BillboardGui")
	bb.Size = UDim2.fromScale(60, 12)
	bb.LightInfluence = 0
	bb.MaxDistance = 600
	bb.Parent = tag
	local l = Ui.label({ Size = UDim2.fromScale(1, 1), Text = name, TextColor3 = T.GOLD, StrokeThickness = 3, Parent = bb })
	l.TextTransparency = 1
	TweenService:Create(l, TweenInfo.new(0.8), { TextTransparency = 0 }):Play()
	Debris:AddItem(tag, 9)
	task.spawn(function()
		local rng = Random.new()
		for i = 1, 14 do
			local off = Vector3.new(rng:NextNumber(-30, 30), rng:NextNumber(-8, 18), rng:NextNumber(-30, 30))
			burst(pos + off, COLORS[(i - 1) % #COLORS + 1])
			task.wait(rng:NextNumber(0.25, 0.6))
		end
	end)
end

Store.Remotes:WaitForChild("Fx").OnClientEvent:Connect(function(kind, pos, name)
	if kind == "fireworks" and typeof(pos) == "Vector3" then
		fireworks(pos, tostring(name))
	end
end)

return PassShop
