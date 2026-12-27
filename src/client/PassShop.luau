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
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local EffectSets = require(ReplicatedStorage.Shared.EffectSets)
local Anims = require(ReplicatedStorage.Shared.BlenderAnims)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Panels = require(script.Parent.Panels)
local CharAnims = require(script.Parent.CharAnims)
local EffectShow = require(script.Parent.EffectShow)
local Parade = require(script.Parent.Parade)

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
	StarterPack = { glyph = "🎁", color = rgb(255, 130, 90) },
	HatchAll = { glyph = "🐣", color = rgb(255, 205, 110) },
	ShellShower = { glyph = Ui.SHELL, color = rgb(255, 150, 200) },
	GiantParade = { glyph = "🐋", color = rgb(90, 180, 255) },
}

for id, def in EffectSets.Defs do
	LOOK[EffectSets.passKey(id)] = { glyph = def.glyph, color = def.color }
end
LOOK.FxVault = { glyph = "✨", color = rgb(255, 205, 90) }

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
local win = Ui.window(gui, { name = "Store", title = "Lagoon Store", subtitle = "Effects, passes, Seashells and extras", glyph = "🛍️", accent = rgb(255, 186, 70), size = Vector2.new(880, 568) })
local frame = win.frame
local body = win.body

local tab = "effects"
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
local grid = Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(196, 262), CellPadding = UDim2.fromOffset(12, 12), SortOrder = Enum.SortOrder.LayoutOrder, HorizontalAlignment = Enum.HorizontalAlignment.Center, Parent = scroll })

type Preview = { arts: { any }, now: number, vp: ViewportFrame, card: Frame }
local previews: { Preview } = {}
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
	table.clear(previews)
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
	if key == "StarterPack" then
		Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(98, 22), Parent = f }, "START HERE", T.RED)
	elseif key == "Gems3600" then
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

---------------------------------------------------------------------------
-- Effects tab: every card shows the real effect moving round a little diver
---------------------------------------------------------------------------

local DUMMY = {
	{ Vector3.new(2, 2, 1), Vector3.new(0, 0, 0), rgb(40, 150, 200) },
	{ Vector3.new(1.1, 1.1, 1.1), Vector3.new(0, 1.6, 0), rgb(255, 214, 120) },
	{ Vector3.new(0.9, 2, 0.9), Vector3.new(-1.48, 0, 0), rgb(255, 214, 120) },
	{ Vector3.new(0.9, 2, 0.9), Vector3.new(1.48, 0, 0), rgb(255, 214, 120) },
	{ Vector3.new(0.95, 2, 0.95), Vector3.new(-0.5, -2, 0), rgb(38, 66, 130) },
	{ Vector3.new(0.95, 2, 0.95), Vector3.new(0.5, -2, 0), rgb(38, 66, 130) },
}

local function preview(f: Frame, thumb: Frame, sets: { string })
	local vp = Ui.new("ViewportFrame", { Name = "Preview", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 2, Ambient = rgb(200, 205, 215), LightColor = rgb(255, 246, 230), LightDirection = Vector3.new(-0.5, -1, 0.7), Parent = thumb })
	local cam = Ui.new("Camera", { FieldOfView = 32, CFrame = CFrame.lookAt(Vector3.new(5, 5, -24), Vector3.new(0, 1.1, 0)), Parent = vp })
	vp.CurrentCamera = cam
	for _, d in DUMMY do
		Ui.new("Part", { Anchored = true, Size = d[1], Position = d[2], Color = d[3], Material = Enum.Material.SmoothPlastic, Parent = vp })
	end
	local arts = {}
	for i, id in sets do
		arts[i] = EffectShow.build(id, vp, true)
	end
	table.insert(previews, { arts = arts, now = 0, vp = vp, card = f })
end

local nextFrame = 0
RunService.PreRender:Connect(function()
	local t = os.clock()
	if #previews == 0 or not frame.Visible or t < nextFrame then
		return
	end
	nextFrame = t + 1 / 30
	local top, bottom = scroll.AbsolutePosition.Y, scroll.AbsolutePosition.Y + scroll.AbsoluteSize.Y
	for _, p in previews do
		local y = p.vp.AbsolutePosition.Y
		if y < bottom and y + p.vp.AbsoluteSize.Y > top then -- only the cards on screen move
			local now = math.floor(t / 2.4) % #p.arts + 1
			if now ~= p.now then
				if p.arts[p.now] then
					p.arts[p.now].hide()
				end
				p.now = now
			end
			-- the wings are on the back, so the diver turns slowly
			p.arts[now].step(t, CFrame.Angles(0, t * 0.5, 0), 1)
			for i, d in DUMMY do
				local part = p.vp:GetChildren()[i + 1]
				if part and part:IsA("BasePart") then
					part.CFrame = CFrame.Angles(0, t * 0.5, 0) * CFrame.new(d[2])
				end
			end
		end
	end
end)

-- the strip shown while you try one on
local tryBar = Ui.panel({ Name = "TryBar", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -110), Size = UDim2.fromOffset(430, 62), Visible = false, Parent = gui }, rgb(255, 186, 70))
local tryText = Ui.label({ Position = UDim2.fromOffset(16, 12), Size = UDim2.new(1, -214, 1, -24), Text = "", TextXAlignment = Enum.TextXAlignment.Left, Parent = tryBar })
local trySet: string? = nil
local tryEnds = 0
local tryGet = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -62, 0.5, 0), Size = UDim2.fromOffset(130, 42), Text = "Get it", Parent = tryBar }, T.CASH, function()
	if trySet then
		Store.request("StorePrompt", "pass", EffectSets.passKey(trySet))
	end
end)
Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -10, 0.5, 0), Size = UDim2.fromOffset(44, 42), Text = "X", Parent = tryBar }, T.RED, function()
	EffectShow.stopTry()
end)

local function tryOn(id: string)
	win.close()
	EffectShow.try(id, EffectSets.TRY_SECONDS, function()
		if trySet == id then
			trySet = nil
			tryBar.Visible = false
		end
	end)
	trySet = id
	tryEnds = os.clock() + EffectSets.TRY_SECONDS
	local item = S.Passes[EffectSets.passKey(id)]
	tryGet.Text = if item.id == 0 then "SOON" else ROBUX .. " " .. item.price
	tryBar.Visible = true
	Ui.pop(tryBar)
end
task.spawn(function()
	while true do
		if trySet then
			tryText.Text = EffectSets.Defs[trySet].name .. "  " .. math.max(0, math.ceil(tryEnds - os.clock())) .. "s"
		end
		task.wait(0.25)
	end
end)

local function effectCard(order: number, key: string)
	local item = S.Passes[key]
	local id = EffectSets.fromPass(key) -- nil = the vault with every set
	local color = LOOK[key].color
	local f = Ui.card({ LayoutOrder = order, Parent = scroll }, color)
	local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 178), Parent = f })
	Ui.glow(thumb, color)
	preview(f, thumb, if id then { id } else EffectSets.Order)
	if not id then
		Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(76, 24), Parent = f }, "ALL 10", T.RED)
	end
	Ui.label({ Position = UDim2.fromOffset(8, 178), Size = UDim2.new(1, -16, 0, 28), Text = item.name, Parent = f })
	local desc = Ui.label({ Position = UDim2.fromOffset(10, 207), Size = UDim2.new(1, -20, 0, 22), Text = item.desc, TextColor3 = T.SAND, StrokeThickness = 1.5, Parent = f })
	Ui.new("UITextSizeConstraint", { MaxTextSize = 17, Parent = desc })
	local wide = if id then 0.58 else 1
	local b = Ui.button({ AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 10, 1, -10), Size = UDim2.new(wide, if id then -14 else -20, 0, 44), Text = "", Parent = f }, T.CASH, function()
		local st = Store.state
		if id and st and EffectSets.owned(st.passes, id) then
			EffectShow.stopTry()
			Store.request("Effect", if st.effect == id then "none" else id)
		elseif not owns(key) then
			Store.request("StorePrompt", "pass", key)
		end
	end)
	if id then
		Ui.button({ AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -10, 1, -10), Size = UDim2.new(0.42, -14, 0, 44), Text = "Try it", Parent = f }, T.SKY, function()
			tryOn(id)
		end)
	end
	cards[key] = { button = b, kind = "effect", card = f }
end

local function refreshEffect(key: string, c)
	local id = EffectSets.fromPass(key)
	local item = S.Passes[key]
	local st = Store.state
	local owned = if id then st ~= nil and EffectSets.owned(st.passes, id) else owns(key)
	if owned and id then
		local worn = st.effect == id
		c.button.Text = if worn then "Take off" else "Wear"
		Ui.tint(c.button, if worn then T.CORAL else T.GREEN)
	elseif owned then
		c.button.Text = "OWNED"
		Ui.tint(c.button, T.GREEN:Lerp(T.GREY, 0.35))
	else
		c.button.Text = (if item.id == 0 then "SOON  " else "") .. ROBUX .. " " .. item.price
		Ui.tint(c.button, if item.id == 0 then T.GREY else T.CASH)
	end
	c.card.Border.Color = if owned then T.GREEN else LOOK[key].color
end

local function refreshCards()
	for key, c in cards do
		if c.kind == "effect" then
			refreshEffect(key, c)
			continue
		end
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
	grid.CellSize = if tab == "effects" then UDim2.fromOffset(252, 294) else UDim2.fromOffset(196, 262)
	scroll.CanvasPosition = Vector2.zero
	if tab == "effects" then
		for i, key in S.EffectOrder do
			effectCard(i, key)
		end
	elseif tab == "passes" then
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
	{ "effects", "✨", "Effects", rgb(190, 120, 255) },
	{ "passes", "⭐", "Passes", rgb(255, 186, 70) },
	{ "extras", Ui.SHELL, "Shells & Fun", T.SHELL },
}, function(id)
	tab = id
	build()
end)

function PassShop.open(focusKey: string?)
	Panels.close()
	if PassShop.closeEmotes then
		PassShop.closeEmotes()
	end
	tab = if not focusKey or table.find(S.EffectOrder, focusKey) then "effects" elseif S.Products[focusKey] then "extras" else "passes"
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
	if frame.Visible and sig ~= ownedSig and tab ~= "effects" then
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

-- Seashell Shower: shells tumble down the screen for everyone
local function shellRain()
	local rng = Random.new()
	for _ = 1, 34 do
		local size = rng:NextInteger(34, 62)
		local shell = Ui.icon({
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.new(rng:NextNumber(0.03, 0.97), 0, 0, -80),
			Size = UDim2.fromOffset(size, size),
			Rotation = rng:NextNumber(-60, 60),
			ZIndex = 20,
			Parent = gui,
		}, Ui.SHELL)
		local secs = rng:NextNumber(1.6, 2.8)
		TweenService:Create(shell, TweenInfo.new(secs, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, rng:NextNumber(0, 1.6)), {
			Position = UDim2.new(shell.Position.X.Scale + rng:NextNumber(-0.06, 0.06), 0, 1, 90),
			Rotation = shell.Rotation + rng:NextNumber(-260, 260),
		}):Play()
		Debris:AddItem(shell, 5)
	end
end

Store.Remotes:WaitForChild("Fx").OnClientEvent:Connect(function(kind, pos, name)
	if kind == "fireworks" and typeof(pos) == "Vector3" then
		fireworks(pos, tostring(name))
	elseif kind == "parade" then
		Parade.play(tostring(name))
	elseif kind == "shellshower" then
		shellRain()
	end
end)

return PassShop
