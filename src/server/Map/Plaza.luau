-- Shell Square: the plaza at spawn in the middle of the home beach (positions in
-- shared/HubLayout). Greybox for now: the boardwalk deck, the Golden Egg Fountain, the
-- "STEAL A FISH" spawn arch, signposts to the areas, and marked spots for the boards, huts
-- and Rebirth Statue. (No portal row or Daily Chest dock: the chest is a HUD button, client/Hud.)
-- Built at runtime (Plaza.ensure, from init.server), so a saved map can never block it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local PlazaModels = require(ReplicatedStorage.Shared.PlazaModels)
local Format = require(ReplicatedStorage.Shared.Format)
local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)
local FishermanStall = require(script.Parent.FishermanStall)
local RivetStand = require(script.Parent.RivetStand)
local ShopHut = require(script.Parent.ShopHut)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB
local Plaza = {}

local WOOD = rgb(190, 140, 90)
local WOOD_D = rgb(150, 105, 65)
local STONE = rgb(230, 215, 180)
local GOLD = rgb(255, 200, 50)

-- Step 7: the assets chat's semi-realistic Blender kit (ServerStorage.PlazaKit, laid out in
-- shared/PlazaModels; pivot = bottom centre, front = -Z). Every piece falls back to the parts
-- below when its template is missing, and live text / screens always stay parts.
local function kit(name: string, cf: CFrame, parent: Instance, accent: Color3?): Model?
	local folder = ServerStorage:FindFirstChild("PlazaKit")
	local tpl = folder and folder:FindFirstChild(name)
	if not tpl or not tpl:IsA("Model") then
		return nil
	end
	local m = tpl:Clone()
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			if accent and p:GetAttribute("Accent") then
				p.Color = accent
			end
		end
	end
	m:PivotTo(cf)
	m.Parent = parent
	return m
end

-- a plain screen part for text on a kit frame (`spec` = PlazaModels screen: centre + size)
local function kitScreen(parent: Instance, base: CFrame, spec: any, name: string?): BasePart
	local c, s = spec.center, spec.size
	return P({ Name = name or "Screen", Size = Vector3.new(s[1], s[2], 0.2), CFrame = base * CFrame.new(c[1], c[2], c[3] - 0.05), Color = rgb(20, 28, 50), Parent = parent })
end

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
local SPOT_KIT = {
	GemHut = PlazaModels.GemHut, DecorHut = PlazaModels.DecorHut, RebirthStatue = PlazaModels.RebirthStatue,
}
local function spot(f: Instance, name: string, cf: CFrame, size: Vector2, label: string, y: number)
	local m = Instance.new("Model")
	m.Name = name
	local base = cf + Vector3.new(0, y, 0)
	m.WorldPivot = base -- foot of the spot, front = -Z
	-- the kit's model for this spot (huts, statue), with the label beside it
	local spec = SPOT_KIT[name]
	local built = spec and kit(spec.model, base, m)
	if built and (name == "GemHut" or name == "DecorHut") then
		ShopHut.roomy(built, 1.2, 3) -- room for the keeper behind the counter (Shopkeepers.server)
		local at, board = ShopHut.signSpot(built)
		local _, t = sign(m, at or base * CFrame.new(0, 9, -4.4), if at then board else Vector3.new(7, 1.5, 0.12), label, rgb(30, 40, 70), rgb(255, 240, 180), 40)
		t.Parent.Parent.CanCollide = false
		m:SetAttribute("Spot", name)
		m.Parent = f
		return
	elseif built then
		local _, t = sign(m, base * CFrame.new(0, 1.2, -(spec.size[3] / 2) - 1.2), Vector3.new(math.min(size.X, 8), 1.6, 0.2), label, rgb(30, 40, 70), rgb(255, 240, 180), 30)
		t.Parent.Parent.CanCollide = false
		m:SetAttribute("Spot", name)
		m.Parent = f
		return
	end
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
	local spec = if name == "WhatsOn" then PlazaModels.WhatsOnBoard else PlazaModels.Leaderboard
	local screen: BasePart
	if kit(spec.model, base, m, color) then
		screen = kitScreen(m, base, spec.screen)
	else
		for _, side in { -1, 1 } do
			P({ Name = "BoardPost", Size = Vector3.new(0.9, 14, 0.9), CFrame = base * CFrame.new(side * 4.9, 7, 0.4), Color = WOOD_D, Material = Enum.Material.Wood, Parent = m })
		end
		P({ Name = "BoardFrame", Size = Vector3.new(10.4, 11.4, 0.6), CFrame = base * CFrame.new(0, 8.3, 0.25), Color = color, Parent = m })
		screen = P({ Name = "Screen", Size = Vector3.new(9.6, 10.6, 0.3), CFrame = base * CFrame.new(0, 8.3, -0.2), Color = rgb(20, 28, 50), Parent = m })
	end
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

-- The Egg Odds Wall (step 3): a table of every egg rarity, its hatch time and the chance of
-- each fish rarity, straight from Config (so it's always the real odds). Each egg row is a
-- frame "Egg_<rarity>"; the client (client/Lobby) highlights one row at a time and fills the
-- "Pictures" strip below with that egg's fish and their odds.
local function hatchText(s: number): string
	return if s < 60 then s .. "s" else string.format("%d:%02d", s // 60, s % 60)
end

local function pct(w: number, total: number): string
	local p = w / total * 100
	if p <= 0 then
		return "-"
	end
	return if p >= 10 or p == math.floor(p) then string.format("%d%%", math.floor(p + 0.5)) else string.format("%.1f%%", p)
end

local function oddsWall(f: Instance, cf: CFrame, y: number): Model
	local m = Instance.new("Model")
	m.Name = "OddsWall"
	local base = cf + Vector3.new(0, y, 0)
	local W, H = 14, 10
	local screen: BasePart
	if kit(PlazaModels.OddsWallFrame.model, base, m, rgb(255, 170, 60)) then
		screen = kitScreen(m, base, PlazaModels.OddsWallFrame.screen)
	else
		for _, side in { -1, 1 } do
			P({ Name = "WallPost", Size = Vector3.new(0.9, H + 3.4, 0.9), CFrame = base * CFrame.new(side * (W / 2 + 0.3), (H + 3.4) / 2, 0.4), Color = WOOD_D, Material = Enum.Material.Wood, Parent = m })
		end
		P({ Name = "WallFrame", Size = Vector3.new(W + 0.8, H + 0.8, 0.6), CFrame = base * CFrame.new(0, 1.8 + H / 2, 0.25), Color = rgb(255, 170, 60), Parent = m })
		screen = P({ Name = "Screen", Size = Vector3.new(W, H, 0.3), CFrame = base * CFrame.new(0, 1.8 + H / 2, -0.2), Color = rgb(20, 28, 50), Parent = m })
	end
	local gui = Instance.new("SurfaceGui")
	gui.Name = "Gui"
	gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 40
	gui.LightInfluence = 0
	local function label(parent: Instance, text: string, x: number, yy: number, w: number, h: number, c: Color3, align: Enum.TextXAlignment?): TextLabel
		local t = Instance.new("TextLabel")
		t.BackgroundTransparency = 1
		t.Position = UDim2.fromScale(x, yy)
		t.Size = UDim2.fromScale(w, h)
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextColor3 = c
		t.TextStrokeTransparency = 0
		t.TextXAlignment = align or Enum.TextXAlignment.Center
		t.Text = text
		t.Parent = parent
		return t
	end
	label(gui, "EGG ODDS", 0.02, 0.01, 0.96, 0.08, GOLD).Name = "Title"
	-- columns: egg name | hatch time | one per fish rarity
	local NAME_W, HATCH_W = 0.25, 0.09
	local colW = (0.96 - NAME_W - HATCH_W) / #Config.RarityOrder
	local function colX(i: number): number
		return 0.02 + NAME_W + HATCH_W + (i - 1) * colW
	end
	local header = Instance.new("Frame")
	header.Name = "Header"
	header.BackgroundTransparency = 1
	header.Position = UDim2.fromScale(0, 0.1)
	header.Size = UDim2.fromScale(1, 0.05)
	header.Parent = gui
	label(header, "EGG", 0.02, 0, NAME_W, 1, rgb(150, 210, 255), Enum.TextXAlignment.Left)
	label(header, "HATCH", 0.02 + NAME_W, 0, HATCH_W, 1, rgb(150, 210, 255))
	for i, r in Config.RarityOrder do
		label(header, r, colX(i), 0, colW, 1, Config.Rarities[r].color)
	end
	for k, r in Config.RarityOrder do
		local row = Instance.new("Frame")
		row.Name = "Egg_" .. r
		row.Position = UDim2.fromScale(0.01, 0.155 + (k - 1) * 0.066)
		row.Size = UDim2.fromScale(0.98, 0.062)
		row.BackgroundColor3 = Config.Rarities[r].color
		row.BackgroundTransparency = 1
		row.BorderSizePixel = 0
		row.Parent = gui
		local drops = Config.ClamDrops[r]
		local total = 0
		for _, w in drops do
			total += w
		end
		-- inside the row frame (0.98 wide) the x positions are scaled back to the screen's
		local function rx(x: number): number
			return (x - 0.01) / 0.98
		end
		label(row, Config.ClamNames[r] or r, rx(0.02), 0.05, NAME_W / 0.98, 0.9, Config.Rarities[r].color, Enum.TextXAlignment.Left)
		label(row, hatchText(Config.Rarities[r].hatch), rx(0.02 + NAME_W), 0.1, HATCH_W / 0.98, 0.8, Color3.new(1, 1, 1))
		for i, fr in Config.RarityOrder do
			local w = drops[fr] or 0
			label(row, pct(w, total), rx(colX(i)), 0.1, colW / 0.98, 0.8, if w > 0 then Color3.new(1, 1, 1) else rgb(90, 100, 120))
		end
	end
	label(gui, "Every egg is free to steal - the rarer the egg, the rarer the fish!", 0.02, 0.62, 0.96, 0.04, rgb(255, 160, 200)).Name = "Hint"
	gui.Parent = screen
	m:SetAttribute("Board", "OddsWall")
	m.Parent = f
	return m
end

function Plaza.ensure(map: Instance): Folder
	local existing = map:FindFirstChild("ShellSquare")
	if existing then
		-- a square saved with an older layout: take out the realm portal row and the chest dock
		for _, name in { "PortalMiniGames", "PortalWorld2", "PortalWorld3", "PortalBoss", "DailyChest" } do
			local old = existing:FindFirstChild(name)
			if old then
				old:Destroy()
			end
		end
		FishermanStall.ensure(existing, HubLayout.deckTop + Models.groundLift()) -- added after the square was saved
		RivetStand.ensure(existing, HubLayout.deckTop + Models.groundLift())
		return existing :: Folder
	end
	local f = Instance.new("Folder")
	f.Name = "ShellSquare"
	local lift = Models.groundLift()
	local y = HubLayout.deckTop + lift -- deck top
	local C = HubLayout.center
	local R = HubLayout.radius

	-- the deck: a round boardwalk with a stone rim and plank rings
	if not kit(PlazaModels.Deck.model, CFrame.new(C.X, y - PlazaModels.Deck.deckTop, C.Z), f) then
		disc(f, Vector3.new(C.X, y, C.Z), R, y + 0.4, WOOD, Enum.Material.WoodPlanks, "Deck")
		disc(f, Vector3.new(C.X, y - 0.05, C.Z), R + 1.2, y + 0.3, STONE, Enum.Material.Slate, "Rim")
		for k = 1, 3 do
			local ring = disc(f, Vector3.new(C.X, y + 0.04 * k, C.Z), R - 6 * k, 0.1, if k % 2 == 0 then WOOD else WOOD_D, Enum.Material.WoodPlanks, "PlankRing")
			ring.CanCollide = false
		end
	end

	-- the Golden Egg Fountain (live: the rarest egg anyone is carrying or hatching)
	local fo = HubLayout.fountain
	local fp = Vector3.new(fo.pos.X, y, fo.pos.Z)
	local fountain = Instance.new("Model")
	fountain.Name = "GoldenEggFountain"
	-- the golden egg on top is shown when nobody has an egg out; LobbyService swaps in the
	-- rarest egg on the server as "ShowEgg" (on top of "Pillar"), and client/Lobby spins it
	local kitFountain = kit(PlazaModels.Fountain.model, CFrame.new(fp), fountain)
	local kitEgg = kitFountain and kit(PlazaModels.GoldenEgg.model, CFrame.new(fp + Vector3.new(0, PlazaModels.Fountain.eggMount[2], 0)), fountain)
	if kitFountain then
		-- an invisible marker whose top is the kit's egg mount
		D({ Name = "Pillar", Size = Vector3.new(1, 1, 1), Position = fp + Vector3.new(0, PlazaModels.Fountain.eggMount[2] - 0.5, 0), Transparency = 1, CanCollide = false, Parent = fountain })
	else
		disc(fountain, fp + Vector3.new(0, 2.4, 0), fo.radius, 2.4, STONE, Enum.Material.Slate, "Basin")
		local water = disc(fountain, fp + Vector3.new(0, 2.5, 0), fo.radius - 1, 0.3, rgb(80, 190, 240), Enum.Material.Glass, "Water")
		water.Transparency = 0.25
		water.CanCollide = false
		P({ Name = "Pillar", Size = Vector3.new(3, 6, 3), Position = fp + Vector3.new(0, 5, 0), Color = STONE, Material = Enum.Material.Slate, Parent = fountain })
		for k = 0, 3 do
			local a = k * math.pi / 2
			D({ Name = "Spout", Size = Vector3.new(0.8, 3, 0.8), Position = fp + Vector3.new(math.cos(a) * 3.2, 4.5, math.sin(a) * 3.2), Color = rgb(150, 220, 255), Material = Enum.Material.Glass, Transparency = 0.4, Parent = fountain })
		end
	end
	if kitEgg then
		kitEgg.Name = "GoldEgg"
		for _, d in kitEgg:GetDescendants() do
			if d:IsA("BasePart") then
				d.CanCollide = false
			end
		end
	else
		-- a blocky golden egg (rows of cubes, widest low down)
		local goldEgg = Instance.new("Model")
		goldEgg.Name = "GoldEgg"
		local rows = { { 3.2, 0 }, { 4.4, 1.6 }, { 4.8, 3.2 }, { 4.4, 4.8 }, { 3.6, 6.2 }, { 2.4, 7.4 } }
		local y0 = if kitFountain then PlazaModels.Fountain.eggMount[2] + 0.8 else 8.8
		for _, r in rows do
			D({ Name = "Egg", Size = Vector3.new(r[1], 1.6, r[1]), Position = fp + Vector3.new(0, y0 + r[2], 0), Color = GOLD, Material = Enum.Material.SmoothPlastic, CanCollide = false, Parent = goldEgg })
		end
		goldEgg.Parent = fountain
	end
	-- the sign over it: what the egg is and who has it
	local info = D({ Name = "EggInfo", Size = Vector3.new(1, 1, 1), Position = fp + Vector3.new(0, 19, 0), Transparency = 1, CanCollide = false, Parent = fountain })
	local bb = Instance.new("BillboardGui")
	bb.Name = "Gui"
	bb.Size = UDim2.fromScale(18, 3.6) -- studs, so it shrinks with distance like the world
	bb.MaxDistance = 140
	bb.LightInfluence = 0
	for k, txt in { "RAREST EGG ON THE SERVER", "No eggs out yet - go steal one!" } do
		local t = Instance.new("TextLabel")
		t.Name = if k == 1 then "Title" else "Line"
		t.BackgroundTransparency = 1
		t.Position = UDim2.fromScale(0, if k == 1 then 0 else 0.45)
		t.Size = UDim2.fromScale(1, if k == 1 then 0.42 else 0.55)
		t.Font = Enum.Font.FredokaOne
		t.TextScaled = true
		t.TextColor3 = if k == 1 then GOLD else Color3.new(1, 1, 1)
		t.TextStrokeTransparency = 0
		t.Text = txt
		t.Parent = bb
	end
	bb.Parent = info
	local glow = D({ Name = "EggGlow", Size = Vector3.new(1, 1, 1), Position = fp + Vector3.new(0, 13, 0), Transparency = 1, Parent = fountain })
	local light = Instance.new("PointLight")
	light.Color = GOLD
	light.Range = 22
	light.Brightness = 2
	light.Parent = glow
	fountain.Parent = f

	-- spawn: a pad facing the sea; the old hub spawn (under the fountain) is switched off
	local sp = HubLayout.spawn
	local pad = P({ Class = "SpawnLocation", Name = "PlazaSpawn", Size = Vector3.new(10, 0.4, 10), CFrame = CFrame.new(sp.Position.X, y + 0.2, sp.Position.Z) * sp.Rotation, Color = rgb(80, 200, 255), Material = Enum.Material.SmoothPlastic, Transparency = 1, CanCollide = false, CastShadow = false, Parent = f }) :: SpawnLocation -- invisible: players stand on the deck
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
	if kit(PlazaModels.Arch.model, base, f, rgb(40, 150, 220)) then
		-- the text panel in the kit's sign frame: a thin part, text on both faces
		local sc = PlazaModels.Arch.screen
		local beam = P({ Name = "ArchBoard", Size = Vector3.new(sc.size[1], sc.size[2], 0.3), CFrame = base * CFrame.new(sc.center[1], sc.center[2], 0), Color = rgb(25, 70, 130), Parent = f })
		Util.surfaceText(beam, Enum.NormalId.Front, "STEAL A FISH", GOLD, 20)
		Util.surfaceText(beam, Enum.NormalId.Back, "STEAL A FISH", GOLD, 20)
	else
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
		local kitPost = kit(PlazaModels.Signpost.model, postCf, f)
		if not kitPost then
			P({ Name = "SignPost", Size = Vector3.new(0.8, 12, 0.8), CFrame = postCf * CFrame.new(0, 6, 0), Color = WOOD_D, Material = Enum.Material.Wood, Parent = f })
		end
		local first = if k == 1 then 1 else 4
		for row = 0, 2 do
			local b = biomes[first + row]
			if b then
				local text = string.format("%s  v  Speed %s", b.name, if b.rec > 0 then Format.short(b.rec) else "any")
				local cf = postCf * CFrame.new(0, 10.5 - row * 2.2, if kitPost then -0.3 else 0)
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
		GemHut = "SEASHELL SHOP",
		DecorHut = "DECOR SHOP",
		RebirthStatue = "REBIRTH STATUE",
	}
	local sizes = { OddsWall = Vector2.new(12, 3), GemHut = Vector2.new(8, 7), DecorHut = Vector2.new(8, 7), RebirthStatue = Vector2.new(6, 6) }
	-- the boards (step 2): LobbyService writes their rows
	local BOARDS = {
		LeaderThieves = { "TOP THIEVES", rgb(255, 120, 80) },
		LeaderRich = { "RICHEST ($/s)", rgb(110, 220, 110) },
		LeaderFast = { "FASTEST (Speed)", rgb(255, 210, 70) },
		WhatsOn = { "WHAT'S ON", rgb(120, 200, 255) },
		LeaderTank = { "FANCIEST TANK", rgb(200, 140, 255) },
	}
	for name, cf in spots do
		if BOARDS[name] then
			board(f, name, cf, BOARDS[name][1], BOARDS[name][2], y)
		elseif name == "FishermanStall" or name == "RivetStand" then
			continue -- built by FishermanStall / RivetStand.ensure below
		elseif name == "OddsWall" then
			oddsWall(f, cf, y)
		else
			spot(f, name, cf, sizes[name] or Vector2.new(6, 2), labels[name] or name, y)
		end
	end

	-- lamp posts round the rim
	for k = 0, 11 do
		local a = math.rad(k * 30 + 15)
		local p = Vector3.new(C.X + math.cos(a) * (R - 1.2), y, C.Z + math.sin(a) * (R - 1.2))
		local kitLamp = kit(PlazaModels.LampPost.model, CFrame.lookAt(p, Vector3.new(C.X, y, C.Z)), f)
		local bulb = kitLamp and kitLamp:FindFirstChild("Bulb", true)
		if bulb then
			local l = Instance.new("PointLight")
			l.Range = 14
			l.Brightness = 1
			l.Color = rgb(255, 235, 170)
			l.Parent = bulb
			continue
		elseif kitLamp then
			kitLamp:Destroy()
		end
		P({ Name = "LampPost", Size = Vector3.new(0.6, 7, 0.6), Position = p + Vector3.new(0, 3.5, 0), Color = rgb(60, 60, 70), Material = Enum.Material.Metal, Parent = f })
		local lamp = D({ Name = "Lamp", Size = Vector3.new(1.4, 1.4, 1.4), Position = p + Vector3.new(0, 7.4, 0), Color = rgb(255, 235, 170), Material = Enum.Material.Neon, Parent = f })
		local l = Instance.new("PointLight")
		l.Range = 14
		l.Brightness = 1
		l.Parent = lamp
	end

	FishermanStall.ensure(f, y)
	RivetStand.ensure(f, y)
	f.Parent = map
	return f
end

return Plaza
