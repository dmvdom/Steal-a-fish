-- Menu panels: My Fish (equip / sell), Shop (treadmill, tanks, potions) and the Fish Index.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local TankTiers = require(Shared.TankTiers)
local Format = require(Shared.Format)
local FishBuilder = require(Shared.FishBuilder)
local Decor = require(Shared.Decor)
local TankSkins = require(Shared.TankSkins)
local ClamBuilder = require(Shared.ClamBuilder)
local FishPerks = require(Shared.FishPerks)
local Trails = require(Shared.Trails)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)

local Panels = {}

local gui = Ui.new("ScreenGui", {
	Name = "Panels",
	ResetOnSpawn = false,
	DisplayOrder = 5,
	Parent = Players.LocalPlayer:WaitForChild("PlayerGui"),
})

local openName: string? = nil
local panels: { [string]: { frame: Frame, win: any, refresh: (any) -> () } } = {}
local T = Ui.T

-- A menu window in the shared style (header banner + icon medallion, fitted to the screen).
-- Returns the frame, the content area and the title label. `glyph` is the header icon.
local function makePanel(name: string, title: string, color: Color3, glyph: string?, size: Vector2?)
	local win = Ui.window(gui, { name = name, title = title, accent = color, glyph = glyph or "", size = size or Vector2.new(820, 548), onClose = function()
		Panels.close()
	end })
	panels[name] = { frame = win.frame, win = win, refresh = function() end }
	return win.frame, win.body, win.title, win
end

function Panels.close()
	if openName then
		panels[openName].win.close()
		openName = nil
	end
end

function Panels.toggle(name: string)
	local wasOpen = openName == name
	Panels.close()
	if not wasOpen then
		openName = name
		local p = panels[name]
		p.win.open()
		if Store.state then
			p.refresh(Store.state)
		end
	end
end

-- A 3D thumbnail of a fish (Blender box-mob or voxel), turned to show its best side.
local function fishModel(fishName: string, mutation: string?): (Model, number)
	local m = FishBuilder.build(fishName, mutation or "Normal")
	local yaw = 115
	if m:GetAttribute("TopView") then
		return m, 20
	end
	-- voxel front sprites are mirrored, so they turn round; Blender models already face the camera
	local faceOn = m:GetAttribute("FaceOn")
	if faceOn and m:GetAttribute("Mesh") then
		yaw = 0
	elseif faceOn then
		yaw = 180
	end
	return m, yaw
end

local function fishViewport(props: { [string]: any }, fishName: string, mutation: string?, silhouette: boolean?): ViewportFrame
	local m, yaw = fishModel(fishName, mutation)
	local pitch = if m:GetAttribute("TopView") then -65 else 0
	return Ui.viewport(props, m, { yaw = yaw, pitch = pitch, zoom = 1.75, lift = 0.15, silhouette = silhouette })
end

-- Perk / tank-theme pills on a fish card (Shared/FishPerks). `bottom` = y of the lowest pill.
local function perkPills(card: Instance, spec, bottom: number, width: UDim)
	local lines = {}
	local perk = FishPerks.label(spec)
	if perk then
		table.insert(lines, { perk, Color3.fromRGB(255, 220, 90) })
	end
	local theme = FishPerks.themeLabel(spec)
	if theme then
		table.insert(lines, { theme, Color3.fromRGB(150, 230, 255) })
	end
	for i, line in lines do
		local y = bottom - (#lines - i) * 22
		local pill = Ui.new("TextLabel", {
			Name = "PerkPill",
			Position = UDim2.new(0, 6, 0, y),
			Size = UDim2.new(width.Scale, width.Offset, 0, 20),
			BackgroundColor3 = Color3.fromRGB(15, 25, 45),
			BackgroundTransparency = 0.2,
			Font = Enum.Font.FredokaOne,
			Text = line[1],
			TextColor3 = line[2],
			TextScaled = true,
			ZIndex = 6,
			Parent = card,
		})
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = pill })
		Ui.new("UIPadding", { PaddingLeft = UDim.new(0, 6), PaddingRight = UDim.new(0, 6), PaddingTop = UDim.new(0, 2), PaddingBottom = UDim.new(0, 2), Parent = pill })
	end
end

local function clear(scroll: Instance)
	for _, c in scroll:GetChildren() do
		if not c:IsA("UIGridLayout") and not c:IsA("UIListLayout") and not c:IsA("UIPadding") then
			c:Destroy()
		end
	end
end

local RARITY_GLYPH = { Common = "C", Uncommon = "U", Rare = "R", Epic = "E", Legendary = "L", Mythic = "M", Secret = "S" }

---------------------------------------------------------------------------
-- My Fish: Big Tank + Inventory tabs (move / equip / sell, upgrades, bulk sell)
---------------------------------------------------------------------------
local fishTab = "tank"
do
	local _, body, header, win = makePanel("Fish", "Big Tank", Color3.fromRGB(70, 160, 235), "🐠")
	local render: (any) -> ()
	local function pick(id: string)
		fishTab = id
		if Store.state then
			render(Store.state)
		end
	end
	local tabs = Ui.tabs(body, { Size = UDim2.new(1, 0, 0, 50) }, {
		{ "tank", "🐠", "Big Tank", T.SKY },
		{ "inv", "🎒", "Inventory", T.ORANGE },
	}, pick)

	-- toolbar: earnings chips on the left, actions on the right
	local bar = Ui.well({ Position = UDim2.fromOffset(0, 60), Size = UDim2.new(1, 0, 0, 56), Parent = body })
	local earnChip, earnText = Ui.chip({ Position = UDim2.fromOffset(10, 11), Size = UDim2.fromOffset(150, 34), Parent = bar }, "💵", "", T.CASH)
	local followChip, followText = Ui.chip({ Position = UDim2.fromOffset(168, 11), Size = UDim2.fromOffset(150, 34), Parent = bar }, "⭐", "", T.GOLD)
	local actions = Ui.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -8, 0, 8), Size = UDim2.new(1, -340, 0, 40), Parent = bar })
	Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Right, Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = actions })
	-- fish tank theme on/off (only shown when a theme fish is in the Big Tank)
	local themeBtn = Ui.button({ LayoutOrder = 0, Size = UDim2.fromOffset(130, 40), Text = "Theme: On", Visible = false, Parent = actions }, T.SKY, function()
		if Store.state then
			Store.request("TankSkin", "fishTheme", not Store.state.fishTheme)
		end
	end)
	local sellInv = Ui.button({ LayoutOrder = 1, Size = UDim2.fromOffset(120, 40), Text = "Sell all", Parent = actions }, T.RED, function()
		Store.request("SellInventory")
	end)
	-- two-tap confirm: the first tap asks, a second tap within 3 s does it
	local function confirmTap(btn: TextButton, needs: boolean, ask: string, act: () -> ())
		if not needs or btn:GetAttribute("Armed") then
			act()
			return
		end
		local old = btn.Text
		btn:SetAttribute("Armed", true)
		btn.Text = ask
		task.delay(3, function()
			if btn.Parent and btn:GetAttribute("Armed") then
				btn:SetAttribute("Armed", nil)
				btn.Text = old
			end
		end)
	end
	-- "Sell below <rarity>": the small button cycles the rarity, the big one sells (locked and followed fish are kept)
	local BELOW = { "Uncommon", "Rare", "Epic", "Legendary" }
	local belowIdx = 2
	local confirmIdx = Config.rarityIndex(Config.SELL_CONFIRM_RARITY)
	local sellBelow: TextButton
	local function belowText()
		sellBelow.Text = "Sell below " .. BELOW[belowIdx]
		sellBelow:SetAttribute("Armed", nil)
	end
	sellBelow = Ui.button({ LayoutOrder = 2, Size = UDim2.fromOffset(170, 40), Text = "", Parent = actions }, T.ORANGE, function()
		local r = BELOW[belowIdx]
		-- selling below Legendary would sell Epics: ask first
		confirmTap(sellBelow, Config.rarityIndex(r) - 1 >= confirmIdx, "Sell Epics too? Tap again", function()
			Store.request("SellBelow", r)
			belowText()
		end)
	end)
	Ui.button({ LayoutOrder = 2, Size = UDim2.fromOffset(40, 40), Text = "▼", Parent = actions }, T.ORANGE, function()
		belowIdx = belowIdx % #BELOW + 1
		belowText()
	end)
	belowText()
	local upgrade = Ui.button({ LayoutOrder = 3, Size = UDim2.fromOffset(196, 40), Text = "", Parent = actions }, T.CASH, function()
		Store.request("Upgrade", fishTab)
	end)

	-- the grid sits in a darker well; the empty state shows in the same well
	local well = Ui.well({ Position = UDim2.fromOffset(0, 126), Size = UDim2.new(1, 0, 1, -126), Parent = body })
	local scroll = Ui.scroll({ Size = UDim2.fromScale(1, 1), Parent = well })
	Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(170, 240), CellPadding = UDim2.fromOffset(10, 10), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = scroll })
	local emptyHolder = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Visible = false, Parent = well })
	local emptyTank = Ui.empty(emptyHolder, Ui.viewport({}, ClamBuilder.build("Common"), { yaw = 25, zoom = 1.6, lift = 0.3 }), "Your Big Tank is empty", "Hatch eggs at your base to fill it")
	local emptyInv = Ui.empty(emptyHolder, "🎒", "Nothing in your Inventory", "Fish you move here wait for a spot")
	local headerFish = "" -- which fish the header medallion shows

	local builtSig = ""
	local cardRefs: { any } = {}

	render = function(state)
		local fish = state.fish or {}
		local nTank, nInv = 0, 0
		local ids = {}
		for id, f in fish do
			if f.where == "tank" then
				nTank += 1
			else
				nInv += 1
			end
			if f.where == fishTab then
				table.insert(ids, id)
			end
		end
		table.sort(ids, function(a, b)
			if fish[a].income ~= fish[b].income then
				return fish[a].income > fish[b].income
			end
			return a < b
		end)
		tabs.set(fishTab)
		tabs.text("tank", string.format("Big Tank  %d/%d", nTank, state.bigTankCap or 0))
		tabs.text("inv", string.format("Inventory  %d/%d", nInv, state.invCap or 0))
		sellInv.Visible = fishTab == "inv"
		local tankSpecs = {}
		for _, f in fish do
			local spec = f.where == "tank" and Config.FishByName[f.name]
			if spec then
				table.insert(tankSpecs, spec)
			end
		end
		local themeId = FishPerks.themeOf(tankSpecs)
		themeBtn.Visible = fishTab == "tank" and themeId ~= nil
		if themeId then
			themeBtn.Text = if state.fishTheme then "🎨 Theme: On" else "🎨 Theme: Off"
			Ui.tint(themeBtn, if state.fishTheme then T.SKY else T.GREY)
		end
		local cost = if fishTab == "tank" then state.bigTankCost else state.invCost
		local level = if fishTab == "tank" then state.bigTankLevel else state.invLevel
		if cost then
			upgrade.Text = string.format("Lv%d  +%d slots  %s", level or 1, if fishTab == "tank" then 3 else 5, Format.cash(cost))
			Ui.tint(upgrade, if state.cash >= cost then T.CASH else T.GREY)
		else
			upgrade.Text = "MAX LEVEL"
			Ui.tint(upgrade, T.GREY)
		end
		earnText.Text = Format.cash(state.income) .. "/s"
		followText.Text = "Following " .. #state.equipped .. "/" .. Config.MAX_EQUIPPED
		earnChip.Visible = fishTab == "tank"
		followChip.Position = UDim2.fromOffset(if fishTab == "tank" then 168 else 10, 11)
		if fishTab == "tank" then
			header.Text = "Big Tank"
			win.subtitle.Text = "Fish in here earn cash for you"
		else
			header.Text = "Inventory"
			win.subtitle.Text = "Fish kept aside - they don't earn cash"
		end
		-- header art: your best fish on this tab (or the tab icon)
		local best = ids[1] and fish[ids[1]]
		local want = if best then best.name .. "|" .. tostring(best.mutation) else fishTab
		if want ~= headerFish then
			headerFish = want
			win.setArt(if best then fishViewport({}, best.name, best.mutation) else nil)
			win.medal:FindFirstChildWhichIsA("TextLabel").Text = if fishTab == "tank" then "🐠" else "🎒"
		end

		emptyHolder.Visible = #ids == 0
		emptyTank.Visible = fishTab == "tank"
		emptyInv.Visible = fishTab == "inv"

		-- rebuild the cards only when the fish (or which are followed) change: cash ticks every
		-- second and rebuilding the 3D thumbnails each time would flicker
		local sig = fishTab
		for _, id in ids do
			sig ..= "|" .. id .. (if table.find(state.equipped, id) then "*" else "") .. (if fish[id].locked then "L" else "")
		end
		if sig ~= builtSig then
			builtSig = sig
			clear(scroll)
			table.clear(cardRefs)
			for order, id in ids do
				local entry = fish[id]
				local spec = Config.FishByName[entry.name]
				if not spec then
					continue
				end
				local color = Config.Rarities[spec.rarity].color
				local equipped = table.find(state.equipped, id) ~= nil
				local card = Ui.card({ LayoutOrder = order, Parent = scroll }, if equipped then T.GREEN else color)
				local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 120), Parent = card })
				Ui.glow(thumb, color)
				fishViewport({ Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = thumb }, entry.name, entry.mutation)
				Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(76, 22), Parent = card }, string.upper(spec.rarity), color)
				if entry.mutation ~= "Normal" then
					local mc = Color3.fromRGB(230, 230, 230)
					for _, m in Config.Mutations do
						if m.name == entry.mutation then
							mc = m.color
						end
					end
					Ui.tag({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -6, 0, 6), Size = UDim2.fromOffset(70, 22), Parent = card }, entry.mutation, mc)
				end
				if equipped then
					local star = Ui.new("Frame", { AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -6, 0, 118), Size = UDim2.fromOffset(30, 30), BackgroundColor3 = T.GOLD, ZIndex = 4, Parent = card })
					Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = star })
					Ui.stroke(2).Parent = star
					Ui.icon({ Size = UDim2.fromScale(0.8, 0.8), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), ZIndex = 5, Parent = star }, "⭐")
				end
				perkPills(card, spec, 94, UDim.new(1, -46))
				Ui.label({ Position = UDim2.fromOffset(8, 120), Size = UDim2.new(1, -16, 0, 24), Text = entry.name, TextColor3 = color:Lerp(T.CREAM, 0.25), Parent = card })
				local inTank = fishTab == "tank"
				local chip = Ui.chip({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 146), Size = UDim2.fromOffset(120, 24), Parent = card }, "💵", Format.cash(entry.income) .. "/s", if inTank then T.CASH else T.GREY:Lerp(T.CREAM, 0.4))
				if not inTank then
					chip.BackgroundTransparency = 0.5
				end
				Ui.button({ Position = UDim2.fromOffset(8, 176), Size = UDim2.new(1, -16, 0, 26), Text = if inTank then "To Inventory" else "To Big Tank" }, if inTank then T.ORANGE else T.SKY, function()
					Store.request("MoveFish", id)
				end).Parent = card
				Ui.button({ Position = UDim2.fromOffset(8, 206), Size = UDim2.new(0.5, -11, 0, 26), Text = if equipped then "Unequip" else "Equip" }, if equipped then T.GREY else T.PURPLE, function()
					Store.request("Equip", id)
				end).Parent = card
				-- lock toggle: locked fish can't be sold (the server checks too)
				Ui.button({ Position = UDim2.fromOffset(6, 32), Size = UDim2.fromOffset(30, 30), Text = if entry.locked then "🔒" else "🔓", ZIndex = 4 }, if entry.locked then T.GOLD else T.GREY, function()
					Store.request("LockFish", id)
				end).Parent = card
				local sellBtn: TextButton
				sellBtn = Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -8, 0, 206), Size = UDim2.new(0.5, -11, 0, 26), Text = if entry.locked then "Locked" else "Sell " .. Format.cash(entry.sell) }, if entry.locked then T.GREY else T.RED, function()
					if entry.locked then
						return
					end
					confirmTap(sellBtn, Config.rarityIndex(spec.rarity) >= confirmIdx, "Sure?", function()
						Store.request("Sell", id)
					end)
				end)
				sellBtn.Parent = card
			end
		end
	end
	panels.Fish.refresh = render
end

-- Opens the fish menu on a tab ("tank" or "inv").
function Panels.openFish(tab: string)
	fishTab = tab
	if openName ~= "Fish" then
		Panels.toggle("Fish")
	elseif Store.state then
		panels.Fish.refresh(Store.state)
	end
end

---------------------------------------------------------------------------
-- Shop
---------------------------------------------------------------------------
local shopTab = "main" -- "main" (upgrades, potions) | "decor" (Decor Shop)
do
	local _, body, _, win = makePanel("Shop", "Shop", Color3.fromRGB(190, 110, 230), "🛒")
	local refreshAll: (any) -> ()
	local MAIN_C, DECOR_C = Color3.fromRGB(80, 205, 195), Color3.fromRGB(255, 150, 60) -- sea glass, sunset orange
	local tabs = Ui.tabs(body, { Size = UDim2.new(1, 0, 0, 50) }, {
		{ "main", "🔧", "Upgrades", MAIN_C },
		{ "decor", "🎨", "Decor", DECOR_C },
	}, function(id)
		shopTab = id
		if Store.state then
			refreshAll(Store.state)
		end
	end)
	local well = Ui.well({ Position = UDim2.fromOffset(0, 60), Size = UDim2.new(1, 0, 1, -60), Parent = body })
	local scroll = Ui.scroll({ Size = UDim2.fromScale(1, 1), Parent = well })
	Ui.new("UIListLayout", { Padding = UDim.new(0, 8), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = scroll })
	local decorScroll = Ui.scroll({ Size = UDim2.fromScale(1, 1), Visible = false, Parent = well })
	Ui.new("UIListLayout", { Padding = UDim.new(0, 8), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = decorScroll })

	-- one upgrade row: icon badge, title, description and a buy button
	local function row(order: number, glyph: string, accent: Color3, title: string, desc: string, buttonText: string, color: Color3, onClick: () -> ())
		local r = Ui.card({ LayoutOrder = order, Size = UDim2.new(1, -8, 0, 84), Parent = scroll }, accent)
		Ui.medal({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 12, 0.5, 0), Size = UDim2.fromOffset(60, 60), Parent = r }, glyph, accent)
		Ui.label({ Position = UDim2.fromOffset(86, 8), Size = UDim2.new(1, -300, 0, 30), Text = title, TextXAlignment = Enum.TextXAlignment.Left, Parent = r })
		local d = Ui.label({ Position = UDim2.fromOffset(86, 40), Size = UDim2.new(1, -300, 0, 36), Text = desc, TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, TextColor3 = T.SAND, StrokeThickness = 1.5, Parent = r })
		Ui.new("UITextSizeConstraint", { MaxTextSize = 18, Parent = d })
		Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -14, 0.5, 0), Size = UDim2.fromOffset(190, 52), Text = buttonText, Parent = r }, color, onClick)
	end
	local function header(order: number, glyph: string, text: string, color: Color3, parent: Instance?)
		Ui.section({ LayoutOrder = order, Parent = parent or scroll }, glyph, text, color)
	end
	local function buyColor(ok: boolean, color: Color3?): Color3
		return if ok then color or T.CASH else T.GREY
	end

	local mainSig = ""
	local refreshMain = function(state)
		-- rows are cheap but cash ticks every second: rebuild only when something on them changes
		local rows = {}
		local function add(...)
			table.insert(rows, table.pack(...))
		end
		local cash, gems = state.cash or 0, state.gems or 0
		local lvl = state.treadmill
		local tc = Config.treadmillCost(lvl)
		add(1, "⛵", T.SKY, "Boat Workshop  Lv " .. lvl, string.format("+%s > +%s Speed per step on the runway", Format.short(Config.treadmillGain(lvl)), Format.short(Config.treadmillGain(lvl + 1))), "Upgrade  " .. Format.cash(tc), buyColor(cash >= tc), "treadmill")
		if state.tanks < Config.MAX_TANKS then
			local c = Config.tankCost(state.tanks + 1)
			add(2, "🥚", T.SHELL, "Hatchery #" .. (state.tanks + 1), "Hatch more eggs at the same time", "Buy  " .. Format.cash(c), buyColor(cash >= c), "tank")
		else
			add(2, "🥚", T.SHELL, "Hatcheries", "All " .. Config.MAX_TANKS .. " hatcheries unlocked!", "MAXED", T.GREY, "")
		end
		if state.bigTankCost then
			add(3, "🐠", T.SKY, "Big Tank  Lv " .. state.bigTankLevel .. "  " .. TankTiers.list[TankTiers.of(state.bigTankLevel)].name, string.format("%d > %d fish slots (only tank fish earn cash)", state.bigTankCap, Config.bigTankCap(state.bigTankLevel + 1)), "Upgrade  " .. Format.cash(state.bigTankCost), buyColor(cash >= state.bigTankCost), "bigtank")
		else
			add(3, "🐠", T.SKY, "Big Tank", "Max level - " .. state.bigTankCap .. " fish slots", "MAXED", T.GREY, "")
		end
		if state.invCost then
			add(4, "🎒", T.ORANGE, "Inventory  Lv " .. state.invLevel, string.format("%d > %d slots for fish kept aside", state.invCap, Config.invCap(state.invLevel + 1) + (state.invBonus or 0)), "Upgrade  " .. Format.cash(state.invCost), buyColor(cash >= state.invCost), "inv")
		else
			add(4, "🎒", T.ORANGE, "Inventory", "Max level - " .. state.invCap .. " slots", "MAXED", T.GREY, "")
		end
		-- hatchery tier: deeper zones' eggs hatch at full speed
		local ht = state.hatchTier or 1
		local H = Config.Hatchery
		if ht < H.MAX_TIER then
			add(5, "⏱️", Color3.fromRGB(255, 150, 140), "Hatchery Tier " .. ht .. " > " .. (ht + 1), "Full-speed hatching for " .. table.concat(Config.zonesForTier(ht + 1, true), ", ") .. " eggs", "Upgrade  " .. Format.cash(H.Cost[ht + 1]), buyColor(cash >= H.Cost[ht + 1]), "hatchery")
		else
			add(5, "⏱️", Color3.fromRGB(255, 150, 140), "Hatchery Tier " .. ht, "Max tier: every zone's eggs hatch at full speed", "MAXED", T.GREY, "")
		end
		local r = state.rebirths or 0
		local unlock = ""
		for _, w in Config.Worlds do
			if w.rebirths == r + 1 then
				unlock = "  Unlocks " .. w.name .. "!"
			end
		end
		local rc = state.rebirthCost or Config.rebirthCost(r)
		add(11, "🔁", T.GOLD, "Rebirth " .. r .. " > " .. (r + 1), string.format("Reset cash, Speed and Workshop for x%.1f cash and x%.2f Speed gains.%s", Config.rebirthIncomeMult(r + 1), Config.rebirthSpeedMult(r + 1), unlock), "Rebirth  " .. Format.cash(rc), buyColor(cash >= rc, T.GOLD), "rebirth")
		for i, item in Config.GemShop do
			local left = state.potions[item.id] or 0
			local desc = item.desc .. (if left > 0 then "  (active " .. Format.time(left) .. ")" else "")
			add(20 + i, "🧪", T.PURPLE, item.name, desc, Ui.SHELL .. " " .. item.price, buyColor(gems >= item.price, T.SKY), "potion:" .. item.id)
		end
		for i, id in Trails.Order do
			local def = Trails.Defs[id]
			local owned = state.trailsOwned and state.trailsOwned[id]
			local worn = state.trail == id
			local btn = if worn then "Take off" elseif owned then "Wear" else Ui.SHELL .. " " .. def.gems
			local col = if worn then T.GREY elseif owned then T.GREEN else buyColor(gems >= def.gems, T.SKY)
			add(30 + i, def.glyph, T.SKY, def.name, if worn then "Wearing it now" else "A trail behind you as you swim", btn, col, (if worn then "trailoff:" else "trail:") .. id)
		end
		local sig = ""
		for _, a in rows do
			sig ..= a[4] .. a[5] .. a[6] .. tostring(a[7]) .. "|"
		end
		if sig == mainSig then
			return
		end
		mainSig = sig
		clear(scroll)
		header(0, "🔧", "BASE UPGRADES", MAIN_C)
		header(10, "🔁", "REBIRTH", T.GOLD)
		header(20, "🧪", "POTIONS  -  paid with Seashells you earn", T.PURPLE)
		header(30, "🫧", "SWIM TRAILS  -  any Seashells", T.SKY)
		for _, a in rows do
			local act = a[8]
			row(a[1], a[2], a[3], a[4], a[5], a[6], a[7], function()
				if act == "treadmill" then
					Store.request("UpgradeTreadmill")
				elseif act == "tank" then
					Store.request("BuyTank")
				elseif act == "bigtank" then
					Store.request("Upgrade", "tank")
				elseif act == "inv" then
					Store.request("Upgrade", "inv")
				elseif act == "hatchery" then
					Store.request("UpgradeHatchery")
				elseif act == "rebirth" then
					Store.request("Rebirth")
				elseif act:sub(1, 7) == "potion:" then
					Store.request("BuyPotion", act:sub(8))
				elseif act:sub(1, 6) == "trail:" then
					ReplicatedStorage.Remotes.Trails:FireServer("buy", act:sub(7))
				elseif act:sub(1, 9) == "trailoff:" then
					ReplicatedStorage.Remotes.Trails:FireServer("equip", "none")
				end
			end)
		end
	end

	---------------------------------------------------------------------------
	-- Decor tab: today's Featured cards (25% off, changes daily, same on every server), then
	-- every item, tank skins and boat skins. Cards are built once per day and only their texts
	-- change on refresh (cash ticks every second, so rebuilding the 3D previews would flicker).
	---------------------------------------------------------------------------
	local GEM_C, CASH_C = Color3.fromRGB(60, 180, 255), T.CASH
	local SKIN_C = Color3.fromRGB(255, 190, 60)
	local builtDay = -1
	local rows: { any } = {}
	local countdown: TextLabel? = nil

	local function today(): number
		return Config.decorDay(math.floor(workspace:GetServerTimeNow()))
	end

	local function grid(order: number): Frame
		local g = Ui.new("Frame", { LayoutOrder = order, BackgroundTransparency = 1, Size = UDim2.new(1, -8, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, Parent = decorScroll })
		Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(170, 222), CellPadding = UDim2.fromOffset(10, 10), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = g })
		return g
	end

	-- a shop card: picture area (filled by `art`), name, a sub line and the buy button
	local function shopCard(parent: Instance, order: number, accent: Color3, title: string, art: (Frame) -> ()): (Frame, TextLabel, TextButton)
		local card = Ui.card({ LayoutOrder = order, Parent = parent }, accent)
		local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 112), Parent = card })
		Ui.glow(thumb, accent)
		art(thumb)
		Ui.label({ Position = UDim2.fromOffset(8, 112), Size = UDim2.new(1, -16, 0, 24), Text = title, Parent = card })
		local sub = Ui.label({ Position = UDim2.fromOffset(8, 138), Size = UDim2.new(1, -16, 0, 18), Text = "", TextColor3 = T.SAND, StrokeThickness = 1.5, Parent = card })
		local buy = Ui.button({ Position = UDim2.fromOffset(10, 164), Size = UDim2.new(1, -20, 0, 46), Text = "", Parent = card }, CASH_C)
		return card, sub, buy
	end

	local function decorCard(parent: Instance, order: number, id: string, featured: boolean)
		local item = Decor.Items[id]
		local amount, currency = Config.decorPrice(id, builtDay)
		local base = Config.Decor.Prices[id]
		local accent = if featured then T.GOLD elseif not amount then T.SHELL else Color3.fromRGB(120, 200, 230)
		local card, sub, buy = shopCard(parent, order, accent, item.name, function(thumb)
			Ui.viewport({ Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = thumb }, Decor.build(id), { yaw = 200, zoom = 1.9, lift = 0.35 })
		end)
		local where = if item.zone == "tank" then "Big Tank" else "Deck"
		if not amount then -- pass-only piece (Sunset Decor Pack): the button opens the pass
			Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(60, 22), Parent = card }, "PASS", T.SHELL)
			buy.Activated:Connect(function()
				Store.request("StorePrompt", "pass", "SunsetDecor")
			end)
			table.insert(rows, { id = id, owned = sub, buy = buy, where = where, pass = true })
			return
		end
		if featured then
			Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(62, 22), Parent = card }, "-25%", T.RED)
		end
		local old = if featured and base then "was " .. (if base.cash then Format.cash(base.cash) else Ui.SHELL .. " " .. base.gems) else where
		buy.Text = if currency == "gems" then Ui.SHELL .. " " .. amount else Format.cash(amount :: number)
		buy.Activated:Connect(function()
			Store.request("DecorBuy", id)
		end)
		table.insert(rows, { id = id, owned = sub, buy = buy, where = old, amount = amount, currency = currency })
	end

	-- Big Tank skins (cosmetic, one each): Buy -> Put on -> On show. Boss trophies can't be bought.
	local skinRows: { any } = {}
	local function skinCard(parent: Instance, order: number, id: string)
		local def = TankSkins[id]
		local price = Config.TankSkins.Prices[id]
		local tint = def.glassTint or { 170, 230, 245 }
		local glass = Color3.fromRGB(tint[1], tint[2], tint[3])
		local card, sub, buy = shopCard(parent, order, if def.trophy then T.RED else glass, def.name, function(thumb)
			-- a little tank: tinted glass, sand floor, a fish
			local tank = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.55), Size = UDim2.fromOffset(96, 70), BackgroundColor3 = glass, BackgroundTransparency = 0.15, ZIndex = 2, Parent = thumb })
			Ui.corner(10).Parent = tank
			Ui.new("UIStroke", { Thickness = 3, Color = T.CREAM, Parent = tank })
			Ui.gradient(glass:Lerp(Color3.new(1, 1, 1), 0.45), glass).Parent = tank
			local floor = Ui.new("Frame", { AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 14), BackgroundColor3 = T.SAND, ZIndex = 3, Parent = tank })
			Ui.corner(8).Parent = floor
			Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.42), Size = UDim2.fromOffset(40, 40), ZIndex = 4, Parent = tank }, if def.trophy then "🏆" else "🐠")
		end)
		Ui.tag({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -6, 0, 6), Size = UDim2.fromOffset(58, 22), Parent = card }, "✨ " .. tostring(Config.TankSkins.Shine[id] or 0), T.GOLD)
		local s = if def.trophy then "Beat " .. def.trophy elseif def.default then "Free starter skin" elseif def.pass then "Tide Glass Skins pass" else "Big Tank skin"
		local row = { id = id, price = price, trophy = def.trophy, default = def.default, pass = def.pass, info = sub, sub = s }
		row.buy = buy
		buy.Activated:Connect(function()
			local st = Store.state
			if not st then
				return
			end
			local owned = row.default or (st.tankSkinsOwned and st.tankSkinsOwned[id])
			if owned then
				Store.request("TankSkin", "equip", id)
			elseif price then
				Store.request("TankSkin", "buy", id)
			elseif row.pass then
				Store.request("StorePrompt", "pass", row.pass)
			end
		end)
		table.insert(skinRows, row)
	end

	-- Boat skins (boats chat): recolour your boat and the one on your Boat Workshop. Cosmetic only.
	local boatRows: { any } = {}
	local function boatCard(parent: Instance, order: number, id: string)
		local def = Config.BoatSkins.Defs[id]
		local hull = def.Hull or Color3.fromRGB(255, 122, 112)
		local trim = def.Trim or Color3.fromRGB(250, 236, 210)
		local accent = def.Accent or T.CREAM
		local card, sub, buy = shopCard(parent, order, hull:Lerp(T.CREAM, 0.2), def.name, function(thumb)
			-- a little boat: sail, trim stripe and hull in the skin's colours
			local sail = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 4, 0.62, 0), Size = UDim2.fromOffset(34, 46), BackgroundColor3 = accent, ZIndex = 2, Parent = thumb })
			Ui.corner(6).Parent = sail
			Ui.stroke(2).Parent = sail
			Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, -16, 0.64, 0), Size = UDim2.fromOffset(5, 56), BackgroundColor3 = T.INK, BorderSizePixel = 0, ZIndex = 2, Parent = thumb })
			local body = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0.62), Size = UDim2.fromOffset(104, 30), BackgroundColor3 = hull, ZIndex = 3, Parent = thumb })
			Ui.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = body })
			Ui.stroke(3).Parent = body
			Ui.new("Frame", { Position = UDim2.fromOffset(0, 4), Size = UDim2.new(1, 0, 0, 8), BackgroundColor3 = trim, BorderSizePixel = 0, ZIndex = 4, Parent = body })
		end)
		local s = if def.pass then "Boat Skin Pack pass" elseif def.price then "Fits every boat" else (def.desc or "")
		if def.pass then
			Ui.tag({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(60, 22), Parent = card }, "PASS", T.SHELL)
		end
		local row = { id = id, price = def.price, pass = def.pass, info = sub, sub = s, default = id == Config.BoatSkins.DEFAULT, buy = buy }
		buy.Activated:Connect(function()
			local st = Store.state
			if not st then
				return
			end
			local owned = row.default or (st.boatSkinsOwned and st.boatSkinsOwned[id]) or (row.pass and st.passes and st.passes[row.pass])
			if owned then
				Store.request("BoatSkin", "equip", id)
			elseif row.price then
				Store.request("BoatSkin", "buy", id)
			elseif row.pass then
				Store.request("StorePrompt", "pass", row.pass)
			end
		end)
		table.insert(boatRows, row)
	end

	local function buildDecor()
		builtDay = today()
		table.clear(rows)
		table.clear(skinRows)
		table.clear(boatRows)
		clear(decorScroll)
		local featured = Config.decorFeatured(builtDay)
		local _, ftl = Ui.section({ LayoutOrder = 0, Parent = decorScroll }, "🔥", "FEATURED TODAY  -  25% OFF", T.GOLD)
		countdown = ftl
		local g = grid(1)
		for i, id in featured do
			decorCard(g, i, id, true)
		end
		header(10, "🌴", "ALL DECOR  -  goes to your Decor storage", Color3.fromRGB(150, 120, 230), decorScroll)
		g = grid(11)
		for i, id in Decor.Order do
			if not table.find(featured, id) then
				decorCard(g, i, id, false)
			end
		end
		header(20, "🐠", "TANK SKINS  -  flex your Big Tank to visitors", SKIN_C, decorScroll)
		g = grid(21)
		for i, id in Config.TankSkins.Order do
			if TankSkins[id] then
				skinCard(g, i, id)
			end
		end
		header(30, "⛵", "BOAT SKINS  -  paint your boat (looks only)", Color3.fromRGB(90, 200, 255), decorScroll)
		g = grid(31)
		for i, id in Config.BoatSkins.Order do
			boatCard(g, i, id)
		end
	end

	local function refreshDecor(state)
		if today() ~= builtDay then
			buildDecor()
		end
		local left = 86400 - (math.floor(workspace:GetServerTimeNow()) % 86400)
		if countdown then
			countdown.Text = string.format("FEATURED TODAY  -  25%% OFF  -  new in %dh %02dm", left // 3600, (left % 3600) // 60)
		end
		for _, row in rows do
			local n = (state.decorOwned and state.decorOwned[row.id]) or 0
			row.owned.Text = if n > 0 then "You own " .. n else row.where
			if row.pass then
				row.buy.Text = if n > 0 then "Owned" else "Get Pass"
				Ui.tint(row.buy, if n == 0 then GEM_C else T.GREY)
				continue
			end
			local afford = if row.currency == "gems" then (state.gems or 0) >= row.amount else (state.cash or 0) >= row.amount
			Ui.tint(row.buy, if afford then (if row.currency == "gems" then GEM_C else CASH_C) else T.GREY)
		end
		for _, row in skinRows do
			local owned = row.default or (state.tankSkinsOwned and state.tankSkinsOwned[row.id])
			local on = (state.tankSkin or Config.TankSkins.DEFAULT) == row.id
			local text, color, active
			if on then
				text, color, active = "On show", CASH_C, false
			elseif owned then
				text, color, active = "Put on", CASH_C, true
			elseif row.price then
				local gems = row.price.gems
				text = if gems then Ui.SHELL .. " " .. gems else Format.cash(row.price.cash)
				color = if gems then GEM_C else CASH_C
				active = if gems then (state.gems or 0) >= gems else (state.cash or 0) >= row.price.cash
			elseif row.pass then
				text, color, active = "Get Pass", GEM_C, true
			else
				text, color, active = "Boss only", SKIN_C, false
			end
			row.buy.Text = text
			Ui.tint(row.buy, if active or on then color else T.GREY)
			row.info.Text = if on then "On your tank" elseif owned and not row.default then "Owned" else row.sub
		end
		for _, row in boatRows do
			local owned = row.default or (state.boatSkinsOwned and state.boatSkinsOwned[row.id]) or (row.pass and state.passes and state.passes[row.pass])
			local on = (state.boatSkin or Config.BoatSkins.DEFAULT) == row.id
			local text, color, active
			if on then
				text, color, active = "On your boat", CASH_C, false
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
			row.buy.Text = text
			Ui.tint(row.buy, if active or on then color else T.GREY)
			row.info.Text = if on then "On your boat" elseif owned and not row.default then "Owned" else row.sub
		end
	end

	refreshAll = function(state)
		tabs.set(shopTab)
		scroll.Visible = shopTab == "main"
		decorScroll.Visible = shopTab == "decor"
		win.subtitle.Text = if shopTab == "decor" then "Decorate your base, Big Tank and boat" else "Make your base earn more"
		win.medal:FindFirstChildWhichIsA("TextLabel").Text = if shopTab == "decor" then "🎨" else "🛒"
		if shopTab == "decor" then
			refreshDecor(state)
		else
			refreshMain(state)
		end
	end
	panels.Shop.refresh = refreshAll
end

-- Opens the Shop on the Decor tab (base Decor stands, and the Decor hut in Shell Square).
function Panels.openDecorShop()
	shopTab = "decor"
	if openName ~= "Shop" then
		Panels.toggle("Shop")
	elseif Store.state then
		panels.Shop.refresh(Store.state)
	end
end

---------------------------------------------------------------------------
-- Index: every fish as a card; ones you haven't hatched yet are dark silhouettes
---------------------------------------------------------------------------
do
	local _, body, _, win = makePanel("Index", "Fish Index", Color3.fromRGB(40, 190, 170), "📖")
	local WORLDS = { { "1", "🌊", "Ocean", T.SKY }, { "2", "🌌", "Cosmic", Color3.fromRGB(150, 90, 255) }, { "3", "💤", "Dream", Color3.fromRGB(255, 120, 200) } }
	local RARITY_ORDER = { "All", "Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic", "Secret" }
	local SHORT = { All = "All", Common = "Com", Uncommon = "Unc", Rare = "Rare", Epic = "Epic", Legendary = "Leg", Mythic = "Myth", Secret = "Sec" }
	local worldSel, raritySel = 1, "All"
	local lastState = nil
	local applyFilter
	local worldTabs = Ui.tabs(body, { Size = UDim2.new(1, 0, 0, 46) }, WORLDS, function(id)
		worldSel = tonumber(id) :: number
		applyFilter()
	end)
	local rrow = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 54), Size = UDim2.new(1, 0, 0, 34), Parent = body })
	Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = rrow })
	local rbuttons = {}
	for i, r in RARITY_ORDER do
		local color = if r == "All" then Color3.fromRGB(40, 190, 170) else Config.Rarities[r].color
		local b = Ui.button({ LayoutOrder = i, Size = UDim2.new(1 / #RARITY_ORDER, -6, 1, 0), Text = SHORT[r], TextScaled = true, Parent = rrow }, color, function()
			raritySel = r
			applyFilter()
		end)
		rbuttons[r] = { b = b, color = color }
	end
	local bar = Ui.well({ Position = UDim2.fromOffset(0, 96), Size = UDim2.new(1, 0, 0, 52), Parent = body })
	local countText = Ui.label({ Position = UDim2.fromOffset(14, 8), Size = UDim2.fromOffset(260, 36), Text = "", TextXAlignment = Enum.TextXAlignment.Left, Parent = bar })
	local _, setProgress = Ui.progress({ Position = UDim2.new(0, 286, 0.5, -11), Size = UDim2.new(1, -302, 0, 22), Parent = bar }, Color3.fromRGB(80, 230, 200))
	local well = Ui.well({ Position = UDim2.fromOffset(0, 156), Size = UDim2.new(1, 0, 1, -156), Parent = body })
	local scroll = Ui.scroll({ Size = UDim2.fromScale(1, 1), Parent = well })
	Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(138, 184), CellPadding = UDim2.fromOffset(10, 10), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = scroll })
	local built = false
	local cards: { [string]: any } = {}

	-- paint one card for the current discovery state (its viewport is only built once it is shown)
	local function paint(f, c)
		local seen = lastState ~= nil and lastState.discovered[f.name] == true
		if c.card.Visible and not c.vp then
			c.vp = fishViewport({ Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = c.thumb }, f.name, "Normal", true)
		end
		if c.vp then
			c.vp.ImageColor3 = if seen then Color3.new(1, 1, 1) else Color3.fromRGB(8, 20, 32)
		end
		c.name.Text = if seen then f.name else "???"
		c.q.Visible = not seen
		c.glow.Visible = seen
		c.card.Border.Color = if seen then c.color else c.color:Lerp(T.GLASS_DEEP, 0.6)
	end

	applyFilter = function()
		worldTabs.set(tostring(worldSel))
		for r, rb in rbuttons do
			Ui.tint(rb.b, if r == raritySel then rb.color else rb.color:Lerp(T.GLASS_DEEP, 0.7))
		end
		local found, total = 0, 0
		for _, f in Config.Fish do
			local c = cards[f.name]
			if c then
				local inWorld = f.world == worldSel
				c.card.Visible = inWorld and (raritySel == "All" or f.rarity == raritySel)
				if c.card.Visible then
					total += 1
					if lastState and lastState.discovered[f.name] then
						found += 1
					end
				end
				paint(f, c)
			end
		end
		scroll.CanvasPosition = Vector2.zero
		countText.Text = string.format("Found  %d / %d", found, total)
		setProgress(found / math.max(1, total))
	end

	panels.Index.refresh = function(state)
		lastState = state
		if not built then
			built = true
			for i, f in Config.Fish do
				local color = Config.Rarities[f.rarity].color
				local card = Ui.card({ LayoutOrder = Config.rarityIndex(f.rarity) * 1000 + i, Visible = false, Parent = scroll }, color)
				local thumb = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 112), Parent = card })
				local glow = Ui.glow(thumb, color)
				local q = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(50, 50), Text = "?", TextColor3 = T.CREAM, ZIndex = 3, Parent = thumb })
				local name = Ui.label({ Position = UDim2.fromOffset(6, 114), Size = UDim2.new(1, -12, 0, 26), Text = "???", Parent = card })
				Ui.tag({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 146), Size = UDim2.fromOffset(100, 24), Parent = card }, string.upper(f.rarity), color)
				perkPills(card, f, 88, UDim.new(1, -12))
				cards[f.name] = { thumb = thumb, name = name, q = q, glow = glow, card = card, color = color }
			end
			applyFilter()
		else
			local canvas = scroll.CanvasPosition
			applyFilter()
			scroll.CanvasPosition = canvas
		end
		local all = 0
		for _, f in Config.Fish do
			if state.discovered[f.name] then
				all += 1
			end
		end
		win.subtitle.Text = string.format("Discovered %d / %d fish across every world", all, #Config.Fish)
	end
end

Store.Changed:Connect(function(state)
	if openName then
		panels[openName].refresh(state)
	end
end)

Ui.menuIcon(Hud.addMenuButton("Fish", "Fish", Color3.fromRGB(60, 170, 255), function()
	Panels.toggle("Fish")
end), "🐠")

-- The Big Tank and Sell stand prompts in your base open the fish menu.
game:GetService("ProximityPromptService").PromptTriggered:Connect(function(prompt, who)
	if who ~= Players.LocalPlayer then
		return
	end
	if prompt.Name == "DecorShopPrompt" then
		Panels.openDecorShop()
		return
	end
	if prompt.Name ~= "BigTankPrompt" and prompt.Name ~= "SellPrompt" then
		return
	end
	local plot = prompt:FindFirstAncestorWhichIsA("Model")
	while plot and not plot:GetAttribute("Index") do
		plot = plot:FindFirstAncestorWhichIsA("Model")
	end
	if plot and plot:GetAttribute("Owner") ~= Players.LocalPlayer.UserId then
		return
	end
	Panels.openFish(if prompt.Name == "SellPrompt" then "inv" else "tank")
end)
Ui.menuIcon(Hud.addMenuButton("Shop", "Shop", Color3.fromRGB(190, 90, 230), function()
	Panels.toggle("Shop")
end), Ui.ICONS.energy)
Ui.menuIcon(Hud.addMenuButton("Index", "Index", Color3.fromRGB(40, 200, 180), function()
	Panels.toggle("Index")
end), Ui.ICONS.search)
Ui.menuIcon(Hud.addMenuButton("Home", "Home", Color3.fromRGB(255, 170, 50), function()
	Store.request("Home")
end), "🏠")

return Panels
