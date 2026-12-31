-- The humongous Big Tank at the back of every base (it replaced the beach shack), and the
-- Sell stand by the entrance. `ensure(plot)` adds both to a plot that doesn't have them yet,
-- so places saved with the old map get them too.
-- Runtime code relies on: BigTank(Water, Header.Count, PromptPart), SellStand(PromptPart).
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)
local SeaPlants = require(script.Parent.SeaPlants)
local P, D = Util.P, Util.D

local DARKWOOD = Color3.fromRGB(130, 90, 55)
local SAND = Color3.fromRGB(240, 220, 170)

-- tank box in plot space: x -25..25, z 26.5..43, sand top at y 4.25
local X0, X1, Z0, Z1 = -25, 25, 26.5, 43
local FLOOR_Y, H = 4.25, 18

local BigTank = {}

local function buildTank(plot: Model, at: (number, number, number) -> Vector3, accent: Color3)
	local m = Instance.new("Model")
	m.Name = "BigTank"
	m.ModelStreamingMode = Enum.ModelStreamingMode.Persistent -- clients need the bounds to show the fish
	local W, Dp = X1 - X0, Z1 - Z0
	local cz = (Z0 + Z1) / 2
	local midY = FLOOR_Y + H / 2

	-- stand (Blender ship-hull stand with portholes on the front, or plain parts) + sand
	local stand = Models.place("BigStand", CFrame.new(at(0, 0.8, cz)), nil, { accent = accent })
	if stand then
		Models.unpack(stand, m, { Glass = "PortholeGlass" })
	else
		P({ Name = "Stand", Size = Vector3.new(W + 2, 3, Dp + 2), Position = at(0, 2.3, cz), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = m })
		P({ Name = "StandTrim", Size = Vector3.new(W + 2.6, 0.5, Dp + 2.6), Position = at(0, 3.8, cz), Color = accent, Parent = m })
	end
	P({ Name = "Sand", Size = Vector3.new(W, 0.5, Dp), Position = at(0, 4, cz), Color = SAND, Material = Enum.Material.Sand, Parent = m })

	-- back wall (deep water colour, lighter towards the top) and the water itself
	P({ Name = "BackWall", Size = Vector3.new(W, H * 0.55, 0.6), Position = at(0, FLOOR_Y + H * 0.275, Z1), Color = Color3.fromRGB(20, 70, 140), Parent = m })
	P({ Name = "BackWallTop", Size = Vector3.new(W, H * 0.45, 0.6), Position = at(0, FLOOR_Y + H * 0.775, Z1), Color = Color3.fromRGB(40, 120, 190), Parent = m })
	D({ Name = "Water", Size = Vector3.new(W - 0.6, H - 0.6, Dp - 0.8), Position = at(0, midY - 0.3, cz), Color = Color3.fromRGB(70, 180, 235), Transparency = 0.86, CanQuery = false, CanTouch = false, Parent = m })

	-- glass front and sides (solid, so players can't walk in)
	-- plastic, not Glass: Roblox draws nothing see-through behind Glass, so the jellyfish were invisible
	P({ Name = "Glass", Size = Vector3.new(W, H, 0.4), Position = at(0, midY, Z0), Color = Color3.fromRGB(160, 225, 255), Material = Enum.Material.SmoothPlastic, Transparency = 0.9, CastShadow = false, Parent = m })
	for _, sx in { -1, 1 } do
		P({ Name = "SideGlass", Size = Vector3.new(0.4, H, Dp), Position = at(sx * X1, midY, cz), Color = Color3.fromRGB(160, 225, 255), Material = Enum.Material.SmoothPlastic, Transparency = 0.9, CastShadow = false, Parent = m })
	end

	-- frame: corner pillars and a top rim in the base's accent colour
	for _, sx in { -1, 1 } do
		for _, z in { Z0, Z1 } do
			P({ Name = "Pillar", Size = Vector3.new(1.4, H + 1, 1.4), Position = at(sx * X1, midY + 0.5, z), Color = accent, Parent = m })
		end
	end
	local topY = FLOOR_Y + H + 0.5
	P({ Name = "Rim", Size = Vector3.new(W + 1.4, 1, 1.4), Position = at(0, topY, Z0), Color = accent, Parent = m })
	P({ Name = "Rim", Size = Vector3.new(W + 1.4, 1, 1.4), Position = at(0, topY, Z1), Color = accent, Parent = m })
	for _, sx in { -1, 1 } do
		P({ Name = "Rim", Size = Vector3.new(1.4, 1, Dp), Position = at(sx * X1, topY, cz), Color = accent, Parent = m })
	end
	P({ Name = "BottomRim", Size = Vector3.new(W + 1.4, 0.8, 1.4), Position = at(0, FLOOR_Y + 0.2, Z0), Color = accent, Parent = m })

	-- header sign with the fish count
	local header = P({ Name = "Header", Size = Vector3.new(30, 5, 0.6), Position = at(0, topY + 3.2, Z0), Color = Color3.fromRGB(20, 50, 90), Parent = m })
	for _, sx in { -1, 1 } do
		P({ Name = "HeaderPost", Size = Vector3.new(0.8, 2.4, 0.8), Position = at(sx * 13, topY + 1.2, Z0), Color = accent, Parent = m })
	end
	Util.surfaceText(header, Enum.NormalId.Front, "BIG TANK  0/6", Color3.new(1, 1, 1), 30).Name = "Count"

	-- decorations inside: rocks, kelp against the back, coral, bubblers, a treasure chest
	local deco = Util.folder("Decor", m)
	local rng = Random.new(5)
	local rockCol = Color3.fromRGB(120, 115, 135)
	local rockColors = { Rock = rockCol, RockDark = rockCol:Lerp(Color3.new(0, 0, 0), 0.3), Crust = Color3.fromRGB(235, 130, 150), Moss = Color3.fromRGB(80, 160, 110) }
	for k, x in { -20, -9, 4, 17 } do
		local s = rng:NextNumber(1.6, 2.6)
		-- in front of the kelp, every other one turned round so they don't look copied
		local stand = CFrame.new(at(x, FLOOR_Y - 0.1, Z1 - 4.5)) * CFrame.Angles(0, if k % 2 == 0 then 0 else math.pi, 0)
		if SeaPlants.place("RockCluster", stand, Vector3.new(s * 2.2, s * 1.15, 2.8), k, deco, nil, rockColors) then
			continue
		end
		local base = at(x, FLOOR_Y, Z1 - 3)
		Util.cube(deco, base.X, base.Y, base.Z, s, rockCol)
		Util.cube(deco, base.X + s * 0.6, base.Y, base.Z + 0.6, s * 0.6, rockCol:Lerp(Color3.new(0, 0, 0), 0.15))
	end
	for k = 0, 9 do
		local x = X0 + 3 + k * 4.8 + rng:NextNumber(-1, 1)
		local h = rng:NextInteger(5, 11)
		-- tall kelp and low sea grass take turns along the back wall
		local tall = k % 3 ~= 1
		local stand = CFrame.new(at(x, FLOOR_Y, Z1 - 1.75)) * CFrame.Angles(0, if k % 2 == 0 then 0 else math.pi, 0)
		local size = if tall then Vector3.new(3.6, 4 + h * 0.85, 2.5) else Vector3.new(3, 3.4, 2.4)
		if SeaPlants.place(if tall then "KelpTall" else "SeaGrass", stand, size, k, deco, if tall then 2.2 else 6) then
			continue
		end
		for s = 0, h do
			local p = at(x + math.sin(s * 0.7 + k) * 0.35, FLOOR_Y + s * 1.2, Z1 - 1.4)
			D({ Name = "Kelp", Size = Vector3.new(0.9, 1.2, 0.9), Position = p + Vector3.new(0, 0.6, 0), Color = Color3.fromRGB(50, 150 + (s * 6) % 60, 70), Parent = deco })
		end
	end
	local corals = { Color3.fromRGB(255, 110, 150), Color3.fromRGB(255, 160, 70), Color3.fromRGB(180, 110, 255) }
	-- smooth coral, kept clear of the chest, the bubblers and the rocks: { id, x, z, size }
	local bushes = {
		{ "TubeCoral", -21.5, 32, Vector3.new(2.3, 2.7, 2.3) },
		{ "BranchCoral", -9.5, 31, Vector3.new(2.6, 2.9, 2.6) },
		{ "FanCoral", -2, 36.5, Vector3.new(4, 3.4, 1.3) },
		{ "TubeCoral", 2.5, 30.5, Vector3.new(1.9, 2, 1.9) },
		{ "BranchCoral", 7, 35, Vector3.new(2.3, 2.5, 2.3) },
		{ "FanCoral", 15, 33.5, Vector3.new(3.4, 3, 1.2) },
		{ "TubeCoral", 21.5, 34.5, Vector3.new(2.5, 3, 2.5) },
	}
	local planted = 0
	for k, b in bushes do
		local c = corals[(k % #corals) + 1]
		local tones = { Coral = c, CoralDeep = c:Lerp(Color3.new(0, 0, 0), 0.35), CoralTip = c:Lerp(Color3.new(1, 1, 1), 0.55), Rock = rockCol }
		if SeaPlants.place(b[1], CFrame.new(at(b[2], FLOOR_Y - 0.05, b[3])) * CFrame.Angles(0, if b[1] == "FanCoral" then (if k == 3 then -0.35 else 0.3) else k * 0.9, 0), b[4], k, deco, 2, tones) then
			planted += 1
		end
	end
	for k = 1, if planted > 0 then 0 else 7 do
		local x = rng:NextNumber(X0 + 3, X1 - 3)
		local z = rng:NextNumber(Z0 + 3, Z1 - 4)
		local c = corals[(k % #corals) + 1]
		local b = at(x, FLOOR_Y, z)
		Util.cube(deco, b.X, b.Y, b.Z, 1, c)
		Util.cube(deco, b.X + 0.5, b.Y + 1, b.Z, 0.8, c:Lerp(Color3.new(1, 1, 1), 0.2))
		Util.cube(deco, b.X - 0.5, b.Y + 1.4, b.Z + 0.3, 0.7, c)
	end
	local chest = at(-14, FLOOR_Y, cz + 2)
	-- the same chest the decor shop sells; two plain blocks only if its model isn't in the place
	local templates = game:GetService("ReplicatedStorage"):FindFirstChild("DecorTemplates")
	local hoard = templates and templates:FindFirstChild("DecorTreasureChest")
	if hoard then
		local model = hoard:Clone() :: Model
		model.Name = "Chest"
		for _, p in model:GetDescendants() do
			if p:IsA("BasePart") then
				p.Anchored = true
				p.CanCollide = false
				p.CanQuery = false
				p.CanTouch = false
				p.CastShadow = false
				if p:GetAttribute("Accent") then
					p.Color = accent
				end
			end
		end
		local box, size = model:GetBoundingBox()
		local stand = CFrame.new(chest + Vector3.new(0, size.Y / 2 - 0.05, 0)) * CFrame.Angles(0, math.rad(14), 0)
		model:PivotTo(stand * box:ToObjectSpace(model:GetPivot()))
		model.Parent = deco
	else
		D({ Name = "Chest", Size = Vector3.new(3, 1.8, 2), Position = chest + Vector3.new(0, 0.9, 0), Color = Color3.fromRGB(140, 85, 40), Material = Enum.Material.WoodPlanks, Parent = deco })
		D({ Name = "ChestLid", Size = Vector3.new(3.1, 0.6, 2.1), Position = chest + Vector3.new(0, 2, 0), Color = Color3.fromRGB(255, 200, 50), Material = Enum.Material.Foil, Parent = deco })
	end
	for _, x in { -6, 11 } do
		local bub = D({ Name = "Bubbler", Size = Vector3.new(1.2, 0.6, 1.2), Position = at(x, FLOOR_Y + 0.3, cz), Color = Color3.fromRGB(90, 90, 100), Parent = deco })
		-- a little vent of stones; the block only blows the bubbles then
		if SeaPlants.place("RockCluster", CFrame.new(at(x, FLOOR_Y - 0.1, cz)), Vector3.new(2.1, 0.8, 1.8), if x < 0 then 1 else 2, deco, nil, rockColors) then
			bub.Transparency = 1
		end
		local e = Instance.new("ParticleEmitter")
		e.Color = ColorSequence.new(Color3.fromRGB(220, 245, 255))
		e.Transparency = NumberSequence.new(0.3, 0.9)
		e.Size = NumberSequence.new(0.4, 0.7)
		e.Lifetime = NumberRange.new(3.5, 4.5)
		e.Speed = NumberRange.new(3.5, 4.5)
		e.SpreadAngle = Vector2.new(8, 8)
		e.Rate = 5
		e.EmissionDirection = Enum.NormalId.Top
		e.Parent = bub
	end
	local glow = D({ Name = "TankLight", Size = Vector3.new(1, 1, 1), Position = at(0, topY - 1.5, cz), Transparency = 1, Parent = m })
	local light = Instance.new("PointLight")
	light.Color = Color3.fromRGB(150, 220, 255)
	light.Range = 30
	light.Brightness = 1.2
	light.Parent = glow

	-- where players open the tank menu
	P({ Name = "PromptPart", Size = Vector3.new(1, 1, 1), Position = at(0, 6, Z0 - 1.5), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = m })
	m.PrimaryPart = m:FindFirstChild("Stand") :: BasePart
	m.Parent = plot
end

local function buildSellStand(plot: Model, at: (number, number, number) -> Vector3, accent: Color3)
	local m = Instance.new("Model")
	m.Name = "SellStand"
	local x, z = 24, -30
	-- Blender fish-market stall (customer side faces -X, sign board on top of the awning)
	local stall = Models.place("SellStand", CFrame.new(at(x, 0.8, z)), nil)
	if stall then
		Models.unpack(stall, m)
		local sign = P({ Name = "Sign", Size = Vector3.new(0.05, 2.3, 7), Position = at(x + 2.27, 0.8 + 12.15, z), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = m })
		Util.surfaceText(sign, Enum.NormalId.Left, "SELL FISH  $$$", Color3.fromRGB(255, 240, 120), 30)
		P({ Name = "PromptPart", Size = Vector3.new(1, 1, 1), Position = at(x - 3, 4, z), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = m })
		m.PrimaryPart = m:FindFirstChild("Wood") :: BasePart
		m.Parent = plot
		return
	end
	P({ Name = "Counter", Size = Vector3.new(4, 3.5, 9), Position = at(x, 2.55, z), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = m })
	P({ Name = "CounterTop", Size = Vector3.new(4.6, 0.5, 9.6), Position = at(x, 4.55, z), Color = Color3.fromRGB(255, 205, 60), Parent = m })
	for _, dz in { -4.2, 4.2 } do
		P({ Name = "Post", Size = Vector3.new(0.6, 6, 0.6), Position = at(x + 1.6, 7.8, z + dz), Color = DARKWOOD, Parent = m })
	end
	for k = 0, 4 do
		D({ Name = "Awning", Size = Vector3.new(5, 0.5, 2), Position = at(x, 11, z - 4 + k * 2), Color = if k % 2 == 0 then Color3.fromRGB(255, 80, 80) else Color3.new(1, 1, 1), Parent = m })
	end
	local sign = P({ Name = "Sign", Size = Vector3.new(0.4, 2.4, 9), Position = at(x - 2.2, 12.5, z), Color = Color3.fromRGB(30, 110, 50), Parent = m })
	Util.surfaceText(sign, Enum.NormalId.Left, "SELL FISH  $$$", Color3.fromRGB(255, 240, 120), 30)
	-- crates of fish on the counter
	for k, c in { Color3.fromRGB(255, 140, 60), Color3.fromRGB(80, 170, 255), Color3.fromRGB(255, 220, 80) } do
		D({ Name = "Fish", Size = Vector3.new(1.4, 0.6, 0.8), Position = at(x, 5.1, z - 3 + k * 1.6), Color = c, Parent = m })
	end
	P({ Name = "PromptPart", Size = Vector3.new(1, 1, 1), Position = at(x - 3, 4, z), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = m })
	m.PrimaryPart = m:FindFirstChild("Counter") :: BasePart
	m.Parent = plot
end

-- Decor Shop kiosk left of the entrance walkway (customer side faces the entrance, -Z), with one
-- Blender decor item on show. Runtime code relies on: DecorStand(PromptPart).
local function buildDecorStand(plot: Model, at: (number, number, number) -> Vector3, accent: Color3)
	local m = Instance.new("Model")
	m.Name = "DecorStand"
	local x, z = -14, -35
	local counter = P({ Name = "Counter", Size = Vector3.new(8, 3.4, 3), Position = at(x, 0.8 + 1.7, z), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = m })
	P({ Name = "CounterTop", Size = Vector3.new(8.6, 0.4, 3.6), Position = at(x, 0.8 + 3.6, z), Color = accent, Parent = m })
	for _, dx in { -3.7, 3.7 } do
		P({ Name = "Post", Size = Vector3.new(0.6, 7, 0.6), Position = at(x + dx, 0.8 + 3.5 + 3.4, z + 1.1), Color = DARKWOOD, Parent = m })
	end
	for k = 0, 4 do
		D({ Name = "Awning", Size = Vector3.new(1.8, 0.4, 4.4), Position = at(x - 3.6 + k * 1.8, 0.8 + 10.6, z - 0.2), Color = if k % 2 == 0 then accent else Color3.new(1, 1, 1), Parent = m })
	end
	local sign = P({ Name = "Sign", Size = Vector3.new(8.4, 2, 0.3), Position = at(x, 0.8 + 12, z - 1.4), Color = Color3.fromRGB(255, 150, 60), Parent = m })
	Util.surfaceText(sign, Enum.NormalId.Front, "DECOR SHOP", Color3.new(1, 1, 1), 30)
	-- an item from the Blender decor kit on the counter, if the templates are in the place
	local templates = game:GetService("ReplicatedStorage"):FindFirstChild("DecorTemplates")
	local show = templates and templates:FindFirstChild("DecorTreasureChest")
	if show then
		local item = show:Clone() :: Model
		item.Name = "Display"
		for _, p in item:GetDescendants() do
			if p:IsA("BasePart") then
				p.Anchored = true
				p.CanCollide = false
				p.CanQuery = false
				if p:GetAttribute("Accent") then
					p.Color = accent
				end
			end
		end
		item:PivotTo(CFrame.new(at(x + 1.8, 0.8 + 3.8, z)) * CFrame.Angles(0, math.rad(20), 0))
		item.Parent = m
	end
	P({ Name = "PromptPart", Size = Vector3.new(1, 1, 1), Position = at(x, 4, z - 2.5), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = m })
	m.PrimaryPart = counter
	m.Parent = plot
end

function BigTank.ensure(plot: Model, accent: Color3?)
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return
	end
	local cx, cz = floor.Position.X, floor.Position.Z
	local function at(x: number, y: number, z: number): Vector3
		return Vector3.new(cx + x, y, cz + z)
	end
	local col = accent
	if not col then
		local tanks = plot:FindFirstChild("Tanks")
		local trim = tanks and tanks:FindFirstChild("BaseTrim", true) :: BasePart?
		col = if trim then trim.Color else Color3.fromRGB(60, 150, 255)
	end
	if not plot:FindFirstChild("BigTank") then
		-- the shack used to stand here
		local decor = plot:FindFirstChild("Decor")
		if decor then
			for _, d in decor:GetChildren() do
				if d.Name == "Shack" or d.Name == "ShackDoor" or d.Name == "ShackWindow" or d.Name == "Roof" then
					d:Destroy()
				end
			end
		end
		buildTank(plot, at, col :: Color3)
	end
	if not plot:FindFirstChild("SellStand") then
		buildSellStand(plot, at, col :: Color3)
	end
	if not plot:FindFirstChild("DecorStand") then
		buildDecorStand(plot, at, col :: Color3)
	end
end

---------------------------------------------------------------------------
-- Big Tank skins (shared/TankSkins.luau, templates in ServerStorage.TankSkins). A skin
-- replaces the frame, stand, back wall, sand and glass look; the game keeps its own Water,
-- Header (Count), PromptPart, Decor and TankLight. The stock Sand and Glass stay as invisible
-- parts so decor placement raycasts and the glass collision work the same under every skin.
-- Everything else of the stock look is parked in ServerStorage while a skin is on.
---------------------------------------------------------------------------
local ServerStorage = game:GetService("ServerStorage")
local TankSkins = require(game:GetService("ReplicatedStorage").Shared.TankSkins)

local SKIN_ORIGIN = Vector3.new(0, 0.8, (Z0 + Z1) / 2) -- plot space, see TankSkins.luau
local KEEP = { Water = true, Header = true, PromptPart = true, Decor = true, TankLight = true, TierDress = true, Skin = true, Sand = true, Glass = true, SideGlass = true }
local HIDE = { Sand = true, Glass = true, SideGlass = true }
local stashOf: { [Model]: Folder } = {}

local function setStockHidden(tank: Model, hidden: boolean)
	for _, c in tank:GetChildren() do
		if HIDE[c.Name] and c:IsA("BasePart") then
			if c:GetAttribute("StockT") == nil then
				c:SetAttribute("StockT", c.Transparency)
			end
			c.Transparency = if hidden then 1 else c:GetAttribute("StockT") :: number
		end
	end
end

local function partsNamed(model: Instance, names: { string }?): { BasePart }
	local out = {}
	if not names then
		return out
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and table.find(names, d.Name) then
			table.insert(out, d)
		end
	end
	return out
end

-- Puts skin `id` on this plot's Big Tank (nil or a skin without a template: the stock look).
-- Returns true if a skin model was applied.
function BigTank.applySkin(plot: Model, id: string?): boolean
	local tank = plot:FindFirstChild("BigTank") :: Model?
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not tank or not floor then
		return false
	end
	local def = id and TankSkins[id]
	local folder = ServerStorage:FindFirstChild("TankSkins")
	local template = def and folder and folder:FindFirstChild(def.model)
	local old = tank:FindFirstChild("Skin")
	if old then
		old:Destroy()
	end

	if not template then
		local stash = stashOf[plot]
		if stash then
			for _, c in stash:GetChildren() do
				c.Parent = tank
			end
			stash:Destroy()
			stashOf[plot] = nil
		end
		setStockHidden(tank, false)
		tank.PrimaryPart = (tank:FindFirstChild("Stand") or tank:FindFirstChild("Water")) :: BasePart?
		return false
	end

	-- park the stock frame, stand, back wall, rims...
	local stash = stashOf[plot]
	if not stash then
		stash = Instance.new("Folder")
		stash.Name = "TankStock_" .. plot.Name .. "_" .. tostring(plot:GetAttribute("Index") or "")
		stash.Parent = ServerStorage
		stashOf[plot] = stash
	end
	for _, c in tank:GetChildren() do
		if not KEEP[c.Name] then
			c.Parent = stash
		end
	end
	setStockHidden(tank, true)
	tank.PrimaryPart = tank:FindFirstChild("Water") :: BasePart?

	local skin = (template :: Model):Clone()
	skin.Name = "Skin"
	skin:SetAttribute("SkinId", id)
	local tint = def.glassTint and Color3.fromRGB(def.glassTint[1], def.glassTint[2], def.glassTint[3])
	local tanks = plot:FindFirstChild("Tanks")
	local trim = tanks and tanks:FindFirstChild("BaseTrim", true) :: BasePart?
	for _, d in skin:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanTouch = false
			if trim and d:GetAttribute("Accent") then
				d.Color = trim.Color -- the base's trim colour (tiki paint, sunset bands)
			end
			if d.Name == "Glass" or d.Name == "SideGlass" or d.Name == "PortholeGlass" then
				d.CastShadow = false
				d.CanQuery = false
				if d.Name ~= "PortholeGlass" then
					-- plastic (see the stock panes); it covers more than Glass did, so much clearer
					d.Material = Enum.Material.SmoothPlastic
					d.Transparency = 1 - (1 - (def.glassTransparency or d.Transparency)) * 0.3
					d.Color = tint or d.Color
				end
			end
		end
	end
	-- signature effects: Neon glow parts with a light, sparkles on the rich ones
	local glow = def.glow
	if glow then
		local col = Color3.fromRGB(glow.color[1], glow.color[2], glow.color[3])
		local lit = {}
		for _, p in partsNamed(skin, glow.parts) do
			p.Material = Enum.Material.Neon
			if (not glow.main or p.Name == glow.main) and not lit[p.Name] then
				lit[p.Name] = true
				local light = Instance.new("PointLight")
				light.Color = col
				light.Range = glow.range or 8
				light.Brightness = 1.5
				light.Parent = p
			end
		end
	end
	for _, p in partsNamed(skin, def.sparkle) do
		local s = Instance.new("Sparkles")
		s.SparkleColor = Color3.fromRGB(255, 230, 140)
		s.Parent = p
	end
	skin:PivotTo(CFrame.new(floor.Position.X + SKIN_ORIGIN.X, SKIN_ORIGIN.Y, floor.Position.Z + SKIN_ORIGIN.Z))
	skin.Parent = tank
	return true
end

---------------------------------------------------------------------------
-- Fish tank themes (shared/FishPerks.luau Themes): a rare fish in the Big Tank tints the Water,
-- recolours the TankLight, adds sparkles and a badge. Works on top of any skin (Water and
-- TankLight are kept by every skin). nil restores the stock look.
---------------------------------------------------------------------------
local FishPerks = require(game:GetService("ReplicatedStorage").Shared.FishPerks)

local function rgb(t: { number }): Color3
	return Color3.fromRGB(t[1], t[2], t[3])
end

function BigTank.applyTheme(plot: Model, theme: string?)
	local tank = plot:FindFirstChild("BigTank") :: Model?
	local water = tank and tank:FindFirstChild("Water") :: BasePart?
	if not tank or not water then
		return
	end
	if (tank:GetAttribute("FishTheme") or "") == (theme or "") then
		return
	end
	tank:SetAttribute("FishTheme", theme)
	local lightPart = tank:FindFirstChild("TankLight")
	local light = lightPart and lightPart:FindFirstChildOfClass("PointLight")
	if water:GetAttribute("StockColor") == nil then
		water:SetAttribute("StockColor", water.Color)
		water:SetAttribute("StockWaterT", water.Transparency)
		if light then
			water:SetAttribute("StockLight", light.Color)
		end
	end
	for _, name in { "ThemeFx", "ThemeBadge" } do
		local old = water:FindFirstChild(name)
		if old then
			old:Destroy()
		end
	end
	local def = theme and FishPerks.Themes[theme]
	-- the glass panes (stock or skin) are what you actually see: tint them too
	for _, d in tank:GetDescendants() do
		if d:IsA("BasePart") and (d.Name == "Glass" or d.Name == "SideGlass") then
			if d:GetAttribute("ThemeStockColor") == nil then
				d:SetAttribute("ThemeStockColor", d.Color)
			end
			local stock = d:GetAttribute("ThemeStockColor") :: Color3
			d.Color = if def then stock:Lerp(rgb(def.water), 0.75) else stock
		end
	end
	if not def then
		water.Color = water:GetAttribute("StockColor") :: Color3
		water.Transparency = water:GetAttribute("StockWaterT") :: number
		if light then
			light.Color = (water:GetAttribute("StockLight") or light.Color) :: Color3
			light.Brightness = 1.2
		end
		return
	end
	water.Color = rgb(def.water)
	water.Transparency = 0.92
	if light then
		light.Color = rgb(def.glow)
		light.Brightness = 0.6 -- 2 washed the fish and the back wall out
	end
	local fx = Instance.new("ParticleEmitter")
	fx.Name = "ThemeFx"
	fx.Color = ColorSequence.new(rgb(def.sparkle))
	fx.LightEmission = 0.4 -- (at 1 they add up to white over pale fish)
	fx.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(0.5, 0.35), NumberSequenceKeypoint.new(1, 0) })
	fx.Transparency = NumberSequence.new(0.2)
	fx.Lifetime = NumberRange.new(2, 4)
	fx.Speed = NumberRange.new(0.5, 1.5)
	fx.SpreadAngle = Vector2.new(180, 180)
	fx.Rate = 10
	fx.Parent = water
	local badge = Instance.new("BillboardGui")
	badge.Name = "ThemeBadge"
	badge.Size = UDim2.fromOffset(170, 30)
	-- low on the front glass (the Header sign covers the top edge)
	badge.StudsOffsetWorldSpace = Vector3.new(0, -water.Size.Y / 2 + 2.5, -water.Size.Z / 2 - 0.8)
	badge.MaxDistance = 90
	badge.AlwaysOnTop = false
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundColor3 = Color3.fromRGB(15, 25, 45)
	label.BackgroundTransparency = 0.25
	label.Font = Enum.Font.FredokaOne
	label.TextScaled = true
	label.TextColor3 = rgb(def.glow)
	label.Text = "✨ " .. def.label
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.5, 0)
	corner.Parent = label
	local stroke = Instance.new("UIStroke")
	stroke.Color = rgb(def.glow)
	stroke.Thickness = 1.5
	stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	stroke.Parent = label
	label.Parent = badge
	badge.Parent = water
end

return BigTank
