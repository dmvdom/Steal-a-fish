-- The Mini-Game Island: a floating sky reef above the beach with a plaza and five game zones
-- (positions in shared/MGLayout). Built once at runtime by MiniGameService (MiniGameIsland.ensure),
-- so it never depends on the saved place. Voxel props come from shared/PropKit (made in Blender).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")

local Util = require(script.Parent.Util)
local Layout = require(ReplicatedStorage.Shared.MGLayout)
local PropKit = require(ReplicatedStorage.Shared.PropKit)
local SeaPlants = require(script.Parent.SeaPlants)
local Models = require(script.Parent.Models)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB
local Island = {}

local GAME_COLORS = {
	Dodge = rgb(255, 90, 90),
	Pearl = rgb(255, 160, 220),
	Treasure = rgb(255, 205, 60),
	Tiles = rgb(190, 110, 255),
	Race = rgb(70, 200, 255),
	Boss = rgb(255, 120, 40),
}
Island.colors = GAME_COLORS

local SAND = rgb(242, 228, 185)
local SAND_D = rgb(222, 200, 150)
local ROCK = rgb(120, 105, 95)
local ROCK_D = rgb(90, 78, 72)
local GRASS = rgb(110, 205, 120)
local WOOD = rgb(160, 110, 65)

local rng = Random.new(42)

---------------------------------------------------------------------------
-- helpers
---------------------------------------------------------------------------
-- Round floor with its top at `top`.
local function disc(f: Instance, top: Vector3, radius: number, thick: number, color: Color3, mat: Enum.Material?, name: string?): BasePart
	return P({
		Name = name or "Floor",
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(thick, radius * 2, radius * 2),
		CFrame = CFrame.new(top - Vector3.new(0, thick / 2, 0)) * CFrame.Angles(0, 0, math.rad(90)),
		Color = color,
		Material = mat or Enum.Material.Sand,
		Parent = f,
	})
end

-- Box whose top face centre is at cf (oriented by cf).
local function slab(f: Instance, cf: CFrame, size: Vector3, color: Color3, mat: Enum.Material?, name: string?): BasePart
	return P({ Name = name or "Slab", Size = size, CFrame = cf * CFrame.new(0, -size.Y / 2, 0), Color = color, Material = mat or Enum.Material.SmoothPlastic, Parent = f })
end

-- Blocky floating-rock underside for a platform of the given radius.
local function rockUnder(f: Instance, top: Vector3, radius: number)
	local y = top.Y - 3
	local r = radius
	local layer = 0
	while r > 4 and layer < 6 do
		local h = 6 + layer * 1.5
		local n = math.max(6, math.floor(r / 4))
		for k = 1, n do
			local a = (k / n) * math.pi * 2 + layer * 0.4
			local s = math.min(r * 0.55, 14) + rng:NextNumber(-1, 2)
			local pos = Vector3.new(top.X + math.cos(a) * r * 0.62, y - h / 2, top.Z + math.sin(a) * r * 0.62)
			D({ Name = "Rock", Size = Vector3.new(s, h, s), CFrame = CFrame.new(pos) * CFrame.Angles(0, a, 0), Color = if (k + layer) % 3 == 0 then ROCK_D else ROCK, Material = Enum.Material.Slate, Parent = f })
		end
		D({ Name = "RockCore", Size = Vector3.new(r * 1.1, h, r * 1.1), CFrame = CFrame.new(top.X, y - h / 2, top.Z) * CFrame.Angles(0, layer * 0.5, 0), Color = ROCK, Material = Enum.Material.Slate, Parent = f })
		y -= h
		r *= 0.62
		layer += 1
	end
	-- a grassy lip just under the rim
	D({ Name = "Lip", Shape = Enum.PartType.Cylinder, Size = Vector3.new(2.5, radius * 2 + 1, radius * 2 + 1), CFrame = CFrame.new(top - Vector3.new(0, 3.6, 0)) * CFrame.Angles(0, 0, math.rad(90)), Color = GRASS, Material = Enum.Material.Grass, Parent = f })
end

local function clouds(f: Instance, around: Vector3, spread: number, count: number)
	for _ = 1, count do
		local s = rng:NextNumber(6, 16)
		local pos = around + Vector3.new(rng:NextNumber(-spread, spread), rng:NextNumber(-60, -18), rng:NextNumber(-spread, spread))
		D({ Name = "Cloud", Size = Vector3.new(s * 2.2, s * 0.6, s * 1.4), Position = pos, Color = Color3.new(1, 1, 1), Transparency = 0.15, Material = Enum.Material.SmoothPlastic, Parent = f })
		D({ Name = "Cloud", Size = Vector3.new(s * 1.2, s * 0.7, s), Position = pos + Vector3.new(s * 0.3, s * 0.4, 0), Color = Color3.new(1, 1, 1), Transparency = 0.15, Parent = f })
	end
end

-- Board with text facing the -Z side of cf.
local function sign(f: Instance, cf: CFrame, size: Vector3, text: string, bg: Color3, fg: Color3, ppsd: number?): TextLabel
	local board = P({ Name = "Sign", Size = size, CFrame = cf, Color = bg, CanCollide = false, Parent = f })
	local t = Util.surfaceText(board, Enum.NormalId.Front, text, fg, ppsd or 30)
	t.Parent.Name = "SignGui"
	return t
end

local function prop(name: string, cf: CFrame, parent: Instance, opts: any?): Model
	local o = table.clone(opts or {})
	o.parent = parent
	return PropKit.build(name, cf, o)
end

-- Railing along a straight edge from a to b (world, floor height), with an invisible wall.
local function railing(f: Instance, a: Vector3, b: Vector3, color: Color3, wallHeight: number?)
	local len = (b - a).Magnitude
	local mid = (a + b) / 2
	local cf = CFrame.lookAt(mid, b)
	D({ Name = "Rail", Size = Vector3.new(0.6, 0.6, len), CFrame = cf + Vector3.new(0, 3.2, 0), Color = color, Parent = f })
	local posts = math.max(2, math.floor(len / 8))
	for k = 0, posts do
		local p = a:Lerp(b, k / posts)
		D({ Name = "Post", Size = Vector3.new(0.8, 3.4, 0.8), Position = p + Vector3.new(0, 1.7, 0), Color = color, Parent = f })
	end
	P({ Name = "InvisibleWall", Size = Vector3.new(1, wallHeight or 16, len), CFrame = cf + Vector3.new(0, (wallHeight or 16) / 2, 0), Transparency = 1, CanQuery = false, Parent = f })
end

-- Jump pad prop + an invisible collider the client detects (tag "JumpPad").
local function jumpPad(f: Instance, cf: CFrame, power: number, forward: number): Model
	local m = prop("JumpPad", cf, f, { shadow = false })
	local top = P({ Name = "PadTop", Size = Vector3.new(4.6, 1.5, 4.6), CFrame = cf * CFrame.new(0, 0.75, 0), Transparency = 1, Parent = m })
	top:SetAttribute("Power", power)
	top:SetAttribute("Forward", forward)
	CollectionService:AddTag(top, "JumpPad")
	return m
end

---------------------------------------------------------------------------
-- plaza
---------------------------------------------------------------------------
local function plaza(root: Folder)
	local f = Util.folder("Plaza", root)
	local C = Layout.center
	local R = Layout.plazaRadius
	disc(f, C, R, 4, SAND, Enum.Material.Sand, "PlazaFloor")
	D({ Name = "Rim", Shape = Enum.PartType.Cylinder, Size = Vector3.new(3.6, R * 2 + 3, R * 2 + 3), CFrame = CFrame.new(C - Vector3.new(0, 2.4, 0)) * CFrame.Angles(0, 0, math.rad(90)), Color = rgb(90, 220, 255), Material = Enum.Material.Neon, Parent = f })
	rockUnder(f, C, R)
	-- star-burst tiles in the five game colours
	for _, id in Layout.order do
		local z = Layout.zones[id]
		for s = 0, 3 do
			local p = C + z.dir * (20 + s * 11)
			D({ Name = "Tile", Size = Vector3.new(7 - s, 0.2, 7 - s), CFrame = CFrame.lookAt(p, p + z.dir) + Vector3.new(0, 0.1, 0), Color = GAME_COLORS[id], Material = Enum.Material.SmoothPlastic, Parent = f })
		end
	end
	-- centre dais with a giant spinning trophy
	disc(f, C + Vector3.new(0, 1.6, 0), 12, 1.6, rgb(250, 250, 255), Enum.Material.SmoothPlastic, "Dais")
	disc(f, C + Vector3.new(0, 1.7, 0), 13, 0.4, rgb(255, 200, 50), Enum.Material.SmoothPlastic, "DaisTrim")
	prop("Trophy", CFrame.new(C + Vector3.new(0, 1.6, 0)), f, { scale = 3.2, collide = true })
	local title = D({ Name = "Title", Size = Vector3.new(40, 9, 1), CFrame = CFrame.lookAt(C + Vector3.new(0, 26, 0), C + Vector3.new(0, 26, 10)), Transparency = 1, Parent = f })
	Util.surfaceText(title, Enum.NormalId.Front, "MINI-GAME ISLAND", rgb(255, 230, 90), 25)
	local title2 = D({ Name = "Title", Size = Vector3.new(40, 9, 1), CFrame = CFrame.lookAt(C + Vector3.new(0, 26, 0), C + Vector3.new(0, 26, -10)), Transparency = 1, Parent = f })
	Util.surfaceText(title2, Enum.NormalId.Front, "MINI-GAME ISLAND", rgb(255, 230, 90), 25)
	-- portal home
	local pcf = Layout.portal
	local portal = Instance.new("Model")
	portal.Name = "HomePortal"
	for _, side in { -1, 1 } do
		for k = 0, 5 do
			D({ Name = "Frame", Size = Vector3.new(2, 2, 2), CFrame = pcf * CFrame.new(side * 7, 1 + k * 2, 0), Color = if k % 2 == 0 then rgb(90, 220, 255) else rgb(255, 255, 255), Material = Enum.Material.Neon, CanCollide = true, Parent = portal })
		end
	end
	for k = -3, 3 do
		D({ Name = "Frame", Size = Vector3.new(2, 2, 2), CFrame = pcf * CFrame.new(k * 2, 13, 0), Color = if k % 2 == 0 then rgb(90, 220, 255) else rgb(255, 255, 255), Material = Enum.Material.Neon, CanCollide = true, Parent = portal })
	end
	local core = P({ Name = "HomePortalCore", Size = Vector3.new(12, 12, 1), CFrame = pcf * CFrame.new(0, 6, 0), Color = rgb(90, 220, 255), Material = Enum.Material.ForceField, Transparency = 0.2, CanCollide = false, Parent = portal })
	core:SetAttribute("HomePortal", true)
	sign(portal, pcf * CFrame.new(0, 17, 0), Vector3.new(16, 3.5, 0.5), "BACK HOME", rgb(20, 30, 60), Color3.new(1, 1, 1), 30)
	portal.Parent = f
	-- gift odds board (gifts are free, but the chances are shown anyway)
	local ocf = Layout.oddsBoard
	D({ Name = "BoardPost", Size = Vector3.new(1, 12, 1), CFrame = ocf * CFrame.new(-7, 6, 0.6), Color = WOOD, Parent = f })
	D({ Name = "BoardPost", Size = Vector3.new(1, 12, 1), CFrame = ocf * CFrame.new(7, 6, 0.6), Color = WOOD, Parent = f })
	local odds = sign(f, ocf * CFrame.new(0, 9, 0), Vector3.new(16, 11, 0.6), "", rgb(30, 40, 80), Color3.new(1, 1, 1), 22)
	odds.Name = "OddsText"
	odds.Parent.Parent.Name = "OddsBoard"
	-- host crab
	prop("CrabHost", Layout.host, f, { clip = "Idle", collide = true })
	-- palms + coral between the bridges
	for k = 0, 9 do
		local a = math.rad(-90 + 36 * k + 18)
		if k % 2 == 1 then
			local p = C + Vector3.new(math.cos(a), 0, math.sin(a)) * (R - 8)
			if (p - pcf.Position).Magnitude > 16 and (p - ocf.Position).Magnitude > 12 then
				prop(if k % 4 == 1 then "PalmTree" else "CoralPink", CFrame.new(p) * CFrame.Angles(0, a, 0), f, { collide = true })
			end
		end
	end
	-- waterfalls pouring off the rim
	for _, ang in { 20, 160, 250 } do
		local a = math.rad(ang)
		local p = C + Vector3.new(math.cos(a), 0, math.sin(a)) * (R + 1)
		D({ Name = "Waterfall", Size = Vector3.new(8, 90, 1.5), CFrame = CFrame.lookAt(p - Vector3.new(0, 45, 0), C - Vector3.new(0, 45, 0)), Color = rgb(120, 210, 255), Material = Enum.Material.Glass, Transparency = 0.35, Parent = f })
	end
	clouds(f, C, 160, 18)
end

---------------------------------------------------------------------------
-- bridges + lobbies
---------------------------------------------------------------------------
local GAME_TITLES = {
	Dodge = "SHARK DODGE - Reef Ring\nDodge the sharks! Boulders save you once.",
	Pearl = "KEEP THE PEARL - Sunken Plaza\nHold the pearl longest. Crabs sneak out of the temple!",
	Treasure = "TREASURE RUSH - Wreck Cove\nCoins on the sand, gems up the mast, chests in the hold!",
	Tiles = "JELLY DROP - Jellyfish Bloom\nTiles pop when you step. Last one up wins!",
	Race = "CURRENT RUN - Kelp Current Course\nRace through the kelp to the lighthouse!",
	Boss = "BOSS LAGOON\nA boss surfaces every 15 minutes. Team up to beat it!",
}
Island.titles = GAME_TITLES

local function bridge(f: Instance, id: string)
	local z = Layout.zones[id]
	local C = Layout.center
	local a = C + z.dir * (Layout.plazaRadius - 2)
	local b = z.lobby.Position - z.dir * (Layout.lobbyHalf - 1)
	local len = (b - a).Magnitude
	local cf = CFrame.lookAt((a + b) / 2, b)
	local planks = math.floor(len / 3)
	for k = 0, planks - 1 do
		local p = cf * CFrame.new(0, 0, -len / 2 + 1.5 + k * 3)
		slab(f, p, Vector3.new(18, 1.2, 2.8), if k % 2 == 0 then WOOD else rgb(180, 125, 75), Enum.Material.WoodPlanks, "Plank")
	end
	slab(f, cf * CFrame.new(0, -1.2, 0), Vector3.new(14, 1, len), rgb(110, 75, 45), Enum.Material.WoodPlanks, "Beam")
	D({ Name = "Glow", Size = Vector3.new(2, 0.15, len - 4), CFrame = cf + Vector3.new(0, 0.07, 0), Color = GAME_COLORS[id], Material = Enum.Material.Neon, Parent = f })
	for _, side in { -1, 1 } do
		railing(f, (cf * CFrame.new(side * 9, 0, len / 2)).Position, (cf * CFrame.new(side * 9, 0, -len / 2)).Position, rgb(240, 240, 250), 8)
	end
	-- arch with the game's name at the plaza end
	local acf = CFrame.lookAt(a + z.dir * 4, a + z.dir * 10)
	for _, side in { -1, 1 } do
		D({ Name = "ArchPost", Size = Vector3.new(2, 14, 2), CFrame = acf * CFrame.new(side * 10, 7, 0), Color = GAME_COLORS[id], Material = Enum.Material.SmoothPlastic, CanCollide = true, Parent = f })
	end
	local t = sign(f, acf * CFrame.new(0, 15, 0) * CFrame.Angles(0, math.pi, 0), Vector3.new(22, 4, 1), (string.split(GAME_TITLES[id], "\n"))[1], GAME_COLORS[id], Color3.new(1, 1, 1), 25)
	t.TextStrokeTransparency = 0
end

local function lobby(root: Folder, id: string): Folder
	local f = Util.folder(id .. "Lobby", root)
	local z = Layout.zones[id]
	local L = z.lobby
	local H = Layout.lobbyHalf
	local color = GAME_COLORS[id]
	slab(f, L, Vector3.new(H * 2, 3, H * 2), SAND, Enum.Material.Sand, "LobbyFloor")
	slab(f, L * CFrame.new(0, -3, 0), Vector3.new(H * 2 + 2, 1.5, H * 2 + 2), GRASS, Enum.Material.Grass, "Lip")
	rockUnder(f, L.Position, H)
	-- queue pad
	local pad = disc(f, (z.pad * CFrame.new(0, 0.3, 0)).Position, z.padRadius, 0.3, color, Enum.Material.Neon, "QueuePad")
	pad.CanCollide = false
	pad:SetAttribute("Zone", id)
	disc(f, (z.pad * CFrame.new(0, 0.2, 0)).Position, z.padRadius + 1.2, 0.2, Color3.new(1, 1, 1), Enum.Material.SmoothPlastic, "PadRing").CanCollide = false
	local holder = P({ Name = "PadStatus", Size = Vector3.new(1, 1, 1), CFrame = z.pad * CFrame.new(0, 9, 0), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = f })
	local bb = Instance.new("BillboardGui")
	bb.Name = "Status"
	bb.Size = UDim2.fromOffset(320, 110)
	bb.MaxDistance = 160
	bb.LightInfluence = 0
	bb.AlwaysOnTop = false
	local text = Instance.new("TextLabel")
	text.Name = "Text"
	text.Size = UDim2.fromScale(1, 1)
	text.BackgroundTransparency = 1
	text.Font = Enum.Font.FredokaOne
	text.TextScaled = true
	text.TextColor3 = Color3.new(1, 1, 1)
	text.TextStrokeTransparency = 0
	text.Text = "STAND HERE TO PLAY"
	text.Parent = bb
	bb.Parent = holder
	-- title board high over the arena side
	local t = sign(f, L * CFrame.new(0, 20, -H + 1) * CFrame.Angles(0, math.pi, 0), Vector3.new(30, 9, 1), GAME_TITLES[id], rgb(20, 30, 60), color, 22)
	t.TextColor3 = Color3.new(1, 1, 1)
	for _, side in { -1, 1 } do
		D({ Name = "SignPost", Size = Vector3.new(1.2, 20, 1.2), CFrame = L * CFrame.new(side * 14, 10, -H + 1.5), Color = color, Parent = f })
	end
	-- podium + host crab
	prop("Podium", z.podium, f, { collide = true })
	prop("CrabHost", L * CFrame.new(15, 0, 9) * CFrame.Angles(0, math.pi / 2, 0), f, { clip = "Cheer", collide = true })
	-- rails on three sides (open toward the bridge in the middle of the back edge)
	local c = rgb(240, 240, 250)
	local function lp(x: number, zz: number): Vector3
		return (L * CFrame.new(x, 0, zz)).Position
	end
	railing(f, lp(-H, -H), lp(H, -H), c, 18) -- arena side
	railing(f, lp(-H, -H), lp(-H, H), c, 10)
	railing(f, lp(H, -H), lp(H, H), c, 10)
	railing(f, lp(-H, H), lp(-10, H), c, 10)
	railing(f, lp(10, H), lp(H, H), c, 10)
	for _, k in { -1, 1 } do
		prop("CoralPurple", L * CFrame.new(k * (H - 4), 0, H - 4), f, { collide = true })
	end
	return f
end

---------------------------------------------------------------------------
-- arenas
---------------------------------------------------------------------------
local function arenaBase(f: Instance, id: string, floorColor: Color3, mat: Enum.Material?)
	local z = Layout.zones[id]
	local top = z.arena.Position
	disc(f, top, z.arenaRadius, 4, floorColor, mat or Enum.Material.SmoothPlastic, "ArenaFloor")
	D({ Name = "ArenaRim", Shape = Enum.PartType.Cylinder, Size = Vector3.new(3.6, z.arenaRadius * 2 + 3, z.arenaRadius * 2 + 3), CFrame = CFrame.new(top - Vector3.new(0, 2.4, 0)) * CFrame.Angles(0, 0, math.rad(90)), Color = GAME_COLORS[id], Material = Enum.Material.Neon, Parent = f })
	rockUnder(f, top, z.arenaRadius)
	clouds(f, top, z.arenaRadius + 40, 8)
end

local function ring(z, r: number, a: number, h: number?): CFrame
	local p = z.arena.Position + Vector3.new(math.cos(a) * r, h or 0, math.sin(a) * r)
	return CFrame.lookAt(p, Vector3.new(z.arena.Position.X, p.Y, z.arena.Position.Z))
end

-- arena-local CFrame
local function acf(id: string, x: number, y: number, z: number): CFrame
	return Layout.zones[id].arena * CFrame.new(x, y, z)
end

-- a tilted slab from low to high (both world points), `w` wide
local function ramp(f: Instance, low: Vector3, high: Vector3, w: number, color: Color3, mat: Enum.Material?, name: string?): BasePart
	local mid = (low + high) / 2
	return P({ Name = name or "Ramp", Size = Vector3.new(w, 1, (high - low).Magnitude), CFrame = CFrame.lookAt(mid, high) * CFrame.new(0, -0.5, 0), Color = color, Material = mat or Enum.Material.SmoothPlastic, Parent = f })
end

local CORAL = { rgb(255, 120, 150), rgb(255, 170, 90), rgb(170, 110, 230), rgb(255, 210, 120), rgb(110, 200, 190) }

---------------------------------------------------------------------------
-- Shark Dodge: Reef Ring
---------------------------------------------------------------------------
local function dodgeArena(root: Folder)
	local f = Util.folder("DodgeArena", root)
	local z = Layout.zones.Dodge
	local L = Layout.dodge
	arenaBase(f, "Dodge", rgb(238, 222, 178), Enum.Material.Sand)
	-- coral wall round the rim keeps everyone in
	local n = 40
	for k = 0, n - 1 do
		local a = k / n * math.pi * 2
		local h = 5 + (k * 7) % 5
		local cf = ring(z, L.wallRadius + 1.5, a, 0)
		P({ Name = "CoralWall", Size = Vector3.new(10.6, h, 4), CFrame = cf * CFrame.new(0, h / 2, 0), Color = CORAL[k % #CORAL + 1], Material = Enum.Material.SmoothPlastic, Parent = f })
		if k % 4 == 0 then
			prop(if k % 8 == 0 then "CoralPink" else "CoralPurple", cf * CFrame.new(0, h, 0), f, { scale = 0.8 })
		end
	end
	-- tide pools (just pretty)
	for _, tp in L.pools do
		local pool = disc(f, Layout.arenaAt("Dodge", tp[1], 0.15, tp[2]), tp[3], 0.3, rgb(80, 185, 240), Enum.Material.Glass, "TidePool")
		pool.CanCollide = false
		pool.Transparency = 0.25
		for s = 0, 7 do
			local a = s / 8 * math.pi * 2
			D({ Name = "PoolStone", Size = Vector3.new(2.2, 1.2, 2.2), CFrame = acf("Dodge", tp[1] + math.cos(a) * tp[3], 0.6, tp[2] + math.sin(a) * tp[3]) * CFrame.Angles(0, a, 0), Color = rgb(150, 140, 125), Material = Enum.Material.Slate, Parent = f })
		end
	end
	-- boulders: standing on one saves you from one slam, then it cracks (the game resets them)
	local bf = Util.folder("Boulders", f)
	for i, b in L.boulders do
		local s = L.boulderSize
		local cf = acf("Dodge", b[1], 0, b[2]) * CFrame.Angles(0, i * 0.7, 0)
		local main = P({ Name = "Boulder", Size = s, CFrame = cf * CFrame.new(0, s.Y / 2, 0), Color = rgb(135, 125, 112), Material = Enum.Material.Slate, Parent = bf })
		main:SetAttribute("Index", i)
		local cap = P({ Name = "BoulderCap", Size = Vector3.new(s.X * 0.6, 1.2, s.Z * 0.6), CFrame = cf * CFrame.new(0.8, s.Y + 0.6, -0.5), Color = rgb(160, 150, 135), Material = Enum.Material.Slate, Parent = bf })
		cap:SetAttribute("Index", i)
	end
	for k = 0, 9 do
		prop("Buoy", ring(z, z.arenaRadius + 12, k * math.pi / 5, -8), f, { shadow = false })
	end
end

---------------------------------------------------------------------------
-- Keep the Pearl: Sunken Plaza
---------------------------------------------------------------------------
local function pearlArena(root: Folder)
	local f = Util.folder("PearlArena", root)
	local z = Layout.zones.Pearl
	local L = Layout.pearl
	local STONE = rgb(208, 198, 178)
	local STONE_D = rgb(170, 160, 140)
	arenaBase(f, "Pearl", rgb(196, 190, 172), Enum.Material.Slate)
	-- worn paving rings
	for k = 0, 23 do
		local a = k / 24 * math.pi * 2
		D({ Name = "Paving", Size = Vector3.new(8, 0.2, 6), CFrame = ring(z, 30, a, 0.1), Color = if k % 2 == 0 then rgb(185, 178, 160) else rgb(210, 202, 185), Material = Enum.Material.Slate, Parent = f })
	end
	-- the raised dais (home of the pearl)
	local h = L.daisHeight
	disc(f, Layout.arenaAt("Pearl", 0, h, 0), L.daisRadius, h, STONE, Enum.Material.Slate, "Dais")
	disc(f, Layout.arenaAt("Pearl", 0, 1.5, 0), L.daisRadius + 2, 1.5, STONE_D, Enum.Material.Slate, "DaisStep")
	local glow = disc(f, Layout.arenaAt("Pearl", 0, h + 0.15, 0), L.daisRadius - 3, 0.3, rgb(190, 95, 150), Enum.Material.Neon, "DaisGlow")
	glow.CanCollide = false
	glow.Transparency = 0.4
	prop("GiantClam", acf("Pearl", 0, h, 0) * CFrame.Angles(0, math.pi, 0), f, { scale = 0.42 })
	for _, a in L.ramps do
		local dx, dz = math.cos(a), math.sin(a)
		ramp(f, Layout.arenaAt("Pearl", dx * (L.daisRadius + 16), 0, dz * (L.daisRadius + 16)), Layout.arenaAt("Pearl", dx * (L.daisRadius - 0.5), h, dz * (L.daisRadius - 0.5)), 7, STONE_D, Enum.Material.Slate)
	end
	for _, a in L.jumpPads do
		local p = Layout.arenaAt("Pearl", math.cos(a) * 22, 0, math.sin(a) * 22)
		jumpPad(f, CFrame.lookAt(p, z.arena.Position), 70, 22)
	end
	-- broken pillars to dodge round
	for i, pl in L.pillars do
		local ph = pl[3]
		local cf = acf("Pearl", pl[1], 0, pl[2]) * CFrame.Angles(0, i, 0)
		P({ Name = "Pillar", Size = Vector3.new(5, ph, 5), CFrame = cf * CFrame.new(0, ph / 2, 0), Color = STONE, Material = Enum.Material.Slate, Parent = f })
		P({ Name = "PillarBase", Size = Vector3.new(6.4, 1.2, 6.4), CFrame = cf * CFrame.new(0, 0.6, 0), Color = STONE_D, Material = Enum.Material.Slate, Parent = f })
		if ph >= 13 then
			P({ Name = "Capital", Size = Vector3.new(6.6, 1.4, 6.6), CFrame = cf * CFrame.new(0, ph + 0.7, 0), Color = STONE_D, Material = Enum.Material.Slate, Parent = f })
		else
			-- the broken-off top lies beside it
			P({ Name = "Rubble", Size = Vector3.new(5, 7, 5), CFrame = cf * CFrame.new(5.5, 2.2, 1) * CFrame.Angles(0, 0.4, math.rad(80)), Color = STONE, Material = Enum.Material.Slate, Parent = f })
		end
	end
	-- kelp curtains: walk through them to hide for a second
	for _, k in L.kelp do
		for s = -1, 1 do
			local kh = 13 + s * 1.5
			local cf = acf("Pearl", k[1], 0, k[2]) * CFrame.Angles(0, -k[3] + math.pi / 2, 0) * CFrame.new(s * 2.4, 0, 0)
			if SeaPlants.place("KelpTall", cf, Vector3.new(4.2, kh, 2.6), s + 1, f) then
				continue
			end
			D({ Name = "Kelp", Size = Vector3.new(1.8, kh, 0.4), CFrame = cf * CFrame.new(0, kh / 2, 0), Color = if s == 0 then rgb(60, 165, 85) else rgb(85, 190, 95), Material = Enum.Material.SmoothPlastic, Transparency = 0.1, Parent = f })
		end
	end
	-- the temple, with two doors the crabs come out of
	local tz = L.templeZ
	local tf = Util.folder("Temple", f)
	local function wall(x0: number, x1: number, y0: number, y1: number)
		P({ Name = "TempleWall", Size = Vector3.new(x1 - x0, y1 - y0, 6), CFrame = acf("Pearl", (x0 + x1) / 2, (y0 + y1) / 2, tz), Color = STONE, Material = Enum.Material.Slate, Parent = tf })
	end
	wall(-26, -15.5, 0, 18)
	wall(-8.5, 8.5, 0, 18)
	wall(15.5, 26, 0, 18)
	wall(-15.5, -8.5, 10, 18)
	wall(8.5, 15.5, 10, 18)
	for _, dx in L.doors do
		D({ Name = "Doorway", Size = Vector3.new(7, 10, 0.4), CFrame = acf("Pearl", dx, 5, tz - 2.8), Color = rgb(30, 25, 35), Parent = tf })
	end
	for k = 0, 2 do
		P({ Name = "Roof", Size = Vector3.new(54 - k * 14, 2.2, 8 - k), CFrame = acf("Pearl", 0, 19.1 + k * 2.2, tz), Color = STONE_D, Material = Enum.Material.Slate, Parent = tf })
	end
	for _, x in { -22, -4, 4, 22 } do
		P({ Name = "TempleColumn", Size = Vector3.new(2.6, 18, 2.6), CFrame = acf("Pearl", x, 9, tz + 4), Color = rgb(225, 215, 195), Material = Enum.Material.Slate, Parent = tf })
	end
	P({ Name = "TempleStep", Size = Vector3.new(54, 1, 6), CFrame = acf("Pearl", 0, 0.5, tz + 5), Color = STONE_D, Material = Enum.Material.Slate, Parent = tf })
end

---------------------------------------------------------------------------
-- Treasure Rush: Wreck Cove
---------------------------------------------------------------------------
local function treasureArena(root: Folder)
	local f = Util.folder("TreasureArena", root)
	local z = Layout.zones.Treasure
	local W = Layout.wreck
	arenaBase(f, "Treasure", SAND, Enum.Material.Sand)
	local ship = Util.folder("Ship", f)
	local HULL = rgb(120, 80, 50)
	local HULL_D = rgb(90, 58, 36)
	local DECK = rgb(170, 120, 75)
	local half = W.beam / 2
	local function box(name: string, x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, color: Color3, mat: Enum.Material?, class: string?)
		return P({ Class = class, Name = name, Size = Vector3.new(x1 - x0, y1 - y0, z1 - z0), CFrame = Layout.shipCF((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), Color = color, Material = mat or Enum.Material.WoodPlanks, Parent = ship })
	end
	local dY = W.deckY
	-- hold floor + hull sides (a breach in the +z side lets you walk into the hold)
	box("HoldFloor", -30, 28, 0, 0.4, -half + 1, half - 1, HULL_D)
	box("Hull", -31, 28, 0, dY, -half - 1.5, -half, HULL)
	box("Hull", -31, W.breach[1], 0, dY, half, half + 1.5, HULL)
	box("Hull", W.breach[1], W.breach[2], 6, dY, half, half + 1.5, HULL)
	box("Hull", W.breach[2], 28, 0, dY, half, half + 1.5, HULL)
	box("Hull", -32.5, -31, 0, W.sternDeckY + 2.5, -half - 1.5, half + 1.5, HULL)
	-- pointed bow
	for _, side in { -1, 1 } do
		local a = Layout.shipAt(28, dY / 2, side * (half + 0.75))
		local b = Layout.shipAt(37, dY / 2, 0)
		local mid = (a + b) / 2
		P({ Name = "Bow", Size = Vector3.new(1.5, dY, (b - a).Magnitude + 1), CFrame = CFrame.lookAt(mid, b), Color = HULL, Material = Enum.Material.WoodPlanks, Parent = ship })
	end
	box("BowDeck", 28, 33, dY - 1, dY, -half + 2, half - 2, DECK)
	local sprit0, sprit1 = Layout.shipAt(34, dY + 1, 0), Layout.shipAt(46, dY + 7, 0)
	D({ Name = "Bowsprit", Size = Vector3.new(1, 1, (sprit1 - sprit0).Magnitude), CFrame = CFrame.lookAt((sprit0 + sprit1) / 2, sprit1), Color = HULL_D, Parent = ship })
	-- main deck with a hatch down into the hold
	local hx, hz, hs = W.hatch[1], W.hatch[2], W.hatch[3] / 2
	box("Deck", -20, hx - hs, dY - 1, dY, -half, half, DECK)
	box("Deck", hx - hs, hx + hs, dY - 1, dY, -half, hz - hs, DECK)
	box("Deck", hx - hs, hx + hs, dY - 1, dY, hz + hs, half, DECK)
	box("Deck", hx + hs, 28, dY - 1, dY, -half, half, DECK)
	box("Ladder", hx - 1, hx + 1, 0, dY, hz - hs, hz - hs + 2, HULL_D, Enum.Material.Metal, "TrussPart")
	-- raised quarterdeck at the stern, reached by a ramp
	box("Quarterdeck", -31, -20, W.sternDeckY - 1, W.sternDeckY, -half, half, DECK)
	box("QuarterWall", -21, -20, dY, W.sternDeckY - 1, -half, half, HULL)
	ramp(ship, Layout.shipAt(-12, dY, 5), Layout.shipAt(-20.2, W.sternDeckY, 5), 4, DECK, Enum.Material.WoodPlanks)
	-- deck rails (low, so you can jump off), with gaps where the gangplanks come up
	for _, side in { -1, 1 } do
		local x0 = -31
		for _, g in W.gangplanks do
			if g[2] == side then
				box("Rail", x0, g[1] - 3, dY, dY + 1.6, side * half - 0.3, side * half + 0.3, HULL_D)
				x0 = g[1] + 3
			end
		end
		box("Rail", x0, 28, dY, dY + 1.6, side * half - 0.3, side * half + 0.3, HULL_D)
	end
	-- mast, yard platform, crow's nest + rope ladder + sails
	local mx = W.mastX
	box("Mast", mx - 1, mx + 1, dY, W.nestY + 8, -1, 1, HULL_D)
	box("Yard", mx - 4, mx + 4, W.yardY - 0.8, W.yardY, -4, 4, DECK)
	box("Nest", mx - 3.5, mx + 3.5, W.nestY - 0.8, W.nestY, -3.5, 3.5, DECK)
	box("NestRail", mx - 3.5, mx + 3.5, W.nestY, W.nestY + 1.4, -3.75, -3.25, HULL_D)
	for _, side in { -1, 1 } do
		box("NestRail", side * 3.5 + mx - 0.25, side * 3.5 + mx + 0.25, W.nestY, W.nestY + 1.4, -3.5, 3.5, HULL_D)
	end
	-- rope ladder just outside the yard and nest, on their open (+z) side
	box("RopeLadder", mx - 1, mx + 1, dY, dY + 28, 4, 6, rgb(180, 150, 100), Enum.Material.Fabric, "TrussPart")
	local sail = box("Sail", mx - 0.2, mx + 0.2, W.yardY + 1, W.nestY - 2, -8, 8, rgb(240, 230, 205), Enum.Material.Fabric)
	sail.CanCollide = false
	sail.Transparency = 0.15
	box("Flag", mx - 0.1, mx + 0.1, W.nestY + 5, W.nestY + 8, 1, 5, rgb(30, 30, 40), Enum.Material.Fabric).CanCollide = false
	-- gangplanks from the sand up to the deck
	for _, g in W.gangplanks do
		ramp(ship, Layout.shipAt(g[1], 0, g[2] * (half + 14)), Layout.shipAt(g[1], dY, g[2] * (half + 0.2)), 5, DECK, Enum.Material.WoodPlanks, "Gangplank")
	end
	-- the stern cannon fires you up to the bow (works like a jump pad)
	do
		local c = W.cannon
		local from = Layout.shipAt(c[1], W.sternDeckY, c[2])
		local to = Layout.shipAt(W.bowTarget[1], dY, W.bowTarget[2])
		local cannon = Instance.new("Model")
		cannon.Name = "Cannon"
		local look = CFrame.lookAt(from, Vector3.new(to.X, from.Y, to.Z))
		P({ Name = "CannonBase", Size = Vector3.new(3.4, 1.2, 3.4), CFrame = look * CFrame.new(0, 0.6, 0), Color = HULL_D, Material = Enum.Material.WoodPlanks, Parent = cannon })
		D({ Name = "Barrel", Shape = Enum.PartType.Cylinder, Size = Vector3.new(5, 2.2, 2.2), CFrame = look * CFrame.new(0, 2.4, -1) * CFrame.Angles(0, math.rad(90), 0) * CFrame.Angles(0, 0, math.rad(25)), Color = rgb(45, 45, 55), Material = Enum.Material.Metal, Parent = cannon })
		local t = 1.15
		local flat = Vector3.new(to.X - from.X, 0, to.Z - from.Z).Magnitude
		local top = P({ Name = "PadTop", Size = Vector3.new(3.4, 1.6, 3.4), CFrame = look * CFrame.new(0, 0.8, 0), Transparency = 1, Parent = cannon })
		top:SetAttribute("Power", math.floor(((to.Y - from.Y) + 0.5 * workspace.Gravity * t * t) / t))
		top:SetAttribute("Forward", math.floor(flat / t))
		CollectionService:AddTag(top, "JumpPad")
		cannon.Parent = ship
		sign(ship, look * CFrame.new(0, 6, 1.5) * CFrame.Angles(0, math.pi, 0), Vector3.new(7, 1.6, 0.3), "CANNON > BOW", rgb(40, 30, 25), rgb(255, 220, 120), 30)
	end
	-- deck clutter
	for _, b in { { 14, -5 }, { 18, 5 }, { -14, -6 }, { 22, -3 } } do
		box("Crate", b[1] - 1.5, b[1] + 1.5, dY, dY + 3, b[2] - 1.5, b[2] + 1.5, rgb(150, 105, 60))
	end
	-- the sandbar
	for k = 0, 5 do
		local a = k * math.pi / 3 + 0.5
		prop(if k % 2 == 0 then "PalmTree" else "CoralPink", ring(z, z.arenaRadius - 6, a), f, { collide = true })
	end
	for k = 0, 4 do
		local a = k * 1.3 + 0.2
		Util.rock(f, z.arena.Position.X + math.cos(a) * 52, z.arena.Position.Y, z.arena.Position.Z + math.sin(a) * 52, 3 + k % 3, rgb(140, 130, 115))
	end
end

---------------------------------------------------------------------------
-- Jelly Drop: Jellyfish Bloom (the tiles themselves are made by the game each round)
---------------------------------------------------------------------------
local function tilesArena(root: Folder)
	local f = Util.folder("TilesArena", root)
	local z = Layout.zones.Tiles
	local t = Layout.tiles
	local outer = t.rings * t.pitch + 8
	for li, ly in t.layers do
		for k = 0, 5 do
			local a = k * math.pi / 3 + li * 0.5
			local p = z.arena:PointToWorldSpace(Vector3.new(math.cos(a) * outer, ly - 1.5, math.sin(a) * outer))
			D({ Name = "GlowCoral", Size = Vector3.new(3, 5, 3), Position = p, Color = GAME_COLORS.Tiles:Lerp(Color3.new(1, 1, 1), li * 0.15), Material = Enum.Material.Neon, Parent = f })
		end
	end
	-- the deep blue drop under the bloom
	local deep = disc(f, z.arena.Position - Vector3.new(0, 130, 0), outer + 30, 2, rgb(20, 50, 120), Enum.Material.Glass, "DeepWater")
	deep.CanCollide = false
	deep.Transparency = 0.15
	for k = 0, 13 do
		local a = k * math.pi / 7
		local r = outer + 8 + (k % 2) * 8
		local p = z.arena.Position + Vector3.new(math.cos(a) * r, -8 - (k % 4) * 16, math.sin(a) * r)
		prop("Jelly", CFrame.new(p) * CFrame.Angles(0, a, 0), f, { scale = 1.4 + (k % 3) * 0.5, shadow = false })
	end
	clouds(f, z.arena.Position - Vector3.new(0, 40, 0), 90, 10)
end

---------------------------------------------------------------------------
-- Current Run: Kelp Current Course
---------------------------------------------------------------------------
-- The floating sea under the race: fall off and you splash into it (Games/Race puts you back).
local function raceSea(f: Folder)
	local race = Layout.race
	local d0, d1, half = race.sea[1], race.sea[2], race.sea[3]
	local mid, len, top, bed = (d0 + d1) / 2, d1 - d0, race.seaY, race.bedY
	local BLUE, FOAM = rgb(40, 165, 225), rgb(235, 250, 255)
	local function see(name: string, size: Vector3, cf: CFrame, color: Color3, transparency: number): BasePart
		return D({ Name = name, Size = size, CFrame = cf, Color = color, Transparency = transparency, Material = Enum.Material.SmoothPlastic, CastShadow = false, Parent = f })
	end
	-- the bed is solid: nobody falls through before they are put back
	slab(f, race.cf(mid, 0, bed), Vector3.new(half * 2, 4, len), SAND, Enum.Material.Sand, "SeaBed")
	see("SeaDeep", Vector3.new(half * 2 - 0.4, top - bed - 0.6, len - 0.4), race.cf(mid, 0, (top + bed) / 2 - 0.3), BLUE, 0.6)
	if not Models.tiles("WaterTile", race.cf(mid, 0, top), half * 2, len, f, {
		Water = { Color = BLUE, Transparency = 0.4, Material = Enum.Material.SmoothPlastic, CanCollide = false, CanQuery = false, CanTouch = false },
		Foam = { Color = FOAM, Transparency = 0.5, CanCollide = false, CanQuery = false, CanTouch = false },
	}) then
		see("SeaTop", Vector3.new(half * 2, 0.4, len), race.cf(mid, 0, top), BLUE, 0.4)
	end
	-- it pours over the rim on all four sides
	local function rim(cf: CFrame, long: number)
		see("SeaFoam", Vector3.new(long, 0.7, 2), cf * CFrame.new(0, 0.1, 0), FOAM, 0.15)
		local n = math.floor(long / 13)
		for k = 1, n do
			local fall = rng:NextNumber(26, 58)
			see("Waterfall", Vector3.new(long / n * 0.96, fall, 1.2), cf * CFrame.new((k - 0.5) / n * long - long / 2, -fall / 2, -1), if k % 2 == 0 then rgb(90, 200, 250) else rgb(140, 222, 255), 0.25)
		end
	end
	for _, side in { -1, 1 } do
		rim(race.cf(mid, side * half, top) * CFrame.Angles(0, -side * math.pi / 2, 0), len)
	end
	rim(race.cf(d1, 0, top), half * 2)
	rim(race.cf(d0, 0, top) * CFrame.Angles(0, math.pi, 0), half * 2)
	-- rock under the bed
	for d = d0 + 20, d1 - 20, 34 do
		for _, x in { -36, 0, 36 } do
			local h = rng:NextNumber(14, 30) + (if x == 0 then 14 else 0)
			D({ Name = "Rock", Size = Vector3.new(rng:NextNumber(30, 40), h, rng:NextNumber(30, 40)), CFrame = race.cf(d, x, bed - 4 - h / 2) * CFrame.Angles(0, rng:NextNumber(-0.3, 0.3), 0), Color = if rng:NextNumber() < 0.4 then ROCK_D else ROCK, Material = Enum.Material.Slate, Parent = f })
		end
	end
	-- foam round the rocks that stand in the water
	for _, p in race.platforms do
		if p[4] == 0 then
			local ring = disc(f, race.at((p[1] + p[2]) / 2, 0, top + 0.35), math.min(p[3], p[2] - p[1]) * 0.62, 0.3, FOAM, Enum.Material.SmoothPlastic, "SeaFoam")
			ring.CanCollide, ring.CanQuery, ring.CastShadow, ring.Transparency = false, false, false, 0.35
		end
	end
	-- plants on the bed, off to the sides
	for k = 1, 26 do
		local d = d0 + 18 + (k - 1) * (len - 36) / 25
		local cf = race.cf(d, (if k % 2 == 0 then 1 else -1) * rng:NextNumber(24, half - 8), bed) * CFrame.Angles(0, rng:NextNumber(0, 6), 0)
		if k % 3 == 0 then
			SeaPlants.place("SeaGrass", cf, Vector3.new(7, 5, 7), k, f)
		else
			SeaPlants.place("KelpTall", cf, Vector3.new(4.6, rng:NextNumber(10, 18), 4.4), k, f)
		end
	end
end

local function raceCourse(root: Folder)
	local f = Util.folder("RaceCourse", root)
	local race = Layout.race
	local colors = { start = rgb(240, 245, 255), check = rgb(120, 230, 255), ledge = rgb(190, 230, 245), kelp = rgb(150, 210, 160), finish = rgb(255, 230, 120) }
	local KELP = rgb(60, 165, 85)
	for _, p in race.platforms do
		local d0, d1, w, y, kind = p[1], p[2], p[3], p[4], p[5]
		local len = d1 - d0
		slab(f, race.cf((d0 + d1) / 2, 0, y), Vector3.new(w, 3, len), colors[kind], Enum.Material.SmoothPlastic, "Platform")
		D({ Name = "Edge", Size = Vector3.new(w + 0.3, 0.4, len + 0.3), CFrame = race.cf((d0 + d1) / 2, 0, y - 0.5), Color = GAME_COLORS.Race, Material = Enum.Material.Neon, Parent = f })
		rockUnder(f, race.at((d0 + d1) / 2, 0, y), math.min(w, len) / 2)
	end
	-- glowing currents (conveyors)
	for i, cur in race.currents do
		local d0, d1, w, y, push = cur[1], cur[2], cur[3], cur[4], cur[5]
		local cf = race.cf((d0 + d1) / 2, 0, y)
		local belt = slab(f, cf, Vector3.new(w, 3, d1 - d0), if i % 2 == 0 then rgb(50, 150, 230) else rgb(70, 180, 250), Enum.Material.SmoothPlastic, "Current")
		belt.AssemblyLinearVelocity = cf.RightVector * push
		for k = 0, math.floor((d1 - d0) / 6) - 1 do
			local acf_ = race.cf(d0 + 3 + k * 6, 0, y + 0.05) * CFrame.Angles(0, if push > 0 then -math.pi / 2 else math.pi / 2, 0)
			D({ Name = "Arrow", Size = Vector3.new(0.8, 0.1, 3), CFrame = acf_, Color = Color3.new(1, 1, 1), Material = Enum.Material.Neon, Transparency = 0.3, Parent = f })
			D({ Name = "Arrow", Size = Vector3.new(2.6, 0.1, 0.8), CFrame = acf_ * CFrame.new(0, 0, -1.3), Color = Color3.new(1, 1, 1), Material = Enum.Material.Neon, Transparency = 0.3, Parent = f })
		end
	end
	-- kelp slalom stalks
	for k, s in race.slalom do
		local cf = race.cf(s[1], s[2], 0)
		local stalk = P({ Name = "KelpStalk", Size = Vector3.new(2.4, 14, 2.4), CFrame = cf * CFrame.new(0, 7, 0), Color = KELP, Material = Enum.Material.SmoothPlastic, Parent = f })
		if SeaPlants.place("KelpTall", cf, Vector3.new(4.4, 15, 4.2), k, f) then
			stalk.Transparency = 1 -- still the solid obstacle, the smooth kelp is what you see
			stalk.CastShadow = false
			continue
		end
		for l = 0, 2 do
			D({ Name = "KelpLeaf", Size = Vector3.new(3.4, 0.3, 1.4), CFrame = cf * CFrame.new(1.6 * (if l % 2 == 0 then 1 else -1), 4 + l * 4, 0) * CFrame.Angles(0, 0, math.rad(if l % 2 == 0 then 25 else -25)), Color = rgb(90, 195, 100), Parent = f })
		end
		local _ = k
	end
	for k, s in race.stones do
		local cf = race.cf(s[1], s[2], 0)
		slab(f, cf, Vector3.new(s[3], 3, s[3]), if k % 2 == 0 then rgb(255, 140, 170) else rgb(255, 180, 110), Enum.Material.SmoothPlastic, "Stone")
		D({ Name = "StoneRock", Size = Vector3.new(s[3] * 0.6, -race.bedY - 3, s[3] * 0.6), CFrame = cf * CFrame.new(0, (race.bedY - 3) / 2, 0), Color = ROCK, Material = Enum.Material.Slate, Parent = f })
	end
	-- bubble elevator (the client lifts anyone inside its column)
	do
		local e = race.elevator
		local base = race.cf(e.d, e.x, e.y)
		local column = P({ Name = "BubbleLift", Shape = Enum.PartType.Cylinder, Size = Vector3.new(e.height, e.radius * 2, e.radius * 2), CFrame = base * CFrame.new(0, e.height / 2, 0) * CFrame.Angles(0, 0, math.rad(90)), Color = rgb(150, 225, 255), Material = Enum.Material.Glass, Transparency = 0.75, CanCollide = false, CanQuery = false, Parent = f })
		column:SetAttribute("Lift", e.lift)
		column:SetAttribute("Height", e.height)
		column:SetAttribute("Radius", e.radius)
		column:SetAttribute("Push", 14)
		column:SetAttribute("PushDir", race.origin.LookVector)
		CollectionService:AddTag(column, "BubbleLift")
		disc(f, base.Position + Vector3.new(0, 0.2, 0), e.radius + 0.6, 0.3, rgb(120, 220, 255), Enum.Material.Neon, "LiftPad").CanCollide = false
		for k = 0, 9 do
			local a = k * 1.7
			D({ Name = "Bubble", Shape = Enum.PartType.Ball, Size = Vector3.new(1, 1, 1) * (0.6 + (k % 3) * 0.4), CFrame = base * CFrame.new(math.cos(a) * 2.2, 2 + k * 2.6, math.sin(a) * 2.2), Color = Color3.new(1, 1, 1), Material = Enum.Material.Glass, Transparency = 0.4, Parent = f })
		end
	end
	do
		local r = race.ramp
		ramp(f, race.at(r[1], r[5], r[2]), race.at(r[3], r[5], r[4]), r[6], rgb(150, 220, 255))
	end
	-- whirlpool spinner: round platform + a spinning bar (physics hinge so it really pushes)
	do
		local sw = race.sweeper
		local top = race.at(sw.d, sw.x, sw.y)
		disc(f, top, sw.radius, 3, rgb(60, 140, 210), Enum.Material.SmoothPlastic, "WhirlpoolFloor")
		for k = 1, 4 do
			local ringPart = disc(f, top + Vector3.new(0, 0.05 * k, 0), sw.radius - k * 3.5, 0.2, if k % 2 == 0 then rgb(90, 190, 250) else rgb(170, 230, 255), Enum.Material.Neon, "WhirlRing")
			ringPart.CanCollide = false
			ringPart.Transparency = 0.35
		end
		local base = P({ Name = "SweeperHub", Size = Vector3.new(3, 3, 3), Position = top + Vector3.new(0, 1.5, 0), Color = rgb(255, 90, 90), CanCollide = false, Parent = f })
		local bar = Instance.new("Part")
		bar.Name = "SweeperBar"
		bar.Size = Vector3.new(sw.radius * 2 - 2, 1.6, 1.6)
		bar.CFrame = CFrame.new(top + Vector3.new(0, 1.6, 0))
		bar.Color = rgb(255, 90, 90)
		bar.Material = Enum.Material.Neon
		bar.Anchored = false
		bar.CustomPhysicalProperties = PhysicalProperties.new(40, 0.3, 0.5)
		bar.Parent = f
		local a0 = Instance.new("Attachment")
		a0.CFrame = CFrame.new(0, 0.1, 0) * CFrame.Angles(0, 0, math.rad(90))
		a0.Parent = base
		local a1 = Instance.new("Attachment")
		a1.CFrame = CFrame.Angles(0, 0, math.rad(90))
		a1.Parent = bar
		local hinge = Instance.new("HingeConstraint")
		hinge.Attachment0 = a0
		hinge.Attachment1 = a1
		hinge.ActuatorType = Enum.ActuatorType.Motor
		hinge.AngularVelocity = sw.speed
		hinge.MotorMaxTorque = 1e9
		hinge.MotorMaxAcceleration = 50
		hinge.Parent = bar
	end
	-- giant clams: pads you hop across; their top shells snap shut (the race logic moves them)
	local clams = Util.folder("Clams", f)
	for i, c in race.clams do
		local pad = disc(clams, race.at(c[1], c[2], race.jellyY), race.clamRadius, 2, rgb(225, 175, 235), Enum.Material.SmoothPlastic, "ClamPad")
		pad:SetAttribute("Index", i)
		local inner = disc(clams, race.at(c[1], c[2], race.jellyY + 0.1), race.clamRadius - 1, 0.2, rgb(255, 225, 240), Enum.Material.SmoothPlastic, "ClamInner")
		inner.CanCollide = false
		inner:SetAttribute("Index", i)
		local topShell = D({ Name = "ClamTop", Shape = Enum.PartType.Cylinder, Size = Vector3.new(1.2, race.clamRadius * 2, race.clamRadius * 2), CFrame = race.clamTopCF(c, 1), Color = rgb(200, 150, 220), Parent = clams })
		topShell:SetAttribute("Index", i)
		-- a ribbed, domed shell on the lid (welded: it moves with it). Flat space: +Y = outside, +Z = the hinge
		local lid, r = topShell.CFrame * CFrame.Angles(0, 0, -math.pi / 2), race.clamRadius
		local function onLid(props: { [string]: any })
			props.Parent = clams
			local p = D(props)
			local weld = Instance.new("WeldConstraint")
			weld.Part0, weld.Part1 = topShell, p
			weld.Parent = p
			p.Massless = true
			p.Anchored = false
		end
		for k, dome in { { 0.8, 0.95, rgb(214, 166, 232) }, { 0.52, 1.65, rgb(230, 190, 242) } } do
			onLid({ Name = "ClamDome" .. k, Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.8, r * 2 * dome[1], r * 2 * dome[1]), CFrame = lid * CFrame.new(0, dome[2], 0) * CFrame.Angles(0, 0, math.pi / 2), Color = dome[3] })
		end
		-- a scalloped edge all round, and pale teeth on the side that bites
		for k = 0, 13 do
			local a = k / 14 * math.pi * 2
			local edge = lid * CFrame.Angles(0, a, 0)
			onLid({ Name = "ClamScallop", Size = Vector3.new(1.35, 1.5, 1.2), CFrame = edge * CFrame.new(0, 0.3, -r + 0.35), Color = if k % 2 == 0 then rgb(168, 112, 200) else rgb(226, 184, 240) })
			if math.cos(a) > 0.2 then
				onLid({ Name = "ClamTooth", Size = Vector3.new(0.8, 0.9, 0.6), CFrame = edge * CFrame.new(0, -0.8, -r + 0.6), Color = rgb(255, 246, 250) })
			end
		end
		D({ Name = "ClamPearl", Shape = Enum.PartType.Ball, Size = Vector3.new(1.6, 1.6, 1.6), CFrame = race.cf(c[1] + 2.4, c[2], race.jellyY + 0.8), Color = rgb(255, 250, 240), Material = Enum.Material.Neon, Parent = clams })
	end
	-- the kelp forest with its jellies
	for _, j in race.jellies do
		prop("Jelly", race.cf(j[1], j[2], race.jellyY), f, { shadow = false })
	end
	for k = 0, 13 do
		local d = 322 + k * 4.3
		local x = if k % 2 == 0 then -14 else 14
		local kh = 16 + (k % 3) * 4
		if SeaPlants.place("KelpTall", race.cf(d, x, race.jellyY), Vector3.new(5, kh, 4.6), k, f) then
			continue
		end
		D({ Name = "KelpForest", Size = Vector3.new(1.6, kh, 0.5), CFrame = race.cf(d, x, race.jellyY + kh / 2), Color = if k % 3 == 0 then rgb(90, 195, 100) else KELP, Parent = f })
	end
	-- checkpoint flags
	for i = 1, #race.checkpoints do
		local cp = race.checkpoints[i]
		for _, side in { -1, 1 } do
			D({ Name = "Flag", Size = Vector3.new(1, 10, 1), CFrame = race.cf(cp[1], side * 11, cp[3] + 5), Color = rgb(255, 255, 255), Parent = f })
			D({ Name = "FlagCloth", Size = Vector3.new(0.3, 3, 4), CFrame = race.cf(cp[1], side * 11, cp[3] + 8.5) * CFrame.new(0, 0, 2), Color = GAME_COLORS.Race, Material = Enum.Material.Neon, Parent = f })
		end
	end
	-- ramp jump to the finish (a boost current runs up it)
	do
		local r = race.finishRamp
		local low, high = race.at(r[1], 0, r[2]), race.at(r[3], 0, r[4])
		local slope = ramp(f, low, high, r[5], rgb(80, 190, 250), Enum.Material.SmoothPlastic, "FinishRamp")
		slope.AssemblyLinearVelocity = (high - low).Unit * r[6]
		for k = 0, 2 do
			D({ Name = "Arrow", Size = Vector3.new(3, 0.1, 0.8), CFrame = CFrame.lookAt(low:Lerp(high, 0.25 + k * 0.25), high) * CFrame.new(0, 0.05, 0), Color = Color3.new(1, 1, 1), Material = Enum.Material.Neon, Parent = f })
		end
	end
	local fd = race.finishD
	for _, side in { -1, 1 } do
		D({ Name = "FinishPost", Size = Vector3.new(2, 16, 2), CFrame = race.cf(fd, side * 14, 30 + 8), Color = rgb(255, 255, 255), CanCollide = true, Parent = f })
	end
	for k = 0, 13 do
		for row = 0, 1 do
			D({ Name = "Checker", Size = Vector3.new(2, 2, 0.6), CFrame = race.cf(fd, -13 + k * 2, 30 + 14 + row * 2), Color = if (k + row) % 2 == 0 then rgb(20, 20, 30) else rgb(255, 255, 255), Parent = f })
		end
	end
	-- the lighthouse at the end
	do
		local lh = race.lighthouse
		for k = 0, 5 do
			local seg = disc(f, race.at(lh[1], lh[2], 30 + 4 + k * 4), 3.4 - k * 0.2, 4, if k % 2 == 0 then rgb(235, 60, 60) else rgb(250, 250, 250), Enum.Material.SmoothPlastic, "Lighthouse")
			seg.CanCollide = true
		end
		local lamp = disc(f, race.at(lh[1], lh[2], 30 + 28), 2.6, 4, rgb(255, 240, 160), Enum.Material.Neon, "Lamp")
		local light = Instance.new("PointLight")
		light.Range = 40
		light.Brightness = 3
		light.Color = rgb(255, 240, 160)
		light.Parent = lamp
		disc(f, race.at(lh[1], lh[2], 30 + 30), 3.2, 2, rgb(235, 60, 60), Enum.Material.SmoothPlastic, "LampRoof")
	end
	-- the one trophy of the race: it floats behind the line and turns (client/MiniActs/Race)
	do
		local minis = ReplicatedStorage:FindFirstChild("MiniModels")
		local source = minis and minis:FindFirstChild("Champion Cup")
		if source and source:IsA("Model") then
			local cup = source:Clone()
			cup.Name = "FinishCup"
			for _, d in cup:GetDescendants() do
				if d:IsA("BasePart") then
					d.Anchored, d.CanCollide, d.CanTouch, d.CanQuery = true, false, false, false
				end
			end
			cup:PivotTo(race.cf(467, 0, 31.2))
			cup.Parent = f
		else
			prop("Trophy", race.cf(472, -4, 30), f, { scale = 2.5, collide = true })
		end
	end
	local startSign = D({ Name = "StartSign", Size = Vector3.new(24, 5, 1), CFrame = race.cf(1, 0, 14) * CFrame.Angles(0, math.pi, 0), Transparency = 1, Parent = f })
	Util.surfaceText(startSign, Enum.NormalId.Front, "KELP CURRENT COURSE >>>", rgb(255, 255, 255), 25)
	raceSea(f)
	clouds(f, race.at(240, 0, race.bedY - 30), 160, 16) -- under the sea
end

---------------------------------------------------------------------------
-- Boss Lagoon (greybox): a lagoon pool where the boss surfaces, rocks for cover and the respawn
-- rock on the lobby side
---------------------------------------------------------------------------
local function bossArena(root: Folder)
	local f = Util.folder("BossArena", root)
	local z = Layout.zones.Boss
	local B = Layout.boss
	arenaBase(f, "Boss", rgb(225, 210, 170), Enum.Material.Sand)
	local pool = disc(f, z.arena.Position + Vector3.new(0, 0.15, 0), 24, 0.3, rgb(40, 120, 190), Enum.Material.Glass, "Lagoon")
	pool.CanCollide = false
	pool.Transparency = 0.2
	for k = 0, 15 do
		local a = k / 16 * math.pi * 2
		D({ Name = "PoolStone", Size = Vector3.new(4, 1.4, 4), CFrame = acf("Boss", math.cos(a) * 25, 0.7, math.sin(a) * 25) * CFrame.Angles(0, a, 0), Color = rgb(140, 130, 115), Material = Enum.Material.Slate, Parent = f })
	end
	for _, c in B.cover do
		local p = Layout.arenaAt("Boss", c[1], 0, c[2])
		Util.rock(f, p.X, p.Y, p.Z, 6, rgb(120, 110, 100))
	end
	-- the respawn rock: hit players wait here for a few seconds
	local r = B.rock
	local top = Layout.arenaAt("Boss", r[1], r[2], r[3])
	disc(f, top, B.rockRadius, r[2], rgb(110, 100, 92), Enum.Material.Slate, "RespawnRock")
	disc(f, top + Vector3.new(0, 0.1, 0), B.rockRadius - 1.5, 0.2, rgb(120, 230, 255), Enum.Material.Neon, "RespawnGlow").CanCollide = false
	local s = sign(f, acf("Boss", r[1], r[2] + 7, r[3] + 3) * CFrame.Angles(0, math.pi, 0), Vector3.new(14, 2.5, 0.5), "RESPAWN ROCK", rgb(30, 40, 80), Color3.new(1, 1, 1), 30)
	s.TextStrokeTransparency = 0
	for k = 0, 7 do
		prop("Buoy", ring(z, z.arenaRadius + 10, k * math.pi / 4, -8), f, { shadow = false })
	end
end

---------------------------------------------------------------------------
function Island.ensure(map: Instance): Folder
	local existing = map:FindFirstChild("MiniGameIsland")
	if existing then
		return existing :: Folder
	end
	local root = Instance.new("Folder")
	root.Name = "MiniGameIsland"
	Util.startPacing()
	plaza(root)
	local zoneIds = table.clone(Layout.order)
	table.insert(zoneIds, Layout.bossId)
	for _, id in zoneIds do
		local ok, err = pcall(function()
			bridge(Util.folder(id .. "Bridge", root), id)
			lobby(root, id)
		end)
		if not ok then
			warn("[MiniGameIsland] lobby", id, err)
		end
	end
	for _, build in { dodgeArena, pearlArena, treasureArena, tilesArena, raceCourse, bossArena } do
		local ok, err = pcall(build, root)
		if not ok then
			warn("[MiniGameIsland] arena:", err)
		end
	end
	Util.stopPacing()
	root.Parent = map
	-- the sweeper bar is physics-driven by the server
	local bar = root:FindFirstChild("SweeperBar", true) :: BasePart?
	if bar then
		pcall(function()
			bar:SetNetworkOwner(nil)
		end)
	end
	return root
end

return Island
