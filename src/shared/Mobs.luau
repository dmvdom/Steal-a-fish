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
	["Deep-Sea Hatchetfish"] = { c1 = rgb(190, 200, 215), c2 = rgb(90, 200, 255), c3 = rgb(120, 130, 145), scale = 2.2 },
	-- Bosses (see Mobs.Bosses)
	["Loch Ness Monster"] = { c1 = rgb(60, 125, 105), c2 = rgb(150, 195, 145), c3 = rgb(25, 60, 50), scale = 2.4 },
}

-- Boss lairs: the last area of a world can have a boss guarding a big nest at its deep end.
-- species = the guardian (always the same, never re-rolled), eggs = egg spots in the lair,
-- clams = egg rarity weights for the lair (better than the area's), glow = lair light colour.
Mobs.Bosses = {
	-- speedMult: chase speed vs the area's guardSpeed; reach: catch distance (its big body would give 14)
	[7] = { species = "Loch Ness Monster", eggs = 3, clams = { Mythic = 55, Secret = 45 }, glow = rgb(90, 255, 190), speedMult = 0.92, reach = 9 },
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
