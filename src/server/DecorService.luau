-- Base decorating on the server: checks every change, saves it in profile.decor and builds
-- the placed items into the owner's plot (so visitors see them too).
--   profile.decor      = { { k, id, zone, x, z, rot }, ... }   placed items
--   profile.decorOwned = { [itemId] = count }                   items bought / won
--   profile.decorNext  = next key for a placed item
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Decor = require(ReplicatedStorage.Shared.Decor)
local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local PlotService = require(script.Parent.PlotService)

local DecorService = {}

local RED = Color3.fromRGB(255, 110, 90)
local builtFor: { [Player]: Model } = {}

local function folderOf(plot: Model): Folder
	local f = plot:FindFirstChild("PlacedDecor")
	if not f then
		f = Instance.new("Folder")
		f.Name = "PlacedDecor"
		f.Parent = plot
	end
	return f :: Folder
end

-- The base's trim colour (the same one the Big Tank stand uses), for the kit's Accent parts.
local function accentOf(plot: Model): Color3?
	local tanks = plot:FindFirstChild("Tanks")
	local trim = tanks and tanks:FindFirstChild("BaseTrim", true) :: BasePart?
	return trim and trim.Color
end

-- Renames items saved under old ids (Decor.Alias) so they keep working after the kit swap.
local function migrate(profile)
	for old, new in Decor.Alias do
		local n = profile.decorOwned[old]
		if n then
			profile.decorOwned[new] = (profile.decorOwned[new] or 0) + n
			profile.decorOwned[old] = nil
		end
		for _, e in profile.decor do
			if e.id == old then
				e.id = new
			end
		end
	end
	-- drop anything placed that no longer exists, so one bad entry can't block the rest
	for i = #profile.decor, 1, -1 do
		if not Decor.Items[profile.decor[i].id] then
			table.remove(profile.decor, i)
		end
	end
end

local function buildOne(plot: Model, e)
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return
	end
	local m = Decor.build(e.id, accentOf(plot))
	m.Name = "Decor" .. e.k
	m:SetAttribute("DecorKey", e.k)
	m:SetAttribute("DecorId", e.id)
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanTouch = false
			d.CanQuery = true -- clickable in decorate mode
			if e.zone == "tank" then
				d.CanCollide = false
			end
		end
	end
	m:PivotTo(Decor.cframe(floor, e))
	m.Parent = folderOf(plot)
end

-- Rebuilds every placed item; one broken item can't stop the rest (or the base) loading.
-- Decor set banner: a strip above the base sign naming the complete Kit 2 zone sets.
local SET_ICON = { Shoreline = "Shoreline", Reef = "Reef", Shipwreck = "Shipwreck", Abyss = "Abyss" }
local function updateSetBanner(plot: Model, profile)
	local sets = Decor.completeSets(profile.decor)
	plot:SetAttribute("DecorSets", if #sets > 0 then table.concat(sets, ",") else nil)
	local strip = plot:FindFirstChild("SetBanner") :: BasePart?
	if #sets == 0 then
		if strip then
			strip:Destroy()
		end
		return
	end
	local sign = plot:FindFirstChild("Sign") :: BasePart?
	if not sign then
		return
	end
	if not strip then
		local s = Instance.new("Part")
		s.Name = "SetBanner"
		s.Anchored, s.CanCollide, s.CanQuery, s.CanTouch = true, false, false, false
		s.Size = Vector3.new(sign.Size.X * 0.8, 1.4, 0.3)
		s.CFrame = sign.CFrame * CFrame.new(0, sign.Size.Y / 2 + 0.9, 0)
		s.Color = Color3.fromRGB(30, 60, 110)
		local sg = Instance.new("SurfaceGui")
		sg.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		sg.PixelsPerStud = 30
		sg.LightInfluence = 0
		local t = Instance.new("TextLabel")
		t.Name = "Sets"
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundTransparency = 1
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextColor3 = Color3.fromRGB(255, 225, 120)
		t.TextStrokeTransparency = 0
		t.Parent = sg
		sg.Parent = s
		s.Parent = plot
		strip = s
	end
	local names = {}
	for _, set in sets do
		table.insert(names, SET_ICON[set] or set)
	end
	local label = (strip :: BasePart):FindFirstChild("Sets", true) :: TextLabel?
	if label then
		label.Text = "SET COMPLETE: " .. table.concat(names, " + ")
	end
end

function DecorService.render(player: Player)
	local plot = PlotService.getPlot(player)
	local profile = DataService.get(player)
	if not plot or not profile then
		return
	end
	migrate(profile)
	local f = folderOf(plot)
	f:ClearAllChildren()
	builtFor[player] = plot
	for _, e in profile.decor do
		local ok, err = pcall(buildOne, plot, e)
		if not ok then
			warn("[DecorService] couldn't build decor", e.id, err)
		end
	end
	pcall(updateSetBanner, plot, profile)
end

local function findEntry(profile, k: any): (any, number?)
	if type(k) ~= "number" then
		return nil, nil
	end
	for i, e in profile.decor do
		if e.k == k then
			return e, i
		end
	end
	return nil, nil
end

local function refuse(player: Player, reason: string?)
	Net.notify(player, reason or "Can't place that there", RED)
end

-- Every request is checked here: your plot, the right zone, an item you own, under the cap.
function DecorService.request(player: Player, action: any, a: any, b: any, c: any, d: any, e: any)
	local profile = DataService.get(player)
	local plot = PlotService.getPlot(player)
	if not profile or not plot then
		return
	end
	if action == "place" then
		local id, zone, x, z, rot = a, b, c, d, e
		if type(id) ~= "string" or not Decor.Items[id] then
			return refuse(player, "Unknown item")
		end
		if Decor.placedCount(profile.decor, id) >= (profile.decorOwned[id] or 0) then
			return refuse(player, "You don't have any more of those")
		end
		local entry = { id = id, zone = zone, x = x, z = z, rot = rot }
		local ok, reason = Decor.check(profile.decor, entry, nil, Decor.blockedOf(plot))
		if not ok then
			return refuse(player, reason)
		end
		entry.k = profile.decorNext
		profile.decorNext += 1
		table.insert(profile.decor, entry)
		pcall(buildOne, plot, entry)
	elseif action == "move" then
		local entry = findEntry(profile, a)
		if not entry then
			return refuse(player, "That item isn't placed")
		end
		local moved = { id = entry.id, zone = entry.zone, x = b, z = c, rot = d, k = entry.k }
		local ok, reason = Decor.check(profile.decor, moved, entry.k, Decor.blockedOf(plot))
		if not ok then
			return refuse(player, reason)
		end
		entry.x, entry.z, entry.rot = b, c, d
		local m = folderOf(plot):FindFirstChild("Decor" .. entry.k)
		local floor = plot:FindFirstChild("Floor") :: BasePart?
		if m and floor then
			m:PivotTo(Decor.cframe(floor, entry))
		else
			pcall(buildOne, plot, entry)
		end
	elseif action == "store" then
		local entry, i = findEntry(profile, a)
		if not entry or not i then
			return
		end
		table.remove(profile.decor, i)
		local m = folderOf(plot):FindFirstChild("Decor" .. entry.k)
		if m then
			m:Destroy()
		end
	else
		return
	end
	pcall(updateSetBanner, plot, profile)
	Net.dirty(player)
end

-- Decor Shop: buys one of an item into your Decor storage. Checks the id, today's price
-- (Featured items are discounted), your balance and a short cooldown. Works without a base.
local lastBuy: { [Player]: number } = {}
function DecorService.buy(player: Player, id: any)
	local profile = DataService.get(player)
	if not profile or type(id) ~= "string" then
		return
	end
	local amount, currency = Config.decorPrice(id)
	if not amount or not Decor.Items[id] then
		return refuse(player, "Unknown item")
	end
	local now = os.clock()
	if now - (lastBuy[player] or 0) < Config.Decor.BUY_COOLDOWN then
		return
	end
	lastBuy[player] = now
	local name = Decor.Items[id].name
	if currency == "gems" then
		if not Net.spendGems(profile, amount, true) then -- cosmetic: bought gems spend first
			return refuse(player, string.format("You need %d Seashells for the %s", amount, name))
		end
	else
		if profile.cash < amount then
			return refuse(player, "You need " .. Format.cash(amount) .. " for the " .. name)
		end
		profile.cash -= amount
	end
	profile.decorOwned[id] = (profile.decorOwned[id] or 0) + 1
	Net.notify(player, name .. " added to your Decor storage!", Color3.fromRGB(120, 230, 140))
	Net.dirty(player)
end

-- Studio testing: grant some of every item.
function DecorService.grantAll(player: Player, count: number?)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	for id in Decor.Items do
		profile.decorOwned[id] = (profile.decorOwned[id] or 0) + (count or 5)
	end
	Net.dirty(player)
end

-- Measure what stands on every plot (hatcheries, treadmill, Big Tank, stands...) so decor
-- keeps clear of it even if the layout changes.
local plots = workspace:WaitForChild("Map"):WaitForChild("Plots")
for _, plot in plots:GetChildren() do
	if plot:IsA("Model") then
		local ok, err = pcall(Decor.computeBlocked, plot)
		if not ok then
			warn("[DecorService] couldn't measure", plot.Name, err)
		end
	end
end

-- Build each player's decor when they claim a base (any time after joining); clear it when they leave.
PlotService.Claimed:Connect(function(player)
	DecorService.render(player)
end)
for _, player in Players:GetPlayers() do
	task.spawn(function()
		if PlotService.getPlot(player) and DataService.get(player) then
			DecorService.render(player)
		end
	end)
end
Players.PlayerRemoving:Connect(function(player)
	lastBuy[player] = nil
	local plot = builtFor[player]
	builtFor[player] = nil
	if plot then
		local f = plot:FindFirstChild("PlacedDecor")
		if f then
			f:ClearAllChildren()
		end
	end
end)

return DecorService
