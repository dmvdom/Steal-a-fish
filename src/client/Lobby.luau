-- Shell Square on the client (Fun lobby step 3):
--   * spins and bobs the egg on the Golden Egg Fountain (the server picks which egg)
--   * the Egg Odds Wall: highlights one egg row at a time and shows the fish that egg can
--     hatch (pictures, rarest first) with each fish's chance, from Config.fishChance, and the
--     chance of every fish size, from FishSize.Tiers
-- Everything is rebuilt if the plaza streams out and back in.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local FishBuilder = require(ReplicatedStorage.Shared.FishBuilder)
local FishSize = require(ReplicatedStorage.Shared.FishSize)

local Lobby = {}

local function square(): Instance?
	local map = workspace:FindFirstChild("Map")
	return map and map:FindFirstChild("ShellSquare")
end

---------------------------------------------------------------------------
-- fountain egg spin
---------------------------------------------------------------------------
local basePivot: { [Model]: CFrame } = setmetatable({}, { __mode = "k" }) :: any

RunService.RenderStepped:Connect(function()
	local sq = square()
	local fountain = sq and sq:FindFirstChild("GoldenEggFountain")
	if not fountain then
		return
	end
	local t = os.clock()
	for _, name in { "ShowEgg", "GoldEgg" } do
		local m = fountain:FindFirstChild(name)
		if m and m:IsA("Model") then
			local base = basePivot[m]
			if not base then
				base = m:GetPivot()
				basePivot[m] = base
			end
			m:PivotTo(base * CFrame.new(0, 0.4 + math.sin(t * 1.6) * 0.35, 0) * CFrame.Angles(0, t * 0.9, 0))
		end
	end
end)

---------------------------------------------------------------------------
-- odds wall pictures
---------------------------------------------------------------------------
local PER_PAGE = 7
local CYCLE = 5 -- seconds per egg

local function chanceText(p: number): string
	if p >= 0.095 then
		return string.format("%d%%", math.floor(p * 100 + 0.5))
	elseif p >= 0.01 then
		return string.format("%.1f%%", p * 100)
	end
	return "1 in " .. math.floor(1 / p + 0.5)
end

-- the fish a home-world egg of this rarity can hatch, rarest first
local function fishFor(rarity: string): { { name: string, rarity: string, p: number } }
	local list = {}
	for _, f in Config.Fish do
		if f.world == 1 then
			local p = Config.fishChance(rarity, f.name)
			if p > 0 then
				table.insert(list, { name = f.name, rarity = f.rarity, p = p })
			end
		end
	end
	table.sort(list, function(a, b)
		local ra, rb = Config.rarityIndex(a.rarity), Config.rarityIndex(b.rarity)
		if ra ~= rb then
			return ra > rb
		end
		return a.p < b.p
	end)
	return list
end

local function fishViewport(parent: Instance, fishName: string): ViewportFrame
	local vp = Instance.new("ViewportFrame")
	vp.BackgroundTransparency = 1
	vp.Size = UDim2.fromScale(1, 0.66)
	vp.Ambient = Color3.fromRGB(210, 210, 210)
	vp.LightColor = Color3.new(1, 1, 1)
	vp.Parent = parent
	local cam = Instance.new("Camera")
	cam.FieldOfView = 35
	cam.Parent = vp
	vp.CurrentCamera = cam
	local ok, m = pcall(FishBuilder.build, fishName, "Normal")
	if not ok or not m then
		return vp
	end
	if m:GetAttribute("TopView") then
		m:PivotTo(CFrame.Angles(math.rad(-65), math.rad(20), 0))
	else
		m:PivotTo(CFrame.Angles(0, math.rad(FishBuilder.cardYaw(m)), 0))
	end
	m.Parent = vp
	local _, size = m:GetBoundingBox()
	local d = math.max(size.X, size.Y, size.Z) * 1.45 + 1
	cam.CFrame = CFrame.lookAt(Vector3.new(0, size.Y * 0.2, -d), Vector3.zero)
	return vp
end

local function text(parent: Instance, s: string, y: number, h: number, c: Color3): TextLabel
	local t = Instance.new("TextLabel")
	t.BackgroundTransparency = 1
	t.Position = UDim2.fromScale(0, y)
	t.Size = UDim2.fromScale(1, h)
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextColor3 = c
	t.TextStrokeTransparency = 0
	t.Text = s
	t.Parent = parent
	return t
end

-- one page per egg rarity, built the first time it's shown
local function buildPage(holder: Instance, rarity: string): Frame
	local page = Instance.new("Frame")
	page.Name = "Page_" .. rarity
	page.BackgroundTransparency = 1
	page.Size = UDim2.fromScale(1, 1)
	page.Parent = holder
	local list = fishFor(rarity)
	local more = #list - PER_PAGE
	local caption = string.format("A %s CAN HATCH%s", string.upper(Config.ClamNames[rarity] or rarity), if more > 0 then string.format(" (rarest %d of %d)", PER_PAGE, #list) else ":")
	text(page, caption, 0, 0.16, Config.Rarities[rarity].color)
	for i = 1, math.min(PER_PAGE, #list) do
		local f = list[i]
		local cell = Instance.new("Frame")
		cell.BackgroundColor3 = Config.Rarities[f.rarity].color
		cell.BackgroundTransparency = 0.8
		cell.BorderSizePixel = 0
		cell.Position = UDim2.fromScale((i - 1) / PER_PAGE + 0.005, 0.18)
		cell.Size = UDim2.fromScale(1 / PER_PAGE - 0.01, 0.82)
		cell.Parent = page
		local corner = Instance.new("UICorner")
		corner.CornerRadius = UDim.new(0.08, 0)
		corner.Parent = cell
		fishViewport(cell, f.name)
		text(cell, f.name, 0.64, 0.17, Config.Rarities[f.rarity].color)
		text(cell, chanceText(f.p), 0.81, 0.17, Color3.new(1, 1, 1))
	end
	return page
end

-- a strip under the egg table: the size chances, the same for every egg
local function buildSizes(parent: Instance)
	local row = Instance.new("Frame")
	row.Name = "Sizes"
	row.BackgroundColor3 = Color3.fromRGB(12, 18, 36)
	row.BackgroundTransparency = 0.25
	row.BorderSizePixel = 0
	row.Position = UDim2.fromScale(0.02, 0.619)
	row.Size = UDim2.fromScale(0.96, 0.076)
	row.Parent = parent
	local cells: { { any } } = { { "FISH SIZE", "or bigger", Color3.fromRGB(150, 210, 255) } }
	for _, tier in FishSize.Tiers do
		if tier.shout then
			table.insert(cells, { tier.shout, "1 in " .. tier.odds, tier.top })
		end
	end
	for i, c in cells do
		local cell = Instance.new("Frame")
		cell.BackgroundTransparency = 1
		cell.Position = UDim2.fromScale((i - 1) / #cells + 0.004, 0)
		cell.Size = UDim2.fromScale(1 / #cells - 0.008, 1)
		cell.Parent = row
		text(cell, c[1], 0.02, 0.5, c[3])
		text(cell, c[2], 0.5, 0.48, Color3.new(1, 1, 1))
	end
end

-- The pictures get their own SurfaceGui in PlayerGui, laid over the wall's screen: a ViewportFrame
-- inside a SurfaceGui that lives in the map draws nothing. (Also sharper than the wall's own text.)
local pics = Instance.new("SurfaceGui")
pics.Name = "OddsWallPictures"
pics.ResetOnSpawn = false
pics.Active = false
pics.LightInfluence = 0
pics.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
pics.PixelsPerStud = 90
pics.ZOffset = 0.5
pics.MaxDistance = 90
pics.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

local current = 1
local lastSwitch = 0

task.spawn(function()
	while true do
		task.wait(0.5)
		pcall(function()
			local sq = square()
			local wall = sq and sq:FindFirstChild("OddsWall")
			local screen = wall and wall:FindFirstChild("Screen")
			local gui = screen and screen:FindFirstChild("Gui")
			if not gui then
				return
			end
			pics.Adornee = screen :: BasePart -- the wall can stream out and come back as a new part
			pics.Face = (gui :: SurfaceGui).Face
			local hint = gui:FindFirstChild("Hint") :: TextLabel?
			if hint then
				hint.Visible = false -- the size chances go there
			end
			local holder = pics:FindFirstChild("Pictures")
			if not holder then
				holder = Instance.new("Frame")
				holder.Name = "Pictures"
				holder.BackgroundTransparency = 1
				holder.Position = UDim2.fromScale(0.02, 0.7)
				holder.Size = UDim2.fromScale(0.96, 0.29)
				holder.Parent = pics
				buildSizes(pics)
				lastSwitch = 0
			end
			local now = os.clock()
			if now - lastSwitch < CYCLE then
				return
			end
			if lastSwitch > 0 then
				current = current % #Config.RarityOrder + 1
			end
			lastSwitch = now
			local rarity = Config.RarityOrder[current]
			for _, r in Config.RarityOrder do
				local row = gui:FindFirstChild("Egg_" .. r)
				if row then
					row.BackgroundTransparency = if r == rarity then 0.55 else 1
				end
			end
			local page = holder:FindFirstChild("Page_" .. rarity) or buildPage(holder, rarity)
			for _, p in holder:GetChildren() do
				if p:IsA("Frame") then
					p.Visible = p == page
				end
			end
		end)
	end
end)

---------------------------------------------------------------------------
-- stalls (step 4): hut and statue prompts open their panels; the statue shows your rebirth
-- progress and lights up when you can afford it (the Daily Chest is a HUD button: client/Hud)
---------------------------------------------------------------------------
local ProximityPromptService = game:GetService("ProximityPromptService")
local Panels = require(script.Parent.Panels)
local Store = require(script.Parent.Store)
local Format = require(ReplicatedStorage.Shared.Format)

ProximityPromptService.PromptTriggered:Connect(function(prompt)
	local opens = prompt:GetAttribute("Opens")
	if opens == "Decor" then
		Panels.openDecorShop()
	elseif opens == "Shop" then
		Panels.close()
		Panels.toggle("Shop")
	elseif opens == "Smoothies" then
		Panels.openPotions()
	elseif opens == "SellFish" then
		Panels.openFish("inv")
	end
end)

local function label(holder: BasePart, name: string): TextLabel
	local bb = holder:FindFirstChild(name) :: BillboardGui?
	if not bb then
		bb = Instance.new("BillboardGui")
		bb.Name = name
		bb.Size = UDim2.fromScale(10, 2.2)
		bb.StudsOffset = Vector3.new(0, 5, 0)
		bb.MaxDistance = 90
		bb.LightInfluence = 0
		local t = Instance.new("TextLabel")
		t.Name = "T"
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundTransparency = 1
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextStrokeTransparency = 0
		t.TextColor3 = Color3.new(1, 1, 1)
		t.Parent = bb
		bb.Parent = holder
	end
	return (bb :: BillboardGui):FindFirstChild("T") :: TextLabel
end

task.spawn(function()
	while true do
		task.wait(0.5)
		pcall(function()
			local sq = square()
			local state = Store.state
			if not sq or not state then
				return
			end
			-- Rebirth Statue
			local statue = sq:FindFirstChild("RebirthStatue")
			local anchor = statue and statue:FindFirstChild("PromptAnchor") :: BasePart?
			if statue and anchor then
				local cost = state.rebirthCost or Config.rebirthCost(state.rebirths or 0)
				local ready = state.cash >= cost
				local t = label(anchor, "Progress")
				t.Text = if ready
					then string.format("REBIRTH %d READY!", (state.rebirths or 0) + 1)
					else string.format("Rebirth %d: %s / %s", (state.rebirths or 0) + 1, Format.cash(state.cash), Format.cash(cost))
				t.TextColor3 = if ready then Color3.fromRGB(255, 215, 70) else Color3.new(1, 1, 1)
				local glow = anchor:FindFirstChild("Glow") :: PointLight?
				if not glow then
					glow = Instance.new("PointLight")
					glow.Name = "Glow"
					glow.Color = Color3.fromRGB(255, 210, 80)
					glow.Range = 18
					glow.Brightness = 3
					glow.Parent = anchor
				end
				(glow :: PointLight).Enabled = ready
				for _, p in statue:GetDescendants() do
					if p:IsA("BasePart") and (p.Name == "Gold" or p.Name == "Fish") then
						if p:GetAttribute("BaseColor") == nil then
							p:SetAttribute("BaseColor", p.Color)
						end
						p.Color = if ready then Color3.fromRGB(255, 215, 70) else p:GetAttribute("BaseColor")
					end
				end
			end
		end)
	end
end)

return Lobby
