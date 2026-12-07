-- Written by assets/blender/make_boats.py: don't edit by hand, re-run the script.
-- Boat kit (assets/models/BoatKit.glb). Templates are ServerStorage.BoatKit.<name> (pivot = bottom
-- centre, bow / front = -Z). size = bounding box in studs; spots are model-space points measured
-- from that pivot: seat (where the driver sits), crane (deck spot for the ClawCrane), cargo (where
-- a stolen egg rides), tip (crane: where the claw rope hangs from), hook (claw: rope attach point),
-- wheel (workshop: paddle wheel axle centre), cradle (workshop: where the boat's bottom rests).
-- waterline = height above the bottom that sits at the water surface. Skins recolour Hull/Trim/Accent.
return {
	Raft = {
		size = { 5.229, 5.084, 8.022 },
		parts = { "Hull", "Trim", "Deck", "Accent", "Mast", "EyeWhite", "Pupil" },
		spots = { seat = { 0, 1.734, 1.473 }, crane = { 1.9, 1.084, 2.973 }, cargo = { -1.3, 1.084, 1.873 } },
		waterline = 0.6344,
	},
	Dinghy = {
		size = { 5.02, 3.25, 8.679 },
		parts = { "Hull", "Trim", "Deck", "Accent", "Metal", "EyeWhite", "Pupil", "Motor", "MotorMetal" },
		spots = { seat = { 0, 1.74, 1.06 }, crane = { 1.4, 1.5, 2.561 }, cargo = { 0, 1.74, -1.339 } },
		waterline = 0.7,
	},
	Skiff = {
		size = { 4.514, 3.712, 10.8 },
		parts = { "Hull", "Trim", "Deck", "Accent", "Glass", "Metal", "Dark", "EyeWhite", "Pupil", "MotorMetal" },
		spots = { seat = { 0, 2.15, 0.8 }, crane = { 1.6, 1.7, 3 }, cargo = { 0, 1.7, -2.8 } },
		waterline = 0.65,
	},
	Speedboat = {
		size = { 5.167, 3.1, 12.35 },
		parts = { "Hull", "Trim", "Deck", "Accent", "Glass", "Metal", "Dark", "EyeWhite", "Pupil" },
		spots = { seat = { -0.85, 2.2, 1.325 }, crane = { 1.9, 1.75, 3.125 }, cargo = { 0.85, 2.2, 1.325 } },
		waterline = 0.75,
	},
	Hydrofoil = {
		size = { 5.76, 4.093, 12.35 },
		parts = { "Hull", "Trim", "Accent", "Glass", "Metal", "Dark", "EyeWhite", "Pupil" },
		spots = { seat = { 0, 3.193, 2.225 }, crane = { 1.9, 2.84, 4.025 }, cargo = { 0, 2.84, -2.775 } },
		waterline = 0.14,
	},
	JetBoat = {
		size = { 5.415, 3.4, 13.6 },
		parts = { "Hull", "Trim", "Accent", "Glass", "Metal", "Dark", "EyeWhite", "Pupil" },
		spots = { seat = { 0, 2.25, 1.7 }, crane = { 2.1, 1.8, 3.4 }, cargo = { 0, 2.15, -3.3 } },
		waterline = 0.8,
	},
	StormCruiser = {
		size = { 6.046, 5.8, 15.922 },
		parts = { "Hull", "Trim", "Accent", "Deck", "Cabin", "Glass", "Metal", "Dark", "EyeWhite", "Pupil", "MotorMetal" },
		spots = { seat = { 0, 2.65, 1.739 }, crane = { 2.4, 2.1, 4.539 }, cargo = { 0, 2.1, 4.139 } },
		waterline = 0.85,
	},
	ClawCrane = {
		size = { 2.39, 3.378, 1.1 },
		parts = { "Metal", "Arm", "Dark", "Rope" },
		spots = { tip = { 0.955, 2.9, 0 } },
	},
	ClawHead = {
		size = { 1.697, 2.228, 1.672 },
		parts = { "Metal", "Fingers", "Tips", "Glow" },
		spots = { hook = { -0.09, 2.228, 0.122 } },
	},
	Workshop = {
		size = { 12.1, 7.822, 16.925 },
		parts = { "Floor", "Posts", "Slats", "Lips", "BeltSkin", "Metal", "Pads", "Panel", "Frame", "Rope", "Glow", "Crates" },
		spots = { wheel = { -5.6, 2.45, -0.998 }, cradle = { 2.65, 1.55, -0.698 } },
		face = { center = { 2.65, 5.7, 6.763 }, size = { 4.9, 1.5 } },
		belt = { center = { -3.25, 0.75, -0.998 }, size = { 3.5, 0.4, 9 } },
	},
	PaddleWheel = {
		size = { 1.2, 4.4, 4.4 },
		parts = { "Rim", "Paddles", "Hub" },
	},
}
