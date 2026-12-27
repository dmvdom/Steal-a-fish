-- What happens when a guardian catches you: the REAL guardian does it, in the world, to your real body.
--   Bite       grabs you, shakes you left and right, lets go
--   Swallow    a huge mouth comes at you, you are inside it for a blink, then it spits you out
--   Claw       snip, snip, pinched and flicked away
--   Tentacles  wrapped up, lifted, spun and thrown out of a cloud of ink
--   Shock      lightning coils round you, you go stiff and smoke
--   Ram        a charge with horn, bill, shell or hammer sends you spinning
--   Spin       the whole animal turns and the tail slaps you away
--   Breath     a stream of fire, frost or star dust
-- STYLE_OF says which species does what; EXTRA has the odd ones (which box hits, colours).
-- How it works: your character never leaves its seat. It is hidden for a second and a copy of it does the
-- stunts (so nothing fights the server over where you are). The guardian's model is borrowed from
-- client/Guardians, its Blender "Attack" clip is timed so that its Hit lands on you, and given back after.
-- The camera stays the game's own: our shot is laid over it after the camera scripts and taken off again at
-- the start of the next frame (like client/Impact), so stopping at any moment leaves a normal camera.
-- Calm mode: only the guardian's clip, the egg popping out and the word.
-- Caught again within 25 seconds: a short version. Everything ends in `finish`, whatever goes wrong.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Mobs = require(Shared.Mobs)
local ClamBuilder = require(Shared.ClamBuilder)
local Ui = require(script.Parent.Ui)
local Impact = require(script.Parent.Impact)
local SeaFx = require(script.Parent.SeaFx)
local Guardians = require(script.Parent.Guardians)

local MobAttack = {}

local player = Players.LocalPlayer
local rgb = Color3.fromRGB
local UP = Vector3.yAxis
local TAU = math.pi * 2
local WHITE = Color3.new(1, 1, 1)
local INK = rgb(22, 8, 24)
local FOAM = { rgb(235, 251, 255), rgb(176, 232, 246), rgb(120, 205, 232) }
local LOW = Look.isLowEnd()
local MAX_CUBES = if LOW then 12 else 28 -- with the mouth's own blocks that makes 30 / 59 at the very most
local AGAIN = 25 -- seconds in which a second catch plays the short version
local PARK = CFrame.new(0, 3000, 0) -- where unused parts wait

local sound = SeaFx.sound

local folder = Instance.new("Folder")
folder.Name = "MobAttack"
folder.Parent = workspace

---------------------------------------------------------------------------
-- Who does what
---------------------------------------------------------------------------
local STYLE_OF: { [string]: string } = {}
for style, list in
	{
		Bite = {
			"Great White Shark", "Bull Shark", "Tiger Shark", "Goblin Shark", "Star Shark", "Meteor Shark", "Gummy Shark", "Nothing Shark",
			"Phantom Shark", "Constellation Shark", "Helicoprion", "Dunkleosteus", "Laser Barracuda", "Fangtooth Fish", "Viperfish",
			"Sloane's Viperfish", "Dragonfish", "Anglerfish", "Wolf Eel", "Taffy Eel", "Moray Eel", "Bonefish King", "Leopard Seal",
			"Plesiosaur", "Loch Ness Monster", "Treasure Mimic", "Giant Grenadier", "Barreleye Fish", "Deep-Sea Hatchetfish", "Giant Catfish",
			"Astro Axolotl",
		},
		Swallow = {
			"Basking Shark", "Megamouth Shark", "Void Megamouth", "Megalodon", "Gulper Eel", "Pelican Eel", "Dark Matter Eel",
			"Black Swallower", "Event Horizon Angler", "Stargazer Fish", "Giant Grouper", "Moon Grouper", "Blobfish", "Hollow Whale",
			"Planet Whale", "Star Eater", "Gloop Lurker",
		},
		Claw = {
			"Coconut Crab", "Nebula Crab", "Japanese Spider Crab", "Sprinkle Crab", "Cosmonaut Crab", "Yeti Crab", "Dragon Crab",
			"Anchor Crab", "Giant Lobster", "Rock Lobster", "Gladiator Lobster",
		},
		Tentacles = {
			"404 Squid", "Colossal Squid", "Giant Squid", "Humboldt Squid", "Singularity Squid", "Saucer Squid", "Giant Cuttlefish",
			"Giant Pacific Octopus", "Captain Octopus", "The Watcher", "Giant Ammonite", "Medusa Jelly", "Galaxy Jellyfish",
		},
		Shock = { "Electric Ray", "Pixel Ray", "Electric Eel", "Storm Eel", "Thunder Shark", "Tempest Ray", "Volt Jelly" },
		Ram = {
			"Hammerhead Shark", "Glitch Shark", "Giant Sea Turtle", "Astro Turtle", "Marble Turtle", "Giant Isopod", "Error Isopod",
			"Trilobite King", "Walrus Warlord", "Ice Narwhal", "Trident Marlin", "Comet Marlin", "Lollipop Puffer", "Bronze Talos Crab",
			"Cosmic Mantis",
		},
		Spin = { "Comet Eel", "Oarfish", "Static Oarfish", "Giant Stingray", "Orbit Ray", "Manta Ray", "Ghost Ray", "Cyclone Seahorse" },
		Breath = { "Drake Eel", "Sea Drake", "Magma Turtle", "Elder Sea Dragon", "Frost Orca" },
	}
do
	for _, species in list do
		STYLE_OF[species] = style
	end
end

-- at = the box that hits (else the style's own list), breath = what comes out, bolt = the lightning's colour,
-- out = studs further out of the mouth (where the head hangs over the jaw), word / color = its own word, whip = its clip brings the tail over its head: a whole turn, then the front hits
local EXTRA: { [string]: { at: { string }?, out: number?, breath: string?, bolt: Color3?, word: string?, color: Color3?, whip: boolean? } } = {
	["Treasure Mimic"] = { at = { "Chest" }, out = 2 },
	["Dunkleosteus"] = { out = 2.5 },
	["Astro Axolotl"] = { out = 2 },
	["Gloop Lurker"] = { at = { "Low" } },
	["Anchor Crab"] = { at = { "ClawL" } },
	["Dragon Crab"] = { at = { "PinchR" } },
	["Hammerhead Shark"] = { at = { "Hammer" } },
	["Glitch Shark"] = { at = { "Hammer" }, word = "B0NK!" },
	["Ice Narwhal"] = { at = { "Horn5" } },
	["Trident Marlin"] = { at = { "Fork" } },
	["Comet Marlin"] = { at = { "Bill" } },
	["Bronze Talos Crab"] = { at = { "Hammer" }, word = "CLANG!" },
	["Cosmic Mantis"] = { at = { "FistR" }, word = "POW!" },
	["Walrus Warlord"] = { at = { "TuskR" } },
	["Lollipop Puffer"] = { at = { "Face" }, word = "BOING!" },
	["Cyclone Seahorse"] = { at = { "V6", "V5" }, whip = true },
	["Giant Stingray"] = { at = { "Barb" }, whip = true },
	["Orbit Ray"] = { at = { "Barb" }, whip = true },
	["Medusa Jelly"] = { at = { "Jaw" } },
	["Galaxy Jellyfish"] = { at = { "RibB2" } }, -- a low ribbon: its other boxes hit 20 studs up
	["Saucer Squid"] = { at = { "Emitter" } },
	["Ghost Ray"] = { at = { "Ball" } },
	["Pixel Ray"] = { bolt = rgb(120, 255, 150) },
	["Volt Jelly"] = { bolt = rgb(120, 230, 255) },
	["Tempest Ray"] = { bolt = rgb(150, 210, 255) },
	["Thunder Shark"] = { bolt = rgb(160, 190, 255) },
	["Elder Sea Dragon"] = { breath = "star", color = rgb(206, 170, 255) },
	["Frost Orca"] = { breath = "frost", word = "BRRR!", color = rgb(150, 224, 255) },
}

local BREATHS: { [string]: { Color3 } } = {
	fire = { rgb(255, 214, 92), rgb(255, 148, 48), rgb(238, 92, 40) },
	frost = { rgb(236, 252, 255), rgb(164, 228, 255), rgb(96, 180, 246) },
	star = { rgb(255, 236, 150), rgb(196, 150, 255), rgb(110, 220, 255) },
}

---------------------------------------------------------------------------
-- Pixel cubes: one small pool of parts. A cube either flies by itself or is held by a style
-- (lightning, tentacles, ice) that places it every frame.
---------------------------------------------------------------------------
type Cube = { part: Part, pos: Vector3, vel: Vector3, rot: CFrame, spin: Vector3, t: number, life: number, size: Vector3, fall: number, small: boolean }
local free: { Part } = {}
local made = 0
local flying: { Cube } = {}
local ticking: RBXScriptConnection? = nil
local wake: () -> () -- starts the loop that moves the cubes and the lost egg

local function plainPart(name: string): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Material = Enum.Material.SmoothPlastic
	return p
end

local function take(color: Color3, size: Vector3, neon: boolean?, see: number?): Part?
	local p = table.remove(free)
	if not p then
		if made >= MAX_CUBES then
			return nil
		end
		made += 1
		p = plainPart("Cube")
		p.CFrame = PARK
		p.Parent = folder
	end
	local part = p :: Part
	part.Color = color
	part.Size = size
	part.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
	part.Transparency = see or 0
	return part
end

local function give(part: Part)
	part.CFrame = PARK
	table.insert(free, part)
end

type CubeOpts = { life: number?, neon: boolean?, fall: number?, see: number? }
local function cube(pos: Vector3, vel: Vector3, size: number, color: Color3, o: CubeOpts?)
	local opts: CubeOpts = o or {}
	local part = take(color, Vector3.one * size, opts.neon, opts.see)
	if not part then
		return
	end
	local function r(): number
		return math.random() - 0.5
	end
	local rot = CFrame.Angles(r() * TAU, r() * TAU, r() * TAU)
	part.CFrame = rot + pos
	table.insert(flying, {
		part = part, pos = pos, vel = vel, rot = rot, spin = Vector3.new(r(), r(), r()) * 9,
		t = 0, life = opts.life or 0.7, size = part.Size, fall = opts.fall or 5, small = false,
	})
	wake()
end

-- a handful of cubes flying every way (fall > 0 = they rise like bubbles, < 0 = they drop)
local function burst(pos: Vector3, colors: { Color3 }, count: number, power: number, size: number, o: CubeOpts?)
	for i = 1, if LOW then math.ceil(count / 2) else count do
		local v = Vector3.new(math.random() - 0.5, math.random() - 0.4, math.random() - 0.5)
		v = if v.Magnitude > 0.05 then v.Unit else UP
		cube(pos + v * 0.8, v * power * (0.6 + math.random() * 0.6), size * (0.6 + math.random() * 0.7), colors[(i - 1) % #colors + 1], o)
	end
end

local cubeParts: { BasePart } = {}
local cubeCfs: { CFrame } = {}
local function stepCubes(dt: number)
	for i = #flying, 1, -1 do
		local c = flying[i]
		c.t += dt
		if c.t >= c.life then
			give(c.part)
			flying[i] = flying[#flying]
			flying[#flying] = nil
			continue
		end
		if not c.small and c.t > c.life * 0.62 then
			c.small = true
			c.part.Size = c.size * 0.55 -- in one step, like a sprite's last frame
		end
		c.vel = c.vel * math.exp(-2.6 * dt) + UP * c.fall * dt
		c.pos += c.vel * dt
	end
	table.clear(cubeParts)
	table.clear(cubeCfs)
	for i, c in flying do
		cubeParts[i] = c.part
		cubeCfs[i] = c.rot * CFrame.Angles(c.spin.X * c.t, c.spin.Y * c.t, c.spin.Z * c.t) + c.pos
	end
	if #cubeParts > 0 then
		workspace:BulkMoveTo(cubeParts, cubeCfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

---------------------------------------------------------------------------
-- The stolen egg: jumps out of your hands, tumbles and sinks to where the server dropped it. The server's
-- own egg is already lying there, so it stays hidden on this screen until ours has arrived.
---------------------------------------------------------------------------
type Egg = {
	model: Model,
	parts: { BasePart },
	offs: { CFrame },
	cfs: { CFrame },
	born: number,
	from: Vector3?,
	to: Vector3,
	side: Vector3,
	t: number,
	dur: number,
	bubble: number,
	dropId: number?,
	cover: { model: Model, conn: RBXScriptConnection, off: { [Instance]: boolean } }?,
}
local egg: Egg? = nil

local function moveEgg(e: Egg, cf: CFrame)
	for i, off in e.offs do
		e.cfs[i] = cf * off
	end
	workspace:BulkMoveTo(e.parts, e.cfs, Enum.BulkMoveMode.FireCFrameChanged)
end

local function coverDrop(e: Egg)
	local clams = workspace:FindFirstChild("Clams")
	local found: Model? = nil
	for _, m in if clams then clams:GetChildren() else {} do
		if m:GetAttribute("DropId") == e.dropId and m:IsA("Model") then
			found = m
			break
		end
	end
	if not found then
		return
	end
	local off: { [Instance]: boolean } = {}
	local function hide(d: Instance)
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = 1
			off[d] = true
		elseif d:IsA("BillboardGui") or d:IsA("Light") or d:IsA("ParticleEmitter") or d:IsA("Beam") or d:IsA("Trail") then
			if (d :: any).Enabled then
				(d :: any).Enabled = false
				off[d] = true
			end
		end
	end
	for _, d in found:GetDescendants() do
		hide(d)
	end
	e.cover = { model = found, conn = found.DescendantAdded:Connect(hide), off = off }
end

local function endEgg(e: Egg)
	if egg == e then
		egg = nil
	end
	e.model:Destroy()
	local cover = e.cover
	if cover then
		e.cover = nil
		cover.conn:Disconnect()
		for d in cover.off do
			if d:IsA("BasePart") then
				d.LocalTransparencyModifier = 0
			else
				(d :: any).Enabled = true
			end
		end
	end
end

local function newEgg(info: any): Egg?
	local want = info.egg
	if type(want) ~= "table" or not Config.Rarities[want.rarity] then
		return nil
	end
	local ok, model = pcall(ClamBuilder.build, want.rarity, want.variant, 0.75, false, want.world)
	if not ok then
		warn("[MobAttack] could not build the egg:", model)
		return nil
	end
	local root = model.PrimaryPart :: BasePart
	local parts, offs = {}, {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
			table.insert(parts, d)
			table.insert(offs, root.CFrame:ToObjectSpace(d.CFrame))
		elseif d:IsA("WeldConstraint") or d:IsA("JointInstance") then
			d:Destroy()
		end
	end
	if egg then
		endEgg(egg)
	end
	model.Name = "LostEgg"
	local e: Egg = {
		model = model, parts = parts, offs = offs, cfs = {}, born = os.clock(), from = nil, to = Vector3.zero, side = Vector3.zero,
		t = 0, dur = 1, bubble = 0, dropId = if type(info.dropId) == "number" then info.dropId else nil, cover = nil,
	}
	egg = e
	moveEgg(e, PARK)
	model.Parent = folder
	wake()
	return e
end

local function launchEgg(e: Egg, from: Vector3, to: Vector3, side: Vector3, dur: number)
	e.from, e.to, e.side, e.dur, e.t = from, to, side, dur, 0
end

local function stepEgg(e: Egg, dt: number)
	if e.dropId and not e.cover then
		coverDrop(e)
	end
	if os.clock() - e.born > 5 then
		endEgg(e) -- never leave the real one hidden
		return
	end
	local from = e.from
	if not from then
		return -- still in your hands: the attack moves it
	end
	e.t += dt
	local k = e.t / e.dur
	if k >= 1 then
		SeaFx.puff(e.to + UP * 0.3, nil, 10, 6)
		sound("thud", { volume = 0.3, pitch = 1.3, at = e.to })
		endEgg(e)
		return
	end
	local h = k ^ 0.85
	local top = from + UP * 8 + e.side * 6
	local pos = from:Lerp(top, h):Lerp(top:Lerp(e.to, h), h)
	local left = (1 - k) * (1 - k)
	local spin = CFrame.Angles(left * 11, 0, left * 7)
	moveEgg(e, CFrame.new(pos + UP * 1.4) * spin * CFrame.new(0, -1.4, 0))
	e.bubble -= dt
	if e.bubble <= 0 then
		e.bubble = if LOW then 0.22 else 0.11
		cube(pos + UP * 1.4, UP * 2, 0.45, FOAM[math.random(#FOAM)], { life = 0.6, fall = 9, see = 0.25 })
	end
end

function wake()
	if ticking then
		return
	end
	ticking = RunService.RenderStepped:Connect(function(dt)
		dt = math.min(dt, 0.1)
		stepCubes(dt)
		if egg then
			stepEgg(egg, dt)
		end
		if #flying == 0 and not egg and ticking then
			ticking:Disconnect()
			ticking = nil
		end
	end)
end

---------------------------------------------------------------------------
-- Your stunt double: a copy of your character, all parts anchored, posed joint by joint (R15 and R6)
---------------------------------------------------------------------------
type Pose = { [string]: Vector3 }
type Node = { part: BasePart, parent: number, now: CFrame, rest: CFrame?, pivot: Vector3?, limb: string? }
type Joint = { to: BasePart, rest: CFrame?, pivot: Vector3?, limb: string? }
type Double = { model: Model, nodes: { Node }, parts: { BasePart }, cfs: { CFrame }, limbs: Pose }

-- an R6 body has one piece per arm and leg: it bends by the sum of the R15 pieces
local R6_FROM: { [string]: { { any } } } = {
	["Right Arm"] = { { "RightUpperArm", 1 }, { "RightLowerArm", 0.3 } },
	["Left Arm"] = { { "LeftUpperArm", 1 }, { "LeftLowerArm", 0.3 } },
	["Right Leg"] = { { "RightUpperLeg", 0.6 } },
	["Left Leg"] = { { "LeftUpperLeg", 0.6 } },
}

local function poseOf(name: string, t: number): Pose
	if name == "scared" then
		local s = math.sin(t * 34) * 0.12
		return {
			Head = Vector3.new(0.25, s, 0),
			RightUpperArm = Vector3.new(2.7, 0, 0.35 + s), LeftUpperArm = Vector3.new(2.7, 0, -0.35 + s),
			RightLowerArm = Vector3.new(0.3, 0, 0), LeftLowerArm = Vector3.new(0.3, 0, 0),
			RightUpperLeg = Vector3.new(0.5 + s * 2, 0, 0.15), LeftUpperLeg = Vector3.new(0.5 - s * 2, 0, -0.15),
			RightLowerLeg = Vector3.new(-0.9, 0, 0), LeftLowerLeg = Vector3.new(-0.9, 0, 0),
		}
	elseif name == "flail" then
		local a, b = math.sin(t * 26), math.cos(t * 23)
		return {
			UpperTorso = Vector3.new(a * 0.12, 0, 0), Head = Vector3.new(0.2, b * 0.3, 0),
			RightUpperArm = Vector3.new(1.9 + a * 0.9, 0, 0.7), LeftUpperArm = Vector3.new(1.9 - a * 0.9, 0, -0.7),
			RightLowerArm = Vector3.new(0.5 + b * 0.4, 0, 0), LeftLowerArm = Vector3.new(0.5 - b * 0.4, 0, 0),
			RightUpperLeg = Vector3.new(b * 0.9, 0, 0.15), LeftUpperLeg = Vector3.new(-b * 0.9, 0, -0.15),
			RightLowerLeg = Vector3.new(-0.7, 0, 0), LeftLowerLeg = Vector3.new(-0.7, 0, 0),
		}
	elseif name == "stiff" then
		return {
			Head = Vector3.new(0.3, 0, 0),
			RightUpperArm = Vector3.new(0, 0, 1.7), LeftUpperArm = Vector3.new(0, 0, -1.7),
			RightUpperLeg = Vector3.new(0, 0, 0.45), LeftUpperLeg = Vector3.new(0, 0, -0.45),
		}
	elseif name == "splat" then
		return {
			UpperTorso = Vector3.new(0.25, 0, 0), Head = Vector3.new(0.4, 0, 0),
			RightUpperArm = Vector3.new(0.6, 0, 2.2), LeftUpperArm = Vector3.new(0.6, 0, -2.2),
			RightUpperLeg = Vector3.new(0.5, 0, 0.7), LeftUpperLeg = Vector3.new(0.5, 0, -0.7),
			RightLowerLeg = Vector3.new(-0.3, 0, 0), LeftLowerLeg = Vector3.new(-0.3, 0, 0),
		}
	elseif name == "curl" then
		return {
			UpperTorso = Vector3.new(-0.5, 0, 0), Head = Vector3.new(-0.5, 0, 0),
			RightUpperArm = Vector3.new(1.3, 0, 0), LeftUpperArm = Vector3.new(1.3, 0, 0),
			RightLowerArm = Vector3.new(1.1, 0, 0), LeftLowerArm = Vector3.new(1.1, 0, 0),
			RightUpperLeg = Vector3.new(1.9, 0, 0), LeftUpperLeg = Vector3.new(1.9, 0, 0),
			RightLowerLeg = Vector3.new(-2, 0, 0), LeftLowerLeg = Vector3.new(-2, 0, 0),
		}
	elseif name == "wrapped" then
		local a = math.sin(t * 30) * 0.4
		return {
			Head = Vector3.new(0.3, a, 0),
			RightUpperArm = Vector3.new(0, 0, -0.08), LeftUpperArm = Vector3.new(0, 0, 0.08),
			RightUpperLeg = Vector3.new(a, 0, 0), LeftUpperLeg = Vector3.new(a, 0, 0),
			RightLowerLeg = Vector3.new(-0.5, 0, 0), LeftLowerLeg = Vector3.new(-0.5, 0, 0),
		}
	end
	-- "dizzy": hanging loose
	local a = math.sin(t * 7) * 0.3
	return {
		Head = Vector3.new(-0.3, 0, a),
		RightUpperArm = Vector3.new(0.5, 0, 0.4), LeftUpperArm = Vector3.new(0.5, 0, -0.4),
		RightUpperLeg = Vector3.new(0.6, 0, 0.1), LeftUpperLeg = Vector3.new(0.4, 0, -0.1),
		RightLowerLeg = Vector3.new(-0.6, 0, 0), LeftLowerLeg = Vector3.new(-0.6, 0, 0),
	}
end

local function turnFor(pose: Pose, limb: string): Vector3
	local list = R6_FROM[limb]
	if not list then
		return pose[limb] or Vector3.zero
	end
	local sum = Vector3.zero
	for _, from in list do
		sum += (pose[from[1]] or Vector3.zero) * from[2]
	end
	return sum
end

local function copyCharacter(character: Model): Model?
	local spared: { Instance } = {}
	for _, c in character:GetChildren() do
		-- your swimming pets, tools and the carried egg stay out of it
		if c.Archivable and (c.Name == "Followers" or c.Name == "CarriedClam" or c:IsA("Tool") or CollectionService:HasTag(c, "FollowerFish")) then
			c.Archivable = false
			table.insert(spared, c)
		end
	end
	local was = character.Archivable
	character.Archivable = true
	local ok, copy = pcall(function()
		return character:Clone()
	end)
	character.Archivable = was
	for _, c in spared do
		c.Archivable = true
	end
	return if ok then copy else nil
end

local function makeDouble(character: Model): Double?
	local model = copyCharacter(character)
	local root = model and model:FindFirstChild("HumanoidRootPart")
	if not model or not root or not root:IsA("BasePart") then
		if model then
			model:Destroy()
		end
		return nil
	end
	model.Name = "StuntDouble"
	local links: { [BasePart]: { Joint } } = {}
	local parts: { BasePart } = {}
	local function link(a: any, b: any, rest: CFrame?, pivot: Vector3?, limb: string?)
		if a and b and a:IsA("BasePart") and b:IsA("BasePart") and a:IsDescendantOf(model) and b:IsDescendantOf(model) then
			links[a] = links[a] or {}
			links[b] = links[b] or {}
			table.insert(links[a], { to = b, rest = rest, pivot = pivot, limb = limb })
			table.insert(links[b], { to = a, rest = rest and rest:Inverse(), pivot = nil, limb = nil })
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(parts, d)
		elseif d:IsA("Motor6D") then
			link(d.Part0, d.Part1, d.C0 * d.C1:Inverse(), d.C0.Position, d.Part1 and d.Part1.Name)
		elseif d:IsA("AnimationConstraint") then
			local a0, a1 = d.Attachment0, d.Attachment1
			if a0 and a1 and a1.Parent then
				link(a0.Parent, a1.Parent, a0.CFrame * a1.CFrame:Inverse(), a0.CFrame.Position, a1.Parent.Name)
			end
		elseif d:IsA("JointInstance") or d:IsA("WeldConstraint") then
			link((d :: any).Part0, (d :: any).Part1, nil, nil, nil)
		end
	end
	-- a tree from the root out; `now` keeps the seated pose you were in, `rest` lets the joint hang free
	local nodes: { Node } = { { part = root, parent = 0, now = CFrame.identity } }
	local index: { [BasePart]: number } = { [root] = 1 }
	local i = 1
	while nodes[i] do
		local from = nodes[i].part
		for _, j in links[from] or {} do
			if not index[j.to] then
				table.insert(nodes, { part = j.to, parent = i, now = from.CFrame:ToObjectSpace(j.to.CFrame), rest = j.rest, pivot = j.pivot, limb = j.limb })
				index[j.to] = #nodes
			end
		end
		i += 1
	end
	if #nodes < 5 then
		model:Destroy()
		return nil -- not a body we understand
	end
	local body = index[(model:FindFirstChild("UpperTorso") or model:FindFirstChild("Torso") or root) :: any] or 1
	for _, p in parts do
		if not index[p] then
			table.insert(nodes, { part = p, parent = body, now = nodes[body].part.CFrame:ToObjectSpace(p.CFrame) })
			index[p] = #nodes
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.LocalTransparencyModifier = 0
		elseif
			d:IsA("LuaSourceContainer") or d:IsA("Sound") or d:IsA("ProximityPrompt") or d:IsA("BillboardGui") or d:IsA("Animator") or d:IsA("ForceField")
			or d:IsA("Highlight") or d:IsA("JointInstance") or d:IsA("WeldConstraint") or d:IsA("Constraint") or d:IsA("BodyMover")
		then
			d:Destroy()
		elseif d:IsA("Decal") then
			d.LocalTransparencyModifier = 0
		elseif d:IsA("Humanoid") then
			-- it stays: it draws the shirt and pants
			d.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
			d.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
			d.EvaluateStateMachine = false
			d.RequiresNeck = false
			d.BreakJointsOnDeath = false
		end
	end
	for _, tag in CollectionService:GetTags(model) do
		CollectionService:RemoveTag(model, tag)
	end
	for _, d in model:GetDescendants() do
		for _, tag in CollectionService:GetTags(d) do
			CollectionService:RemoveTag(d, tag)
		end
	end
	local list = {}
	for n, node in nodes do
		list[n] = node.part
	end
	model.Parent = folder
	return { model = model, nodes = nodes, parts = list, cfs = {}, limbs = {} }
end

-- loose: 0 = sitting exactly as your character does, 1 = the pose
local function poseDouble(d: Double, at: CFrame, pose: Pose, loose: number, dt: number)
	local ease = 1 - math.exp(-20 * dt)
	for i, node in d.nodes do
		if node.parent == 0 then
			d.cfs[i] = at
			continue
		end
		local rel = node.now
		if node.limb then
			local limb = node.limb :: string
			local turn = (d.limbs[limb] or Vector3.zero):Lerp(turnFor(pose, limb), ease)
			d.limbs[limb] = turn
			if loose > 0 and node.rest and node.pivot then
				local e = turn * loose
				local c = CFrame.new(node.pivot)
				rel = c * CFrame.Angles(e.X, e.Y, e.Z) * c:Inverse() * rel:Lerp(node.rest, loose)
			end
		end
		d.cfs[i] = d.cfs[node.parent] * rel
	end
	workspace:BulkMoveTo(d.parts, d.cfs, Enum.BulkMoveMode.FireCFrameChanged)
end

---------------------------------------------------------------------------
-- The inside of a mouth: blocks around the camera, which looks out between the teeth (front = -Z)
---------------------------------------------------------------------------
type RoomBlock = { at: Vector3, move: number, wave: number } -- move: 1 = upper jaw, -1 = lower jaw; wave: tongue
local room: { parts: { BasePart }, blocks: { RoomBlock }, cfs: { CFrame }, model: Model }? = nil

local function getRoom(): any
	if room then
		return room
	end
	local model = Instance.new("Model")
	model.Name = "Mouth"
	local parts: { BasePart }, blocks: { RoomBlock } = {}, {}
	local function block(size: Vector3, at: Vector3, color: Color3, move: number?, wave: number?): Part
		local p = plainPart("Mouth")
		p.Size = size
		p.Color = color
		p.Parent = model
		table.insert(parts, p)
		table.insert(blocks, { at = at, move = move or 0, wave = wave or 0 })
		return p
	end
	local wall, deep, light = rgb(112, 50, 100), rgb(80, 34, 78), rgb(142, 70, 120)
	local gum, bone, shade = rgb(214, 108, 144), rgb(252, 247, 232), rgb(224, 208, 196)
	block(Vector3.new(10, 1, 12), Vector3.new(0, 3.8, 0), deep)
	block(Vector3.new(10, 1, 12), Vector3.new(0, -3.2, 0), deep)
	block(Vector3.new(1, 8, 12), Vector3.new(-4.8, 0.3, 0), wall)
	block(Vector3.new(1, 8, 12), Vector3.new(4.8, 0.3, 0), wall)
	block(Vector3.new(9, 1.4, 1.6), Vector3.new(0, 3, -5), gum, 1)
	block(Vector3.new(9, 1.2, 1.6), Vector3.new(0, -2.5, -5), gum, -1)
	if not LOW then
		block(Vector3.new(7, 0.5, 1.2), Vector3.new(0, 3.2, -3.2), wall) -- ridges on the roof
		block(Vector3.new(7, 0.5, 1.2), Vector3.new(0, 3.2, -1), light)
		block(Vector3.new(0.8, 2.6, 9), Vector3.new(-4.1, -1.8, 0), light) -- cheeks, a step lower
		block(Vector3.new(0.8, 2.6, 9), Vector3.new(4.1, -1.8, 0), light)
	end
	for i = 1, 5 do
		local x = (i - 3) * 1.75
		block(Vector3.new(1.4, 1.2, 1.1), Vector3.new(x, 1.8, -5), bone, 1)
		if not LOW then
			block(Vector3.new(0.75, 0.9, 0.8), Vector3.new(x, 0.8, -5), shade, 1)
		end
	end
	for i = 1, 4 do
		local x = (i - 2.5) * 1.75
		block(Vector3.new(1.3, 1.1, 1.1), Vector3.new(x, -1.4, -5), bone, -1)
		if not LOW then
			block(Vector3.new(0.7, 0.8, 0.8), Vector3.new(x, -0.5, -5), shade, -1)
		end
	end
	local tongue = block(Vector3.new(4.6, 0.9, 4.4), Vector3.new(0, -2.3, 0.4), rgb(226, 100, 134), nil, 0.4)
	block(Vector3.new(3.8, 0.8, 2.6), Vector3.new(0, -2.1, -2.4), rgb(240, 122, 150), nil, 0.8)
	block(Vector3.new(2.6, 0.6, 1.4), Vector3.new(0, -1.9, -3.9), rgb(252, 152, 172), nil, 1.2)
	local lamp = Instance.new("PointLight")
	lamp.Color = rgb(255, 196, 206)
	lamp.Range = 15
	lamp.Brightness = 1.4
	lamp.Shadows = false
	lamp.Parent = tongue
	room = { parts = parts, blocks = blocks, cfs = {}, model = model }
	return room
end

-- open: 0 = teeth together, 1 = wide open. Moves in steps, like sprite frames.
local function poseRoom(at: CFrame, open: number, t: number)
	local r = getRoom()
	open = math.floor(open * 6 + 0.5) / 6
	for i, b in r.blocks do
		local lift = b.move * open * 2.2 + b.wave * math.floor(math.sin(t * 16) * 3 + 0.5) / 3 * 0.35
		r.cfs[i] = at * CFrame.new(b.at + UP * lift)
	end
	workspace:BulkMoveTo(r.parts, r.cfs, Enum.BulkMoveMode.FireCFrameChanged)
	if r.model.Parent ~= folder then
		r.model.Parent = folder
	end
end

local function hideRoom()
	if room and room.model.Parent then
		room.model.Parent = nil
	end
end

---------------------------------------------------------------------------
-- The word next to the action
---------------------------------------------------------------------------
local wordAt = plainPart("Word")
wordAt.Transparency = 1
wordAt.Size = Vector3.one * 0.2
wordAt.CFrame = PARK
wordAt.Parent = folder
local wordGui = Ui.new("BillboardGui", {
	Name = "AttackWord",
	Adornee = wordAt,
	AlwaysOnTop = true,
	LightInfluence = 0,
	ResetOnSpawn = false,
	Enabled = false,
	Size = UDim2.fromOffset(260, 80),
	Parent = player:WaitForChild("PlayerGui"),
})
local wordLabel = Ui.label({ Name = "Word", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), Parent = wordGui })
do
	local stroke = wordLabel:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Color = INK
	end
end
local wordBorn = 0
local wordRun = 0

local function viewport(): Vector2
	local cam = workspace.CurrentCamera
	return if cam and cam.ViewportSize.Y > 10 then cam.ViewportSize else Vector2.new(1280, 720)
end

local function hideWord()
	wordRun += 1
	wordGui.Enabled = false
end

-- pops up in a few steps and is gone again by itself
local function showWord(text: string, color: Color3, pos: Vector3)
	wordRun += 1
	local my = wordRun
	local size = viewport()
	local h = math.clamp(math.min(size.Y * 0.11, size.X * 0.13), 40, 92)
	wordGui.Size = UDim2.fromOffset(h * 3.4, h)
	wordAt.CFrame = CFrame.new(pos)
	wordLabel.Text = text
	wordLabel.TextColor3 = color
	wordLabel.Rotation = -7
	wordBorn = os.clock()
	wordLabel.Size = UDim2.fromScale(0.5, 0.5)
	wordGui.Enabled = true
	task.spawn(function()
		while my == wordRun do
			local t = os.clock() - wordBorn
			if t > 0.75 then
				wordGui.Enabled = false
				return
			end
			local s = if t < 0.05 then 0.6 elseif t < 0.1 then 1.2 elseif t < 0.16 then 1.08 elseif t < 0.66 then 0.95 else 0.6
			wordLabel.Size = UDim2.fromScale(s, s)
			RunService.Heartbeat:Wait()
		end
	end)
end

---------------------------------------------------------------------------
-- One attack
---------------------------------------------------------------------------
type Run = {
	style: any,
	species: string,
	extra: any,
	hold: any?, -- the borrowed guardian (nil when it is not here)
	calm: boolean, -- no camera, no stunt double
	short: boolean,
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	start: Vector3,
	boat: BasePart?,
	steer: CFrame,
	double: Double?,
	hidden: { [Instance]: number },
	egg: Egg?,
	eggTo: Vector3?,
	fwd: Vector3, -- flat, from the guardian to you
	right: Vector3,
	face: CFrame, -- you, turned to the guardian
	point: Vector3, -- where the hit lands
	base0: CFrame, -- the guardian's pose: where it was, pulled back, striking
	baseBack: CFrame,
	baseHit: CFrame,
	base: CFrame,
	aimBox: string?,
	clipHit: number,
	windup: number,
	after: number,
	s: number, -- seconds since the hit (negative before it)
	t: number,
	freeze: number,
	struck: boolean,
	done: boolean,
	broken: boolean, -- cut short: death, a teleport, another scene
	deadline: number,
	body: CFrame,
	from: CFrame?, -- where the flight home starts
	flung: Vector3?, -- how far you really fly when you are knocked away
	pose: string,
	loose: number,
	gone: boolean, -- inside a mouth we do not look into
	shot: any?, -- { pos, look }
	behind: any?,
	view: string,
	follow: number, -- how much the camera looks at you instead of at the middle
	once: { [string]: boolean },
	held: { [string]: { Part } },
	zigAt: number,
	owed: number,
	conn: RBXScriptConnection?,
}
local run: Run? = nil

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

-- parts a style places itself, taken once and given back by `drop`
local moveParts: { BasePart } = {}
local moveCfs: { CFrame } = {}
local function held(r: Run, name: string, count: number, make: (number) -> (Color3, Vector3, boolean?, number?)): { Part }
	local list = r.held[name]
	if not list then
		list = {}
		r.held[name] = list
		for i = 1, if LOW then math.ceil(count / 2) else count do
			local color, size, neon, see = make(i)
			local p = take(color, size, neon, see)
			if not p and #flying > 0 then
				give(table.remove(flying, 1).part) -- the oldest loose cube makes room
				p = take(color, size, neon, see)
			end
			if p then
				table.insert(list, p)
			end
		end
	end
	return list
end
local function drop(r: Run, name: string)
	local list = r.held[name]
	if list and #list > 0 then
		for _, p in list do
			give(p)
		end
		r.held[name] = {} -- (kept as an empty list, so it is not taken again)
	end
end
local function place(p: BasePart, cf: CFrame)
	table.insert(moveParts, p)
	table.insert(moveCfs, cf)
end

local function shake(r: Run, power: number, seconds: number)
	if not r.calm then
		Impact.shake(power, seconds)
	end
end

local function word(r: Run, text: string)
	local cam = workspace.CurrentCamera
	local at = if r.calm then r.root.Position + UP * 4 else r.point
	local shot = if r.calm then nil elseif r.view == "behind" then r.behind else r.shot
	local look = if shot then CFrame.lookAt(shot.pos, shot.look) elseif cam then cam.CFrame else CFrame.identity
	local size = viewport()
	local wide = math.clamp((look.Position - at).Magnitude / 17, 0.5, 1.7)
	-- beside the action, on your side of the picture (the guardian fills the other one); above it on a phone held upright
	local side = if shot and r.view == "side" and look.RightVector:Dot(r.fwd) < 0 then -1 else 1
	at += (if size.X > size.Y then look.RightVector * 5.5 * side + look.UpVector * 5.5 else look.UpVector * 6) * wide
	showWord(text, r.extra.color or r.style.color, at)
end

-- does something once, as soon as the time has come
local function once(r: Run, key: string, u: number, when: number, fn: () -> ())
	if u >= when and not r.once[key] then
		r.once[key] = true
		fn()
	end
end

-- how far a box reaches from its middle along one direction
local function reach(cf: CFrame, size: Vector3, dir: Vector3): number
	return (math.abs(cf.RightVector:Dot(dir)) * size.X + math.abs(cf.UpVector:Dot(dir)) * size.Y + math.abs(cf.LookVector:Dot(dir)) * size.Z) / 2
end

-- the spot on the hitting box where you end up, in the guardian's own space (front = -Z)
local function aimSpot(kind: string, cf: CFrame, size: Vector3, out: number?): Vector3
	local y, z = reach(cf, size, UP), reach(cf, size, Vector3.zAxis)
	if kind == "mouth" then
		return cf.Position + Vector3.new(0, y * 0.8, -z * 0.5)
	elseif kind == "lip" then
		-- between the front teeth: further in, the head hides you from the side
		return cf.Position + Vector3.new(0, y * 0.8, -z * 0.95 - 1 - (out or 0))
	elseif kind == "claw" then
		return cf.Position + Vector3.new(0, 0, -z * 0.7)
	elseif kind == "tail" then
		return cf.Position + Vector3.new(0, 0, z)
	elseif kind == "near" then
		return cf.Position + Vector3.new(0, 0, -z - 4)
	elseif kind == "far" then
		return cf.Position + Vector3.new(0, 0, -z - 8)
	end
	return cf.Position + Vector3.new(0, 0, -z - 0.8) -- "front"
end

-- where the hitting box is right now
local function boxNow(r: Run, kind: string): Vector3
	local box = r.hold and r.aimBox and r.hold.model:FindFirstChild(r.aimBox)
	if box and box:IsA("BasePart") then
		return r.base * aimSpot(kind, r.base:ToObjectSpace(box.CFrame), box.Size, r.extra.out)
	end
	return r.point
end

local function castParams(): RaycastParams
	local p = RaycastParams.new()
	p.FilterType = Enum.RaycastFilterType.Exclude
	p.IgnoreWater = true
	p.RespectCanCollide = true
	local ignore: { Instance } = { folder }
	for _, name in { "Boats", "Clams", "LocalGuardians", "Guardians", "SeaFx" } do
		local f = workspace:FindFirstChild(name)
		if f then
			table.insert(ignore, f)
		end
	end
	for _, other in Players:GetPlayers() do
		if other.Character then
			table.insert(ignore, other.Character)
		end
	end
	p.FilterDescendantsInstances = ignore
	return p
end

-- as far as you can go from a to b without bumping into anything
local function clear(a: Vector3, b: Vector3, params: RaycastParams, wide: number): Vector3
	local d = b - a
	if d.Magnitude < 0.05 then
		return a
	end
	local hit = workspace:Spherecast(a, wide, d, params)
	return if hit then a + d.Unit * math.max(0, hit.Distance - 0.3) else b
end

-- the last part of every attack: back into your seat, with whole turns so you land the right way up
local function flyHome(r: Run, k: number, height: number, turns: Vector3)
	k = math.clamp(k, 0, 1)
	r.from = r.from or r.body
	local from = r.from :: CFrame
	local seat = r.root.CFrame
	local e = smooth(k)
	local pos = from.Position:Lerp(seat.Position, e) + UP * height * 4 * k * (1 - k)
	r.body = (from.Rotation:Lerp(seat.Rotation, e) * CFrame.Angles(turns.X * TAU * e, turns.Y * TAU * e, turns.Z * TAU * e)) + pos
	r.pose = if k < 0.6 then "flail" else "dizzy"
	r.loose = 1 - smooth((k - 0.7) / 0.25)
end

-- knocked flying along `way` (up to the first rock), then home
local function fling(r: Run, u: number, way: Vector3, turns: Vector3)
	local out = r.flung
	if not out then
		out = clear(r.point, r.point + way, castParams(), 1) - r.point
		r.flung = out
	end
	if u < 0.07 then
		r.body, r.pose = r.face + r.point, "splat"
	elseif u < 0.42 then
		local k = (u - 0.07) / 0.35
		local e = 1 - (1 - k) * (1 - k)
		r.body = (r.face * CFrame.Angles(turns.X * TAU * e, turns.Y * TAU * e, turns.Z * TAU * e)) + (r.point + out * e + UP * 2 * math.sin(k * math.pi))
		r.pose = if k < 0.3 then "splat" else "flail"
	else
		flyHome(r, (u - 0.42) / 0.58, 1.5, Vector3.zero)
	end
end

-- little yellow blocks circling your head
local STAR = { rgb(255, 224, 92), rgb(255, 246, 190) }
local function dizzyStars(r: Run, u: number)
	if u < 0.4 or u > 0.93 then
		drop(r, "stars")
		return
	end
	local list = held(r, "stars", 6, function(i)
		return STAR[i % 2 + 1], Vector3.one * (if i % 2 == 0 then 0.5 else 0.35), true
	end)
	for i, p in list do
		local a = r.t * 9 + i / #list * TAU
		place(p, CFrame.new(r.body.Position + Vector3.new(math.cos(a) * 1.9, 2.7 + math.sin(a * 2) * 0.2, math.sin(a) * 1.9)) * CFrame.Angles(0, a, 0.6))
	end
end

-- a crooked line of blocks from a to b
local function zigzag(list: { Part }, a: Vector3, b: Vector3, jag: number)
	local n = #list
	local from = a
	for i, p in list do
		local to = a:Lerp(b, i / n)
		if i < n then
			to += Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 2 * jag
		end
		local len = (to - from).Magnitude
		p.Size = Vector3.new(0.34, 0.34, len + 0.2)
		if len > 0.01 then
			place(p, CFrame.lookAt(from:Lerp(to, 0.5), to))
		end
		from = to
	end
end

---------------------------------------------------------------------------
-- The styles
--   aim / at   which spot on which box hits you          back     how far it pulls back first
--   rise       how much higher than usual you are lifted  after    seconds after the hit (full version)
--   base       (r, u, s) moves the guardian after the hit (u = 0..1 of `after`, s = seconds)
--   body       (r, u, s, dt) moves you after the hit      hit      (r) effects on the hit
---------------------------------------------------------------------------
local MOUTHS = { "Jaw", "BeakLow", "Low", "Mouth", "Head", "Body" }
local STYLES: { [string]: any } = {}

STYLES.Bite = {
	word = "CHOMP!", color = rgb(255, 178, 92), sound = "chomp", aim = "lip", at = MOUTHS, back = 4, after = 0.9,
	hit = function(r: Run)
		burst(r.point, FOAM, 12, 13, 0.8)
	end,
	base = function(r: Run, u: number, s: number): CFrame
		return if u < 0.52 then r.baseHit * CFrame.Angles(0, math.sin(s * 27) * 0.42 * (1 - u), math.sin(s * 27) * 0.12) else r.baseHit
	end,
	body = function(r: Run, u: number)
		if u < 0.52 then
			-- held across the mouth by the waist, legs one way and arms the other
			r.body = (r.base.Rotation * CFrame.Angles(0, 0, math.pi / 2)) + boxNow(r, "lip")
			r.pose = "flail"
			once(r, "shake1", u, 0.18, function()
				sound("whoosh", { volume = 0.5, pitch = 0.9 })
				burst(r.body.Position, FOAM, 5, 9, 0.6)
			end)
			once(r, "shake2", u, 0.36, function()
				sound("whoosh", { volume = 0.5, pitch = 1.05 })
				burst(r.body.Position, FOAM, 5, 9, 0.6)
			end)
		else
			once(r, "spit", u, 0.52, function()
				sound("bubble", { volume = 0.8, pitch = 0.8 })
				burst(r.body.Position, FOAM, 6, 10, 0.7)
			end)
			flyHome(r, (u - 0.52) / 0.48, 4, Vector3.new(-1, 0, 0))
		end
	end,
}

local GULP_IN, GULP_OUT = 0.07, 0.5 -- seconds after the hit in which you are inside
STYLES.Swallow = {
	word = "GULP!", color = rgb(255, 150, 190), sound = "gulp", aim = "mouth", at = MOUTHS, back = 6, after = 1.12, rise = 1.5, behind = true,
	hit = function(r: Run)
		burst(r.point, FOAM, 8, 9, 0.7)
	end,
	base = function(r: Run, u: number, s: number): CFrame
		if not r.calm and not r.short and s >= GULP_IN then
			r.view = if s < GULP_OUT then "inside" else "side"
			if r.view == "inside" then
				return r.baseHit + UP * 500 -- the blocks around the camera are the mouth now
			end
		end
		return r.baseHit * CFrame.new(0, math.sin(s * 22) * 0.25 * (1 - u), 0)
	end,
	body = function(r: Run, u: number, s: number)
		local out = if r.short then 0.16 else GULP_OUT
		if s < GULP_IN then
			r.body = (r.face * CFrame.Angles(-s * 6, 0, 0)) + boxNow(r, "mouth")
			r.pose = "curl"
		elseif s < out then
			if r.short then
				r.gone = true
				return
			end
			local k = (s - GULP_IN) / (out - GULP_IN)
			local at = CFrame.lookAt(r.point, r.point + r.fwd)
			poseRoom(at, if k < 0.25 then 1 - k / 0.25 elseif k < 0.72 then 0 else (k - 0.72) / 0.28, r.t)
			local hop = math.abs(math.sin(k * math.pi * 3))
			r.body = at * CFrame.new(math.sin(k * 9) * 0.6, -0.9 + hop * 0.9, -1.4 - k) * CFrame.Angles(k * 9, 0.5, k * 4)
			r.pose = "curl"
			once(r, "slurp", k, 0.4, function()
				sound("bubble", { volume = 0.9, pitch = 0.65 })
			end)
		else
			once(r, "spit", s, out, function()
				hideRoom()
				r.gone = false
				local mouth = boxNow(r, "mouth")
				r.body = r.face + mouth
				sound("splash", { volume = 0.7, pitch = 1.15 })
				sound("bubble", { volume = 0.9 })
				burst(mouth + r.fwd * 2, FOAM, 20, 15, 1.3)
				SeaFx.puff(mouth + r.fwd * 2, FOAM[1], 14, 12)
				shake(r, 0.5, 0.25)
				word(r, "PTOOEY!")
			end)
			flyHome(r, (s - out) / (r.after - out), 4, Vector3.new(-2, 0, 0))
		end
	end,
}

STYLES.Claw = {
	word = "SNIP!", color = rgb(255, 206, 96), sound = "snip", aim = "claw", at = { "ClawR", "PinchR", "PalmR", "ClawL", "ArmR", "Body" }, back = 3, after = 0.95,
	hit = function(r: Run)
		burst(r.point, FOAM, 8, 10, 0.6)
	end,
	base = function(r: Run, u: number, s: number): CFrame
		if u < 0.24 then
			return r.baseHit * CFrame.new(0, 0, math.sin(u / 0.24 * math.pi) * 2.5) -- a step back for the second one
		elseif u < 0.5 then
			return r.baseHit * CFrame.Angles(math.sin(s * 34) * 0.05, math.sin(s * 34) * 0.12, 0)
		end
		return r.baseHit * CFrame.Angles(0.35 * math.sin(math.min((u - 0.5) / 0.2, 1) * math.pi), 0, 0)
	end,
	body = function(r: Run, u: number)
		if u < 0.5 then
			once(r, "snip2", u, 0.24, function()
				sound("snip", { volume = 0.9, pitch = 1.12 })
				shake(r, 0.4, 0.15)
				burst(r.point, FOAM, 6, 10, 0.6)
				word(r, "SNIP SNIP!")
			end)
			r.body = (r.face * CFrame.Angles(0, 0, math.sin(r.t * 38) * 0.18)) + boxNow(r, "claw")
			r.pose = if u < 0.24 then "splat" else "wrapped"
		else
			once(r, "flick", u, 0.5, function()
				sound("whoosh", { volume = 0.7, pitch = 1.2 })
				burst(r.body.Position, FOAM, 6, 12, 0.6)
			end)
			flyHome(r, (u - 0.5) / 0.5, 8, Vector3.new(0, 0, 3))
		end
	end,
}

local INKS = { rgb(38, 24, 62), rgb(64, 40, 98), rgb(96, 66, 140) }
STYLES.Tentacles = {
	word = "SQUEEZE!", color = rgb(200, 160, 255), sound = "gulp", aim = "near", at = { "Head", "Bell", "Eyeball", "Hull", "Skirt", "Body" }, back = 3, after = 1,
	hit = function(r: Run)
		burst(r.point, FOAM, 6, 9, 0.6)
	end,
	base = function(r: Run, u: number, s: number): CFrame
		return r.baseHit * CFrame.new(0, math.sin(math.min(u / 0.55, 1) * math.pi) * 1.2, 0) * CFrame.Angles(0, 0, math.sin(s * 14) * 0.08 * (1 - u))
	end,
	body = function(r: Run, u: number, s: number)
		if u < 0.55 then
			local up = smooth(u / 0.3) * 3.5
			r.body = (r.face * CFrame.Angles(0, s * 17, 0)) + (r.point + UP * up)
			r.pose = "wrapped"
			local spec = Mobs.spec(r.species)
			local tone = spec.c1 or INKS[3]
			local pale = tone:Lerp(WHITE, 0.45)
			local function paint(i: number): (Color3, Vector3)
				return if i % 3 == 0 then pale else tone, Vector3.new(0.95, 0.85, 1.25)
			end
			local coil = held(r, "coil", 14, paint)
			local tight = 3.2 - 1.6 * smooth(u / 0.12)
			for i, p in coil do
				local k = i / #coil
				local a = k * TAU * 2.2 + s * 9
				local pos = r.body.Position + Vector3.new(math.cos(a) * tight, (k - 0.5) * 3.4, math.sin(a) * tight)
				place(p, CFrame.lookAt(pos, pos + Vector3.new(-math.sin(a), 0.25, math.cos(a))))
			end
			-- the arm it hangs on
			local arm = held(r, "arm", 9, paint)
			local a, b = boxNow(r, "front"), r.body.Position - r.fwd * 1.5
			local bend = a:Lerp(b, 0.5) - UP * 3
			for i, p in arm do
				local k = i / (#arm + 1)
				local pos = a:Lerp(bend, k):Lerp(bend:Lerp(b, k), k)
				place(p, CFrame.lookAt(pos, pos + (bend - a):Lerp(b - bend, k) + UP * 0.01))
			end
		else
			once(r, "throw", u, 0.55, function()
				drop(r, "coil")
				drop(r, "arm")
				sound("splash", { volume = 0.5, pitch = 0.7 })
				sound("whoosh", { volume = 0.6, pitch = 0.8 })
				burst(r.body.Position - r.fwd * 2, INKS, 20, 9, 1.7, { life = 0.9, fall = 2, see = 0.15 })
				SeaFx.puff(r.body.Position - r.fwd * 2, INKS[2], 12, 8)
			end)
			flyHome(r, (u - 0.55) / 0.45, 5, Vector3.new(2, 1, 0))
		end
	end,
}

STYLES.Shock = {
	word = "ZAP!", color = rgb(255, 238, 110), sound = "zap", aim = "near", at = { "Head", "Base", "Body" }, back = 3, after = 0.95,
	hit = function(r: Run)
		burst(r.point, { r.extra.bolt or rgb(255, 236, 96), WHITE }, 6, 14, 0.45, { neon = true, life = 0.4, fall = 0 })
	end,
	base = function(r: Run, u: number, s: number): CFrame
		return if u < 0.5 then r.baseHit * CFrame.Angles(0, 0, math.sin(s * 60) * 0.05) else r.baseHit
	end,
	body = function(r: Run, u: number, s: number)
		if u < 0.5 then
			local j = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 0.35
			r.body = (r.face * CFrame.Angles(0, 0, math.sin(s * 70) * 0.07)) + (r.point + j)
			r.pose = "stiff"
			local tone = r.extra.bolt or rgb(255, 236, 96)
			local function paint(i: number): (Color3, Vector3, boolean)
				return if i % 3 == 0 then WHITE else tone, Vector3.one * 0.34, true
			end
			local bolt = held(r, "bolt", 8, paint)
			local coil = held(r, "coil", 14, paint)
			if r.t >= r.zigAt then
				r.zigAt = r.t + 0.06 -- a new drawing about 16 times a second
				zigzag(bolt, boxNow(r, "front"), r.point, 1.1)
				local n = #coil
				local function spot(i: number): Vector3
					local a = i / n * TAU * 2 + s * 5
					local out = 1.9 + (if i % 2 == 0 then 0.6 else 0)
					return r.point + Vector3.new(math.cos(a) * out, (i / n - 0.5) * 4.4, math.sin(a) * out)
				end
				for i, p in coil do
					local a, b = spot(i - 1), spot(i)
					p.Size = Vector3.new(0.3, 0.3, (b - a).Magnitude + 0.15)
					place(p, CFrame.lookAt(a:Lerp(b, 0.5), b))
				end
			end
		else
			once(r, "smoke", u, 0.5, function()
				drop(r, "bolt")
				drop(r, "coil")
				sound("bubble", { volume = 0.8, pitch = 0.75 })
				burst(r.body.Position + UP, { rgb(92, 92, 104), rgb(128, 128, 142), rgb(170, 170, 182) }, 14, 5, 1, { life = 0.9, fall = 10, see = 0.1 })
			end)
			flyHome(r, (u - 0.5) / 0.5, 1, Vector3.zero)
			r.pose = "dizzy"
			r.owed -= 1
			if r.owed <= 0 and u < 0.9 then
				r.owed = 5 -- every few frames another puff off your head
				cube(r.body.Position + UP * 2.2, UP * 3, 0.6, rgb(150, 150, 162), { life = 0.5, fall = 8, see = 0.15 })
			end
		end
	end,
}

STYLES.Ram = {
	word = "BONK!", color = rgb(255, 224, 110), sound = "bonk", aim = "front", at = { "Beak", "Snout", "Head", "Jaw", "Body" }, back = 11, after = 0.95,
	hit = function(r: Run)
		burst(r.point - r.fwd, { STAR[1], STAR[2], FOAM[1] }, 12, 15, 0.8)
	end,
	base = function(r: Run, u: number): CFrame
		-- bounces back a little off you
		return r.baseHit * CFrame.new(0, 0, 2.5 * smooth(u / 0.3)) * CFrame.Angles(0.12 * math.sin(math.min(u / 0.35, 1) * math.pi), 0, 0)
	end,
	body = function(r: Run, u: number)
		once(r, "fly", u, 0.07, function()
			sound("whoosh", { volume = 0.7, pitch = 0.95 })
		end)
		fling(r, u, r.fwd * 10 + UP * 3, Vector3.new(1, 0, 1))
		dizzyStars(r, u)
	end,
}

STYLES.Spin = {
	word = "WHAP!", color = rgb(130, 236, 255), sound = "bonk", aim = "tail", at = { "TailTip", "Tip", "Barb", "TailFin", "Tail", "Tail2", "Body" }, back = 1, after = 0.95,
	hit = function(r: Run)
		burst(r.point, FOAM, 14, 14, 0.8)
	end,
	base = function(r: Run, u: number): CFrame
		local k = math.min(u / 0.4, 1)
		if r.extra.whip then
			return r.baseHit * CFrame.Angles(0, math.sin(k * math.pi) * 0.5, 0)
		end
		return r.baseHit * CFrame.Angles(0, math.pi * (2 - (1 - k) * (1 - k)), 0) -- the other half, slowing down
	end,
	body = function(r: Run, u: number)
		once(r, "fly", u, 0.07, function()
			sound("whoosh", { volume = 0.8, pitch = 1.1 })
		end)
		fling(r, u, -r.right * 10 + UP * 2, Vector3.new(0, 3, 0)) -- flat, like a frisbee
		dizzyStars(r, u)
	end,
}

STYLES.Breath = {
	word = "FWOOSH!", color = rgb(255, 196, 96), sound = "whoosh", aim = "far", at = MOUTHS, back = 3, after = 1,
	hit = function(r: Run)
		sound("boom", { volume = 0.3, pitch = 1.35 })
		burst(r.point, BREATHS[r.extra.breath or "fire"], 5, 10, 0.8, { neon = true, fall = 3 })
	end,
	base = function(r: Run, u: number, s: number): CFrame
		return if u < 0.5 then r.baseHit * CFrame.Angles(math.sin(s * 40) * 0.03, math.sin(s * 9) * 0.06, 0) else r.baseHit
	end,
	body = function(r: Run, u: number, s: number, dt: number)
		local kind = r.extra.breath or "fire"
		local tones = BREATHS[kind]
		if u < 0.55 then
			local push = smooth(u / 0.5) * 3
			local at = r.point + r.fwd * push
			if kind == "frost" then
				r.body, r.pose = (r.face * CFrame.Angles(0, 0, math.sin(s * 55) * 0.05)) + at, "stiff"
				if u > 0.2 then
					-- a stepped block of ice with you in it
					local ice = held(r, "ice", 4, function(i)
						return tones[i % 2 + 2], if i <= 2 then Vector3.new(5.4, 5.6, 3) else Vector3.new(3.8, 6.8, 4), false, 0.55
					end)
					for i, p in ice do
						place(p, r.body * CFrame.new(0, if i % 2 == 0 then 0.3 else 0, 0) * CFrame.Angles(0, if i > 2 then 0.5 else 0, 0))
					end
				end
			else
				r.body, r.pose = (r.face * CFrame.Angles(0, s * 11, math.sin(s * 20) * 0.2)) + at, "flail"
			end
			-- the stream: blocks from the mouth to you
			if u < 0.42 then
				local mouth = boxNow(r, "mouth") - r.fwd * 0.5
				r.owed += dt * (if LOW then 18 else 42)
				while r.owed >= 1 do
					r.owed -= 1
					local to = at + Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 3
					cube(mouth, (to - mouth) * 4.2, 0.6 + math.random() * 0.8, tones[math.random(#tones)], { life = 0.34, neon = kind ~= "frost", fall = 0 })
				end
			end
		else
			once(r, "end", u, 0.55, function()
				drop(r, "ice")
				if kind == "frost" then
					sound("crack3", { volume = 0.6, pitch = 1.3 })
					burst(r.body.Position, tones, 16, 15, 0.9, { fall = -14 })
				elseif kind == "star" then
					sound("chime", { volume = 0.4, pitch = 1.2 })
					burst(r.body.Position, tones, 14, 13, 0.6, { neon = true, fall = 1 })
				else
					sound("bubble", { volume = 0.8, pitch = 0.8 })
					burst(r.body.Position, { rgb(92, 92, 104), rgb(128, 128, 142), tones[2] }, 14, 6, 0.9, { fall = 9 })
				end
			end)
			flyHome(r, (u - 0.55) / 0.45, 3, if kind == "frost" then Vector3.new(0, 0, 1) else Vector3.new(-1, 0, 0))
		end
	end,
}

---------------------------------------------------------------------------
-- Setting the scene
---------------------------------------------------------------------------
-- a camera spot at the side that sees both of you and is not in a rock, picked once at the start
-- lean = how far to the side the hitting box sits: the body is then on the other side, out of our way.
-- nil when everything around is rock: then the game's own camera stays.
local function pickShot(r: Run, params: RaycastParams, lean: number): any
	local cam = workspace.CurrentCamera :: Camera
	local size = viewport()
	local tall = math.tan(math.rad((cam:GetAttribute("BaseFov") or 70) :: number) / 2)
	local half = math.atan(math.min(tall, tall * size.X / size.Y)) -- the narrower way (phones held upright)
	local long, high = 14, 6
	if r.hold then
		long, high = r.hold.size.Z, r.hold.size.Y
	end
	local shown = math.clamp(long * 0.45, 5, 13) -- of a giant only the front fits
	local middle = r.point - r.fwd * shown * 0.42 - UP * 0.5
	local dist = math.clamp((shown * 0.5 + 3.5 + math.min(high, 20) * 0.12) / math.sin(half), 11, 40)
	local side = if (cam.CFrame.Position - r.point):Dot(r.right) >= 0 then 1 else -1
	local under = r.point.Y < Config.WATER_Y - 1
	local best, bestScore = nil, -math.huge
	for i, deg in if LOW then { 75, 110 } else { 75, 105, 50, 130 } do
		for _, s in { side, -side } do
			for _, lift in { 0.22, 0.6 } do
				local a = math.rad(deg)
				local dir = (r.fwd * math.cos(a) + r.right * s * math.sin(a) + UP * lift).Unit
				local want = middle + dir * dist
				if under then
					want = Vector3.new(want.X, math.min(want.Y, Config.WATER_Y - 1.2), want.Z)
				end
				local pos = clear(r.point, want, params, 0.7)
				local free01 = (pos - r.point).Magnitude / math.max((want - r.point).Magnitude, 0.1)
				local score = free01 * 3 - i * 0.12 - (if s == side then 0 else 0.25) - lift * 0.3 + math.clamp(lean * s * 0.15, -0.6, 0.6)
				if score > bestScore then
					best, bestScore = pos, score
				end
			end
		end
	end
	local pos = best :: Vector3
	return if (pos - r.point).Magnitude < 8 then nil else { pos = pos, look = middle }
end

local function hideCharacter(r: Run)
	for d in r.hidden do
		if (d :: any).LocalTransparencyModifier ~= 1 then
			(d :: any).LocalTransparencyModifier = 1
		end
	end
end

-- the push away from the guardian, once you are back in your seat
local function knock(r: Run)
	local away = r.fwd
	local root = r.root
	local boat = r.boat
	if not boat then
		if r.humanoid.Health > 0 and not r.humanoid.SeatPart then
			r.humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
			task.defer(function()
				root.AssemblyLinearVelocity = away * 42 + Vector3.new(0, 30, 0)
			end)
		end
		return
	end
	if r.calm or not r.humanoid.SeatPart or not r.humanoid.SeatPart:IsDescendantOf(boat.Parent) then
		return
	end
	-- boats: a short shove, always slower than the boat may go by itself
	local cap = ((player:GetAttribute("WalkSpeed") or 16) :: number) * ((player:GetAttribute("BoatMult") or 1) :: number)
	local speed = math.min(cap * 0.9, 34)
	local to = root.Position + away * 14
	if math.abs(to.X) > Config.MAP_HALF_WIDTH or workspace:Spherecast(root.Position, 3, away * 14, castParams()) then
		return -- no room behind you
	end
	local t0 = os.clock()
	local conn: RBXScriptConnection
	conn = RunService.PreSimulation:Connect(function()
		local k = (os.clock() - t0) / 0.35
		local lv = boat:FindFirstChild("Drive")
		if k >= 1 or run or not lv or not lv:IsA("LinearVelocity") or not boat:IsDescendantOf(workspace) then
			conn:Disconnect()
			return
		end
		lv.VectorVelocity = away * speed * (1 - k) + Vector3.new(0, lv.VectorVelocity.Y, 0)
	end)
end

local function finish(r: Run, hard: boolean)
	if r.done then
		return
	end
	r.done, r.broken = true, hard
	if run == r then
		run = nil -- (the camera loop below takes our shot off and unbinds itself)
	end
	local function safely(fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			warn("[MobAttack] clean-up:", err)
		end
	end
	safely(function()
		if r.conn then
			r.conn:Disconnect()
		end
	end)
	safely(function()
		for d, was in r.hidden do
			(d :: any).LocalTransparencyModifier = was
		end
	end)
	safely(function()
		if r.double then
			r.double.model:Destroy()
		end
	end)
	safely(hideRoom)
	safely(function()
		for name in r.held do
			drop(r, name)
		end
	end)
	safely(function()
		if r.hold then
			r.hold.release()
		end
	end)
	safely(function()
		if r.egg and (hard or not r.egg.from) then
			endEgg(r.egg)
		end
		if hard then
			hideWord()
		end
	end)
	if not hard then
		safely(function()
			knock(r)
		end)
	end
end

-- anything that should end it at once: death, respawn, teleport, a cutscene, a hatch, a mini-game
local function interrupted(r: Run): boolean
	if player.Character ~= r.character or not r.root:IsDescendantOf(workspace) or r.humanoid.Health <= 0 then
		return true
	end
	if player:GetAttribute("InTitle") or player:GetAttribute("InMiniGame") ~= nil or player:GetAttribute("Arriving") then
		return true
	end
	if (r.root.Position - r.start).Magnitude > (if r.calm then 400 else 45) then -- (in calm mode you sail on)
		return true
	end
	local roll, catch = SeaFx.module("Roll"), SeaFx.module("CatchStage")
	if (roll and roll.isOpen and roll.isOpen()) or (catch and catch.isActive and catch.isActive()) then
		return true
	end
	local cam = workspace.CurrentCamera
	return not r.calm and (not cam or cam.CameraType ~= Enum.CameraType.Custom)
end

---------------------------------------------------------------------------
-- Every frame
---------------------------------------------------------------------------
local function strike(r: Run)
	local style = r.style
	sound(style.sound, { volume = 0.95, pitchVary = 0.04 })
	sound("caught", { volume = 0.45 })
	word(r, r.extra.word or style.word)
	if not r.calm then
		shake(r, 0.75, 0.3)
		style.hit(r)
	end
	local e = r.egg
	if e then
		local from = if r.calm then r.root.Position + UP * 3 else r.body.Position + UP
		-- towards the camera's half of the picture, so you can follow it
		local side = if r.shot and (r.shot.pos - r.point):Dot(r.right) < 0 then -r.right else r.right
		launchEgg(e, from, r.eggTo or from + r.fwd * 5 - UP * 11, side, if r.short then 1 else 1.35)
	end
end

local function advance(r: Run, dt: number)
	local d = dt
	if r.freeze > 0 then
		r.freeze -= dt
		d = 0
	end
	r.t += dt
	r.s += d
	if not r.struck and r.s >= 0 then
		r.s = 0
	end
	local before = not r.struck
	local u = if before then 1 + r.s / r.windup else r.s / r.after
	local style = r.style

	-- the guardian
	if r.hold and not r.hold.alive() then
		r.hold = nil -- its model is gone: carry on without it
	end
	local turned = CFrame.identity
	if before then
		if style.aim == "tail" then
			turned = CFrame.Angles(0, (if r.extra.whip then TAU else math.pi) * u * u, 0) -- half a turn, faster and faster
		end
		r.base = if u < 0.5 then r.base0:Lerp(r.baseBack * turned, smooth(u / 0.5)) else (r.baseBack:Lerp(r.baseHit, ((u - 0.5) / 0.5) ^ 2)) * turned
	else
		r.base = style.base(r, u, r.s)
		if r.hold and u > 0.62 and r.view ~= "inside" then
			r.base = r.base:Lerp(r.hold.home(), smooth((u - 0.62) / 0.38))
		end
	end
	if r.hold then
		r.hold.step(r.base, d * (if before then r.clipHit / r.windup elseif r.short then 1.5 else 1))
	end

	-- you
	if not r.calm then
		if before then
			local k = math.clamp(u / 0.6, 0, 1)
			local e = 1 - (1 - k) ^ 3
			local seat = r.root.CFrame
			r.body = seat.Rotation:Lerp(r.face, e) + seat.Position:Lerp(r.point, e)
			r.pose, r.loose = "scared", e
			once(r, "pop", u, 0.05, function()
				sound("bubble", { volume = 0.7 })
				burst(seat.Position + UP * 2, FOAM, 8, 8, 0.6)
			end)
			once(r, "swish", u, 0.5, function()
				sound("whoosh", { volume = 0.55, pitch = 0.75 })
			end)
		else
			r.loose = 1
			style.body(r, u, r.s, d)
		end
		if r.double then
			poseDouble(r.double, if r.gone then PARK else r.body, poseOf(r.pose, r.t), r.loose, dt)
			hideCharacter(r)
		end
		if r.egg and not r.egg.from then
			moveEgg(r.egg, r.body * CFrame.new(0, 0.3, -1.7))
		end
	end
	if #moveParts > 0 then
		workspace:BulkMoveTo(moveParts, moveCfs, Enum.BulkMoveMode.FireCFrameChanged)
		table.clear(moveParts)
		table.clear(moveCfs)
	end

	if before and r.s >= 0 then
		r.struck = true
		r.freeze = if r.calm then 0 elseif r.short then 0.04 else 0.07
		strike(r)
	end
end

-- the camera: our shot over the game's own, taken off again at the start of the next frame
local BIND_UNDO, BIND_FRAME = "MobAttackUndo", "MobAttackFrame"
local bound = false
local shownCam: Camera? = nil
local shownCF, plainCF = CFrame.identity, CFrame.identity
local shownFov: number? = nil
local plainFov = 70

local function undoCamera()
	local cam = shownCam
	shownCam = nil
	if cam then
		if cam.CFrame:FuzzyEq(shownCF, 1e-4) then
			cam.CFrame = plainCF
		end
		if shownFov and math.abs(cam.FieldOfView - shownFov) < 0.01 then
			cam.FieldOfView = plainFov
		end
		shownFov = nil
	end
	if not run and bound then
		bound = false
		RunService:UnbindFromRenderStep(BIND_UNDO)
		RunService:UnbindFromRenderStep(BIND_FRAME)
	end
end

local function applyCamera(r: Run, dt: number)
	local cam = workspace.CurrentCamera
	if not cam or not r.shot then
		return
	end
	local want: CFrame
	local fov: number? = nil
	if r.view == "inside" then
		local at = CFrame.lookAt(r.point, r.point + r.fwd)
		want = at * CFrame.new(math.sin(r.t * 13) * 0.12, 0.7, 4.8) * CFrame.Angles(-0.1, 0, math.sin(r.t * 11) * 0.04)
		fov = 82
	else
		local shot = if r.view == "behind" and r.behind then r.behind else r.shot
		-- the look follows you a bit when you fly off
		local size = viewport()
		local follow = if r.gone or not r.struck then 0.1 elseif size.X < size.Y then 0.6 else 0.35 -- (upright phones see less to the sides)
		r.follow += (follow - r.follow) * math.min(1, dt * 12)
		local look = shot.look:Lerp(r.body.Position, r.follow)
		local near = math.clamp(r.t / (r.windup + r.after), 0, 1) * 0.08
		want = CFrame.lookAt(shot.pos:Lerp(look, near), look)
	end
	local swing = if r.short then 0.17 else 0.24
	local left = r.after - r.s
	local w = math.min(smooth(r.t / swing), smooth(left / (swing + 0.06)))
	plainCF, plainFov = cam.CFrame, cam.FieldOfView
	shownCF = plainCF:Lerp(want, w)
	cam.CFrame = shownCF
	shownCF = cam.CFrame
	if fov then
		cam.FieldOfView = fov
		shownFov = cam.FieldOfView
	end
	shownCam = cam
end

local function frame(dt: number)
	local r = run
	if not r then
		return
	end
	local ok, err = pcall(function()
		if interrupted(r) or os.clock() > r.deadline then
			finish(r, true)
			return
		end
		advance(r, math.min(dt, 0.1))
		if r.s >= r.after then
			finish(r, false)
		elseif not r.calm then
			applyCamera(r, math.min(dt, 0.1))
		end
	end)
	if not ok then
		warn("[MobAttack]", r.species, err)
		table.clear(moveParts)
		table.clear(moveCfs)
		finish(r, true)
	end
end

---------------------------------------------------------------------------
-- Starting one
---------------------------------------------------------------------------
local lastAt = -math.huge
local lent: any = nil -- a borrowed guardian that no run looks after yet

local function begin(info: any): Run?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local cam = workspace.CurrentCamera
	if not character or not humanoid or not cam or not root or not root:IsA("BasePart") or humanoid.Health <= 0 then
		return nil
	end
	local now = os.clock()
	local short = if info.short ~= nil then info.short == true else now - lastAt < AGAIN
	lastAt = now
	local calm = Impact.calm() or cam.CameraType ~= Enum.CameraType.Custom
	local part = if typeof(info.guardian) == "Instance" and info.guardian:IsA("BasePart") then info.guardian else nil
	local species: string = if type(info.species) == "string" then info.species elseif part then tostring(part:GetAttribute("Species") or "") else ""

	-- borrow the guardian; without one you still get knocked over
	local hold: any = nil
	if info.copy then
		hold = Guardians.copy(species, CFrame.lookAt(info.from, root.Position))
	elseif part then
		hold = Guardians.hold(part)
	end
	lent = hold
	local style = STYLES[if hold then STYLE_OF[species] or "Bite" else "Ram"]
	local extra = EXTRA[species] or {}
	if not hold then
		extra, short = {}, true
	end

	-- directions
	local from = if hold then hold.start.Position elseif typeof(info.from) == "Vector3" then info.from else root.Position - root.CFrame.LookVector * 8
	local flat = (root.Position - from) * Vector3.new(1, 0, 1)
	if flat.Magnitude < 1 then
		local look = if hold then hold.start.LookVector else root.CFrame.LookVector
		flat = look * Vector3.new(1, 0, 1)
	end
	local fwd = if flat.Magnitude > 0.05 then flat.Unit else -Vector3.zAxis
	local right = fwd:Cross(UP)
	local params = castParams()

	-- where the hit lands: over your boat (you pop out of the hatch), under the surface, under any roof
	local seat = humanoid.SeatPart
	local boatModel = seat and seat:FindFirstAncestorOfClass("Model")
	local boat = boatModel and boatModel.PrimaryPart
	local lift = (if boat then 5.5 else 1.5) + (style.rise or 0)
	local point = clear(root.Position, root.Position + UP * (lift + 2.5), params, 1) - UP * 2.5
	if root.Position.Y < Config.WATER_Y then
		point = Vector3.new(point.X, math.min(point.Y, Config.WATER_Y - 2), point.Z)
	end
	point = Vector3.new(point.X, math.max(point.Y, root.Position.Y + 1), point.Z)

	-- the pose in which its jaw (claw, horn...) is exactly there when the clip hits
	local aimBox: string? = nil
	local spot = Vector3.new(0, 3, -6)
	local aim: string = if extra.whip then "front" else style.aim
	local clipHit = 0.5
	if hold then
		spot = Vector3.new(0, hold.half, -hold.size.Z / 2 - 0.5)
		local mob = hold.mob
		local boxes = mob and mob:probe("Attack", mob.hitTime("Attack") or 0.5)
		if mob and boxes then
			clipHit = mob.hitTime("Attack") or 0.5
			for _, list in { extra.at or {}, style.at } do
				for _, name in list do
					if not aimBox and boxes[name] then
						aimBox = name
						spot = aimSpot(aim, boxes[name].cf, boxes[name].size, extra.out)
					end
				end
			end
		end
	end
	if aim == "tail" then
		-- (it stands turned round at the hit: tail towards you, not further off than looks good)
		spot = Vector3.new(0, spot.Y, -math.clamp(math.abs(spot.Z), 5, 14))
	end
	local rot = CFrame.lookAt(Vector3.zero, fwd)
	local at = point - rot * spot
	if hold then
		-- its belly stays out of the sea floor: both of you go up together
		local top = Vector3.new(at.X, math.max(at.Y, point.Y) + 1, at.Z)
		local floor = workspace:Raycast(top, -UP * 60, params)
		if floor and floor.Position.Y + 0.3 > at.Y then
			-- (not into a roof, and not out of the water: rather a bit of belly in the sand)
			local up = math.min(floor.Position.Y + 0.3 - at.Y, 7)
			up = math.min(up, clear(point, point + UP * (up + 2.5), params, 1).Y - 2.5 - point.Y)
			if root.Position.Y < Config.WATER_Y then
				up = math.min(up, Config.WATER_Y - 2 - point.Y)
			end
			up = math.max(up, 0)
			at += UP * up
			point += UP * up
		end
	end
	local baseHit = rot + at
	local windup = if short then 0.25 else 0.48

	local r: Run = {
		style = style, species = species, extra = extra, hold = hold, calm = calm, short = short,
		character = character, humanoid = humanoid, root = root, start = root.Position,
		boat = boat, steer = if boat then boat.CFrame.Rotation else CFrame.identity,
		double = nil, hidden = {}, egg = nil, eggTo = if typeof(info.drop) == "Vector3" then info.drop else nil,
		fwd = fwd, right = right, face = CFrame.lookAt(Vector3.zero, -fwd), point = point,
		base0 = if hold then hold.start else baseHit, baseBack = baseHit * CFrame.new(0, 0.6, style.back * (if short then 0.6 else 1)), baseHit = baseHit, base = baseHit,
		aimBox = aimBox, clipHit = clipHit, windup = windup, after = if short then 0.52 else style.after,
		s = -windup, t = 0, freeze = 0, struck = false, done = false, broken = false, deadline = now + 3,
		body = root.CFrame, from = nil, flung = nil, pose = "scared", loose = 0, gone = false,
		shot = nil, behind = nil, view = "side", follow = 0.1, once = {}, held = {}, zigAt = 0, owed = 0, conn = nil,
	}
	run, lent = r, nil -- from here on `finish` can clean up whatever is there
	r.egg = newEgg(info)
	if hold and hold.mob then
		hold.mob:playOnce("Attack", "Swim")
	end
	if not calm then
		r.shot = pickShot(r, params, spot.X)
		if not r.shot and not short then
			short = true -- no room for the camera: the quick version, which never goes inside the mouth
			r.short, r.after = true, 0.52
		end
		if style.behind and not short then
			local want = point + fwd * 8.5 + right * 1.8 + UP * 2
			local pos = clear(point, want, params, 0.6)
			if (pos - point).Magnitude > 6 then
				r.behind = { pos = pos, look = point - fwd * 4 }
				r.view = "behind"
			end
		end
		r.double = makeDouble(character)
		if r.double then
			for _, d in character:GetDescendants() do
				if (d:IsA("BasePart") or d:IsA("Decal")) and not d:FindFirstAncestor("Followers") then
					r.hidden[d] = d.LocalTransparencyModifier
				end
			end
		end
		if boat then
			-- the boat waits: client/Boats writes these two every frame, so letting go is all it takes
			local hull = boat :: BasePart
			r.conn = RunService.PreSimulation:Connect(function()
				if os.clock() > r.deadline + 0.2 then
					finish(r, true) -- the picture stopped (window minimised): never keep the boat
					return
				end
				local lv, ao = hull:FindFirstChild("Drive"), hull:FindFirstChild("Steer")
				if lv and lv:IsA("LinearVelocity") then
					lv.VectorVelocity = Vector3.zero
				end
				if ao and ao:IsA("AlignOrientation") then
					local rock = if r.struck then math.exp(-3 * r.s) * 0.22 else 0.03
					ao.CFrame = r.steer * CFrame.Angles(math.sin(r.t * 17) * rock, 0, math.cos(r.t * 15) * rock)
				end
			end)
		end
	end
	return r
end

-- Plays the attack and returns when it is over. info = { from, guardian, species, egg = { rarity, variant,
-- world }, drop, dropId } as the server sends it; for tests also copy = true and short = true / false.
-- False when there was nothing to show or it was cut short (you died, were moved, an egg is hatching).
function MobAttack.play(info: any): boolean
	if run then
		finish(run, true)
	end
	local roll, catch = SeaFx.module("Roll"), SeaFx.module("CatchStage")
	if (roll and roll.isOpen and roll.isOpen()) or (catch and catch.isActive and catch.isActive()) then
		return false -- an egg is hatching over the whole screen
	end
	local ok, r = pcall(begin, info)
	if not ok then
		warn("[MobAttack] could not start:", r)
		if lent then
			pcall(lent.release)
			lent = nil
		end
		if run then
			finish(run, true)
		end
		return true
	end
	if not r then
		return false
	end
	if not bound then
		bound = true
		-- after Impact has taken its shake off, and after the camera scripts and SeaFx's boat camera
		RunService:BindToRenderStep(BIND_UNDO, Enum.RenderPriority.First.Value + 1, undoCamera)
		RunService:BindToRenderStep(BIND_FRAME, Enum.RenderPriority.Camera.Value + 6, frame)
	end
	while run == r do
		RunService.Heartbeat:Wait()
		if os.clock() > r.deadline + 0.5 then
			finish(r, true)
		end
	end
	return not r.broken
end

function MobAttack.isActive(): boolean
	return run ~= nil
end

function MobAttack.stop()
	if run then
		finish(run, true)
	end
end

return MobAttack
