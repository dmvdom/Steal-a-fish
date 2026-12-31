-- Egg opening, anime style: the egg drops in and acts (shared/HatchClips, keyed in Blender), three
-- crack hits, manga impact frames at the burst (client/Impact), the shell opens in a burst of light
-- and water, the newborn peeks out, shoots up and comes at you, its rarity slams in letter by letter,
-- then the quality reel. Commons are quick and tappable; rare grades get longer and wilder.
-- After that the show moves into the world (`finale`): you hold the fish up on the catch stage and it
-- grows to its real size (client/CatchStage, client/SizeUp); Mythics and Secrets get a cutscene first
-- (client/RareCatch), all others a short catch of their own (client/CatchMoves). Where the stage can't open, the fish grows right here in the overlay.
--
-- How it is built: one RenderStepped loop (`tick`) draws everything from the table `S` (the hatch
-- on screen now). `sequence` is the script of the show and only changes values in S. Bumping
-- `token` cancels a show: the sequence stops at its next wait. close() always cleans up fully.
-- Studio test: the player attribute FlatReveal = true skips the stage.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local TextService = game:GetService("TextService")
local Debris = game:GetService("Debris")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Format = require(Shared.Format)
local FishBuilder = require(Shared.FishBuilder)
local ClamBuilder = require(Shared.ClamBuilder)
local Clips: any = require(Shared.HatchClips)
local Look = require(Shared.Look)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Effects = require(script.Parent.Effects)
local Impact = require(script.Parent.Impact)

local Roll = {}

local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local LOW = Look.isLowEnd()
local RARITY_SHOUT = { Epic = "EPIC!", Legendary = "LEGENDARY!", Mythic = "MYTHIC!!", Secret = "SECRET!!!" }

-- level: 0 Common, 1 Uncommon, 2 Rare, 3 Epic, 4 Legendary, 5 Mythic, 6 Secret. A special quality
-- raises it (the build-up hints that something is coming before the reel tells you what).
local MUTATION_LEVEL = { [0] = 0, [1] = 2, [2] = 3, [3] = 4, [4] = 5 }
local FRAMES = { [0] = 1, [1] = 1, [2] = 2, [3] = 3, [4] = 3, [5] = 4, [6] = 5 }
local BURST_WORD = { [2] = "CRACK!", [3] = "KRAK!", [4] = "KA-BOOM!", [5] = "KRA-KOOM!", [6] = "KRA-KA-THOOM!" }

local BG_TOP, BG_MID, BG_LOW = rgb(10, 36, 78), rgb(14, 78, 108), rgb(5, 12, 36)

---------------------------------------------------------------------------
-- Sound: client/Sfx and client/Music are looked up when first needed, and nothing they do can
-- break a hatch (own thread, pcall).
---------------------------------------------------------------------------
local function callModule(moduleName: string, fnName: string, ...: any)
	local args = table.pack(...)
	task.spawn(function()
		local inst = script.Parent:FindFirstChild(moduleName)
		if not inst then
			return
		end
		pcall(function()
			local fn = require(inst)[fnName]
			if fn then
				fn(table.unpack(args, 1, args.n))
			end
		end)
	end)
end
local function sfx(name: string, volume: number?, pitch: number?)
	callModule("Sfx", "play", name, { volume = volume, pitch = pitch })
end
local function duck(amount: number, seconds: number?)
	callModule("Music", "duck", amount, seconds)
end
local function unduck()
	callModule("Music", "unduck")
end
-- The world part of the show is looked up when needed too: whatever is broken in there, the egg still opens.
local function optional(moduleName: string): any
	local inst = script.Parent:FindFirstChild(moduleName)
	if not inst then
		return nil
	end
	local ok, mod = pcall(require, inst)
	if not ok then
		warn("[Roll] " .. moduleName .. ": " .. tostring(mod))
	end
	return if ok and type(mod) == "table" then mod else nil
end

---------------------------------------------------------------------------
-- The screen
---------------------------------------------------------------------------
local gui = Ui.new("ScreenGui", {
	Name = "Roll",
	ResetOnSpawn = false,
	DisplayOrder = 10,
	Enabled = false,
	ScreenInsets = Enum.ScreenInsets.None, -- right to the edges, past the notch
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Parent = Players.LocalPlayer:WaitForChild("PlayerGui"),
})
local overlay = Ui.new("Frame", { Name = "Overlay", BackgroundColor3 = WHITE, BackgroundTransparency = 0.04, BorderSizePixel = 0, Active = true, Size = UDim2.fromScale(1, 1), Parent = gui })
local bgGradient = Ui.new("UIGradient", { Rotation = 90, Color = ColorSequence.new(BG_TOP, BG_LOW), Parent = overlay })

-- everything that shakes sits on the stage; the background stays put so no edge ever shows
local stage = Ui.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = gui })
local function layer(name: string, z: number): Frame
	return Ui.new("Frame", { Name = name, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = z, Parent = stage })
end
local backLayer = layer("Back", 1) -- backdrops, wiped after every hatch
local dustLayer = layer("Dust", 2)
local lineLayer = layer("Lines", 3)
local frontLayer = layer("Front", 12) -- dust and petals in front of the fish
-- a square as tall as the screen: x and y mean the same distance in here
local centerBox = Ui.new("Frame", {
	Name = "Center",
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.5),
	Size = UDim2.fromScale(1, 1),
	SizeConstraint = Enum.SizeConstraint.RelativeYY,
	BackgroundTransparency = 1,
	ZIndex = 2,
	Parent = stage,
})
-- (the light beams; it follows the egg around)
local leakBox = Ui.new("Frame", { Name = "Leaks", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = centerBox })

-- soft glow behind the egg / fish: stacked discs
local glow = Ui.new("Frame", { Name = "Glow", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 1, Parent = centerBox })
local glowScale = Ui.new("UIScale", { Scale = 0.5, Parent = glow })
local glowDiscs: { Frame } = {}
for i = 1, 7 do
	local d = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1.12 - i * 0.14, 1.12 - i * 0.14),
		BackgroundTransparency = 0.9,
		BorderSizePixel = 0,
		Parent = glow,
	})
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = d })
	table.insert(glowDiscs, d)
end
local floorShadow = Ui.new("Frame", {
	Name = "Floor",
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.77),
	Size = UDim2.fromScale(0.44, 0.075),
	BackgroundColor3 = rgb(2, 6, 20),
	BackgroundTransparency = 0.5,
	BorderSizePixel = 0,
	ZIndex = 1,
	Parent = centerBox,
})
Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = floorShadow })
-- the darker spot right where the egg touches the ground
local contact = Ui.new("Frame", { Name = "Contact", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.62, 0.62), BackgroundColor3 = rgb(1, 3, 12), BackgroundTransparency = 0.5, BorderSizePixel = 0, Parent = floorShadow })
Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = contact })

-- the 3D view fills the whole screen, so nothing that flies at you gets cut off
local viewport = Ui.new("ViewportFrame", {
	Name = "View",
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.5),
	Size = UDim2.fromScale(1, 1),
	BackgroundTransparency = 1,
	Ambient = rgb(128, 132, 156), -- soft enough that pale eggs keep their shape
	LightColor = rgb(232, 226, 212),
	LightDirection = Vector3.new(-0.5, -1, 0.9),
	ZIndex = 6,
	Parent = stage,
})
local FOV = 40
local VIEW = 2 * math.tan(math.rad(FOV / 2)) -- studs of height you see one stud away
local camera = Ui.new("Camera", { FieldOfView = FOV, Parent = viewport })
viewport.CurrentCamera = camera

-- darker edges pull the eye to the middle
local vignette = layer("Vignette", 5)
for i, v in {
	{ UDim2.fromScale(0, 0), UDim2.fromScale(1, 0.3), 90 },
	{ UDim2.fromScale(0, 0.7), UDim2.fromScale(1, 0.3), 270 },
	{ UDim2.fromScale(0, 0), UDim2.fromScale(0.25, 1), 0 },
	{ UDim2.fromScale(0.75, 0), UDim2.fromScale(0.25, 1), 180 },
} do
	local f = Ui.new("Frame", { Position = v[1], Size = v[2], BackgroundColor3 = rgb(2, 4, 16), BorderSizePixel = 0, ZIndex = i, Parent = vignette })
	Ui.new("UIGradient", { Rotation = v[3], Transparency = NumberSequence.new(0.45, 1), Parent = f })
end

-- cinema bars for the big ones
local bars: { Frame } = {}
for i = 1, 2 do
	table.insert(bars, Ui.new("Frame", {
		Name = "Bar",
		AnchorPoint = Vector2.new(0, if i == 1 then 1 else 0),
		Position = UDim2.fromScale(0, if i == 1 then 0 else 1),
		Size = UDim2.fromScale(1, 0.085),
		BackgroundColor3 = rgb(4, 3, 10),
		BorderSizePixel = 0,
		ZIndex = 30,
		Parent = gui,
	}))
end
local function setBars(on: boolean)
	local info = TweenInfo.new(0.4, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
	TweenService:Create(bars[1], info, { Position = UDim2.fromScale(0, if on then 0.085 else 0) }):Play()
	TweenService:Create(bars[2], info, { Position = UDim2.fromScale(0, if on then 0.915 else 1) }):Play()
end

-- words
local TEXT_Z = 14
local shoutRow = Ui.new("Frame", { Name = "Shout", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.17), Size = UDim2.fromScale(0.9, 0.17), BackgroundTransparency = 1, ZIndex = TEXT_Z, Parent = stage })
local hintLabel = Ui.label({ Name = "Hint", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.17), Size = UDim2.fromScale(0.6, 0.075), ZIndex = TEXT_Z, Visible = false, Parent = stage })
local nameLabel = Ui.label({ Name = "FishName", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.79), Size = UDim2.fromScale(0.5, 0.095), ZIndex = TEXT_Z, Visible = false, Parent = stage })
local oddsLabel = Ui.label({ Name = "Odds", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.867), Size = UDim2.fromScale(0.5, 0.052), ZIndex = TEXT_Z, Visible = false, Parent = stage })
local incomeLabel = Ui.label({ Name = "Income", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.925), Size = UDim2.fromScale(0.3, 0.052), TextColor3 = rgb(130, 255, 130), ZIndex = TEXT_Z, Visible = false, Parent = stage })
local newLabel = Ui.label({ Name = "New", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.27, 0.71), Size = UDim2.fromScale(0.12, 0.08), Text = "NEW!", TextColor3 = rgb(255, 230, 60), Rotation = -10, ZIndex = TEXT_Z + 1, Visible = false, Parent = stage })

-- quality reel
local luckLabel = Ui.label({ Name = "Luck", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.85, 0.295), Size = UDim2.fromScale(0.18, 0.06), TextColor3 = rgb(255, 230, 60), ZIndex = TEXT_Z, Visible = false, Parent = stage })
local reel = Ui.panel({ Name = "Reel", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.85, 0.5), Size = UDim2.fromScale(0.17, 0.34), ClipsDescendants = true, ZIndex = TEXT_Z, Visible = false, Parent = stage }, rgb(20, 35, 60))
local reelScale = Ui.new("UIScale", { Parent = reel })
local strip = Ui.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 1, Parent = reel })
local highlight = Ui.new("Frame", {
	AnchorPoint = Vector2.new(0.5, 0.5),
	Position = UDim2.fromScale(0.5, 0.5),
	Size = UDim2.new(1, -8, 0.2, 0),
	BackgroundColor3 = WHITE,
	BackgroundTransparency = 1,
	ZIndex = 3,
	Parent = reel,
})
local highlightStroke = Ui.stroke(4, rgb(255, 220, 60))
highlightStroke.Parent = highlight
Ui.corner(8).Parent = highlight

local ROW = 0.2 -- each reel row is 20% of the reel height
local REPEATS = 8
for r = 0, REPEATS - 1 do
	for i, m in Config.Mutations do
		local idx = r * #Config.Mutations + (i - 1)
		Ui.label({ Position = UDim2.fromScale(0.05, idx * ROW), Size = UDim2.fromScale(0.9, ROW * 0.85), Text = m.name, TextColor3 = m.color, ZIndex = 2, Parent = strip })
	end
end

-- impact frames cover everything except the skip button
local impactLayer = Ui.new("Frame", { Name = "Impact", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 40, Parent = gui })
-- one flat colour over everything: the cut from here to the catch stage
local wipe = Ui.new("Frame", { Name = "Wipe", BackgroundColor3 = WHITE, BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 45, Visible = false, Parent = gui })
-- tapping anywhere: skips a plain hatch, or moves on once the show is over
local tapCatcher = Ui.new("TextButton", { Name = "Tap", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 50, Visible = false, Parent = gui })
local tapHint = Ui.label({ Name = "TapHint", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 20, 1, -16), Size = UDim2.fromOffset(170, 26), Text = "tap to skip", TextTransparency = 0.25, TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 51, Visible = false, Parent = gui })
local skipButton = Ui.button({ Name = "Skip", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -20, 1, -16), Size = UDim2.fromOffset(150, 46), Text = "SKIP", ZIndex = 52 }, rgb(90, 110, 140))
-- Ui.button owns the UIScale inside it (press animation), so the phone scale goes on a holder
local corner = Ui.new("Frame", { Name = "Corner", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1), Size = UDim2.fromOffset(190, 80), ZIndex = 52, Parent = gui })
local cornerScale = Ui.new("UIScale", { Parent = corner })
local tapScale = Ui.new("UIScale", { Parent = tapHint })
skipButton.Parent = corner

---------------------------------------------------------------------------
-- State
---------------------------------------------------------------------------
type Bit = { frame: Frame, corner: UICorner, x: number, y: number, vx: number, vy: number, rot: number, vr: number, age: number, life: number, grav: number, sway: number, alpha: number }
type Shot = { turn: CFrame, d: number, x: number, y: number, top: number, tall: number } -- one way to film a creature, see shot()
type Posed = {
	model: Model,
	parts: { BasePart },
	rels: { CFrame },
	sizes: { Vector3 },
	center: Vector3,
	size: Vector3,
	tall: number,
	wide: number,
	kind: string?,
	weights: { number }?,
	poser: any?, -- the swim of the creatures in the world (client/Animator)
	long: boolean?, -- eels and serpents
	hero: Shot?,
	climb: Shot?,
	face: Shot?,
	phase: number?,
	bend: Vector3?,
}

local token = 0
local S: any = nil -- the hatch on screen, nil when closed
local stageShow: any = nil -- the second half of the show, on the catch stage
local tickConn: RBXScriptConnection? = nil
local serving, lastTicket = 1, 0 -- hatches wait in line with tickets
local MAX_WAITING = 6

local function waitingCount(): number
	return math.max(0, lastTicket - serving)
end

local function lerpColor(a: Color3, b: Color3, k: number): Color3
	return a:Lerp(b, math.clamp(k, 0, 1))
end

local function setGlow(color: Color3)
	for i, d in glowDiscs do
		d.BackgroundColor3 = color:Lerp(WHITE, (i - 1) * 0.07)
	end
end

---------------------------------------------------------------------------
-- 2D bits: one small pool of frames for dust, embers, petals, bubbles and confetti
---------------------------------------------------------------------------
local MAX_BITS = if LOW then 26 else 72
local bitsLive: { Bit } = {}
local bitsFree: { Bit } = {}
local bitsMade = 0

-- o: x, y (0..1 of the screen), n, spread, speed (screens/s), angle (radians) + cone, size (px at
-- 720p), color or colors, life, grav, sway, spin, round (0..0.5), stretch, front, alpha
local function emit(o: { [string]: any })
	local h = math.max(overlay.AbsoluteSize.Y, 200) / 720
	local aspect = math.max(overlay.AbsoluteSize.X, 1) / math.max(overlay.AbsoluteSize.Y, 1)
	for _ = 1, o.n or 1 do
		local b: Bit? = table.remove(bitsFree)
		if not b then
			if bitsMade >= MAX_BITS then
				return
			end
			bitsMade += 1
			local f = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), BorderSizePixel = 0, Visible = false })
			b = { frame = f, corner = Ui.new("UICorner", { CornerRadius = UDim.new(0, 0), Parent = f }), x = 0, y = 0, vx = 0, vy = 0, rot = 0, vr = 0, age = 0, life = 1, grav = 0, sway = 0, alpha = 0 }
		end
		local bit = b :: Bit
		local a = (o.angle or 0) + (math.random() - 0.5) * (o.cone or math.pi * 2)
		local v = (o.speed or 0.3) * (0.5 + math.random() * 0.8)
		bit.x = (o.x or 0.5) + (math.random() - 0.5) * (o.spread or 0) * (o.wide or 1)
		bit.y = (o.y or 0.5) + (math.random() - 0.5) * (o.spread or 0)
		bit.vx = math.cos(a) * v / aspect
		bit.vy = math.sin(a) * v
		bit.rot = math.random(0, 360)
		bit.vr = (math.random() - 0.5) * (o.spin or 200)
		bit.age = 0
		bit.life = (o.life or 1) * (0.7 + math.random() * 0.6)
		bit.grav = o.grav or 0
		bit.sway = o.sway or 0
		bit.alpha = o.alpha or 0
		local s = (o.size or 10) * (0.6 + math.random() * 0.8) * h
		bit.frame.Size = UDim2.fromOffset(math.max(2, s), math.max(2, s * (o.stretch or 1)))
		bit.frame.BackgroundColor3 = if o.colors then o.colors[math.random(1, #o.colors)] else o.color or WHITE
		bit.corner.CornerRadius = UDim.new(o.round or 0, 0)
		bit.frame.Position = UDim2.fromScale(bit.x, bit.y)
		bit.frame.BackgroundTransparency = bit.alpha
		bit.frame.Visible = true
		bit.frame.Parent = if o.front then frontLayer else dustLayer
		table.insert(bitsLive, bit)
	end
end
local function freeBit(i: number)
	local b = bitsLive[i]
	b.frame.Visible = false
	bitsLive[i] = bitsLive[#bitsLive]
	bitsLive[#bitsLive] = nil
	table.insert(bitsFree, b)
end

local function updateBits(dt: number, t: number)
	for i = #bitsLive, 1, -1 do
		local b = bitsLive[i]
		b.age += dt
		if b.age >= b.life or b.y > 1.15 or b.y < -0.2 then
			freeBit(i)
		else
			b.vy += b.grav * dt
			b.x += (b.vx + math.sin(t * 2.2 + b.rot) * b.sway) * dt
			b.y += b.vy * dt
			b.rot += b.vr * dt
			local f = b.frame
			f.Position = UDim2.fromScale(b.x, b.y)
			f.Rotation = b.rot
			local left = 1 - b.age / b.life
			f.BackgroundTransparency = if left < 0.35 then 1 - (1 - b.alpha) * left / 0.35 else b.alpha
		end
	end
end

-- a shock ring racing out from the middle
local function ring(color: Color3, size: number, thickness: number, dur: number)
	local f = Ui.new("Frame", { Name = "Ring", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.08, 0.08), BackgroundTransparency = 1, ZIndex = 3, Parent = centerBox })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	local stroke = Ui.new("UIStroke", { Color = color, Thickness = thickness * math.max(overlay.AbsoluteSize.Y, 200) / 720, Transparency = 0.05, Parent = f })
	local info = TweenInfo.new(dur, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)
	TweenService:Create(f, info, { Size = UDim2.fromScale(size, size) }):Play()
	TweenService:Create(stroke, TweenInfo.new(dur, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Thickness = 0, Transparency = 0.6 }):Play()
	Debris:AddItem(f, dur + 0.05)
end

-- a ring of water running out over the ground, where the egg came down
local function ripple(x: number, y: number, size: number, dur: number)
	local f = Ui.new("Frame", { Name = "Ripple", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(x, y), Size = UDim2.fromScale(size * 0.45, size * 0.08), BackgroundTransparency = 1, ZIndex = 1, Parent = centerBox })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	local stroke = Ui.new("UIStroke", { Color = rgb(190, 235, 255), Thickness = 4 * math.max(overlay.AbsoluteSize.Y, 200) / 720, Transparency = 0.25, Parent = f })
	local info = TweenInfo.new(dur, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	TweenService:Create(f, info, { Size = UDim2.fromScale(size, size * 0.17) }):Play()
	TweenService:Create(stroke, info, { Thickness = 0, Transparency = 1 }):Play()
	Debris:AddItem(f, dur + 0.05)
end

---------------------------------------------------------------------------
-- Models in the view
---------------------------------------------------------------------------
local EGG_TURN = CFrame.Angles(0, math.rad(200), 0) -- the nicer side of the egg
-- remember every part's place, so the model can be squashed or can swim without any physics
local function prepare(model: Model): Posed
	model:PivotTo(CFrame.new())
	local cf, size = model:GetBoundingBox()
	local kind = model:GetAttribute("AnimKind")
	local out: Posed = { model = model, parts = {}, rels = {}, sizes = {}, center = cf.Position, size = size, tall = 0, wide = 0, kind = kind, weights = nil }
	local weights, moving = {}, false
	for _, d in model:GetDescendants() do
		if d:IsA("WeldConstraint") then
			d:Destroy()
		elseif d:IsA("BasePart") then
			d.Anchored = true
			if d.Material == Enum.Material.ForceField then
				d.Material = Enum.Material.SmoothPlastic -- ForceField hardly shows in a ViewportFrame
				d.Reflectance = 0.15
			end
			table.insert(out.parts, d)
			table.insert(out.rels, d.CFrame)
			table.insert(out.sizes, d.Size)
			local w = d:GetAttribute("Bend") or d:GetAttribute("Flap") or d:GetAttribute("Sway") or 0
			if type(w) ~= "number" or d:GetAttribute("Arm") then
				w = 0
			end
			table.insert(weights, w)
			moving = moving or w > 0.01
		end
	end
	if moving and kind and not LOW then
		out.weights = weights
	end
	return out
end

-- cf places the model's pivot; tall and wide are how much it is stretched (0 = its own shape)
local SHAPE_STEP = if LOW then 0.07 else 0.008 -- (weak devices reshape the shell in fewer steps)
local function poseEgg(egg: Posed, cf: CFrame, tall: number, wide: number)
	tall, wide = math.round(tall / SHAPE_STEP) * SHAPE_STEP, math.round(wide / SHAPE_STEP) * SHAPE_STEP
	egg.model:PivotTo(cf)
	if tall == egg.tall and wide == egg.wide then
		return -- the same shape as last time: the whole shell just moves
	end
	egg.tall, egg.wide = tall, wide
	local scale = Vector3.new(1 + wide, 1 + tall, 1 + wide)
	for i, p in egg.parts do
		local rel = egg.rels[i]
		p.Size = egg.sizes[i] * scale
		p.CFrame = cf * CFrame.new(rel.Position * scale) * rel.Rotation
	end
end

-- a light swim in place: tails swish, wings flap, tentacles sway
local function poseFish(fish: Posed, cf: CFrame, t: number)
	local w = fish.weights
	local base = cf * CFrame.new(-fish.center)
	if not w then
		for i, p in fish.parts do
			p.CFrame = base * fish.rels[i] -- from the rest pose: bendBody bends the parts again every frame
		end
		return
	end
	local len, wide = fish.size.Z, fish.size.X
	for i, p in fish.parts do
		local rel = fish.rels[i]
		local k = w[i]
		if k > 0.01 then
			local off
			if fish.kind == "top" then
				off = Vector3.new(0, math.sin(t * 4.2 - k * 1.5) * k * wide * 0.09, 0)
			elseif fish.kind == "front" then
				off = Vector3.new(math.sin(t * 3 - k * 2.2) * k * wide * 0.05, 0, 0)
			else
				off = Vector3.new(math.sin(t * 6.5 - k * 2.4) * k * len * 0.055, 0, 0)
			end
			p.CFrame = base * CFrame.new(off) * rel
		else
			p.CFrame = base * rel
		end
	end
end

local function cameraDistance(size: Vector3): number
	local m = math.max(size.X, size.Y, size.Z)
	local view = overlay.AbsoluteSize
	local aspect = if view.Y > 1 then view.X / view.Y else 16 / 9
	-- the model takes up about half of the screen height (further back on tall, narrow screens)
	return math.max(m, 2) * 2.55 * math.max(1, 1.05 / aspect) + 0.6
end

-- where a point of the view lands on the screen: x and y from the top left corner of centerBox
local function onScreen(p: Vector3): (number, number)
	local v = camera.CFrame:PointToObjectSpace(p)
	local k = 1 / (VIEW * math.max(-v.Z, 0.1))
	return 0.5 + v.X * k, 0.5 - v.Y * k
end

---------------------------------------------------------------------------
-- Filming the newborn: every creature is framed by its own shape
---------------------------------------------------------------------------
local CAMERA_TILT = CFrame.lookAt(Vector3.new(0, 0.1, -1), Vector3.zero).Rotation
local RIM, FLOOR = -0.04, -0.1 -- the open lower shell on the screen: its edge, and how deep a tail may go

-- Turned like `turn`, how far away does it have to be to cover at most w x h of the screen (1 = the
-- screen's height)? Also gives its middle and its top there, in studs from its own centre, and how
-- much of the screen's height it takes.
local function shot(points: { Vector3 }, turn: CFrame, w: number, h: number): Shot
	local rot = CAMERA_TILT:Inverse() * turn
	local X, Y, Z = {}, {}, {}
	local near = 0
	for i, p in points do
		local q = rot * p
		X[i], Y[i], Z[i] = q.X, q.Y, -q.Z -- Z = further away from you
		near = math.min(near, -q.Z)
	end
	local d = 0.5 - near + 20
	local x0, x1, y0, y1 = 0, 0, 0, 0
	for _ = 1, 9 do
		x0, x1, y0, y1 = math.huge, -math.huge, math.huge, -math.huge
		for i, z in Z do
			local k = 1 / (VIEW * (d + z))
			local x, y = X[i] * k, Y[i] * k
			x0, x1, y0, y1 = math.min(x0, x), math.max(x1, x), math.min(y0, y), math.max(y1, y)
		end
		local need = math.max((x1 - x0) / w, (y1 - y0) / h)
		if math.abs(need - 1) < 0.01 then
			break
		end
		d = math.max(d * need, 0.5 - near)
	end
	local unit = VIEW * d
	return { turn = turn, d = d, x = (x0 + x1) / 2 * unit, y = (y0 + y1) / 2 * unit, top = y1 * unit, tall = y1 - y0 }
end

-- the three shots of the hatch: climbing out of the shell, nose to nose with you, and the hero shot
local function film(fish: Posed)
	local view = overlay.AbsoluteSize
	local aspect = if view.Y > 1 then view.X / view.Y else 16 / 9
	local points = {}
	local size = fish.size
	local corners = #fish.parts <= 70 -- (pixel creatures are made of many tiny blocks: their middles will do)
	for i, p in fish.parts do
		-- (the whip tail of a ray may leave the picture: the body is what you want to see)
		local tail = fish.kind == "top" and fish.sizes[i].X < size.X * 0.12 and fish.rels[i].Position.Z > size.Z * 0.1
		if p.Transparency < 0.95 and not tail then
			local rel, half = fish.rels[i] - fish.center, fish.sizes[i] / 2
			if corners then
				for c = 0, 7 do
					table.insert(points, rel * Vector3.new(if c % 2 == 0 then half.X else -half.X, if c % 4 < 2 then half.Y else -half.Y, if c < 4 then half.Z else -half.Z))
				end
			else
				table.insert(points, rel.Position)
			end
		end
	end
	if #points == 0 then
		table.insert(points, Vector3.one)
	end
	local ratio = size.Z / math.max(size.X, size.Y, 0.1)
	local side = fish.kind ~= "top" and fish.kind ~= "front"
	fish.long = side and ratio > 3.4
	local slim = if fish.long then math.clamp((ratio - 3.4) / 3.6, 0, 1) else 0
	local hero, climb, face
	if fish.kind == "top" then
		-- rays tip their back to you, so you see the wings; thick ones (turtles) less, so you see the face
		local thick = size.Y > math.max(size.X, size.Z) * 0.24
		hero = CFrame.Angles(math.rad(if thick then -38 else -54), math.rad(if thick then 36 else 30), 0)
		climb = CFrame.Angles(math.rad(-72), math.pi, 0)
		face = CFrame.Angles(math.rad(-18), 0, 0)
	elseif not side then
		-- jellies, octopuses, crabs: face on, in the middle
		hero = CFrame.Angles(math.rad(-6), 0.2, 0)
		climb = CFrame.Angles(math.rad(8), 0, 0)
		face = CFrame.Angles(math.rad(-14), 0, 0)
	else
		-- three-quarter view: the thinner it is, the more it comes towards you (which makes it look bigger)
		-- round ones (jellies, octopuses, crabs, puffers) turn their face to you, or you'd only see a cheek
		local round = math.clamp((size.X / math.max(size.Z, 0.1) - 0.6) / 0.4, 0, 1)
		local near = math.rad(if fish.long then 38 + 12 * slim else 28 + 30 * round)
		hero = CFrame.Angles(0, math.rad(90) - near, 0) * CFrame.Angles(math.rad(if fish.long then 8 else 5), 0, math.rad(if fish.long then -26 else -9))
		-- it comes out nose first; the ones that stand upright anyway (seahorses) just rise
		climb = if size.Y > size.Z * 1.4 then hero else CFrame.Angles(math.rad(90), 0, math.rad(90))
		face = CFrame.Angles(math.rad(-7), 0, 0)
	end
	fish.hero = shot(points, hero, (if fish.long then 0.66 elseif fish.kind == "front" then 0.52 else 0.54) * aspect, 0.55)
	fish.climb = shot(points, climb, math.min(0.44, 0.8 * aspect) * S.far, (if fish.long then 1.5 else 0.62) * S.far)
	fish.face = shot(points, face, math.min(0.95, 0.9 * aspect), 0.72 - 0.3 * slim)
end

-- a creature ready to hatch: scaled to fit into the open shell, filmed, and able to swim
local function newborn(model: Model): Posed
	local fish = prepare(model)
	film(fish)
	local grow = math.clamp(S.shellDist * 1.2 / (fish.climb :: Shot).d, 0.1, 10)
	if math.abs(grow - 1) > 0.02 then
		model:ScaleTo(model:GetScale() * grow)
		fish = prepare(model)
		film(fish)
	end
	local ok, poser = pcall(function()
		return (require(script.Parent.Animator) :: any).poser(model)
	end)
	fish.poser = if ok then poser else nil -- without it poseFish still gives it a light swim
	return fish
end

-- Long bodies move in an S you can see from where you are (their own wave goes sideways, which is
-- straight at the camera from here), `much` of their length to each side. While it is still in the
-- shell, the part behind `free` studs from the nose stays coiled up: squeezed to `bunch` of its length,
-- and past `hide` not shown at all.
local WAVES = math.pi * 2 * 0.95
local function bendBody(fish: Posed, base: CFrame, much: number, bunch: number, free: number, hide: number)
	local len, center, bend, phase = fish.size.Z, fish.center, fish.bend :: Vector3, fish.phase :: number
	local axis = Vector3.zAxis:Cross(bend)
	for _, p in fish.parts do
		local cf = base:ToObjectSpace(p.CFrame)
		local at = cf.Position - center
		local z = at.Z
		if z + len / 2 > hide then
			p.CFrame = CFrame.new(0, 0, 5000)
			continue
		end
		local u = math.clamp(z / len + 0.5, 0, 1)
		local ph, swing = WAVES * u - phase, 0.45 + 0.55 * u -- the tail swings wider than the head
		if bunch < 1 and z + len / 2 > free then
			z = free + (z + len / 2 - free) * bunch - len / 2
			swing *= bunch
		end
		local slope = math.atan(much * (0.55 * math.sin(ph) + swing * WAVES * math.cos(ph)))
		local off = at:Dot(bend)
		local flat = at - bend * off - Vector3.zAxis * at.Z
		local pos = flat + Vector3.zAxis * (z - off * math.sin(slope)) + bend * (much * len * swing * math.sin(ph) + off * math.cos(slope))
		p.CFrame = base * (CFrame.new(center + pos) * CFrame.fromAxisAngle(axis, slope) * cf.Rotation)
	end
end

---------------------------------------------------------------------------
-- The shell in pieces
---------------------------------------------------------------------------
-- The egg comes apart: the lower shell stays standing, open and full of light, the cap flips off the
-- top and the sides burst away (all of it waits until S.holdShards is off).
local function shatter(light: Color3)
	local egg = S.egg :: Posed?
	if not egg then
		return
	end
	S.egg = nil
	local high, reach = egg.size.Y, math.max(egg.size.X, egg.size.Z) / 2
	local stand = CFrame.new(0, -high / 2, 0) * EGG_TURN
	poseEgg(egg, stand, 0, 0)
	local bowl = Instance.new("Model")
	bowl.Name = "Bowl"
	-- how wide the shell itself is where it breaks (some eggs wear rings and fins that stick out)
	local wall = reach * 0.45
	for i, part in egg.parts do
		local rel = egg.rels[i].Position
		if part.Name == "Shell" and math.abs(rel.Y / high - 0.35) < 0.1 then
			wall = math.max(wall, math.sqrt(rel.X ^ 2 + rel.Z ^ 2))
		end
	end
	for i, part in egg.parts do
		local rel = egg.rels[i].Position
		if part.Name == "Body" then
			part:Destroy() -- the little fish you could see inside some shells: that is the one coming out
		elseif part ~= egg.model.PrimaryPart then
			-- a jagged edge outside, lower in the middle so there is room for the light
			local rim = 0.33
			if math.sqrt(rel.X ^ 2 + rel.Z ^ 2) > wall * 0.72 then
				rim = 0.38 + 0.07 * math.sin(math.atan2(rel.Z, rel.X) * 5 + 1)
			end
			local own = part:GetAttribute("Piece") -- a pixel egg knows which of its parts stay standing (6)
			if if own then own == 6 else rel.Y < high * rim then
				part.Parent = bowl
			end
		end
	end
	bowl.WorldPivot = stand
	bowl.Parent = viewport
	local pool = Ui.new("Part", { Name = "Pool", Shape = Enum.PartType.Cylinder, Size = Vector3.new(high * 0.06, wall * 1.8, wall * 1.8), CFrame = CFrame.new(0, high * (0.36 - 0.5), 0) * CFrame.Angles(0, 0, math.pi / 2), Color = light, Material = Enum.Material.Neon, Anchored = true, Parent = bowl })
	S.bowl = { model = bowl, pool = pool, stand = stand, high = high, across = reach * 2.4, age = 0 }

	local force = high * (if S.calm then 1.3 else 1.7)
	for _, piece in egg.model:GetChildren() do
		if piece:IsA("Model") and piece.Name == "Piece" and piece:FindFirstChildWhichIsA("BasePart") then
			local middle = (piece:GetBoundingBox()).Position
			piece.WorldPivot = CFrame.new(middle)
			local cap = middle.Y > high * 0.1 -- (the sides are down to a strip round the middle)
			local vel
			if cap then
				vel = Vector3.new((math.random() - 0.5) * 0.9, 2.8, 1) -- up and over the back
			else
				local side = if middle.X >= 0 then 1 else -1
				local away = math.clamp(math.abs(middle.X) / (reach * 0.5), 0.55, 1)
				-- the ones in front go sideways past you, so they never hide the creature
				vel = Vector3.new(side * (1.3 + away * 0.9 + math.random() * 0.4), 0.7 + math.random() * 0.7, if middle.Z < 0 then -0.5 * away else 0.9)
			end
			piece.Parent = viewport
			table.insert(S.shards, {
				model = piece,
				vel = vel * force,
				spin = if cap then Vector3.new(8 + math.random() * 3, 0, 2) else Vector3.new(math.random() * 10 - 5, math.random() * 8 - 4, math.random() * 14 - 7),
				age = 0,
				life = if cap then 1.25 else 0.95 + math.random() * 0.25,
				drag = 2.1,
				sink = 15,
			})
		end
	end
	egg.model:Destroy()
end

-- small shell chips: they jump off, bounce once and lie still until they are gone
local function chips(n: number, colors: { Color3 }, high: number, reach: number)
	for _ = 1, if LOW then math.ceil(n / 2) else n do
		local a = math.random() * math.pi * 2
		local s = high * (0.02 + math.random() * 0.035)
		local size = Vector3.new(s * (1 + math.random()), s, s * (1 + math.random()))
		local p = Ui.new("Part", { Name = "Chip", Size = size, Color = colors[math.random(1, #colors)], Material = Enum.Material.SmoothPlastic, Anchored = true, CFrame = CFrame.new(math.cos(a) * reach * 0.9, (math.random() - 0.2) * high * 0.4, math.sin(a) * reach * 0.9), Parent = viewport })
		table.insert(S.shards, {
			part = p,
			size = size,
			vel = Vector3.new(math.cos(a), 0.7 + math.random(), math.sin(a) * 0.8 - 0.2) * high * (1 + math.random()),
			spin = Vector3.new(math.random() * 20 - 10, math.random() * 20 - 10, 0),
			age = 0,
			life = 1.1 + math.random() * 0.6,
			drag = 0.9,
			sink = 30,
		})
	end
end

local function updateShards(dt: number)
	for i = #S.shards, 1, -1 do
		local sh = S.shards[i]
		sh.age += dt
		local inst = sh.model or sh.part
		local left = sh.life - sh.age
		if left <= 0 then
			inst:Destroy()
			table.remove(S.shards, i)
		else
			sh.vel = sh.vel * math.exp(-sh.drag * dt) - Vector3.new(0, sh.sink * dt, 0)
			local cf = inst:GetPivot()
			local pos = cf.Position + sh.vel * dt
			if sh.part and S.floorY and pos.Y < S.floorY then
				pos = Vector3.new(pos.X, S.floorY, pos.Z)
				sh.vel = if sh.vel.Y < -2 then Vector3.new(sh.vel.X * 0.45, -sh.vel.Y * 0.35, sh.vel.Z * 0.45) else Vector3.zero
				sh.spin *= 0.35
			end
			inst:PivotTo(CFrame.new(pos) * cf.Rotation * CFrame.Angles(sh.spin.X * dt, sh.spin.Y * dt, sh.spin.Z * dt))
			if left < 0.25 and dt > 0 then -- they shrink away at the end
				if sh.size then
					sh.part.Size = sh.size * math.max(0.05, left / 0.25)
				elseif not LOW then
					sh.model:ScaleTo(math.max(0.05, left / 0.25))
				end
			end
		end
	end
	local bowl = S.bowl
	if bowl then
		bowl.age += dt
		-- it takes the kick of the burst, rocks, and drops away once the creature is out
		local t, down = bowl.age, math.max(0, (S.swimT or 0) - S.swim.Shell)
		if down > 0.75 then
			bowl.model:Destroy()
			S.bowl = nil
			return
		end
		if down > 0 then
			S.floorY = nil -- the ground goes with it
		end
		local kick = if S.calm then 0.4 else 1
		local dip = math.exp(-t * 7) * math.cos(t * 26) * -0.07 * bowl.high * kick
		local rock = math.exp(-t * 4.5) * math.sin(t * 19) * 0.09 * kick
		bowl.model:PivotTo(CFrame.new(0, dip - 4.2 * bowl.high * down * down, 0) * CFrame.Angles(down * 0.7, 0, rock + down * 0.5) * bowl.stand)
		bowl.pool.Transparency = math.clamp(down / 0.15, 0, 1)
		local sx, sy = onScreen(Vector3.new(0, -bowl.high / 2, 0))
		local across = bowl.across / (VIEW * S.dist)
		floorShadow.Position = UDim2.fromScale(sx, sy)
		floorShadow.Size = UDim2.fromScale(across, across * 0.19)
		local fade = math.clamp(down / 0.3, 0, 1)
		floorShadow.BackgroundTransparency = 0.5 + 0.5 * fade
		contact.BackgroundTransparency = 0.5 + 0.5 * fade
	end
end

-- a beam of light leaking out of the shell, growing from the middle outwards; fades again if told to
local function leak(color: Color3, angle: number, length: number, width: number, fadeAfter: number?)
	local function at(len: number)
		return UDim2.fromScale(0.5 + math.sin(angle) * len / 2, 0.5 - math.cos(angle) * len / 2)
	end
	local f = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = at(0.1),
		Size = UDim2.fromScale(width * 0.3, 0.1),
		Rotation = math.deg(angle),
		BackgroundColor3 = color,
		BorderSizePixel = 0,
		Parent = leakBox,
	})
	Ui.new("UIGradient", { Rotation = 90, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.65), NumberSequenceKeypoint.new(1, 0.2) }), Parent = f })
	TweenService:Create(f, TweenInfo.new(0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = at(length), Size = UDim2.fromScale(width, length) }):Play()
	if fadeAfter then
		TweenService:Create(f, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, fadeAfter), { BackgroundTransparency = 1 }):Play()
	end
end

local function hueColors(): { Color3 }
	local out = {}
	for i = 0, 6 do
		table.insert(out, Color3.fromHSV(i / 7, 0.65, 1))
	end
	return out
end

---------------------------------------------------------------------------
-- Rarity slam: big letters that hit the screen one after another
---------------------------------------------------------------------------
local function clearShout()
	shoutRow:ClearAllChildren()
	if S then
		S.letters = nil
	end
end

-- yields until the last letter has landed; stops early if the show was cancelled
local function slam(my: number, text: string, color: Color3, rainbow: boolean, level: number)
	clearShout()
	local calm = S.calm
	local chars = {}
	for _, code in utf8.codes(text) do
		table.insert(chars, utf8.char(code))
	end
	local box = shoutRow.AbsoluteSize
	local size = math.clamp(math.floor(box.Y * 0.95), 12, 100) -- 100 is the biggest TextSize
	local widths, total = {}, 0
	local function measure()
		total = 0
		for i, ch in chars do
			widths[i] = TextService:GetTextSize(ch, size, Ui.FONT, Vector2.new(1000, 1000)).X
			total += widths[i]
		end
	end
	measure()
	if total > box.X * 0.95 then
		size = math.max(10, math.floor(size * box.X * 0.95 / total))
		measure()
	end
	-- on big screens letters are drawn at 100 and scaled up from there
	local grow = math.clamp(box.Y * 0.95 / size, 1, math.max(1, box.X * 0.95 / math.max(total, 1)))
	local letters = {}
	S.letters = letters
	S.shoutHeight = box.Y
	local gap = if level <= 1 then 0.022 elseif level <= 3 then 0.045 else 0.06
	local x = -total * grow / 2
	for i, ch in chars do
		local w = widths[i] * grow
		if ch ~= " " then
			local tint = if rainbow then Color3.fromHSV((i - 1) / #chars, 0.6, 1) else color
			local l = Ui.new("TextLabel", {
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.new(0.5, x + w / 2, 0.5, 0),
				Size = UDim2.fromOffset(size * 1.6, size * 1.4),
				BackgroundTransparency = 1,
				Font = Ui.FONT,
				Text = ch,
				TextSize = size,
				TextColor3 = WHITE,
				ZIndex = i,
				Parent = shoutRow,
			})
			Ui.new("UIStroke", { Thickness = math.max(2, size * 0.06), Color = Ui.T.INK, Parent = l })
			local grad = Ui.new("UIGradient", { Rotation = 90, Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, tint:Lerp(WHITE, 0.75)), ColorSequenceKeypoint.new(0.5, tint:Lerp(WHITE, 0.15)), ColorSequenceKeypoint.new(1, tint:Lerp(Color3.new(0, 0, 0), 0.15)) }), Parent = l })
			local scale = Ui.new("UIScale", { Scale = if calm then grow else grow * 3.2, Parent = l })
			l.TextTransparency = 1
			TweenService:Create(l, TweenInfo.new(0.07), { TextTransparency = 0 }):Play()
			if not calm then
				TweenService:Create(scale, TweenInfo.new(0.1, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Scale = grow }):Play()
			end
			table.insert(letters, { label = l, x = x + w / 2, i = i, at = os.clock() + 0.1, grad = if rainbow then grad else nil, scale = scale, grow = grow })
			if level >= 2 then
				local landing = i
				task.delay(0.09, function()
					if my == token and S then
						S.shake = math.max(S.shake, 3 + level * 0.8)
						sfx("thud", 0.3 + level * 0.05, 0.85 + landing * 0.03)
					end
				end)
			end
			task.wait(gap)
			if my ~= token then
				return
			end
		end
		x += w
	end
	task.wait(0.1)
	if my ~= token or not S then
		return
	end
	if level >= 2 then
		-- the whole word lands with one last heavy hit
		S.shake = math.max(S.shake, 6 + level * 2)
		sfx("thud", 0.7, 0.7)
		for _, l in letters do
			l.at = os.clock()
			l.bump = true
		end
	end
end

local function updateLetters(t: number)
	local now = os.clock()
	for _, l in S.letters do
		if now > l.at then
			local bob = if S.calm then 0 else math.sin(t * 3.2 - l.i * 0.55) * S.shoutHeight * 0.03
			local jump = 0
			if S.glitch then
				jump = (math.random() - 0.5) * S.shoutHeight * 0.3
			end
			l.label.Position = UDim2.new(0.5, l.x + jump, 0.5, bob)
			if l.bump then
				local k = (now - l.at) / 0.22
				l.scale.Scale = l.grow * (1 + 0.22 * math.max(0, 1 - k))
				if k >= 1 then
					l.bump = nil
				end
			end
			if l.grad then
				local c = Color3.fromHSV((t * 0.25 + l.i * 0.09) % 1, 0.55, 1)
				l.grad.Color = ColorSequence.new(c:Lerp(WHITE, 0.6), c)
			end
		end
	end
end

---------------------------------------------------------------------------
-- Backdrops for the reveal. Each one adds things to backLayer and, if it moves, an updater.
---------------------------------------------------------------------------
local function sunburst(color: Color3, transparency: number, speed: number)
	local shape = Impact.shape(backLayer, "rays", { color = color, transparency = transparency, zIndex = 1 })
	table.insert(S.releases, shape.release)
	if S.calm then
		return
	end
	local step, nextAt = if LOW then 1 / 15 else 0, 0
	table.insert(S.updaters, function(_, t)
		if t >= nextAt then
			nextAt = t + step
			shape.aim(1, t * speed)
		end
	end)
end

-- slanted light shafts falling from the top of the screen
local function godrays(color: Color3)
	for i = 1, 6 do
		local f = Ui.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.02 + i * 0.16, 0.38),
			Size = UDim2.fromScale(0.05 + (i % 3) * 0.028, 1.5),
			Rotation = 20,
			BackgroundColor3 = color:Lerp(WHITE, 0.35),
			BorderSizePixel = 0,
			ZIndex = 2,
			Parent = backLayer,
		})
		Ui.new("UIGradient", { Rotation = 90, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.45), NumberSequenceKeypoint.new(0.55, 0.78), NumberSequenceKeypoint.new(1, 1) }), Parent = f })
		local home = f.Position.X.Scale
		table.insert(S.updaters, function(_, t)
			f.Position = UDim2.fromScale(home + math.sin(t * 0.5 + i * 1.7) * 0.02, 0.38)
			f.BackgroundTransparency = 0.12 + math.sin(t * 1.1 + i * 2.3) * 0.12
		end)
	end
end

-- hanging curtains of rainbow light
local function aurora()
	local n = if LOW then 5 else 8
	for i = 1, n do
		local f = Ui.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale((i - 0.5) / n, -0.12),
			Size = UDim2.fromScale(1.7 / n, 1),
			BackgroundColor3 = WHITE,
			BorderSizePixel = 0,
			ZIndex = 2,
			Parent = backLayer,
		})
		Ui.new("UIGradient", { Rotation = 90, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.9), NumberSequenceKeypoint.new(0.35, 0.45), NumberSequenceKeypoint.new(0.6, 0.7), NumberSequenceKeypoint.new(1, 1) }), Parent = f })
		table.insert(S.updaters, function(_, t)
			f.BackgroundColor3 = Color3.fromHSV((t * 0.05 + i / n * 0.8) % 1, 0.7, 1)
			f.Position = UDim2.fromScale((i - 0.5) / n + math.sin(t * 0.7 + i * 0.9) * 0.03, -0.12 + math.sin(t * 0.9 + i * 1.3) * 0.06)
			f.Rotation = math.sin(t * 0.6 + i) * 7
			f.BackgroundTransparency = 0.12 + (math.sin(t * 1.3 + i * 2) + 1) * 0.14
		end)
	end
end

-- short digital tears: thin coloured slices and jumping letters, never the whole screen
local function glitch()
	local slices = {}
	for i = 1, 6 do
		slices[i] = Ui.new("Frame", { BorderSizePixel = 0, BackgroundTransparency = 0.25, Visible = false, ZIndex = 5, Parent = frontLayer })
		table.insert(S.trash, slices[i])
	end
	local nextAt, untilT, moveAt = 0.5, 0, 0
	table.insert(S.updaters, function(_, t)
		if t > nextAt then
			untilT = t + 0.12 + math.random() * 0.1
			nextAt = untilT + 0.7 + math.random() * 1.1
			moveAt = 0
		end
		local on = t < untilT
		if on and t >= moveAt then
			moveAt = t + 0.05
			for i, f in slices do
				f.Visible = true
				f.BackgroundColor3 = if i % 2 == 0 then rgb(60, 255, 240) else rgb(255, 60, 190)
				f.Position = UDim2.fromScale(math.random() * 0.7, 0.05 + math.random() * 0.85)
				f.Size = UDim2.fromScale(0.08 + math.random() * 0.35, 0.004 + math.random() * 0.014)
			end
		elseif not on and S.glitch then
			for _, f in slices do
				f.Visible = false
			end
		end
		S.glitch = on
	end)
end

-- something drifting all the time: calls emit about `perSecond` times
local function drizzle(perSecond: number, make: () -> { [string]: any })
	local owed = 0
	local rate = if LOW then perSecond * 0.45 else perSecond
	table.insert(S.updaters, function(dt)
		owed += dt * rate
		while owed >= 1 do
			owed -= 1
			emit(make())
		end
	end)
end

local function bubbles(perSecond: number, color: Color3)
	drizzle(perSecond, function()
		return { x = math.random(), y = 1.05, angle = -math.pi / 2, cone = 0.3, speed = 0.2, size = 14, round = 0.5, color = color, alpha = 0.72, life = 5, sway = 0.03, spin = 0 }
	end)
end

local function backdrop(rarity: string, color: Color3)
	local light = color:Lerp(WHITE, 0.4)
	if rarity == "Common" or rarity == "Uncommon" then
		bubbles(5, light)
	elseif rarity == "Rare" then
		sunburst(color, 0.8, 0.12)
		bubbles(8, light)
	elseif rarity == "Epic" then
		sunburst(color, 0.68, 0.2)
		drizzle(9, function()
			return { x = math.random(), y = 1.05, angle = -math.pi / 2, cone = 0.5, speed = 0.3, size = 11, color = light, alpha = 0.3, life = 4, sway = 0.05, spin = 160 }
		end)
	elseif rarity == "Legendary" then
		sunburst(color, 0.72, 0.1)
		godrays(color)
		drizzle(16, function() -- gold dust, some of it close to you
			return { x = math.random(), y = 1.05, angle = -math.pi / 2, cone = 0.6, speed = 0.26, size = 8, color = light, alpha = 0.1, life = 4.5, sway = 0.05, spin = 240, front = math.random() < 0.35 }
		end)
	elseif rarity == "Mythic" then
		sunburst(color, 0.72, -0.16)
		drizzle(11, function() -- crimson petals blown across
			return { x = -0.05 + math.random() * 0.9, y = -0.08, angle = math.rad(55), cone = 0.5, speed = 0.34, size = 24, stretch = 0.55, round = 0.5, colors = { rgb(255, 70, 110), rgb(255, 130, 160), rgb(200, 20, 70) }, alpha = 0.05, life = 5, sway = 0.08, spin = 260, front = math.random() < 0.4 }
		end)
		drizzle(9, function() -- embers
			return { x = math.random(), y = 1.05, angle = -math.pi / 2, cone = 0.7, speed = 0.5, size = 6, colors = { rgb(255, 170, 70), rgb(255, 90, 60) }, life = 2.6, sway = 0.07 }
		end)
	else -- Secret
		sunburst(WHITE, 0.86, 0.22)
		aurora()
		if not S.calm then
			glitch()
		end
		local all = hueColors()
		drizzle(15, function()
			return { x = math.random(), y = math.random(), angle = -math.pi / 2, cone = 1, speed = 0.12, size = 8, colors = all, life = 1.8, sway = 0.04, spin = 300, front = math.random() < 0.4 }
		end)
	end
	-- a glowing reef ring behind anything Rare or better
	if Config.rarityIndex(rarity) >= Config.rarityIndex("Rare") then
		local tier = Config.rarityTier(rarity)
		local holder = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.62 + tier * 0.03, 0.62 + tier * 0.03), SizeConstraint = Enum.SizeConstraint.RelativeYY, BackgroundTransparency = 1, ZIndex = 3, Parent = backLayer })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = holder })
		local stroke = Ui.new("UIStroke", { Thickness = 5, Transparency = 0.25, Color = WHITE, Parent = holder })
		-- the ring is brighter on one side and that bright side runs round
		local grad = Ui.new("UIGradient", {
			Color = if rarity == "Secret"
				then ColorSequence.new({ ColorSequenceKeypoint.new(0, rgb(255, 90, 140)), ColorSequenceKeypoint.new(0.33, rgb(255, 210, 80)), ColorSequenceKeypoint.new(0.66, rgb(80, 240, 200)), ColorSequenceKeypoint.new(1, rgb(150, 110, 255)) })
				else ColorSequence.new(light, color),
			Transparency = NumberSequence.new(0, 0.75),
			Parent = stroke,
		})
		local scale = Ui.new("UIScale", { Scale = 0.2, Parent = holder })
		TweenService:Create(scale, TweenInfo.new(0.5, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
		table.insert(S.updaters, function(_, t)
			grad.Rotation = (t * 70) % 360
		end)
	end
end

---------------------------------------------------------------------------
-- The loop that draws it all
---------------------------------------------------------------------------
-- what an egg does when it touches the ground
local function landed(force: number)
	local x, y = floorShadow.Position.X.Scale, floorShadow.Position.Y.Scale
	S.shake = math.max(S.shake, (5 + S.level) * force)
	S.punch = math.max(S.punch, 0.04 * force)
	sfx("thud", 0.3 + 0.3 * math.min(force, 1.2), 1.15 - force * 0.15)
	ripple(x, y, 0.55 + 0.25 * force, 0.5)
	emit({ x = 0.5, y = y - 0.01, spread = 0.12, n = math.ceil((if S.plain then 6 else 10) * force), angle = -math.pi / 2, cone = 2.8, speed = 0.28 * force, size = 15, round = 0.5, color = rgb(200, 235, 250), alpha = 0.45, life = 0.6, grav = 0.3, front = true })
end

local function drawEgg(dt: number)
	local egg = S.egg :: Posed
	local clip = S.clip
	-- never past the next beat: the sequence hits it on exactly that pose, then lets the clip run on
	S.clipT = math.min(S.clipT + dt, S.beat)
	local now = S.clipT
	local x, h, tall, wide, pitch, yaw, roll, light, shiver = Clips.egg(clip, now)
	local high = egg.size.Y
	if now < clip.Land then
		h *= math.max(1, S.dist * 0.3 / high) -- on tall screens it has to come from further up
	elseif S.calm then
		h *= 0.45
	end
	if S.calm then
		x, tall, wide, pitch, yaw, roll, shiver = x * 0.45, tall * 0.45, wide * 0.45, pitch * 0.45, yaw * 0.45, roll * 0.45, 0
	end
	S.tremble = shiver
	S.glowGoal = S.glowBase + light * 0.3
	local shake = Vector3.new(math.sin(S.t * 71), 0, math.cos(S.t * 63)) * shiver * high * 0.02
	local foot = Vector3.new(x * high, -high / 2, 0)
	poseEgg(egg, CFrame.new(foot + shake + Vector3.new(0, h * high, 0)) * CFrame.Angles(pitch, yaw, roll) * EGG_TURN, tall, wide)

	-- its shadow lies on the ground, right below: smaller and lighter the higher it is
	local sx, sy = onScreen(foot)
	local up = math.clamp(h / 1.2, 0, 1)
	local across = math.max(egg.size.X, egg.size.Z) * 1.2 * (1 + wide) * (1 - 0.5 * up) / (VIEW * S.dist)
	floorShadow.Position = UDim2.fromScale(sx, sy)
	floorShadow.Size = UDim2.fromScale(across, across * 0.19)
	floorShadow.BackgroundTransparency = 0.5 + 0.35 * up
	contact.BackgroundTransparency = 0.5 + 0.5 * math.clamp(h * 6, 0, 1)

	-- the light beams sit in the egg: they move, tilt and pulse with it
	local lx, ly = onScreen(Vector3.new(x * high - math.sin(roll) * high * 0.5, h * high, 0))
	leakBox.Position = UDim2.fromScale(lx, ly)
	leakBox.Rotation = math.deg(roll)
	leakBox.Size = UDim2.fromScale(1 + light * 0.28, 1 + light * 0.28)
	-- so does the light in the cracks: white-hot at a hit and on every heartbeat
	if S.lit then
		local step = if S.t < S.whiteUntil then 8 else math.floor(math.clamp(light, 0, 1) * 5)
		if step ~= S.lightStep then
			S.lightStep = step
			local color = S.hot:Lerp(WHITE, step / 8)
			for i = 1, S.cracked do
				S.cracks[i].Material = Enum.Material.Neon
				S.cracks[i].Color = color
			end
		end
	end

	local lands, beats = clip.Lands, clip.Beats
	while lands[S.landI] and now >= lands[S.landI][1] do
		landed(lands[S.landI][2])
		S.landI += 1
	end
	while beats and beats[S.beatI] and now >= beats[S.beatI] do
		S.beatI += 1
		sfx("heartbeat", 0.6 + S.beatI * 0.08)
		if not S.calm then
			S.punch = math.max(S.punch, 0.025)
		end
	end
end

local function drawFish(dt: number)
	local fish = S.fish :: Posed
	local hero, climb, face = fish.hero, fish.climb, fish.face
	local rim, floor = RIM * S.far, FLOOR * S.far
	if not S.swimT or not hero or not climb or not face then
		fish.model:PivotTo(CFrame.new(0, 0, 5000)) -- out of sight until the reveal starts
		return
	end
	S.swimT += dt
	local t = S.swimT
	local x, y, size, up, near, spin, turn, speed = Clips.swim(S.swim, t)
	if S.calm then
		size, near, spin, turn, speed = math.min(size, 1), 0, 0, 0, math.min(speed, 5) -- no dash at you
	end
	local p = if S.punchAt then S.t - S.punchAt else 9
	if p < 0.35 and not S.calm then
		size *= 1 + 0.35 * (1 - p / 0.35) ^ 2
	end
	size *= S.sizeMul -- (it grows here when the catch stage can't open)
	if S.trick then
		spin += S.trick.X
		turn += S.trick.Y
	end

	-- in its hero shot it hangs in the water: bobs, and turns a little towards you and away
	local r = t - S.swim.Seconds
	local idle = math.clamp((r + 0.3) / 1.1, 0, 1)
	local sway = math.sin(r * 0.75) * idle
	local still = hero.turn
	if fish.kind == "top" then
		still *= CFrame.Angles(0, sway * 0.3, math.sin(r * 1.1) * 0.08 * idle)
	else
		still = CFrame.Angles(0, sway * (if fish.kind == "front" then 0.28 elseif fish.long then 0.1 else 0.22), 0) * still * CFrame.Angles(0, 0, math.sin(r * 1.4) * 0.06 * idle)
	end
	local rot = still:Lerp(climb.turn, up):Lerp(face.turn, near)
	rot = CFrame.Angles(0, turn, 0) * rot * (if fish.kind == "front" then CFrame.Angles(0, spin, 0) else CFrame.Angles(0, 0, spin))
	y += math.sin(r * 2.1) * 0.014 * idle

	-- "bigger" is really "closer": how far away each shot is, blended, then the clip's own size
	local function mix(a: number, b: number, c: number): number
		local v = a + (b - a) * up
		return v + (c - v) * near
	end
	local d = 1 / (mix(1 / hero.d, 1 / climb.d, 1 / face.d) * math.max(size, 0.05))
	local unit = VIEW * d
	-- the hero shot is a bit left of the middle: the prize reel stands on the right
	x -= (if fish.long then 0.045 elseif fish.kind == "front" then 0.035 else 0.018) * math.min(overlay.AbsoluteSize.X / math.max(overlay.AbsoluteSize.Y, 1), 2) * (1 - up) * (1 - near)
	-- while it climbs, the clip leads its nose (flat ones do not stick out as far over the edge)
	local nose = y + 0.22
	if nose > rim then
		nose = rim + (nose - rim) * math.clamp(climb.tall / 0.55, 0.35, 1)
	end
	local eye = camera.CFrame
	local pos = eye.Position
		+ eye.LookVector * d
		+ eye.RightVector * (x * unit - mix(hero.x, climb.x, face.x))
		+ eye.UpVector * mix(y * unit - hero.y, nose * unit - climb.top, y * unit - face.y)

	local cf = CFrame.new(pos) * rot
	local base = cf * CFrame.new(-fish.center)
	local rate = if dt > 0 then math.clamp((turn - S.turned) / dt, -4, 4) else 0
	S.turned = turn
	local swum = false
	if fish.poser then
		swum = pcall(fish.poser.step, fish.poser, dt, base, speed, rate)
		if not swum then
			fish.poser = nil
		end
	end
	if not swum then
		poseFish(fish, cf, S.t)
	end
	if fish.long then
		fish.phase = (fish.phase or 0) + dt * (2.2 + speed * 0.85)
		-- the S lies in the picture: across the body, seen from here
		local along = cf.ZVector
		local across = Vector3.new(-along.Y, along.X, 0)
		across = if across.Magnitude > 0.05 then across.Unit else Vector3.yAxis
		local want = cf:VectorToObjectSpace(across) * Vector3.new(1, 1, 0)
		local bend = (fish.bend or want):Lerp(want, 1 - math.exp(-dt * 14)) * Vector3.new(1, 1, 0)
		fish.bend = if bend.Magnitude > 0.05 then bend.Unit else Vector3.yAxis
		local bunch, free, hide, len = 1, 0, math.huge, fish.size.Z
		if up > 0.02 then
			local room = (math.min(rim, nose) - floor) * unit
			free = math.max(0.02, nose - rim) * unit
			if len > free + room then
				bunch = 1 + (math.max(room, 0.01) / (len - free) - 1) * up
				hide = free + room + (1 - up) * 1.3 * len
			end
		end
		bendBody(fish, base, 0.07 * (1 - 0.65 * near), bunch, free, hide)
	end
	if S.rainbowFish and S.t >= S.hueAt then
		S.hueAt = S.t + 0.1
		for i, part in fish.parts do
			if part.Name ~= "Eye" and part.Name ~= "Pupil" and part.Name ~= "Root" and part.Name ~= "Mark" then
				part.Color = Color3.fromHSV((S.t * 0.25 + fish.rels[i].Position.Z * 0.06) % 1, 0.65, 1)
			end
		end
	end
end

local function drawReel()
	local R = S.reel
	local k = math.clamp((S.t - R.t0) / R.dur, 0, 1)
	local e = 1 - (1 - k) ^ 4.4
	local y = R.goal * e
	strip.Position = UDim2.fromScale(0, y)
	local row = math.floor((-y + 0.5) / ROW)
	if row ~= R.row then
		R.row = row
		R.kick = 1
		-- at full speed rows fly by faster than they can be heard: 20 ticks a second at most
		if S.t - R.tickAt >= 0.05 then
			R.tickAt = S.t
			sfx("tick", 0.35, 0.85 + k * 0.5)
		end
	end
	R.kick = math.max(0, R.kick - S.dt * 9)
	highlight.BackgroundTransparency = 1 - R.kick * 0.22
	reelScale.Scale = R.scale + R.kick * 0.012
	if k >= 1 then
		R.done = true
	end
end

local function tick(realDt: number)
	-- one long frame (something is being built) must not make the show jump, but a slow device keeps real time
	S.pace += (math.min(realDt, 0.15) - S.pace) * 0.15
	local dt = math.min(realDt, math.max(0.05, S.pace * 1.25))
	if os.clock() < S.freezeUntil then
		dt = 0 -- hitstop: hold the drawing exactly as it is
	end
	S.dt = dt
	S.t += dt

	-- background
	local k = 1 - math.exp(-S.bgSpeed * dt)
	S.top, S.mid, S.low = lerpColor(S.top, S.topGoal, k), lerpColor(S.mid, S.midGoal, k), lerpColor(S.low, S.lowGoal, k)
	local wave = if S.calm then 0 else math.sin(S.t * 0.8)
	bgGradient.Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, S.top), ColorSequenceKeypoint.new(0.52 + wave * 0.13, S.mid), ColorSequenceKeypoint.new(1, S.low) })
	bgGradient.Rotation = 90 + math.sin(S.t * 0.55) * 16

	-- stage shake (runs through the hitstop too: the frame rattles while the drawing holds)
	S.shake *= math.exp(-realDt * 9)
	if S.shake > 0.3 and not S.calm then
		local m = S.shake * math.max(overlay.AbsoluteSize.Y, 200) / 720
		stage.Position = UDim2.fromOffset((math.random() - 0.5) * 2 * m, (math.random() - 0.5) * 2 * m)
	elseif stage.Position ~= UDim2.new() then
		stage.Position = UDim2.new()
	end

	-- camera: slow push-in, plus a jolt closer on every hit
	S.dist += (S.distGoal - S.dist) * (1 - math.exp(-dt * S.distSpeed))
	S.punch *= math.exp(-dt * 8)
	local d = S.dist * (1 - S.punch)
	camera.CFrame = CFrame.lookAt(Vector3.new(0, d * 0.1, -d), Vector3.zero)

	-- glow
	S.glow += (S.glowGoal - S.glow) * (1 - math.exp(-dt * 9))
	glowScale.Scale = math.max(0.02, S.glow * (1 + math.sin(S.t * (3 + S.tremble * 12)) * (0.03 + S.tremble * 0.05)))

	if S.egg then
		drawEgg(dt)
	end
	if S.fish then
		drawFish(dt)
	end
	if not S.holdShards then
		updateShards(dt)
	end
	updateBits(dt, S.t)
	for _, up in S.updaters do
		up(dt, S.t)
	end
	if S.reel and not S.reel.done then
		drawReel()
	end
	if S.letters then
		updateLetters(S.t)
	end
end

---------------------------------------------------------------------------
-- Open / close
---------------------------------------------------------------------------
local function hideWords()
	for _, l in { hintLabel, nameLabel, oddsLabel, incomeLabel, newLabel, luckLabel, reel } do
		l.Visible = false
	end
end

-- puts everything back to "nothing on screen"; safe to call at any time, any number of times
local function teardown()
	if tickConn then
		tickConn:Disconnect()
		tickConn = nil
	end
	local s = S
	S = nil
	gui.Enabled = false
	wipe.Visible = false
	tapCatcher.Visible = false
	tapHint.Visible = false
	hideWords()
	shoutRow:ClearAllChildren()
	if s then
		for _, release in s.releases do
			pcall(release)
		end
		if s.stopLines then
			pcall(s.stopLines)
		end
		for _, sh in s.shards do
			(sh.model or sh.part):Destroy()
		end
		for _, x in s.trash do
			x:Destroy()
		end
		for _, posed in { s.egg or false, s.fish or false, s.nextFish or false, s.mutant or false } do
			if posed then
				posed.model:Destroy()
			end
		end
		if s.silhouette then
			s.silhouette:Destroy()
		end
		if s.bowl then
			s.bowl.model:Destroy()
		end
	end
	backLayer:ClearAllChildren()
	leakBox:ClearAllChildren()
	leakBox.Position, leakBox.Size, leakBox.Rotation = UDim2.fromScale(0.5, 0.5), UDim2.fromScale(1, 1), 0
	for i = #bitsLive, 1, -1 do
		freeBit(i)
	end
	stage.Position = UDim2.new()
end

local function close()
	token += 1
	local wasOpen = S ~= nil
	teardown()
	local show = stageShow
	stageShow = nil
	if show then
		show.close() -- (gives the music back itself)
	elseif wasOpen then
		unduck()
	end
end

local function refreshSkip()
	local n = waitingCount()
	skipButton.Text = if n > 0 then "SKIP  (" .. n .. " more)" else "SKIP"
	if stageShow and stageShow.skipButton then
		stageShow.skipButton.Text = skipButton.Text
	end
end

skipButton.Activated:Connect(close)
for _, name in { "InMiniGame", "Boating" } do
	Players.LocalPlayer:GetAttributeChangedSignal(name):Connect(function()
		if (S or stageShow) and Players.LocalPlayer:GetAttribute(name) then
			close() -- eggs still in line then leave through the check in Roll.play
		end
	end)
end
tapCatcher.Activated:Connect(function()
	if S and S.over then
		S.finish = true -- the show is over: fly to the Fish menu now
	elseif S and S.plain then
		close()
	end
end)

local function fitCorner()
	local h = overlay.AbsoluteSize.Y
	local s = math.clamp((if h > 0 then h else 720) / 760, 0.6, 1.2)
	cornerScale.Scale = s
	tapScale.Scale = s
	local left, right, bottom = Ui.safeGap(overlay)
	corner.Position = UDim2.new(1, -right, 1, -bottom)
	tapHint.Position = UDim2.new(0, 20 + left, 1, -16 - bottom)
end
overlay:GetPropertyChangedSignal("AbsoluteSize"):Connect(fitCorner)
fitCorner()

local function fishButton(): Instance?
	local hud = Players.LocalPlayer.PlayerGui:FindFirstChild("HUD")
	return hud and hud:FindFirstChild("Fish", true)
end

-- natural ending: the fish shrinks and flies to the Fish menu button, which bounces
local function flyOut(my: number)
	local target = fishButton()
	local fade = TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	S.updaters = {}
	S.letters = nil
	S.glowGoal = 0
	for _, release in S.releases do
		release()
	end
	for _, x in S.trash do
		x:Destroy()
	end
	hideWords()
	shoutRow:ClearAllChildren()
	backLayer:ClearAllChildren()
	tapCatcher.Visible = false
	tapHint.Visible = false
	-- (it keeps the shape of the screen, or wide creatures would be cut off at the sides)
	local wide = 120 * math.max(1, overlay.AbsoluteSize.X / math.max(overlay.AbsoluteSize.Y, 1))
	local goal = { ImageTransparency = 0.25, Size = UDim2.fromOffset(wide, 120), Position = UDim2.fromScale(0.5, 1.1) }
	local found = target and target:IsA("GuiObject") and target.Visible and target.AbsoluteSize.X > 0
	if found then
		-- this gui starts above the top bar and the HUD may not, so measure from our own corner
		local pos = target.AbsolutePosition + target.AbsoluteSize / 2 - overlay.AbsolutePosition
		goal.Position = UDim2.fromOffset(pos.X, pos.Y)
	end
	sfx("whoosh", 0.5)
	local tweens = { TweenService:Create(viewport, fade, goal), TweenService:Create(overlay, fade, { BackgroundTransparency = 1 }) }
	for _, tw in tweens do
		tw:Play()
	end
	vignette.Visible = false
	floorShadow.Visible = false
	task.wait(0.5)
	if my ~= token then
		for _, tw in tweens do
			tw:Cancel()
		end
		return
	end
	close()
	if found then
		Ui.pop(target)
		sfx("bubble", 0.5)
	end
end

local function open(my: number, data: any)
	teardown()
	local rarityTier = Config.rarityTier(data.rarity)
	local mut = Config.mutation(data.mutation)
	local level = math.max(Config.rarityIndex(data.rarity) - 1, MUTATION_LEVEL[mut.tier] or 0)
	S = {
		data = data,
		level = math.clamp(level, 0, 6),
		tier = math.max(rarityTier, mut.tier),
		grade = Config.gradeColor(data.rarity, data.mutation),
		calm = Impact.calm(),
		plain = mut.tier == 0 and Config.rarityIndex(data.rarity) <= Config.rarityIndex("Uncommon"),
		t = 0,
		dt = 0,
		pace = 1 / 60, -- average frame time
		freezeUntil = 0,
		shake = 0,
		punch = 0,
		dist = 12,
		distGoal = 12,
		distSpeed = 1.2,
		glow = 0.02,
		glowGoal = 0.35,
		tremble = 0,
		clipT = 0, -- how far the egg is into its clip...
		beat = 0, -- ...and the moment it may not pass yet
		landI = 1,
		beatI = 1,
		glowBase = 0.35,
		lit = false, -- do the cracks glow?
		hot = WHITE,
		whiteUntil = 0,
		lightStep = -1,
		turned = 0,
		sizeMul = 1,
		shellDist = 12,
		far = 1, -- under 1 on tall, narrow screens: everything around the shell is drawn that much smaller
		hueAt = 0,
		top = BG_TOP,
		mid = BG_MID,
		low = BG_LOW,
		topGoal = BG_TOP,
		midGoal = BG_MID,
		lowGoal = BG_LOW,
		bgSpeed = 3,
		shards = {},
		cracks = {},
		cracked = 0,
		updaters = {},
		releases = {},
		trash = {},
	}
	S.clip = Clips.Eggs[S.level]
	S.swim = if S.level >= 5 then Clips.Swims.Rise elseif S.level >= 2 then Clips.Swims.Leap else Clips.Swims.Pop
	viewport.Position = UDim2.fromScale(0.5, 0.5)
	viewport.Size = UDim2.fromScale(1, 1)
	viewport.ImageTransparency = 0
	overlay.BackgroundTransparency = 0.04
	vignette.Visible = true
	floorShadow.Visible = true
	leakBox.Visible = true
	strip.Position = UDim2.fromScale(0, 0)
	nameLabel.TextColor3 = WHITE
	bars[1].Position = UDim2.fromScale(0, 0)
	bars[2].Position = UDim2.fromScale(0, 1)
	setGlow(S.grade)
	refreshSkip()
	tapCatcher.Visible = S.plain
	tapHint.Text = "tap to skip"
	tapHint.Visible = S.plain
	gui.Enabled = true
	task.defer(fitCorner) -- (a gui that was off only knows its place once it is on)
	tickConn = RunService.RenderStepped:Connect(function(dt)
		if my ~= token or not S then
			return
		end
		local ok, err = pcall(tick, dt)
		if not ok then
			warn("[Roll] " .. tostring(err))
			close() -- never leave a broken overlay on the screen
		end
	end)
end

-- wait, and say if this hatch is still the one on screen
local function hold(my: number, secs: number): boolean
	local untilT = os.clock() + secs
	while my == token and os.clock() < untilT do
		RunService.Heartbeat:Wait()
	end
	return my == token
end

-- Lets the egg act up to a moment of its clip and waits there; says if this hatch is still on screen.
-- `during` runs all the while with 0..1 of the way.
local function act(my: number, untilT: number, during: ((number) -> ())?): boolean
	if my ~= token or not S then
		return false
	end
	local from = S.clipT
	S.beat = untilT
	local giveUp = os.clock() + (untilT - from) + 2 -- (nothing is drawn while the window is minimized)
	while my == token and S.clipT < untilT - 1e-4 and os.clock() < giveUp do
		if during then
			during(math.clamp((S.clipT - from) / math.max(untilT - from, 0.01), 0, 1))
		end
		RunService.Heartbeat:Wait()
	end
	if my ~= token then
		return false
	end
	S.clipT = math.max(S.clipT, untilT)
	return true
end

local function paintBackground(top: Color3, mid: Color3, low: Color3, speed: number)
	S.topGoal, S.midGoal, S.lowGoal, S.bgSpeed = top, mid, low, speed
end

---------------------------------------------------------------------------
-- The show
---------------------------------------------------------------------------
-- One crack hit: a jolt that is held for a few frames, a chunk of cracks at once, chips flying,
-- light leaking out.
local function crackHit(n: number)
	local level, grade = S.level, S.grade
	local hot = grade:Lerp(WHITE, 0.55)
	local glows = level >= 2 or n == 3
	local want = math.floor(#S.cracks * n / 3 + 0.5)
	while S.cracked < want do
		S.cracked += 1
		local part = S.cracks[S.cracked]
		part.Transparency = 0
		part.Reflectance = 0
		if glows then
			part.Material = Enum.Material.Neon
			part.Color = WHITE
		else
			part.Material = Enum.Material.SmoothPlastic
			part.Color = rgb(45, 30, 25)
		end
	end
	S.lit = glows -- white-hot at the hit, then the grade colour; the dark ones from earlier hits light up too
	S.hot = hot
	S.whiteUntil = S.t + 0.12
	S.lightStep = -1
	if not S.calm then
		S.shake = 6 + n * 3 + level * 1.4
		S.punch = 0.05 + n * 0.035
		S.freezeUntil = os.clock() + ({ 0.06, 0.07, 0.09 })[n] -- the egg holds its furthest pose
	end
	local egg = S.egg
	if egg then
		chips(5 + n * 3, { S.shell, S.shell:Lerp(WHITE, 0.4), if glows then hot else S.shell }, egg.size.Y, math.max(egg.size.X, egg.size.Z) / 2)
	end
	for i = 1, 2 + n do
		if glows then
			leak(hot, (i + n * 0.37 + math.random() * 0.5) / (2 + n) * math.pi * 2, 0.3 + n * 0.09 + math.random() * 0.12, 0.022 + n * 0.012)
		end
	end
	ring(if glows then hot else rgb(235, 230, 220), 0.55 + n * 0.18, 8 + n * 5, 0.35)
	S.glowBase = 0.35 + n * 0.12 + level * 0.03
	sfx("crack" .. n, 0.75 + n * 0.1)
	if S.moreLines then
		S.moreLines(0.95 - n * 0.14, 0.75 - n * 0.14)
	end
end

-- The egg, up to the answer of the reel; returns true when it got that far.
local function sequence(my: number, data: any): boolean?
	open(my, data)
	local Stage = optional("CatchStage")
	if Stage and Stage.canOpen() then
		Stage.stream() -- the beach may not be here yet when you open an egg far from it
	end
	local level, grade, calm = S.level, S.grade, S.calm
	local clip, swim = S.clip, S.swim
	local rarityTier = Config.rarityTier(data.rarity)
	local rarityColor = Config.Rarities[data.rarity].color
	local plain = S.plain
	S.shell = ClamBuilder.shellColor(data.clam or data.rarity, nil)

	-- 1) the egg drops in under a spotlight
	duck(if plain then 0.6 else 0.35)
	local egg = prepare(ClamBuilder.buildCracking(data.clam or data.rarity, data.clamWorld, data.clamVariant))
	S.egg = egg
	local eggDist = cameraDistance(egg.size)
	local near, view = egg.size.Y * 2.42 + 0.57, overlay.AbsoluteSize -- from here the open shell stands right under the creature
	local aspect = if view.Y > 1 then view.X / view.Y else 16 / 9
	S.shellDist = math.max(near, math.max(egg.size.X, egg.size.Z) * 1.15 / (VIEW * aspect)) -- further back on tall, narrow screens
	S.far = near / S.shellDist
	S.floorY = -egg.size.Y / 2 + 0.05
	S.dist = eggDist * 1.3
	S.distGoal = eggDist * (0.98 - level * 0.02)
	S.distSpeed = if plain then 2.4 else 0.9
	for _, p in egg.parts do
		if p:GetAttribute("Crack") then
			table.insert(S.cracks, p)
		end
	end
	table.sort(S.cracks, function(a, b)
		return (a:GetAttribute("Crack") :: number) < (b:GetAttribute("Crack") :: number)
	end)
	poseEgg(egg, CFrame.new(0, 0, 5000), 0, 0)
	egg.model.Parent = viewport
	local cone = Impact.shape(backLayer, "cone", { color = grade:Lerp(WHITE, 0.75), transparency = 0.86, zIndex = 1 })
	table.insert(S.releases, cone.release)
	if level >= 2 then
		local tint = math.min(0.12 + level * 0.045, 0.4)
		paintBackground(BG_TOP:Lerp(grade, tint * 0.6), BG_MID:Lerp(grade, tint), BG_LOW, 1.2)
	end
	if level >= 3 then
		setBars(true)
	end
	bubbles(3, rgb(150, 220, 255))
	sfx("whoosh", 0.5)
	if not act(my, clip.Land) then
		return
	end

	-- build the heavy things now, while little is happening, so nothing hitches on the beat
	if level >= 3 and not calm then
		hintLabel.Text = if level >= 6 then "SOMETHING INSANE IS HATCHING..." elseif level >= 5 then "WAIT... WHAT IS THAT?!" elseif level >= 4 then "SOMETHING RARE IS HATCHING..." else "Ooh, it's glowing..."
		hintLabel.TextColor3 = grade:Lerp(WHITE, 0.3)
		hintLabel.Visible = true
		Ui.pop(hintLabel)
	end
	if not calm then
		-- the silhouette copies the egg as it is at the burst: standing straight, swollen
		local _, _, tall, wide = Clips.egg(clip, clip.Burst)
		poseEgg(egg, CFrame.new(0, -egg.size.Y / 2, 0) * EGG_TURN, tall, wide)
		S.silhouette = Impact.silhouette(viewport)
	end
	local stop, change = Impact.speedLines(lineLayer, { color = grade:Lerp(WHITE, 0.6), inner = 1.05, transparency = 1, density = if plain then 0.5 else 0.6 + level * 0.07, zIndex = 1 })
	S.stopLines, S.moreLines = stop, change
	local baby = newborn(FishBuilder.build(data.fish, "Normal", nil, { look = data.look, size = data.size }))
	if my ~= token then
		baby.model:Destroy()
		return
	end
	S.nextFish = baby

	-- 2) three hits, each on its own beat of the clip
	if not act(my, clip.Cracks[1]) then
		return
	end
	crackHit(1)
	if not act(my, clip.Cracks[2]) then
		return
	end
	crackHit(2)
	-- the last wait: a breath of silence, then the riser and the shaking grow together
	if level >= 2 then
		duck(0.08)
		sfx("riser", 0.6)
	end
	S.distGoal = eggDist * (0.82 - level * 0.01)
	local fine = act(my, clip.Cracks[3], function(k)
		if S.moreLines then
			S.moreLines(0.72 - k * 0.12, 0.55 - k * 0.2)
		end
	end)
	if not fine then
		return
	end
	crackHit(3)
	hintLabel.Visible = false
	S.glowBase = 0.7 + level * 0.05

	-- the fake-out: everything stops, dark and silent... one thump... then it really goes
	if clip.Still then
		if not act(my, clip.Still) then
			return
		end
		if calm then
			S.clipT = clip.Thump + 0.2 -- (calm mode leaves it out)
		else
			duck(0)
			stop()
			S.moreLines = nil
			S.lit = false
			S.glowBase = 0.02
			leakBox.Visible = false
			cone.frame.Visible = false
			for _, p in S.cracks do
				p.Color = rgb(24, 16, 26)
				p.Material = Enum.Material.SmoothPlastic
			end
			local dark = rgb(3, 3, 10)
			paintBackground(dark, rgb(7, 8, 20), dark, 9)
			hintLabel.Text = ". . ."
			hintLabel.TextColor3 = WHITE
			hintLabel.Visible = true
			if not act(my, clip.Thump) then
				return
			end
			sfx("heartbeat", 0.9)
			S.shake = math.max(S.shake, 8)
			for i = 1, math.min(4, #S.cracks) do -- a thin line of light at the very top
				S.cracks[i].Material = Enum.Material.Neon
				S.cracks[i].Color = grade
			end
			if not act(my, clip.Thump + 0.2) then
				return
			end
			-- it breathes in, and all the light comes back at once
			hintLabel.Visible = false
			leakBox.Visible = true
			S.lit, S.lightStep = true, -1
			S.glowBase = 0.6
		end
	end
	if not act(my, clip.Burst) then
		return
	end

	-- 3) impact frames
	sfx("impact", 1)
	if level >= 3 then
		sfx("boom", 0.8)
	end
	if not script.Parent:FindFirstChild("Sfx") then
		Effects.sound("rbxasset://sounds/impact_water.mp3", 0.6)
	end
	local silhouette = S.silhouette
	S.silhouette = nil -- Impact owns it from here
	S.punch = 0
	local deep = rarityColor:Lerp(rgb(8, 12, 34), 0.72)
	Impact.frames(impactLayer, {
		color = if calm then rarityColor else grade,
		count = FRAMES[level],
		viewport = viewport,
		silhouette = silhouette,
		strength = 0.8 + level * 0.09,
		text = BURST_WORD[level],
		cancelled = function()
			return my ~= token
		end,
		onCover = function()
			if my ~= token or not S then
				return
			end
			-- covered: swap the egg for the fish, and start the background in the grade colour so
			-- the screen settles down slowly instead of flashing dark
			stop()
			S.moreLines = nil
			leakBox:ClearAllChildren()
			cone.release()
			shatter(rarityColor:Lerp(WHITE, 0.72))
			S.holdShards = true -- the pieces wait for the reveal, so you see them fly
			S.fish, S.nextFish = S.nextFish, nil
			S.dist = S.shellDist -- the camera stays at the shell, the creature comes to you
			S.distGoal = S.dist
			camera.CFrame = CFrame.lookAt(Vector3.new(0, S.dist * 0.1, -S.dist), Vector3.zero)
			S.tremble = 0
			S.fish.model.Parent = viewport
			S.top, S.mid, S.low = rarityColor:Lerp(deep, 0.35), rarityColor:Lerp(WHITE, 0.1), deep
			paintBackground(deep:Lerp(rgb(4, 6, 20), 0.35), rarityColor:Lerp(rgb(8, 14, 38), 0.5), rgb(5, 7, 24), if plain then 5 else 2.4)
			setGlow(rarityColor)
			S.glow, S.glowGoal = 1.1, 0.72 + rarityTier * 0.06
			S.updaters = {}
			setBars(false)
		end,
		onSmear = function()
			if my ~= token or not S then
				return
			end
			-- 4) the shell bursts open: light shoots up out of it, water with it, and in the middle of
			-- all that the newborn (see drawFish: it peeks out, shoots up, comes at you, hero shot)
			S.swimT = 0
			S.holdShards = false
			S.shake = 8 + level * 2.5
			S.tremble = 0
			ring(WHITE, 1.5, 26, 0.5)
			if level >= 2 then
				ring(rarityColor, 2.1, 40, 0.75)
			end
			local light = rarityColor:Lerp(WHITE, 0.5)
			local _, rimY = onScreen(Vector3.new(0, -egg.size.Y * 0.12, 0))
			leakBox.Position, leakBox.Rotation, leakBox.Size = UDim2.fromScale(0.5, rimY), 0, UDim2.fromScale(1, 1)
			leakBox.Visible = true
			local beams = if LOW then 4 elseif calm then 5 else 6 + level
			for i = 1, beams do
				local lean = ((i - 0.5) / beams - 0.5) * 1.7 + (math.random() - 0.5) * 0.15
				leak(rarityColor:Lerp(WHITE, 0.6), lean, (0.55 + level * 0.05) * (1 - math.abs(lean) * 0.35), 0.05 + level * 0.008, swim.Out * 0.7 + 0.15)
			end
			-- splash: drops thrown up and falling back, bubbles that keep rising
			emit({ x = 0.5, y = rimY, spread = 0.16, n = if LOW then 6 else 12 + level * 2, angle = -math.pi / 2, cone = 1.3, speed = 1.05, size = 10, stretch = 1.5, round = 0.5, colors = { rgb(190, 235, 255), rgb(140, 215, 255), WHITE }, alpha = 0.15, life = 0.9, grav = 2, front = true })
			emit({ x = 0.5, y = rimY - 0.03, spread = 0.2, n = if LOW then 4 else 9 + level, angle = -math.pi / 2, cone = 0.9, speed = 0.4, size = 16, round = 0.5, color = rgb(215, 245, 255), alpha = 0.55, life = 1.6, grav = -0.15, sway = 0.05, front = true })
			chips(if S.plain then 6 else 10, { S.shell, S.shell:Lerp(WHITE, 0.4) }, egg.size.Y, math.max(egg.size.X, egg.size.Z) / 2)
			emit({ n = if LOW then 8 else 12 + level * 5, speed = 0.75, size = 13, colors = if data.rarity == "Secret" then hueColors() else { rarityColor, light, WHITE }, life = 1.3, grav = 0.7, spin = 700, front = true })
			backdrop(data.rarity, rarityColor)
			sfx("reveal", 0.8)
			sfx("splash", 0.5)
			if rarityTier >= 2 then
				sfx("fanfare", 0.9)
			end
		end,
	})
	if my ~= token then
		return
	end
	if plain then
		unduck()
	else
		duck(0.3, if rarityTier >= 2 then 2.6 else 1.2)
	end
	if rarityTier >= 2 then
		Effects.confetti(stage, if data.rarity == "Secret" then hueColors() else { rarityColor, WHITE, rarityColor:Lerp(WHITE, 0.5) }, 18 * rarityTier)
	end

	nameLabel.Text = data.fish
	oddsLabel.Text = Format.odds(data.chance or 0)
	oddsLabel.TextColor3 = rarityColor:Lerp(WHITE, 0.45)
	incomeLabel.Text = Format.cash(data.income or 0) .. "/s"
	-- its rarity lands the moment it is out of the shell
	local giveUpAt = os.clock() + 2
	while my == token and (S.swimT or 9) < swim.Word and os.clock() < giveUpAt do
		RunService.Heartbeat:Wait()
	end
	if my ~= token then
		return
	end
	sfx("bubble", 0.5)
	slam(my, RARITY_SHOUT[data.rarity] or string.upper(data.rarity), rarityColor, data.rarity == "Secret", Config.rarityIndex(data.rarity) - 1)
	if my ~= token then
		return
	end
	for _, l in { nameLabel, oddsLabel } do
		l.Visible = true
		Ui.pop(l)
	end
	if data.isNew then
		newLabel.Text = "NEW!"
		newLabel.Visible = true
		Ui.pop(newLabel)
		sfx("chime", 0.6)
	end
	if not hold(my, if plain then 0.2 else 0.5) then
		return
	end

	-- 5) quality reel
	local special = data.mutation ~= "Normal"
	local m = Config.mutation(data.mutation)
	if special then
		local mutant = newborn(FishBuilder.build(data.fish, data.mutation, nil, { look = data.look, size = data.size }))
		if my ~= token then
			mutant.model:Destroy()
			return
		end
		S.mutant = mutant
	end
	luckLabel.Text = "ROLL LUCK x" .. Format.short(data.luck or 1)
	luckLabel.Visible = true
	local targetIndex = 0
	for i, mm in Config.Mutations do
		if mm.name == data.mutation then
			targetIndex = i - 1
		end
	end
	local landing = (REPEATS - 2) * #Config.Mutations + targetIndex
	highlightStroke.Color = rgb(255, 220, 60)
	reel.Visible = true
	reelScale.Scale = 0.6
	S.reel = { t0 = S.t, dur = if plain then 1.7 elseif special then 2.7 else 2.3, goal = -(landing * ROW) + 0.5 - ROW * 0.425, row = -1, kick = 0, tickAt = -1, scale = 1 }
	if Stage and Stage.canOpen() then
		Stage.prepare(data) -- (a bit each frame while the reel spins)
	end
	local giveUp = os.clock() + 6 -- the reel runs on the drawing clock; never wait for it forever
	while my == token and not S.reel.done and os.clock() < giveUp do
		RunService.Heartbeat:Wait()
	end
	if my ~= token then
		return
	end
	highlight.BackgroundTransparency = 1

	if special then
		highlightStroke.Color = m.color
		sfx("impact", 0.7, 1.1)
		if m.tier >= 2 then
			sfx("boom", 0.5)
			sfx("bigReward", 0.8)
		else
			sfx("reward", 0.7)
		end
		-- the fish turns into its special version behind a mini impact
		local function transform()
			if my ~= token or not S or not S.mutant then
				return
			end
			if S.fish then
				S.fish.model:Destroy()
			end
			S.fish, S.mutant = S.mutant, nil
			S.fish.model.Parent = viewport
			S.rainbowFish = data.mutation == "Rainbow"
			S.punchAt = S.t
			setGlow(m.color)
			S.glowGoal = 0.8 + m.tier * 0.05
			S.shake = 6 + m.tier * 4
			ring(WHITE, 1.3, 20, 0.45)
			ring(m.color, 1.9, 34, 0.7)
			paintBackground(m.color:Lerp(rgb(5, 8, 26), 0.8), m.color:Lerp(rgb(8, 14, 38), 0.55), rgb(5, 7, 24), 3)
			local colors = if data.mutation == "Rainbow" then hueColors() else { m.color, WHITE, m.color:Lerp(WHITE, 0.5) }
			emit({ n = if LOW then 8 else 14 + m.tier * 6, speed = 0.7, size = 12, colors = colors, life = 1.3, grav = 0.6, spin = 700, front = true })
			-- sparkles round it for as long as it is on screen (particles do not show in a ViewportFrame)
			drizzle(7 + m.tier * 3, function()
				return { x = 0.5, y = 0.48, spread = 0.42, wide = 0.8, speed = 0.05, size = 8, colors = colors, life = 0.8, spin = 240, front = true }
			end)
		end
		if m.tier >= 2 then
			Impact.frames(impactLayer, {
				color = m.color,
				count = m.tier - 1,
				viewport = viewport,
				strength = 0.7 + m.tier * 0.1,
				cancelled = function()
					return my ~= token
				end,
				onCover = transform,
			})
		else
			transform()
		end
		if my ~= token then
			return
		end
		if m.tier >= 2 then
			Effects.confetti(stage, if data.mutation == "Rainbow" then hueColors() else { m.color, WHITE }, 18 * m.tier)
		end
		nameLabel.Text = data.mutation .. " " .. data.fish
		nameLabel.TextColor3 = m.color
		oddsLabel.Text = string.format("%s  -  %s %s", Format.odds(data.chance or 0), data.mutation, Format.odds(1 / math.max(1, (data.mutationOdds or m.odds) / math.max(data.luck or 1, 0.01))))
		Ui.pop(nameLabel)
		Ui.pop(oddsLabel)
	else
		sfx("click", 0.6, 0.8)
	end
	TweenService:Create(reelScale, TweenInfo.new(0.25, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = if special then 1.12 else 1 }):Play()

	-- let the answer sink in; a tap moves on
	S.over = true
	tapCatcher.Visible = true
	tapHint.Text = "tap to go on"
	tapHint.Visible = true
	local untilT = os.clock() + (if plain then 0.3 elseif waitingCount() > 0 then 0.6 else 1.1)
	while my == token and not S.finish and os.clock() < untilT do
		RunService.Heartbeat:Wait()
	end
	return my == token
end

---------------------------------------------------------------------------
-- The finale: how big is it?
---------------------------------------------------------------------------
-- The cutscene runs in a thread of its own with a time limit: it must never cost you the reveal.
-- `which` = "play" (the whole film) or "leap" (three seconds)
-- which: "play" = the film of a Mythic or Secret, "move" = the short catch of all others
local function rareScene(show: any, which: string, quick: boolean?)
	local Rare = optional(if which == "move" then "CatchMoves" else "RareCatch")
	if which == "move" then
		if Rare then
			which = "play"
		elseif show.data.rarity == "Legendary" then
			Rare, which = optional("RareCatch"), "leap"
		end
	end
	if not Rare or type(Rare[which]) ~= "function" then
		return
	end
	local over = false
	local thread = task.spawn(function()
		local ok, err = pcall(Rare[which], show, { quick = quick == true })
		if not ok then
			warn("[Roll] RareCatch: " .. tostring(err))
		end
		over = true
	end)
	local untilT = os.clock() + 45 -- (a Secret: up to 18 s of its own, then 10 as a giant)
	while not over and os.clock() < untilT do
		if show.closed or show.skipped then
			untilT = math.min(untilT, os.clock() + 1) -- it tidies up after itself, but not forever
			while not over and os.clock() < untilT do
				RunService.Heartbeat:Wait()
			end
			break
		end
		RunService.Heartbeat:Wait()
	end
	if not over then
		pcall(task.cancel, thread)
	end
	if not show.closed then
		show.tidy()
		local left = show.folder:FindFirstChild("RareCatch")
		if left then
			left:Destroy()
		end
	end
end

-- On the stage, in the world. false = it could not open and the overlay is still there.
local function onStage(my: number, data: any): boolean
	local Stage, SizeUp = optional("CatchStage"), optional("SizeUp")
	if not Stage or not SizeUp or Players.LocalPlayer:GetAttribute("FlatReveal") then
		return false
	end
	if not Stage.canOpen() then
		return false
	end
	Stage.prepare(data) -- (does nothing when the reel started it already)
	if not Stage.ready(data, 2.5) or my ~= token then
		return my ~= token
	end
	local color = Config.gradeColor(data.rarity, data.mutation):Lerp(WHITE, 0.3)
	wipe.BackgroundColor3 = color
	wipe.BackgroundTransparency = 1
	wipe.Visible = true
	TweenService:Create(wipe, TweenInfo.new(0.16), { BackgroundTransparency = 0 }):Play()
	sfx("whoosh", 0.6)
	if not hold(my, 0.18) then
		return true
	end
	-- the overlay goes the moment the stage has its own cover up in the same colour
	local ok, show = pcall(Stage.open, data, { color = color, onLive = teardown })
	if not ok then
		warn("[Roll] CatchStage: " .. tostring(show))
	end
	if not ok or not show then
		wipe.Visible = false
		if my == token and S then
			return false
		end
		unduck()
		return true
	end
	if my ~= token then
		show.close()
		return true
	end
	stageShow = show
	refreshSkip()
	local rare = Config.rarityIndex(data.rarity) >= Config.rarityIndex("Mythic")
	rareScene(show, if rare then "play" else "move", waitingCount() > 0)
	if my == token and not show.skipped and not show.closed then
		SizeUp.play(show, { afterScene = rare, quick = waitingCount() > 0 })
	end
	local natural = my == token and not show.skipped and not show.closed
	show.close()
	if stageShow == show then
		stageShow = nil
	end
	if natural then
		-- the HUD slides back in: this is where your fish went
		task.delay(0.6, function()
			local target = fishButton()
			if target and target:IsA("GuiObject") and target.Visible and not S then
				Ui.pop(target)
				sfx("bubble", 0.5)
			end
		end)
	end
	return true
end

-- The same in the overlay, for when you are away from home: the fish swells right where it is.
local function inOverlay(my: number, data: any)
	local SizeUp = optional("SizeUp")
	S.finish = false
	if SizeUp then
		shoutRow:ClearAllChildren()
		S.letters = nil
		reel.Visible = false
		luckLabel.Visible = false
		oddsLabel.Visible = false
		-- it breathes in, with a little trick of its own (client/CatchMoves)...
		local first = os.clock()
		local Moves = optional("CatchMoves")
		local fine, trick = pcall(function()
			return Moves.small(data.fish, (S.fish :: Posed).kind, S.calm == true)
		end)
		local long = if fine and waitingCount() == 0 then 0.45 else 0.22
		while my == token and os.clock() - first < long do
			local k = math.min(1, (os.clock() - first) / long)
			S.sizeMul = 1 - 0.45 * k
			if fine then
				local size, spin, turn = trick(k)
				S.sizeMul, S.trick = size, Vector2.new(spin, turn)
			end
			RunService.Heartbeat:Wait()
		end
		if my ~= token then
			return
		end
		S.trick = nil
		local ok, _, counter = pcall(SizeUp.small, stage, {
			data = data,
			quick = waitingCount() > 0,
			alive = function()
				return my == token and S ~= nil
			end,
			grow = function(times: number)
				if S then
					S.sizeMul = times
				end
			end,
		})
		if my ~= token or not S then
			if ok and counter then
				counter:Destroy()
			end
			return
		end
		if ok then
			table.insert(S.trash, counter)
		else
			S.sizeMul = 1
		end
		if not S.calm then
			S.shake = 8 + S.tier * 3
		end
		oddsLabel.Text = SizeUp.oddsText(data)
		oddsLabel.Visible = true
		Ui.pop(oddsLabel)
	end
	local mult = data.sizeMult or 1
	incomeLabel.Text = "+" .. Format.cash(data.income or 0) .. "/s" .. (if mult > 1 then string.format("  (x%g size)", mult) else "")
	incomeLabel.Visible = true
	Ui.pop(incomeLabel)
	sfx("coin", 0.4)
	if data.isRecord and not data.isNew then
		newLabel.Text = "RECORD!"
		newLabel.Visible = true
		Ui.pop(newLabel)
	end

	-- enjoy it; a tap moves on, and so does another egg waiting in line
	S.finish = false
	local since, stay = os.clock(), if S.plain then 0.9 else 2.2 + S.tier * 0.7
	while my == token and not S.finish do
		local passed = os.clock() - since
		if passed >= stay or (waitingCount() > 0 and passed >= 0.9) then
			break
		end
		RunService.Heartbeat:Wait()
	end
	if my == token then
		flyOut(my)
	end
end

local function finale(my: number, data: any)
	if not onStage(my, data) and my == token and S then
		inOverlay(my, data)
	end
end

-- Plays one hatch and yields until it is over (or skipped). Eggs opened while one is playing wait
-- in line, so no reveal is lost; past MAX_WAITING the extra ones are left out (the fish is already
-- yours, the server gave it before this plays).
function Roll.play(data: any)
	if type(data) ~= "table" or not Config.Rarities[data.rarity] or not Config.FishByName[data.fish] then
		return
	end
	if waitingCount() >= MAX_WAITING then
		return
	end
	data.mutation = data.mutation or "Normal"
	lastTicket += 1
	gui:SetAttribute("Busy", true) -- Hud and FishPerksUi hold their messages until the line is empty
	local ticket = lastTicket
	if ticket ~= serving then
		refreshSkip()
	end
	while serving ~= ticket do
		RunService.Heartbeat:Wait()
	end
	local me = Players.LocalPlayer
	if me:GetAttribute("InMiniGame") or me:GetAttribute("Boating") then
		serving = ticket + 1 -- the fish is already yours; no show while you play or sail
		gui:SetAttribute("Busy", serving <= lastTicket)
		return
	end

	token += 1
	local my = token
	-- last safety net: no hatch lasts this long
	local watchdog = task.delay(40, function()
		if my == token then
			warn("[Roll] hatch took too long, closing")
			close()
		end
	end)
	local ok, result = pcall(sequence, my, data)
	pcall(task.cancel, watchdog)
	if ok and result == true and my == token then
		-- the second half has its own time limit
		watchdog = task.delay(70, function()
			if my == token then
				warn("[Roll] finale took too long, closing")
				close()
			end
		end)
		ok, result = pcall(finale, my, data)
		pcall(task.cancel, watchdog)
	end
	if not ok then
		warn("[Roll] " .. tostring(result))
	end
	if my == token then
		close() -- the show ended without closing itself: an error, or an early return
	end
	local Stage = optional("CatchStage")
	if Stage then
		Stage.discard() -- built ahead but never used
	end
	serving = ticket + 1
	gui:SetAttribute("Busy", serving <= lastTicket)
end

-- true while an egg is being opened, up to the end of the reveal
function Roll.isOpen(): boolean
	return S ~= nil or stageShow ~= nil
end

Store.Remotes:WaitForChild("Roll").OnClientEvent:Connect(function(data)
	Roll.play(data)
end)

return Roll
