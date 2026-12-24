-- Egg opening, anime style: the egg drops in, three crack hits, manga impact frames at the burst
-- (client/Impact), the fish punches out at the camera, its rarity slams in letter by letter, then
-- the quality reel. Commons are quick and tappable; rare grades get longer and wilder.
--
-- How it is built: one RenderStepped loop (`tick`) draws everything from the table `S` (the hatch
-- on screen now). `sequence` is the script of the show and only changes values in S. Bumping
-- `token` cancels a show: the sequence stops at its next wait. close() always cleans up fully.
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
-- seconds: drop, then the waits before crack 1, 2, 3 and the burst, then the fake-out
local PACE = {
	[0] = { 0.32, 0.12, 0.2, 0.26, 0.14, 0 },
	[1] = { 0.32, 0.14, 0.22, 0.3, 0.16, 0 },
	[2] = { 0.36, 0.26, 0.34, 0.56, 0.24, 0 },
	[3] = { 0.36, 0.34, 0.42, 0.82, 0.34, 0 },
	[4] = { 0.38, 0.42, 0.5, 1.05, 0.42, 0 },
	[5] = { 0.38, 0.5, 0.56, 1.25, 0.46, 0.75 },
	[6] = { 0.4, 0.56, 0.62, 1.45, 0.5, 0.95 },
}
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
local leakBox = Ui.new("Frame", { Name = "Leaks", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = centerBox })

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
type Posed = { model: Model, parts: { BasePart }, rels: { CFrame }, sizes: { Vector3 }, center: Vector3, size: Vector3, squashed: boolean, kind: string?, weights: { number }? }

local token = 0
local S: any = nil -- the hatch on screen, nil when closed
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

---------------------------------------------------------------------------
-- Models in the view
---------------------------------------------------------------------------
-- remember every part's place, so the model can be squashed or can swim without any physics
local function prepare(model: Model): Posed
	model:PivotTo(CFrame.new())
	local cf, size = model:GetBoundingBox()
	local kind = model:GetAttribute("AnimKind")
	local out: Posed = { model = model, parts = {}, rels = {}, sizes = {}, center = cf.Position, size = size, squashed = false, kind = kind, weights = nil }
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

-- cf places the model's pivot; squash > 0 flattens it, < 0 stretches it tall
local function poseEgg(egg: Posed, cf: CFrame, squash: number)
	if LOW or math.abs(squash) < 0.012 then
		if egg.squashed then
			egg.squashed = false
			for i, p in egg.parts do
				p.Size = egg.sizes[i]
				p.CFrame = cf * egg.rels[i]
			end
		end
		egg.model:PivotTo(cf)
		return
	end
	egg.squashed = true
	local scale = Vector3.new(1 + squash * 0.5, 1 - squash * 0.75, 1 + squash * 0.5)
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
		fish.model:PivotTo(base)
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

-- the shell's own pieces burst outward, some of them straight at you
local function shatter()
	local egg = S.egg :: Posed?
	if not egg then
		return
	end
	S.egg = nil
	local cf, size = egg.model:GetBoundingBox()
	local center = cf.Position
	local s = math.max(size.X, size.Y, size.Z)
	for _, piece in egg.model:GetChildren() do
		if piece:IsA("Model") and piece.Name == "Piece" then
			piece.WorldPivot = CFrame.new((piece:GetBoundingBox()).Position)
			local out = piece.WorldPivot.Position - center
			local flat = Vector3.new(out.X, 0, out.Z)
			local dir = if flat.Magnitude > 0.05 then flat.Unit else Vector3.zero
			local up = if out.Y > size.Y * 0.15 then 1.7 else 0.6
			piece.Parent = viewport
			table.insert(S.shards, {
				model = piece,
				vel = (dir * 1.2 + Vector3.new(0, up + math.random() * 0.5, -math.random() * 0.9)) * s * (2 + math.random() * 0.8),
				spin = Vector3.new(math.random() * 10 - 5, math.random() * 8 - 4, math.random() * 10 - 5),
				age = 0,
			})
		end
	end
	egg.model:Destroy()
end

-- small shell chips knocked off by a crack hit
local function chips(n: number, colors: { Color3 })
	local egg = S.egg :: Posed?
	if not egg then
		return
	end
	local r = math.max(egg.size.X, egg.size.Z) * 0.45
	for _ = 1, if LOW then math.ceil(n / 2) else n do
		local a = math.random() * math.pi * 2
		local p = Instance.new("Part")
		local s = egg.size.Y * (0.025 + math.random() * 0.045)
		p.Size = Vector3.new(s * (1 + math.random()), s, s * (1 + math.random()))
		p.Color = colors[math.random(1, #colors)]
		p.Material = Enum.Material.SmoothPlastic
		p.Anchored = true
		p.CFrame = CFrame.new(math.cos(a) * r, (math.random() - 0.2) * egg.size.Y * 0.4, math.sin(a) * r)
		p.Parent = viewport
		table.insert(S.shards, {
			part = p,
			vel = Vector3.new(math.cos(a), 0.7 + math.random(), math.sin(a) - 0.4) * egg.size.Y * (1.2 + math.random() * 1.3),
			spin = Vector3.new(math.random() * 20 - 10, math.random() * 20 - 10, 0),
			age = 0,
		})
	end
end

local function updateShards(dt: number)
	for i = #S.shards, 1, -1 do
		local sh = S.shards[i]
		sh.age += dt
		local inst = sh.model or sh.part
		if sh.age > 2.2 then
			inst:Destroy()
			table.remove(S.shards, i)
		else
			sh.vel += Vector3.new(0, -26, 0) * dt
			local cf = (inst:GetPivot() + sh.vel * dt) * CFrame.Angles(sh.spin.X * dt, sh.spin.Y * dt, sh.spin.Z * dt)
			inst:PivotTo(cf)
		end
	end
end

-- a beam of light leaking out of the shell, growing from the middle outwards
local function leak(color: Color3, angle: number, length: number, width: number)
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
local function appearance(r: number): number
	-- how big the fish looks over time: a dot -> right in your face -> a small dip -> normal
	if r < 0.15 then
		return 0.12 + (r / 0.15) ^ 0.7 * 1.5
	elseif r < 0.4 then
		local k = (r - 0.15) / 0.25
		return 1.62 - (1 - (1 - k) ^ 3) * 0.7
	elseif r < 0.62 then
		local k = (r - 0.4) / 0.22
		return 0.92 + math.sin(k * math.pi / 2) * 0.08
	end
	return 1
end

local function drawEgg(dt: number)
	local egg = S.egg :: Posed
	-- springs: the shell recoils from each hit and settles
	S.squashV += (-S.squash * 300 - S.squashV * 15) * dt
	S.squash += S.squashV * dt
	S.tiltV += (S.tilt * -240 - S.tiltV * 11) * dt
	S.tilt += S.tiltV * dt
	local half = egg.size.Y / 2
	local y = -half
	local squash = S.squash
	if S.dropAt then
		local k = math.clamp((S.t - S.dropAt) / S.dropTime, 0, 1)
		y += (1 - k * k) * S.dist * 0.62
		squash = -0.22 * k -- stretched tall while it falls
	end
	-- trembling grows as it is about to break
	local tr = S.tremble
	local shiver = Vector3.new(math.sin(S.t * 71), 0, math.cos(S.t * 63)) * tr * half * 0.05
	local rock = math.sin(S.t * (9 + tr * 16)) * (0.03 + tr * 0.09) * S.wobble
	poseEgg(egg, CFrame.new(shiver + Vector3.new(0, y, 0)) * CFrame.Angles(S.tilt.X + rock * 0.4, 0, S.tilt.Y + rock) * CFrame.Angles(0, math.rad(200), 0), math.clamp(squash, -0.5, 0.6))
	floorShadow.Size = UDim2.fromScale(0.3 + 0.16 * (1 - math.clamp((y + half) / S.dist, 0, 1)), 0.075)
end

local function drawFish()
	local fish = S.fish :: Posed
	local r = if S.revealAt then S.t - S.revealAt else -1
	if r < 0 then
		fish.model:PivotTo(CFrame.new(0, 0, 5000)) -- out of sight until the reveal starts
		return
	end
	local look = if S.calm then math.min(1, 0.6 + r * 1.2) else appearance(r)
	local p = if S.punchAt then S.t - S.punchAt else 9
	if p < 0.35 and not S.calm then
		look *= 1 + 0.35 * (1 - p / 0.35) ^ 2
	end
	-- "bigger" is really "closer": the fish moves along the camera's line of sight
	local eye = camera.CFrame
	local pos = eye.Position + eye.LookVector * (S.dist / math.max(look, 0.05))
	local wiggle = if r < 0.9 then math.sin(r * 24) * 0.32 * (1 - r / 0.9) else 0
	if S.calm then
		wiggle = 0
	end
	local idle = math.clamp((r - 1.1) / 0.8, 0, 1)
	local bob = math.sin(r * 2.1) * fish.size.Y * 0.045 * idle
	local turn
	if fish.model:GetAttribute("TopView") then
		turn = CFrame.Angles(math.rad(-62), math.sin(r * 0.9) * 0.5 * idle + wiggle, 0)
	elseif fish.model:GetAttribute("FaceOn") then
		turn = CFrame.Angles(0, math.sin(r * 0.8) * 0.55 * idle, wiggle * 0.5)
	else
		-- hero shot from the side, slowly turning a little towards you and away
		turn = CFrame.Angles(0, math.rad(90) - math.sin(r * 0.75) * 0.6 * idle, wiggle * 0.5 + math.sin(r * 1.4) * 0.05 * idle)
	end
	poseFish(fish, CFrame.new(pos + Vector3.new(0, bob, 0)) * turn, S.t)
	if S.rainbowFish and S.t >= S.hueAt then
		S.hueAt = S.t + 0.1
		for i, part in fish.parts do
			if part.Name ~= "Eye" and part.Name ~= "Pupil" and part.Name ~= "Root" then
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
	local dt = math.min(realDt, 0.05)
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
		drawFish()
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
	end
	backLayer:ClearAllChildren()
	leakBox:ClearAllChildren()
	for i = #bitsLive, 1, -1 do
		freeBit(i)
	end
	stage.Position = UDim2.new()
end

local function close()
	token += 1
	local wasOpen = S ~= nil
	teardown()
	if wasOpen then
		unduck()
	end
end

local function refreshSkip()
	local n = waitingCount()
	skipButton.Text = if n > 0 then "SKIP  (" .. n .. " more)" else "SKIP"
end

skipButton.Activated:Connect(close)
for _, name in { "InMiniGame", "Boating" } do
	Players.LocalPlayer:GetAttributeChangedSignal(name):Connect(function()
		if S and Players.LocalPlayer:GetAttribute(name) then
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

-- natural ending: the fish shrinks and flies to the Fish menu button, which bounces
local function flyOut(my: number)
	local hud = Players.LocalPlayer.PlayerGui:FindFirstChild("HUD")
	local target = hud and hud:FindFirstChild("Fish", true)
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
	local goal = { ImageTransparency = 0.25, Size = UDim2.fromOffset(120, 120), Position = UDim2.fromScale(0.5, 1.1) }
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
		freezeUntil = 0,
		shake = 0,
		punch = 0,
		dist = 12,
		distGoal = 12,
		distSpeed = 1.2,
		glow = 0.02,
		glowGoal = 0.35,
		tremble = 0,
		wobble = 1,
		squash = 0,
		squashV = 0,
		tilt = Vector2.zero,
		tiltV = Vector2.zero,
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
	if glows then
		-- white-hot at the hit, then the grade colour; the dark ones from earlier hits light up too
		local egg = S.egg
		task.delay(0.12, function()
			if S and S.egg == egg then
				for i = 1, S.cracked do
					local part = S.cracks[i]
					part.Material = Enum.Material.Neon
					part.Color = hot
				end
			end
		end)
	end
	local side = if n % 2 == 0 then 1 else -1
	if S.calm then
		S.tilt = Vector2.new(0, side * 0.05)
	else
		S.tilt = Vector2.new(-0.08 * n, side * (0.14 + n * 0.05))
		S.tiltV = Vector2.new(0, side * 2)
		S.squash = 0.14 + n * 0.06
		S.squashV = 0
		S.shake = 6 + n * 3 + level * 1.4
		S.punch = 0.05 + n * 0.035
		S.freezeUntil = os.clock() + ({ 0.06, 0.07, 0.09 })[n]
	end
	chips(5 + n * 3, { S.shell, S.shell:Lerp(WHITE, 0.4), if glows then hot else S.shell })
	for i = 1, 2 + n do
		if glows then
			leak(hot, (i + n * 0.37 + math.random() * 0.5) / (2 + n) * math.pi * 2, 0.3 + n * 0.09 + math.random() * 0.12, 0.022 + n * 0.012)
		end
	end
	ring(if glows then hot else rgb(235, 230, 220), 0.55 + n * 0.18, 8 + n * 5, 0.35)
	S.glowGoal = 0.35 + n * 0.12 + level * 0.03
	S.tremble = n * 0.2
	sfx("crack" .. n, 0.75 + n * 0.1)
	if S.moreLines then
		S.moreLines(0.95 - n * 0.14, 0.75 - n * 0.14)
	end
end

local function sequence(my: number, data: any)
	open(my, data)
	local level, grade, calm = S.level, S.grade, S.calm
	local pace = PACE[level]
	local rarityTier = Config.rarityTier(data.rarity)
	local rarityColor = Config.Rarities[data.rarity].color
	local plain = S.plain
	S.shell = ClamBuilder.shellColor(data.clam or data.rarity, nil)

	-- 1) the egg drops in under a spotlight
	duck(if plain then 0.6 else 0.35)
	local egg = prepare(ClamBuilder.buildCracking(data.clam or data.rarity, data.clamWorld))
	S.egg = egg
	local eggDist = cameraDistance(egg.size)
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
	poseEgg(egg, CFrame.new(0, 0, 5000), 0)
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
	S.dropAt, S.dropTime = S.t, pace[1]
	sfx("whoosh", 0.5)
	if not hold(my, pace[1]) then
		return
	end
	-- landing: squash, dust, thud
	S.dropAt = nil
	S.squash = if calm then 0.05 else 0.34
	S.squashV = 0
	S.shake = 5 + level
	S.punch = 0.04
	sfx("thud", 0.6)
	emit({ x = 0.5, y = 0.77, spread = 0.12, n = if plain then 6 else 10, angle = -math.pi / 2, cone = 2.8, speed = 0.28, size = 15, round = 0.5, color = rgb(200, 235, 250), alpha = 0.45, life = 0.6, grav = 0.3, front = true })

	-- build the heavy things now, while little is happening, so nothing hitches on the beat
	if level >= 3 and not calm then
		hintLabel.Text = if level >= 6 then "SOMETHING INSANE IS HATCHING..." elseif level >= 5 then "WAIT... WHAT IS THAT?!" elseif level >= 4 then "SOMETHING RARE IS HATCHING..." else "Ooh, it's glowing..."
		hintLabel.TextColor3 = grade:Lerp(WHITE, 0.3)
		hintLabel.Visible = true
		Ui.pop(hintLabel)
	end
	if not calm then
		-- the silhouette copies the egg standing straight
		poseEgg(egg, CFrame.new(0, -egg.size.Y / 2, 0) * CFrame.Angles(0, math.rad(200), 0), 0)
		S.silhouette = Impact.silhouette(viewport)
	end
	local stop, change = Impact.speedLines(lineLayer, { color = grade:Lerp(WHITE, 0.6), inner = 1.05, transparency = 1, density = if plain then 0.5 else 0.6 + level * 0.07, zIndex = 1 })
	S.stopLines, S.moreLines = stop, change
	local t0 = os.clock()
	S.nextFish = prepare(FishBuilder.build(data.fish, "Normal"))
	local spent = os.clock() - t0

	-- 2) three hits
	if not hold(my, math.max(0, pace[2] - spent)) then
		return
	end
	crackHit(1)
	if not hold(my, pace[3]) then
		return
	end
	crackHit(2)
	if level >= 4 then
		sfx("heartbeat", 0.6)
	end
	-- the last wait: a breath of silence, then the riser and the shaking grow together
	if level >= 2 then
		duck(0.08)
		sfx("riser", 0.6)
	end
	S.distGoal = eggDist * (0.8 - level * 0.015)
	local from, wait3 = os.clock(), pace[4]
	while my == token and os.clock() - from < wait3 do
		local k = (os.clock() - from) / wait3
		S.tremble = 0.25 + k * k * (0.5 + level * 0.06)
		if S.moreLines then
			S.moreLines(0.72 - k * 0.12, 0.55 - k * 0.2)
		end
		RunService.Heartbeat:Wait()
	end
	if my ~= token then
		return
	end
	crackHit(3)
	hintLabel.Visible = false
	S.glowGoal = 0.8 + level * 0.06
	from = os.clock()
	while my == token and os.clock() - from < pace[5] do
		S.tremble = 0.8 + (os.clock() - from) / pace[5] * (0.4 + level * 0.1)
		RunService.Heartbeat:Wait()
	end
	if my ~= token then
		return
	end

	-- the fake-out: everything stops, dark and silent... then it really goes
	if pace[6] > 0 and not calm then
		duck(0)
		stop()
		S.moreLines = nil
		S.tremble, S.wobble, S.glowGoal = 0, 0, 0.02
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
		if not hold(my, pace[6] * 0.6) then
			return
		end
		sfx("heartbeat", 0.9)
		S.squash = 0.12 -- one last thump from inside
		for i = 1, math.min(4, #S.cracks) do -- a thin line of light at the very top
			S.cracks[i].Material = Enum.Material.Neon
			S.cracks[i].Color = grade
		end
		if not hold(my, pace[6] * 0.4) then
			return
		end
		hintLabel.Visible = false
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
	if S.egg then
		S.tremble, S.wobble = 0, 0
		S.tilt, S.tiltV, S.squash, S.squashV = Vector2.zero, Vector2.zero, 0, 0
	end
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
			shatter()
			S.holdShards = true -- the pieces wait for the reveal, so you see them fly
			S.fish, S.nextFish = S.nextFish, nil
			S.dist = cameraDistance(S.fish.size)
			S.distGoal = S.dist
			S.fish.model.Parent = viewport
			S.top, S.mid, S.low = rarityColor:Lerp(deep, 0.35), rarityColor:Lerp(WHITE, 0.1), deep
			paintBackground(deep:Lerp(rgb(4, 6, 20), 0.35), rarityColor:Lerp(rgb(8, 14, 38), 0.5), rgb(5, 7, 24), if plain then 5 else 2.4)
			setGlow(rarityColor)
			S.glow, S.glowGoal = 1.1, 0.72 + rarityTier * 0.06
			S.updaters = {}
			setBars(false)
			floorShadow.Visible = false
		end,
		onSmear = function()
			if my ~= token or not S then
				return
			end
			-- 4) the fish punches out
			S.revealAt = S.t
			S.holdShards = false
			S.shake = 8 + level * 2.5
			S.tremble = 0
			ring(WHITE, 1.5, 26, 0.5)
			if level >= 2 then
				ring(rarityColor, 2.1, 40, 0.75)
			end
			local light = rarityColor:Lerp(WHITE, 0.5)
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
	slam(my, RARITY_SHOUT[data.rarity] or string.upper(data.rarity), rarityColor, data.rarity == "Secret", Config.rarityIndex(data.rarity) - 1)
	if my ~= token then
		return
	end
	for _, l in { nameLabel, oddsLabel } do
		l.Visible = true
		Ui.pop(l)
	end
	if data.isNew then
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
		S.mutant = prepare(FishBuilder.build(data.fish, data.mutation))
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
	incomeLabel.Visible = true
	Ui.pop(incomeLabel)
	sfx("coin", 0.4)

	-- enjoy it; a tap moves on, and so does another egg waiting in line
	S.over = true
	tapCatcher.Visible = true
	tapHint.Text = "tap to go on"
	tapHint.Visible = true
	local since, stay = os.clock(), if plain then 0.9 else 2.2 + S.tier * 0.7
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
	local watchdog = task.delay(24, function()
		if my == token then
			warn("[Roll] hatch took too long, closing")
			close()
		end
	end)
	local ok, err = pcall(sequence, my, data)
	if not ok then
		warn("[Roll] " .. tostring(err))
	end
	pcall(task.cancel, watchdog)
	if my == token then
		close() -- the show ended without closing itself: an error, or an early return
	end
	serving = ticket + 1
	gui:SetAttribute("Busy", serving <= lastTicket)
end

-- true while an egg is being opened
function Roll.isOpen(): boolean
	return S ~= nil
end

Store.Remotes:WaitForChild("Roll").OnClientEvent:Connect(function(data)
	Roll.play(data)
end)

return Roll
