-- Guardian mobs: every egg nest has one sleeping next to it. When you steal from the nest it wakes
-- up and chases you. Each area has its own pool of species; nests re-roll from it on egg resets.
local rgb = Color3.fromRGB

local Mobs = {}

-- sprite = which pixel sprite to use (defaults to the name). scale = size multiplier.
Mobs.Specs = {
	-- Sharks
	["Great White Shark"] = { c1 = rgb(120, 130, 145), c2 = rgb(240, 240, 240), c3 = rgb(40, 40, 45), scale = 1.15 },
	["Bull Shark"] = { c1 = rgb(130, 125, 115), c2 = rgb(225, 220, 210), c3 = rgb(40, 40, 40), scale = 1.25 },
	["Tiger Shark"] = { c1 = rgb(125, 135, 110), c2 = rgb(230, 230, 215), c3 = rgb(60, 60, 50), scale = 1.15 },
	["Hammerhead Shark"] = { c1 = rgb(115, 125, 140), c2 = rgb(235, 235, 240), c3 = rgb(30, 30, 30), scale = 1.1 },
	["Basking Shark"] = { c1 = rgb(95, 95, 105), c2 = rgb(180, 175, 170), c3 = rgb(40, 40, 40), scale = 1.35, pal = { R = rgb(220, 120, 130) } },
	["Goblin Shark"] = { c1 = rgb(225, 145, 155), c2 = rgb(245, 205, 210), c3 = rgb(40, 30, 30), scale = 1.2 },
	["Megamouth Shark"] = { c1 = rgb(70, 60, 65), c2 = rgb(150, 140, 140), c3 = rgb(30, 25, 25), scale = 1.45 },
	-- the Shark Chase thumbnail's Megalodon (3D box-mob, see client/BoxMob; the sprite is only a fallback)
	["Megalodon"] = { sprite = "Great White Shark", c1 = rgb(50, 55, 68), c2 = rgb(205, 205, 215), c3 = rgb(255, 30, 30), scale = 1.8 },
	-- Giant ocean animals
	["Giant Sea Turtle"] = { sprite = "Sea Turtle", c1 = rgb(70, 120, 60), c2 = rgb(160, 180, 110), c3 = rgb(90, 70, 40), scale = 2.2 },
	["Coconut Crab"] = { c1 = rgb(120, 75, 165), c2 = rgb(200, 160, 230), c3 = rgb(30, 20, 40), scale = 2 },
	["Japanese Spider Crab"] = { c1 = rgb(230, 110, 50), c2 = rgb(255, 200, 150), c3 = rgb(60, 30, 20), scale = 2.2 },
	["Giant Lobster"] = { c1 = rgb(200, 45, 35), c2 = rgb(255, 150, 120), c3 = rgb(90, 20, 15), scale = 2 },
	["Giant Catfish"] = { c1 = rgb(110, 100, 80), c2 = rgb(200, 190, 160), c3 = rgb(60, 50, 40), scale = 2 },
	["Giant Grouper"] = { c1 = rgb(145, 115, 75), c2 = rgb(220, 200, 160), c3 = rgb(90, 70, 45), scale = 2 },
	["Giant Cuttlefish"] = { c1 = rgb(170, 120, 150), c2 = rgb(230, 200, 220), c3 = rgb(110, 70, 100), scale = 2 },
	["Giant Stingray"] = { c1 = rgb(120, 95, 70), c2 = rgb(230, 220, 200), c3 = rgb(80, 60, 45), scale = 2.2 },
	["Electric Ray"] = { c1 = rgb(150, 120, 90), c2 = rgb(255, 240, 60), c3 = rgb(90, 70, 50), scale = 2 },
	["Manta Ray"] = { c1 = rgb(35, 40, 80), c2 = rgb(240, 240, 245), c3 = rgb(70, 80, 130), scale = 2.6 },
	["Giant Pacific Octopus"] = { sprite = "Octopus", c1 = rgb(200, 70, 50), c2 = rgb(240, 150, 120), c3 = rgb(255, 255, 255), scale = 2 },
	["Giant Squid"] = { c1 = rgb(210, 60, 60), c2 = rgb(255, 150, 130), c3 = rgb(255, 255, 255), scale = 2 },
	["Humboldt Squid"] = { sprite = "Giant Squid", c1 = rgb(170, 40, 75), c2 = rgb(240, 120, 150), c3 = rgb(255, 255, 255), scale = 1.7 },
	["Colossal Squid"] = { sprite = "Giant Squid", c1 = rgb(130, 20, 30), c2 = rgb(220, 80, 90), c3 = rgb(255, 255, 255), scale = 2.6 },
	["Wolf Eel"] = { c1 = rgb(120, 125, 130), c2 = rgb(200, 200, 205), c3 = rgb(70, 75, 80), scale = 1.6 },
	-- Deep sea creatures
	["Anglerfish"] = { c1 = rgb(45, 32, 65), c2 = rgb(0, 255, 200), c3 = rgb(240, 240, 240), scale = 2 },
	["Viperfish"] = { c1 = rgb(40, 45, 60), c2 = rgb(0, 200, 255), c3 = rgb(20, 20, 30), scale = 1.8 },
	["Sloane's Viperfish"] = { sprite = "Viperfish", c1 = rgb(60, 70, 110), c2 = rgb(120, 255, 255), c3 = rgb(20, 20, 30), scale = 1.8 },
	["Fangtooth Fish"] = { c1 = rgb(50, 35, 40), c2 = rgb(120, 90, 90), c3 = rgb(20, 15, 15), scale = 2 },
	["Dragonfish"] = { c1 = rgb(25, 25, 30), c2 = rgb(255, 60, 120), c3 = rgb(10, 10, 10), scale = 1.7 },
	["Gulper Eel"] = { c1 = rgb(30, 30, 40), c2 = rgb(255, 80, 80), c3 = rgb(10, 10, 15), scale = 1.8 },
	["Pelican Eel"] = { sprite = "Gulper Eel", c1 = rgb(20, 20, 25), c2 = rgb(255, 150, 60), c3 = rgb(10, 10, 15), scale = 1.8 },
	["Moray Eel"] = { c1 = rgb(90, 140, 60), c2 = rgb(200, 220, 120), c3 = rgb(60, 90, 40), scale = 1.6 },
	["Electric Eel"] = { c1 = rgb(40, 40, 45), c2 = rgb(255, 240, 0), c3 = rgb(130, 255, 255), scale = 1.8 },
	["Giant Isopod"] = { c1 = rgb(190, 180, 200), c2 = rgb(230, 225, 240), c3 = rgb(140, 130, 155), scale = 2 },
	["Barreleye Fish"] = { c1 = rgb(40, 40, 50), c2 = rgb(80, 255, 120), c3 = rgb(20, 20, 25), scale = 2, pal = { L = rgb(220, 240, 255) } },
	["Oarfish"] = { c1 = rgb(200, 210, 225), c2 = rgb(240, 245, 255), c3 = rgb(150, 160, 175), scale = 1.6, pal = { R = rgb(230, 40, 50) } },
	["Blobfish"] = { c1 = rgb(240, 170, 180), c2 = rgb(255, 210, 215), c3 = rgb(120, 70, 80), scale = 2 },
	["Black Swallower"] = { c1 = rgb(25, 25, 30), c2 = rgb(255, 150, 60), c3 = rgb(10, 10, 10), scale = 1.8, pal = { L = rgb(200, 220, 230) } },
	["Stargazer Fish"] = { c1 = rgb(140, 120, 90), c2 = rgb(220, 200, 170), c3 = rgb(80, 65, 50), scale = 2 },
	["Giant Grenadier"] = { c1 = rgb(130, 130, 140), c2 = rgb(200, 200, 210), c3 = rgb(80, 80, 90), scale = 1.8 },
	-- Cosmic Depths and Dream Rift guardians (existing shapes, new colours)
	["Star Shark"] = { sprite = "Great White Shark", c1 = rgb(60, 30, 120), c2 = rgb(255, 190, 255), c3 = rgb(255, 240, 120), scale = 1.15 },
	["Comet Eel"] = { sprite = "Moray Eel", c1 = rgb(120, 200, 255), c2 = rgb(255, 255, 255), c3 = rgb(60, 120, 255), scale = 1.6 },
	["Nebula Crab"] = { sprite = "Coconut Crab", c1 = rgb(200, 90, 255), c2 = rgb(255, 170, 240), c3 = rgb(40, 20, 60), scale = 2 },
	["Astro Turtle"] = { sprite = "Sea Turtle", c1 = rgb(90, 60, 160), c2 = rgb(200, 180, 255), c3 = rgb(255, 220, 120), scale = 2.2 },
	["Meteor Shark"] = { sprite = "Tiger Shark", c1 = rgb(110, 90, 80), c2 = rgb(220, 200, 180), c3 = rgb(255, 120, 40), scale = 1.15 },
	["Rock Lobster"] = { sprite = "Giant Lobster", c1 = rgb(130, 120, 130), c2 = rgb(210, 200, 210), c3 = rgb(80, 70, 80), scale = 2 },
	["Moon Grouper"] = { sprite = "Giant Grouper", c1 = rgb(190, 195, 210), c2 = rgb(240, 240, 250), c3 = rgb(120, 125, 140), scale = 2 },
	["Orbit Ray"] = { sprite = "Giant Stingray", c1 = rgb(80, 70, 140), c2 = rgb(220, 210, 255), c3 = rgb(255, 200, 90), scale = 2.2 },
	["Void Megamouth"] = { sprite = "Megamouth Shark", c1 = rgb(25, 10, 45), c2 = rgb(120, 60, 180), c3 = rgb(10, 5, 20), scale = 1.45 },
	["Singularity Squid"] = { sprite = "Giant Squid", c1 = rgb(60, 0, 100), c2 = rgb(200, 80, 255), c3 = rgb(255, 255, 255), scale = 2.4 },
	["Event Horizon Angler"] = { sprite = "Anglerfish", c1 = rgb(15, 5, 30), c2 = rgb(255, 120, 40), c3 = rgb(255, 255, 255), scale = 2.2 },
	["Dark Matter Eel"] = { sprite = "Gulper Eel", c1 = rgb(20, 10, 35), c2 = rgb(170, 90, 255), c3 = rgb(5, 5, 10), scale = 2 },
	["Gummy Shark"] = { sprite = "Bull Shark", c1 = rgb(255, 120, 170), c2 = rgb(255, 220, 235), c3 = rgb(200, 60, 120), scale = 1.25 },
	["Lollipop Puffer"] = { sprite = "Pufferfish", c1 = rgb(255, 90, 160), c2 = rgb(255, 240, 250), c3 = rgb(120, 255, 230), scale = 2 },
	["Taffy Eel"] = { sprite = "Wolf Eel", c1 = rgb(255, 180, 90), c2 = rgb(255, 240, 200), c3 = rgb(255, 100, 160), scale = 1.6 },
	["Sprinkle Crab"] = { sprite = "Japanese Spider Crab", c1 = rgb(255, 160, 220), c2 = rgb(255, 255, 255), c3 = rgb(120, 255, 230), scale = 2.2 },
	["Glitch Shark"] = { sprite = "Hammerhead Shark", c1 = rgb(40, 255, 120), c2 = rgb(255, 40, 200), c3 = rgb(20, 20, 20), scale = 1.1 },
	["Error Isopod"] = { sprite = "Giant Isopod", c1 = rgb(255, 40, 200), c2 = rgb(40, 255, 120), c3 = rgb(30, 30, 30), scale = 2 },
	["Pixel Ray"] = { sprite = "Electric Ray", c1 = rgb(40, 200, 255), c2 = rgb(255, 255, 40), c3 = rgb(255, 40, 200), scale = 2 },
	["404 Squid"] = { sprite = "Giant Squid", c1 = rgb(40, 255, 120), c2 = rgb(255, 255, 255), c3 = rgb(255, 40, 200), scale = 1.8 },
	["Nothing Shark"] = { sprite = "Goblin Shark", c1 = rgb(245, 245, 250), c2 = rgb(255, 255, 255), c3 = rgb(10, 10, 10), scale = 1.2 },
	["Hollow Whale"] = { sprite = "Orca", c1 = rgb(245, 245, 250), c2 = rgb(15, 15, 20), c3 = rgb(15, 15, 20), scale = 2.2 },
	["Static Oarfish"] = { sprite = "Oarfish", c1 = rgb(230, 230, 235), c2 = rgb(255, 255, 255), c3 = rgb(120, 120, 130), scale = 1.6 },
	["The Watcher"] = { sprite = "Kraken", c1 = rgb(250, 250, 255), c2 = rgb(20, 20, 25), c3 = rgb(200, 200, 210), scale = 1.6 },
	-- The Lost Dimension guardians (3D box-mobs; the sprites are only a fallback)
	["Saucer Squid"] = { sprite = "Giant Squid", c1 = rgb(170, 180, 200), c2 = rgb(150, 255, 70), c3 = rgb(110, 60, 180), scale = 1.9 },
	["Gloop Lurker"] = { sprite = "Octopus", c1 = rgb(120, 230, 40), c2 = rgb(220, 255, 130), c3 = rgb(40, 100, 30), scale = 2 },
	["Cosmonaut Crab"] = { sprite = "Coconut Crab", c1 = rgb(236, 240, 246), c2 = rgb(255, 196, 60), c3 = rgb(230, 80, 60), scale = 2 },
	["Laser Barracuda"] = { sprite = "Fangtooth Fish", c1 = rgb(176, 186, 204), c2 = rgb(255, 50, 60), c3 = rgb(50, 54, 72), scale = 2.1 },
	["Astro Axolotl"] = { sprite = "Giant Catfish", c1 = rgb(255, 140, 190), c2 = rgb(240, 244, 250), c3 = rgb(80, 230, 255), scale = 2 },
	["Planet Whale"] = { sprite = "Orca", c1 = rgb(50, 60, 130), c2 = rgb(90, 200, 110), c3 = rgb(255, 210, 120), scale = 2.2 },
	["Comet Marlin"] = { sprite = "Oarfish", c1 = rgb(150, 220, 255), c2 = rgb(245, 252, 255), c3 = rgb(255, 130, 60), scale = 1.8 },
	["Constellation Shark"] = { sprite = "Great White Shark", c1 = rgb(16, 14, 44), c2 = rgb(40, 40, 96), c3 = rgb(150, 220, 255), scale = 1.2 },
	["Galaxy Jellyfish"] = { sprite = "Octopus", c1 = rgb(90, 60, 190), c2 = rgb(255, 110, 220), c3 = rgb(110, 230, 255), scale = 2 },
	["Cosmic Mantis"] = { sprite = "Giant Lobster", c1 = rgb(60, 200, 210), c2 = rgb(255, 90, 200), c3 = rgb(255, 210, 70), scale = 2.1 },
	["Star Eater"] = { sprite = "Loch Ness Monster", c1 = rgb(20, 12, 46), c2 = rgb(255, 90, 220), c3 = rgb(80, 230, 255), scale = 3 },
	["Helicoprion"] = { sprite = "Great White Shark", c1 = rgb(120, 104, 84), c2 = rgb(222, 204, 168), c3 = rgb(60, 46, 36), scale = 1.2 },
	["Dunkleosteus"] = { sprite = "Giant Grouper", c1 = rgb(116, 92, 70), c2 = rgb(206, 178, 132), c3 = rgb(64, 48, 38), scale = 2.1 },
	["Giant Ammonite"] = { sprite = "Octopus", c1 = rgb(206, 142, 84), c2 = rgb(248, 214, 160), c3 = rgb(130, 64, 54), scale = 2 },
	["Trilobite King"] = { sprite = "Giant Isopod", c1 = rgb(120, 92, 60), c2 = rgb(206, 170, 110), c3 = rgb(60, 44, 30), scale = 2 },
	["Plesiosaur"] = { sprite = "Loch Ness Monster", c1 = rgb(64, 128, 118), c2 = rgb(190, 214, 170), c3 = rgb(30, 66, 66), scale = 1.8 },
	["Walrus Warlord"] = { sprite = "Giant Grouper", c1 = rgb(132, 96, 84), c2 = rgb(214, 180, 160), c3 = rgb(250, 246, 232), scale = 2.1 },
	["Frost Orca"] = { sprite = "Orca", c1 = rgb(36, 56, 92), c2 = rgb(240, 250, 255), c3 = rgb(120, 215, 255), scale = 2 },
	["Leopard Seal"] = { sprite = "Giant Catfish", c1 = rgb(120, 134, 152), c2 = rgb(226, 234, 242), c3 = rgb(50, 58, 74), scale = 2 },
	["Yeti Crab"] = { sprite = "Coconut Crab", c1 = rgb(236, 244, 250), c2 = rgb(150, 205, 240), c3 = rgb(60, 110, 180), scale = 2 },
	["Ice Narwhal"] = { sprite = "Orca", c1 = rgb(130, 180, 215), c2 = rgb(240, 250, 255), c3 = rgb(80, 205, 255), scale = 2 },
	["Bronze Talos Crab"] = { sprite = "Coconut Crab", c1 = rgb(184, 120, 60), c2 = rgb(240, 190, 100), c3 = rgb(70, 190, 170), scale = 2.1 },
	["Marble Turtle"] = { sprite = "Sea Turtle", c1 = rgb(232, 226, 212), c2 = rgb(255, 206, 90), c3 = rgb(150, 146, 140), scale = 2.3 },
	["Gladiator Lobster"] = { sprite = "Giant Lobster", c1 = rgb(176, 44, 40), c2 = rgb(236, 190, 86), c3 = rgb(80, 20, 24), scale = 2.1 },
	["Trident Marlin"] = { sprite = "Oarfish", c1 = rgb(36, 110, 160), c2 = rgb(240, 244, 240), c3 = rgb(255, 204, 80), scale = 1.8 },
	["Medusa Jelly"] = { sprite = "Octopus", c1 = rgb(150, 156, 146), c2 = rgb(96, 190, 110), c3 = rgb(70, 80, 70), scale = 2 },
	["Phantom Shark"] = { sprite = "Great White Shark", c1 = rgb(74, 98, 96), c2 = rgb(150, 190, 180), c3 = rgb(110, 255, 170), scale = 1.2 },
	["Bonefish King"] = { sprite = "Fangtooth Fish", c1 = rgb(232, 224, 200), c2 = rgb(110, 255, 170), c3 = rgb(90, 84, 72), scale = 2.1 },
	["Ghost Ray"] = { sprite = "Giant Stingray", c1 = rgb(54, 74, 74), c2 = rgb(140, 200, 180), c3 = rgb(110, 255, 170), scale = 2.2 },
	["Anchor Crab"] = { sprite = "Coconut Crab", c1 = rgb(120, 80, 60), c2 = rgb(170, 130, 90), c3 = rgb(60, 60, 64), scale = 2.1 },
	["Captain Octopus"] = { sprite = "Octopus", c1 = rgb(60, 120, 110), c2 = rgb(150, 210, 190), c3 = rgb(30, 30, 40), scale = 2.1 },
	["Thunder Shark"] = { sprite = "Great White Shark", c1 = rgb(34, 42, 88), c2 = rgb(200, 214, 240), c3 = rgb(255, 226, 50), scale = 1.2 },
	["Storm Eel"] = { sprite = "Electric Eel", c1 = rgb(40, 48, 96), c2 = rgb(255, 226, 50), c3 = rgb(200, 130, 60), scale = 1.9 },
	["Tempest Ray"] = { sprite = "Electric Ray", c1 = rgb(70, 80, 120), c2 = rgb(210, 218, 236), c3 = rgb(255, 226, 50), scale = 2.1 },
	["Volt Jelly"] = { sprite = "Octopus", c1 = rgb(90, 60, 170), c2 = rgb(130, 200, 255), c3 = rgb(255, 226, 60), scale = 2 },
	["Cyclone Seahorse"] = { sprite = "Electric Eel", c1 = rgb(60, 130, 160), c2 = rgb(210, 236, 244), c3 = rgb(40, 60, 110), scale = 1.8 },
	["Drake Eel"] = { sprite = "Moray Eel", c1 = rgb(110, 30, 34), c2 = rgb(255, 150, 60), c3 = rgb(40, 24, 30), scale = 1.9 },
	["Magma Turtle"] = { sprite = "Sea Turtle", c1 = rgb(58, 46, 50), c2 = rgb(255, 110, 30), c3 = rgb(30, 24, 28), scale = 2.3 },
	["Dragon Crab"] = { sprite = "Coconut Crab", c1 = rgb(150, 36, 34), c2 = rgb(230, 216, 186), c3 = rgb(50, 24, 28), scale = 2.1 },
	["Treasure Mimic"] = { sprite = "Coconut Crab", c1 = rgb(130, 80, 44), c2 = rgb(255, 204, 70), c3 = rgb(180, 40, 70), scale = 2 },
	["Sea Drake"] = { sprite = "Loch Ness Monster", c1 = rgb(150, 44, 38), c2 = rgb(250, 190, 100), c3 = rgb(50, 24, 30), scale = 1.8 },
	["Elder Sea Dragon"] = { sprite = "Loch Ness Monster", c1 = rgb(46, 130, 100), c2 = rgb(255, 196, 70), c3 = rgb(30, 28, 38), scale = 2.8 },
	["Deep-Sea Hatchetfish"] = { c1 = rgb(190, 200, 215), c2 = rgb(90, 200, 255), c3 = rgb(120, 130, 145), scale = 2.2 },
	-- Bosses (see Mobs.Bosses)
	["Loch Ness Monster"] = { c1 = rgb(60, 125, 105), c2 = rgb(150, 195, 145), c3 = rgb(25, 60, 50), scale = 2.4 },
}

-- Boss lairs: the last area of a world can have a boss guarding a big nest at its deep end.
-- species = the guardian (always the same, never re-rolled), eggs = egg spots in the lair,
-- clams = egg rarity weights for the lair (better than the area's), glow = lair light colour.
Mobs.Bosses = {
	-- speedMult: chase speed vs the area's guardSpeed; reach: catch distance (its big body would give 14)
	[7] = { species = "Loch Ness Monster", eggs = 3, clams = { Mythic = 55, Secret = 45 }, glow = rgb(90, 255, 190), speedMult = 0.97, reach = 9 },
	[20] = { species = "Elder Sea Dragon", eggs = 3, clams = { Mythic = 60, Secret = 40 }, glow = rgb(255, 140, 40), speedMult = 0.97, reach = 10 },
	[21] = { species = "Star Eater", eggs = 3, clams = { Mythic = 45, Secret = 55 }, glow = rgb(200, 90, 255), speedMult = 0.97, reach = 11 },
}

-- Which guardians protect each area (index matches Config.Biomes).
Mobs.ByArea = {
	{ "Basking Shark", "Giant Sea Turtle", "Coconut Crab", "Giant Grouper" },
	{ "Bull Shark", "Wolf Eel", "Giant Lobster", "Giant Catfish", "Moray Eel" },
	{ "Tiger Shark", "Giant Cuttlefish", "Manta Ray", "Giant Stingray", "Electric Ray" },
	{ "Hammerhead Shark", "Giant Pacific Octopus", "Japanese Spider Crab", "Humboldt Squid", "Electric Eel" },
	{ "Great White Shark", "Giant Isopod", "Fangtooth Fish", "Stargazer Fish", "Giant Squid" },
	{ "Goblin Shark", "Blobfish", "Barreleye Fish", "Deep-Sea Hatchetfish", "Giant Grenadier", "Oarfish" },
	{ "Megamouth Shark", "Anglerfish", "Viperfish", "Sloane's Viperfish", "Dragonfish", "Gulper Eel", "Pelican Eel", "Black Swallower", "Colossal Squid", "Megalodon" },
	{ "Star Shark", "Comet Eel", "Nebula Crab", "Astro Turtle" },
	{ "Meteor Shark", "Rock Lobster", "Moon Grouper", "Orbit Ray" },
	{ "Void Megamouth", "Singularity Squid", "Event Horizon Angler", "Dark Matter Eel" },
	{ "Gummy Shark", "Lollipop Puffer", "Taffy Eel", "Sprinkle Crab" },
	{ "Glitch Shark", "Error Isopod", "Pixel Ray", "404 Squid" },
	{ "Nothing Shark", "Hollow Whale", "Static Oarfish", "The Watcher" },
	{ "Saucer Squid", "Gloop Lurker", "Cosmonaut Crab", "Laser Barracuda", "Astro Axolotl" },
	{ "Helicoprion", "Dunkleosteus", "Giant Ammonite", "Trilobite King", "Plesiosaur" },
	{ "Walrus Warlord", "Frost Orca", "Leopard Seal", "Yeti Crab", "Ice Narwhal" },
	{ "Bronze Talos Crab", "Marble Turtle", "Gladiator Lobster", "Trident Marlin", "Medusa Jelly" },
	{ "Phantom Shark", "Bonefish King", "Ghost Ray", "Anchor Crab", "Captain Octopus" },
	{ "Thunder Shark", "Storm Eel", "Tempest Ray", "Volt Jelly", "Cyclone Seahorse" },
	{ "Drake Eel", "Magma Turtle", "Dragon Crab", "Treasure Mimic", "Sea Drake" },
	{ "Planet Whale", "Comet Marlin", "Constellation Shark", "Galaxy Jellyfish", "Cosmic Mantis" },
}

-- Full spec table for FishBuilder.buildSpec.
function Mobs.spec(name: string)
	local s = Mobs.Specs[name] or Mobs.Specs["Bull Shark"]
	return {
		name = name,
		sprite = s.sprite or name,
		rarity = "Common",
		c1 = s.c1,
		c2 = s.c2,
		c3 = s.c3,
		scale = s.scale,
		pal = s.pal,
	}
end

return Mobs
