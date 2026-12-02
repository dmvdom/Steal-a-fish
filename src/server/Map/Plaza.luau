-- Shell Square: the plaza at spawn in the middle of the home beach (positions in
-- shared/HubLayout). Greybox for now: the boardwalk deck, the Golden Egg Fountain, the
-- "STEAL A FISH" spawn arch, signposts to the areas, and marked spots for the boards, huts,
-- Daily Chest, Rebirth Statue and portals that later steps fill in.
-- Built at runtime (Plaza.ensure, from init.server), so a saved map can never block it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Format = require(ReplicatedStorage.Shared.Format)
local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB
local Plaza = {}

local WOOD = rgb(190, 140, 90)
local WOOD_D = rgb(150, 105, 65)
local STONE = rgb(230, 215, 180)
local GOLD = rgb(255, 200, 50)

local function disc(f: Instance, top: Vector3, radius: number, thick: number, color: Color3, mat: Enum.Material?, name: string?): BasePart
	return P({
		Name = name or "Disc",
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(thick, radius * 2, radius * 2),
		CFrame = CFrame.new(top - Vector3.new(0, thick / 2, 0)) * CFrame.Angles(0, 0, math.rad(90)),
		Color = color,
		Material = mat or Enum.Material.SmoothPlastic,
		Parent = f,
	})
end

local function sign(f: Instance, cf: CFrame, size: Vector3, text: string, bg: Color3, fg: Color3, ppsd: number?): (BasePart, TextLabel)
	local board = P({ Name = "Sign", Size = size, CFrame = cf, Color = bg, Parent = f })
	local t = Util.surfaceText(board, Enum.NormalId.Front, text, fg, ppsd or 25)
	return board, t
end

-- a labelled placeholder pad for something a later step builds
local function spot(f: Instance, name: string, cf: CFrame, size: Vector2, label: string, y: number)
	local m = Instance.new("Model")
	m.Name = name
	local base = cf + Vector3.new(0, y, 0)
	D({ Name = "SpotPad", Size = Vector3.new(size.X, 0.12, size.Y), CFrame = base + Vector3.new(0, 0.06, 0), Color = rgb(255, 255, 255), Material = Enum.Material.SmoothPlastic, Transparency = 0.55, Parent = m })
	for _, side in { -1, 1 } do
		D({ Name = "SpotEdge", Size = Vector3.new(0.3, 0.14, size.Y), CFrame = base * CFrame.new(side * size.X / 2, 0.07, 0), Color = GOLD, Material = Enum.Material.Neon, Parent = m })
	end
	local post = D({ Name = "SpotPost", Size = Vector3.new(0.4, 4, 0.4), CFrame = base * CFrame.new(0, 2, size.Y / 2 - 0.3), Color = WOOD_D, Parent = m })
	local _, t = sign(m, base * CFrame.new(0, 4.6, size.Y / 2 - 0.3), Vector3.new(math.min(size.X, 8), 1.6, 0.2), label, rgb(30, 40, 70), rgb(255, 240, 180), 30)
	t.Parent.Parent.CanCollide = false
	local _ = post
	m:SetAttribute("Spot", name)
	m.Parent = f
end

-- A tall board on two posts with a title and ROWS text rows; LobbyService fills the rows.
-- The screen faces the fountain (cf looks at it).
local ROWS = 9
Plaza.boardRows = ROWS
local function board(f: Instance, name: string, cf: CFrame, title: string, color: Color3, y: number): Model
	local m = Instance.new("Model")
	m.Name = name
	local base = cf + Vector3.new(0, y, 0)
	for _, side in { -1, 1 } do
		P({ Name = "BoardPost", Size = Vector3.new(0.9, 14, 0.9), CFrame = base * CFrame.new(side * 4.9, 7, 0.4), Color = WOOD_D, Material = Enum.Material.Wood, Parent = m })
	end
	P({ Name = "BoardFrame", Size = Vector3.new(10.4, 11.4, 0.6), CFrame = base * CFrame.new(0, 8.3, 0.25), Color = color, Parent = m })
	local screen = P({ Name = "Screen", Size = Vector3.new(9.6, 10.6, 0.3), CFrame = base * CFrame.new(0, 8.3, -0.2), Color = rgb(20, 28, 50), Parent = m })
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Gui"
	gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 40
	gui.LightInfluence = 0
	local function label(n: string, pos: number, h: number, text: string, c: Color3)
		local t = Instance.new("TextLabel")
		t.Name = n
		t.BackgroundTransparency = 1
		t.Position = UDim2.new(0.04, 0, pos, 0)
		t.Size = UDim2.new(0.92, 0, h, 0)
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextColor3 = c
		t.TextStrokeTransparency = 0
		t.TextXAlignment = Enum.TextXAlignment.Left
		t.Text = text
		t.Parent = gui
	end
	label("Title", 0.02, 0.13, title, color:Lerp(Color3.new(1, 1, 1), 0.35))
	for i = 1, ROWS do
		label("Row" .. i, 0.17 + (i - 1) * 0.09, 0.08, "", Color3.new(1, 1, 1))
	end
	gui.Parent = screen
	m:SetAttribute("Board", name)
	m.Parent = f
	return m
end

function Plaza.ensure(map: Instance): Folder
	local existing = map:FindFirstChild("ShellSquare")
	if existing then
		return existing :: Folder
	end
	local f = Instance.new("Folder")
	f.Name = "ShellSquare"
	local lift = Models.groundLift()
	local y = HubLayout.deckTop + lift -- deck top
	local C = HubLayout.center
	local R = HubLayout.radius

	-- the deck: a round boardwalk with a stone rim and plank rings
	disc(f, Vector3.new(C.X, y, C.Z), R, y + 0.4, WOOD, Enum.Material.WoodPlanks, "Deck")
	disc(f, Vector3.new(C.X, y - 0.05, C.Z), R + 1.2, y + 0.3, STONE, Enum.Material.Slate, "Rim")
	for k = 1, 3 do
		local ring = disc(f, Vector3.new(C.X, y + 0.04 * k, C.Z), R - 6 * k, 0.1, if k % 2 == 0 then WOOD else WOOD_D, Enum.Material.WoodPlanks, "PlankRing")
		ring.CanCollide = false
	end

	-- the Golden Egg Fountain (the egg goes live in step 3)
	local fo = HubLayout.fountain
	local fp = Vector3.new(fo.pos.X, y, fo.pos.Z)
	local fountain = Instance.new("Model")
	fountain.Name = "GoldenEggFountain"
	disc(fountain, fp + Vector3.new(0, 2.4, 0), fo.radius, 2.4, STONE, Enum.Material.Slate, "Basin")
	local water = disc(fountain, fp + Vector3.new(0, 2.5, 0), fo.radius - 1, 0.3, rgb(80, 190, 240), Enum.Material.Glass, "Water")
	water.Transparency = 0.25
	water.CanCollide = false
	P({ Name = "Pillar", Size = Vector3.new(3, 6, 3), Position = fp + Vector3.new(0, 5, 0), Color = STONE, Material = Enum.Material.Slate, Parent = fountain })
	-- a blocky golden egg on top (rows of cubes, widest low down)
	local rows = { { 3.2, 0 }, { 4.4, 1.6 }, { 4.8, 3.2 }, { 4.4, 4.8 }, { 3.6, 6.2 }, { 2.4, 7.4 } }
	for _, r in rows do
		D({ Name = "Egg", Size = Vector3.new(r[1], 1.6, r[1]), Position = fp + Vector3.new(0, 8.8 + r[2], 0), Color = GOLD, Material = Enum.Material.SmoothPlastic, CanCollide = true, Parent = fountain })
	end
	local glow = D({ Name = "EggGlow", Size = Vector3.new(1, 1, 1), Position = fp + Vector3.new(0, 13, 0), Transparency = 1, Parent = fountain })
	local light = Instance.new("PointLight")
	light.Color = GOLD
	light.Range = 22
	light.Brightness = 2
	light.Parent = glow
	for k = 0, 3 do
		local a = k * math.pi / 2
		D({ Name = "Spout", Size = Vector3.new(0.8, 3, 0.8), Position = fp + Vector3.new(math.cos(a) * 3.2, 4.5, math.sin(a) * 3.2), Color = rgb(150, 220, 255), Material = Enum.Material.Glass, Transparency = 0.4, Parent = fountain })
	end
	fountain.Parent = f

	-- spawn: a pad facing the sea; the old hub spawn (under the fountain) is switched off
	local sp = HubLayout.spawn
	local pad = P({ Class = "SpawnLocation", Name = "PlazaSpawn", Size = Vector3.new(10, 0.4, 10), CFrame = CFrame.new(sp.Position.X, y + 0.2, sp.Position.Z) * sp.Rotation, Color = rgb(80, 200, 255), Material = Enum.Material.Neon, Transparency = 0.35, Parent = f }) :: SpawnLocation
	pad.Neutral = true
	pad.Duration = 0
	local decal = pad:FindFirstChildOfClass("Decal")
	if decal then
		decal:Destroy()
	end
	local old = map:FindFirstChild("HubSpawn", true)
	if old and old:IsA("SpawnLocation") then
		old.Enabled = false
		old.Transparency = 1
		old.CanCollide = false
	end

	-- the arch over the seaward entrance
	local ar = HubLayout.arch
	local base = CFrame.lookAt(Vector3.new(ar.pos.X, y, ar.pos.Z), Vector3.new(ar.pos.X, y, ar.pos.Z - 10))
	for _, side in { -1, 1 } do
		for s = 0, 5 do
			P({ Name = "ArchPillar", Size = Vector3.new(3, 3, 3), CFrame = base * CFrame.new(side * ar.halfWidth, 1.5 + s * 3, 0), Color = if s % 2 == 0 then rgb(240, 225, 190) else rgb(40, 150, 220), Material = Enum.Material.SmoothPlastic, Parent = f })
		end
	end
	local beam = P({ Name = "ArchBoard", Size = Vector3.new(ar.halfWidth * 2 + 6, 5, 1.4), CFrame = base * CFrame.new(0, ar.height + 1, 0), Color = rgb(25, 70, 130), Parent = f })
	Util.surfaceText(beam, Enum.NormalId.Front, "STEAL A FISH", GOLD, 20)
	Util.surfaceText(beam, Enum.NormalId.Back, "STEAL A FISH", GOLD, 20)
	for _, side in { -1, 1 } do
		D({ Name = "ArchCap", Size = Vector3.new(4, 1, 4), CFrame = base * CFrame.new(side * ar.halfWidth, 18.5, 0), Color = GOLD, Parent = f })
	end

	-- signposts by the arch: arrows to the areas (world 1), best Speed to outrun each
	local biomes = {}
	for i, b in Config.Biomes do
		if b.world == 1 then
			table.insert(biomes, { i = i, name = b.name, rec = b.recSpeed })
		end
	end
	for k, pos in HubLayout.signposts do
		local postCf = CFrame.lookAt(Vector3.new(pos.X, y, pos.Z), Vector3.new(pos.X, y, pos.Z + 10))
		P({ Name = "SignPost", Size = Vector3.new(0.8, 12, 0.8), CFrame = postCf * CFrame.new(0, 6, 0), Color = WOOD_D, Material = Enum.Material.Wood, Parent = f })
		local first = if k == 1 then 1 else 4
		for row = 0, 2 do
			local b = biomes[first + row]
			if b then
				local text = string.format("%s  v  Speed %s", b.name, if b.rec > 0 then Format.short(b.rec) else "any")
				local cf = postCf * CFrame.new(0, 10.5 - row * 2.2, 0)
				sign(f, cf, Vector3.new(11, 1.8, 0.3), text, rgb(255, 245, 225), rgb(40, 60, 90), 30)
			end
		end
	end

	-- marked spots for what later steps build
	local spots = HubLayout.spots
	local labels = {
		LeaderThieves = "TOP THIEVES (soon)",
		LeaderRich = "RICHEST (soon)",
		LeaderFast = "FASTEST (soon)",
		WhatsOn = "WHAT'S ON (soon)",
		OddsWall = "EGG ODDS WALL (soon)",
		GemHut = "GEM SHOP (soon)",
		DecorHut = "DECOR SHOP (soon)",
		RebirthStatue = "REBIRTH STATUE (soon)",
		DailyChest = "DAILY CHEST (soon)",
	}
	local sizes = { OddsWall = Vector2.new(12, 3), GemHut = Vector2.new(8, 7), DecorHut = Vector2.new(8, 7), RebirthStatue = Vector2.new(6, 6), DailyChest = Vector2.new(8, 8) }
	-- the boards (step 2): LobbyService writes their rows
	local BOARDS = {
		LeaderThieves = { "TOP THIEVES", rgb(255, 120, 80) },
		LeaderRich = { "RICHEST ($/s)", rgb(110, 220, 110) },
		LeaderFast = { "FASTEST (Speed)", rgb(255, 210, 70) },
		WhatsOn = { "WHAT'S ON", rgb(120, 200, 255) },
	}
	for name, cf in spots do
		if BOARDS[name] then
			board(f, name, cf, BOARDS[name][1], BOARDS[name][2], y)
		else
			local ground = if name == "DailyChest" then lift else y
			spot(f, name, cf, sizes[name] or Vector2.new(6, 2), labels[name] or name, ground)
		end
	end
	local portalLabels = { MiniGames = "MINI-GAME ISLAND (soon)", World2 = "COSMIC DEPTHS (soon)", World3 = "DREAM RIFT (soon)", Boss = "BOSS LAGOON (soon)" }
	for id, cf in HubLayout.portals do
		spot(f, "Portal" .. id, cf, Vector2.new(10, 3), portalLabels[id], lift)
	end

	-- lamp posts round the rim
	for k = 0, 11 do
		local a = math.rad(k * 30 + 15)
		local p = Vector3.new(C.X + math.cos(a) * (R - 1.2), y, C.Z + math.sin(a) * (R - 1.2))
		P({ Name = "LampPost", Size = Vector3.new(0.6, 7, 0.6), Position = p + Vector3.new(0, 3.5, 0), Color = rgb(60, 60, 70), Material = Enum.Material.Metal, Parent = f })
		local lamp = D({ Name = "Lamp", Size = Vector3.new(1.4, 1.4, 1.4), Position = p + Vector3.new(0, 7.4, 0), Color = rgb(255, 235, 170), Material = Enum.Material.Neon, Parent = f })
		local l = Instance.new("PointLight")
		l.Range = 14
		l.Brightness = 1
		l.Parent = lamp
	end

	f.Parent = map
	return f
end

return Plaza
