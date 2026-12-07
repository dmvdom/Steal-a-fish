-- Menu panels: My Fish (equip / sell), Shop (treadmill, tanks, potions) and the Fish Index.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local FishBuilder = require(Shared.FishBuilder)
local Decor = require(Shared.Decor)
local TankSkins = require(Shared.TankSkins)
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
local panels: { [string]: { frame: Frame, refresh: (any) -> () } } = {}

local function makePanel(name: string, title: string, color: Color3)
	local frame = Ui.panel({
		Name = name,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.52),
		Size = UDim2.fromScale(0.6, 0.68),
		Visible = false,
		Parent = gui,
	}, color)
	Ui.new("UISizeConstraint", { MinSize = Vector2.new(340, 300), MaxSize = Vector2.new(900, 620), Parent = frame })
	local header = Ui.label({ Name = "Title", Position = UDim2.new(0, 16, 0, 8), Size = UDim2.new(1, -90, 0, 40), Text = title, TextXAlignment = Enum.TextXAlignment.Left, Parent = frame })
	Ui.button({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 8), Size = UDim2.fromOffset(44, 40), Text = "X" }, Color3.fromRGB(230, 70, 70), function()
		Panels.close()
	end).Parent = frame
	local scroll = Ui.new("ScrollingFrame", {
		Name = "Scroll",
		Position = UDim2.new(0, 12, 0, 56),
		Size = UDim2.new(1, -24, 1, -68),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		ScrollBarThickness = 8,
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		CanvasSize = UDim2.new(),
		Parent = frame,
	})
	return frame, scroll, header
end

function Panels.close()
	if openName then
		panels[openName].frame.Visible = false
		openName = nil
	end
end

function Panels.toggle(name: string)
	local wasOpen = openName == name
	Panels.close()
	if not wasOpen then
		openName = name
		local p = panels[name]
		p.frame.Visible = true
		Ui.pop(p.frame)
		if Store.state then
			p.refresh(Store.state)
		end
	end
end

local function fishViewport(parent: Instance, fishName: string, mutation: string, silhouette: boolean?): ViewportFrame
	local vp = Ui.new("ViewportFrame", {
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0.55, 0),
		Ambient = Color3.fromRGB(210, 210, 210),
		LightColor = Color3.new(1, 1, 1),
		ImageColor3 = if silhouette then Color3.new(0, 0, 0) else Color3.new(1, 1, 1),
		Parent = parent,
	})
	local cam = Ui.new("Camera", { FieldOfView = 35, Parent = vp })
	vp.CurrentCamera = cam
	local m = FishBuilder.build(fishName, mutation)
	if m:GetAttribute("TopView") then
		m:PivotTo(CFrame.Angles(math.rad(-65), math.rad(20), 0))
	else
		-- voxel front sprites are mirrored, so they turn round; Blender models already face the camera
		local faceOn = m:GetAttribute("FaceOn")
		m:PivotTo(CFrame.Angles(0, math.rad(if faceOn and m:GetAttribute("Mesh") then 0 elseif faceOn then 180 else 115), 0))
	end
	m.Parent = vp
	local _, size = m:GetBoundingBox()
	local d = math.max(size.X, size.Y, size.Z) * 1.7 + 1
	cam.CFrame = CFrame.lookAt(Vector3.new(0, size.Y * 0.2, -d), Vector3.zero)
	return vp
end

local function clear(scroll: Instance)
	for _, c in scroll:GetChildren() do
		if not c:IsA("UIGridLayout") and not c:IsA("UIListLayout") and not c:IsA("UIPadding") then
			c:Destroy()
		end
	end
end

---------------------------------------------------------------------------
-- My Fish: Big Tank + Inventory tabs (move / equip / sell, upgrades, bulk sell)
---------------------------------------------------------------------------
local fishTab = "tank"
do
	local frame, scroll, header = makePanel("Fish", "Big Tank", Color3.fromRGB(35, 90, 140))
	scroll.Position = UDim2.new(0, 12, 0, 192)
	scroll.Size = UDim2.new(1, -24, 1, -204)
	Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(150, 236), CellPadding = UDim2.fromOffset(10, 10), SortOrder = Enum.SortOrder.LayoutOrder, Parent = scroll })

	local render: (any) -> ()
	local tabTank = Ui.button({ Position = UDim2.new(0, 14, 0, 54), Size = UDim2.new(0.5, -18, 0, 40), Text = "Big Tank" }, Color3.fromRGB(60, 170, 255), function()
		fishTab = "tank"
		if Store.state then
			render(Store.state)
		end
	end)
	tabTank.Parent = frame
	local tabInv = Ui.button({ Position = UDim2.new(0.5, 4, 0, 54), Size = UDim2.new(0.5, -18, 0, 40), Text = "Inventory" }, Color3.fromRGB(120, 120, 140), function()
		fishTab = "inv"
		if Store.state then
			render(Store.state)
		end
	end)
	tabInv.Parent = frame
	local info = Ui.label({ Position = UDim2.new(0, 16, 0, 100), Size = UDim2.new(0.5, -22, 0, 40), Text = "", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(210, 230, 255), Parent = frame })
	local upgrade = Ui.button({ Position = UDim2.new(0.5, 4, 0, 100), Size = UDim2.new(0.5, -18, 0, 40), Text = "Upgrade" }, Color3.fromRGB(80, 200, 90), function()
		Store.request("Upgrade", fishTab)
	end)
	upgrade.Parent = frame
	local sellCommon = Ui.button({ Position = UDim2.new(0.5, 4, 0, 146), Size = UDim2.new(0.5, -18, 0, 38), Text = "Sell all Common" }, Color3.fromRGB(230, 150, 50), function()
		Store.request("SellAllCommon")
	end)
	sellCommon.Parent = frame
	local sellInv = Ui.button({ Position = UDim2.new(0, 14, 0, 146), Size = UDim2.new(0.5, -18, 0, 38), Text = "Sell inventory" }, Color3.fromRGB(230, 90, 70), function()
		Store.request("SellInventory")
	end)
	sellInv.Parent = frame

	local function setText(b: Instance, text: string)
		local l = if b:IsA("TextButton") then b else b:FindFirstChildWhichIsA("TextButton", true)
		if l then
			(l :: TextButton).Text = text
		end
	end
	local function setColor(b: Instance, c: Color3)
		local g = b:FindFirstChildOfClass("UIGradient")
		if g then
			local h, s, v = c:ToHSV()
			g.Color = ColorSequence.new(Color3.fromHSV(h, s * 0.8, math.min(v * 1.15, 1)), Color3.fromHSV(h, s, v * 0.8))
		end
	end

	render = function(state)
		clear(scroll)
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
		setText(tabTank, string.format("Big Tank  %d/%d", nTank, state.bigTankCap or 0))
		setText(tabInv, string.format("Inventory  %d/%d", nInv, state.invCap or 0))
		setColor(tabTank, if fishTab == "tank" then Color3.fromRGB(60, 170, 255) else Color3.fromRGB(90, 100, 120))
		setColor(tabInv, if fishTab == "inv" then Color3.fromRGB(255, 170, 50) else Color3.fromRGB(90, 100, 120))
		sellInv.Visible = fishTab == "inv"
		local cost = if fishTab == "tank" then state.bigTankCost else state.invCost
		local level = if fishTab == "tank" then state.bigTankLevel else state.invLevel
		if cost then
			setText(upgrade, string.format("Upgrade Lv%d  (+%d)  %s", level or 1, if fishTab == "tank" then 3 else 5, Format.cash(cost)))
			setColor(upgrade, if state.cash >= cost then Color3.fromRGB(80, 200, 90) else Color3.fromRGB(110, 120, 110))
		else
			setText(upgrade, "MAX LEVEL")
			setColor(upgrade, Color3.fromRGB(120, 120, 140))
		end
		if fishTab == "tank" then
			header.Text = "Big Tank"
			info.Text = "Earning " .. Format.cash(state.income) .. "/s  -  following " .. #state.equipped .. "/" .. Config.MAX_EQUIPPED
		else
			header.Text = "Inventory"
			info.Text = "Fish here don't earn cash"
		end

		for order, id in ids do
			local entry = fish[id]
			local spec = Config.FishByName[entry.name]
			if not spec then
				continue
			end
			local color = Config.Rarities[spec.rarity].color
			local equipped = table.find(state.equipped, id) ~= nil
			local card = Ui.panel({ LayoutOrder = order, Parent = scroll }, if fishTab == "tank" then Color3.fromRGB(25, 50, 85) else Color3.fromRGB(70, 50, 30))
			if equipped then
				local s = card:FindFirstChildOfClass("UIStroke") :: UIStroke
				s.Color = Color3.fromRGB(120, 255, 140)
			end
			local vp = fishViewport(card, entry.name, entry.mutation)
			vp.Size = UDim2.new(1, 0, 0.46, 0)
			local prefix = if entry.mutation ~= "Normal" then entry.mutation .. " " else ""
			Ui.label({ Position = UDim2.fromScale(0.05, 0.45), Size = UDim2.fromScale(0.9, 0.11), Text = prefix .. entry.name, TextColor3 = color, Parent = card })
			Ui.label({
				Position = UDim2.fromScale(0.05, 0.555),
				Size = UDim2.fromScale(0.9, 0.08),
				Text = if fishTab == "tank" then Format.cash(entry.income) .. "/s" else "(" .. Format.cash(entry.income) .. "/s in tank)",
				TextColor3 = if fishTab == "tank" then Color3.fromRGB(120, 255, 120) else Color3.fromRGB(200, 200, 200),
				Parent = card,
			})
			Ui.button({ Position = UDim2.fromScale(0.05, 0.65), Size = UDim2.fromScale(0.9, 0.15), Text = if fishTab == "tank" then "To Inventory" else "To Big Tank" }, if fishTab == "tank" then Color3.fromRGB(255, 170, 50) else Color3.fromRGB(60, 170, 255), function()
				Store.request("MoveFish", id)
			end).Parent = card
			Ui.button({ Position = UDim2.fromScale(0.05, 0.82), Size = UDim2.fromScale(0.42, 0.15), Text = if equipped then "Unequip" else "Equip" }, if equipped then Color3.fromRGB(120, 120, 140) else Color3.fromRGB(150, 110, 255), function()
				Store.request("Equip", id)
			end).Parent = card
			Ui.button({ Position = UDim2.fromScale(0.53, 0.82), Size = UDim2.fromScale(0.42, 0.15), Text = "Sell " .. Format.cash(entry.sell) }, Color3.fromRGB(230, 90, 70), function()
				Store.request("Sell", id)
			end).Parent = card
		end
		if #ids == 0 then
			Ui.label({ Size = UDim2.fromOffset(420, 40), Text = if fishTab == "tank" then "Your Big Tank is empty - hatch some eggs!" else "Inventory is empty", Parent = scroll })
		end
	end
	panels.Fish = { frame = frame, refresh = render }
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
	local frame, scroll = makePanel("Shop", "Shop", Color3.fromRGB(120, 60, 150))
	scroll.Position = UDim2.new(0, 12, 0, 104)
	scroll.Size = UDim2.new(1, -24, 1, -116)
	Ui.new("UIListLayout", { Padding = UDim.new(0, 10), SortOrder = Enum.SortOrder.LayoutOrder, Parent = scroll })
	local decorScroll = scroll:Clone()
	decorScroll.Name = "DecorScroll"
	decorScroll.Visible = false
	decorScroll.Parent = frame
	local refreshAll: (any) -> ()
	local function tabColor(b: TextButton, on: boolean, c: Color3)
		local g = b:FindFirstChildOfClass("UIGradient")
		if g then
			local h, s, v = (if on then c else Color3.fromRGB(90, 100, 120)):ToHSV()
			g.Color = ColorSequence.new(Color3.fromHSV(h, s * 0.8, math.min(v * 1.15, 1)), Color3.fromHSV(h, s, v * 0.8))
		end
	end
	local MAIN_C, DECOR_C = Color3.fromRGB(80, 205, 195), Color3.fromRGB(255, 150, 60) -- sea glass, sunset orange
	local tabMain, tabDecor
	tabMain = Ui.button({ Position = UDim2.new(0, 14, 0, 54), Size = UDim2.new(0.5, -18, 0, 40), Text = "Upgrades" }, MAIN_C, function()
		shopTab = "main"
		if Store.state then
			refreshAll(Store.state)
		end
	end)
	tabMain.Parent = frame
	tabDecor = Ui.button({ Position = UDim2.new(0.5, 4, 0, 54), Size = UDim2.new(0.5, -18, 0, 40), Text = "Decor" }, DECOR_C, function()
		shopTab = "decor"
		if Store.state then
			refreshAll(Store.state)
		end
	end)
	tabDecor.Parent = frame
	local function row(order: number, title: string, desc: string, buttonText: string, color: Color3, onClick: () -> ())
		local r = Ui.panel({ LayoutOrder = order, Size = UDim2.new(1, -12, 0, 76), Parent = scroll }, Color3.fromRGB(45, 30, 75))
		Ui.label({ Position = UDim2.new(0, 14, 0, 8), Size = UDim2.new(1, -200, 0, 32), Text = title, TextXAlignment = Enum.TextXAlignment.Left, Parent = r })
		Ui.label({ Position = UDim2.new(0, 14, 0, 40), Size = UDim2.new(1, -200, 0, 24), Text = desc, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(210, 210, 230), Parent = r })
		Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -12, 0.5, 0), Size = UDim2.fromOffset(170, 50), Text = buttonText }, color, onClick).Parent = r
	end
	local refreshMain = function(state)
		clear(scroll)
		local lvl = state.treadmill
		row(1, "Boat Workshop  Lv " .. lvl, string.format("+%s > +%s Speed per step", Format.short(Config.treadmillGain(lvl)), Format.short(Config.treadmillGain(lvl + 1))), "Upgrade " .. Format.cash(Config.treadmillCost(lvl)), Color3.fromRGB(80, 200, 90), function()
			Store.request("UpgradeTreadmill")
		end)
		if state.tanks < Config.MAX_TANKS then
			row(2, "Unlock Hatchery #" .. (state.tanks + 1), "Hatch more eggs at the same time", "Buy " .. Format.cash(Config.tankCost(state.tanks + 1)), Color3.fromRGB(80, 200, 90), function()
				Store.request("BuyTank")
			end)
		else
			row(2, "Hatcheries", "All " .. Config.MAX_TANKS .. " hatcheries unlocked!", "MAXED", Color3.fromRGB(120, 120, 140), function() end)
		end
		if state.bigTankCost then
			row(3, "Big Tank  Lv " .. state.bigTankLevel, string.format("%d > %d fish slots (only tank fish earn cash)", state.bigTankCap, Config.bigTankCap(state.bigTankLevel + 1)), "Upgrade " .. Format.cash(state.bigTankCost), Color3.fromRGB(60, 170, 255), function()
				Store.request("Upgrade", "tank")
			end)
		else
			row(3, "Big Tank", "Max level - " .. state.bigTankCap .. " fish slots", "MAXED", Color3.fromRGB(120, 120, 140), function() end)
		end
		if state.invCost then
			row(4, "Inventory  Lv " .. state.invLevel, string.format("%d > %d slots for fish kept aside", state.invCap, Config.invCap(state.invLevel + 1) + (state.invBonus or 0)), "Upgrade " .. Format.cash(state.invCost), Color3.fromRGB(255, 170, 50), function()
				Store.request("Upgrade", "inv")
			end)
		else
			row(4, "Inventory", "Max level - " .. state.invCap .. " slots", "MAXED", Color3.fromRGB(120, 120, 140), function() end)
		end
		-- hatchery tier: deeper zones' eggs hatch at full speed (row 6, after rebirth)
		local ht = state.hatchTier or 1
		local H = Config.Hatchery
		if ht < H.MAX_TIER then
			row(6, "Hatchery Tier " .. ht .. " > " .. (ht + 1), "Full-speed hatching for " .. table.concat(Config.zonesForTier(ht + 1, true), ", ") .. " eggs", "Upgrade " .. Format.cash(H.Cost[ht + 1]), Color3.fromRGB(255, 150, 140), function()
				Store.request("UpgradeHatchery")
			end)
		else
			row(6, "Hatchery Tier " .. ht, "Max tier: every zone's eggs hatch at full speed", "MAXED", Color3.fromRGB(120, 120, 140), function() end)
		end
		local r = state.rebirths or 0
		local unlock = ""
		for _, w in Config.Worlds do
			if w.rebirths == r + 1 then
				unlock = "  Unlocks " .. w.name .. "!"
			end
		end
		row(5, "Rebirth " .. r .. " > " .. (r + 1), string.format("Reset cash, Speed and treadmill for x%.1f cash and x%.2f Speed gains.%s", Config.rebirthIncomeMult(r + 1), Config.rebirthSpeedMult(r + 1), unlock), "Rebirth " .. Format.cash(state.rebirthCost or Config.rebirthCost(r)), Color3.fromRGB(255, 190, 40), function()
			Store.request("Rebirth")
		end)
		for i, item in Config.GemShop do
			local left = state.potions[item.id] or 0
			local desc = item.desc .. " (earned Seashells)" .. (if left > 0 then "  (active " .. Format.time(left) .. ")" else "")
			row(6 + i, item.name, desc, "🐚 " .. item.price, Color3.fromRGB(60, 180, 255), function()
				Store.request("BuyPotion", item.id)
			end)
		end
	end

	---------------------------------------------------------------------------
	-- Decor tab: today's Featured row (25% off, changes daily, same on every server), then
	-- every item. Rows are built once per day and only their texts change on refresh (cash
	-- ticks every second, so rebuilding the model previews each time would flicker).
	---------------------------------------------------------------------------
	local GEM_C, CASH_C = Color3.fromRGB(60, 180, 255), Color3.fromRGB(80, 200, 90)
	local builtDay = -1
	local rows: { any } = {}
	local countdown: TextLabel? = nil

	local function today(): number
		return Config.decorDay(math.floor(workspace:GetServerTimeNow()))
	end

	local function decorPreview(parent: Instance, id: string)
		local vp = Ui.new("ViewportFrame", {
			BackgroundTransparency = 1,
			Position = UDim2.fromOffset(6, 4),
			Size = UDim2.fromOffset(76, 76),
			Ambient = Color3.fromRGB(200, 200, 200),
			LightColor = Color3.new(1, 1, 1),
			Parent = parent,
		})
		local cam = Ui.new("Camera", { FieldOfView = 35, Parent = vp })
		vp.CurrentCamera = cam
		local m = Decor.build(id)
		m:PivotTo(CFrame.Angles(0, math.rad(200), 0))
		m.Parent = vp
		local cf, size = m:GetBoundingBox()
		local d = math.max(size.X, size.Y, size.Z) * 1.6 + 1
		cam.CFrame = CFrame.lookAt(cf.Position + Vector3.new(d * 0.35, d * 0.35, -d), cf.Position)
	end

	local function decorRow(order: number, id: string, featured: boolean)
		local item = Decor.Items[id]
		local amount, currency = Config.decorPrice(id, builtDay)
		local base = Config.Decor.Prices[id]
		local r = Ui.panel({ LayoutOrder = order, Size = UDim2.new(1, -12, 0, 84), Parent = decorScroll }, if featured then Color3.fromRGB(110, 60, 20) else Color3.fromRGB(45, 30, 75))
		decorPreview(r, id)
		Ui.label({ Position = UDim2.new(0, 90, 0, 8), Size = UDim2.new(1, -280, 0, 30), Text = item.name, TextXAlignment = Enum.TextXAlignment.Left, Parent = r })
		local where = if item.zone == "tank" then "Big Tank" else "Deck"
		if not amount then -- pass-only piece (Sunset Decor Pack): no price, the button opens the pass
			local owned = Ui.label({ Position = UDim2.new(0, 90, 0, 42), Size = UDim2.new(1, -280, 0, 24), Text = where .. "  -  Sunset Decor Pack", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(210, 210, 230), Parent = r })
			local buy = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -12, 0.5, 0), Size = UDim2.fromOffset(170, 50), Text = "Pass" }, GEM_C, function()
				Store.request("StorePrompt", "pass", "SunsetDecor")
			end)
			buy.Parent = r
			table.insert(rows, { id = id, owned = owned, buy = buy, where = where .. "  -  Sunset Decor Pack", pass = true })
			return
		end
		local old = if featured then string.format("  (was %s)", if base.cash then Format.cash(base.cash) else "🐚 " .. base.gems) else ""
		local owned = Ui.label({ Position = UDim2.new(0, 90, 0, 42), Size = UDim2.new(1, -280, 0, 24), Text = where .. old, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(210, 210, 230), Parent = r })
		local text = if currency == "gems" then "🐚 " .. amount else Format.cash(amount :: number)
		local buy = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -12, 0.5, 0), Size = UDim2.fromOffset(170, 50), Text = text }, if currency == "gems" then GEM_C else CASH_C, function()
			Store.request("DecorBuy", id)
		end)
		buy.Parent = r
		table.insert(rows, { id = id, owned = owned, buy = buy, where = where .. old, amount = amount, currency = currency })
	end

	-- Big Tank skins (cosmetic, one each): Buy -> Put on -> On show. Boss trophies can't be bought.
	local skinRows: { any } = {}
	local SKIN_C = Color3.fromRGB(255, 190, 60)
	local function skinRow(order: number, id: string)
		local def = TankSkins[id]
		local price = Config.TankSkins.Prices[id]
		local r = Ui.panel({ LayoutOrder = order, Size = UDim2.new(1, -12, 0, 84), Parent = decorScroll }, if def.trophy then Color3.fromRGB(90, 40, 30) else Color3.fromRGB(25, 55, 85))
		local tint = def.glassTint or { 170, 230, 245 }
		local sw = Ui.panel({ Position = UDim2.fromOffset(8, 8), Size = UDim2.fromOffset(68, 68), Parent = r }, Color3.fromRGB(tint[1], tint[2], tint[3]))
		Ui.label({ Size = UDim2.fromScale(1, 1), Text = tostring(Config.TankSkins.Shine[id] or 0), TextColor3 = Color3.new(1, 1, 1), TextStrokeTransparency = 0, Parent = sw })
		Ui.label({ Position = UDim2.new(0, 90, 0, 8), Size = UDim2.new(1, -280, 0, 30), Text = def.name, TextXAlignment = Enum.TextXAlignment.Left, Parent = r })
		local sub = if def.trophy then "Boss trophy: beat " .. def.trophy elseif def.default then "Free starter skin" elseif def.pass then "Tide Glass Skins pass" else "Big Tank skin"
		local info = Ui.label({ Position = UDim2.new(0, 90, 0, 42), Size = UDim2.new(1, -280, 0, 24), Text = sub, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(210, 210, 230), Parent = r })
		local row = { id = id, price = price, trophy = def.trophy, default = def.default, pass = def.pass, info = info, sub = sub }
		row.buy = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -12, 0.5, 0), Size = UDim2.fromOffset(170, 50), Text = "" }, SKIN_C, function()
			local s = Store.state
			if not s then
				return
			end
			local owned = row.default or (s.tankSkinsOwned and s.tankSkinsOwned[id])
			if owned then
				Store.request("TankSkin", "equip", id)
			elseif price then
				Store.request("TankSkin", "buy", id)
			elseif row.pass then
				Store.request("StorePrompt", "pass", row.pass)
			end
		end)
		row.buy.Parent = r
		table.insert(skinRows, row)
	end

	-- Boat skins (boats chat): recolour your boat and the one on your Boat Workshop. Cosmetic only.
	local boatRows: { any } = {}
	local function boatRow(order: number, id: string)
		local def = Config.BoatSkins.Defs[id]
		local r = Ui.panel({ LayoutOrder = order, Size = UDim2.new(1, -12, 0, 84), Parent = decorScroll }, Color3.fromRGB(25, 70, 95))
		local sw = Ui.panel({ Position = UDim2.fromOffset(8, 8), Size = UDim2.fromOffset(68, 68), Parent = r }, def.Hull or Color3.fromRGB(255, 122, 112))
		Ui.panel({ AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1, 0), Size = UDim2.new(1, 0, 0.35, 0), Parent = sw }, def.Trim or Color3.fromRGB(250, 236, 210))
		Ui.label({ Position = UDim2.new(0, 90, 0, 8), Size = UDim2.new(1, -280, 0, 30), Text = def.name, TextXAlignment = Enum.TextXAlignment.Left, Parent = r })
		local sub = if def.pass then "Boat Skin Pack pass" elseif def.price then "Boat skin, fits every boat" else (def.desc or "")
		local info = Ui.label({ Position = UDim2.new(0, 90, 0, 42), Size = UDim2.new(1, -280, 0, 24), Text = sub, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(210, 210, 230), Parent = r })
		local row = { id = id, price = def.price, pass = def.pass, info = info, sub = sub, default = id == Config.BoatSkins.DEFAULT }
		row.buy = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -12, 0.5, 0), Size = UDim2.fromOffset(170, 50), Text = "" }, SKIN_C, function()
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
		row.buy.Parent = r
		table.insert(boatRows, row)
	end

	local function buildDecor()
		builtDay = today()
		table.clear(rows)
		table.clear(skinRows)
		table.clear(boatRows)
		clear(decorScroll)
		local featured = Config.decorFeatured(builtDay)
		Ui.label({ LayoutOrder = 0, Size = UDim2.new(1, -12, 0, 34), Text = "FEATURED TODAY  -  25% OFF", TextColor3 = Color3.fromRGB(255, 210, 90), Parent = decorScroll })
		countdown = Ui.label({ LayoutOrder = 1, Size = UDim2.new(1, -12, 0, 22), Text = "", TextColor3 = Color3.fromRGB(230, 220, 200), Parent = decorScroll })
		for i, id in featured do
			decorRow(1 + i, id, true)
		end
		Ui.label({ LayoutOrder = 10, Size = UDim2.new(1, -12, 0, 34), Text = "ALL DECOR  -  bought items go to your Decor storage", TextColor3 = Color3.fromRGB(220, 200, 255), Parent = decorScroll })
		for i, id in Decor.Order do
			if not table.find(featured, id) then
				decorRow(10 + i, id, false)
			end
		end
		Ui.label({ LayoutOrder = 100, Size = UDim2.new(1, -12, 0, 34), Text = "TANK SKINS  -  flex your Big Tank to visitors", TextColor3 = Color3.fromRGB(255, 210, 120), Parent = decorScroll })
		for i, id in Config.TankSkins.Order do
			if TankSkins[id] then
				skinRow(100 + i, id)
			end
		end
		Ui.label({ LayoutOrder = 200, Size = UDim2.new(1, -12, 0, 34), Text = "BOAT SKINS  -  paint your boat (looks only)", TextColor3 = Color3.fromRGB(120, 230, 255), Parent = decorScroll })
		for i, id in Config.BoatSkins.Order do
			boatRow(200 + i, id)
		end
	end

	local function refreshDecor(state)
		if today() ~= builtDay then
			buildDecor()
		end
		local left = 86400 - (math.floor(workspace:GetServerTimeNow()) % 86400)
		if countdown then
			countdown.Text = string.format("New Featured items in %dh %02dm", left // 3600, (left % 3600) // 60)
		end
		for _, row in rows do
			local n = (state.decorOwned and state.decorOwned[row.id]) or 0
			row.owned.Text = row.where .. (if n > 0 then "   -   you own " .. n else "")
			if row.pass then
				row.buy.Text = if n > 0 then "Owned" else "Pass"
				tabColor(row.buy, n == 0, GEM_C)
				continue
			end
			local afford = if row.currency == "gems" then (state.gems or 0) >= row.amount else (state.cash or 0) >= row.amount
			tabColor(row.buy, afford, if row.currency == "gems" then GEM_C else CASH_C)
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
				text = if gems then "🐚 " .. gems else Format.cash(row.price.cash)
				color = if gems then GEM_C else CASH_C
				active = if gems then (state.gems or 0) >= gems else (state.cash or 0) >= row.price.cash
			elseif row.pass then
				text, color, active = "Pass", GEM_C, true
			else
				text, color, active = "Boss only", SKIN_C, false
			end
			row.buy.Text = text
			tabColor(row.buy, active, color)
			row.info.Text = row.sub .. (if on then "   -   on your tank" elseif owned and not row.default then "   -   owned" else "")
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
				text = if gems then "🐚 " .. gems else Format.cash(row.price.cash)
				color = if gems then GEM_C else CASH_C
				active = if gems then (state.gems or 0) >= gems else (state.cash or 0) >= row.price.cash
			else
				text, color, active = "Pass", GEM_C, true
			end
			row.buy.Text = text
			tabColor(row.buy, active, color)
			row.info.Text = row.sub .. (if on then "   -   on your boat" elseif owned and not row.default then "   -   owned" else "")
		end
	end

	refreshAll = function(state)
		tabColor(tabMain, shopTab == "main", MAIN_C)
		tabColor(tabDecor, shopTab == "decor", DECOR_C)
		scroll.Visible = shopTab == "main"
		decorScroll.Visible = shopTab == "decor"
		if shopTab == "decor" then
			refreshDecor(state)
		else
			refreshMain(state)
		end
	end
	panels.Shop = { frame = frame, refresh = refreshAll }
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
-- Index
---------------------------------------------------------------------------
do
	local frame, scroll, header = makePanel("Index", "Fish Index", Color3.fromRGB(30, 110, 110))
	Ui.new("UIGridLayout", { CellSize = UDim2.fromOffset(130, 165), CellPadding = UDim2.fromOffset(8, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = scroll })
	local built = false
	local cards: { [string]: { vp: ViewportFrame, name: TextLabel } } = {}
	panels.Index = {
		frame = frame,
		refresh = function(state)
			if not built then
				built = true
				for i, f in Config.Fish do
					local card = Ui.panel({ LayoutOrder = i, Parent = scroll }, Color3.fromRGB(20, 60, 65))
					local vp = fishViewport(card, f.name, "Normal", true)
					vp.Size = UDim2.new(1, 0, 0.62, 0)
					local name = Ui.label({ Position = UDim2.fromScale(0.05, 0.62), Size = UDim2.fromScale(0.9, 0.16), Text = "???", Parent = card })
					Ui.label({ Position = UDim2.fromScale(0.05, 0.79), Size = UDim2.fromScale(0.9, 0.14), Text = f.rarity, TextColor3 = Config.Rarities[f.rarity].color, Parent = card })
					cards[f.name] = { vp = vp, name = name }
				end
			end
			local found = 0
			for _, f in Config.Fish do
				local c = cards[f.name]
				local seen = state.discovered[f.name] == true
				if seen then
					found += 1
				end
				c.vp.ImageColor3 = if seen then Color3.new(1, 1, 1) else Color3.new(0, 0, 0)
				c.name.Text = if seen then f.name else "???"
			end
			header.Text = string.format("Fish Index  (%d/%d discovered)", found, #Config.Fish)
		end,
	}
end

Store.Changed:Connect(function(state)
	if openName then
		panels[openName].refresh(state)
	end
end)

Hud.addMenuButton("Fish", "Fish", Color3.fromRGB(60, 170, 255), function()
	Panels.toggle("Fish")
end)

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
Hud.addMenuButton("Shop", "Shop", Color3.fromRGB(190, 90, 230), function()
	Panels.toggle("Shop")
end)
Hud.addMenuButton("Index", "Index", Color3.fromRGB(40, 200, 180), function()
	Panels.toggle("Index")
end)
Hud.addMenuButton("Home", "Home", Color3.fromRGB(255, 170, 50), function()
	Store.request("Home")
end)

return Panels
