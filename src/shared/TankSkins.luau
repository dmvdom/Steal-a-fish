-- Written by assets/blender/make_tank_skins.py: don't edit by hand, re-run the script.
-- Big Tank skins (assets/models/TankSkins.glb). In the place: templates are ServerStorage.TankSkins.<model>.
-- Skin space: origin = plot floor top under the tank centre = plot-space (0, 0.8, 34.75) in
-- server/Map/BigTank.luau, front glass at z -8.25 (faces -Z), glass box x -25..25, sand top y 3.45.
-- The game keeps its own Water, Header (Count text) and PromptPart: `header` is the rect the skin's
-- HeaderFrame surrounds (model space). Glass / SideGlass / PortholeGlass are separate parts.
-- id -> { model, name, note, parts, glassTint, glassTransparency, glow = { parts, color, range, main? }
--   (Neon parts to light), sparkle = parts to give Sparkles, header, trophy = boss that unlocks it, default,
--   pass = Config.Store pass that grants it (no gem/cash price) }.
return {
	BambooHut = {
		model = "TankSkinBambooHut",
		name = "Bamboo Hut",
		note = "Default skin: bamboo frame with lashed joints, a woven reed back wall, a plank stand with rope and a thatch fringe along the front, with two tiki masks on the front pillars.",
		parts = { "Glass", "SideGlass", "Sand", "Bamboo", "BambooNodes", "Stand", "StandTrim", "Rope", "BackWall", "Thatch", "Tiki", "TikiPaint", "HeaderFrame" },
		glassTint = { 170, 230, 245 },
		glassTransparency = 0.65,
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		default = true,
	},
	CoralReef = {
		model = "TankSkinCoralReef",
		name = "Coral Reef",
		note = "Pillars of stacked pink coral rock, brain-coral bumps along the rim, branching coral bursting from the top corners, a reef-rock stand and a teal back wall with coral reliefs. Glowing anemones at the corners.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "BrainCoral", "Coral", "CoralPurple", "Stand", "StandTrim", "BackWall", "WallCoral", "Glow", "HeaderFrame" },
		glassTint = { 150, 235, 230 },
		glassTransparency = 0.65,
		glow = {
			parts = { "Glow" },
			color = { 90, 255, 220 },
			range = 8,
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
	},
	PirateGalleon = {
		model = "TankSkinPirateGalleon",
		name = "Pirate Galleon",
		note = "A galleon: the stand is a curved wooden hull with brass portholes, the frame is dark ship timber with gold caps and rope rails, a plank back wall, and a mast with a skull flag at the back corner. Ship's wheel on the front of the hull.",
		parts = { "Glass", "SideGlass", "Sand", "Stand", "StandTrim", "Frame", "Gold", "Rope", "BackWall", "Brass", "PortholeGlass", "Flag", "FlagSkull", "HeaderFrame" },
		glassTint = { 175, 220, 230 },
		glassTransparency = 0.65,
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
	},
	SunsetGlass = {
		model = "TankSkinSunsetGlass",
		name = "Sunset Glass",
		note = "Matches the Sunset Lagoon look: a warm cream frame banded in coral and orange, pink-gold sand, warm glass, a back wall painted as a sunset sky with a glowing sun, and a string of lanterns along the front rim.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "FrameBands", "FrameOrange", "Stand", "StandTrim", "WallSky1", "WallSky2", "WallSky3", "WallSky4", "Sun", "Lanterns", "Rope", "HeaderFrame" },
		glassTint = { 255, 200, 170 },
		glassTransparency = 0.6,
		glow = {
			parts = { "Sun", "Lanterns" },
			color = { 255, 170, 110 },
			range = 10,
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
	},
	CrystalCavern = {
		model = "TankSkinCrystalCavern",
		name = "Crystal Cavern",
		note = "Dark cave-rock frame and stand overgrown with glowing violet and cyan crystal clusters, a rough cave back wall with crystals, and lilac sand.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "Stand", "BackWall", "WallRock", "Crystals", "CrystalsCyan", "HeaderFrame" },
		glassTint = { 200, 180, 255 },
		glassTransparency = 0.62,
		glow = {
			parts = { "Crystals", "CrystalsCyan" },
			color = { 190, 120, 255 },
			range = 10,
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
	},
	AbyssRune = {
		model = "TankSkinAbyssRune",
		name = "Abyss Rune",
		note = "Near-black obsidian frame and stand carved with glowing cyan runes, a deep-navy back wall with a glowing rune circle, and black sand.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "Stand", "StandTrim", "BackWall", "Runes", "HeaderFrame" },
		glassTint = { 60, 120, 140 },
		glassTransparency = 0.55,
		glow = {
			parts = { "Runes" },
			color = { 90, 230, 255 },
			range = 9,
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
	},
	GoldenThrone = {
		model = "TankSkinGoldenThrone",
		name = "Golden Throne",
		note = "Royal: fluted gold columns with capitals and crowns on top, a red velvet stand trimmed in gold, a velvet back wall with a gold fish crest, and jewels set in the rim that sparkle.",
		parts = { "Glass", "SideGlass", "Sand", "Gold", "GoldDark", "Stand", "BackWall", "Gems", "GemsBlue", "HeaderFrame" },
		glassTint = { 255, 235, 180 },
		glassTransparency = 0.62,
		glow = {
			parts = { "Gems" },
			color = { 255, 220, 140 },
			range = 6,
		},
		sparkle = { "Gems", "Gold" },
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
	},
	ClamjawWreck = {
		model = "TankSkinClamjawWreck",
		name = "Clamjaw's Wreck",
		note = "Boss trophy (beat Captain Clamjaw): a battered shipwreck frame of splintered planks with barnacles and chains, giant clam shells on the top corners, a rotten-hull back wall, and Clamjaw's huge claw mounted over the sign.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "Splinters", "Stand", "Barnacles", "Chain", "ClamShells", "Pearls", "BackWall", "Claw", "ClawTips", "HeaderFrame" },
		glassTint = { 160, 210, 200 },
		glassTransparency = 0.6,
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		trophy = "Captain Clamjaw",
	},
	MatriarchLantern = {
		model = "TankSkinMatriarchLantern",
		name = "Matriarch's Lantern",
		note = "Boss trophy (beat the Lantern Matriarch): a deep-sea angler tank. Dark navy frame with glowing bioluminescent spots, a row of fangs along the top front, an abyss back wall full of glowing specks, and the Matriarch's lantern lure arching over the tank from the back.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "Stand", "Fangs", "Gums", "Spots", "BackWall", "LureStalk", "Lure", "HeaderFrame" },
		glassTint = { 80, 120, 170 },
		glassTransparency = 0.55,
		glow = {
			parts = { "Lure", "Spots" },
			color = { 120, 255, 230 },
			range = 14,
			main = "Lure",
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		trophy = "The Lantern Matriarch",
	},
	TidewyrmStorm = {
		model = "TankSkinTidewyrmStorm",
		name = "Tidewyrm's Storm",
		note = "Boss trophy (beat the Old Tidewyrm): weathered lighthouse-stone pillars with the Tidewyrm's scaly teal coils wrapped round them and its head rearing over the sign, foam-crested waves along the stand, and a storm-grey back wall split by glowing lightning.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "FrameDark", "Stand", "Foam", "Waves", "Coils", "Fins", "Eyes", "BackWall", "Clouds", "Lightning", "HeaderFrame" },
		glassTint = { 140, 190, 200 },
		glassTransparency = 0.6,
		glow = {
			parts = { "Lightning", "Eyes" },
			color = { 255, 240, 140 },
			range = 12,
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		trophy = "Old Tidewyrm",
	},
	MoonlitPearl = {
		model = "TankSkinMoonlitPearl",
		name = "Moonlit Pearl",
		note = "Pass skin (Tide Glass Skins): pearly white frame with silver trim and pearl beads, a night-sky back wall with a glowing moon and stars, pale moon-sand, and a giant pearl in an open shell crowning the sign.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "Silver", "Pearls", "Stand", "BackWall", "Moon", "Stars", "Shell", "Pearl", "HeaderFrame" },
		glassTint = { 215, 215, 255 },
		glassTransparency = 0.62,
		glow = {
			parts = { "Moon", "Stars", "Pearl" },
			color = { 210, 220, 255 },
			range = 12,
			main = "Moon",
		},
		sparkle = { "Pearls" },
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		pass = "TideSkins",
	},
	AuroraJelly = {
		model = "TankSkinAuroraJelly",
		name = "Aurora Jelly",
		note = "Pass skin (Tide Glass Skins): a frame of soft see-through jelly glass in pink and cyan, glowing jellyfish lamps drifting along the top with trailing tentacles, and an aurora of green, teal and violet ribbons across a deep-blue back wall.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "FrameCyan", "Stand", "StandTrim", "BackWall", "Aurora", "AuroraViolet", "Jellies", "Tentacles", "HeaderFrame" },
		glassTint = { 200, 235, 255 },
		glassTransparency = 0.6,
		glow = {
			parts = { "Jellies", "Aurora" },
			color = { 170, 255, 230 },
			range = 10,
			main = "Jellies",
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		pass = "TideSkins",
	},
	SunsetKoi = {
		model = "TankSkinSunsetKoi",
		name = "Sunset Koi",
		note = "Pass skin (Tide Glass Skins): glossy red-lacquer frame with black and gold caps, lily pads and lotus flowers along the rim, glowing paper lanterns on the corners, and orange-and-white koi swimming across a sunset back wall.",
		parts = { "Glass", "SideGlass", "Sand", "Frame", "Lacquer", "Gold", "Stand", "LilyPads", "Lotus", "Lanterns", "WallSky1", "WallSky2", "Sun", "Koi", "KoiWhite", "HeaderFrame" },
		glassTint = { 255, 215, 180 },
		glassTransparency = 0.62,
		glow = {
			parts = { "Lanterns", "Sun" },
			color = { 255, 170, 100 },
			range = 10,
			main = "Lanterns",
		},
		header = {
			center = { 0, 25.15, -8.3 },
			size = { 30, 5 },
		},
		pass = "TideSkins",
	},
}
