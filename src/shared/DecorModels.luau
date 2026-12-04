-- Written by assets/blender/make_decor.py: don't edit by hand, re-run the script.
-- The Blender decor kit for base decorating (assets/models/DecorKit.glb).
-- id -> { model = template name ("Decor<Id>"), display, zone = "deck" | "tank",
--   footprint = { x, z } in whole studs (front faces -Z), size = bounding box in studs,
--   parts = part names ("Accent" takes the base's accent colour),
--   anim = moving parts: lid (hinge point + axis + open angle in degrees), flicker / glow
--   (parts), sway (Kraken-style limbs: "Kelp1_2" = limb Kelp1 segment 2, joints = the
--   bottom of each segment), bubbles / water (emitter point),
--   mounts = attach points (the Fish Statue's fish goes at mounts.fish),
--   pass = the Config.Store pass that grants it (Sunset Decor Pack items have no price) }.
-- All points are relative to the model's pivot (bottom centre).
-- In the place: templates are ReplicatedStorage.DecorTemplates.<model> (uploaded asset
-- 100030623796718), pivot = bottom centre, parts with the Accent attribute take the base colour.
return {
	TreasureChest = {
		model = "DecorTreasureChest",
		display = "Sunken Treasure Chest",
		zone = "tank",
		footprint = { 4, 3 },
		size = { 3.4, 2.84, 2.98 },
		parts = { "Wood", "Accent", "Lid", "LidTrim", "Gold" },
		anim = {
			lid = {
				parts = { "Lid", "LidTrim" },
				hinge = { 0, 1.9, 1.15 },
				axis = "X",
				open = -70,
			},
		},
		mounts = {},
	},
	CoralCastle = {
		model = "DecorCoralCastle",
		display = "Coral Castle",
		zone = "tank",
		footprint = { 4, 4 },
		size = { 4.33, 5, 3.79 },
		parts = { "Coral", "Accent", "Door", "Branches" },
		anim = {},
		mounts = {},
	},
	BubbleVolcano = {
		model = "DecorBubbleVolcano",
		display = "Bubble Volcano",
		zone = "tank",
		footprint = { 4, 4 },
		size = { 3.68, 2.73, 3.59 },
		parts = { "Rock", "Lava", "Accent" },
		anim = {
			bubbles = {
				from = { 0, 2.6, 0 },
			},
		},
		mounts = {},
	},
	KelpBunch = {
		model = "DecorKelpBunch",
		display = "Kelp Bunch",
		zone = "tank",
		footprint = { 3, 3 },
		size = { 3.16, 7.14, 2.63 },
		parts = { "Accent", "Kelp1_1", "Kelp1_2", "Kelp1_3", "Kelp1_4", "Kelp2_1", "Kelp2_2", "Kelp2_3", "Kelp2_4", "Kelp3_1", "Kelp3_2", "Kelp3_3", "Kelp3_4" },
		anim = {
			sway = {
				limbs = {
					Kelp1 = { { -0.45, 0.4, 0.4 }, { -0.155, 2.025, 0.346 }, { -0.132, 3.65, 0.214 }, { -0.401, 5.275, 0.074 } },
					Kelp2 = { { 0.837, 0.4, -0.247 }, { 0.761, 1.7, -0.392 }, { 0.445, 3, -0.488 }, { 0.179, 4.3, -0.484 } },
					Kelp3 = { { 0.336, 0.4, 0.403 }, { 0.011, 1.4, 0.35 }, { -0.233, 2.4, 0.405 }, { -0.17, 3.4, 0.538 } },
				},
			},
		},
		mounts = {},
	},
	StoneArch = {
		model = "DecorStoneArch",
		display = "Stone Arch",
		zone = "tank",
		footprint = { 6, 2 },
		size = { 5.7, 3.66, 1.81 },
		parts = { "Stone", "Moss", "Accent" },
		anim = {},
		mounts = {},
	},
	GlowingAnemone = {
		model = "DecorGlowingAnemone",
		display = "Glowing Anemone",
		zone = "tank",
		footprint = { 3, 3 },
		size = { 2.99, 2.99, 3.16 },
		parts = { "Rock", "Accent", "Tips", "Body" },
		anim = {
			glow = {
				parts = { "Accent", "Tips" },
			},
		},
		mounts = {},
	},
	ShipwreckBow = {
		model = "DecorShipwreckBow",
		display = "Shipwreck Bow",
		zone = "tank",
		footprint = { 7, 4 },
		size = { 6.64, 4.61, 3.94 },
		parts = { "Hull", "Accent", "Mast", "Rope" },
		anim = {},
		mounts = {},
	},
	DiverHelmet = {
		model = "DecorDiverHelmet",
		display = "Diver's Helmet",
		zone = "tank",
		footprint = { 3, 3 },
		size = { 2.4, 2.75, 2.4 },
		parts = { "Brass", "Glass", "Accent", "Dark" },
		anim = {
			bubbles = {
				from = { 0, 2.6, 0 },
			},
		},
		mounts = {},
	},
	TikiTorch = {
		model = "DecorTikiTorch",
		display = "Tiki Torch",
		zone = "deck",
		footprint = { 1, 1 },
		size = { 0.9, 7.1, 0.9 },
		parts = { "Bamboo", "Accent", "Bowl", "Flame" },
		anim = {
			flicker = {
				parts = { "Flame" },
			},
		},
		mounts = {},
	},
	UmbrellaChair = {
		model = "DecorUmbrellaChair",
		display = "Beach Umbrella + Chair",
		zone = "deck",
		footprint = { 6, 6 },
		size = { 6, 7.3, 5.71 },
		parts = { "Pole", "Accent", "Canopy", "Frame", "Seat" },
		anim = {},
		mounts = {},
	},
	FishStatue = {
		model = "DecorFishStatue",
		display = "Fish Statue (plinth)",
		zone = "deck",
		footprint = { 3, 3 },
		size = { 2.9, 3.49, 2.9 },
		parts = { "Stone", "Accent", "Gold" },
		anim = {},
		mounts = {
			fish = { 0, 3.3, 0 },
		},
	},
	ShellFountain = {
		model = "DecorShellFountain",
		display = "Shell Fountain",
		zone = "deck",
		footprint = { 5, 5 },
		size = { 4.7, 3.69, 4.7 },
		parts = { "Stone", "Accent", "Water", "Shell", "Pearl" },
		anim = {
			water = {
				from = { 0, 3.7, -0.3 },
			},
		},
		mounts = {},
	},
	LanternString = {
		model = "DecorLanternString",
		display = "Lantern String",
		zone = "deck",
		footprint = { 8, 1 },
		size = { 7.9, 5.25, 0.66 },
		parts = { "Posts", "Rope", "Accent", "Glow" },
		anim = {
			glow = {
				parts = { "Glow" },
			},
		},
		mounts = {},
	},
	SurfboardRack = {
		model = "DecorSurfboardRack",
		display = "Surfboard Rack",
		zone = "deck",
		footprint = { 5, 2 },
		size = { 4.4, 3.72, 1.68 },
		parts = { "Rack", "Accent", "BoardRed", "BoardYellow", "Stripes" },
		anim = {},
		mounts = {},
	},
	RingPool = {
		model = "DecorRingPool",
		display = "Floating Ring Pool",
		zone = "deck",
		footprint = { 6, 6 },
		size = { 5.96, 1.69, 5.9 },
		parts = { "Accent", "Stripes", "Water", "Duck", "Beak" },
		anim = {},
		mounts = {},
	},
	PalmTree = {
		model = "DecorPalmTree",
		display = "Palm Tree",
		zone = "deck",
		footprint = { 4, 4 },
		size = { 11.1, 11.45, 10.58 },
		parts = { "Trunk", "LeavesLight", "LeavesDark", "Coconuts", "Accent", "Soil" },
		anim = {},
		mounts = {},
	},
	LanternArch = {
		model = "DecorLanternArch",
		display = "Lantern Arch",
		zone = "deck",
		footprint = { 6, 2 },
		size = { 5.9, 6.18, 0.7 },
		parts = { "Wood", "Accent", "Rope", "Glow" },
		anim = {
			glow = {
				parts = { "Glow" },
			},
		},
		mounts = {},
		pass = "SunsetDecor",
	},
	KoiPond = {
		model = "DecorKoiPond",
		display = "Koi Pond",
		zone = "deck",
		footprint = { 7, 6 },
		size = { 6.43, 0.88, 5.42 },
		parts = { "Stones", "Accent", "Water", "Koi", "KoiWhite", "LilyPads", "Lotus", "Glow" },
		anim = {
			glow = {
				parts = { "Glow" },
			},
		},
		mounts = {},
		pass = "SunsetDecor",
	},
	PearlLamp = {
		model = "DecorPearlLamp",
		display = "Pearl Lamp",
		zone = "deck",
		footprint = { 2, 2 },
		size = { 2.13, 3.87, 1.5 },
		parts = { "Stand", "Accent", "Shell", "Pearl" },
		anim = {
			glow = {
				parts = { "Pearl" },
			},
		},
		mounts = {},
		pass = "SunsetDecor",
	},
	SunsetGate = {
		model = "DecorSunsetGate",
		display = "Sunset Gate",
		zone = "deck",
		footprint = { 6, 2 },
		size = { 6.2, 7.7, 1.1 },
		parts = { "Stone", "Trim", "Accent", "Sun" },
		anim = {
			glow = {
				parts = { "Sun" },
			},
		},
		mounts = {},
		pass = "SunsetDecor",
	},
	JellyLamp = {
		model = "DecorJellyLamp",
		display = "Jelly Lamp",
		zone = "deck",
		footprint = { 2, 2 },
		size = { 1.71, 3.63, 1.8 },
		parts = { "Base", "Accent", "Jelly", "Tentacles" },
		anim = {
			glow = {
				parts = { "Jelly" },
			},
		},
		mounts = {},
		pass = "SunsetDecor",
	},
	GlowShellBench = {
		model = "DecorGlowShellBench",
		display = "Glow Shell Bench",
		zone = "deck",
		footprint = { 5, 2 },
		size = { 4.64, 3.22, 1.49 },
		parts = { "Seat", "Shell", "Accent", "Glow" },
		anim = {
			glow = {
				parts = { "Glow" },
			},
		},
		mounts = {},
		pass = "SunsetDecor",
	},
}
