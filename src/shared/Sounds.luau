--!strict
-- Every song and sound effect in the game: asset ids, where to cut them and how loud they are.
-- client/Music plays Sounds.Music, client/Sfx plays Sounds.Effects.
--
-- Licensing: songs are by APMOfficial and effects by ProSoundEffects (both come with Roblox and are
-- free to use in any game), plus a few "rbxasset://" files that ship with Roblox itself. Please keep
-- it that way: no random uploads, no other music labels.
-- Every id was loaded in Studio on 2026-12-23. `length`, `from` / `to` and the volumes come from the
-- measured waveform, so songs are about equally loud and effects start on their first sound.
local Sounds = {}

---------------------------------------------------------------------------
-- Music: two songs for each mood, played in turn
---------------------------------------------------------------------------
-- title  = shown in the "now playing" note
-- from   = where the song starts the first time (skips silence and very quiet intros)
-- to     = where it is over (before the fade-out tail): the other song fades in from here
-- gain   = evens out the loudness (0.2 / the song's measured average level)
export type Track = { id: number, title: string, length: number, from: number, to: number, gain: number }

Sounds.Music = {
	-- the home beach by day: sunny and catchy, the tune people remember the game by
	beach = {
		-- bright steel-drum style house that builds slowly: happy without getting tiring
		{ id = 1836105254, title = "Cheerful Tropical House", length = 161.1, from = 0, to = 157, gain = 0.72 },
		-- "steel drum intro into a fun island groove with marimba": island party
		{ id = 1837779005, title = "Beach Party", length = 160.7, from = 0, to = 156.5, gain = 0.76 },
	},
	-- the beach after dark: soft lo-fi, crickets and lanterns
	beachNight = {
		-- lo-fi beat with a slow wave feel
		{ id = 9046863960, title = "Beachwave", length = 173.8, from = 4.5, to = 166, gain = 0.97 },
		-- lazy evening by the pool, same family so the two blend
		{ id = 9046863253, title = "Poolside", length = 165.3, from = 0, to = 160.5, gain = 0.93 },
	},
	-- the first three areas: bright, bouncy, always moving forward
	shallow = {
		-- full energy from the first second: good for diving in
		{ id = 1836105200, title = "Exotic Tropical House", length = 158.9, from = 0, to = 149.5, gain = 0.59 },
		-- floaty chords over the same kind of beat: "hovering" fits swimming
		{ id = 1836105541, title = "Hovering Tropical House", length = 142.7, from = 0, to = 132.5, gain = 0.63 },
	},
	-- shipwreck, volcano and abyss: dark, slow, mysterious
	deep = {
		-- "majestic & deep synth", written for submarine landscapes
		{ id = 1837453591, title = "Deeper in the Ocean", length = 111.1, from = 0.4, to = 104, gain = 1.09 },
		-- "hypnotic & floating electronica", also written for submarine landscapes
		{ id = 1837401057, title = "Dream Stealer", length = 187.5, from = 5, to = 179, gain = 1.09 },
	},
	-- the crystal cave: sparkle and echo
	cave = {
		-- glassy intro, then a slow beat (the first quiet seconds are skipped)
		{ id = 1847608911, title = "Crystal Cave", length = 136.7, from = 10, to = 126.5, gain = 0.82 },
		-- calmer and more even: the second lap through the cave
		{ id = 1836593379, title = "Crystal Caverns", length = 142.6, from = 0.6, to = 133, gain = 1.4 },
	},
	-- Cosmic Depths: space synths
	world2 = {
		-- "evolving lush synth pads with a hint of cosmic energy"
		{ id = 9042861090, title = "Cosmic Swirl", length = 143.5, from = 0.8, to = 138, gain = 1.04 },
		-- "ambient & luminous synth"
		{ id = 1837392508, title = "Space Synth", length = 100.4, from = 4.5, to = 94, gain = 1.11 },
	},
	-- Dream Rift: cute but a bit off
	world3 = {
		-- "featherlight mallets and organic electronics glow and crackle"
		{ id = 9043433567, title = "Cute Be Bubbles", length = 188, from = 0.5, to = 185, gain = 1.26 },
		-- glitchy and gliding: the rift is a broken dream
		{ id = 1844085832, title = "Glitch and Glide", length = 184.3, from = 0, to = 179, gain = 1.04 },
	},
	-- The Lost Dimension, from Dragonbone Beach to the Sunken City: setting out for an old, unknown coast
	world4 = {
		-- "Nordic atmosphere with drum beat and nyckelharpa melody. Set your sails!"
		{ id = 9038839160, title = "Sail With Odin", length = 167.4, from = 1.5, to = 160, gain = 0.92 },
		{ id = 1846523349, title = "Mystery of Atlantis", length = 164.3, from = 0, to = 158, gain = 0.92 },
	},
	-- the far half: Ghost Harbor, Thunder Reef, Dragon's Deep
	world4Deep = {
		-- "mysterious sounds, slightly eerie and unreal": an underwater dreamworld full of beauty and danger
		{ id = 1847183157, title = "Atlantis Mystery", length = 202.4, from = 0, to = 196, gain = 1.6 },
		-- "rousing, mysterious, determined": dark synth pulses and low strings
		{ id = 9044551612, title = "Endless Ravine", length = 135.3, from = 0, to = 128, gain = 0.79 },
	},
	-- a guardian is after you: fast from the first beat (chases last 10 to 40 seconds)
	chase = {
		-- steady, driving, no slow intro
		{ id = 1842597087, title = "Overcharged", length = 160.5, from = 1.8, to = 155.5, gain = 0.8 },
		-- "drum and bass, urgent": starts at the drop, stops before the quiet middle part
		{ id = 9044545250, title = "Time Elapsed", length = 186, from = 21.6, to = 89, gain = 0.63 },
	},
	-- Boss Lagoon
	boss = {
		-- "intense & heroic, perfect for video games"
		{ id = 9038253780, title = "Chasing the Digi-Pirates", length = 165.6, from = 0.8, to = 158, gain = 0.74 },
		-- "epic, video games & action" metal
		{ id = 9038253327, title = "Hyperspeed Metal", length = 116.7, from = 0.8, to = 109, gain = 0.69 },
	},
	-- sky island mini-games
	minigame = {
		-- busy arcade tune with a strong beat
		{ id = 1843599021, title = "Fun Arcade", length = 169, from = 0, to = 164, gain = 0.71 },
		-- "cute, happy, funny 1980s arcade"
		{ id = 9039445224, title = "8 Bitty Kitty", length = 119.1, from = 0, to = 118, gain = 1.04 },
	},
	-- the title screen
	title = {
		-- opens gently and grows: made for a slow camera flight over the lagoon
		{ id = 1837879082, title = "Paradise Falls", length = 162, from = 0, to = 150.5, gain = 0.71 },
		-- soft and dreamy from the first second
		{ id = 1836105188, title = "Dreamy Tropical House", length = 155.3, from = 0, to = 147.5, gain = 0.67 },
	},
} :: { [string]: { Track } }

---------------------------------------------------------------------------
-- Effects
---------------------------------------------------------------------------
-- An effect is one or more layers that play together. In a layer:
--   ids    = asset number, "rbxasset://" path, or a list (one is picked at random each time)
--   from / to = the piece of the file to play, in seconds
--   volume = 1 = as recorded; quiet recordings need more
--   pitch  = 1 = as recorded (also changes the length)
--   delay  = seconds after the start
-- An effect also has:
--   vary = random pitch, 0.05 = up to 5% up or down
--   cap  = how many can sound at once (the oldest stops first)
--   gap  = shortest time between two of them: faster repeats are dropped
--   cuts = names it silences when it starts
export type Layer = { ids: any, from: number, to: number, volume: number, pitch: number?, delay: number? }
export type Effect = { layers: { Layer }, vary: number?, cap: number?, gap: number?, cuts: { string }? }

local PING = "rbxasset://sounds/electronicpingshort.wav" -- a clean 915 Hz bleep: good for little tunes
local CHIME = 9114302628 -- elevator bell synth chime
local SPARKLE = 9126072453 -- high glassy sparkle
local WHOOSH = 9126229255 -- fast airy whip
local POP = 9117848644 -- mouth pop: round and bubbly, like the whole UI
local THUMP = 9119882039 -- very low soft whomp
local BEEFY = 9117969687 -- hard punch

Sounds.Effects = {
	-- Menus --------------------------------------------------------------
	hover = {
		layers = { { ids = 9119717529, from = 0, to = 0.08, volume = 0.13, pitch = 1.7 } },
		vary = 0.05,
		cap = 2,
		gap = 0.045,
	},
	click = {
		layers = { { ids = POP, from = 0.142, to = 0.32, volume = 0.5, pitch = 1.3 } },
		vary = 0.05,
		cap = 3,
		gap = 0.07,
	},
	open = {
		layers = {
			{ ids = WHOOSH, from = 0.06, to = 0.45, volume = 0.24, pitch = 1.25 },
			{ ids = POP, from = 0.142, to = 0.34, volume = 0.42, pitch = 1.05, delay = 0.09 },
		},
		vary = 0.03,
		cap = 1,
		gap = 0.1,
	},
	close = {
		layers = {
			{ ids = 9120972321, from = 0.065, to = 0.3, volume = 0.4, pitch = 0.85 },
			{ ids = POP, from = 0.142, to = 0.34, volume = 0.3, pitch = 0.8, delay = 0.03 },
		},
		vary = 0.03,
		cap = 1,
		gap = 0.1,
	},
	error = {
		-- two short buzzes: "nope"
		layers = {
			{ ids = 9113085764, from = 0, to = 0.1, volume = 0.9 },
			{ ids = 9113085764, from = 0, to = 0.17, volume = 0.9, pitch = 0.89, delay = 0.13 },
		},
		cap = 1,
		gap = 0.25,
	},

	-- Money and prizes -----------------------------------------------------
	coin = {
		layers = {
			{ ids = PING, from = 0.105, to = 0.3, volume = 0.65, pitch = 1.35 },
			{ ids = PING, from = 0.105, to = 0.6, volume = 0.75, pitch = 1.8, delay = 0.07 },
			{ ids = 9113849651, from = 0, to = 0.5, volume = 0.2, pitch = 1.1 }, -- real quarters under it
		},
		vary = 0.02,
		cap = 3,
		gap = 0.07,
	},
	reward = {
		layers = {
			{ ids = CHIME, from = 0.15, to = 0.7, volume = 0.65, pitch = 1 },
			{ ids = CHIME, from = 0.15, to = 0.7, volume = 0.65, pitch = 1.26, delay = 0.09 },
			{ ids = CHIME, from = 0.15, to = 1.5, volume = 0.75, pitch = 1.5, delay = 0.18 },
			{ ids = SPARKLE, from = 0.275, to = 0.8, volume = 0.5, delay = 0.24 },
		},
		cap = 2,
		gap = 0.15,
	},
	bigReward = {
		layers = {
			{ ids = CHIME, from = 0.15, to = 0.7, volume = 0.75, pitch = 0.84 },
			{ ids = CHIME, from = 0.15, to = 0.7, volume = 0.75, pitch = 1.06, delay = 0.08 },
			{ ids = CHIME, from = 0.15, to = 0.7, volume = 0.75, pitch = 1.26, delay = 0.16 },
			{ ids = CHIME, from = 0.15, to = 2, volume = 0.95, pitch = 1.68, delay = 0.24 },
			{ ids = 9114369623, from = 0.05, to = 3.2, volume = 1.2, delay = 0.25 }, -- fairy dust tail
			{ ids = 9116329927, from = 0.08, to = 1.1, volume = 0.4, delay = 0.22 }, -- low push under it
		},
		cap = 1,
		gap = 0.4,
	},
	jackpot = {
		layers = {
			{ ids = BEEFY, from = 0.02, to = 0.35, volume = 0.45 },
			{ ids = 1836286528, from = 0.29, to = 5, volume = 0.95 }, -- "Prize Winner": a little big-band win
			{ ids = 9119220836, from = 0.28, to = 1.8, volume = 1.3, delay = 0.15 }, -- slot machine bells
			{ ids = 9113849651, from = 0, to = 1.1, volume = 0.45, delay = 0.45 },
			{ ids = 9113849651, from = 0, to = 1.1, volume = 0.4, pitch = 1.15, delay = 1 },
		},
		cap = 1,
		gap = 1,
	},
	levelUp = {
		layers = {
			{ ids = 9119816710, from = 0.33, to = 1.65, volume = 0.9, pitch = 1.15 },
			{ ids = CHIME, from = 0.15, to = 1.5, volume = 0.7, pitch = 1.5, delay = 0.62 },
			{ ids = SPARKLE, from = 0.275, to = 0.8, volume = 0.6, delay = 0.66 },
		},
		cap = 1,
		gap = 0.3,
	},
	chime = {
		layers = {
			{ ids = CHIME, from = 0.15, to = 1.3, volume = 0.7, pitch = 1.19 },
			{ ids = SPARKLE, from = 0.275, to = 0.7, volume = 0.35, delay = 0.03 },
		},
		vary = 0.02,
		cap = 2,
		gap = 0.08,
	},
	fanfare = {
		layers = {
			{ ids = 1836425482, from = 0.36, to = 6.8, volume = 0.95 }, -- "Award Fanfare"
			{ ids = 9116329927, from = 0.08, to = 1.1, volume = 0.45 },
		},
		cap = 1,
		gap = 1,
	},

	-- The daily wheel and the reel -------------------------------------------
	tick = {
		layers = { { ids = 9119717523, from = 0, to = 0.12, volume = 0.36, pitch = 1.15 } },
		vary = 0.02,
		cap = 4,
		gap = 0.028,
	},
	spinStart = {
		layers = {
			{ ids = 9118046160, from = 0.155, to = 0.9, volume = 0.45, pitch = 1.1 }, -- ratchet winding up
			{ ids = WHOOSH, from = 0.055, to = 0.5, volume = 0.55, pitch = 0.8, delay = 0.12 },
		},
		cap = 1,
		gap = 0.3,
	},
	whoosh = {
		layers = { { ids = { WHOOSH, 9120972321 }, from = 0.055, to = 0.5, volume = 0.85 } },
		vary = 0.07,
		cap = 3,
		gap = 0.05,
	},

	-- Egg opening --------------------------------------------------------------
	thud = {
		layers = {
			{ ids = { 9120885468, 9126267420 }, from = 0, to = 0.35, volume = 0.7 }, -- heavy wood, dull
			{ ids = THUMP, from = 0.04, to = 0.5, volume = 0.9 },
		},
		vary = 0.05,
		cap = 3,
		gap = 0.05,
	},
	crack1 = {
		layers = {
			{ ids = 9113959737, from = 0.172, to = 0.52, volume = 1.5, pitch = 1.1 },
			{ ids = 9125869504, from = 0, to = 0.25, volume = 1.6, pitch = 1.2 },
		},
		vary = 0.04,
		cap = 2,
		gap = 0.05,
	},
	crack2 = {
		layers = {
			{ ids = 9113959332, from = 0.155, to = 0.55, volume = 1.15 },
			{ ids = 9125869138, from = 0, to = 0.4, volume = 1.8 },
			{ ids = THUMP, from = 0.04, to = 0.5, volume = 0.9, pitch = 1.1 },
		},
		vary = 0.04,
		cap = 2,
		gap = 0.05,
	},
	crack3 = {
		layers = {
			{ ids = 9113959343, from = 0.178, to = 0.7, volume = 1.2, pitch = 0.9 },
			{ ids = 9113660664, from = 0.034, to = 0.5, volume = 0.45, pitch = 0.8 }, -- big dry crunch
			{ ids = 9113225734, from = 0.045, to = 0.4, volume = 0.45, pitch = 0.9 },
		},
		vary = 0.03,
		cap = 2,
		gap = 0.05,
	},
	heartbeat = {
		-- lub-dub; the short knock on top is what phone speakers can play
		layers = {
			{ ids = THUMP, from = 0.04, to = 0.45, volume = 2, pitch = 0.95 },
			{ ids = 9120885468, from = 0, to = 0.12, volume = 0.22, pitch = 0.6 },
			{ ids = THUMP, from = 0.04, to = 0.45, volume = 1.5, pitch = 0.85, delay = 0.2 },
			{ ids = 9120885468, from = 0, to = 0.12, volume = 0.15, pitch = 0.52, delay = 0.2 },
		},
		cap = 1,
		gap = 0.3,
	},
	riser = {
		-- synth and reversed cymbal sucking in; "impact" cuts it off, so it can start any time before
		layers = { { ids = 9125626856, from = 1.7, to = 3.08, volume = 0.75 } },
		cap = 1,
		gap = 0.3,
	},
	impact = {
		layers = {
			{ ids = BEEFY, from = 0.018, to = 0.6, volume = 0.6, pitch = 0.9 },
			{ ids = 9113225986, from = 0.02, to = 0.8, volume = 0.6, pitch = 0.85 }, -- giant axe thud
			{ ids = 9116329927, from = 0.08, to = 1.3, volume = 0.6 },
		},
		vary = 0.02,
		cap = 2,
		gap = 0.05,
		cuts = { "riser" },
	},
	-- far-off thunder in Thunder Reef
	thunder = {
		layers = { { ids = 9120016037, from = 0.3, to = 5.6, volume = 1.1, pitch = 0.92 } },
		vary = 0.06,
		cap = 1,
		gap = 2,
	},
	-- The Lost Dimension's opening show (client/Dimension)
	rumble = { -- stone grinding awake; swells for four seconds, then holds
		layers = { { ids = 9118576994, from = 1.0, to = 9.6, volume = 1.7, pitch = 0.9 } },
		cap = 1,
		gap = 1,
	},
	starship = {
		layers = { { ids = 9119418472, from = 1.7, to = 4.2, volume = 1.3 } },
		vary = 0.08,
		cap = 2,
		gap = 0.2,
	},
	roar = {
		layers = {
			{ ids = 9125471073, from = 0, to = 2, volume = 3, pitch = 0.62 },
			{ ids = 9114628620, from = 0, to = 2.3, volume = 1.6, pitch = 0.7 },
			{ ids = 9118576994, from = 4.4, to = 6.4, volume = 0.9, pitch = 0.8 },
		},
		cap = 1,
		gap = 1,
	},
	boom = {
		layers = {
			{ ids = 9126102254, from = 0, to = 3.4, volume = 0.55 },
			{ ids = 9125484367, from = 0, to = 2, volume = 0.5 },
		},
		vary = 0.04,
		cap = 2,
		gap = 0.1,
	},
	reveal = {
		layers = {
			{ ids = 9125635426, from = 0.25, to = 2.8, volume = 1 }, -- sparkling burst
			{ ids = CHIME, from = 0.15, to = 2, volume = 0.7, pitch = 1.26, delay = 0.12 },
			{ ids = CHIME, from = 0.15, to = 2, volume = 0.6, pitch = 1.89, delay = 0.2 },
		},
		cap = 1,
		gap = 0.2,
	},

	-- The sea ----------------------------------------------------------------
	splash = {
		layers = { { ids = 9120585252, from = 0.1, to = 2, volume = 1.2, pitch = 1.1 } },
		vary = 0.08,
		cap = 3,
		gap = 0.15,
	},
	bubble = {
		layers = { { ids = { 9120310416, 9120310477 }, from = 0.045, to = 0.5, volume = 0.9, pitch = 1.1 } },
		vary = 0.12,
		cap = 4,
		gap = 0.05,
	},

	-- Chases -------------------------------------------------------------------
	alarm = {
		layers = {
			{ ids = 9118781307, from = 0.09, to = 1.25, volume = 0.45, pitch = 1.1 },
			{ ids = BEEFY, from = 0.018, to = 0.45, volume = 0.35, pitch = 0.75 },
		},
		cap = 1,
		gap = 1,
	},
	caught = {
		layers = {
			{ ids = 9126198627, from = 0.09, to = 0.8, volume = 1.4 }, -- punched underwater
			{ ids = "rbxasset://sounds/bass.wav", from = 0.115, to = 0.9, volume = 0.35, pitch = 0.75 },
			{ ids = "rbxasset://sounds/bass.wav", from = 0.115, to = 0.95, volume = 0.35, pitch = 0.56, delay = 0.24 },
		},
		cap = 1,
		gap = 1,
	},
	-- what the guardians do to you (client/MobAttack); each plays together with "caught"
	chomp = {
		layers = {
			{ ids = 9113660664, from = 0.034, to = 0.4, volume = 0.5, pitch = 0.95 }, -- big dry crunch
			{ ids = BEEFY, from = 0.018, to = 0.4, volume = 0.45, pitch = 0.95 },
		},
		vary = 0.04,
		cap = 1,
		gap = 0.1,
	},
	gulp = {
		layers = {
			{ ids = POP, from = 0.142, to = 0.4, volume = 1, pitch = 0.5 },
			{ ids = 9120310416, from = 0.045, to = 0.5, volume = 0.9, pitch = 0.6, delay = 0.12 },
			{ ids = THUMP, from = 0.04, to = 0.5, volume = 1 },
		},
		vary = 0.04,
		cap = 1,
		gap = 0.1,
	},
	snip = {
		layers = {
			{ ids = 9113959737, from = 0.172, to = 0.36, volume = 1.4, pitch = 1.5 },
			{ ids = 9119717523, from = 0, to = 0.12, volume = 0.7, pitch = 1.5, delay = 0.05 },
		},
		vary = 0.05,
		cap = 2,
		gap = 0.05,
	},
	zap = {
		-- a crackle of short buzzes, each at another height
		layers = {
			{ ids = 9113085764, from = 0, to = 0.1, volume = 0.7, pitch = 1.7 },
			{ ids = 9113085764, from = 0, to = 0.1, volume = 0.6, pitch = 1.35, delay = 0.08 },
			{ ids = 9113085764, from = 0, to = 0.14, volume = 0.6, pitch = 1.85, delay = 0.17 },
			{ ids = 9113085764, from = 0, to = 0.16, volume = 0.5, pitch = 1.5, delay = 0.28 },
			{ ids = THUMP, from = 0.04, to = 0.5, volume = 0.9 },
		},
		cap = 1,
		gap = 0.2,
	},
	bonk = {
		layers = {
			{ ids = 9120885468, from = 0, to = 0.3, volume = 1, pitch = 1.35 }, -- hollow wood
			{ ids = PING, from = 0.105, to = 0.5, volume = 0.35, pitch = 0.7 },
			{ ids = BEEFY, from = 0.018, to = 0.4, volume = 0.35, pitch = 1.05 },
		},
		vary = 0.05,
		cap = 1,
		gap = 0.1,
	},
	escape = {
		layers = {
			{ ids = "rbxasset://sounds/victory.wav", from = 0.05, to = 1.25, volume = 0.65 },
			{ ids = CHIME, from = 0.15, to = 1.5, volume = 0.6, pitch = 1.5, delay = 0.3 },
			{ ids = SPARKLE, from = 0.275, to = 0.8, volume = 0.6, delay = 0.36 },
		},
		cap = 1,
		gap = 1,
	},
} :: { [string]: Effect }

-- "rbxassetid://..." for a number, unchanged for a path.
function Sounds.uri(id: number | string): string
	return if type(id) == "number" then "rbxassetid://" .. tostring(id) else id
end

return Sounds
