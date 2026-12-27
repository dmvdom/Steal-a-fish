-- Teaches the small shops (shared/ShopTour).
--   * Walk up to a stand you haven't used yet and its keeper's card pops up at the bottom of the screen:
--     what the shop is for, in two short lines, and how to open it. Opening the stand (the server marks
--     it: ShopTourService) or "Got it" puts the card away.
--   * After the first-egg tutorial, the goal ribbon (Hud) and the arrows (World) lead you round the tour
--     stops one by one: ShopTips.stop() says which one is next.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Config = require(ReplicatedStorage.Shared.Config)
local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local ShopTour = require(ReplicatedStorage.Shared.ShopTour)
local Store = require(script.Parent.Store)
local Ui = require(script.Parent.Ui)

local ShopTips = {}

local player = Players.LocalPlayer
local T = Ui.T
local TOUR_RANGE = 190 -- the arrows only show round Shell Square and the bases behind it

local function root(): BasePart?
	local c = player.Character
	return c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function flat(a: Vector3, b: Vector3): number
	return Vector2.new(a.X - b.X, a.Z - b.Z).Magnitude
end

local function busy(): boolean
	return player:GetAttribute("Boating") or player:GetAttribute("Carrying") or player:GetAttribute("InMiniGame") or player:GetAttribute("InTitle") or false
end

-- on the home beach (Shell Square is the only place with these shops)
local function onBeach(p: Vector3): boolean
	return p.Z > Config.SAFE_Z - 6 and p.Z < 330 and p.Y < 45
end

-- the next stop of the tour while it is running and you are near the square; + stops done
function ShopTips.stop(): (any, number)
	local state = Store.state
	local r = root()
	if not state or not state.plot or (state.tutorial or 1) <= 6 or not r or busy() or not onBeach(r.Position) or flat(r.Position, HubLayout.center) > TOUR_RANGE then
		return nil, 0
	end
	local n, nextStop = ShopTour.progress(state.shopTour)
	return nextStop, n
end

---------------------------------------------------------------------------
-- The card
---------------------------------------------------------------------------
local W, H = 500, 150
local gui = Ui.new("ScreenGui", { Name = "ShopTips", ResetOnSpawn = false, DisplayOrder = 5, Parent = player:WaitForChild("PlayerGui") })
local card = Ui.card({ Name = "Card", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -96), Size = UDim2.fromOffset(W, H), Visible = false, Parent = gui }, T.SKY)
local fit = Ui.new("UIScale", { Parent = card })
local badge = Ui.icon({ Position = UDim2.fromOffset(14, 14), Size = UDim2.fromOffset(62, 62), Parent = card }, "🔧")
local title = Ui.label({ Position = UDim2.fromOffset(88, 10), Size = UDim2.new(1, -104, 0, 32), Text = "", TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 2.5, Parent = card })
local function line(y: number): TextLabel
	local l = Ui.label({ Position = UDim2.fromOffset(88, y), Size = UDim2.new(1, -104, 0, 19), Text = "", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = T.SAND, StrokeThickness = 1.5, Parent = card })
	return l
end
local lines = { line(46), line(70) }
local how = Ui.label({ Position = UDim2.fromOffset(16, 106), Size = UDim2.new(1, -170, 0, 24), Text = "", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = T.GOLD, Parent = card })
local shown: string? = nil
local put: { [string]: boolean } = {} -- cards put away with "Got it" this session

local function hide()
	if shown then
		shown = nil
		card.Visible = false
	end
end
Ui.button({ AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -14, 1, -12), Size = UDim2.fromOffset(132, 42), Text = "Got it", Parent = card }, T.CASH, function()
	if shown then
		put[shown] = true
	end
	hide()
end)

local function show(stand)
	shown = stand.id
	local area = gui.AbsoluteSize
	local s = math.clamp(math.min((area.X - 24) / W, area.Y / 430), 0.6, 1)
	badge.Text = stand.glyph
	title.Text = stand.keeper .. "  -  " .. stand.shop
	for i, l in lines do
		l.Text = stand.lines[i] or ""
	end
	how.Text = Ui.keyText("Walk closer and press E")
	card.Border.Color = stand.color
	card.Position = UDim2.new(0.5, 0, 1, 40)
	card.Visible = true
	fit.Scale = s
	TweenService:Create(card, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = UDim2.new(0.5, 0, 1, math.round(-96 * s)) }):Play()
end

task.spawn(function()
	while true do
		task.wait(0.25)
		local state, r = Store.state, root()
		if not state or not r or busy() or not onBeach(r.Position) or (state.tutorial or 1) <= 1 then
			hide()
			continue
		end
		local done = state.shopTour or {}
		local best, bestDist = nil, ShopTour.NEAR
		for _, stand in ShopTour.Stands do
			if not done[stand.id] and not put[stand.id] then
				-- the card on screen stays a little longer, so it doesn't flicker at the edge
				local d = flat(r.Position, stand.at) - (if stand.id == shown then 6 else 0)
				if d < bestDist then
					best, bestDist = stand, d
				end
			end
		end
		if not best then
			hide()
		elseif best.id ~= shown then
			show(best)
		end
	end
end)

return ShopTips
