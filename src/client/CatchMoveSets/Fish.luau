-- Which move every Common to Legendary fish has (client/CatchMoves). By its exact name in Config.Fish.
--   style   one of Water, Tricks, You. In one egg (same ocean and rarity) no two fish have the same one
--   icon    the pixel picture that pops off it (Icons)
--   voice   { sound, loudness, pitch } at the peak
--   first   Legendaries: another move before it, `share` = how much of the time it gets
--   bits    colour of the crumbs at the peak (else its own)
-- and the numbers its style knows.
local rgb = Color3.fromRGB

local SNOW, ICE = rgb(240, 246, 252), rgb(168, 214, 238)
local MUD, SAND, SLIME = rgb(136, 98, 66), rgb(222, 196, 142), rgb(136, 206, 84)
local GOLD, RED, PINK, INK = rgb(240, 184, 64), rgb(224, 72, 66), rgb(246, 140, 186), rgb(58, 52, 74)

local Fish = {}

Fish.List = {
	---- 1: Sunny Lagoon and down ----
	["Clownfish"] = { style = "juggle", icon = "star", voice = { "bubble", 0.8, 1.7 }, colors = { rgb(244, 134, 48), rgb(250, 250, 246), INK }, count = 4 },
	["Goldfish"] = { style = "fountain", icon = "coin", voice = { "coin", 0.6, 1.1 } },
	["Sardine"] = { style = "school", icon = "drop", voice = { "bubble", 0.7, 1.4 }, count = 6 },
	["Guppy"] = { style = "corkscrew", icon = "flower", voice = { "chime", 0.6, 1.5 }, turns = 3 },
	["Blue Tang"] = { style = "loop", icon = "what", voice = { "bubble", 0.8, 1.2 } },
	["Neon Tetra"] = { style = "dance", icon = "note", voice = { "chime", 0.7, 1.7 }, colors = { rgb(52, 150, 220), RED, rgb(120, 220, 210) } },
	["Bubble Goby"] = { style = "bubble", icon = "bubble", voice = { "bubble", 1, 1.6 } },
	["Pebble Blenny"] = { style = "peek", icon = "stone", voice = { "thud", 0.5, 1.9 } },
	["Sunny Minnow"] = { style = "skip", icon = "flower", voice = { "chime", 0.6, 1.3 }, hops = 3 },
	["Sand Dollar Fish"] = { style = "coin", icon = "coin", voice = { "coin", 0.7, 0.9 }, turns = 4 },
	["Cherry Barb"] = { style = "bounce", icon = "heart", voice = { "bubble", 0.7, 1.9 }, hops = 3 },
	["Zebra Danio"] = { style = "slide", icon = "bang", voice = { "tick", 0.8, 1.5 }, color = SNOW, color2 = INK, spin = 1 },
	["Mudskipper"] = { style = "shake", icon = "drop", voice = { "bubble", 0.9, 0.7 }, color = MUD, color2 = rgb(104, 74, 52), bits = MUD },
	["Damselfish"] = { style = "leap", icon = "crown", voice = { "chime", 0.6, 1.2 }, flips = 1 },
	["Glass Shrimp Fry"] = { style = "mole", icon = "dots", voice = { "tick", 0.8, 1.9 }, pops = 4 },
	["Silver Smelt"] = { style = "whirl", icon = "gem", voice = { "coin", 0.5, 1.6 }, turns = 2 },
	["Lemon Tetra"] = { style = "hat", icon = "leaf", voice = { "bubble", 0.7, 1.5 }, art = { ".aa.", "aaaa", "baab" }, key = { a = rgb(255, 222, 72), b = rgb(226, 184, 44) }, cell = 0.4 },
	["Kelp Perch"] = { style = "hoop", icon = "kelp", voice = { "whoosh", 0.4, 1.6 }, color = rgb(106, 156, 76) },
	["Bluegill"] = { style = "tug", icon = "anchor", voice = { "bubble", 0.8, 0.9 }, pulls = 1 },
	["Coral Chromis"] = { style = "surf", icon = "flower", voice = { "splash", 0.5, 1.5 }, flips = 1 },

	["Pufferfish"] = { style = "puff", icon = "bang", voice = { "whoosh", 0.8, 1.8 }, big = 1.7 },
	["Seahorse"] = { style = "hoop", icon = "note", voice = { "chime", 0.6, 1.3 }, rings = 2 },
	["Angelfish"] = { style = "fountain", icon = "star", voice = { "chime", 0.7, 1.6 }, turns = 1 },
	["Crab"] = { style = "climb", icon = "bang", voice = { "click", 1, 1.4 }, steps = 5 },
	["Starfish"] = { style = "coin", icon = "star", voice = { "chime", 0.7, 1.2 }, turns = 5 },
	["Hermit Crab"] = { style = "crawl", icon = "dots", voice = { "bubble", 0.9, 1.8 } },
	["Boxfish"] = { style = "crate", icon = "present", voice = { "thud", 0.6, 1.3 }, color = rgb(196, 150, 92), color2 = rgb(226, 190, 134), knocks = 2 },
	["Sea Bunny"] = { style = "bounce", icon = "carrot", voice = { "bubble", 0.8, 1.8 }, hops = 4 },
	["Mandarin Dragonet"] = { style = "dance", icon = "note", voice = { "chime", 0.8, 1.4 }, colors = { rgb(44, 120, 200), rgb(244, 134, 48), rgb(64, 180, 150) } },
	["Candy Shrimp"] = { style = "hat", icon = "candy", voice = { "coin", 0.5, 1.8 }, art = { "b.a.b", "bacab", "b.a.b" }, key = { a = PINK, b = SNOW, c = RED }, cell = 0.36 },
	["Butterflyfish"] = { style = "loop", icon = "flower", voice = { "chime", 0.6, 1.8 }, loops = 2 },
	["Porcupinefish"] = { style = "spring", icon = "bang", voice = { "tick", 0.9, 1.3 }, high = 13 },
	["Banded Sea Snake"] = { style = "coil", icon = "ring", voice = { "whoosh", 0.7, 1.4 }, turns = 2.5 },
	["Moon Jelly"] = { style = "pulse", icon = "moon", voice = { "chime", 0.7, 0.9 }, beats = 3 },
	["Cushion Star"] = { style = "sleep", icon = "zed", voice = { "bubble", 0.7, 1.4 } },
	["Sea Urchin Puff"] = { style = "screw", icon = "stone", voice = { "crack1", 0.6, 1.6 }, turns = 3 },
	["Leafy Seahorse"] = { style = "peek", icon = "leaf", voice = { "bubble", 0.7, 1.2 }, spots = 2 },
	["Flounder"] = { style = "slap", icon = "eye", voice = { "splash", 0.6, 1.3 } },

	["Octopus"] = { style = "arms", icon = "heart", voice = { "bubble", 0.9, 0.8 }, arms = 5 },
	["Lionfish"] = { style = "roar", icon = "crown", voice = { "roar", 0.4, 1.7 }, pitch = 1.4 },
	["Sea Turtle"] = { style = "surf", icon = "flower", voice = { "splash", 0.6, 1.1 } },
	["Jellyfish"] = { style = "pulse", icon = "bolt", voice = { "chime", 0.7, 1.1 }, beats = 4 },
	["Swordfish"] = { style = "slash", icon = "sword", voice = { "whoosh", 0.8, 1.6 }, cuts = 3 },
	["Cuttlefish"] = { style = "ghost", icon = "what", voice = { "open", 0.6, 1.2 }, color = rgb(196, 146, 176) },
	["Mimic Octopus"] = { style = "mole", icon = "what", voice = { "bubble", 0.8, 0.9 }, pops = 5 },
	["Spiny Lobster"] = { style = "climb", icon = "bang", voice = { "click", 1, 1.1 }, steps = 6 },
	["Gumdrop Jelly"] = { style = "bounce", icon = "candy", voice = { "bubble", 1, 0.8 }, hops = 4, bits = PINK },
	["Parrotfish"] = { style = "shake", icon = "flower", voice = { "crack1", 0.6, 1.4 }, color = SAND, color2 = SNOW, bits = SAND },
	["Moray Eel"] = { style = "coil", icon = "bang", voice = { "whoosh", 0.8, 0.9 }, turns = 3 },
	["Stingray"] = { style = "zap", icon = "bolt", voice = { "crack2", 0.7, 1.6 }, zaps = 2 },
	["Triggerfish"] = { style = "punch", icon = "bang", voice = { "crack3", 0.7, 1.5 } },
	["Blue-Ringed Octopus"] = { style = "hoop", icon = "ring", voice = { "chime", 0.7, 1.5 }, rings = 3, color = rgb(62, 124, 220) },
	["Barracuda"] = { style = "fin", icon = "bang", voice = { "whoosh", 0.9, 1.3 }, laps = 1.5, pitch = 1.6 },
	["Spotted Boxfish"] = { style = "crate", icon = "present", voice = { "thud", 0.6, 1.2 }, color = rgb(92, 116, 186), color2 = rgb(240, 214, 110), knocks = 3 },

	["Manta Ray"] = { style = "loop", icon = "star", voice = { "whoosh", 0.8, 0.8 }, loops = 1 },
	["Hammerhead"] = { style = "punch", icon = "bang", voice = { "thud", 1, 0.8 } },
	["Electric Eel"] = { style = "zap", icon = "bolt", voice = { "thunder", 0.5, 1.6 }, zaps = 4 },
	["Narwhal"] = { style = "hoop", icon = "ring", voice = { "chime", 0.8, 1.2 }, rings = 3 },
	["Ocean Sunfish"] = { style = "sleep", icon = "zed", voice = { "bubble", 0.8, 0.8 } },
	["Sawfish"] = { style = "slash", icon = "pop", voice = { "crack2", 0.7, 1.5 }, cuts = 5 },
	["Beluga"] = { style = "juggle", icon = "note", voice = { "chime", 0.8, 1.7 }, colors = { RED, SNOW, rgb(72, 140, 220) }, count = 6 },
	["Crystal Crab"] = { style = "climb", icon = "gem", voice = { "coin", 0.7, 1.7 }, steps = 6 },
	["Frilled Shark"] = { style = "coil", icon = "ring", voice = { "roar", 0.4, 1.3 }, turns = 3 },
	["Tiger Shark"] = { style = "fin", icon = "bang", voice = { "roar", 0.5, 1.1 }, laps = 1.75, pitch = 1.1 },
	["Wolf Eel"] = { style = "roar", icon = "moon", voice = { "roar", 0.4, 1.5 }, pitch = 1.3 },
	["Electric Ray"] = { style = "cloud", icon = "bolt", voice = { "thunder", 0.5, 1.5 }, bolt = rgb(232, 206, 104) },
	["Dumbo Octopus"] = { style = "float", icon = "heart", voice = { "bubble", 0.8, 1.3 }, color = PINK, color2 = rgb(244, 196, 124) },
	["Giant Grouper"] = { style = "lift", icon = "anchor", voice = { "boom", 0.4, 1.2 }, high = 5 },
	["Vampire Squid"] = { style = "ghost", icon = "bang", voice = { "bubble", 1, 1.9 }, color = rgb(150, 60, 84) },

	["Anglerfish"] = { style = "lamp", icon = "bang", voice = { "roar", 0.5, 1.2 }, pitch = 1.1, first = { style = "peek", spots = 2, share = 0.36 } },
	["Giant Squid"] = { style = "arms", icon = "anchor", voice = { "splash", 1, 0.7 }, arms = 5, first = { style = "tug", pulls = 2, share = 0.4 } },
	["Orca"] = { style = "slap", icon = "drop", voice = { "splash", 1, 0.8 }, first = { style = "fin", laps = 1, pitch = 1.2, share = 0.42 } },
	["Axolotl Royale"] = { style = "hat", icon = "crown", voice = { "fanfare", 0.5, 1.2 }, art = { "a.a.a", "aabaa", "aaaaa" }, key = { a = GOLD, b = RED }, cell = 0.42, count = 1, first = { style = "slide", color = PINK, spin = 1, share = 0.4 } },
	["Oarfish"] = { style = "coil", icon = "ring", voice = { "chime", 0.8, 0.8 }, turns = 3, first = { style = "whirl", turns = 2, share = 0.42 } },
	["Coelacanth"] = { style = "freeze", icon = "stone", voice = { "crack3", 0.9, 0.8 }, color = rgb(158, 142, 120), bits = rgb(158, 142, 120), first = { style = "crawl", share = 0.36 } },
	["Whale Shark"] = { style = "lift", icon = "star", voice = { "whoosh", 0.9, 0.6 }, high = 6.5, first = { style = "fountain", share = 0.32 } },
	["Lava Eel"] = { style = "breath", icon = "flame", voice = { "boom", 0.6, 1.1 }, bits = rgb(244, 120, 48), first = { style = "comet", glow = rgb(255, 150, 60), glow2 = RED, share = 0.42 } },
	["Ghost Shark"] = { style = "ghost", icon = "what", voice = { "open", 0.7, 0.5 }, first = { style = "fin", laps = 1, pitch = 1.7, share = 0.42 } },
	["Barreleye"] = { style = "zoom", icon = "eye", voice = { "click", 1, 1.6 }, first = { style = "mole", pops = 4, share = 0.42 } },
	["Spider Crab King"] = { style = "climb", icon = "crown", voice = { "click", 1, 0.8 }, steps = 7, first = { style = "door", color = rgb(178, 86, 62), color2 = rgb(214, 130, 84), knocks = 3, share = 0.45 } },
	["Golden Arowana"] = { style = "corkscrew", icon = "coin", voice = { "jackpot", 0.4, 1.2 }, turns = 4, bits = GOLD, first = { style = "skip", hops = 3, share = 0.4 } },
	["Mermaid Manatee"] = { style = "kiss", icon = "heart", voice = { "bubble", 1, 1.8 }, bits = rgb(120, 186, 84) },

	---- 2: Cosmic Ocean ----
	["Star Guppy"] = { style = "corkscrew", icon = "star", voice = { "chime", 0.6, 1.6 }, turns = 3 },
	["Meteor Minnow"] = { style = "comet", icon = "flame", voice = { "boom", 0.4, 1.7 }, glow = rgb(255, 160, 70), glow2 = RED },
	["Space Krill"] = { style = "school", icon = "dots", voice = { "tick", 0.8, 1.8 }, count = 6 },
	["Orbit Tetra"] = { style = "orbit", icon = "planet", voice = { "chime", 0.6, 1.2 }, laps = 2 },
	["Asteroid Goby"] = { style = "bounce", icon = "stone", voice = { "thud", 0.8, 1.1 }, hops = 3, spin = 1 },
	["Twinkle Fry"] = { style = "pulse", icon = "star", voice = { "chime", 0.7, 1.9 }, beats = 2 },
	["Plasma Smelt"] = { style = "zap", icon = "bolt", voice = { "crack1", 0.7, 1.8 }, color = rgb(214, 120, 226), zaps = 1 },
	["Rocket Sardine"] = { style = "boost", icon = "flame", voice = { "whoosh", 0.8, 1.4 }, coughs = 1 },

	["Comet Minnow"] = { style = "comet", icon = "star", voice = { "chime", 0.7, 1.4 }, glow = rgb(150, 210, 250), glow2 = SNOW, fire = false },
	["Meteor Puffer"] = { style = "puff", icon = "flame", voice = { "whoosh", 0.8, 1.2 }, big = 1.7 },
	["Satellite Crab"] = { style = "orbit", icon = "wifi", voice = { "tick", 0.9, 1.4 }, beep = "tick", laps = 2 },
	["Starlight Seahorse"] = { style = "pulse", icon = "star", voice = { "chime", 0.7, 1.4 }, beats = 3 },
	["Lunar Star"] = { style = "coin", icon = "moon", voice = { "chime", 0.7, 0.9 }, turns = 5 },
	["Quasar Angelfish"] = { style = "whirl", icon = "gem", voice = { "whoosh", 0.6, 1.5 }, turns = 2.5 },
	["Solar Flare Fish"] = { style = "breath", icon = "flame", voice = { "whoosh", 0.8, 0.8 }, cry = "whoosh", bits = rgb(250, 176, 66) },
	["Moo-Moon Cowfish"] = { style = "leap", icon = "bell", voice = { "roar", 0.4, 0.7 }, over = "moon", high = 18 },

	["Nebula Jelly"] = { style = "pulse", icon = "cloud", voice = { "chime", 0.7, 0.8 }, beats = 4, light = rgb(214, 120, 210) },
	["Aurora Seahorse"] = { style = "dance", icon = "rainbow", voice = { "chime", 0.8, 1.5 }, colors = { rgb(70, 200, 140), rgb(84, 150, 220), rgb(190, 104, 214) } },
	["Pulsar Squid"] = { style = "lamp", icon = "pop", voice = { "chime", 0.8, 0.7 }, cry = "reveal", pitch = 1.2 },
	["Comet Ray"] = { style = "comet", icon = "star", voice = { "boom", 0.4, 1.4 }, glow = rgb(140, 200, 250), glow2 = SNOW },
	["Cosmic Lionfish"] = { style = "roar", icon = "planet", voice = { "roar", 0.4, 1.4 }, pitch = 1.2 },
	["Gravity Eel"] = { style = "float", icon = "stone", voice = { "rumble", 0.5, 1.2 }, color = rgb(104, 92, 150), color2 = rgb(74, 66, 112) },
	["Starcrust Turtle"] = { style = "surf", icon = "star", voice = { "chime", 0.7, 1.1 }, color = rgb(74, 70, 150) },
	["Spyglass Squid"] = { style = "zoom", icon = "eye", voice = { "click", 1, 1.4 } },

	["Moon Ray"] = { style = "loop", icon = "moon", voice = { "chime", 0.8, 0.8 }, loops = 1 },
	["Black Hole Eel"] = { style = "whirl", icon = "planet", voice = { "boom", 0.6, 0.7 }, turns = 3.5 },
	["Nova Hammerhead"] = { style = "punch", icon = "pop", voice = { "boom", 0.7, 1 }, color = rgb(250, 176, 66) },
	["Astro Orca"] = { style = "lift", icon = "star", voice = { "starship", 0.5, 1.3 }, high = 6.5 },
	["Supernova Jelly"] = { style = "puff", icon = "pop", voice = { "boom", 0.7, 1.3 }, big = 1.8 },
	["Wormhole Angler"] = { style = "portal", icon = "what", voice = { "whoosh", 0.8, 0.7 }, trips = 3 },
	["Eclipse Penguin"] = { style = "eclipse", icon = "moon", voice = { "reveal", 0.7, 0.9 }, bits = GOLD },

	["Saturn Turtle"] = { style = "juggle", icon = "planet", voice = { "chime", 0.9, 0.8 }, flat = true, count = 7, colors = { GOLD, rgb(214, 150, 96), SNOW }, first = { style = "surf", color = rgb(74, 70, 150), share = 0.42 } },
	["Comet Narwhal"] = { style = "comet", icon = "star", voice = { "boom", 0.6, 1.2 }, glow = rgb(150, 210, 250), glow2 = SNOW, fire = false, first = { style = "hoop", rings = 3, color = rgb(120, 150, 226), share = 0.44 } },
	["Constellation Manta"] = { style = "loop", icon = "star", voice = { "chime", 0.9, 1 }, loops = 1, first = { style = "pulse", beats = 3, share = 0.38 } },
	["Ringed Planet Puffer"] = { style = "puff", icon = "planet", voice = { "boom", 0.5, 1.4 }, big = 1.7, first = { style = "orbit", laps = 2, share = 0.44 } },
	["Starforged Shark"] = { style = "slash", icon = "sword", voice = { "impact", 0.6, 1.3 }, cuts = 4, color = rgb(120, 118, 180), first = { style = "fin", laps = 1, pitch = 1, share = 0.42 } },
	["Nebula Dancer"] = { style = "dance", icon = "flower", voice = { "thud", 1, 1 }, beats = 5, colors = { rgb(214, 90, 150), rgb(140, 84, 206), rgb(240, 146, 100) }, first = { style = "whirl", turns = 2.5, share = 0.4 } },

	---- 3: Dream Ocean ----
	["Glitch Fish"] = { style = "glitch", icon = "pixel", voice = { "tick", 1, 0.6 }, steps = 5 },
	["Pillow Puffer"] = { style = "bounce", icon = "cloud", voice = { "bubble", 0.7, 0.6 }, hops = 3, bits = SNOW },
	["Bubblegum Guppy"] = { style = "bubble", icon = "candy", voice = { "bubble", 1, 1.3 }, color = PINK, bits = PINK },
	["Sock Fish"] = { style = "hat", icon = "what", voice = { "bubble", 0.7, 1.1 }, art = { "aab", "bbb", "aa.", "bb." }, key = { a = RED, b = SNOW }, cell = 0.42 },
	["Doodle Fish"] = { style = "fold", icon = "star", voice = { "click", 0.8, 1.8 } },
	["Static Minnow"] = { style = "zap", icon = "wifi", voice = { "tick", 1, 1.9 }, color = rgb(206, 214, 224), zaps = 2 },
	["Daydream Tang"] = { style = "cloud", icon = "cloud", voice = { "chime", 0.6, 1.1 }, color = SNOW, drops = PINK },
	["Lullaby Fry"] = { style = "sleep", icon = "moon", voice = { "chime", 0.7, 1.3 } },

	["Eyeball Squid"] = { style = "peek", icon = "eye", voice = { "bubble", 0.8, 0.8 }, spots = 3 },
	["Melting Clockfish"] = { style = "crawl", icon = "hourglass", voice = { "tick", 1, 0.6 } },
	["Teacup Crab"] = { style = "whirl", icon = "heart", voice = { "coin", 0.6, 1.4 }, turns = 3 },
	["Rubber Ducky Fish"] = { style = "surf", icon = "bubble", voice = { "bubble", 1, 1.9 }, flips = 1 },
	["Paper Starfish"] = { style = "fold", icon = "paper", voice = { "click", 0.8, 1.5 }, color = rgb(250, 226, 150), color2 = rgb(244, 190, 120) },
	["Balloon Octopus"] = { style = "puff", icon = "pop", voice = { "whoosh", 0.9, 1.9 }, big = 1.7 },
	["Mismatched Seahorse"] = { style = "juggle", icon = "what", voice = { "bubble", 0.8, 1.2 }, colors = { RED, rgb(84, 160, 220), GOLD, SLIME }, count = 5 },
	["Pop-Pop Turtle"] = { style = "mole", icon = "pop", voice = { "bubble", 1, 1.7 }, pops = 5 },

	["Cube Puffer"] = { style = "bounce", icon = "pixel", voice = { "thud", 0.8, 1.3 }, hops = 3, spin = 2 },
	["Paper Crane Ray"] = { style = "fold", icon = "paper", voice = { "whoosh", 0.6, 1.6 } },
	["Upside-Down Shark"] = { style = "roar", icon = "what", voice = { "roar", 0.4, 1.8 }, pitch = 1.5, upside = true },
	["Jelly Lamp"] = { style = "lamp", icon = "flame", voice = { "click", 1, 1 }, cry = "chime", pitch = 1.2 },
	["Pixel Squid"] = { style = "glitch", icon = "pixel", voice = { "levelUp", 0.4, 1.4 }, steps = 6 },
	["Marshmallow Turtle"] = { style = "puff", icon = "flame", voice = { "bubble", 0.8, 0.7 }, big = 1.5, bits = SNOW },
	["Echo Eel"] = { style = "coil", icon = "ring", voice = { "chime", 0.8, 0.7 }, turns = 3 },
	["Umbrella Jelly"] = { style = "cloud", icon = "drop", voice = { "open", 0.8, 1.1 } },

	["Clockwork Carp"] = { style = "screw", icon = "gear", voice = { "click", 1, 1.5 }, turns = 4 },
	["Nightmare Angler"] = { style = "door", icon = "bang", voice = { "roar", 0.5, 1 }, color = rgb(84, 62, 110), color2 = rgb(122, 90, 146), light = rgb(196, 96, 214), knocks = 3 },
	["Kaleidoscope Koi"] = { style = "dance", icon = "rainbow", voice = { "chime", 0.8, 1.6 }, colors = { RED, GOLD, SLIME, rgb(84, 160, 220), rgb(180, 104, 214) } },
	["Snoozing Orca"] = { style = "sleep", icon = "zed", voice = { "splash", 0.7, 1 } },
	["Origami Swordfish"] = { style = "fold", icon = "sword", voice = { "whoosh", 0.8, 1.5 } },
	["Inkblot Octopus"] = { style = "arms", icon = "what", voice = { "bubble", 0.9, 0.6 }, arms = 5, color = INK, bits = INK },
	["Merry-Go-Seahorse"] = { style = "ride", icon = "note", voice = { "chime", 0.8, 1.3 }, laps = 2 },

	["Mirror Manta"] = { style = "portal", icon = "gem", voice = { "reveal", 0.7, 1.1 }, trips = 2, color = rgb(84, 122, 160), color2 = rgb(126, 112, 160), first = { style = "loop", share = 0.42 } },
	["Hourglass Narwhal"] = { style = "freeze", icon = "hourglass", voice = { "crack2", 0.8, 1 }, color = SAND, bits = SAND, first = { style = "crawl", share = 0.4 } },
	["Moonbeam Jelly"] = { style = "beam", icon = "moon", voice = { "chime", 0.9, 0.9 }, color = rgb(230, 226, 180), first = { style = "sleep", share = 0.42 } },
	["Cloud Whale"] = { style = "lift", icon = "cloud", voice = { "whoosh", 0.8, 0.7 }, high = 7, bits = SNOW, first = { style = "cloud", color = SNOW, share = 0.42 } },
	["Prism Puffer"] = { style = "puff", icon = "rainbow", voice = { "chime", 0.9, 1.4 }, big = 1.7, first = { style = "hoop", rings = 3, color = rgb(214, 104, 190), share = 0.42 } },
	["Storybook Ray"] = { style = "fold", icon = "book", voice = { "reveal", 0.7, 1.2 }, color = rgb(255, 243, 214), color2 = rgb(222, 128, 116), first = { style = "door", color = rgb(150, 62, 70), color2 = rgb(255, 243, 214), knocks = 1, share = 0.42 } },

	---- 4: Ancient Ocean ----
	["Amber Minnow"] = { style = "freeze", icon = "drop", voice = { "crack2", 0.7, 1.6 }, color = rgb(236, 158, 54), bits = rgb(236, 158, 54) },
	["Fern Guppy"] = { style = "mole", icon = "leaf", voice = { "bubble", 0.7, 1.3 }, pops = 3 },
	["Snowflake Tetra"] = { style = "corkscrew", icon = "snow", voice = { "chime", 0.7, 1.8 }, turns = 2, bits = SNOW },
	["Mosaic Goby"] = { style = "crate", icon = "gem", voice = { "crack1", 0.8, 1.4 }, color = rgb(196, 106, 72), color2 = rgb(84, 160, 176), knocks = 2 },
	["Wisp Fry"] = { style = "ghost", icon = "flame", voice = { "open", 0.5, 1.6 } },
	["Spark Sardine"] = { style = "zap", icon = "bolt", voice = { "crack1", 0.7, 1.7 }, zaps = 2 },
	["Eggshell Fry"] = { style = "hat", icon = "egg", voice = { "bubble", 0.8, 1.9 }, art = { ".aaa.", "aaaaa", "a.a.a" }, key = { a = rgb(255, 244, 220) }, cell = 0.38, count = 1 },
	["Snowball Blenny"] = { style = "slide", icon = "snow", voice = { "thud", 0.7, 1.3 }, color = SNOW, bits = SNOW, ball = true },

	["Trilobite Pup"] = { style = "puppy", icon = "bone", voice = { "bubble", 0.9, 1.7 } },
	["Penguin Puffer"] = { style = "slide", icon = "snow", voice = { "bubble", 0.9, 1.4 }, color = SNOW, spin = 1 },
	["Vase Hermit"] = { style = "crate", icon = "leaf", voice = { "crack3", 0.7, 1.4 }, color = rgb(196, 106, 72), color2 = rgb(58, 50, 56), knocks = 2 },
	["Lantern Ghostfish"] = { style = "lamp", icon = "flame", voice = { "open", 0.7, 0.7 }, cry = "open", pitch = 0.7 },
	["Battery Blowfish"] = { style = "zap", icon = "bolt", voice = { "levelUp", 0.4, 1.3 }, zaps = 2 },
	["Stego Snapper"] = { style = "roar", icon = "leaf", voice = { "bubble", 1, 2 }, tiny = true },
	["Foghorn Fish"] = { style = "breath", icon = "note", voice = { "starship", 0.7, 0.6 }, cry = "starship", pitch = 0.6, puff = "smoke", color = rgb(226, 232, 238), color2 = rgb(190, 200, 212) },
	["Toga Shrimp"] = { style = "crawl", icon = "paper", voice = { "reward", 0.4, 1.2 } },

	["Baby Ammonite"] = { style = "screw", icon = "ring", voice = { "bubble", 0.9, 1.5 }, turns = 3 },
	["Icicle Seahorse"] = { style = "freeze", icon = "snow", voice = { "crack3", 0.8, 1.5 }, color = ICE, bits = ICE },
	["Centurion Crab"] = { style = "punch", icon = "sword", voice = { "impact", 0.6, 1.4 } },
	["Phantom Betta"] = { style = "ghost", icon = "what", voice = { "open", 0.6, 0.8 } },
	["Thundercloud Jelly"] = { style = "cloud", icon = "bolt", voice = { "thunder", 0.6, 1.2 }, color = rgb(112, 118, 142), rain = false },
	["Igloo Snail"] = { style = "door", icon = "snow", voice = { "chime", 0.7, 1.2 }, knocks = 2 },
	["Champion Discus"] = { style = "disc", icon = "crown", voice = { "whoosh", 0.8, 1.1 }, spins = 2 },
	["Peg-Fin Pirate"] = { style = "crate", icon = "coin", voice = { "jackpot", 0.4, 1.2 }, color = rgb(128, 82, 48), color2 = GOLD, knocks = 3, bits = GOLD },

	["Fossil Coelacanth"] = { style = "freeze", icon = "bone", voice = { "crack3", 0.9, 0.9 }, color = rgb(196, 176, 140), bits = rgb(196, 176, 140) },
	["Glacier Axolotl"] = { style = "shake", icon = "snow", voice = { "crack2", 0.7, 1.5 }, color = SNOW, color2 = ICE, bits = ICE },
	["Treasure Chest Turtle"] = { style = "crate", icon = "coin", voice = { "jackpot", 0.5, 1 }, color = rgb(128, 82, 48), color2 = GOLD, knocks = 4, bits = GOLD },
	["Stormwing Ray"] = { style = "zap", icon = "bolt", voice = { "thunder", 0.6, 1.3 }, zaps = 4 },
	["T-Rex Trout"] = { style = "roar", icon = "bone", voice = { "roar", 0.6, 0.8 }, pitch = 0.8 },
	["Storm Drummer"] = { style = "cloud", icon = "drum", voice = { "boom", 0.8, 1.1 }, color = rgb(112, 118, 142), rain = false },

	["Frost Dragonet"] = { style = "breath", icon = "snow", voice = { "crack2", 0.8, 1.2 }, color = SNOW, color2 = ICE, bits = ICE, pitch = 1.3, first = { style = "hoop", rings = 2, color = ICE, share = 0.42 } },
	["Poseidon's Koi"] = { style = "fountain", icon = "trident", voice = { "fanfare", 0.5, 1 }, turns = 2, bits = GOLD, first = { style = "tug", pulls = 2, share = 0.42 } },
	["Ghost Galleon Whale"] = { style = "ghost", icon = "anchor", voice = { "starship", 0.5, 0.6 }, first = { style = "surf", color = rgb(84, 116, 140), share = 0.44 } },
	["Woolly Mammoth Whale"] = { style = "shake", icon = "snow", voice = { "roar", 0.5, 0.8 }, color = SNOW, color2 = ICE, bits = SNOW, first = { style = "freeze", color = ICE, share = 0.48 } },
	["Trojan Seahorse"] = { style = "crate", icon = "present", voice = { "open", 0.8, 0.7 }, color = RED, color2 = GOLD, knocks = 4, first = { style = "crawl", share = 0.38 } },

	---- 5: Alien Ocean ----
	["Gloop Fry"] = { style = "bounce", icon = "drop", voice = { "bubble", 1, 0.6 }, hops = 3, bits = SLIME },
	["Jetpack Guppy"] = { style = "boost", icon = "flame", voice = { "whoosh", 0.8, 1.2 }, coughs = 2 },
	["Tri-Eye Tetra"] = { style = "peek", icon = "eye", voice = { "bubble", 0.8, 1.5 }, spots = 3 },
	["Mooncheese Minnow"] = { style = "fountain", icon = "note", voice = { "bubble", 1, 0.7 }, turns = 1, bits = rgb(255, 210, 74) },
	["Spudnik"] = { style = "orbit", icon = "dots", voice = { "bubble", 0.8, 0.9 }, beep = "tick", laps = 2.5 },
	["Wi-Fish"] = { style = "pulse", icon = "wifi", voice = { "levelUp", 0.4, 1.5 }, beats = 3 },
	["Toaster Tetra"] = { style = "hat", icon = "flame", voice = { "chime", 0.9, 1.9 }, art = { "aaaa", "abba", "abba", "aaaa" }, key = { a = rgb(176, 112, 56), b = rgb(236, 192, 124) }, cell = 0.4 },

	["Helmet Goldfish"] = { style = "bubble", icon = "bubble", voice = { "bubble", 0.9, 1.2 } },
	["Martian Crab"] = { style = "climb", icon = "planet", voice = { "click", 1, 1.6 }, steps = 5 },
	["Pickle Jar Alien"] = { style = "crate", icon = "what", voice = { "bubble", 1, 1.6 }, color = rgb(222, 178, 72), color2 = rgb(150, 206, 150), knocks = 3 },
	["Wingnut Snail"] = { style = "screw", icon = "gear", voice = { "tick", 0.9, 1.7 }, turns = 4 },
	["Vacuum Catfish"] = { style = "puff", icon = "bang", voice = { "whoosh", 1, 0.8 }, big = 1.6 },
	["Boing Eel"] = { style = "spring", icon = "bang", voice = { "bubble", 1, 0.9 }, high = 16, flips = 1 },

	["UFO Flounder"] = { style = "beam", icon = "planet", voice = { "starship", 0.4, 1.6 }, color = rgb(150, 220, 120) },
	["Laser Swordfish"] = { style = "slash", icon = "bolt", voice = { "crack1", 0.8, 1.9 }, cuts = 4, color = rgb(226, 90, 110) },
	["Blorp"] = { style = "shake", icon = "drop", voice = { "bubble", 1, 0.5 }, color = SLIME, color2 = rgb(96, 164, 62), bits = SLIME },
	["Two-Way Tuna"] = { style = "zoom", icon = "what", voice = { "thud", 0.9, 1.5 } },
	["Big-Brain Blobfish"] = { style = "float", icon = "dots", voice = { "chime", 0.7, 0.6 } },
	["Rover Lobster"] = { style = "slide", icon = "flag", voice = { "tick", 1, 1.3 }, color = rgb(196, 120, 84), color2 = rgb(158, 92, 66), spin = -1 },
	["Disco Jelly"] = { style = "dance", icon = "note", voice = { "chime", 0.9, 1.5 }, colors = { rgb(226, 84, 170), rgb(84, 160, 220), GOLD, SLIME } },

	["Tiny Planet Puffer"] = { style = "orbit", icon = "planet", voice = { "chime", 0.8, 0.9 }, laps = 3 },
	["Robo Shark"] = { style = "boost", icon = "gear", voice = { "starship", 0.6, 1.1 }, coughs = 3 },
	["Star-Cracker Otter"] = { style = "crate", icon = "star", voice = { "crack3", 0.9, 1.2 }, color = rgb(236, 176, 60), color2 = rgb(255, 222, 120), knocks = 3, bits = GOLD },
	["Arcade Hermit"] = { style = "glitch", icon = "coin", voice = { "levelUp", 0.6, 1.2 }, steps = 7 },
	["Solar Sailfish"] = { style = "comet", icon = "star", voice = { "reveal", 0.7, 1.3 }, glow = GOLD, glow2 = rgb(255, 236, 170), fire = false },

	["Alien Queen Jelly"] = { style = "beam", icon = "crown", voice = { "reveal", 0.8, 0.8 }, color = rgb(170, 220, 120), first = { style = "pulse", beats = 3, share = 0.4 } },
	["Starship Whale"] = { style = "boost", icon = "planet", voice = { "starship", 0.8, 1 }, coughs = 2, first = { style = "lift", high = 5, share = 0.48 } },
	["Knockout Shrimp"] = { style = "punch", icon = "glove", voice = { "impact", 0.8, 1 }, first = { style = "bounce", hops = 4, share = 0.4 } },
	["Fake-Out Shark"] = { style = "glitch", icon = "what", voice = { "click", 1, 0.7 }, steps = 6, first = { style = "roar", pitch = 0.8, share = 0.5 } },
} :: { [string]: any }

---------------------------------------------------------------------------
-- A fish that is not in the list
---------------------------------------------------------------------------
-- words in its name, the first one that fits
local WORDS = {
	{ "puff", "puff" }, { "blow", "puff" }, { "balloon", "puff" }, { "crab", "climb" }, { "lobster", "climb" }, { "hermit", "crate" },
	{ "electric", "zap" }, { "storm", "zap" }, { "spark", "zap" }, { "volt", "zap" }, { "eel", "coil" }, { "snake", "coil" }, { "serpent", "coil" },
	{ "ghost", "ghost" }, { "phantom", "ghost" }, { "spirit", "ghost" }, { "robo", "boost" }, { "rocket", "boost" }, { "mech", "boost" },
	{ "paper", "fold" }, { "origami", "fold" }, { "glitch", "glitch" }, { "pixel", "glitch" }, { "snail", "crawl" }, { "slug", "crawl" },
	{ "angler", "lamp" }, { "lantern", "lamp" }, { "sword", "slash" }, { "saw", "slash" }, { "narwhal", "hoop" }, { "turtle", "surf" },
	{ "octopus", "arms" }, { "squid", "arms" }, { "kraken", "arms" }, { "whale", "lift" }, { "orca", "slap" }, { "shark", "fin" },
	{ "jelly", "pulse" }, { "star", "coin" }, { "ray", "loop" }, { "manta", "loop" }, { "seahorse", "bounce" }, { "comet", "comet" },
	{ "meteor", "comet" }, { "ice", "freeze" }, { "frost", "freeze" }, { "dragon", "breath" }, { "lava", "breath" }, { "fire", "breath" },
}
local PERK = { speed = { "skip", "drop" }, cash = { "leap", "coin" }, hatch = { "crate", "egg" }, claw = { "climb", "bang" }, stealth = { "ghost", "what" }, shells = { "whirl", "coin" }, shield = { "screw", "stone" } }
local ANY = {
	side = { "leap", "corkscrew", "skip", "fountain", "whirl", "hoop", "loop", "bubble", "spring" },
	top = { "loop", "coin", "surf", "whirl", "slap" },
	front = { "pulse", "bounce", "peek", "bubble", "mole" },
}

-- spec = its entry in Config (or just { name = }), perk = its name in FishPerks
function Fish.guess(spec: any, kind: string, perk: string?): any
	local name = string.lower(spec.name or "")
	for _, pair in WORDS do
		if string.find(name, pair[1], 1, true) then
			return { style = pair[2], icon = "star", voice = { "chime", 0.7, 1.3 } }
		end
	end
	local known = PERK[perk or ""]
	if known then
		return { style = known[1], icon = known[2], voice = { "chime", 0.7, 1.3 } }
	end
	local list = ANY[kind] or ANY.side
	local h = 0
	for i = 1, #name do
		h = (h * 31 + string.byte(name, i)) % 9973
	end
	return { style = list[h % #list + 1], icon = "star", voice = { "bubble", 0.8, 1 + h % 7 / 10 } }
end

return Fish
