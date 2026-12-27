-- Robux store panel + the client side of the store perks (store chat):
--   the Lagoon Store panel (game passes, gem packs, fireworks) in the sea-glass style,
--   the VIP chat tag, the VIP Cabana gate, the emote wheel, the Lagoon Radio and fireworks.
-- Purchases: the server shows Roblox's prompt (Request "StorePrompt") and grants on its callbacks.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextChatService = game:GetService("TextChatService")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")
local MarketplaceService = game:GetService("MarketplaceService")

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

-- what each card shows until (or unless) the dashboard icon loads
local LOOK = {
	VIP = { glyph = "👑", color = rgb(255, 196, 70) },
	FastHatch = { glyph = "⚡", color = rgb(255, 150, 90) },
	AutoCollect = { glyph = "💰", color = rgb(110, 225, 140) },
	ExtraHatcheries = { glyph = "🥚", color = rgb(90, 200, 255) },
	BigBackpack = { glyph = "🎒", color = rgb(200, 160, 110) },
	Radio = { glyph = "📻", color = rgb(255, 120, 170) },
	Emotes = { glyph = "💃", color = rgb(255, 210, 110) },
	TideSkins = { glyph = "🌊", color = rgb(120, 230, 230) },
	SunsetDecor = { glyph = "🌅", color = rgb(255, 140, 100) },
	BoatSkins = { glyph = "⛵", color = rgb(90, 200, 255) },
	Gems150 = { glyph = "🐚", color = rgb(255, 150, 140) },
	Gems650 = { glyph = "🐚", color = rgb(255, 150, 140) },
	Gems1400 = { glyph = "🐚", color = rgb(255, 150, 140) },
	Gems3600 = { glyph = "🐚", color = rgb(255, 150, 140) },
	Fireworks = { glyph = "🎆", color = rgb(255, 120, 90) },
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

local ROBUX = "\u{E002}" -- Roblox's Robux glyph (renders in every Roblox font)
local win = Ui.window(gui, { name = "Store", title = "Lagoon Store", subtitle = "Passes, Seashells and extras", glyph = "🛍️", accent = rgb(255, 186, 70), size = Vector2.new(880, 568) })
local frame = win.frame
local body = win.body

local tab = "passes"
local tabs
local well = Ui.well({ Position = UDim2.fromOffset(0, 60), Size = UDim2.new(1, 0, 1, -88), Parent = body })
Ui.label({
	AnchorPoint = Vector2.new(0, 1),
	Position = UDim2.new(0, 0, 1, 0),
	Size = UDim2.new(1, 0, 0, 22),
	Text = "Everything here is cosmetic or a time-saver. Nothing makes you faster or slows the guardians.",
	TextColor3 = T.SAND,
	StrokeThickness = 1.5,
	Parent = body,
})
local scroll = Ui.scroll({ Size = UDim2.fromScale(1, 1), Parent = well })
Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(196, 262), CellPadding = UDim2.fromOffset(12, 12), SortOrder = Enum.SortOrder.LayoutOrder, HorizontalAlignment = Enum.HorizontalAlignment.Center, Parent = scroll })

local cards: { [string]: { button: TextButton, kind: string, card: Frame } } = {}

-- product icons come from the Creator Dashboard (looked up once); passes use rbxthumb
local productIcons: { [number]: number } = {}
local function iconFor(kind: string, item: any, set: (string) -> ())
	if not item.id or item.id == 0 then
		return
	end
	if kind == "pass" then
		set("rbxthumb://type=GamePass&id=" .. item.id .. "&w=150&h=150")
		return
	end
	local cached = productIcons[item.id]
	if cached then
		if cached ~= 0 then
			set("rbxassetid://" .. cached)
		end
		return
	end
	task.spawn(function()
		local ok, info = pcall(function()
			return MarketplaceService:GetProductInfo(item.id, Enum.InfoType.Product)
		end)
		local icon = if ok and info then info.IconImageAssetId or 0 else 0
		productIcons[item.id] = icon
		if icon ~= 0 then
			set("rbxassetid://" .. icon)
		end
	end)
end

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
	local f = Ui.card({ LayoutOrder = order, Parent = scroll }, look.color)
	local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 124), Parent = f })
	Ui.glow(thumb, look.color)
	-- the emoji badge shows at once; the dashboard icon covers it when it has loaded
	Ui.medal({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.52), Size = UDim2.fromOffset(84, 84), ZIndex = 2, Parent = thumb }, look.glyph, look.color)
	local img = Ui.new("ImageLabel", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.52), Size = UDim2.fromOffset(104, 104), BackgroundTransparency = 1, ScaleType = Enum.ScaleType.Fit, ZIndex = 3, Visible = false, Parent = thumb })
	Ui.new("UICorner", { CornerRadius = UDim.new(0, 18), Parent = img })
	iconFor(kind, item, function(id)
		img.Image = id
		img.Visible = true
	end)
	if key == "Gems3600" then
		Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(98, 22), Parent = f }, "BEST VALUE", T.RED)
	end
	Ui.label({ Position = UDim2.fromOffset(8, 124), Size = UDim2.new(1, -16, 0, 28), Text = item.name, Parent = f })
	local desc = Ui.label({
		Name = "Desc",
		Position = UDim2.fromOffset(10, 154),
		Size = UDim2.new(1, -20, 0, 50),
		Text = item.desc or "",
		TextWrapped = true,
		TextColor3 = T.SAND,
		StrokeThickness = 1.5,
		Parent = f,
	})
	Ui.new("UITextSizeConstraint", { MaxTextSize = 17, Parent = desc })
	if key == "Radio" and kind == "pass" and owns("Radio") then
		-- owners get the radio controls in place of the description
		Ui.button({ Position = UDim2.fromOffset(10, 158), Size = UDim2.new(0.5, -14, 0, 40), Text = "Next song", Parent = f }, T.CORAL, function()
			PassShop.radioNext()
		end)
		Ui.button({ Position = UDim2.new(0.5, 4, 0, 158), Size = UDim2.new(0.5, -14, 0, 40), Text = "Mute others", Parent = f }, T.GLASS_DEEP, function()
			PassShop.setMuteOthers(not PassShop.muteOthers)
			Hud.notify(if PassShop.muteOthers then "Other radios muted" else "Other radios on", T.SAND)
		end)
		f:FindFirstChild("Desc"):Destroy()
	end
	local b = Ui.button({ AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -10), Size = UDim2.new(1, -24, 0, 44), Text = "", Parent = f }, T.CASH, function()
		if kind == "pass" and owns(key) then
			return
		end
		Store.request("StorePrompt", kind, key)
	end)
	cards[key] = { button = b, kind = kind, card = f }
end

local function refreshCards()
	for key, c in cards do
		local item = if c.kind == "pass" then S.Passes[key] else S.Products[key]
		local owned = c.kind == "pass" and owns(key)
		if owned then
			c.button.Text = "OWNED"
			Ui.tint(c.button, T.GREEN:Lerp(T.GREY, 0.35))
		elseif item.id == 0 then
			c.button.Text = "SOON  " .. ROBUX .. item.price
			Ui.tint(c.button, T.GREY)
		else
			c.button.Text = ROBUX .. " " .. item.price
			Ui.tint(c.button, T.CASH)
		end
		c.card.Border.Color = if owned then T.GREEN else (LOOK[key] or { color = T.CORAL }).color
	end
end

local function build()
	clearCards()
	tabs.set(tab)
	if tab == "passes" then
		for i, key in S.PassOrder do
			card(i, "pass", key, S.Passes[key])
		end
	else
		for i, key in S.ProductOrder do
			local item = table.clone(S.Products[key])
			if item.gems then
				item.desc = "Seashells for decor, tank skins and hatching eggs faster"
			end
			card(i, "product", key, item)
		end
	end
	refreshCards()
end

tabs = Ui.tabs(body, { Size = UDim2.new(1, 0, 0, 50) }, {
	{ "passes", "⭐", "Game Passes", rgb(255, 186, 70) },
	{ "extras", Ui.SHELL, "Seashells & Extras", T.SHELL },
}, function(id)
	tab = id
	build()
end)

function PassShop.open(focusKey: string?)
	Panels.close()
	if PassShop.closeEmotes then
		PassShop.closeEmotes()
	end
	tab = if focusKey and S.Products[focusKey] then "extras" else "passes"
	build()
	win.open()
	if focusKey and cards[focusKey] then
		Ui.pop(cards[focusKey].card)
	end
end

function PassShop.close()
	win.close()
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

Ui.menuIcon(Hud.addMenuButton("Store", "Store", T.GOLD, function()
	if frame.Visible then
		PassShop.close()
	else
		PassShop.open()
	end
end), Ui.ICONS.star)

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
local EMOTE_GLYPH = { Cheer = "🙌", Victory = "✌️", Flip = "🤸", Dance = "💃", Flex = "💪", FishingCast = "🎣", BellyFlop = "🐳" }
local emoteWin = Ui.window(gui, { name = "Emotes", title = "Emotes", subtitle = "Tap one to play it", glyph = "💃", accent = rgb(255, 140, 120), size = Vector2.new(600, 400), minHeight = 320 })
local emoteFrame = emoteWin.frame
local emoteWell = Ui.well({ Size = UDim2.fromScale(1, 1), Parent = emoteWin.body })
local emoteGrid = Ui.scroll({ Size = UDim2.fromScale(1, 1), Parent = emoteWell })
Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(124, 112), CellPadding = UDim2.fromOffset(10, 10), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = emoteGrid })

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
		local color = if locked then T.GREY else T.CORAL
		local b = Ui.new("TextButton", { LayoutOrder = order, Text = "", AutoButtonColor = false, BackgroundColor3 = rgb(222, 226, 232), BorderSizePixel = 0, Parent = emoteGrid })
		Ui.corner(14).Parent = b
		Ui.new("UIStroke", { Thickness = 3, Color = color, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = b })
		Ui.new("UIGradient", { Color = ColorSequence.new(color:Lerp(T.GLASS_DEEP, 0.36), T.GLASS_DEEP), Rotation = 90, Parent = b })
		Ui.thick(b, color, 4)
		local icon = Ui.icon({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 8), Size = UDim2.fromOffset(56, 56), Parent = b }, EMOTE_GLYPH[name] or "🙂")
		if locked then
			icon.TextTransparency = 0.5
			Ui.tag({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, 4), Size = UDim2.fromOffset(32, 24), Parent = b }, "🔒", T.GOLD)
		end
		Ui.label({ Position = UDim2.new(0, 6, 1, -36), Size = UDim2.new(1, -12, 0, 28), Text = pretty(name), TextColor3 = if locked then T.SAND else T.CREAM, Parent = b })
		Ui.feedback(b)
		b.Activated:Connect(function()
			if locked then
				emoteWin.close()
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

function PassShop.closeEmotes()
	emoteWin.close()
end

Ui.menuIcon(Hud.addMenuButton("Emote", "Emote", rgb(255, 150, 120), function()
	if emoteFrame.Visible then
		emoteWin.close()
	else
		Panels.close()
		PassShop.close()
		buildEmotes()
		emoteWin.open()
	end
end), Ui.ICONS.friends)

-- The other menu buttons close the Store and the emotes (they share the middle of the screen).
for _, b in Hud.menuButtons do
	if b.Name ~= "Store" then
		b.Activated:Connect(PassShop.close)
	end
	if b.Name ~= "Emote" then
		b.Activated:Connect(PassShop.closeEmotes)
	end
end

---------------------------------------------------------------------------
-- Lagoon Radio: plays near the owner's base; a mute switch for other people's radios
---------------------------------------------------------------------------
PassShop.muteOthers = false
local musicOk, Music = pcall(require, script.Parent:FindFirstChild("Music")) -- without it the radio just plays over the top
local RADIO_CLOSE, RADIO_FAR = 35, 90 -- studs: the game music is out of the way / not touched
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

-- The game music makes room for a radio you can hear, more the closer you are.
task.spawn(function()
	while musicOk do
		task.wait(0.4)
		local near = 0
		local cam = workspace.CurrentCamera
		if cam then
			for _, sound in radios do
				local floor = sound.Parent
				if sound.IsPlaying and sound.TimeLength > 0 and sound.Volume > 0 and floor and floor:IsA("BasePart") then
					local dist = (floor.Position - cam.CFrame.Position).Magnitude
					near = math.max(near, math.clamp((RADIO_FAR - dist) / (RADIO_FAR - RADIO_CLOSE), 0, 1))
				end
			end
		end
		Music.setRadio(near)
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
