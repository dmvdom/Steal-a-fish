-- The VIP Cabana just off Shell Square: a two-tier thatched beach lounge with a wall aquarium, a pearl
-- throne, a hot tub, a smoothie bar, sofas and a light-up dance floor. Purely a hangout: nothing inside
-- gives cash, Speed or eggs.
-- Everyone can see in, only VIP pass owners can go in: the "VipGate" part is solid and client/ShowPieces
-- opens it for owners on their own screen; VipDoor.server.luau sends anyone else back out.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local Util = require(script.Parent.Util)
local P, D, prop = Util.P, Util.D, Util.prop

local VipCabana = {}

local rgb = Color3.fromRGB
local M = Enum.Material
local WHITE = Color3.new(1, 1, 1)
local WOOD, DARK = rgb(176, 122, 78), rgb(98, 62, 44)
local THATCH = { rgb(222, 180, 104), rgb(204, 160, 88), rgb(232, 194, 122) }
local GOLD = rgb(226, 158, 44)
local PLUM, VELVET = rgb(74, 34, 84), rgb(190, 34, 74)
local CORAL, TEAL, CREAM = rgb(255, 132, 112), rgb(50, 190, 200), rgb(255, 244, 226)

-- footprint, deck height, post height (studs). Local frame: +Z = toward the plaza, y = 0 on the sand
local W, DEPTH, FLOOR, H = 26, 22, 1.2, 11
VipCabana.SIZE = Vector3.new(W, FLOOR + H, DEPTH)
VipCabana.DOOR = 7 -- width of the way in

function VipCabana.at(x: number, y: number, z: number): CFrame
	return HubLayout.spots.VipCabana * CFrame.new(x, y, -z) -- the spot's -Z looks at the plaza
end
local at = VipCabana.at

local function light(parent: Instance, color: Color3, range: number, bright: number)
	local l = Instance.new("PointLight")
	l.Color, l.Range, l.Brightness, l.Shadows = color, range, bright, false
	l.Parent = parent
end

function VipCabana.ensure(map: Instance): Model
	local existing = map:FindFirstChild("VipCabana")
	if existing then
		return existing :: Model
	end
	local m = Instance.new("Model")
	m.Name = "VipCabana"
	local hw, hd = W / 2, DEPTH / 2
	local top = FLOOR + H

	-- a solid / a decoration part at (x, y, z)
	local function put(fn: any, name: string, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material?, more: { [string]: any }?): BasePart
		local props: { [string]: any } = { Name = name, Size = size, CFrame = cf, Color = color, Material = mat or M.SmoothPlastic, Parent = m }
		for k, v in more or {} do
			props[k] = v
		end
		return fn(props)
	end
	-- an upright cylinder
	local function round(fn: any, name: string, width: number, height: number, cf: CFrame, color: Color3, mat: Enum.Material?, more: { [string]: any }?): BasePart
		more = more or {}
		more.Shape = Enum.PartType.Cylinder
		return put(fn, name, Vector3.new(height, width, width), cf * CFrame.Angles(0, 0, math.rad(90)), color, mat, more)
	end
	local function ball(name: string, d: number, cf: CFrame, color: Color3, mat: Enum.Material?, more: { [string]: any }?): BasePart
		more = more or {}
		more.Shape = Enum.PartType.Ball
		return put(D, name, Vector3.one * d, cf, color, mat, more)
	end
	local function seat(cf: CFrame, size: Vector3)
		put(P, "LoungeSeat", size, cf, WHITE, nil, { Class = "Seat", Transparency = 1, CanCollide = false })
	end

	-----------------------------------------------------------------------
	-- deck, steps, red carpet, ropes
	-----------------------------------------------------------------------
	put(P, "Deck", Vector3.new(W, FLOOR, DEPTH), at(0, FLOOR / 2, 0), WOOD, M.WoodPlanks)
	put(D, "DeckBand", Vector3.new(W + 0.5, 0.35, DEPTH + 0.5), at(0, FLOOR - 0.3, 0), GOLD, M.SmoothPlastic)
	put(D, "DeckSkirt", Vector3.new(W + 0.8, 0.6, DEPTH + 0.8), at(0, 0.3, 0), DARK, M.WoodPlanks)
	put(P, "Step", Vector3.new(10, 0.6, 2.2), at(0, 0.3, hd + 1.1), DARK, M.WoodPlanks)
	for _, c in { { 7.4, 0.08, 0.62, hd + 1.1, 2.24 }, { 7.4, 0.3, 0.12, hd + 5.2, 6 }, { 5.4, 0.08, FLOOR + 0.02, 7, 8 } } do
		put(D, "Carpet", Vector3.new(c[1] - 1.6, c[2], c[5]), at(0, c[3], c[4]), VELVET, M.Fabric)
		for _, s in { -1, 1 } do
			put(D, "CarpetEdge", Vector3.new(0.3, c[2] + 0.02, c[5]), at(s * (c[1] / 2 - 0.65), c[3], c[4]), GOLD, M.SmoothPlastic)
		end
	end
	for _, s in { -1, 1 } do
		local x = s * 4.3
		for i = 0, 2 do
			local z = hd + 2.8 + i * 2.7
			round(D, "RopeFoot", 1, 0.2, at(x, 0.1, z), GOLD, M.SmoothPlastic)
			round(D, "RopePost", 0.3, 3, at(x, 1.5, z), GOLD, M.SmoothPlastic)
			ball("RopeKnob", 0.55, at(x, 3.1, z), GOLD, M.SmoothPlastic)
			if i < 2 then -- a rope that sags: two pieces to a low middle
				for k = 0, 1 do
					local a, b = at(x, 2.75 - 0.65 * k, z + 1.35 * k).Position, at(x, 2.1 + 0.65 * k, z + 1.35 * (k + 1)).Position
					put(D, "VelvetRope", Vector3.new(0.28, 0.28, (a - b).Magnitude + 0.1), CFrame.lookAt((a + b) / 2, b), VELVET, M.Fabric)
				end
			end
		end
	end

	-----------------------------------------------------------------------
	-- carved posts with gold rings and a string of lights
	-----------------------------------------------------------------------
	for _, p in { { -hw + 0.9, hd - 0.9 }, { hw - 0.9, hd - 0.9 }, { -4.4, hd - 0.9 }, { 4.4, hd - 0.9 }, { -hw + 0.9, -hd + 0.9 }, { hw - 0.9, -hd + 0.9 } } do
		local x, z = p[1], p[2]
		round(P, "Post", 1.1, H, at(x, FLOOR + H / 2, z), DARK, M.Wood)
		round(D, "PostFoot", 1.8, 0.7, at(x, FLOOR + 0.35, z), rgb(236, 220, 186), M.Limestone)
		for _, y in { 0.85, 5.4, 9.6 } do
			round(D, "PostRing", 1.4, 0.28, at(x, FLOOR + y, z), GOLD, M.SmoothPlastic)
		end
		round(D, "PostHead", 1.8, 0.6, at(x, top - 0.3, z), GOLD, M.SmoothPlastic)
		for k = 1, 9 do
			ball("ShowBulb", 0.26, at(x, FLOOR + 0.6 + k, z) * CFrame.Angles(0, k * 0.9, 0) * CFrame.new(0, 0, -0.62), rgb(255, 230, 160), M.Neon)
		end
	end

	-----------------------------------------------------------------------
	-- the roof: two tiers of layered thatch with a hanging fringe, a pearl on top
	-----------------------------------------------------------------------
	put(P, "Ceiling", Vector3.new(W + 1, 0.5, DEPTH + 1), at(0, top + 0.25, 0), DARK, M.WoodPlanks)
	local function tier(y: number, w: number, d: number, layers: number, inset: number, rise: number)
		for k = 0, layers - 1 do
			local lw, ld = w - k * inset, d - k * inset
			put(P, "Thatch", Vector3.new(lw, rise + 0.15, ld), at(0, y + (k + 0.5) * rise, 0), THATCH[k % 3 + 1], M.Grass)
		end
		-- fringe under the eaves
		for _, side in { { w, d, false }, { d, w, true } } do
			local n = math.floor(side[1] / 1.25)
			for i = 0, n - 1 do
				local u = -side[1] / 2 + (i + 0.5) * side[1] / n
				for _, s in { -1, 1 } do
					local v = s * (side[2] / 2 - 0.12)
					local cf = if side[3] then at(v, y - 0.35, u) else at(u, y - 0.35, v)
					local size = if side[3] then Vector3.new(0.3, 1.1 + (i % 3) * 0.25, 1.1) else Vector3.new(1.1, 1.1 + (i % 3) * 0.25, 0.3)
					put(D, "Fringe", size, cf, THATCH[(i + 1) % 3 + 1], M.Grass)
				end
			end
		end
	end
	tier(top + 0.6, W + 5, DEPTH + 5, 5, 3.2, 0.75)
	put(D, "RoofCollar", Vector3.new(11.4, 1.8, 7.8), at(0, top + 5, 0), PLUM, M.SmoothPlastic)
	put(D, "RoofGlow", Vector3.new(11.6, 0.3, 8), at(0, top + 5.2, 0), GOLD, M.Neon)
	tier(top + 6.2, 14.5, 11, 4, 2.6, 0.8)
	round(D, "PearlStand", 2.6, 0.6, at(0, top + 9.6, 0), GOLD, M.SmoothPlastic)
	local pearl = prop("MiniModels", "Giant Pearl", 2.8, at(0, top + 11.1, 0), m, "Topper")
	if pearl then
		local glow = pearl:FindFirstChildWhichIsA("BasePart", true)
		if glow then
			light(glow, rgb(255, 230, 250), 16, 1)
		end
	end

	-----------------------------------------------------------------------
	-- the sign
	-----------------------------------------------------------------------
	local sz = hd + 3.1
	put(D, "SignFrame", Vector3.new(15.4, 4, 0.5), at(0, top + 1.5, sz), GOLD, M.SmoothPlastic)
	local sign = put(D, "SignBoard", Vector3.new(14.6, 3.2, 0.5), at(0, top + 1.5, sz + 0.12), PLUM)
	local label = Util.surfaceText(sign, Enum.NormalId.Front, "👑 VIP CABANA 👑", rgb(255, 222, 120), 40)
	label.Font = Enum.Font.DenkOne
	for i = 0, 15 do
		for _, s in { -1, 1 } do
			ball("ShowBulb", 0.34, at(-7.5 + i, top + 1.5 + s * 1.82, sz + 0.3), rgb(255, 236, 170), M.Neon)
		end
	end

	-----------------------------------------------------------------------
	-- the wall aquarium (client/ShowPieces swims the fish in it)
	-----------------------------------------------------------------------
	local tz = -hd + 1.5
	put(P, "TankFoot", Vector3.new(19, 1.4, 3), at(0, FLOOR + 0.7, tz), PLUM)
	put(P, "TankTop", Vector3.new(19, 0.7, 3), at(0, FLOOR + 8.75, tz), PLUM)
	for _, s in { -1, 1 } do
		put(P, "TankSide", Vector3.new(0.6, 8, 3), at(s * 9.2, FLOOR + 4.9, tz), PLUM)
		put(D, "TankTrim", Vector3.new(18.4, 0.25, 0.25), at(0, FLOOR + 4.9 + s * 3.5, tz + 1.5), GOLD, M.SmoothPlastic)
		put(D, "TankTrim", Vector3.new(0.25, 7.2, 0.25), at(s * 8.95, FLOOR + 4.9, tz + 1.5), GOLD, M.SmoothPlastic)
	end
	put(D, "TankBack", Vector3.new(17.8, 7, 0.2), at(0, FLOOR + 4.9, tz - 1.35), rgb(38, 146, 205), M.SmoothPlastic)
	put(D, "TankSand", Vector3.new(17.8, 0.5, 2.6), at(0, FLOOR + 1.6, tz), rgb(240, 215, 165), M.Sand)
	local water = put(P, "VipTank", Vector3.new(17.8, 7, 2.4), at(0, FLOOR + 4.9, tz + 0.15), rgb(90, 210, 255), M.Glass, { Transparency = 0.72, CastShadow = false })
	light(water, rgb(90, 200, 255), 18, 1.3)
	for i, c in { { "ReefBranchCoral", 2, -7 }, { "ReefTubeCoral", 1.9, -4.2 }, { "ReefAnemone", 1.7, -1.4 }, { "ReefBrainCoral", 1.8, 1.4 }, { "ReefFanCoral", 2.4, 4.2 }, { "ReefBranchCoral", 1.9, 7.2 } } do
		prop("ReefKit", c[1], c[2], at(c[3], FLOOR + 1.75, tz - 0.1) * CFrame.Angles(0, i, 0), m)
	end

	-----------------------------------------------------------------------
	-- the pearl throne in front of it
	-----------------------------------------------------------------------
	round(P, "ThroneStep", 8, 0.5, at(0, FLOOR + 0.25, -5.4), PLUM)
	round(D, "ThroneRim", 8.3, 0.2, at(0, FLOOR + 0.4, -5.4), GOLD, M.SmoothPlastic)
	prop("MiniModels", "Pearl Throne", 6.4, at(0, FLOOR + 0.5, -5.8), m)
	seat(at(0, FLOOR + 1.9, -5), Vector3.new(2, 0.4, 2))

	-----------------------------------------------------------------------
	-- hot tub, front left
	-----------------------------------------------------------------------
	local hx, hz = -8, 5
	round(P, "TubWall", 7.6, 1.5, at(hx, FLOOR + 0.75, hz), WOOD, M.WoodPlanks)
	round(D, "TubRim", 7.9, 0.3, at(hx, FLOOR + 1.55, hz), GOLD, M.SmoothPlastic)
	local tub = round(D, "TubWater", 6.6, 0.2, at(hx, FLOOR + 1.68, hz), rgb(60, 200, 215), M.Glass, { Transparency = 0.2 })
	light(tub, rgb(90, 230, 240), 12, 1)
	local foam = put(D, "TubFoam", Vector3.new(4.6, 0.1, 4.6), at(hx, FLOOR + 1.8, hz), WHITE, nil, { Transparency = 1 })
	local steam = Instance.new("ParticleEmitter")
	steam.Texture = "rbxasset://textures/particles/smoke_main.dds"
	steam.Color = ColorSequence.new(WHITE)
	steam.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.3, 0.8), NumberSequenceKeypoint.new(1, 1) })
	steam.Size = NumberSequence.new(0.8, 2.4)
	steam.Lifetime, steam.Speed, steam.Rate = NumberRange.new(1.6, 2.6), NumberRange.new(0.8, 1.6), 7
	steam.Parent = foam
	for k = 1, 10 do
		local a = k * 2.4
		ball("TubBubble", 0.35 + (k % 3) * 0.2, at(hx + math.cos(a) * (0.7 + k * 0.2), FLOOR + 1.75, hz + math.sin(a) * (0.7 + k * 0.2)), WHITE, nil, { Transparency = 0.25 })
	end
	for k = 0, 3 do
		local a = math.rad(45 + k * 90)
		local p = at(hx + math.cos(a) * 2.3, FLOOR + 1.1, hz + math.sin(a) * 2.3).Position
		seat(CFrame.lookAt(p, at(hx, FLOOR + 1.1, hz).Position), Vector3.new(1.6, 0.3, 1.6))
	end

	-----------------------------------------------------------------------
	-- smoothie bar, front right
	-----------------------------------------------------------------------
	local bx = 7.6
	put(P, "Bar", Vector3.new(1.6, 3, 8), at(bx, FLOOR + 1.5, 4.6), PLUM)
	put(D, "BarGlow", Vector3.new(1.7, 0.18, 8.1), at(bx, FLOOR + 0.5, 4.6), rgb(255, 110, 190), M.Neon)
	put(P, "BarTop", Vector3.new(2.3, 0.35, 8.8), at(bx, FLOOR + 3.15, 4.6), CREAM, M.Marble)
	put(P, "Shelf", Vector3.new(0.6, 7, 8), at(hw - 1.1, FLOOR + 3.5, 4.6), DARK, M.Wood)
	local juice = { CORAL, TEAL, rgb(255, 200, 70), rgb(255, 120, 190), rgb(150, 110, 255), rgb(130, 220, 110) }
	for row = 0, 2 do
		put(D, "ShelfBoard", Vector3.new(1, 0.18, 7.8), at(hw - 1.7, FLOOR + 2.8 + row * 1.7, 4.6), GOLD, M.SmoothPlastic)
		for i = 0, 6 do
			local z, y = 4.6 - 3.3 + i * 1.1, FLOOR + 2.9 + row * 1.7
			local c = juice[(i + row * 2) % 6 + 1]
			round(D, "Bottle", 0.5, 0.8, at(hw - 1.7, y + 0.4, z), c, M.Glass, { Transparency = 0.15 })
			round(D, "BottleNeck", 0.2, 0.35, at(hw - 1.7, y + 0.95, z), CREAM)
		end
	end
	for i = 0, 2 do
		local z = 2.2 + i * 2.4
		round(D, "StoolFoot", 1.3, 0.15, at(bx - 2.4, FLOOR + 0.1, z), GOLD, M.SmoothPlastic)
		round(D, "StoolLeg", 0.3, 1.8, at(bx - 2.4, FLOOR + 0.95, z), GOLD, M.SmoothPlastic)
		round(P, "StoolTop", 1.7, 0.45, at(bx - 2.4, FLOOR + 1.95, z), juice[i + 1], M.Fabric)
		seat(CFrame.lookAt(at(bx - 2.4, FLOOR + 2.1, z).Position, at(bx, FLOOR + 2.1, z).Position), Vector3.new(1.5, 0.3, 1.5))
		-- a coconut drink with a straw and a little umbrella
		ball("Coconut", 0.85, at(bx - 0.4, FLOOR + 3.7, z), DARK)
		round(D, "CoconutMilk", 0.6, 0.1, at(bx - 0.4, FLOOR + 4.02, z), CREAM)
		put(D, "Straw", Vector3.new(0.1, 1, 0.1), at(bx - 0.6, FLOOR + 4.4, z) * CFrame.Angles(0, 0, 0.25), CORAL)
		round(D, "Umbrella", 0.8, 0.1, at(bx - 0.1, FLOOR + 4.7, z) * CFrame.Angles(0, 0, -0.35), juice[i + 3])
	end

	-----------------------------------------------------------------------
	-- sofas in the back corners
	-----------------------------------------------------------------------
	for _, s in { -1, 1 } do
		local x, z = s * 10.4, -4.4
		put(P, "SofaBase", Vector3.new(3, 1.3, 6.6), at(x, FLOOR + 0.65, z), PLUM)
		put(D, "SofaCushion", Vector3.new(2.6, 0.5, 6.2), at(x - s * 0.15, FLOOR + 1.45, z), VELVET, M.Fabric)
		put(P, "SofaBack", Vector3.new(0.8, 3, 6.6), at(x + s * 1.3, FLOOR + 1.9, z), PLUM)
		put(D, "SofaBackTrim", Vector3.new(0.95, 0.2, 6.75), at(x + s * 1.3, FLOOR + 3.45, z), GOLD, M.SmoothPlastic)
		for k = -1, 1, 2 do
			put(P, "SofaArm", Vector3.new(3, 2, 0.7), at(x, FLOOR + 1, z + k * 3.4), PLUM)
			put(D, "Pillow", Vector3.new(0.6, 1.3, 1.3), at(x + s * 0.6, FLOOR + 2.3, z + k * 2.2) * CFrame.Angles(0, 0, s * 0.25), if k > 0 then GOLD else TEAL, M.Fabric)
			local p = at(x - s * 0.2, FLOOR + 1.75, z + k * 1.4).Position
			seat(CFrame.lookAt(p, at(0, FLOOR + 1.75, z + k * 1.4).Position), Vector3.new(1.8, 0.3, 2))
		end
		round(P, "SideTable", 2, 1.3, at(s * 6.7, FLOOR + 0.65, -4.4), WOOD, M.Wood)
		round(D, "SideTableTop", 2.4, 0.2, at(s * 6.7, FLOOR + 1.4, -4.4), GOLD, M.SmoothPlastic)
		prop("DecorTemplates", if s < 0 then "DecorGoldHeap" else "DecorPearlLamp", 1.5, at(s * 6.7, FLOOR + 1.5, -4.4), m)
	end

	-----------------------------------------------------------------------
	-- dance floor and chandelier
	-----------------------------------------------------------------------
	put(D, "DanceEdge", Vector3.new(7, 0.1, 7), at(0, FLOOR + 0.05, 2), GOLD, M.SmoothPlastic)
	for i = 0, 8 do
		put(D, "DanceTile", Vector3.new(2.1, 0.14, 2.1), at((i % 3 - 1) * 2.2, FLOOR + 0.07, 2 + (i // 3 - 1) * 2.2), juice[i % 6 + 1], M.Neon)
	end
	round(D, "LampRod", 0.25, 1.6, at(0, top - 0.8, 2), GOLD, M.SmoothPlastic)
	round(D, "LampRing", 5, 0.3, at(0, top - 1.7, 2), GOLD, M.SmoothPlastic)
	local core = ball("LampCore", 1.5, at(0, top - 2.2, 2), rgb(230, 170, 90), M.Neon)
	light(core, rgb(255, 214, 150), 26, 1)
	for k = 0, 9 do
		local a = math.rad(k * 36)
		put(D, "LampCrystal", Vector3.new(0.3, 1.1 + (k % 2) * 0.5, 0.3), at(math.cos(a) * 2.2, top - 2.4 - (k % 2) * 0.25, 2 + math.sin(a) * 2.2), if k % 2 == 0 then rgb(150, 225, 255) else rgb(255, 160, 225), M.Glass, { Transparency = 0.1 })
	end

	-----------------------------------------------------------------------
	-- outside: palms in gold pots, coral
	-----------------------------------------------------------------------
	for _, s in { -1, 1 } do
		round(P, "Pot", 3, 1.8, at(s * (hw + 0.2), 0.9, hd + 3), GOLD, M.SmoothPlastic)
		prop("BlenderModels", "PalmShort", 7, at(s * (hw + 0.2), 1.6, hd + 3) * CFrame.Angles(0, s, 0), m)
		prop("ReefKit", "ReefBranchCoral", 2.4, at(s * (hw + 1.4), 0, hd - 4), m)
		prop("BlenderModels", "Conch", 1.8, at(s * (hw + 1.6), 0, 0) * CFrame.Angles(0, s * 2, 0), m)
	end

	-----------------------------------------------------------------------
	-- VIP only: glass front with a door, and unseen walls on the other sides
	-----------------------------------------------------------------------
	local door = VipCabana.DOOR
	local wing = (W - 2 - door) / 2 -- a glass rail each side of the door
	for _, s in { -1, 1 } do
		local x = s * (door / 2 + wing / 2)
		put(D, "GlassRail", Vector3.new(wing, 2.6, 0.2), at(x, FLOOR + 1.4, hd - 0.9), rgb(170, 230, 255), M.Glass, { Transparency = 0.5 })
		put(D, "RailTop", Vector3.new(wing, 0.25, 0.4), at(x, FLOOR + 2.8, hd - 0.9), GOLD, M.SmoothPlastic)
		put(P, "Wall", Vector3.new(wing + 1, H, 0.4), at(x + s * 0.5, FLOOR + H / 2, hd - 0.9), WHITE, nil, { Transparency = 1, CastShadow = false })
		put(P, "Wall", Vector3.new(0.4, H, DEPTH), at(s * (hw - 0.2), FLOOR + H / 2, 0), WHITE, nil, { Transparency = 1, CastShadow = false })
		put(D, "SideRail", Vector3.new(0.3, 0.3, DEPTH - 2), at(s * (hw - 0.3), FLOOR + 3, 0), GOLD, M.SmoothPlastic)
	end
	put(P, "Wall", Vector3.new(W, H, 0.4), at(0, FLOOR + H / 2, -hd + 0.2), WHITE, nil, { Transparency = 1, CastShadow = false })
	local gate = put(P, "VipGate", Vector3.new(door, H, 0.4), at(0, FLOOR + H / 2, hd - 0.9), rgb(255, 214, 110), M.ForceField, { Transparency = 0.2, CastShadow = false })
	local plate = put(D, "VipPlate", Vector3.new(5.6, 2.9, 0.2), at(0, FLOOR + 4.6, hd - 0.55), PLUM)
	put(D, "VipPlateEdge", Vector3.new(6, 3.3, 0.14), at(0, FLOOR + 4.6, hd - 0.62), GOLD, M.SmoothPlastic)
	local t = Util.surfaceText(plate, Enum.NormalId.Front, "🔒 VIP ONLY\nR$" .. Config.Store.Passes.VIP.price, CREAM, 50)
	t.Font = Enum.Font.DenkOne
	gate:SetAttribute("Note", "Solid for non-VIP; client/ShowPieces opens it for owners, VipDoor.server keeps everyone else out")
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "VipPrompt"
	prompt.ActionText = "Get VIP"
	prompt.ObjectText = "VIP Cabana"
	prompt.HoldDuration = 0.3
	prompt.MaxActivationDistance = 10
	prompt.RequiresLineOfSight = false
	prompt.Parent = plate

	m.Parent = map
	return m
end

return VipCabana
