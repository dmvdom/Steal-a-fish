-- The Captain's Locker (menu button "Locker"): creature boat parts and outfits from
-- shared/CaptainKit. Each card shows the 3D piece, how far you are to unlocking it, and a button to
-- put it on or take it off. The server (CaptainService) checks everything.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local CaptainKit = require(ReplicatedStorage.Shared.CaptainKit)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Panels = require(script.Parent.Panels)
local PassShop = require(script.Parent.PassShop)
local HatchPanel = require(script.Parent.HatchPanel)

local rgb = Color3.fromRGB
local T = Ui.T
local ON_C, WEAR_C, ACCENT = rgb(255, 170, 60), T.CASH, rgb(70, 190, 210)

local gui = Ui.new("ScreenGui", { Name = "CaptainLocker", ResetOnSpawn = false, DisplayOrder = 6, Parent = Players.LocalPlayer:WaitForChild("PlayerGui") })
local win = Ui.window(gui, { name = "CaptainLocker", title = "Captain's Locker", subtitle = "Turn your boat into a sea monster", accent = ACCENT, glyph = "⛵", size = Vector2.new(820, 560) })

local tab = "boat"
local refresh: (any) -> ()
local tabs = Ui.tabs(win.body, { Size = UDim2.new(1, 0, 0, 50) }, {
	{ "boat", "⛵", "Boat Parts", ACCENT },
	{ "outfit", "👑", "Outfits", rgb(200, 120, 255) },
}, function(id)
	tab = id
	if Store.state then
		refresh(Store.state)
	end
end)
local boost = Ui.label({ Position = UDim2.fromOffset(4, 54), Size = UDim2.new(1, -8, 0, 24), Text = "", TextColor3 = T.GOLD, Parent = win.body })

local function scroller(): ScrollingFrame
	local s = Ui.scroll({ Position = UDim2.fromOffset(0, 84), Size = UDim2.new(1, 0, 1, -84), AutomaticCanvasSize = Enum.AutomaticSize.Y, CanvasSize = UDim2.new(), Parent = win.body })
	Ui.new("UIListLayout", { Padding = UDim.new(0, 8), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = s })
	return s
end
local lists = { boat = scroller(), outfit = scroller() }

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

local built = false
local function build()
	built = true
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
	boost.Text = if tab == "outfit" then "Outfits are just for looks" elseif text == "" then "Put parts on to boost your boat" else "Your boat: " .. text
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

Ui.menuIcon(Hud.addMenuButton("Locker", "Locker", ACCENT, function()
	if win.isOpen() then
		win.close()
		return
	end
	Panels.close()
	PassShop.close()
	PassShop.closeEmotes()
	HatchPanel.close()
	if not built then
		build() -- the 3D previews are only made once someone looks
	end
	win.open()
	if Store.state then
		refresh(Store.state)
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
	if win.isOpen() and (OPENS[prompt.Name] or prompt:GetAttribute("Opens")) then
		win.close()
	end
end)

return {}
