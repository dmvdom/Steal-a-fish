-- Base decorating on the server: checks every change, saves it in profile.decor and builds
-- the placed items into the owner's plot (so visitors see them too).
--   profile.decor      = { { k, id, zone, x, z, rot }, ... }   placed items
--   profile.decorOwned = { [itemId] = count }                   items bought / won
--   profile.decorNext  = next key for a placed item
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Decor = require(ReplicatedStorage.Shared.Decor)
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

local function buildOne(plot: Model, e)
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return
	end
	local m = Decor.build(e.id)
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
function DecorService.render(player: Player)
	local plot = PlotService.getPlot(player)
	local profile = DataService.get(player)
	if not plot or not profile then
		return
	end
	local f = folderOf(plot)
	f:ClearAllChildren()
	builtFor[player] = plot
	for _, e in profile.decor do
		local ok, err = pcall(buildOne, plot, e)
		if not ok then
			warn("[DecorService] couldn't build decor", e.id, err)
		end
	end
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
