-- Written by assets/blender/make_base_props.py: don't edit by hand, re-run the script.
-- Base props kit (assets/models/BasePropsKit.glb): the claim sign, the compact treadmill and its
-- upgrade board. In the place: templates are ServerStorage.BasePropsKit.<name> (pivot = bottom centre,
-- front = -Z). size = bounding box in studs; face = { center, size } of the sign's text panel (model
-- space, facing -Z); belt = { center, size } of the runtime Belt box. `spot` = where it goes on a
-- base, relative to the centre of the plot's Floor at floor level ({ x, z }, front facing -Z).
return {
	ClaimSign = {
		size = { 8.2, 8.49, 1.43 },
		parts = { "Posts", "Board", "Panel", "Frame", "Rope", "Floats", "Shell", "Rocks" },
		face = { center = { 0.147, 5.1014, -0.5478 }, size = { 6.76, 3.06 } },
		spot = { x = 30, z = -48.2 },
	},
	Treadmill = {
		size = { 4.72, 4.63, 11.12 },
		parts = { "Deck", "Lips", "BeltSkin", "Rollers", "Hood", "HoodTrim", "Uprights", "Grips", "Console", "Screen", "Feet", "Shell" },
		belt = { center = { 0, 0.56, 0.91 }, size = { 3.5, 0.4, 8.6 } },
		spot = { x = 0, z = 9 },
	},
	TreadmillBoard = {
		size = { 5.87, 6.5, 1.41 },
		parts = { "Posts", "Board", "Panel", "Frame", "Rope", "Floats", "Shell", "Rocks" },
		face = { center = { -0.1503, 3.7149, -0.4894 }, size = { 4.72, 2.62 } },
		spot = { x = -6.2, z = 3.6 },
	},
}
