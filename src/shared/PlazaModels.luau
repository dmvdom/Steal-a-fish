-- Written by assets/blender/make_plaza.py: don't edit by hand, re-run the script.
-- Shell Square lobby kit: semi-realistic Blender models for the plaza (assets/models/PlazaKit.glb).
-- In the place: templates are ServerStorage.PlazaKit.<model> (pivot = bottom centre, front = -Z, which
-- faces the fountain on rim spots and the sea for the arch). Parts with the Accent attribute take a tint.
-- name -> { model, spot = which HubLayout spot it fills ("center", "fountain", "arch", "lamps",
--   "signposts", "portals", or a HubLayout.spots key), size = bounding box in studs, parts,
--   tint = parts to recolour, screen = { center, size } of the live text / screen part the builder
--   still places (model space), plus extras: deckTop, eggMount, lid hinge }.
-- Everything on the deck sits on the deck top (HubLayout.deckTop + groundLift = 1.25); the Daily Chest
-- dock and the portal frames stand on the sand.
return {
	Deck = {
		model = "PlazaDeck",
		spot = "center",
		note = "Round boardwalk deck, radius 34, top at y 1.25, with the white stone kerb.",
		size = { 70.4, 1.6, 70.4 },
		parts = { "Base", "Planks", "PlanksDark", "Kerb" },
		tint = {  },
		deckTop = 1.25,
	},
	Fountain = {
		model = "PlazaFountain",
		spot = "fountain",
		note = "Stone fountain basin, radius 8, 2.4 tall, with water, a carved centre pedestal and shell spouts. Sits on the deck top.",
		size = { 17, 8.8, 17 },
		parts = { "Stone", "Trim", "Water", "Shells", "Spray" },
		tint = {  },
		eggMount = { 0, 8.8, 0 },
		water = "Water",
	},
	GoldenEgg = {
		model = "PlazaGoldenEgg",
		spot = "fountain",
		note = "The polished Golden Egg that sits on the fountain pedestal (eggMount). 4.8 wide, 7.6 tall.",
		size = { 4.89, 7.6, 4.89 },
		parts = { "Gold", "Band" },
		tint = {  },
	},
	Arch = {
		model = "PlazaArch",
		spot = "arch",
		note = "Seaward entrance arch: painted striped posts at x +-13, sign beam frame at y 18. The text panel stays a part (screen).",
		size = { 30.2, 23.8, 4.2 },
		parts = { "Posts", "Accent", "Frame", "Footings", "Gold", "Rope", "Floats" },
		tint = { "Accent" },
		screen = {
			center = { 0, 19, -0.75 },
			size = { 28, 3.6 },
		},
	},
	LampPost = {
		model = "PlazaLampPost",
		spot = "lamps",
		note = "Cast-iron lamp post, 7.8 tall, lantern glass + glowing bulb (put the PointLight in Bulb).",
		size = { 1.33, 7.89, 1.4 },
		parts = { "Iron", "Glass", "Bulb", "Brass" },
		tint = {  },
	},
	Signpost = {
		model = "PlazaSignpost",
		spot = "signposts",
		note = "Wooden signpost, 12 tall, with three arrow boards behind the text signs (text signs stay parts, 11 x 1.8, at y 10.5 / 8.3 / 6.1, front face at z -0.15).",
		size = { 14, 12.85, 1.5 },
		parts = { "Post", "Boards", "Cap" },
		tint = {  },
		screen = {
			center = { 0, 10.5, -0.2 },
			size = { 11, 1.8 },
			rows = 3,
			rowStep = -2.2,
		},
	},
	Leaderboard = {
		model = "PlazaLeaderboard",
		spot = "LeaderThieves / LeaderRich / LeaderFast",
		note = "Leaderboard frame: carved posts, moulded frame, small roof. Screen 7 x 9 stays a part.",
		size = { 11, 13.65, 1.6 },
		parts = { "Frame", "Trim", "Accent", "Gold", "Footings" },
		tint = { "Accent" },
		screen = {
			center = { 0, 6.7, -0.35 },
			size = { 7, 9 },
		},
	},
	WhatsOnBoard = {
		model = "PlazaWhatsOnBoard",
		spot = "WhatsOn",
		note = "What's On board frame. Screen 8 x 6 stays a part.",
		size = { 12, 10.65, 1.6 },
		parts = { "Frame", "Trim", "Accent", "Gold", "Footings" },
		tint = { "Accent" },
		screen = {
			center = { 0, 5.2, -0.35 },
			size = { 8, 6 },
		},
	},
	OddsWallFrame = {
		model = "PlazaOddsWallFrame",
		spot = "OddsWall",
		note = "Egg Odds Wall frame. Screen 11 x 6.5 stays a part.",
		size = { 15, 11.15, 1.6 },
		parts = { "Frame", "Trim", "Accent", "Gold", "Footings" },
		tint = { "Accent" },
		screen = {
			center = { 0, 5.45, -0.35 },
			size = { 11, 6.5 },
		},
	},
	GemHut = {
		model = "PlazaGemHut",
		spot = "GemHut",
		note = "Beach hut shop, 8 x 7 footprint, counter on the front (-Z, faces the fountain). Sign panel over the counter stays a part.",
		size = { 10.22, 9.4, 9.23 },
		parts = { "Floor", "Walls", "Posts", "Counter", "SignFrame", "Thatch" },
		tint = {  },
		screen = {
			center = { 0, 6, -3.55 },
			size = { 5.6, 1.2 },
		},
	},
	DecorHut = {
		model = "PlazaDecorHut",
		spot = "DecorHut",
		note = "Beach hut shop, 8 x 7 footprint, counter on the front (-Z, faces the fountain). Sign panel over the counter stays a part.",
		size = { 9.2, 9.6, 8.82 },
		parts = { "Floor", "Walls", "Posts", "Counter", "SignFrame", "Accent", "Canvas" },
		tint = { "Accent" },
		screen = {
			center = { 0, 6, -3.55 },
			size = { 5.6, 1.2 },
		},
	},
	DailyChestDock = {
		model = "PlazaDailyChestDock",
		spot = "DailyChest",
		note = "Little wooden dock on posts with the Daily Chest (lid = Lid/LidTrim, hinge at the back top edge). Stands on the sand, not the deck.",
		size = { 8.64, 4.48, 8 },
		parts = { "Deck", "Posts", "Rope", "Chest", "Bands", "Lid", "LidTrim" },
		tint = {  },
		lid = {
			parts = { "Lid", "LidTrim" },
			hinge = { 0, 3, 1.9 },
			axis = "X",
		},
	},
	RebirthStatue = {
		model = "PlazaRebirthStatue",
		spot = "RebirthStatue",
		note = "Marble fish statue on a stepped plinth, 6 x 6 footprint, about 10 tall. Plaque on the front stays a part.",
		size = { 5.8, 10.15, 5.8 },
		parts = { "Plinth", "Fish", "Gold", "Accent" },
		tint = { "Accent" },
		screen = {
			center = { 0, 2.3, -1.66 },
			size = { 2.6, 0.8 },
		},
	},
	PortalFrame = {
		model = "PlazaPortalFrame",
		spot = "portals",
		note = "Stone portal arch, 10 x 3 footprint, opening 8 wide x 11 tall for the glowing PortalCore (a part). Accent = rune stones, tint per destination.",
		size = { 12.4, 14.78, 3 },
		parts = { "Stone", "StoneDark", "Accent", "Moss" },
		tint = { "Accent" },
		screen = {
			center = { 0, 6.5, 0 },
			size = { 8, 11 },
		},
	},
}
