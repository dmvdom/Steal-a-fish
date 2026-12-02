-- Written by assets/blender/make_landmarks.py: don't edit by hand, re-run the script.
-- Sunset Lagoon landmarks kit: semi-realistic Blender landmarks for the home beach (assets/models/LandmarksKit.glb).
-- In the place: templates are ServerStorage.LandmarksKit.<model> (pivot = bottom centre, front = -Z = the sea side).
-- name -> { model, note, size = bounding box in studs, parts, spots = suggested world spots
--   { x, y, z, yaw (degrees, 0 = front faces the sea) }, glow = { parts = Neon parts to light, color, range
--   (PointLight range), main = the part for the big light }, plus extras: sink (studs to sink into the
--   sand), lamp (lighthouse lamp centre, model space), horizon (place far out as a silhouette) }.
return {
	CoralArch = {
		model = "LandmarkCoralArch",
		note = "Big coral-rock archway that stands over the shoreline (walk through it from the beach to the sea, openings face -Z/+Z). About 22 studs clear between the legs and 19+ studs headroom. Sinks 2 studs into the sand.",
		size = { 47.06, 39.3, 13.03 },
		parts = { "Rock", "RockPink", "RockDark", "Coral", "CoralOrange", "CoralCrust", "Kelp", "Glow", "Stems" },
		spots = { {
			x = 100,
			y = 0,
			z = 4,
			yaw = 0,
		}, {
			x = -100,
			y = 0,
			z = 4,
			yaw = 0,
		} },
		glow = {
			parts = { "Glow" },
			color = { 90, 255, 220 },
			range = 14,
		},
		sink = 2,
	},
	Lighthouse = {
		model = "LandmarkLighthouse",
		note = "Lantern lighthouse, about 42 tall: cream stone tower with coral-pink bands on a rock plinth, door and lit windows facing the sea (-Z), a railed gallery and a glass lantern room with a glowing lamp (put the big PointLight / SpotLight in Lamp), teal copper roof with a fish weathervane.",
		size = { 19.6, 43.36, 20.16 },
		parts = { "Stone", "Bands", "Rock", "Door", "Windows", "Iron", "Glass", "Lamp", "Roof", "Gold" },
		spots = { {
			x = 320,
			y = 0,
			z = 60,
			yaw = 0,
		} },
		glow = {
			parts = { "Lamp", "Windows" },
			color = { 255, 200, 120 },
			range = 60,
			main = "Lamp",
		},
		lamp = { 0.08, 34.96, 0.25 },
	},
	LanternString = {
		model = "LandmarkLanternString",
		note = "Glowing paper-lantern string between two driftwood poles 24 studs apart (poles at x +-12, 10 tall). Seven lanterns in orange / pink / cream hang along a sagging rope. Line several up across the beach.",
		size = { 25.8, 10.03, 1.8 },
		parts = { "Poles", "Rope", "Caps", "GlowOrange", "GlowPink", "GlowCream" },
		spots = { {
			x = -75,
			y = 0,
			z = 42,
			yaw = 0,
		}, {
			x = 75,
			y = 0,
			z = 42,
			yaw = 0,
		}, {
			x = -200,
			y = 0,
			z = 42,
			yaw = 0,
		}, {
			x = 200,
			y = 0,
			z = 42,
			yaw = 0,
		}, {
			x = -120,
			y = 0,
			z = 100,
			yaw = 90,
		}, {
			x = 120,
			y = 0,
			z = 100,
			yaw = 90,
		} },
		glow = {
			parts = { "GlowOrange", "GlowPink", "GlowCream" },
			color = { 255, 160, 70 },
			range = 10,
		},
	},
	TidePool = {
		model = "LandmarkTidePool",
		note = "Rocky tide pool about 14 x 10 studs: a ring of sandstone rocks round shallow teal water, with coral, a starfish, shells and glowing anemones. Flat bottom: sit it on the sand.",
		size = { 19.57, 3.51, 14.45 },
		parts = { "Rock", "RockDark", "Floor", "Water", "Coral", "Starfish", "Shells", "Glow", "Stems" },
		spots = { {
			x = 80,
			y = 0,
			z = 18,
			yaw = 0,
		}, {
			x = -215,
			y = 0,
			z = 20,
			yaw = 30,
		}, {
			x = 300,
			y = 0,
			z = 22,
			yaw = -20,
		} },
		glow = {
			parts = { "Glow" },
			color = { 90, 255, 220 },
			range = 8,
		},
	},
	TidePoolSmall = {
		model = "LandmarkTidePoolSmall",
		note = "Rocky tide pool about 8 x 6 studs: a ring of sandstone rocks round shallow teal water, with coral, a starfish, shells and glowing anemones. Flat bottom: sit it on the sand.",
		size = { 10.45, 3.35, 8.91 },
		parts = { "Rock", "RockDark", "Floor", "Water", "Coral", "Starfish", "Shells", "Glow", "Stems" },
		spots = { {
			x = 92,
			y = 0,
			z = 26,
			yaw = 60,
		}, {
			x = -80,
			y = 0,
			z = 20,
			yaw = 0,
		}, {
			x = -300,
			y = 0,
			z = 18,
			yaw = 15,
		} },
		glow = {
			parts = { "Glow" },
			color = { 90, 255, 220 },
			range = 8,
		},
	},
	SeaStackTall = {
		model = "LandmarkSeaStackTall",
		note = "Tall sea stack, about 105 studs high: a weathered purple-grey rock spire with paler strata and grass on top. Stand it far out (a few hundred studs past the shore, beyond the map's sides) so it reads as a dark silhouette against the sunset.",
		size = { 35.3, 107.82, 34.71 },
		parts = { "Rock", "Strata", "Grass", "Rubble" },
		spots = { {
			x = -420,
			y = 0,
			z = -380,
			yaw = 20,
		}, {
			x = 460,
			y = 0,
			z = -620,
			yaw = -35,
		} },
		horizon = true,
	},
	SeaStackTwin = {
		model = "LandmarkSeaStackTwin",
		note = "Pair of sea stacks (88 and 62 studs) on a shared rubble foot, for the horizon. Same look as SeaStackTall.",
		size = { 60.86, 90.67, 34.96 },
		parts = { "Rock", "Strata", "Grass", "Rubble" },
		spots = { {
			x = 380,
			y = 0,
			z = -300,
			yaw = 10,
		}, {
			x = -520,
			y = 0,
			z = -700,
			yaw = -20,
		} },
		horizon = true,
	},
}
