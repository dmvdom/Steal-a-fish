-- The boat customizing window. Rivet, the penguin mechanic, opens it as "Rivet's Boat Garage" (his
-- prompts have Opens = "Rivet": the stand in Shell Square, Map/RivetStand, and his bench at every base,
-- Shopkeepers.server); the menu button "Locker" opens the same window as the "Captain's Locker".
--   Boat Parts, Outfits: shared/CaptainKit; each card shows the 3D piece, how far you are to unlocking
--     it, and a button to put it on or take it off (server: CaptainService)
--   Paint: Config.BoatSkins on your own boat; this is the only place that sells it (server: BoatService)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local BoatPaint = require(ReplicatedStorage.Shared.BoatPaint)
local CaptainKit = require(ReplicatedStorage.Shared.CaptainKit)
local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Panels = require(script.Parent.Panels)
local PassShop = require(script.Parent.PassShop)
local HatchPanel = require(script.Parent.HatchPanel)

local rgb = Color3.fromRGB
local T = Ui.T
local ON_C, WEAR_C, ACCENT = rgb(255, 170, 60), T.CASH, rgb(70, 190, 210)
local CASH_C, GEM_C, PAINT_C = rgb(110, 225, 140), rgb(60, 180, 255), rgb(255, 120, 130)

local gui = Ui.new("ScreenGui", { Name = "CaptainLocker", ResetOnSpawn = false, DisplayOrder = 6, Parent = Players.LocalPlayer:WaitForChild("PlayerGui") })
local win = Ui.window(gui, { name = "CaptainLocker", title = "Captain's Locker", subtitle = "Turn your boat into a sea monster", accent = ACCENT, glyph = "⛵", size = Vector2.new(820, 560) })

local tab = "boat"
local refresh: (any) -> ()
local tabs = Ui.tabs(win.body, { Size = UDim2.new(1, 0, 0, 50) }, {
	{ "boat", "⛵", "Boat Parts", ACCENT },
	{ "paint", "🎨", "Paint", PAINT_C },
	{ "outfit", "👑", "Outfits", rgb(200, 120, 255) },
}, function(id)
	tab = id
	if Store.state then
		refresh(Store.state)
	end
end)
local boost = Ui.label({ Position = UDim2.fromOffset(4, 58), Size = UDim2.new(1, -182, 0, 24), Text = "", TextColor3 = T.GOLD, Parent = win.body })

Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, 56), Size = UDim2.fromOffset(160, 30), Text = "⛵ Set Sail", Parent = win.body }, T.CASH, function()
	win.close()
	Store.request("Sail") -- into your boat, off the beach you're on
end)

local function scroller(): ScrollingFrame
	local s = Ui.scroll({ Position = UDim2.fromOffset(0, 92), Size = UDim2.new(1, 0, 1, -92), AutomaticCanvasSize = Enum.AutomaticSize.Y, CanvasSize = UDim2.new(), Parent = win.body })
	Ui.new("UIListLayout", { Padding = UDim.new(0, 8), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = s })
	return s
end
local lists = { boat = scroller(), paint = scroller(), outfit = scroller() }

local function grid(parent: Instance, order: number): Frame
	local g = Ui.new("Frame", { LayoutOrder = order, BackgroundTransparency = 1, Size = UDim2.new(1, -8, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, Parent = parent })
	Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(176, 214), CellPadding = UDim2.fromOffset(10, 10), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = g })
	return g
end

local function preview(id: string): Model?
	local view = ReplicatedStorage:FindFirstChild("CaptainKitView")
	local m = Instance.new("Model")
	for i, name in CaptainKit.models(id) do
		local tpl = view and view:FindFirstChild(name)
		if tpl then
			local c = tpl:Clone() :: Model
			c:PivotTo(CFrame.new((i - 1) * 3.4, 0, 0))
			c.Parent = m
		end
	end
	m.WorldPivot = CFrame.new() -- or it follows the meshes, which are turned round, and shows the back
	return if #m:GetChildren() > 0 then m else nil
end

local rows: { [string]: any } = {}
local function card(parent: Instance, order: number, id: string, accent: Color3)
	local item = CaptainKit.Items[id]
	local c = Ui.card({ LayoutOrder = order, Parent = parent }, accent)
	local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 104), Parent = c })
	Ui.glow(thumb, accent)
	local m = preview(id)
	local art: ViewportFrame? = nil
	if m then
		art = Ui.viewport({ Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = thumb }, m, { yaw = if item.slot == "Back" then 215 else 35, zoom = 1.75, lift = 0.35 })
	else
		Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(64, 64), ZIndex = 2, Parent = thumb }, if item.set then CaptainKit.Sets[item.set].glyph else "👑")
	end
	Ui.label({ Position = UDim2.fromOffset(6, 104), Size = UDim2.new(1, -12, 0, 24), Text = item.name, Parent = c })
	local sub = Ui.label({ Position = UDim2.fromOffset(6, 130), Size = UDim2.new(1, -12, 0, 18), Text = "", TextColor3 = T.SAND, StrokeThickness = 1.5, Parent = c })
	local bar = Ui.new("Frame", { Position = UDim2.fromOffset(12, 164), Size = UDim2.new(1, -24, 0, 34), BackgroundColor3 = rgb(28, 30, 52), Parent = c })
	Ui.corner(10).Parent = bar
	local fill = Ui.new("Frame", { Size = UDim2.fromScale(0, 1), BackgroundColor3 = accent, Parent = bar })
	Ui.corner(10).Parent = fill
	local count = Ui.label({ Size = UDim2.new(1, -8, 0.7, 0), Position = UDim2.new(0, 4, 0.15, 0), Text = "", ZIndex = 3, Parent = bar })
	local btn = Ui.button({ Position = UDim2.fromOffset(10, 156), Size = UDim2.new(1, -20, 0, 46), Text = "", Parent = c }, WEAR_C, function()
		local kit = Store.state and Store.state.kit or {}
		Store.request("Captain", if kit[item.slot] == id then "off" else "wear", id)
	end)
	rows[id] = { art = art, sub = sub, bar = bar, fill = fill, count = count, btn = btn }
end

---------------------------------------------------------------------------
-- Paint: the boat you sail right now in every colour
---------------------------------------------------------------------------
local paintRows: { any } = {}
local paintedTier: number? = nil -- the boat the previews show

local function boatPreview(row, tier: number)
	if row.art then
		row.art:Destroy()
		row.art = nil
	end
	local view = ReplicatedStorage:FindFirstChild("BoatKitView")
	local def = Config.Boats.Tiers[tier] or Config.Boats.Tiers[1]
	local tpl = view and view:FindFirstChild(def.id)
	if not tpl then
		row.art = Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(64, 64), ZIndex = 2, Parent = row.thumb }, "⛵")
		return
	end
	local boat = tpl:Clone() :: Model
	BoatPaint.apply(boat, row.id)
	row.art = Ui.viewport({ Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = row.thumb }, boat, { yaw = 40, zoom = 1.45, lift = 0.4 })
end

local function owns(state, row): boolean
	return row.default or (state.boatSkinsOwned and state.boatSkinsOwned[row.id]) or (row.pass and state.passes and state.passes[row.pass]) or false
end

local function paintCard(parent: Instance, order: number, id: string)
	local def = Config.BoatSkins.Defs[id]
	local accent = (def.Hull or rgb(255, 122, 112)):Lerp(T.CREAM, 0.2)
	local c = Ui.card({ LayoutOrder = order, Parent = parent }, accent)
	local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 104), Parent = c })
	Ui.glow(thumb, accent)
	Ui.label({ Position = UDim2.fromOffset(6, 104), Size = UDim2.new(1, -12, 0, 24), Text = def.name, Parent = c })
	local sub = Ui.label({ Position = UDim2.fromOffset(6, 130), Size = UDim2.new(1, -12, 0, 18), Text = "", TextColor3 = T.SAND, StrokeThickness = 1.5, Parent = c })
	if def.pass then
		Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(60, 22), Parent = c }, "PASS", T.SHELL)
	end
	local row = {
		id = id,
		price = def.price,
		pass = def.pass,
		default = id == Config.BoatSkins.DEFAULT,
		thumb = thumb,
		info = sub,
		sub = if def.pass then Config.Store.Passes[def.pass].name .. " pass" elseif def.price then "Fits every boat" else (def.desc or ""),
		art = nil :: any,
		btn = nil :: any,
	}
	row.btn = Ui.button({ Position = UDim2.fromOffset(10, 156), Size = UDim2.new(1, -20, 0, 46), Text = "", Parent = c }, CASH_C, function()
		local st = Store.state
		if not st then
			return
		elseif owns(st, row) then
			Store.request("BoatSkin", "equip", id)
		elseif row.price then
			Store.request("BoatSkin", "buy", id)
		elseif row.pass then
			Store.request("StorePrompt", "pass", row.pass)
		end
	end)
	table.insert(paintRows, row)
end

local function refreshPaint(state)
	local tier = state.boatTier or 1
	local repaint = tier ~= paintedTier
	paintedTier = tier
	for _, row in paintRows do
		if repaint then
			boatPreview(row, tier)
		end
		local owned = owns(state, row)
		local on = (state.boatSkin or Config.BoatSkins.DEFAULT) == row.id
		local text, color, active
		if on then
			text, color, active = "On your boat", CASH_C, true
		elseif owned then
			text, color, active = "Put on", CASH_C, true
		elseif row.price then
			local gems = row.price.gems
			text = if gems then Ui.SHELL .. " " .. gems else Format.cash(row.price.cash)
			color = if gems then GEM_C else CASH_C
			active = if gems then (state.gems or 0) >= gems else (state.cash or 0) >= row.price.cash
		else
			text, color, active = "Get Pass", GEM_C, true
		end
		row.btn.Text = text
		Ui.tint(row.btn, if active then color else T.GREY)
		row.info.Text = if owned and not on and not row.default then "Owned" else row.sub
	end
end

local built = false
local function build()
	built = true
	Ui.section({ LayoutOrder = 1, Parent = lists.paint }, "🎨", "BOAT PAINT  -  looks only, fits every boat you unlock", PAINT_C)
	local pg = grid(lists.paint, 2)
	for n, id in Config.BoatSkins.Order do
		paintCard(pg, n, id)
	end
	for i, set in CaptainKit.SetOrder do
		local def = CaptainKit.Sets[set]
		local col = rgb(def.color[1], def.color[2], def.color[3])
		Ui.section({ LayoutOrder = i * 10, Parent = lists.boat }, def.glyph, string.format("%s  -  all 4: %s", string.upper(def.name), CaptainKit.boostText(def.bonus)), col)
		local g = grid(lists.boat, i * 10 + 1)
		for n, id in CaptainKit.BoatOrder do
			if CaptainKit.Items[id].set == set then
				card(g, n, id, col)
			end
		end
	end
	for i, slot in CaptainKit.OutfitSlots do
		Ui.section({ LayoutOrder = i * 10, Parent = lists.outfit }, if slot == "Hat" then "👑" else "🐢", if slot == "Hat" then "HATS" else "BACK PIECES", rgb(200, 120, 255))
		local g = grid(lists.outfit, i * 10 + 1)
		for n, id in CaptainKit.OutfitOrder do
			if CaptainKit.Items[id].slot == slot then
				card(g, n, id, rgb(200, 140, 255))
			end
		end
	end
end

refresh = function(state)
	tabs.set(tab)
	for name, list in lists do
		list.Visible = name == tab
	end
	local kit, stats, got = state.kit or {}, state.kitStats or {}, state.kitGot or {}
	local text = CaptainKit.boostText(CaptainKit.boosts(kit))
	if tab == "paint" then
		refreshPaint(state)
	end
	boost.Text = if tab == "outfit" then "Outfits are just for looks" elseif tab == "paint" then "Your " .. (Config.Boats.Tiers[state.boatTier or 1] or Config.Boats.Tiers[1]).name .. " in every colour" elseif text == "" then "Put parts on to boost your boat" else "Your boat: " .. text
	for id, r in rows do
		local item = CaptainKit.Items[id]
		local have, need = stats[item.need[1]] or 0, item.need[2]
		local open = got[id] or have >= need
		r.btn.Visible = open
		r.bar.Visible = not open
		if r.art then
			r.art.ImageColor3 = if open then Color3.new(1, 1, 1) else rgb(30, 50, 70)
		end
		if open then
			local on = kit[item.slot] == id
			r.btn.Text = if on then "Take off" else "Put on"
			Ui.tint(r.btn, if on then ON_C else WEAR_C)
			local crowned = item.slot == "Hat" and Players.LocalPlayer.Character and Players.LocalPlayer.Character:FindFirstChild("ThiefHat")
			r.sub.Text = if on and crowned then "Under your crown" elseif on then "On now" elseif item.set then CaptainKit.boostText(CaptainKit.Sets[item.set].part) else "Unlocked"
		else
			r.sub.Text = CaptainKit.needText(id)
			r.fill.Size = UDim2.fromScale(math.clamp(have / need, 0, 1), 1)
			r.count.Text = have .. " / " .. need
		end
	end
end

Store.onChanged(function(state)
	if win.isOpen() then
		refresh(state)
	end
end)

local rivetAt: BasePart? = nil -- the prompt of the Rivet you are talking to (walk away and it closes)

local function open(rivet: BasePart?)
	Panels.close()
	PassShop.close()
	PassShop.closeEmotes()
	HatchPanel.close()
	if not built then
		build() -- the 3D previews are only made once someone looks
	end
	rivetAt = rivet
	win.title.Text = if rivet then "Rivet's Boat Garage" else "Captain's Locker"
	win.subtitle.Text = if rivet then "Bolt it on, paint it up, set sail!" else "Turn your boat into a sea monster"
	win.setArt(if rivet then Ui.icon({}, "🔧") else nil)
	win.open()
	if Store.state then
		refresh(Store.state)
	end
end

Ui.menuIcon(Hud.addMenuButton("Locker", "Locker", ACCENT, function()
	if win.isOpen() then
		win.close()
	else
		open()
	end
end), "⛵")
-- the other menus share the middle of the screen
for name, b in Hud.menuButtons do
	if name ~= "Locker" then
		b.Activated:Connect(win.close)
	end
end
-- so do the windows that open from prompts out in the world
local OPENS = { BigTankPrompt = true, SellPrompt = true, DecorShopPrompt = true, TankPrompt = true, UpgradePrompt = true }
game:GetService("ProximityPromptService").PromptTriggered:Connect(function(prompt)
	local opens = prompt:GetAttribute("Opens")
	if opens == "Rivet" then
		tab = "boat"
		open(prompt.Parent :: BasePart)
	elseif win.isOpen() and (OPENS[prompt.Name] or opens) then
		win.close()
	end
end)

task.spawn(function()
	while true do
		task.wait(0.5)
		if rivetAt and win.isOpen() then
			local character = Players.LocalPlayer.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if not rivetAt.Parent or (root and (root.Position - rivetAt.Position).Magnitude > 24) then
				win.close()
			end
		end
	end
end)

return {}
