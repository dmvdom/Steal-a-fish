-- Where everything on the Mini-Game Island is. Read by the map builder (server/Map/MiniGameIsland)
-- and by the mini-game logic (server/MiniGameService) so they always agree.
--
-- A sky island high above the beach: a round plaza (spawn, portal home, gift odds board, host
-- crab) with five bridges out to five game zones. Each zone = a lobby (queue pad, podium, sign)
-- across a gap from its arena. Players only get into an arena by being teleported in.
local Layout = {}

local C = Vector3.new(0, 600, 150) -- plaza centre, top of the floor
Layout.center = C
Layout.Y = C.Y
Layout.plazaRadius = 70
Layout.spawn = CFrame.lookAt(C + Vector3.new(0, 3, 40), C + Vector3.new(0, 3, 0))
-- faces the plaza centre; off to the side so the Boss Lagoon bridge (angle 90) is clear
Layout.portal = CFrame.lookAt(C + Vector3.new(math.cos(math.rad(162)) * 60, 0, math.sin(math.rad(162)) * 60), C)
Layout.oddsBoard = CFrame.lookAt(C + Vector3.new(-30, 0, 52), C + Vector3.new(0, 0, 10))
Layout.host = CFrame.lookAt(C + Vector3.new(26, 0, 46), C + Vector3.new(0, 0, 30))
Layout.killY = C.Y - 140 -- below this (near the island) you're put back on the plaza

local LOBBY_R = 150 -- lobby centre distance from the plaza centre
local LOBBY_HALF = 22
local GAP = 30 -- between a lobby and its arena

local function dirOf(angle: number): Vector3
	local r = math.rad(angle)
	return Vector3.new(math.cos(r), 0, math.sin(r))
end

export type Zone = {
	id: string,
	angle: number,
	dir: Vector3,
	lobby: CFrame, -- lobby centre on its floor, looking toward the arena
	pad: CFrame, -- queue pad centre
	padRadius: number,
	arena: CFrame, -- arena centre on its floor, looking away from the plaza
	arenaRadius: number,
	podium: CFrame, -- podium pivot (bottom centre, front facing the lobby)
	exit: CFrame, -- where players come back to after a round
}

Layout.zones = {} :: { [string]: Zone }
Layout.order = { "Dodge", "Pearl", "Treasure", "Tiles", "Race" } -- the five queue-pad games
Layout.bossId = "Boss" -- the sixth zone: co-op bosses on a timer

local DEFS = {
	Dodge = { angle = -90, radius = 64 },
	Pearl = { angle = -18, radius = 72 },
	Treasure = { angle = 54, radius = 72 },
	Tiles = { angle = 126, radius = 46 },
	Race = { angle = 198, radius = 0 },
	Boss = { angle = 90, radius = 66 },
}

for id, d in DEFS do
	local dir = dirOf(d.angle)
	local lp = C + dir * LOBBY_R
	local lobby = CFrame.lookAt(lp, lp + dir)
	local ap = C + dir * (LOBBY_R + LOBBY_HALF + GAP + d.radius)
	Layout.zones[id] = {
		id = id,
		angle = d.angle,
		dir = dir,
		lobby = lobby,
		pad = lobby * CFrame.new(0, 0, -4),
		padRadius = 7,
		arena = CFrame.lookAt(ap, ap + dir),
		arenaRadius = d.radius,
		podium = lobby * CFrame.new(-14, 0, 8) * CFrame.Angles(0, -math.pi / 2, 0),
		exit = lobby * CFrame.new(0, 3, 14) * CFrame.Angles(0, math.pi, 0),
	}
end
Layout.lobbyHalf = LOBBY_HALF

-- Podium standing spots (1st, 2nd, 3rd) in the podium's space, feet height.
Layout.podiumSpots = { Vector3.new(0, 4.8, 0), Vector3.new(6.2, 3.3, 0), Vector3.new(-6.2, 2.3, 0) }

-- Map names (each game has its own themed map)
Layout.mapNames = { Dodge = "Reef Ring", Pearl = "Sunken Plaza", Treasure = "Wreck Cove", Tiles = "Jellyfish Bloom", Race = "Kelp Current Course", Boss = "Boss Lagoon" }

-- Arena-local point -> world (x right, y up, +z = toward the plaza)
function Layout.arenaAt(id: string, x: number, y: number, z: number): Vector3
	return Layout.zones[id].arena:PointToWorldSpace(Vector3.new(x, y, z))
end

---------------------------------------------------------------------------
-- Boss Lagoon: a round lagoon where a co-op boss surfaces. Getting hit sends you to the respawn
-- rock (on the lobby side) for a few seconds; nobody is ever knocked out.
---------------------------------------------------------------------------
Layout.boss = {
	rock = { 0, 8, 56 }, -- arena-local x, top height, z of the respawn rock
	rockRadius = 7,
	cover = { { -30, -18 }, { 32, -22 }, { -14, 30 }, { 22, 26 } }, -- rocks to hide behind { x, z }
}
function Layout.bossRockCF(): CFrame
	local r = Layout.boss.rock
	return Layout.zones.Boss.arena * CFrame.new(r[1], r[2] + 3, r[3]) * CFrame.Angles(0, 0, 0)
end

---------------------------------------------------------------------------
-- Shark Dodge - Reef Ring: round sand arena in a coral wall, tide pools, boulders that are
-- safe from one slam each (then they crack).
---------------------------------------------------------------------------
Layout.dodge = {
	wallRadius = 64,
	boulderSize = Vector3.new(9, 4.5, 9),
	boulders = {}, -- { x, z } arena-local
	pools = { { -20, 40, 8 }, { 12, -40, 9 }, { 45, 25, 7 } }, -- x, z, radius (clear of the boulders)
}
for k = 0, 5 do
	local a = k * math.pi / 3 + 0.35
	local r = if k % 2 == 0 then 30 else 42
	table.insert(Layout.dodge.boulders, { math.cos(a) * r, math.sin(a) * r })
end

---------------------------------------------------------------------------
-- Keep the Pearl - Sunken Plaza: ruined temple courtyard. A raised round dais in the middle (the
-- home of the pearl) with two ramps and two jump pads, broken pillars, kelp curtains, and a
-- temple on the far side whose two doors let the thief crabs out.
---------------------------------------------------------------------------
Layout.pearl = {
	daisRadius = 14,
	daisHeight = 6,
	ramps = { math.pi / 2, -math.pi / 2 }, -- angles (arena-local) the ramps come in from
	jumpPads = { 0, math.pi }, -- angles of the pads (they launch toward the middle)
	pillars = {}, -- { x, z, height }
	kelp = {}, -- { x, z, angle }
	templeZ = -60, -- temple facade (arena-local z, far side)
	doors = { -12, 12 }, -- door x positions in the facade
}
for k = 0, 9 do
	local a = k * math.pi / 5 + 0.3
	local r = if k % 2 == 0 then 36 else 46
	local x, z = math.cos(a) * r, math.sin(a) * r
	if z > -48 then -- keep the temple front clear
		table.insert(Layout.pearl.pillars, { x, z, ({ 18, 7, 13, 4, 16, 10 })[k % 6 + 1] })
	end
end
for k = 0, 7 do
	local a = k * math.pi / 4 + math.pi / 8
	table.insert(Layout.pearl.kelp, { math.cos(a) * 56, math.sin(a) * 56, a })
end
function Layout.pearlHome(): Vector3
	return Layout.arenaAt("Pearl", 0, Layout.pearl.daisHeight + 3.5, 0)
end

---------------------------------------------------------------------------
-- Treasure Rush - Wreck Cove: a beached shipwreck on a sandbar. Coins on the sand and deck, gems
-- up the mast, chests in the hold. A cannon on the stern fires you to the bow.
-- Ship space: x along the keel (bow at +x), y up from the sand, z across (arena-local z - shipZ).
---------------------------------------------------------------------------
Layout.wreck = {
	shipZ = 8, -- the ship sits a little toward the lobby side
	length = 64, -- x -32 .. 32
	beam = 18, -- z -9 .. 9
	deckY = 10,
	sternDeckY = 14, -- raised quarterdeck x -32 .. -20
	hatch = { -4, 0, 6 }, -- x, z, size (opening into the hold)
	breach = { 6, 16 }, -- hole in the +z hull side, x from .. to (walk into the hold)
	mastX = 6,
	yardY = 24,
	nestY = 38,
	cannon = { -27, -6 }, -- x, z on the quarterdeck (off to one side so the flight misses the mast)
	bowTarget = { 22, -6 },
	gangplanks = { { -12, 1 }, { 16, -1 } }, -- x, side (+1 = +z side)
}
function Layout.shipAt(x: number, y: number, z: number): Vector3
	return Layout.arenaAt("Treasure", x, y, z + Layout.wreck.shipZ)
end
function Layout.shipCF(x: number, y: number, z: number): CFrame
	return Layout.zones.Treasure.arena * CFrame.new(x, y, z + Layout.wreck.shipZ)
end

---------------------------------------------------------------------------
-- Jelly Drop - Jellyfish Bloom: three stacked layers of round jelly tiles on a hex grid over a
-- deep blue drop. Falling lands you on the layer below; below the last one you are out.
---------------------------------------------------------------------------
Layout.tiles = {
	rings = 5, -- hex rings around the centre tile (91 tiles a layer)
	radius = 4.3, -- tile radius
	pitch = 9.2, -- centre to centre
	layers = { 0, -24, -48 }, -- floor heights below the arena centre
	thickness = 1.2,
}
local SQ3 = math.sqrt(3)
-- every tile of one layer: { q, r, ring }
function Layout.tileCoords(): { { number } }
	local list = {}
	local n = Layout.tiles.rings
	for q = -n, n do
		for r = -n, n do
			local s = -q - r
			if math.abs(s) <= n then
				table.insert(list, { q, r, math.max(math.abs(q), math.abs(r), math.abs(s)) })
			end
		end
	end
	return list
end
-- arena-local x, z of hex tile (q, r)
function Layout.tileXZ(q: number, r: number): (number, number)
	local p = Layout.tiles.pitch
	return p * (q + r / 2), p * (r * SQ3 / 2)
end
-- the hex tile under arena-local x, z
function Layout.tileAt(x: number, z: number): (number, number)
	local p = Layout.tiles.pitch
	local r = z / (p * SQ3 / 2)
	local q = x / p - r / 2
	local s = -q - r
	local rq, rr, rs = math.floor(q + 0.5), math.floor(r + 0.5), math.floor(s + 0.5)
	local dq, dr, ds = math.abs(rq - q), math.abs(rr - r), math.abs(rs - s)
	if dq > dr and dq > ds then
		rq = -rr - rs
	elseif dr > ds then
		rr = -rq - rs
	end
	return rq, rr
end
function Layout.tileCenter(layer: number, q: number, r: number): Vector3
	local t = Layout.tiles
	local x, z = Layout.tileXZ(q, r)
	return Layout.arenaAt("Tiles", x, t.layers[layer] - t.thickness / 2, z)
end

---------------------------------------------------------------------------
-- Current Run - Kelp Current Course: a race along a glowing current through a kelp forest to a
-- lighthouse. Kelp slalom, coral stepping stones, a bubble elevator (or the ramp), a whirlpool
-- spinner, giant clams that snap shut, jellies in the kelp, a crosscurrent beam and a ramp jump.
-- `d` = distance along the course (studs, outward), `x` = sideways, `y` = height above the
-- island floor; everything is in the race's own space (Layout.race.origin).
---------------------------------------------------------------------------
do
	local z = Layout.zones.Race
	local o = C + z.dir * 196
	local origin = CFrame.lookAt(o, o + z.dir)
	local race = {}
	race.origin = origin
	function race.at(d: number, x: number, y: number): Vector3
		return origin:PointToWorldSpace(Vector3.new(x, y, -d))
	end
	function race.cf(d: number, x: number, y: number): CFrame
		return origin * CFrame.new(x, y, -d)
	end
	-- solid platforms: { d0, d1, width, y, colour key }
	race.platforms = {
		{ 0, 24, 32, 0, "start" },
		{ 150, 174, 26, 0, "check" },
		{ 176, 200, 24, 18, "ledge" },
		{ 236, 256, 24, 18, "check" },
		{ 320, 380, 30, 18, "kelp" },
		{ 380, 396, 24, 18, "check" },
		{ 452, 482, 32, 30, "finish" },
	}
	-- conveyor strips: { d0, d1, width, y, push x (studs/s) }
	race.currents = {
		{ 24, 39, 22, 0, 12 },
		{ 39, 54, 22, 0, -12 },
		{ 54, 69, 22, 0, 12 },
		{ 69, 84, 22, 0, -12 },
		{ 396, 436, 6, 18, 7 },
	}
	-- kelp slalom: solid kelp stalks on the current runway { d, x }
	race.slalom = { { 30, -5 }, { 38, 5 }, { 46, -6 }, { 54, 4 }, { 62, -4 }, { 70, 6 }, { 78, -5 } }
	-- coral stepping stones: { d, x, size }
	race.stones = { { 89, -5, 7 }, { 98.5, 5, 7 }, { 108, -6, 6.5 }, { 117.5, 4, 6.5 }, { 127, -5, 6 }, { 136.5, 5, 6 }, { 145, 0, 7 } }
	-- the bubble elevator lifts you from the checkpoint up to the ledge
	race.elevator = { d = 170, x = -6, y = 0, radius = 4, height = 28, lift = 40 }
	-- ramp up beside it (the slow way): d0, y0, d1, y1, x, width
	race.ramp = { 162, 0, 182, 18, 8, 5 }
	race.sweeper = { d = 218, x = 0, y = 18, radius = 18, speed = 1.7 }
	-- giant clams: { d, x, phase }; open, then they snap shut for a moment (standing on a shut
	-- clam sends you back to the checkpoint)
	race.clams = { { 262, -4, 0 }, { 271.5, 4, 0.5 }, { 281, -4, 0 }, { 290.5, 4, 0.5 }, { 300, -4, 0 }, { 309.5, 4, 0.5 } }
	race.clamRadius = 4.6
	race.clamCycle = 5.2 -- seconds per open/shut cycle
	race.clamShut = 1.1 -- seconds shut per cycle
	race.clamWarn = 1.3 -- seconds of warning before shutting
	race.clamSnap = 0.35 -- seconds the lid takes to come down (it only bites once it is down)
	race.clamBite = 3.9 -- it bites this close to its middle: the rim is safe
	-- top shell of clam `c`, open = 1 (wide open) .. 0 (shut). Hinged on the outer side, so an open lid
	-- never stands in your way.
	function race.clamTopCF(c, open: number): CFrame
		local r = race.clamRadius
		local side = if c[2] < 0 then -1 else 1
		local hinge = race.cf(c[1], c[2] + side * r, race.jellyY + 0.6) * CFrame.Angles(0, side * math.pi / 2, 0)
		return hinge * CFrame.Angles(math.rad(80) * open, 0, 0) * CFrame.new(0, 0.6, -r) * CFrame.Angles(0, 0, math.rad(90))
	end
	race.jellies = { { 330, -8 }, { 334, 8 }, { 344, -1 }, { 354, -10 }, { 355, 10 }, { 366, 0 }, { 376, 9 } } -- at least 13 studs apart
	race.jellyY = 18
	race.jellyRadius = 3.2
	-- ramp jump to the finish: from d0 (y0) up to d1 (y1), with a boost current
	race.finishRamp = { 436, 18, 450, 27.5, 10, 18 } -- d0, y0, d1, y1, width, boost
	race.lighthouse = { 474, 11 } -- d, x
	race.jumpPads = {}
	-- checkpoints: { d, x, y } (index 0 = start line)
	race.checkpoints = { [0] = { 12, 0, 0 }, { 160, 0, 0 }, { 246, 0, 18 }, { 388, 0, 18 } }
	race.finishD = 458
	race.finishY = 26
	-- the floating sea under the course: { d0, d1, half width }, its surface and its sandy bed
	race.sea = { -14, 508, 66 }
	race.seaY = -12
	race.bedY = -25
	race.fallY = race.seaY - 1 -- (a body's middle, so you are in the water up to your chest)
	function race.inSea(pos: Vector3): boolean
		local rel = origin:PointToObjectSpace(pos)
		return rel.Y < race.fallY and rel.Y > race.bedY - 6 and -rel.Z > race.sea[1] and -rel.Z < race.sea[2] and math.abs(rel.X) < race.sea[3]
	end
	race.par = 75 -- finish faster than this for a gold gift
	Layout.race = race
end

return Layout
