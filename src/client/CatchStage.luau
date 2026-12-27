-- The catch stage: a round stone jetty in the sea off the home beach where a new fish is shown in the
-- real world. client/SizeUp (hold it up, watch it grow) and client/RareCatch (the cutscene for the
-- really rare ones) act on it; client/Roll opens and closes it. Only this player sees any of it.
--
-- The camera stands on the sea side (smaller z) and looks inland (+z): pier, arch, square, bases. Your
-- real character stays where it is, held still and out of sight. A copy of it does the acting; its
-- joints are worked out here, without physics, so it can hold any pose at any speed.
--
--   CatchStage.canOpen()             is this a good moment? (on foot in the home world, no other scene)
--   CatchStage.prepare(data)         start building behind the egg show, a bit each frame
--   CatchStage.ready(data, seconds)  wait for that; false = it did not work out
--   CatchStage.discard()             throw a prepared build away
--   CatchStage.open(data, opts)      take the screen. nil when it cannot. opts: color (the cover starts
--                                    closed in this colour), onLive (called once the cover is up)
--
-- The Show it returns (positions are in the world, y up):
--   data, calm, low, skipped, closed, taps (how often the screen was tapped)
--   center   middle of the ring at water level, its -Z = the camera side (world -Z)
--   top      height of the ring's stone, spot = where the player stands (feet, looking at the camera)
--   folder, gui, text (1040 x 640, fitted to the screen), cover, skipButton
--   shoot(fn(t, dt) -> CFrame, fov?, fov?)   the camera, every frame until the next shoot
--   tick(fn(dt)) -> stop()                   runs each frame, before the camera is placed
--   wait(seconds) -> false when the player skipped or the stage is gone
--   fade(color, transparency, seconds), bars(on), close()
--   ring     { model, radius, top, marks (60, mark 1 at world +Z, clockwise seen from above), light(i, color?), dark() }
--   actor    { model, pose(name, seconds?), place(feet CFrame, -Z = where it looks), hands(), hide(), strain 0..1 }
--            poses: "stand" "reel" "shock" "hold" "brace" (knees bent under a weight)
--   fish     { model, parts, kind, length, setLength(studs), place(middle CFrame, -Z = nose; speed, turn),
--              hide(), eye(), side(), measure(rotation) }
--   grey(amount, seconds), tint(color?, amount, seconds), sky(phase, seconds), jolt(degrees, seconds)
--   splash(pos, size, frozen?) -> { release(), destroy() }     a crown of water cubes and flying drops
--   geyser(pos, height, width, seconds) -> { set(height), stop(), destroy() }   a pixel water column
--   pulse({ color, pos?, from, to, seconds, height?, width? }) a ring racing out
--   colors   { main, hot, cool, dark, pale }: glowing tones made from the fish's own colours
--   lights(key?, rim?, face?, seconds?)   the lamps that follow the fish and you, 1 = normal, 0 = off
--   pace     how fast water and the fish's swimming run (1; under 1 = slow motion)
--   later(fn) run fn when the stage closes
--   tidy()   stop every tick and effect a scene left behind
--
-- Light: the evening sun and the moon stand low behind the camera and are strongly coloured, which made
-- every fish flat and a golden one green. So while the stage is open the world's light is dimmer and
-- nearly neutral (newDaylight), and a warm key lamp, a coloured rim and a soft lamp on you do the rest.
-- CatchStage.tone(color) turns any colour into one that still looks like a colour on neon.
local ContextActionService = game:GetService("ContextActionService")
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local FishSkins = require(Shared.FishSkins)
local Look = require(Shared.Look)
local Animator = require(script.Parent.Animator)
local Impact = require(script.Parent.Impact)
local Music = require(script.Parent.Music)
local Sky = require(script.Parent.Sky)
local Title = require(script.Parent.Title)
local Ui = require(script.Parent.Ui)

local CatchStage = {}

export type Splash = { release: () -> (), destroy: () -> () }
export type Ring = { model: Model, radius: number, top: number, marks: { BasePart }, light: (number, Color3?) -> (), dark: () -> () }
export type Actor = {
	model: Model,
	pose: (string, number?) -> (),
	place: (CFrame) -> (),
	hands: () -> Vector3,
	hide: () -> (),
	strain: number,
	step: (number) -> (),
	source: Model,
	at: CFrame,
}
export type Shape = { low: number, high: number, left: number, right: number, near: number, belly: number }
export type Fish = {
	model: Model,
	parts: { BasePart },
	kind: string,
	length: number,
	size: Vector3,
	setLength: (number) -> (),
	place: (CFrame, number?, number?) -> (),
	hide: () -> (),
	eye: () -> Vector3,
	side: () -> Vector3,
	measure: (CFrame) -> Shape,
	destroy: () -> (),
	at: CFrame,
	shown: boolean,
	pace: number,
}
export type Show = { [string]: any }

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local LOW = Look.isLowEnd()

local rgb = Color3.fromRGB
local V = Vector3.new
local WHITE = Color3.new(1, 1, 1)
local NEON = Enum.Material.Neon
local SMOOTH = Enum.Material.SmoothPlastic

local MIDDLE = V(0, Config.WATER_Y, -62)
local RADIUS, WIDE, TOP = 24, 8, 2.2 -- the ring: middle of the walkway, its width, height of the stone
local OUTER = RADIUS + WIDE / 2
local MARKS = 60
local SEA = 0.62 -- nothing see-through or low may go under this: the sea is glass at 0.4
local AWAY = CFrame.new(0, -260, -62) -- where resting bits wait (over the kill height, far under the sea floor)
local NIGHT = rgb(10, 22, 46)
local PLAIN = 0.12 -- how much colour the stage takes out of the picture
local UP = Vector3.yAxis

-- the lamps: how bright at night (by day a bit less, the sun helps)
local KEY, RIM, FACE = 1.25, 0.9, 1
local KEY_COLOR, FACE_COLOR = rgb(255, 240, 220), rgb(255, 236, 214)

local STEP = "CatchStageCamera"
local KEYS = "CatchStageKeys"

local active = false

local function tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local t = TweenService:Create(inst, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), goal)
	t:Play()
	return t
end

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function piece(parent: Instance?, props: { [string]: any }): BasePart
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Material = SMOOTH
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	for k, v in props do
		(p :: any)[k] = v
	end
	p.Parent = parent
	return p
end

local function move(parts: { BasePart }, cfs: { CFrame })
	if #parts > 0 then
		workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

---------------------------------------------------------------------------
-- Colours
---------------------------------------------------------------------------
-- Neon draws 1.6 times brighter than its colour, so a full colour turns garish there. This keeps the hue
-- and makes it a bit deep; pale colours stay pale.
function CatchStage.tone(c: Color3): Color3
	local h, s, v = c:ToHSV()
	local strong = math.clamp(s / 0.5, 0, 1)
	return Color3.fromHSV(h, math.min(s, 0.7), math.clamp(v, 0.52 - 0.16 * strong, 0.74 - 0.18 * strong))
end
local tone = CatchStage.tone

export type Palette = { main: Color3, hot: Color3, cool: Color3, dark: Color3, pale: Color3 }

-- three tones that belong together, out of the fish's own colours
function CatchStage.palette(spec: any, rare: Color3): Palette
	local picked: { Color3 } = {}
	local function pick(list: { Color3 }): Color3?
		for _, c in list do
			local h, s, v = c:ToHSV()
			local fresh = s >= 0.24 and v >= 0.25
			for _, other in picked do
				local d = math.abs(other:ToHSV() - h)
				fresh = fresh and math.min(d, 1 - d) > 0.05
			end
			if fresh then
				table.insert(picked, c)
				return c
			end
		end
		return nil
	end
	local main = pick({ spec.c2, spec.c1, spec.c3 }) or rare
	if #picked == 0 then
		table.insert(picked, main)
	end
	local h, s, v = main:ToHSV()
	local hot = pick({ spec.c3, spec.c1, spec.c2 }) or Color3.fromHSV((h + 0.07) % 1, s * 0.8, math.min(1, v * 1.15))
	local cool = pick({ spec.c1, spec.c3 }) or Color3.fromHSV((h - 0.06) % 1, s, v * 0.7)
	local coolHue = cool:ToHSV()
	return {
		main = tone(main),
		hot = tone(hot),
		cool = tone(cool),
		dark = Color3.fromHSV(coolHue, 0.55, 0.13),
		pale = rgb(184, 176, 160):Lerp(tone(main), 0.22),
	}
end

---------------------------------------------------------------------------
-- The ring. Built once, a few parts a frame, and kept for the next show.
---------------------------------------------------------------------------
type RingKit = { model: Model, marks: { BasePart } }
local ringKit: RingKit? = nil

-- a place on the ring: turn 0 = world +Z, growing clockwise as seen from above (with +Z up)
local function around(turn: number, r: number, y: number): CFrame
	local a = turn * math.pi * 2
	return CFrame.lookAt(V(MIDDLE.X - math.sin(a) * r, y, MIDDLE.Z + math.cos(a) * r), V(MIDDLE.X, y, MIDDLE.Z))
end

local function buildRing(breathe: () -> ()): RingKit
	local known = ringKit
	if known then
		return known
	end
	local model = Instance.new("Model")
	model.Name = "CatchRing"
	local made = 0
	local function put(props: { [string]: any })
		piece(model, props)
		made += 1
		if made % 12 == 0 then
			breathe()
		end
	end
	-- stepped blocks in three tones of stone (158 parts with the marks)
	local stones = { rgb(198, 184, 168), rgb(178, 164, 152), rgb(214, 202, 186) }
	local deep = { rgb(132, 122, 122), rgb(114, 108, 114), rgb(148, 136, 132) }
	local n = 24
	local chord = 2 * math.tan(math.pi / n)
	for i = 1, n do
		local turn = (i - 0.5) / n
		-- every other stone a hair higher, so their overlapping ends never flicker
		local lift = (i % 2) * 0.05
		put({ Name = "Stone", Color = stones[i * 5 % 7 % 3 + 1], Size = V(OUTER * chord, 2.5, WIDE), CFrame = around(turn, RADIUS, TOP - 1.25 - 0.05 + lift), CastShadow = not LOW })
		-- a step outside, high and low by turns
		local step = if i % 2 == 0 then 0.55 else 1.15
		put({ Name = "Step", Color = deep[i * 3 % 5 % 3 + 1], Size = V((OUTER + 1) * chord * 0.94, 2, 2.2), CFrame = around(turn, OUTER + 0.7, TOP - 1 - step) })
		if i % 2 == 0 then
			put({ Name = "InnerStep", Color = deep[i % 3 + 1], Size = V((RADIUS - WIDE / 2) * chord * 0.8, 1.6, 1.4), CFrame = around(turn, RADIUS - WIDE / 2 - 0.3, TOP - 0.8 - 0.7) })
		end
	end
	-- lanterns on the outer edge (none behind or in front of the player)
	for i = 1, 6 do
		local at = around((i - 0.5) / 6, OUTER - 0.7, TOP)
		put({ Name = "Foot", Color = deep[2], Size = V(1.7, 0.9, 1.7), CFrame = at * CFrame.new(0, 0.45, 0) })
		put({ Name = "Post", Color = rgb(108, 78, 62), Size = V(0.7, 1.7, 0.7), CFrame = at * CFrame.new(0, 1.7, 0) })
		put({ Name = "Lantern", Color = rgb(158, 116, 70), Material = NEON, Size = V(1.1, 1.1, 1.1), CFrame = at * CFrame.new(0, 3.05, 0) })
		put({ Name = "Cap", Color = deep[2], Size = V(1.6, 0.4, 1.6), CFrame = at * CFrame.new(0, 3.8, 0) })
	end
	-- corals and shells of a few cubes on the step
	local coral = { rgb(222, 118, 112), rgb(238, 156, 136), rgb(196, 92, 104) }
	for i, turn in { 0.145, 0.355, 0.645, 0.855 } do
		local at = around(turn, OUTER + 0.9, TOP - 0.6)
		put({ Name = "Coral", Color = coral[i % 3 + 1], Size = V(0.8, 2.2, 0.8), CFrame = at * CFrame.new(0, 0.5, 0) })
		put({ Name = "Coral", Color = coral[(i + 1) % 3 + 1], Size = V(1.9, 0.6, 0.6), CFrame = at * CFrame.new(0.35, 0.7, 0) })
		put({ Name = "Coral", Color = coral[(i + 1) % 3 + 1], Size = V(0.6, 0.9, 0.6), CFrame = at * CFrame.new(1.1, 1.3, 0) })
	end
	for _, turn in { 0.21, 0.79 } do
		put({ Name = "Shell", Color = rgb(240, 224, 206), Size = V(1.2, 0.5, 0.9), CFrame = around(turn, OUTER - 1, TOP + 0.24) * CFrame.Angles(0, 0.5, 0) })
	end
	breathe()
	-- the marks: a long bar every five, small beads between
	local marks = {}
	for i = 1, MARKS do
		local bar = (i - 1) % 5 == 0
		marks[i] = piece(model, { Name = "Mark", Color = WHITE, Material = NEON, Transparency = 1, Size = if bar then V(0.8, 0.22, 4.3) else V(0.95, 0.2, 1.5), CFrame = around((i - 1) / MARKS, RADIUS, TOP + 0.06) })
		if i % 15 == 0 then
			breathe()
		end
	end
	local kit = { model = model, marks = marks }
	ringKit = kit
	return kit
end

---------------------------------------------------------------------------
-- The actor: a copy of your character, posed by working its joints out by hand
---------------------------------------------------------------------------
-- Turns in degrees, in the frame of the part a limb hangs on (x: forward / up for arms, forward for legs;
-- z: + swings towards your own right, seen from behind). R15 names; R6 takes the matching big limb.
type Pose = { [string]: Vector3 }
local POSES: { [string]: Pose } = {
	stand = {
		RightUpperArm = V(4, 0, 9), LeftUpperArm = V(-4, 0, -9), RightLowerArm = V(14, 0, 0), LeftLowerArm = V(14, 0, 0),
		RightUpperLeg = V(0, 0, 4), LeftUpperLeg = V(0, 0, -4),
	},
	reel = { -- leaning back, both hands on the line
		LowerTorso = V(9, 0, 0), UpperTorso = V(10, -8, 0), Head = V(-10, 6, 0),
		RightUpperArm = V(76, 16, 0), RightLowerArm = V(34, 0, 0), LeftUpperArm = V(84, -24, 0), LeftLowerArm = V(14, 0, 0),
		RightUpperLeg = V(34, 0, 7), RightLowerLeg = V(-30, 0, 0), LeftUpperLeg = V(-12, 0, -7), LeftLowerLeg = V(-34, 0, 0), LeftFoot = V(26, 0, 0),
	},
	shock = { -- thrown back, arms flung out
		LowerTorso = V(6, 0, 0), UpperTorso = V(14, 0, 0), Head = V(14, 0, 0),
		RightUpperArm = V(10, 0, 112), RightLowerArm = V(24, 0, 0), LeftUpperArm = V(10, 0, -112), LeftLowerArm = V(24, 0, 0),
		RightUpperLeg = V(26, 0, 9), RightLowerLeg = V(-34, 0, 0), LeftUpperLeg = V(-6, 0, -9), LeftLowerLeg = V(-14, 0, 0),
	},
	hold = { -- both arms up, looking at it
		UpperTorso = V(5, 0, 0), Head = V(22, 0, 0),
		RightUpperArm = V(173, 0, -11), RightLowerArm = V(12, 0, 0), RightHand = V(-24, 0, 0),
		LeftUpperArm = V(173, 0, 11), LeftLowerArm = V(12, 0, 0), LeftHand = V(-24, 0, 0),
		RightUpperLeg = V(4, 0, 7), RightLowerLeg = V(-6, 0, 0), LeftUpperLeg = V(4, 0, -7), LeftLowerLeg = V(-6, 0, 0),
	},
	brace = { -- the weight comes down: knees and elbows give
		UpperTorso = V(-6, 0, 0), Head = V(12, 0, 0),
		RightUpperArm = V(150, 0, -30), RightLowerArm = V(44, 0, 0), RightHand = V(-30, 0, 0),
		LeftUpperArm = V(150, 0, 30), LeftLowerArm = V(44, 0, 0), LeftHand = V(-30, 0, 0),
		RightUpperLeg = V(46, 0, 14), RightLowerLeg = V(-84, 0, 0), RightFoot = V(38, 0, 0),
		LeftUpperLeg = V(46, 0, -14), LeftLowerLeg = V(-84, 0, 0), LeftFoot = V(38, 0, 0),
	},
}
local STRAIN = { reel = 0.7, hold = 0.15, brace = 0.5 } -- how much each pose trembles by itself

-- what an R6 limb does with an R15 pose: { share of the pose of that part }
local R6_FROM: { [string]: { { any } } } = {
	Torso = { { "LowerTorso", 1 }, { "UpperTorso", 0.8 } },
	["Right Arm"] = { { "RightUpperArm", 1 }, { "RightLowerArm", 0.3 } },
	["Left Arm"] = { { "LeftUpperArm", 1 }, { "LeftLowerArm", 0.3 } },
	["Right Leg"] = { { "RightUpperLeg", 0.55 } },
	["Left Leg"] = { { "LeftUpperLeg", 0.55 } },
}
local LIMBS = {
	"LowerTorso", "UpperTorso", "Head", "RightUpperArm", "RightLowerArm", "RightHand", "LeftUpperArm", "LeftLowerArm", "LeftHand",
	"RightUpperLeg", "RightLowerLeg", "RightFoot", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg",
}

local function turnOf(pose: Pose, name: string): Vector3
	local known = pose[name]
	if known then
		return known
	end
	local sum = Vector3.zero
	for _, from in R6_FROM[name] or {} do
		sum += (pose[from[1]] or Vector3.zero) * from[2]
	end
	return sum
end

type Joint = { to: BasePart, rel: CFrame, pivot: Vector3?, limb: string? }
type Node = { part: BasePart, parent: number, rel: CFrame, pivot: Vector3?, limb: string? }

-- Copies what you look like, without what makes it tick: no scripts, sounds, name tags or followers.
local function copyCharacter(character: Model): Model?
	local spared: { Instance } = {}
	local function skip(inst: Instance)
		if inst.Archivable then
			inst.Archivable = false
			table.insert(spared, inst)
		end
	end
	local followers = character:FindFirstChild("Followers")
	if followers then
		skip(followers) -- your swimming pets are welded on in here: hundreds of parts nobody needs
	end
	for _, c in character:GetChildren() do
		if c:IsA("Tool") or (c:IsA("Model") and CollectionService:HasTag(c, "FollowerFish")) then
			skip(c)
		end
	end
	local was = character.Archivable
	character.Archivable = true
	local ok, copy = pcall(function()
		return character:Clone()
	end)
	character.Archivable = was
	for _, inst in spared do
		inst.Archivable = true
	end
	return if ok then copy else nil
end

local function makeActor(character: Model): Actor?
	local model = copyCharacter(character)
	local root = model and model:FindFirstChild("HumanoidRootPart")
	if not model or not root or not root:IsA("BasePart") then
		if model then
			model:Destroy()
		end
		return nil
	end
	model.Name = "CatchActor"
	local links: { [BasePart]: { Joint } } = {}
	local parts: { BasePart } = {}
	local function link(a: BasePart, b: BasePart, rel: CFrame, pivot: Vector3?, limb: string?)
		links[a] = links[a] or {}
		table.insert(links[a], { to = b, rel = rel, pivot = pivot, limb = limb })
	end
	-- how the parts hang together (rel = where b sits in a's frame with the joint at rest)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(parts, d)
		elseif d:IsA("Motor6D") or d:IsA("AnimationConstraint") then
			local a, b, frameA, frameB
			if d:IsA("Motor6D") then
				a, b, frameA, frameB = d.Part0, d.Part1, d.C0, d.C1
			else
				local a0, a1 = d.Attachment0, d.Attachment1
				a = a0 and a0.Parent :: any
				b = a1 and a1.Parent :: any
				frameA, frameB = a0 and a0.CFrame, a1 and a1.CFrame
			end
			if a and b and frameA and frameB and a:IsA("BasePart") and b:IsA("BasePart") and a:IsDescendantOf(model) and b:IsDescendantOf(model) then
				local rel = frameA * frameB:Inverse()
				link(a, b, rel, frameA.Position, b.Name)
				link(b, a, rel:Inverse(), nil, nil)
			end
		elseif d:IsA("JointInstance") or d:IsA("WeldConstraint") then
			local a, b = (d :: any).Part0, (d :: any).Part1
			if a and b and a:IsDescendantOf(model) and b:IsDescendantOf(model) then
				link(a, b, a.CFrame:ToObjectSpace(b.CFrame), nil, nil)
				link(b, a, b.CFrame:ToObjectSpace(a.CFrame), nil, nil)
			end
		end
	end

	-- a tree from the root out
	local nodes: { Node } = { { part = root, parent = 0, rel = CFrame.identity, pivot = nil, limb = nil } }
	local index: { [BasePart]: number } = { [root] = 1 }
	local i = 1
	while nodes[i] do
		for _, j in links[nodes[i].part] or {} do
			if not index[j.to] then
				table.insert(nodes, { part = j.to, parent = i, rel = j.rel, pivot = j.pivot, limb = j.limb })
				index[j.to] = #nodes
			end
		end
		i += 1
	end
	if #nodes < 5 then
		model:Destroy()
		return nil -- not a body we understand
	end
	-- a loose part rides on the body
	local body = index[(model:FindFirstChild("UpperTorso") or model:FindFirstChild("Torso") or root) :: any] or 1
	for _, p in parts do
		if not index[p] then
			table.insert(nodes, { part = p, parent = body, rel = nodes[body].part.CFrame:ToObjectSpace(p.CFrame), pivot = nil, limb = nil })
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
		elseif d:IsA("LuaSourceContainer") or d:IsA("Sound") or d:IsA("AudioPlayer") or d:IsA("ProximityPrompt") or d:IsA("BillboardGui") or d:IsA("Animator") or d:IsA("ForceField") or d:IsA("Highlight") or d:IsA("Trail") or d:IsA("JointInstance") or d:IsA("WeldConstraint") or d:IsA("Constraint") or d:IsA("BodyMover") then
			d:Destroy() -- (the joints too: from here on `solve` puts every part in its place)
		elseif d:IsA("Humanoid") then
			-- it stays: it draws the shirt and pants
			d.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
			d.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
			d.EvaluateStateMachine = false
			d.RequiresNeck = false
			d.BreakJointsOnDeath = false
		end
	end
	for _, d in model:GetDescendants() do
		for _, tag in CollectionService:GetTags(d) do
			CollectionService:RemoveTag(d, tag)
		end
	end
	for _, tag in CollectionService:GetTags(model) do
		CollectionService:RemoveTag(model, tag)
	end

	local feet, hands = {}, {}
	for n, node in nodes do
		local name = node.part.Name
		if name == "LeftFoot" or name == "RightFoot" or name == "Left Leg" or name == "Right Leg" then
			table.insert(feet, n)
		elseif name == "LeftHand" or name == "RightHand" or name == "Left Arm" or name == "Right Arm" then
			table.insert(hands, n)
		end
	end

	local now: Pose, from: Pose, goal: Pose = {}, {}, {}
	for _, name in LIMBS do
		local v = turnOf(POSES.stand, name)
		now[name], from[name], goal[name] = v, v, v
	end
	local fromT, forT = 0, 0
	local natural, naturalGoal = 0, 0
	local at = CFrame.new(MIDDLE)
	local moving: { BasePart } = {}
	for n, node in nodes do
		moving[n] = node.part
	end
	local flat: { CFrame } = table.create(#nodes, CFrame.identity) -- standing at 0, 0, 0
	local world: { CFrame } = table.create(#nodes, CFrame.identity)

	local actor: Actor = { model = model, strain = 0, source = character } :: any
	local function solve(dt: number)
		local t = os.clock()
		local k = if forT <= 0 then 1 else smooth((t - fromT) / forT)
		natural += (naturalGoal - natural) * math.min(1, dt * 8)
		local tremble = math.min(1, natural + actor.strain) * 2.6
		local breath = math.sin(t * 2.1)
		for _, name in LIMBS do
			now[name] = from[name]:Lerp(goal[name], k)
		end
		for n, node in nodes do
			if n == 1 then
				flat[1] = CFrame.identity
				continue
			end
			local base = flat[node.parent]
			local pivot, turn = node.pivot, node.limb and now[node.limb]
			if pivot and turn then
				local x, y, z = turn.X, turn.Y, turn.Z
				if tremble > 0.05 then
					x += math.noise(t * 9, n * 3.7) * tremble * 2
					z += math.noise(n * 5.3, t * 9) * tremble
				end
				if node.limb == "UpperTorso" or node.limb == "Torso" then
					x += breath * 1.2
				end
				base = base * CFrame.new(pivot) * CFrame.Angles(0, 0, math.rad(z)) * CFrame.Angles(0, math.rad(y), 0) * CFrame.Angles(math.rad(x), 0, 0) * CFrame.new(-pivot)
			end
			flat[n] = base * node.rel
		end
		-- the lower foot is on the ground, whatever the legs do
		local ground = math.huge
		for _, n in feet do
			local h = nodes[n].part.Size / 2
			local cf = flat[n]
			ground = math.min(ground, cf.Y - math.abs(cf.XVector.Y) * h.X - math.abs(cf.YVector.Y) * h.Y - math.abs(cf.ZVector.Y) * h.Z)
		end
		if ground == math.huge then
			ground = -3
		end
		local stand = at * CFrame.new(0, -ground, 0)
		for n, cf in flat do
			world[n] = stand * cf
		end
		move(moving, world)
	end
	actor.step = solve
	function actor.pose(name: string, seconds: number?)
		local want = POSES[name] or POSES.stand
		for _, limb in LIMBS do
			from[limb] = now[limb]
			goal[limb] = turnOf(want, limb)
		end
		fromT, forT = os.clock(), if seconds then seconds else 0.25
		naturalGoal = (STRAIN :: any)[name] or 0
		if forT <= 0 then
			solve(0)
		end
	end
	function actor.place(cf: CFrame)
		at = cf
		actor.at = cf
		solve(0)
	end
	function actor.hide()
		at = AWAY
		actor.at = AWAY
		solve(0)
	end
	-- between the two palms
	function actor.hands(): Vector3
		if #hands == 0 then
			return (at * CFrame.new(0, 6, 0)).Position
		end
		local sum = Vector3.zero
		for _, n in hands do
			sum += (world[n] * CFrame.new(0, -nodes[n].part.Size.Y / 2, 0)).Position
		end
		return sum / #hands
	end
	actor.hide()
	return actor
end

-- Where to look on fish without a piece for it, in parts of their size: x = out to both sides, y = up, -z = to
-- the nose. (Pixel fish: the ray's eyes belong to its head, the sleeper's are shut, the clock is painted.)
local SPOTS: { [string]: { eye: Vector3?, side: Vector3? } } = {
	["Starmaker Ray"] = { eye = V(0.15, 0.12, -0.32) },
	["The Sleepwalker"] = { eye = V(0.1, 0.02, -0.15) },
	["Chronosail"] = { side = V(0.09, 0.18, -0.02) },
}

---------------------------------------------------------------------------
-- The fish. The Animator swims a twin that is never in the world; the real parts copy it, `scale` times
-- as big. So it can grow every frame without its rig being built again.
---------------------------------------------------------------------------
local function makeFish(data: any, breathe: () -> ()): Fish
	local mutation = data.mutation or "Normal"
	local model = FishBuilder.build(data.fish, mutation, nil, { look = data.look, size = data.size })
	model.Name = "CatchFish"
	breathe()
	local twin = model:Clone()
	local parts: { BasePart }, twins: { BasePart } = {}, {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(parts, d)
		end
	end
	for _, d in twin:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(twins, d)
		elseif d:IsA("ParticleEmitter") or d:IsA("Light") then
			d:Destroy()
		end
	end
	assert(#parts == #twins and #parts > 1, "fish and twin differ")

	local n = #parts
	local root = model.PrimaryPart
	local sizes: { Vector3 }, rests: { CFrame } = {}, {}
	local lo, hi = V(math.huge, math.huge, math.huge), V(-math.huge, -math.huge, -math.huge)
	for i, p in twins do
		sizes[i], rests[i] = p.Size, p.CFrame
		if parts[i] ~= root then
			local cf, h = p.CFrame, p.Size / 2
			local x, y, z = cf.XVector * h.X, cf.YVector * h.Y, cf.ZVector * h.Z
			local reach = V(math.abs(x.X) + math.abs(y.X) + math.abs(z.X), math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
			lo, hi = lo:Min(cf.Position - reach), hi:Max(cf.Position + reach)
		end
	end
	local size, middle = hi - lo, (lo + hi) / 2
	local natural = math.max(size.X, size.Y, size.Z, 0.1)
	local shadows = not LOW and n < 140
	local eyes: { number }, badge: { number } = {}, {}
	local lights: { { light: any, range: number } }, sparks: { { e: ParticleEmitter, size: NumberSequence } } = {}, {}
	for _, d in model:GetDescendants() do
		if d:IsA("WeldConstraint") then
			d:Destroy()
		elseif d:IsA("PointLight") then
			d.Brightness = math.min(d.Brightness, 0.8) -- a hint of colour: the stage's own lamps show the fish
			table.insert(lights, { light = d, range = d.Range })
		elseif d:IsA("ParticleEmitter") then
			table.insert(sparks, { e = d, size = d.Size })
		end
	end
	for i, p in parts do
		p.Anchored = true
		if mutation == "Golden" and p.Material == Enum.Material.Foil then
			-- foil mirrors the blue night sky, and gold with blue on it is green
			p.Material = SMOOTH
			p.Reflectance = 0
		end
		if p == root then
			sizes[i] = size * 0.8 -- the sparkles come out of the root: let it fill the fish
		else
			p.CastShadow = shadows and p.Transparency < 0.5
			local name = tostring(p:GetAttribute("Piece") or p.Name)
			if p.Name == "Eye" then
				table.insert(eyes, i)
			elseif name:match("^Clock") or name:match("^Badge") or name:match("^Dial") or name:match("^Hand%d") then
				table.insert(badge, i)
			end
		end
	end
	local ok, poser = pcall(Animator.poser, twin)
	if not ok then
		poser = nil
	end
	breathe()

	local home = CFrame.new(-middle)
	local cfs: { CFrame } = table.create(n, AWAY)
	local scale, sparkAt = 1, 0
	local at = AWAY
	local last = os.clock()
	local hueAt = 0
	local shown = false
	-- pixel fish have hundreds of blocks: those grow in slightly bigger steps
	local stepBy = if n > 120 then 0.012 else 0.003

	local fish: Fish = { model = model, parts = parts, kind = model:GetAttribute("AnimKind") or "side", length = natural, size = size, at = AWAY, shown = false, pace = 1 } :: any
	local function resize(k: number)
		scale = k
		for i, p in parts do
			p.Size = sizes[i] * k
		end
		for _, l in lights do
			l.light.Range = math.clamp(l.range * k, 4, 28)
		end
		if math.abs(k / math.max(sparkAt, 0.01) - 1) > 0.15 then
			sparkAt = k
			local grow = math.clamp(k, 0.5, 9)
			for _, s in sparks do
				local keys = {}
				for _, key in s.size.Keypoints do
					table.insert(keys, NumberSequenceKeypoint.new(key.Time, math.min(key.Value * grow, 10), math.min(key.Envelope * grow, 10)))
				end
				s.e.Size = NumberSequence.new(keys)
			end
		end
	end
	function fish.setLength(studs: number)
		if studs ~= studs then
			return
		end
		fish.length = math.clamp(studs, 0.5, 200)
		local k = fish.length / natural
		if math.abs(k / scale - 1) > stepBy then
			resize(k)
		end
	end
	function fish.place(cf: CFrame, speed: number?, turn: number?)
		if cf.Position ~= cf.Position then
			return
		end
		local t = os.clock()
		local dt = math.clamp(t - last, 0, 0.1)
		last = t
		at = cf
		fish.at = cf
		if poser then
			local fine = pcall(poser.step, poser, math.max(dt * fish.pace, 1e-4), home, speed or 3.2, turn or 0)
			if not fine then
				poser = nil
				for i, p in twins do
					p.CFrame = home * rests[i]
				end
			end
		else
			for i, p in twins do
				p.CFrame = home * rests[i]
			end
		end
		local less = 1 - scale
		for i, q in twins do
			local rel = q.CFrame
			cfs[i] = cf * (rel - rel.Position * less)
		end
		move(parts, cfs)
		if not shown then
			shown = true
			fish.shown = true
			model.Parent = fish.home
		end
		if mutation == "Rainbow" and t >= hueAt then
			hueAt = t + 0.1
			for i, p in parts do
				if p ~= root and p.Name ~= "Eye" and p.Name ~= "Pupil" and p.Name ~= "Mark" then
					FishSkins.hue(p, Color3.fromHSV((t * 0.25 + rests[i].Position.Z * 0.06) % 1, 0.65, 1))
				end
			end
		end
	end
	function fish.hide()
		shown = false
		fish.shown = false
		model.Parent = nil
	end
	local function eyePoint(): Vector3
		local cam = workspace.CurrentCamera
		return if cam then cam.CFrame.Position else at.Position + V(0, 0, -20)
	end
	local function nearest(list: { number }): Vector3?
		local eye = eyePoint()
		local best, far = nil, math.huge
		for _, i in list do
			local p = cfs[i].Position
			local d = (p - eye).Magnitude
			if d < far then
				best, far = p, d
			end
		end
		return best
	end
	local function facing(): number -- the side of it that the camera sees: 1 = its right, -1 = its left
		return if (eyePoint() - at.Position):Dot(at.RightVector) >= 0 then 1 else -1
	end
	local function spotAt(spot: Vector3): Vector3
		return (at * CFrame.new(size * spot * V(facing(), 1, 1) * scale)).Position
	end
	local spots: any = SPOTS[data.fish] or {}
	function fish.eye(): Vector3
		local best, far = nil, math.huge
		for _, i in eyes do
			local d = (cfs[i].Position - eyePoint()).Magnitude
			if d < far then
				best, far = i, d
			end
		end
		if not best then
			return spotAt(spots.eye or V(0, 0.1, -0.38))
		end
		-- both eyes of a pixel fish are one piece, with its middle inside the head: go out to the near one
		local cf, h, right, up = cfs[best], parts[best].Size / 2, at.RightVector, at.UpVector
		local function reach(way: Vector3): number
			return math.abs(cf.XVector:Dot(way)) * h.X + math.abs(cf.YVector:Dot(way)) * h.Y + math.abs(cf.ZVector:Dot(way)) * h.Z
		end
		local wide = reach(right)
		if math.abs((cf.Position - at.Position):Dot(right)) >= wide then
			return cf.Position -- (one piece for each eye)
		end
		return cf.Position + right * facing() * (if fish.kind == "side" then wide else math.max(wide - reach(up), 0))
	end
	function fish.side(): Vector3
		local known = nearest(badge)
		if known then
			return known
		end
		if spots.side then
			return spotAt(spots.side)
		end
		local side = facing()
		return (at * CFrame.new(side * size.X * 0.45 * scale, 0, 0)).Position
	end
	-- How it lies in the picture when turned like `rot`, for a fish one stud long: its lowest and highest
	-- point, left / right, how far it sticks out towards -Z, and the underside of its middle.
	function fish.measure(rot: CFrame): Shape
		local out = { low = math.huge, high = -math.huge, left = math.huge, right = -math.huge, near = 0, belly = math.huge }
		local span = natural * 0.16
		for i, rest in rests do
			local p = parts[i]
			if p ~= root and p.Transparency < 0.95 then
				local rel, h = rest - middle, sizes[i] / 2
				for c = 0, 7 do
					local q = rot * (rel * V(if c % 2 == 0 then h.X else -h.X, if c % 4 < 2 then h.Y else -h.Y, if c < 4 then h.Z else -h.Z))
					out.low, out.high = math.min(out.low, q.Y), math.max(out.high, q.Y)
					out.left, out.right = math.min(out.left, q.X), math.max(out.right, q.X)
					out.near = math.max(out.near, -q.Z)
				end
				local mid = rot * rel.Position
				if math.abs(mid.X) < span and math.abs(mid.Z) < span then
					local r = rot * rel
					out.belly = math.min(out.belly, mid.Y - math.abs(r.XVector.Y) * h.X - math.abs(r.YVector.Y) * h.Y - math.abs(r.ZVector.Y) * h.Z)
				end
			end
		end
		if out.belly == math.huge then
			out.belly = out.low
		end
		for k, v in out :: any do
			(out :: any)[k] = if math.abs(v) == math.huge then 0 else v / natural
		end
		return out
	end
	function fish.destroy()
		model:Destroy()
		twin:Destroy()
	end
	fish.setLength(natural)
	return fish
end

---------------------------------------------------------------------------
-- Water: drops, crowns, columns and rings from one pool that is kept between shows. Pixel water: cubes of
-- a fixed size in a few tones that only move. All of it is solid, since see-through things sort badly
-- against the glass sea.
---------------------------------------------------------------------------
local bits = Instance.new("Folder")
bits.Name = "CatchBits"
type Pool = { free: { BasePart }, made: number, most: number, make: () -> BasePart }
local FOAM = rgb(238, 248, 250)
local WATER = { rgb(206, 232, 240), rgb(142, 192, 214), rgb(92, 150, 184) } -- light on top, deep below
local drops: Pool = {
	free = {}, made = 0, most = if LOW then 40 else 100,
	make = function()
		return piece(bits, { Name = "Drop", Size = V(0.5, 0.5, 0.5), Color = if math.random() < 0.3 then FOAM else WATER[math.random(1, 2)], CFrame = AWAY })
	end,
}
local cubes: Pool = {
	free = {}, made = 0, most = if LOW then 70 else 170,
	make = function()
		return piece(bits, { Name = "Water", CFrame = AWAY })
	end,
}
local links: Pool = {
	free = {}, made = 0, most = if LOW then 64 else 150,
	make = function()
		return piece(bits, { Name = "Pulse", Material = NEON, CFrame = AWAY })
	end,
}
local function take(pool: Pool): BasePart?
	local p = table.remove(pool.free)
	if not p and pool.made < pool.most then
		pool.made += 1
		p = pool.make()
	end
	return p
end
local function give(pool: Pool, p: BasePart)
	p.CFrame = AWAY
	table.insert(pool.free, p)
end

type Mover = { step: (number) -> boolean, stop: () -> () } -- step returns false when it is over

local GRAVITY = 62
local function newSplash(pos: Vector3, size: number, frozen: boolean?): (Mover, Splash)
	local base = V(pos.X, math.max(pos.Y, SEA), pos.Z)
	local up = math.sqrt(2 * GRAVITY * math.max(size, 1)) -- the speed that throws water `size` studs up
	local wet = {}
	for _ = 1, math.clamp(math.floor((if LOW then 9 else 18) + size * 0.6), 6, 44) do
		local p = take(drops)
		if not p then
			break
		end
		local a = math.random() * math.pi * 2
		local out = up * (0.12 + math.random() * 0.34)
		local s = math.clamp(size * (0.03 + math.random() ^ 2 * 0.07), 0.25, 3.4)
		p.Size = V(s, s, s)
		table.insert(wet, { p = p, s = s, from = base + V(math.cos(a), 0, math.sin(a)) * size * 0.16, v = V(math.cos(a) * out, up * (0.55 + math.random() * 0.62), math.sin(a) * out) })
	end
	local crown = {}
	-- jets of a few cubes, light at the tip
	local many, high = if LOW then 6 else 10, if LOW then 2 else 3
	for i = 1, many do
		local a, tall, late = (i + math.random() * 0.5) / many * math.pi * 2, 0.6 + math.random() * 0.5, math.random() * 0.12
		for j = 1, high do
			local p = take(cubes)
			if not p then
				break
			end
			local s = math.clamp(size * (0.15 - 0.03 * j), 0.3, 4)
			p.Size = V(s, s * 1.5, s)
			p.Color = if j == high then FOAM else WATER[high - j]
			table.insert(crown, { p = p, a = a, tall = tall, late = late, up = j / high, s = s })
		end
	end
	local life = up / GRAVITY * 2.1 -- up and down again
	local rise = life * 0.62 -- the crown is quicker
	local t = if frozen then rise * 0.45 else 0
	local hang = frozen == true
	local hung = math.random() * 9
	local done = false
	local moved, to = {}, {}
	local function stop()
		if done then
			return
		end
		done = true
		for _, d in wet do
			give(drops, d.p)
		end
		for _, c in crown do
			give(cubes, c.p)
		end
	end
	local function step(dt: number): boolean
		if done then
			return false
		end
		hung += dt
		t += if hang then 0 else dt
		if t > life then
			stop()
			return false
		end
		table.clear(moved)
		table.clear(to)
		for i, d in wet do
			local at = d.from + d.v * t - V(0, GRAVITY / 2 * t * t, 0)
			if hang then
				at += V(0, math.sin(hung * 0.8 + i) * 0.12, 0)
			end
			table.insert(moved, d.p)
			table.insert(to, if at.Y > SEA + d.s * 0.3 then CFrame.new(at) else AWAY)
		end
		for _, c in crown do
			local k = math.clamp((t - c.late * rise) / rise, 0, 1)
			local tall = size * c.tall * math.sin(k * math.pi) ^ 0.8 * c.up
			local r = size * (0.14 + 0.3 * k + 0.12 * k * c.up)
			table.insert(moved, c.p)
			table.insert(to, if tall < c.s * 0.4 then AWAY else CFrame.new(base + V(math.sin(c.a) * r, tall - c.s * 0.6, math.cos(c.a) * r)))
		end
		move(moved, to)
		return true
	end
	return { step = step, stop = stop }, {
		release = function()
			hang = false
		end,
		destroy = stop,
	}
end

-- A column of water: stepped blocks that slide up out of the sea, foam cubes on top. It rises, stands for
-- `hold` seconds (until stop() when that is math.huge) and sinks again.
type Geyser = { set: (number) -> (), stop: () -> (), destroy: () -> () }
local RISE, SINK = 0.3, 0.5
local function newGeyser(pos: Vector3, height: number, width: number, hold: number): (Mover, Geyser)
	height, width = math.clamp(height, 1, 90), math.clamp(width, 0.8, 24)
	local base = V(pos.X, math.max(pos.Y, SEA), pos.Z)
	local n = math.clamp(math.ceil(height / (width * 0.55)), 3, if LOW then 6 else 10)
	local layer = height / n
	local blocks: { { p: BasePart, down: number, x: number, z: number } } = {}
	local function add(size: Vector3, color: Color3, down: number, x: number, z: number)
		local p = take(cubes)
		if p then
			p.Size, p.Color = size, color
			table.insert(blocks, { p = p, down = down, x = x, z = z })
		end
	end
	for i = 1, n do -- from the top down, thicker at the foot
		local w = width * (0.5 + 0.42 * i / n) * (if i % 2 == 0 then 1.1 else 0.94)
		add(V(w, layer * 1.02, w), WATER[math.clamp(math.ceil(i / n * 3), 1, 3)], (i - 0.5) * layer, 0, 0)
		if not LOW or i % 2 == 0 then
			local a = i * 2.4
			add(V(width * 0.36, layer * 0.8, width * 0.36), WATER[i % 2 + 1], (i - 0.2) * layer, math.sin(a) * w * 0.55, math.cos(a) * w * 0.55)
		end
	end
	for i = 1, if LOW then 3 else 6 do
		local a = i * 2.4
		local s = width * (0.42 - 0.04 * i)
		add(V(s, s, s), FOAM, -s * 0.3, math.sin(a) * width * 0.34, math.cos(a) * width * 0.34)
	end
	local t, now, goal, done = 0, 0, height, false
	local leaveAt = RISE + hold
	local pixel = math.max(layer / 3, 0.15)
	local moved, to = {}, {}
	local function destroy()
		if not done then
			done = true
			for _, b in blocks do
				give(cubes, b.p)
			end
		end
	end
	local function step(dt: number): boolean
		if done then
			return false
		end
		t += dt
		if t >= leaveAt + SINK then
			destroy()
			return false
		end
		now += (goal - now) * math.min(1, dt * 9)
		local k = if t < RISE then 1 - (1 - t / RISE) ^ 3 else 1
		if t > leaveAt then
			k *= 1 - ((t - leaveAt) / SINK) ^ 2
		end
		local top = math.min(height, now * k * (1 + 0.05 * math.sin(t * 9)))
		top = math.floor(top / pixel) * pixel -- it moves in steps, like a pixel fountain
		table.clear(moved)
		table.clear(to)
		for i, b in blocks do
			local y = top - b.down + (if b.down < 0 then math.sin(t * 11 + i * 2) * width * 0.14 else 0)
			table.insert(moved, b.p)
			table.insert(to, if y < -layer * 0.3 or top < pixel then AWAY else CFrame.new(base + V(b.x, y, b.z)))
		end
		move(moved, to)
		return true
	end
	now = height
	return { step = step, stop = destroy }, {
		set = function(studs: number)
			goal = math.clamp(studs, 0, height)
		end,
		stop = function()
			leaveAt = math.min(leaveAt, math.max(t, 0))
		end,
		destroy = destroy,
	}
end

local function newPulse(o: { [string]: any }): Mover
	local n = if LOW then 20 else 36
	local segs = {}
	local color = tone(o.color or WHITE)
	local light = tone(color:Lerp(WHITE, 0.35))
	for i = 1, n do
		local p = take(links)
		if p then
			p.Color = if i % 3 == 0 then light else color
			table.insert(segs, { p = p, a = i / n * math.pi * 2 })
		end
	end
	local pos: Vector3 = o.pos or V(MIDDLE.X, SEA + 0.1, MIDDLE.Z)
	pos = V(pos.X, math.max(pos.Y, SEA), pos.Z)
	local r0, r1, secs = o.from or 4, o.to or 40, math.max(o.seconds or 0.7, 0.05)
	local high, wide = o.height or 0.5, o.width or 1.6
	local t, done = 0, false
	local moved, to = {}, {}
	local function stop()
		if done then
			return
		end
		done = true
		for _, s in segs do
			give(links, s.p)
		end
	end
	return {
		stop = stop,
		step = function(dt: number): boolean
			if done then
				return false
			end
			t += dt
			local k = t / secs
			if k >= 1 then
				stop()
				return false
			end
			local r = r0 + (r1 - r0) * (1 - (1 - k) ^ 3)
			local left = (1 - k) ^ 0.7 -- it gets thinner instead of fading
			local size = V(2 * r * math.tan(math.pi / n) * 1.03, math.max(high * left, 0.06), math.max(wide * left, 0.06))
			table.clear(moved)
			table.clear(to)
			for _, s in segs do
				s.p.Size = size
				table.insert(moved, s.p)
				table.insert(to, CFrame.new(pos) * CFrame.Angles(0, s.a, 0) * CFrame.new(0, 0, r))
			end
			move(moved, to)
			return true
		end,
	}
end

---------------------------------------------------------------------------
-- What is in the way: the sea end of the pier, other players and their boats, every tall beam of light
---------------------------------------------------------------------------
local function map(): Instance?
	return workspace:FindFirstChild("Map")
end

local function find(...: string): Instance?
	local at = map()
	for _, name in { ... } do
		at = at and at:FindFirstChild(name)
	end
	return at
end

local function newVeil(folder: Folder): { scan: () -> (), restore: () -> () }
	local undo: { () -> () } = {}
	local seen: { [Instance]: boolean } = {}
	local function set(inst: any, prop: string, value: any)
		local was = inst[prop]
		if was ~= value then
			inst[prop] = value
			table.insert(undo, function()
				if inst.Parent then
					inst[prop] = was
				end
			end)
		end
	end
	local function hide(inst: Instance)
		if inst:IsA("BasePart") or inst:IsA("Decal") or inst:IsA("ParticleEmitter") or inst:IsA("Beam") or inst:IsA("Trail") then
			set(inst, "LocalTransparencyModifier", 1)
		elseif inst:IsA("BillboardGui") or inst:IsA("Highlight") or inst:IsA("SurfaceGui") or inst:IsA("Light") then
			set(inst, "Enabled", false)
		elseif inst:IsA("Humanoid") then
			set(inst, "DisplayDistanceType", Enum.HumanoidDisplayDistanceType.None)
		end
	end
	local function hideAll(top: Instance)
		if seen[top] then
			return
		end
		seen[top] = true
		hide(top)
		for _, d in top:GetDescendants() do
			hide(d)
		end
	end
	-- the open water the camera looks across
	local function inShot(p: Vector3): boolean
		return p.Z < 16 and p.Z > -360 and math.abs(p.X) < 190 and p.Y > -40
	end

	-- the pier ends where the ring begins
	local edge = MIDDLE.Z + OUTER + 0.6
	local decor = find("Hub", "Decor")
	for _, p in decor and decor:GetChildren() or {} do
		if p:IsA("BasePart") and (p.Name == "Pier" or p.Name == "PierRail") then
			local far = p.Position.Z + p.Size.Z / 2
			if p.Position.Z - p.Size.Z / 2 < edge and far > edge then
				local cut = p:Clone()
				cut.Size = V(p.Size.X, p.Size.Y, far - edge)
				cut.CFrame = CFrame.new(p.Position.X, p.Position.Y, (far + edge) / 2)
				cut.CanCollide, cut.CanQuery, cut.CanTouch = false, false, false
				cut.Parent = folder
				hide(p)
			end
		elseif p:IsA("BasePart") and p.Name == "PierPost" and p.Position.Z < edge + 1 then
			hide(p)
		end
	end
	-- light beams stand in every picture like sticks: the ones over the bases...
	local plots = find("Plots")
	for _, plot in plots and plots:GetChildren() or {} do
		local build = plot:FindFirstChild("Build")
		for _, m in build and build:GetChildren() or {} do
			for _, p in m:GetChildren() do
				if p:IsA("BasePart") and p.Name == "Beam" and p.Size.X > 60 then
					hide(p)
				end
			end
		end
	end
	-- ...and anything else that shoots up into the sky (the portal, for one)
	local sky = workspace:FindFirstChild("SkyFx")
	for _, d in (workspace :: any):QueryDescendants("Beam") do
		local a, b = d.Attachment0, d.Attachment1
		if a and b and math.abs(a.WorldPosition.Y - b.WorldPosition.Y) > 60 and math.max(a.WorldPosition.Y, b.WorldPosition.Y) > 40 then
			if not (sky and d:IsDescendantOf(sky)) then -- (the northern lights stay)
				hide(d)
			end
		end
	end
	local lamps = find("Dressing", "Beach", "MainPierLanterns")
	for _, m in lamps and lamps:GetChildren() or {} do
		local p = if m:IsA("Model") then m:GetPivot().Position elseif m:IsA("BasePart") then m.Position else nil
		if p and p.Z < edge + 3 then
			hideAll(m)
		end
	end

	local function scan()
		for _, other in Players:GetPlayers() do
			local character = other.Character
			if character and (other == player or inShot(character:GetPivot().Position)) then
				hideAll(character)
			end
		end
		local boats = workspace:FindFirstChild("Boats")
		for _, b in boats and boats:GetChildren() or {} do
			if b:IsA("Model") and inShot(b:GetPivot().Position) then
				hideAll(b)
			end
		end
		local eggs = workspace:FindFirstChild("Clams")
		for _, egg in eggs and eggs:GetChildren() or {} do
			local root = if egg:IsA("Model") and not seen[egg] then egg.PrimaryPart else nil
			if root then
				local near = inShot(root.Position)
				local beacon = root:FindFirstChild("Beacon")
				if beacon then
					hide(beacon) -- you see those from everywhere
				end
				local label = root:FindFirstChild("ClamGui")
				if near and label then
					hide(label)
				end
				-- (its beacon comes a moment after the egg)
				seen[egg] = beacon ~= nil or not egg:GetAttribute("Special")
			end
		end
	end
	return {
		scan = scan,
		restore = function()
			for i = #undo, 1, -1 do
				pcall(undo[i])
			end
			table.clear(undo)
		end,
	}
end

---------------------------------------------------------------------------
-- Light
---------------------------------------------------------------------------
-- Sky writes the day lighting a few times a second; every time it does, this makes it dimmer and less
-- coloured (much at night, a little by day). Letting go is enough to undo it: Sky writes again at once.
local function newDaylight(): () -> ()
	local wrote: { [string]: any } = {}
	local conns: { RBXScriptConnection } = {}
	local function same(a: any, b: any): boolean
		if typeof(a) == "Color3" then
			return math.abs(a.R - b.R) + math.abs(a.G - b.G) + math.abs(a.B - b.B) < 0.004
		end
		return math.abs(a - b) < 0.002
	end
	local function soften(key: string)
		local now = (Lighting :: any)[key]
		if wrote[key] ~= nil and same(now, wrote[key]) then
			return
		end
		local night = Sky.night()
		local v
		if key == "Brightness" then
			v = now * (0.92 - 0.42 * night)
		elseif key == "EnvironmentDiffuseScale" then
			v = now * (1 - 0.5 * night)
		else
			local g = now.R * 0.3 + now.G * 0.55 + now.B * 0.15
			v = now:Lerp(Color3.new(math.min(1, g * 1.05), g, math.min(1, g * 1.02)), 0.3 + 0.35 * night)
		end
		wrote[key] = v;
		(Lighting :: any)[key] = v
	end
	for _, key in { "Brightness", "EnvironmentDiffuseScale", "Ambient", "OutdoorAmbient", "ColorShift_Top", "ColorShift_Bottom" } do
		table.insert(conns, Lighting:GetPropertyChangedSignal(key):Connect(function()
			soften(key)
		end))
		soften(key)
	end
	return function()
		for _, c in conns do
			c:Disconnect()
		end
	end
end

-- The lamps: a warm key from the camera's side (three of them along a really big fish), a rim in the
-- fish's own colour behind it, and a soft one in front of you.
local function newLamps(folder: Folder, rim: Color3): (any) -> ()
	local function lamp(name: string, color: Color3): (BasePart, PointLight)
		local p = piece(folder, { Name = name, Transparency = 1, Size = V(0.2, 0.2, 0.2), CFrame = AWAY })
		local l = Instance.new("PointLight")
		l.Color = color
		l.Shadows = false
		l.Enabled = false
		l.Parent = p
		return p, l
	end
	local lamps = {}
	for i = 1, 3 do
		local p, l = lamp("KeyLamp", KEY_COLOR)
		lamps[i] = { p = p, l = l }
	end
	local rimPart, rimLight = lamp("RimLamp", rim)
	local facePart, faceLight = lamp("FaceLamp", FACE_COLOR)
	local function set(p: BasePart, l: PointLight, at: Vector3, power: number, range: number)
		local on = power > 0.02
		if l.Enabled ~= on then
			l.Enabled = on
		end
		if on then
			p.CFrame = CFrame.new(at)
			l.Brightness = power
			l.Range = range
		end
	end
	return function(show: any)
		local cam = workspace.CurrentCamera
		if not cam then
			return
		end
		local eye = cam.CFrame.Position
		local power = 0.6 + 0.4 * Sky.night()
		local fish, actor, want = show.fish, show.actor, show.lamps
		local L: number = fish.length
		local p: Vector3 = fish.at.Position
		local to = eye - p
		to = if to.Magnitude > 0.1 then to.Unit else -Vector3.zAxis
		local right = cam.CFrame.RightVector
		local far = math.clamp(L * 0.5 + 3, 5, 32)
		local range = math.clamp(far * 2.3, 14, 60)
		local key = if fish.shown then KEY * want.key * power else 0
		local spot = p + (to * 0.8 + UP * 0.55 - right * 0.35).Unit * far
		set(lamps[1].p, lamps[1].l, spot, key, range)
		local more = if L > 22 then key * 0.8 else 0
		set(lamps[2].p, lamps[2].l, spot + right * L * 0.36, more, range)
		set(lamps[3].p, lamps[3].l, spot - right * L * 0.36, more, range)
		set(rimPart, rimLight, p + (UP * 0.6 + right * 0.5 - to * 0.75).Unit * far, if fish.shown then RIM * want.rim * power else 0, range)
		local you: Vector3 = actor.at.Position
		local front = (eye - you) * V(1, 0, 1)
		front = if front.Magnitude > 0.5 then front.Unit else -Vector3.zAxis
		set(facePart, faceLight, you + front * 5.5 + V(0, 5.5, 0), if you.Y > -100 then FACE * want.face * power else 0, 15)
	end
end

---------------------------------------------------------------------------
-- Is this a good moment?
---------------------------------------------------------------------------
local BUSY = { "InTitle", "InMiniGame", "Boating", "Carrying", "Arriving" }

function CatchStage.canOpen(): boolean
	if active then
		return false
	end
	for _, name in BUSY do
		if player:GetAttribute(name) then
			return false
		end
	end
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not humanoid or humanoid.Health <= 0 or not root or not root:IsA("BasePart") then
		return false
	end
	local z = root.Position.Z
	if Config.worldAtZ(z) ~= 1 or Config.biomeAtZ(z) or math.abs(root.Position.Y) > 150 then
		return false -- another world, out in the sea, or up on the mini-game islands
	end
	local cam = workspace.CurrentCamera
	if not cam or cam.CameraType == Enum.CameraType.Scriptable then
		return false -- somebody else is filming
	end
	local afk = playerGui:FindFirstChild("AfkCinematic")
	if afk and afk:IsA("ScreenGui") and afk.Enabled then
		return false
	end
	-- the beach behind the stage has to be there (StreamingEnabled)
	return find("Hub", "Decor", "Pier") ~= nil or workspace:Raycast(V(0, 30, 22), V(0, -60, 0)) ~= nil
end

-- asks for the part of the map the stage stands in; call it early
function CatchStage.stream()
	task.spawn(function()
		pcall(function()
			player:RequestStreamAroundAsync(V(0, 6, -30), 4)
		end)
	end)
end

function CatchStage.isActive(): boolean
	return active
end

---------------------------------------------------------------------------
-- Building ahead
---------------------------------------------------------------------------
type Kit = { data: any, fish: Fish?, actor: Actor?, done: boolean, dead: boolean }
local kit: Kit? = nil

local function scrap(k: Kit)
	k.dead = true
	if k.fish then
		k.fish.destroy()
		k.fish = nil
	end
	if k.actor then
		k.actor.model:Destroy()
		k.actor = nil
	end
end

function CatchStage.discard()
	local k = kit
	kit = nil
	if k then
		scrap(k)
	end
end

function CatchStage.prepare(data: any)
	local old = kit
	if old and old.data == data then
		return
	end
	CatchStage.discard()
	local k: Kit = { data = data, fish = nil, actor = nil, done = false, dead = false }
	kit = k
	task.spawn(function()
		local function breathe()
			RunService.Heartbeat:Wait()
		end
		local ok, err = pcall(function()
			buildRing(breathe)
			breathe()
			local fish = makeFish(data, breathe)
			k.fish = fish
			if k.dead then
				return
			end
			breathe()
			local character = player.Character
			if character then
				k.actor = makeActor(character)
			end
		end)
		if not ok then
			warn("[CatchStage] " .. tostring(err))
		end
		k.done = true
		if k.dead then
			scrap(k)
		end
	end)
end

function CatchStage.ready(data: any, seconds: number): boolean
	local k = kit
	if not k or k.data ~= data then
		return false
	end
	local untilT = os.clock() + seconds
	while not k.done and not k.dead and os.clock() < untilT do
		RunService.Heartbeat:Wait()
	end
	return k.done and not k.dead and k.fish ~= nil and k.actor ~= nil and ringKit ~= nil
end

---------------------------------------------------------------------------
-- Opening it
---------------------------------------------------------------------------
function CatchStage.open(data: any, opts: { color: Color3?, onLive: (() -> ())? }?): Show?
	local o = opts or {} :: any
	if type(data) ~= "table" or not Config.FishByName[data.fish] or not CatchStage.canOpen() then
		return nil
	end
	CatchStage.prepare(data)
	if not CatchStage.ready(data, 4) or not CatchStage.canOpen() then
		CatchStage.discard()
		return nil
	end
	local k = kit :: Kit
	kit = nil
	local fish, actor, stone = k.fish :: Fish, k.actor :: Actor, ringKit :: RingKit
	if actor.source ~= player.Character then
		-- you respawned in the meantime
		actor.model:Destroy()
		local character = player.Character
		local again = if character then makeActor(character) else nil
		if not again then
			fish.destroy()
			return nil
		end
		actor = again
	end

	active = true
	local calm = Impact.calm()
	local show: Show = { data = data, calm = calm, low = LOW, skipped = false, closed = false, taps = 0, pace = 1, lamps = { key = 1, rim = 1, face = 1 } }
	-- everything that has to be put back, last one first
	local undo: { () -> () } = {}
	local function later(fn: () -> ())
		table.insert(undo, fn)
	end
	show.later = later
	local spec = Config.FishByName[data.fish] :: any
	show.colors = CatchStage.palette(spec, Config.Rarities[data.rarity].color)

	local bars: { Frame } = {}
	local fading: Tween? = nil
	local cover: Frame, gui: ScreenGui, text: Frame, skip: TextButton
	function show.close()
		if show.closed then
			return
		end
		show.closed = true
		-- the jump back happens behind a cover that then melts away
		if cover then
			if cover.BackgroundTransparency > 0.02 then
				cover.BackgroundColor3 = NIGHT
			end
			if fading then
				fading:Cancel()
			end
			cover.BackgroundTransparency = 0
		end
		for i = #undo, 1, -1 do
			local ok, err = pcall(undo[i])
			if not ok then
				warn("[CatchStage] close: " .. tostring(err))
			end
		end
		active = false
		player:SetAttribute("InTitle", false) -- Hud slides back in and shows what it kept
		if gui then
			for _, c in gui:GetChildren() do
				if c ~= cover and c:IsA("GuiObject") then
					c.Visible = false
				end
			end
			tween(cover, if calm then 0.7 else 0.45, { BackgroundTransparency = 1 }, Enum.EasingStyle.Sine)
			task.delay(0.8, function()
				gui:Destroy()
			end)
		end
	end

	local built, err = pcall(function()
		gui = Ui.new("ScreenGui", { Name = "CatchStage", ResetOnSpawn = false, ScreenInsets = Enum.ScreenInsets.None, DisplayOrder = 96, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = playerGui })
		cover = Ui.new("Frame", { Name = "Cover", BackgroundColor3 = o.color or NIGHT, BackgroundTransparency = 0, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 7, Parent = gui })
		if o.onLive then
			o.onLive() -- (before the guis are hidden: whoever opened us switches its own off first)
		end
		Ui.closeWindows()
		player:SetAttribute("InTitle", true)
		later(Title.hideGuis(gui))
		local folder = Instance.new("Folder")
		folder.Name = "CatchStage"
		folder.Parent = workspace
		later(function()
			bits.Parent = nil
			stone.model.Parent = nil
			fish.destroy()
			actor.model:Destroy()
			folder:Destroy()
		end)
		bits.Parent = folder
		stone.model.Parent = folder
		actor.model.Parent = folder;
		(fish :: any).home = folder

		---- the screen ----
		local shield = Ui.new("TextButton", { Name = "Shield", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 1, Selectable = false, Parent = gui })
		shield:SetAttribute("NoSfx", true)
		shield.Activated:Connect(function()
			show.taps += 1
		end)
		for _, up in { true, false } do
			table.insert(bars, Ui.new("Frame", { Name = "Bar", BackgroundColor3 = Color3.new(0, 0, 0), BorderSizePixel = 0, AnchorPoint = Vector2.new(0, if up then 0 else 1), Position = UDim2.fromScale(0, if up then 0 else 1), Size = UDim2.fromScale(1, 0), ZIndex = 6, Parent = gui }))
		end
		text = Ui.new("Frame", { Name = "Text", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(1040, 640), ZIndex = 9, Parent = gui })
		local fit = Ui.new("UIScale", { Parent = text })
		local corner = Ui.new("Frame", { Name = "Corner", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1), Size = UDim2.fromOffset(190, 80), ZIndex = 10, Parent = gui })
		local cornerFit = Ui.new("UIScale", { Parent = corner })
		skip = Ui.button({ Name = "Skip", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -20, 1, -16), Size = UDim2.fromOffset(150, 46), Text = "SKIP", Parent = corner }, rgb(90, 110, 140))
		skip.Activated:Connect(function()
			show.skipped = true
		end)

		---- your real self waits, held still ----
		do
			local character = player.Character
			local humanoid = character and character:FindFirstChildOfClass("Humanoid")
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root and humanoid and not humanoid.SeatPart and not root.Anchored and not root:FindFirstChildOfClass("AlignPosition") then
				root.AssemblyLinearVelocity = Vector3.zero
				root.Anchored = true
				later(function()
					if root.Parent then
						root.Anchored = false
					end
				end)
			end
			local conns: { RBXScriptConnection } = {}
			if humanoid then
				table.insert(conns, humanoid.Died:Connect(show.close))
			end
			table.insert(conns, player.CharacterRemoving:Connect(show.close))
			for _, name in { "InMiniGame", "Boating", "Carrying", "Arriving" } do
				table.insert(conns, player:GetAttributeChangedSignal(name):Connect(function()
					if player:GetAttribute(name) then
						show.close()
					end
				end))
			end
			later(function()
				for _, c in conns do
					c:Disconnect()
				end
			end)
		end
		local promptsOn = ProximityPromptService.Enabled
		ProximityPromptService.Enabled = false
		later(function()
			ProximityPromptService.Enabled = promptsOn
		end)

		---- the camera ----
		local savedFov = (workspace.CurrentCamera :: Camera).FieldOfView
		later(function()
			local cam = workspace.CurrentCamera
			if cam then
				cam.FieldOfView = savedFov
				cam.CameraType = Enum.CameraType.Custom
				local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
				if humanoid then
					cam.CameraSubject = humanoid
				end
				if player.Character and player.Character:FindFirstChild("HumanoidRootPart") then
					cam.CFrame = Title.gameplayCF() -- or it would glide home from the sea
				end
			end
		end)
		later(function()
			Sky.hold(nil, 0)
			Music.unduck()
		end)

		local veil = newVeil(folder)
		later(veil.restore)
		veil.scan()
		later(newDaylight())
		local light = newLamps(folder, show.colors.hot:Lerp(WHITE, 0.3))
		-- the picture's own colours: the evening look is strong already, so a bit less of everything
		local grade = Instance.new("ColorCorrectionEffect")
		grade.Name = "CatchGrade"
		grade.Saturation = -PLAIN
		grade.Parent = Lighting
		later(function()
			grade:Destroy()
		end)

		---- what a scene can use ----
		show.folder, show.gui, show.text, show.cover, show.skipButton = folder, gui, text, cover, skip
		show.center = CFrame.new(MIDDLE)
		show.top = TOP + 0.05
		show.spot = CFrame.new(MIDDLE.X, TOP + 0.1, MIDDLE.Z + RADIUS)
		show.fish, show.actor = fish, actor

		local ring: Ring = { model = stone.model, radius = RADIUS, top = TOP + 0.05, marks = stone.marks } :: any
		function ring.light(i: number, color: Color3?)
			local m = stone.marks[i]
			if m then
				if color then
					m.Color = tone(color)
				end
				m.Transparency = 0
			end
		end
		function ring.dark()
			for _, m in stone.marks do
				m.Transparency = 1
				m.Color = WHITE
			end
		end
		ring.dark()
		show.ring = ring

		local shot: ((number, number) -> (CFrame?, number?))? = nil
		local shotAt, shotFov = 0, nil :: number?
		local ticks: { (number) -> () } = {}
		local movers: { Mover } = {}
		local shake = { size = 0, at = 0, secs = 1 }
		function show.shoot(fn, fov: number?)
			shot, shotFov, shotAt = fn, fov, os.clock()
		end
		function show.tick(fn): () -> ()
			table.insert(ticks, fn)
			return function()
				local i = table.find(ticks, fn)
				if i then
					table.remove(ticks, i)
				end
			end
		end
		function show.wait(seconds: number): boolean
			local untilT = os.clock() + seconds
			while os.clock() < untilT and not show.skipped and not show.closed do
				RunService.Heartbeat:Wait()
			end
			return not show.skipped and not show.closed
		end
		function show.fade(color: Color3, transparency: number, seconds: number)
			if show.closed then
				return
			end
			if fading then
				fading:Cancel()
				fading = nil
			end
			cover.BackgroundColor3 = color
			if seconds <= 0 then
				cover.BackgroundTransparency = transparency
			else
				fading = tween(cover, seconds, { BackgroundTransparency = transparency }, Enum.EasingStyle.Sine)
			end
		end
		function show.bars(on: boolean)
			for _, bar in bars do
				tween(bar, 0.45, { Size = UDim2.fromScale(1, if on then 0.085 else 0) }, Enum.EasingStyle.Quint)
			end
		end
		local greyed, tinted, tintColor = 0, 0, WHITE
		local function regrade(seconds: number)
			if show.closed then
				return
			end
			local color = WHITE:Lerp(rgb(214, 226, 246), greyed):Lerp(tintColor, tinted)
			tween(grade, math.max(seconds, 0), { Saturation = -math.max(PLAIN, greyed), Contrast = 0.06 * greyed, TintColor = color }, Enum.EasingStyle.Sine)
		end
		function show.grey(amount: number, seconds: number)
			greyed = math.clamp(amount, 0, 1)
			regrade(seconds)
		end
		-- a wash of colour over everything; nil or 0 takes it away
		function show.tint(color: Color3?, amount: number, seconds: number)
			tintColor = color or tintColor
			tinted = if color then math.clamp(amount, 0, 0.6) else 0
			regrade(seconds)
		end
		local lampFrom, lampTo, lampAt, lampFor = show.lamps, show.lamps, 0, 0
		function show.lights(key: number?, rim: number?, face: number?, seconds: number?)
			lampFrom = table.clone(show.lamps)
			lampTo = { key = key or lampTo.key, rim = rim or lampTo.rim, face = face or lampTo.face }
			lampAt, lampFor = os.clock(), seconds or 0
			show.lamps = table.clone(lampFrom)
		end
		-- Sky always runs forwards, so from night back to dusk it would race through a whole day. A way back
		-- like that goes in short steps: those it does walk backwards. (From morning to night the day passes.)
		local skyTurn = 0
		function show.sky(phase: number?, seconds: number)
			if show.closed then
				return
			end
			skyTurn += 1
			local my, from = skyTurn, Sky.phase()
			local ahead = if phase then (phase - from) % 1 else 0
			local evening = from > 0.55 or from < 0.03
			if seconds <= 0 or not evening or ahead < 0.7 or ahead > 0.85 then
				Sky.hold(phase, seconds)
				return
			end
			local steps = math.ceil((1 - ahead) / 0.1)
			for i = 1, steps do
				task.delay((i - 1) * seconds / steps, function()
					if my == skyTurn and not show.closed then
						Sky.hold((from - (1 - ahead) * i / steps) % 1, seconds / steps)
					end
				end)
			end
		end
		-- a shake in degrees, so it feels the same from ten studs and from two hundred
		function show.jolt(degrees: number, seconds: number)
			if calm then
				return
			end
			local left = shake.size * math.max(0, 1 - (os.clock() - shake.at) / shake.secs)
			if degrees >= left then
				shake.size, shake.at, shake.secs = math.min(degrees, 5), os.clock(), math.max(seconds, 0.05)
			end
		end
		function show.splash(pos: Vector3, size: number, frozen: boolean?): Splash
			local mover, handle = newSplash(pos, math.clamp(size, 0.5, 60), frozen)
			table.insert(movers, mover)
			return handle
		end
		function show.pulse(p: { [string]: any })
			table.insert(movers, newPulse(p))
		end
		function show.geyser(pos: Vector3, height: number, width: number, seconds: number): Geyser
			local mover, handle = newGeyser(pos, height, width, seconds)
			table.insert(movers, mover)
			return handle
		end
		later(function()
			for _, m in movers do
				m.stop()
			end
			ring.dark()
		end)
		function show.tidy()
			if show.closed then
				return
			end
			table.clear(ticks)
			for _, m in movers do
				m.stop()
			end
			table.clear(movers)
			show.pace, fish.pace = 1, 1
			show.lights(1, 1, 1, 0.2)
			show.tint(nil, 0, 0.2)
			show.grey(0, 0.2)
			show.bars(false)
			for _, c in text:GetChildren() do
				if c:IsA("GuiObject") then
					c:Destroy()
				end
			end
		end

		actor.pose("stand", 0)
		actor.place(show.spot)
		show.shoot(function()
			return CFrame.lookAt(show.spot.Position + V(2, 4.5, -15), show.spot.Position + V(0, 4.5, 0))
		end, 55)

		---- keys do nothing behind the scene; Enter / A is a tap, Backspace / B skips ----
		pcall(function()
			ContextActionService:BindActionAtPriority(KEYS, function(_, state, input)
				if state == Enum.UserInputState.Begin then
					local code = input.KeyCode
					if code == Enum.KeyCode.Return or code == Enum.KeyCode.KeypadEnter or code == Enum.KeyCode.Space or code == Enum.KeyCode.ButtonA then
						show.taps += 1
					elseif code == Enum.KeyCode.Backspace or code == Enum.KeyCode.ButtonB then
						show.skipped = true
					end
				end
				return Enum.ContextActionResult.Sink
			end, false, Enum.ContextActionPriority.High.Value + 1000, table.unpack(Title.KEYS))
		end)
		later(function()
			ContextActionService:UnbindAction(KEYS)
		end)

		---- every frame: actor, scene, water, then the camera ----
		local viewSize = Vector2.zero
		local scanAt = os.clock() + 0.4
		RunService:BindToRenderStep(STEP, Enum.RenderPriority.Camera.Value + 1, function(dt)
			local cam = workspace.CurrentCamera
			if not cam or show.closed then
				return
			end
			dt = math.min(dt, 0.1)
			fish.pace = show.pace
			if cam.CameraType ~= Enum.CameraType.Scriptable then
				cam.CameraType = Enum.CameraType.Scriptable
			end
			local now = os.clock()
			pcall(actor.step, dt)
			for _, fn in table.clone(ticks) do
				local fine, why = pcall(fn, dt)
				if not fine then
					local i = table.find(ticks, fn)
					if i then
						table.remove(ticks, i)
					end
					warn("[CatchStage] " .. tostring(why))
				end
			end
			for i = #movers, 1, -1 do
				if not movers[i].step(dt * show.pace) then
					table.remove(movers, i)
				end
			end
			if show.closed then
				return -- (a tick may have closed it)
			end
			if shot then
				local fine, cf, fov = pcall(shot, now - shotAt, dt)
				if fine and typeof(cf) == "CFrame" and cf.Position == cf.Position then
					-- never under water: the whole look would change
					local low = SEA + 0.9 - cf.Position.Y
					if low > 0 then
						cf += V(0, low, 0)
					end
					local left = 1 - (now - shake.at) / shake.secs
					if shake.size > 0 and left > 0 then
						local m = math.rad(shake.size) * left * left
						cf *= CFrame.Angles(math.noise(now * 23, 0.3) * m, math.noise(4.7, now * 21) * m, math.noise(now * 17, 9.1) * m * 0.7)
					end
					cam.CFrame = cf
					cam.FieldOfView = math.clamp((fov or shotFov or 62) :: number, 15, 115)
				end
			end
			local lit = if lampFor <= 0 then 1 else smooth((now - lampAt) / lampFor)
			for name, goal in lampTo :: any do
				show.lamps[name] = lampFrom[name] + (goal - lampFrom[name]) * lit
			end
			light(show)
			if now >= scanAt then
				scanAt = now + 0.4
				veil.scan() -- somebody may sail in
			end
			if cam.ViewportSize ~= viewSize then
				viewSize = cam.ViewportSize
				fit.Scale = math.clamp(math.min(viewSize.X / 1060, viewSize.Y / 660), 0.3, 1.8)
				cornerFit.Scale = math.clamp(viewSize.Y / 760, 0.6, 1.2)
				local _, right, bottom = Ui.safeGap(cover)
				corner.Position = UDim2.new(1, -right, 1, -bottom)
			end
		end)
		later(function()
			RunService:UnbindFromRenderStep(STEP)
		end)
	end)
	if not built then
		warn("[CatchStage] " .. tostring(err))
		show.close()
		if not fish.model.Parent then
			fish.destroy() -- (in case it broke before the clean-up knew about it)
		end
		actor.model:Destroy()
		return nil
	end
	-- last safety net: no show lasts this long
	local guard = task.delay(90, function()
		show.close()
	end)
	later(function()
		if coroutine.running() ~= guard then
			pcall(task.cancel, guard)
		end
	end)
	return show
end

return CatchStage
