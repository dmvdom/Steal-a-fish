-- Where everything in Shell Square is: the plaza at spawn in the middle of the home beach,
-- between the shoreline (Config.SAFE_Z) and the bases (Config.PLOT_Z). Read by the builder
-- (server/Map/Plaza.luau), PlotService (spawn) and HubDecor (keeps its props out of the plaza).
--
-- The whole plaza stays inside |x| <= 38 so the walks from the six bases (x = +-50, +-150,
-- +-250) down to the sea never cross it, and it's all on the beach, so it's a safe zone.
-- Spots for things later steps add (boards, huts, statue) are marked here. The realm portal row
-- and the Daily Chest dock are gone (2026-12-07): the chest is a HUD button now, and the real
-- Cosmic Depths / Dream Rift portals stand further along the beach (Map/Terrain, x = +-90).
local HubLayout = {}

local CX, CZ = 0, 70 -- plaza centre (the old hub spawn)
HubLayout.center = Vector3.new(CX, 0, CZ) -- y = 0 is the beach; add the deck height on top
HubLayout.radius = 34
HubLayout.deckTop = 0.75 -- above the boardwalk (0.6) so faces never share a plane; + groundLift

-- spawn pad between the fountain and the arch, facing the sea (-z)
HubLayout.spawn = CFrame.lookAt(Vector3.new(CX, 3.5, CZ - 16), Vector3.new(CX, 3.5, CZ - 60))
HubLayout.fountain = { pos = Vector3.new(CX, 0, CZ + 2), radius = 8 }
HubLayout.arch = { pos = Vector3.new(CX, 0, CZ - 33), halfWidth = 13, height = 18 } -- seaward edge

-- signposts by the arch: arrows to the areas
HubLayout.signposts = { Vector3.new(CX - 19, 0, CZ - 27), Vector3.new(CX + 19, 0, CZ - 27) }

-- spots round the rim (everything faces the fountain)
local function rim(angleDeg: number, r: number?): CFrame
	local a = math.rad(angleDeg)
	local p = Vector3.new(CX + math.cos(a) * (r or 30), 0, CZ + math.sin(a) * (r or 30))
	return CFrame.lookAt(p, Vector3.new(CX, 0, CZ))
end
HubLayout.rim = rim

HubLayout.spots = {
	-- step 2: leaderboards (west rim) + the What's On board
	LeaderThieves = rim(150),
	LeaderRich = rim(172),
	LeaderFast = rim(194),
	WhatsOn = rim(30),
	LeaderTank = rim(90, 31), -- Fanciest Tank (Big Tank skins), between the huts on the inland side
	-- step 3: the Egg Odds Wall (east rim)
	OddsWall = rim(6),
	-- step 4: stalls on the inland side and the Rebirth Statue
	GemHut = rim(58),
	DecorHut = rim(122),
	RebirthStatue = rim(-24, 29),
	FishermanStall = rim(-130, 21), -- Old Barnacle's shop (Map/FishermanStall), between the spawn and the west boards
	RivetStand = rim(-50, 21), -- Rivet's Boat Garage (Map/RivetStand), the mirror of Old Barnacle's shop
	VipCabana = rim(180, 72), -- on the open sand west of the deck, between the base paths (store chat, Map/VipCabana.luau)
}

-- is (x, z) inside the plaza (plus a margin)? Used to keep beach props out.
function HubLayout.inPlaza(x: number, z: number, margin: number?): boolean
	local m = margin or 4
	if Vector2.new(x - CX, z - CZ).Magnitude <= HubLayout.radius + m then
		return true
	end
	-- the arch strip between the plaza and the shore (kept clear of beach props)
	return math.abs(x - CX) <= 38 and z >= 14 and z <= CZ
end

return HubLayout
