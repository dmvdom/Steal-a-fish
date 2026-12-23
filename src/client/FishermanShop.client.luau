-- Old Barnacle's shop panel: opened by talking to the fisherman in Shell Square (his prompt has
-- Opens = "Fisherman"; Map/FishermanStall). Two tabs:
--   Swimming Gear: boat speed pieces (shared/SwimGear) -> Remotes.GearShop ("buy"/"equip", id)
--   Decorations:   boat skins + Big Tank skins -> the existing "BoatSkin" / "TankSkin" requests
-- The server checks every buy (GearShop.server, BoatService.skin, TankSkinService.buy).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ProximityPromptService = game:GetService("ProximityPromptService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local SwimGear = require(Shared.SwimGear)
local TankSkins = require(Shared.TankSkins)
local Client = script.Parent
local Ui = require(Client:WaitForChild("Ui"))
local Store = require(Client:WaitForChild("Store"))
local Panels = require(Client:WaitForChild("Panels"))

local rgb = Color3.fromRGB
local T = Ui.T
local CASH_C, GEM_C, GREY, GEAR_C = rgb(110, 225, 140), rgb(60, 180, 255), rgb(120, 125, 135), rgb(255, 170, 60)

local gearRemote = Store.Remotes:WaitForChild("GearShop")

local gui = Ui.new("ScreenGui", { Name = "FishermanShop", ResetOnSpawn = false, DisplayOrder = 6, Parent = Players.LocalPlayer:WaitForChild("PlayerGui") })
local win = Ui.window(gui, { name = "FishermanShop", title = "Old Barnacle's Tackle", subtitle = "Ahoy! Faster boats and fancy looks", accent = rgb(235, 85, 75), glyph = "🎣", size = Vector2.new(780, 520) })

local tab = "gear"
local refresh: (any) -> ()
local tabs = Ui.tabs(win.body, { Size = UDim2.new(1, 0, 0, 50) }, {
	{ "gear", "🏊", "Swimming Gear", GEAR_C },
	{ "decor", "🎨", "Decorations", rgb(200, 120, 255) },
}, function(id)
	tab = id
	if Store.state then
		refresh(Store.state)
	end
end)

local function scroller(): ScrollingFrame
	local s = Ui.scroll({ Position = UDim2.new(0, 0, 0, 60), Size = UDim2.new(1, 0, 1, -60), AutomaticCanvasSize = Enum.AutomaticSize.Y, CanvasSize = UDim2.new(), Parent = win.body })
	Ui.new("UIListLayout", { Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = s })
	Ui.new("UIPadding", { PaddingRight = UDim.new(0, 12), PaddingTop = UDim.new(0, 4), Parent = s })
	return s
end
local gearList, decorList = scroller(), scroller()

local function section(parent: Instance, order: number, text: string)
	Ui.label({ LayoutOrder = order, Size = UDim2.new(1, 0, 0, 28), Text = text, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = T.GOLD, Parent = parent })
end

-- one shop row: icon, name, line under it, button on the right
local function row(parent: Instance, order: number, glyph: string, name: string, sub: string, accent: Color3, onBuy: () -> ())
	local card = Ui.card({ LayoutOrder = order, Size = UDim2.new(1, 0, 0, 76), Parent = parent }, accent)
	Ui.icon({ Position = UDim2.fromOffset(12, 10), Size = UDim2.fromOffset(56, 56), Parent = card }, glyph)
	local title = Ui.label({ Position = UDim2.fromOffset(80, 8), Size = UDim2.new(1, -270, 0, 32), Text = name, TextXAlignment = Enum.TextXAlignment.Left, Parent = card })
	local info = Ui.label({ Position = UDim2.fromOffset(80, 42), Size = UDim2.new(1, -270, 0, 24), Text = sub, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = T.SAND, Parent = card })
	local buy = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -12, 0.5, 0), Size = UDim2.fromOffset(170, 50), Text = "", Parent = card }, accent, onBuy)
	return { card = card, title = title, info = info, buy = buy }
end

local function priceText(price): (string, Color3)
	if price.gems then
		return Ui.SHELL .. " " .. price.gems, GEM_C
	end
	return Format.cash(price.cash), CASH_C
end

local function canPay(state, price, earnedOnly: boolean?): boolean
	if price.gems then
		local gems = state.gems or 0
		if earnedOnly then
			gems -= state.gemsBought or 0
		end
		return gems >= price.gems
	end
	return (state.cash or 0) >= price.cash
end

-- Swimming Gear rows
local gearRows = {}
section(gearList, 0, "🚤  Boat speed: wear one piece at a time")
for i, id in SwimGear.Order do
	local def = SwimGear.Defs[id]
	gearRows[id] = row(gearList, i, def.glyph, string.format("%s  x%g", def.name, def.mult), def.desc, GEAR_C, function()
		local st = Store.state
		local owned = st and st.gearOwned and st.gearOwned[id]
		if owned and st.gear == id then
			gearRemote:FireServer("equip", "none")
		else
			gearRemote:FireServer(if owned then "equip" else "buy", id)
		end
	end)
end
local note = Ui.label({ LayoutOrder = 99, Size = UDim2.new(1, 0, 0, 22), Text = "Seashell gear takes Seashells you found or earned, not bought ones.", TextColor3 = T.SAND, Parent = gearList })
note.TextXAlignment = Enum.TextXAlignment.Left

-- Decorations rows: boat skins then Big Tank skins (the same items as the Shop's Decor tab)
local boatRows, tankRows = {}, {}
section(decorList, 0, "⛵  Boat paint")
for i, id in Config.BoatSkins.Order do
	local def = Config.BoatSkins.Defs[id]
	if def and (def.price or id == Config.BoatSkins.DEFAULT) then
		boatRows[id] = row(decorList, i, "⛵", def.name, def.desc or "Paint for your boat (looks only)", rgb(90, 200, 255), function()
			Store.request("BoatSkin", "buy", id)
		end)
	end
end
section(decorList, 50, "🐠  Big Tank skins")
for i, id in Config.TankSkins.Order do
	local price = Config.TankSkins.Prices[id]
	if TankSkins[id] and (price or id == Config.TankSkins.DEFAULT) then
		tankRows[id] = row(decorList, 50 + i, "🐠", TankSkins[id].name, "A new look for your Big Tank", rgb(200, 120, 255), function()
			Store.request("TankSkin", if (Store.state and Store.state.tankSkinsOwned and Store.state.tankSkinsOwned[id]) or id == Config.TankSkins.DEFAULT then "equip" else "buy", id)
		end)
	end
end

local function setButton(r, text: string, color: Color3, active: boolean)
	r.buy.Text = text
	Ui.tint(r.buy, if active then color else GREY)
end

refresh = function(state)
	tabs.set(tab)
	gearList.Visible = tab == "gear"
	decorList.Visible = tab == "decor"
	for id, r in gearRows do
		local def = SwimGear.Defs[id]
		local owned = state.gearOwned and state.gearOwned[id]
		if owned and state.gear == id then
			setButton(r, "Wearing ✓", CASH_C, true)
			r.info.Text = "On your boat (tap to take off)"
		elseif owned then
			setButton(r, "Wear", CASH_C, true)
			r.info.Text = def.desc
		else
			local text, color = priceText(def.price)
			setButton(r, text, color, canPay(state, def.price, true))
			r.info.Text = def.desc
		end
	end
	for id, r in boatRows do
		local def = Config.BoatSkins.Defs[id]
		local owned = id == Config.BoatSkins.DEFAULT or (state.boatSkinsOwned and state.boatSkinsOwned[id])
		if (state.boatSkin or Config.BoatSkins.DEFAULT) == id then
			setButton(r, "On your boat", CASH_C, false)
		elseif owned then
			setButton(r, "Put on", CASH_C, true)
		else
			local text, color = priceText(def.price)
			setButton(r, text, color, canPay(state, def.price))
		end
	end
	for id, r in tankRows do
		local price = Config.TankSkins.Prices[id]
		local owned = id == Config.TankSkins.DEFAULT or (state.tankSkinsOwned and state.tankSkinsOwned[id])
		if (state.tankSkin or Config.TankSkins.DEFAULT) == id then
			setButton(r, "On show", CASH_C, false)
		elseif owned then
			setButton(r, "Put on", CASH_C, true)
		else
			local text, color = priceText(price)
			setButton(r, text, color, canPay(state, price))
		end
	end
end

Store.onChanged(function(state)
	if win.isOpen() then
		refresh(state)
	end
end)

-- the Captain's Locker shares the middle of the screen
task.spawn(function()
	local Hud = require(Client:WaitForChild("Hud"))
	while not Hud.menuButtons.Locker do
		task.wait(0.5)
	end
	Hud.menuButtons.Locker.Activated:Connect(win.close)
end)

-- walk away from the stall and the shop closes
local openedAt: BasePart? = nil
task.spawn(function()
	while true do
		task.wait(0.5)
		local root = Players.LocalPlayer.Character and Players.LocalPlayer.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if win.isOpen() and openedAt and root and (root.Position - openedAt.Position).Magnitude > 24 then
			win.close()
		end
	end
end)

ProximityPromptService.PromptTriggered:Connect(function(prompt)
	if prompt:GetAttribute("Opens") ~= "Fisherman" then
		return
	end
	openedAt = prompt.Parent :: BasePart
	Panels.close()
	tab = "gear"
	win.open()
	if Store.state then
		refresh(Store.state)
	end
end)
