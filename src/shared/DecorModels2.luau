-- Decor Kit 2 (assets/blender/make_decor2.py, assets/models/DecorKit2.glb): 16 voxel items in
-- 4 zone sets. Same fields as DecorModels.luau, plus `set` (Shoreline / Reef / Shipwreck / Abyss).
-- Templates go in ReplicatedStorage.DecorTemplates like kit 1 (upload pending).
return {
	SandcastleKeep = { model = "DecorSandcastleKeep", display = "Sandcastle Keep", zone = "deck", footprint = { 4, 4 }, size = { 3.3, 4.8, 3.5 }, parts = { "Sand", "SandDark", "Accent" }, anim = {}, mounts = {}, set = "Shoreline" },
	TideLantern = { model = "DecorTideLantern", display = "Tide Lantern", zone = "deck", footprint = { 2, 2 }, size = { 1.0, 5.25, 1.0 }, parts = { "Wood", "Accent", "Glow" }, anim = { glow = { parts = { "Glow" } } }, mounts = {}, set = "Shoreline" },
	GoldHeap = { model = "DecorGoldHeap", display = "Gold Heap", zone = "deck", footprint = { 3, 3 }, size = { 2.45, 2.2, 2.87 }, parts = { "Gold", "Gems", "Ruby" }, anim = {}, mounts = {}, set = "Shoreline" },
	RescuePost = { model = "DecorRescuePost", display = "Rescue Ring Post", zone = "deck", footprint = { 2, 2 }, size = { 2.25, 3.4, 0.75 }, parts = { "Wood", "Ring", "White" }, anim = {}, mounts = {}, set = "Shoreline" },
	BrainCoral = { model = "DecorBrainCoral", display = "Brain Coral", zone = "tank", footprint = { 3, 3 }, size = { 2.4, 1.45, 2.4 }, parts = { "Coral", "Ridges" }, anim = {}, mounts = {}, set = "Reef" },
	StaghornCoral = { model = "DecorStaghornCoral", display = "Staghorn Coral", zone = "tank", footprint = { 3, 3 }, size = { 3.01, 3.0, 2.89 }, parts = { "Coral", "Tips" }, anim = {}, mounts = {}, set = "Reef" },
	SeaFanTrio = { model = "DecorSeaFanTrio", display = "Sea Fan Trio", zone = "tank", footprint = { 3, 2 }, size = { 2.6, 2.55, 2.6 }, parts = { "Rock", "Fan0", "Fan1", "Fan2" }, anim = {}, mounts = {}, set = "Reef" },
	GlowJellies = { model = "DecorGlowJellies", display = "Glow Jelly Cluster", zone = "tank", footprint = { 3, 3 }, size = { 2.1, 4.89, 1.6 }, parts = { "Rock", "Glow", "Glow2", "Tentacles" }, anim = { glow = { parts = { "Glow", "Glow2" } } }, mounts = {}, set = "Reef" },
	SunkenCannon = { model = "DecorSunkenCannon", display = "Sunken Cannon", zone = "tank", footprint = { 4, 2 }, size = { 3.84, 1.57, 1.5 }, parts = { "Wood", "Iron", "Moss" }, anim = {}, mounts = {}, set = "Shipwreck" },
	AnchorStatue = { model = "DecorAnchorStatue", display = "Old Anchor", zone = "tank", footprint = { 3, 2 }, size = { 2.5, 4.33, 0.4 }, parts = { "Iron", "Rust" }, anim = {}, mounts = {}, set = "Shipwreck" },
	BarrelStack = { model = "DecorBarrelStack", display = "Barnacle Barrels", zone = "tank", footprint = { 3, 3 }, size = { 2.56, 2.95, 1.26 }, parts = { "Wood", "Bands", "Barnacles" }, anim = {}, mounts = {}, set = "Shipwreck" },
	WreckLantern = { model = "DecorWreckLantern", display = "Drowned Ship Lantern", zone = "tank", footprint = { 2, 2 }, size = { 1.2, 2.15, 1.2 }, parts = { "Iron", "Glow", "Wood" }, anim = { glow = { parts = { "Glow" } } }, mounts = {}, set = "Shipwreck" },
	TurtleIdol = { model = "DecorTurtleIdol", display = "Ancient Turtle Idol", zone = "tank", footprint = { 3, 3 }, size = { 2.4, 2.0, 2.68 }, parts = { "Stone", "StoneDark", "Glow" }, anim = { glow = { parts = { "Glow" } } }, mounts = {}, set = "Abyss" },
	AnglerLamp = { model = "DecorAnglerLamp", display = "Angler Lamp Post", zone = "tank", footprint = { 2, 2 }, size = { 2.23, 3.87, 1.3 }, parts = { "Rock", "Stalk", "Glow" }, anim = { glow = { parts = { "Glow" } } }, mounts = {}, set = "Abyss" },
	CrystalSpire = { model = "DecorCrystalSpire", display = "Abyss Crystal Spire", zone = "tank", footprint = { 3, 3 }, size = { 2.2, 4.82, 2.2 }, parts = { "Rock", "Glow", "Crystal" }, anim = { glow = { parts = { "Glow" } } }, mounts = {}, set = "Abyss" },
	SunkenHoard = { model = "DecorSunkenHoard", display = "Sunken King's Hoard", zone = "tank", footprint = { 4, 3 }, size = { 3.1, 1.9, 2.5 }, parts = { "Gold", "Chest", "Glow", "Accent" }, anim = { glow = { parts = { "Glow" } } }, mounts = {}, set = "Abyss" },
}
