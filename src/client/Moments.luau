-- The big beats of a run, played on top of what World / Hud already show:
--   grab     the egg comes loose: a hit, a flash in the egg's colour, a call-out for Epic and better
--   wake     a manga cut-in panel with the guardian's face and name (0.7 s, only across the middle)
--   chase    letterbox bars, streaks and a heartbeat that grow as it gets closer
--   escape   a freeze, a big ESCAPED! stamp, fireworks, Seashells flying to their counter
--   caught   jaws snap shut over a red impact frame, then a nudge to go and get the egg back
--   base     coins fly off the cash pad, confetti on a new tycoon piece, rebirths, new boats
-- The alarm, escape and caught stings come from client/Sfx, which hears the same events.
-- Nothing here decides anything: it only listens (Remotes.Chase / Notify, Store, attributes, tags).
-- You keep full control the whole time: the camera is held for 0.1 s at most, and never in calm mode.
-- Studio test: set the attribute TestMoment on your player (client side) to "grab", "wake", "escaped",
-- "streak", "caught", "cash", "rebirth" or "boat" to see one on its own.
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Mobs = require(Shared.Mobs)
local ClamBuilder = require(Shared.ClamBuilder)
local FishBuilder = require(Shared.FishBuilder)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Impact = require(script.Parent.Impact)
local Effects = require(script.Parent.Effects)
local SeaFx = require(script.Parent.SeaFx)

local player = Players.LocalPlayer
local Moments = {}
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local INK = rgb(22, 8, 24)
local PAPER = rgb(252, 247, 238)
local RED = rgb(255, 58, 72)
local GOLD = Ui.T.GOLD
local PARTY = { rgb(255, 205, 95), rgb(255, 120, 150), rgb(110, 230, 255), rgb(140, 240, 150), rgb(200, 140, 255) }
local LOW = Look.isLowEnd()

local sound = SeaFx.sound
local function music(method: string, ...: any)
	local m = SeaFx.module("Music")
	if m and m[method] then
		pcall(m[method], ...)
	end
end

local function rootPart(): BasePart?
	local c = player.Character
	return c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function busy(): boolean
	return player:GetAttribute("InTitle") == true or player:GetAttribute("InMiniGame") ~= nil
end

---------------------------------------------------------------------------
-- Screen layers. `low` sits under the HUD (letterbox), `gui` over the menus but under the egg reveal
---------------------------------------------------------------------------
local playerGui = player:WaitForChild("PlayerGui")
local low = Ui.new("ScreenGui", { Name = "MomentsLow", ResetOnSpawn = false, DisplayOrder = -1, ScreenInsets = Enum.ScreenInsets.None, Parent = playerGui })
local gui = Ui.new("ScreenGui", { Name = "Moments", ResetOnSpawn = false, DisplayOrder = 9, ScreenInsets = Enum.ScreenInsets.None, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = playerGui })
local stage = Ui.new("Frame", { Name = "Stage", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = gui })

local function view(): Vector2
	local cam = workspace.CurrentCamera
	return if cam and cam.ViewportSize.Y > 10 then cam.ViewportSize else Vector2.new(1280, 720)
end
local function screenScale(): number
	return math.clamp(view().Y / 760, 0.55, 1.25)
end

local function tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local t = TweenService:Create(inst, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), goal)
	t:Play()
	return t
end

-- a flash of colour on the left and right edges only (the middle of the screen stays clear)
local edge = Ui.new("Frame", { Name = "Edge", BackgroundColor3 = WHITE, BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 5, Parent = stage })
Ui.new("UIGradient", {
	Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.22, 1), NumberSequenceKeypoint.new(0.78, 1), NumberSequenceKeypoint.new(1, 0) }),
	Parent = edge,
})
local function edgeFlash(color: Color3, strength: number, seconds: number)
	edge.BackgroundColor3 = color
	edge.BackgroundTransparency = 1 - (if Impact.calm() then strength * 0.4 else strength)
	tween(edge, seconds, { BackgroundTransparency = 1 })
end

-- one colour grade for every moment, switched off whenever nothing plays
local grade = Instance.new("ColorCorrectionEffect")
grade.Name = "MomentGrade"
grade.Enabled = false
grade.Parent = Lighting
local gradeRun = 0
local function flashGrade(from: { [string]: any }, seconds: number)
	if Impact.calm() then
		return
	end
	gradeRun += 1
	local my = gradeRun
	grade.TintColor, grade.Saturation, grade.Contrast, grade.Brightness = from.TintColor or WHITE, from.Saturation or 0, from.Contrast or 0, from.Brightness or 0
	grade.Enabled = true
	tween(grade, seconds, { TintColor = WHITE, Saturation = 0, Contrast = 0, Brightness = 0 }, Enum.EasingStyle.Sine)
	task.delay(seconds + 0.05, function()
		if my == gradeRun then
			grade.Enabled = false
		end
	end)
end

---------------------------------------------------------------------------
-- Stamps: big slanted words that slam onto the screen
---------------------------------------------------------------------------
type StampOpts = { color: Color3, sub: string?, subColor: Color3?, y: number, height: number?, hold: number?, tilt: number? }
local stamps: { [string]: Frame } = {} -- one per slot; a new one replaces the old

local function word(parent: Instance, props: { [string]: any }): TextLabel
	local l = Ui.label(props)
	local stroke = l:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Color = INK
	end
	l.Parent = parent
	return l
end

local function stamp(slot: string, text: string, o: StampOpts)
	if stamps[slot] then
		stamps[slot]:Destroy()
	end
	local calm = Impact.calm()
	local height = o.height or 124
	local holder = Ui.new("Frame", {
		Name = "Stamp",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, o.y),
		Size = UDim2.fromOffset(820, height),
		Rotation = o.tilt or -4,
		ZIndex = 30,
		Parent = stage,
	})
	stamps[slot] = holder
	local fit = screenScale()
	local scale = Ui.new("UIScale", { Scale = fit * (if calm then 0.9 else 2.3), Parent = holder })
	-- a dark copy underneath makes the letters look thick
	word(holder, { Position = UDim2.fromOffset(0, height * 0.075), Size = UDim2.fromScale(1, 1), Text = text, TextColor3 = o.color:Lerp(INK, 0.65), StrokeThickness = 7, ZIndex = 30 })
	local face = word(holder, { Size = UDim2.fromScale(1, 1), Text = text, TextColor3 = WHITE, StrokeThickness = 6, ZIndex = 31 })
	Ui.gradient(o.color:Lerp(WHITE, 0.6), o.color).Parent = face
	if o.sub then
		word(holder, {
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 1, height * 0.04),
			Size = UDim2.new(1, 0, 0, math.max(34, height * 0.36)),
			Text = o.sub,
			TextColor3 = o.subColor or Ui.T.CREAM,
			StrokeThickness = 4,
			ZIndex = 31,
		})
	end
	tween(scale, if calm then 0.25 else 0.13, { Scale = fit }, if calm then Enum.EasingStyle.Sine else Enum.EasingStyle.Quint, if calm then Enum.EasingDirection.Out else Enum.EasingDirection.In)
	if not calm then
		-- lands, squashes a touch, settles
		task.delay(0.13, function()
			if holder.Parent then
				scale.Scale = fit * 0.92
				tween(scale, 0.3, { Scale = fit }, Enum.EasingStyle.Back)
			end
		end)
	end
	task.delay(o.hold or 1.4, function()
		if not holder.Parent then
			return
		end
		for _, d in holder:GetDescendants() do
			if d:IsA("TextLabel") then
				tween(d, 0.3, { TextTransparency = 1 })
			elseif d:IsA("UIStroke") then
				tween(d, 0.3, { Transparency = 1 })
			end
		end
		tween(holder, 0.3, { Position = holder.Position - UDim2.fromScale(0, 0.04) })
		task.wait(0.32)
		if stamps[slot] == holder then
			stamps[slot] = nil
		end
		holder:Destroy()
	end)
end

---------------------------------------------------------------------------
-- Coins and Seashells flying to their counter. Pooled, and only updated while something flies.
---------------------------------------------------------------------------
type Flight = { icon: GuiObject, kind: string, t0: number, dur: number, from: Vector2, mid: Vector2, to: Vector2, size: number, spin: number }
local iconPool: { [string]: { GuiObject } } = { Cash = {}, Shells = {} }
local flights: { Flight } = {}
local flightConn: RBXScriptConnection? = nil
local lastPing = 0

local function makeIcon(kind: string): GuiObject
	if kind == "Shells" then
		return Ui.icon({ Name = "FlyShell", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(40, 40), ZIndex = 45 }, Ui.SHELL)
	end
	local f = Ui.new("Frame", { Name = "FlyCoin", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(36, 36), BackgroundColor3 = WHITE, BorderSizePixel = 0, ZIndex = 45 })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	Ui.stroke(3).Parent = f
	Ui.gradient(rgb(255, 240, 150), rgb(240, 170, 50)).Parent = f
	Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.8, 0.8), Text = "$", ZIndex = 46, Parent = f })
	return f
end

-- where a HUD counter is, in this gui's own pixels (Hud names its plates "Cash", "Shells", "Speed")
local function counterSpot(kind: string): Vector2
	local hud = playerGui:FindFirstChild("HUD")
	local stats = hud and hud:FindFirstChild("Stats")
	local plate = stats and stats:FindFirstChild(kind)
	local coin = plate and (plate:FindFirstChild("Coin") or plate)
	if coin and coin:IsA("GuiObject") and coin.AbsoluteSize.X > 0 then
		return coin.AbsolutePosition + coin.AbsoluteSize / 2 - stage.AbsolutePosition
	end
	return Vector2.new(40, if kind == "Cash" then 110 else 160)
end

local function updateFlights()
	local now = os.clock()
	for i = #flights, 1, -1 do
		local f = flights[i]
		local k = (now - f.t0) / f.dur
		if k >= 1 then
			table.remove(flights, i)
			f.icon.Visible = false
			table.insert(iconPool[f.kind], f.icon)
			if now - lastPing > 0.055 then
				lastPing = now
				sound("coin", { volume = 0.28, pitch = (if f.kind == "Shells" then 1.25 else 1) + math.random() * 0.15 })
			end
		elseif k >= 0 then
			-- pops out of the spot first, then gets sucked into the counter
			local e = if k < 0.35 then 0.42 * (1 - (1 - k / 0.35) ^ 2) else 0.42 + 0.58 * ((k - 0.35) / 0.65) ^ 2
			local p = f.from * (1 - e) ^ 2 + f.mid * (2 * e * (1 - e)) + f.to * (e * e)
			f.icon.Visible = true
			f.icon.Position = UDim2.fromOffset(p.X, p.Y)
			local s = f.size * (if k < 0.15 then k / 0.15 else 1 - 0.35 * k)
			f.icon.Size = UDim2.fromOffset(s, s)
			f.icon.Rotation = f.spin * k
		end
	end
	if #flights == 0 and flightConn then
		flightConn:Disconnect()
		flightConn = nil
	end
end

local function fly(kind: string, count: number, from: Vector2)
	if not gui.Enabled then
		return
	end
	local to = counterSpot(kind)
	local scale = screenScale()
	local now = os.clock()
	for i = 1, if LOW then math.min(count, 8) else math.min(count, 16) do
		if #flights >= 40 then
			break
		end
		local icon = table.remove(iconPool[kind])
		if not icon then
			icon = makeIcon(kind)
			icon.Visible = false
			icon.Parent = stage
		end
		local a = math.random() * math.pi * 2
		local reach = (60 + math.random() * 130) * scale
		local mid = from + Vector2.new(math.cos(a) * reach * 1.6, math.sin(a) * reach - 90 * scale)
		table.insert(flights, {
			icon = icon :: GuiObject,
			kind = kind,
			t0 = now + (i - 1) * 0.035,
			dur = 0.62 + math.random() * 0.25,
			from = from,
			mid = mid,
			to = to,
			size = (if kind == "Shells" then 46 else 40) * scale,
			spin = math.random(-300, 300),
		})
	end
	if not flightConn then
		flightConn = RunService.RenderStepped:Connect(updateFlights)
	end
end

local function onScreen(pos: Vector3): Vector2
	local size = view()
	local cam = workspace.CurrentCamera
	if cam then
		local p = cam:WorldToViewportPoint(pos)
		if p.Z > 0 then
			return Vector2.new(math.clamp(p.X, 40, size.X - 40), math.clamp(p.Y, 40, size.Y - 40))
		end
	end
	return Vector2.new(size.X * 0.5, size.Y * 0.65)
end

---------------------------------------------------------------------------
-- Letterbox bars (under the HUD, so no text or button is ever covered)
---------------------------------------------------------------------------
local function makeBar(top: boolean): Frame
	local bar = Ui.new("Frame", {
		Name = if top then "BarTop" else "BarBottom",
		AnchorPoint = Vector2.new(0, if top then 0 else 1),
		Position = UDim2.fromScale(0, if top then 0 else 1),
		Size = UDim2.new(1, 0, 0, 0),
		BackgroundColor3 = INK,
		BorderSizePixel = 0,
		Visible = false,
		Parent = low,
	})
	Ui.new("Frame", { Name = "Line", AnchorPoint = Vector2.new(0, if top then 1 else 0), Position = UDim2.fromScale(0, if top then 1 else 0), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = RED, BorderSizePixel = 0, Parent = bar })
	return bar
end
local barTop, barBottom = makeBar(true), makeBar(false)
local barsOn = false
local function barHeight(): number
	local y = view().Y
	return math.floor(y * (if y < 500 then 0.05 else 0.07))
end
local function setBars(on: boolean)
	if barsOn == on then
		return
	end
	barsOn = on
	for _, bar in { barTop, barBottom } do
		bar.Visible = true
		tween(bar, if on then 0.45 else 0.3, { Size = UDim2.new(1, 0, 0, if on then barHeight() else 0) }, Enum.EasingStyle.Quint)
	end
	if not on then
		task.delay(0.35, function()
			if not barsOn then
				barTop.Visible, barBottom.Visible = false, false
			end
		end)
	end
end
-- the bars squeeze in with every heartbeat
local function thumpBars(strength: number)
	if barsOn and not Impact.calm() then
		local h = barHeight()
		for _, bar in { barTop, barBottom } do
			bar.Size = UDim2.new(1, 0, 0, math.floor(h * (1 + 0.35 * strength)))
			tween(bar, 0.3, { Size = UDim2.new(1, 0, 0, h) })
		end
	end
end

---------------------------------------------------------------------------
-- Grab: the egg comes loose
---------------------------------------------------------------------------
local CALL_OUT = { Epic = "EPIC!", Legendary = "LEGENDARY!", Mythic = "MYTHIC!!", Secret = "SECRET!!!" }

local function playGrab(at: Vector3, rarity: string, variant: string, name: string)
	local ok, color = pcall(ClamBuilder.shellColor, rarity, variant)
	if not ok or typeof(color) ~= "Color3" then
		color = GOLD
	end
	local grand = math.max(Config.rarityTier(rarity), if variant == "Golden" or variant == "Diamond" then 2 else 0)
	local spot = at + Vector3.new(0, 0.4, 0)
	SeaFx.ring(spot, color, 8 + grand * 2, 0.5, 1.6)
	task.delay(0.08, SeaFx.ring, spot, WHITE, 5 + grand * 2, 0.45, 0.6, 0.35)
	SeaFx.spark(at + Vector3.new(0, 1.5, 0), color, 14 + grand * 8, 14 + grand * 3)
	if grand > 0 then
		SeaFx.chunks(at + Vector3.new(0, 1.5, 0), { color, color:Lerp(WHITE, 0.5) }, 14 + grand * 8, 22)
	end
	edgeFlash(color, 0.55 + grand * 0.08, 0.5)
	Impact.fovKick(-5 - grand, 0.45)
	Impact.shake(0.45 + grand * 0.15, 0.28)
	sound("impact", { volume = 0.5, pitchVary = 0.06 })
	sound("chime", { volume = 0.4, pitch = 0.9 + Config.rarityIndex(rarity) * 0.08 })
	if grand > 0 then
		sound("bigReward", { volume = 0.5 })
		stamp("grab", CALL_OUT[rarity] or string.upper(variant) .. "!", { color = color, sub = name, y = 0.71, height = 96, hold = 1.5, tilt = 3 })
	end
	if not Impact.calm() then
		task.spawn(Impact.hitstop, nil, 0.06)
	end
end

local function onGrab()
	-- the egg over your head says which one it is; it can land a moment after the event
	local character = player.Character
	local carried = character and (character:FindFirstChild("CarriedClam") or character:WaitForChild("CarriedClam", 0.6))
	local rarity = carried and carried:GetAttribute("Rarity")
	local variant = carried and carried:GetAttribute("Variant")
	local boat = SeaFx.sail.boat
	local target = boat and boat:GetAttribute("ClawTarget")
	local root = rootPart()
	if not root or not player:GetAttribute("Carrying") then
		return
	end
	local at = if typeof(target) == "Vector3" and (target - root.Position).Magnitude < 60 then target else root.Position - Vector3.new(0, 2, 0)
	playGrab(at, if type(rarity) == "string" and Config.Rarities[rarity] then rarity else "Common", if type(variant) == "string" then variant else "Normal", tostring(player:GetAttribute("Carrying")))
end

---------------------------------------------------------------------------
-- Wake: the cut-in panel. It covers a band across the middle for 0.7 s, while the guardian is still
-- shaking itself awake (it only starts to swim 1.6 s after the grab), so nothing is missed.
---------------------------------------------------------------------------
local PANEL_TIME = 0.7
local panel: Frame? = nil

-- a close-up of the real guardian: a copy of the model on screen, or a new one if it isn't drawn
local function portrait(species: string, part: BasePart?): ViewportFrame?
	local source: Model? = nil
	local drawn = workspace:FindFirstChild("LocalGuardians")
	if drawn and part then
		local best = 60
		for _, m in drawn:GetChildren() do
			if m:IsA("Model") and m.Name == species then
				local d = (m:GetPivot().Position - part.Position).Magnitude
				if d < best then
					best, source = d, m
				end
			end
		end
	end
	local model = if source then source:Clone() else FishBuilder.buildSpec(Mobs.spec(species), "Normal")
	for _, d in model:GetDescendants() do
		if d:IsA("BillboardGui") or d:IsA("Light") or d:IsA("ParticleEmitter") then
			d:Destroy()
		elseif d:IsA("BasePart") then
			d.Anchored = true
		end
	end
	local vp = Ui.new("ViewportFrame", {
		Name = "Portrait",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(0.5, 1),
		Ambient = rgb(120, 70, 90),
		LightColor = rgb(255, 214, 190),
		LightDirection = Vector3.new(0.3, 0.9, 0.5), -- lit from below, like a torch under the chin
		ZIndex = 3,
	})
	model.Parent = vp
	local box, size = model:GetBoundingBox()
	local pose = model:GetPivot().Rotation -- every guardian faces its own -Z
	local focus = box.Position + pose.LookVector * size.Z * 0.2
	local dist = math.max(size.Y, size.Z * 0.6, size.X * 0.55) * 1.75 + 1
	local from = focus + (pose.LookVector * 0.8 + pose.RightVector * 0.75 - pose.UpVector * 0.12).Unit * dist
	local cam = Ui.new("Camera", { FieldOfView = 40, CFrame = CFrame.lookAt(from, focus) * CFrame.Angles(0, 0, math.rad(-7)), Parent = vp })
	vp.CurrentCamera = cam
	return vp
end

local function playWake(species: string, part: BasePart?)
	if panel then
		panel:Destroy()
		panel = nil
	end
	local okPic, pic = pcall(portrait, species, part)
	local face: ViewportFrame? = if okPic then pic else nil
	local calm = Impact.calm()
	local tall = if view().Y < 500 then 0.46 else 0.4
	local p = Ui.new("Frame", {
		Name = "WakePanel",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.46),
		Size = UDim2.fromScale(1, if calm then tall else tall * 1.3),
		BackgroundColor3 = WHITE,
		BorderSizePixel = 0,
		ClipsDescendants = true,
		ZIndex = 20,
		Parent = stage,
	})
	panel = p
	Ui.gradient(rgb(150, 14, 44), rgb(52, 6, 32)).Parent = p
	local shapeOk, lines = pcall(Impact.shape, p, "lines", { color = rgb(255, 96, 96), transparency = 0.45, center = UDim2.fromScale(0.27, 0.5), zIndex = 2, zoom = 0.8 })
	if face then
		face.Parent = p
	end
	for _, y in { 0, 1 } do -- thick inked panel borders
		Ui.new("Frame", { AnchorPoint = Vector2.new(0, y), Position = UDim2.fromScale(0, y), Size = UDim2.new(1, 0, 0, 9), BackgroundColor3 = INK, BorderSizePixel = 0, ZIndex = 40, Parent = p })
		Ui.new("Frame", { AnchorPoint = Vector2.new(0, y), Position = UDim2.new(0, 0, y, if y == 0 then 9 else -9), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = PAPER, BorderSizePixel = 0, ZIndex = 40, Parent = p })
	end
	-- the name, slammed on
	local bare = string.gsub(species, "^The ", "")
	local text = Ui.new("Frame", { Name = "Name", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.69, 0.5), Size = UDim2.fromScale(0.56, 0.86), Rotation = -4, ZIndex = 35, Parent = p })
	local slam = Ui.new("UIScale", { Scale = if calm then 1 else 1.9, Parent = text })
	word(text, { Size = UDim2.fromScale(1, 0.2), Position = UDim2.fromScale(0, 0.02), Text = "THE", TextColor3 = PAPER, StrokeThickness = 4, ZIndex = 35 })
	word(text, { Size = UDim2.fromScale(1, 0.4), Position = UDim2.fromScale(0, 0.21), Text = string.upper(bare), TextColor3 = WHITE, StrokeThickness = 6, ZIndex = 36 })
	word(text, { Size = UDim2.fromScale(1, 0.34), Position = UDim2.fromScale(0, 0.62), Text = "WOKE UP!", TextColor3 = rgb(255, 224, 70), StrokeThickness = 6, ZIndex = 36 })

	tween(p, 0.12, { Size = UDim2.fromScale(1, tall) }, Enum.EasingStyle.Quint)
	if not calm then
		tween(slam, 0.14, { Scale = 1 }, Enum.EasingStyle.Quint, Enum.EasingDirection.In)
	end
	sound("impact", { volume = 0.6, pitch = 0.85 })
	music("duck", 0.3, 0.9)
	Impact.shake(0.9, 0.4)
	Impact.fovKick(-7, 0.6)
	task.spawn(function()
		-- wait for the panel to be laid out: the ink is placed from its size on screen
		for _ = 1, 4 do
			RunService.RenderStepped:Wait()
			if p.AbsoluteSize.Y > 1 and (not face or face.AbsoluteSize.Y > 1) then
				break
			end
		end
		if p.AbsoluteSize.Y <= 1 then
			return
		end
		Impact.frames(p, {
			color = RED,
			count = 3,
			strength = 0.9,
			center = UDim2.fromScale(0.27, 0.5),
			viewport = face,
			zIndex = 10,
			cancelled = function()
				return p.Parent == nil
			end,
		})
	end)
	if shapeOk and lines then
		task.spawn(function() -- the lines behind the face keep running
			while p.Parent do
				(lines :: any).aim(0.75 + math.random() * 0.1, if calm then 0.4 else math.random() * 6)
				task.wait(0.07)
			end
		end)
	end
	task.delay(PANEL_TIME - 0.09, function()
		if p.Parent then
			tween(p, 0.09, { Size = UDim2.fromScale(1, 0) }, Enum.EasingStyle.Quint, Enum.EasingDirection.In)
			task.wait(0.09)
		end
		if shapeOk and lines then
			(lines :: any).release()
		end
		p:Destroy()
		if panel == p then
			panel = nil
		end
	end)
end

---------------------------------------------------------------------------
-- The chase itself
---------------------------------------------------------------------------
type Hunt = { part: BasePart?, t0: number, beatAt: number, quietAt: number? }
local hunt: Hunt? = nil
local huntConn: RBXScriptConnection? = nil
local moodSet = false

local function stopHunt()
	hunt = nil
	if huntConn then
		huntConn:Disconnect()
		huntConn = nil
	end
	SeaFx.danger(0)
	setBars(false)
	if moodSet then
		moodSet = false
		music("setMood", nil)
	end
end

-- a second guardian made for this chase can reach us after the event that names it
local function findHunter(): BasePart?
	local all = workspace:FindFirstChild("Guardians")
	local root = rootPart()
	local best, found = 120, nil
	if all and root then
		for _, g in all:GetChildren() do
			local state = g:GetAttribute("State")
			if g:IsA("BasePart") and (state == "Alert" or state == "Chase") then
				local d = (g.Position - root.Position).Magnitude
				if d < best then
					best, found = d, g
				end
			end
		end
	end
	return found
end

local function updateHunt()
	local h = hunt
	if not h then
		return
	end
	local now = os.clock()
	if not h.part and now - h.t0 < 2 then
		h.part = findHunter()
	end
	local state = if h.part and h.part.Parent then h.part:GetAttribute("State") else nil
	-- the server can end a chase without telling us (2 minutes up, a teleport): the guardian turning
	-- round is the sign
	if state ~= "Alert" and state ~= "Chase" and now - h.t0 > 1.5 then
		h.quietAt = h.quietAt or now
		if now - (h.quietAt :: number) > 0.8 then
			stopHunt()
			return
		end
	else
		h.quietAt = nil
	end
	local root = rootPart()
	if not root or not h.part or not h.part.Parent then
		SeaFx.danger(0.2)
		return
	end
	local gap = (h.part.Position - root.Position).Magnitude
	local close = if state == "Chase" then 1 - math.clamp((gap - 10) / 55, 0, 1) else 0
	SeaFx.danger(if state == "Chase" then 0.18 + 0.82 * close else 0.18)
	if state == "Chase" and now >= h.beatAt then
		h.beatAt = now + 1.05 - 0.6 * close
		sound("heartbeat", { volume = 0.2 + 0.65 * close, pitch = 1 + 0.15 * close })
		thumpBars(close)
		if close > 0.72 then
			Impact.shake(0.18 + 0.5 * (close - 0.72) / 0.28, 0.3) -- right behind you
		end
	end
end

local function startHunt(info: any)
	stopHunt()
	local species = if type(info.species) == "string" then info.species else "Guardian"
	local part = if typeof(info.guardian) == "Instance" and info.guardian:IsA("BasePart") then info.guardian else nil
	local h: Hunt = { part = part, t0 = os.clock(), beatAt = 0, quietAt = nil }
	hunt = h
	huntConn = RunService.Heartbeat:Connect(updateHunt)
	task.spawn(onGrab)
	task.delay(0.55, function()
		if hunt ~= h or busy() then
			return
		end
		playWake(species, h.part)
		setBars(true)
		local boss = Mobs.Bosses[info.biome or 0]
		moodSet = true
		music("setMood", if boss and boss.species == species then "boss" else "chase")
	end)
end

---------------------------------------------------------------------------
-- Escaped / caught
---------------------------------------------------------------------------
local function playEscape(shells: number, streak: number)
	local calm = Impact.calm()
	local color = if streak >= 10 then rgb(255, 120, 220) elseif streak >= 5 then rgb(255, 150, 60) elseif streak >= 3 then GOLD else rgb(110, 240, 170)
	-- a held breath, then everything lets go at once
	flashGrade({ Saturation = -0.7, Contrast = 0.25, Brightness = 0.06, TintColor = rgb(255, 246, 225) }, 0.9)
	music("duck", 0.35, 1.1)
	if not calm then
		task.spawn(Impact.hitstop, nil, 0.1)
	end
	task.wait(0.1)
	Impact.fovKick(9, 0.9)
	Impact.shake(0.6, 0.3)
	local sub = if streak >= 10 then "OCEAN LEGEND!  " .. streak .. " IN A ROW" elseif streak >= 5 then "UNSTOPPABLE!  " .. streak .. " IN A ROW" elseif streak >= 2 then streak .. " IN A ROW!" else nil
	stamp("main", "ESCAPED!", { color = color, sub = sub, subColor = GOLD, y = 0.56, height = 120 + math.min(streak, 10) * 2, hold = 1.5 + math.min(streak, 10) * 0.05 })
	edgeFlash(color, 0.5, 0.7)
	if not LOW or streak >= 3 then
		Effects.confetti(stage, PARTY, 24 + math.min(streak, 10) * 5)
	end
	local root = rootPart()
	if root then
		local feet = root.Position - Vector3.new(0, 2.6, 0)
		SeaFx.ring(feet, color, 14, 0.7, 2)
		SeaFx.puff(feet, nil, 16, 14)
		SeaFx.fireworks(root.Position - Vector3.new(0, 0, 10), 3 + math.min(math.floor(streak / 2), 6))
	end
	if streak >= 3 then
		sound("fanfare", { volume = 0.55, pitch = 1 + math.min(streak, 10) * 0.01 })
	end
	task.wait(0.3)
	if shells > 0 then
		local size = view()
		fly("Shells", math.clamp(math.ceil(shells / 2), 3, 14), Vector2.new(size.X * 0.5, size.Y * 0.56))
	end
end

-- two rows of teeth that snap shut from the top and bottom of the screen
type Jaw = { frame: Frame, teeth: { Frame }, top: boolean }
local jaws: { Jaw }? = nil
local TEETH = 9
local function getJaws(): { Jaw }
	if jaws then
		return jaws
	end
	local list = {}
	for _, top in { true, false } do
		local f = Ui.new("Frame", {
			Name = if top then "JawTop" else "JawBottom",
			AnchorPoint = Vector2.new(0, if top then 1 else 0),
			Size = UDim2.fromScale(1, 0.62),
			BackgroundTransparency = 1,
			Visible = false,
			ZIndex = 80,
			Parent = stage,
		})
		local teeth = {}
		for _ = 1, TEETH + (if top then 0 else 1) do
			local tooth = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Rotation = 45, BackgroundColor3 = PAPER, BorderSizePixel = 0, ZIndex = 80, Parent = f })
			Ui.new("UIStroke", { Thickness = 5, Color = INK, Parent = tooth })
			table.insert(teeth, tooth)
		end
		Ui.new("Frame", { Name = "Gum", Size = UDim2.fromScale(1, 1), BackgroundColor3 = rgb(74, 8, 28), BorderSizePixel = 0, ZIndex = 81, Parent = f })
		table.insert(list, { frame = f, teeth = teeth, top = top })
	end
	jaws = list
	return list
end

local jawRun = 0
local function snapJaws()
	jawRun += 1
	local my = jawRun
	local width = view().X
	local side = width / TEETH / math.sqrt(2) -- a square on its corner, as wide as one tooth
	for _, j in getJaws() do
		for i, tooth in j.teeth do
			tooth.Size = UDim2.fromOffset(side, side)
			tooth.Position = UDim2.new((i - (if j.top then 0.5 else 1)) / TEETH, 0, if j.top then 1 else 0, 0)
		end
		j.frame.Position = UDim2.fromScale(0, if j.top then -0.12 else 1.12)
		j.frame.Visible = true
		tween(j.frame, 0.09, { Position = UDim2.fromScale(0, if j.top then 0.45 else 0.55) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end
	task.delay(0.17, function()
		if my ~= jawRun then
			return
		end
		for _, j in getJaws() do
			tween(j.frame, 0.22, { Position = UDim2.fromScale(0, if j.top then -0.15 else 1.15) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end
		task.wait(0.25)
		if my == jawRun then
			for _, j in getJaws() do
				j.frame.Visible = false
			end
		end
	end)
end

-- the lost egg tumbles up off the carry bar and falls out of the screen
local function dropEggIcon()
	local size = view()
	local s = 92 * screenScale()
	local egg = Ui.icon({ Name = "LostEgg", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.84), Size = UDim2.fromOffset(s, s), ZIndex = 28, Parent = stage }, "🥚")
	local side = if math.random() < 0.5 then -1 else 1
	tween(egg, 1.15, { Rotation = side * 420 }, Enum.EasingStyle.Linear)
	tween(egg, 0.4, { Position = UDim2.new(0.5, side * size.X * 0.06, 0.58, 0) })
	task.delay(0.4, function()
		tween(egg, 0.7, { Position = UDim2.new(0.5, side * size.X * 0.14, 1.12, 0) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		task.wait(0.75)
		egg:Destroy()
	end)
end

local function playCaught()
	local calm = Impact.calm()
	local root = rootPart()
	music("duck", 0.2, 1.6)
	if root then
		SeaFx.spark(root.Position, RED, 20, 16)
		SeaFx.chunks(root.Position + Vector3.new(0, 2, 0), { PAPER, RED }, 22, 24)
	end
	if not calm then
		snapJaws()
		task.spawn(Impact.hitstop, nil, 0.08)
	end
	Impact.shake(1.7, 0.55)
	flashGrade({ TintColor = rgb(255, 120, 120), Saturation = -0.35, Contrast = 0.2 }, 1.3)
	-- starts as the teeth meet, so what shows when they open again is the red frame
	task.delay(if calm then 0 else 0.08, function()
		Impact.frames(stage, { color = rgb(214, 20, 48), count = 2, strength = 1.1, zIndex = 60 })
	end)
	task.wait(0.2)
	stamp("main", "CHOMP!", { color = RED, y = 0.52, height = 150, hold = 0.75, tilt = 5 })
	task.wait(0.2)
	dropEggIcon()
	task.wait(0.9)
	if not hunt and not player:GetAttribute("Carrying") and not busy() then
		stamp("main", "GO GET IT BACK!", { color = rgb(255, 170, 90), sub = "Your egg is still down there", y = 0.6, height = 78, hold = 1.8, tilt = 0 })
	end
end

Store.Remotes:WaitForChild("Chase").OnClientEvent:Connect(function(kind: any, info: any)
	info = if type(info) == "table" then info else {}
	if kind == "start" then
		startHunt(info)
	else
		stopHunt()
		if busy() then
			return
		end
		if kind == "escaped" then
			playEscape(tonumber(info.gems) or 0, tonumber(info.streak) or 1)
		elseif kind == "caught" then
			playCaught()
		end
	end
end)
player.CharacterAdded:Connect(stopHunt)
player:GetAttributeChangedSignal("InMiniGame"):Connect(function()
	if player:GetAttribute("InMiniGame") then
		stopHunt()
	end
end)

---------------------------------------------------------------------------
-- Base: cash, tycoon pieces, rebirths, new boats and upgrades
---------------------------------------------------------------------------
local function myPlot(): Instance?
	local index = player:GetAttribute("PlotIndex")
	local map = workspace:FindFirstChild("Map")
	local plots = map and map:FindFirstChild("Plots")
	return if index and plots then plots:FindFirstChild("Plot" .. tostring(index)) else nil
end

-- `seconds` = how many seconds of income this was: a long wait makes a big shower, and standing on
-- the pad only gives a coin a second
local function playCash(seconds: number, sold: boolean)
	local coins = math.clamp(math.floor(2.3 * math.log(1 + seconds, 2)), 1, 16)
	if seconds < 2 then
		coins = 1
	end
	local size = view()
	local from = Vector2.new(size.X * 0.5, size.Y * 0.6)
	if not sold then
		local plot = myPlot()
		local pad = plot and plot:FindFirstChild("CollectPad")
		local root = rootPart()
		if pad and pad:IsA("BasePart") and root and (pad.Position - root.Position).Magnitude < 30 then
			local top = pad.Position + Vector3.new(0, pad.Size.Y / 2 + 0.1, 0)
			from = onScreen(top + Vector3.new(0, 2, 0))
			if coins >= 5 then
				SeaFx.ring(top, GOLD, 7 + coins * 0.4, 0.55, 1.6)
				SeaFx.chunks(top, { GOLD, rgb(150, 240, 130) }, coins * 2.5, 18 + coins)
				SeaFx.spark(top + Vector3.new(0, 1, 0), GOLD, coins, 12)
			end
		elseif seconds < 5 then
			return -- money that came from somewhere else: the counter itself shows it
		end
	end
	if coins >= 5 then
		sound("reward", { volume = 0.3 + coins * 0.02 })
	end
	fly("Cash", coins, from)
end

local cashFrom: string? = nil
local cashAt = 0
Store.Remotes:WaitForChild("Notify").OnClientEvent:Connect(function(text: any, _: any, style: any)
	if style ~= "cash" or type(text) ~= "string" then
		return
	end
	-- the new total comes with the next state; that tells how much it was
	if string.sub(text, 1, 1) == "+" then
		cashFrom, cashAt = "pad", os.clock()
	elseif string.sub(text, 1, 4) == "Sold" then
		cashFrom, cashAt = "sold", os.clock()
	end
end)

local function playRebirth(count: number)
	sound("jackpot", { volume = 0.7 })
	music("duck", 0.25, 2)
	Impact.shake(1, 0.5)
	Impact.frames(stage, { color = rgb(255, 176, 40), count = 4, strength = 1, zIndex = 25 }) -- waits until it is over
	sound("fanfare", { volume = 0.7 })
	stamp("main", "REBIRTH " .. count .. "!", { color = GOLD, sub = "Everything earns more now", y = 0.56, height = 140, hold = 2.2 })
	edgeFlash(GOLD, 0.7, 1)
	Impact.fovKick(12, 1)
	Effects.confetti(stage, PARTY, 80)
	local root = rootPart()
	if root then
		SeaFx.ring(root.Position - Vector3.new(0, 2.6, 0), GOLD, 22, 0.9, 3)
		SeaFx.fireworks(root.Position, 8)
	end
end

local function playBoat(tier: number)
	local def = Config.Boats.Tiers[tier]
	if not def then
		return
	end
	sound("levelUp", { volume = 0.7 })
	stamp("main", "NEW BOAT!", { color = rgb(110, 225, 255), sub = def.name, subColor = GOLD, y = 0.56, height = 112, hold = 2 })
	Effects.confetti(stage, PARTY, 40)
	local root = rootPart()
	if root then
		SeaFx.ring(root.Position - Vector3.new(0, 2.6, 0), rgb(110, 225, 255), 14, 0.7, 2)
		SeaFx.fireworks(root.Position, 3)
	end
end

local function playUpgrade()
	local root = rootPart()
	sound("chime", { volume = 0.45, pitch = 1.1 })
	if root then
		SeaFx.ring(root.Position - Vector3.new(0, 2.6, 0), rgb(150, 240, 170), 8, 0.5, 1.2)
		SeaFx.spark(root.Position, rgb(150, 240, 170), 18, 12)
	end
end

local last: { [string]: number }? = nil
local WATCH = { "cash", "rebirths", "boatTier", "bigTankLevel", "invLevel", "treadmill", "hatchTier" }
Store.onChanged(function(state)
	local now: { [string]: number } = {}
	for _, key in WATCH do
		now[key] = tonumber(state[key]) or 0
	end
	local before = last
	last = now
	local gained = if before then now.cash - before.cash else 0
	local from = if os.clock() - cashAt < 2 then cashFrom else nil
	if gained > 0 then
		cashFrom = nil
	end
	if not before or busy() then
		return -- the first state is what you already had
	end
	if now.rebirths > before.rebirths then
		task.spawn(playRebirth, now.rebirths)
		return
	end
	if from and gained > 0 then
		task.spawn(playCash, gained / math.max(tonumber(state.income) or 0, 1), from == "sold")
	end
	if now.boatTier > before.boatTier and before.boatTier > 0 then
		task.spawn(playBoat, now.boatTier)
	elseif now.bigTankLevel > before.bigTankLevel or now.invLevel > before.invLevel or now.treadmill > before.treadmill or now.hatchTier > before.hatchTier then
		task.spawn(playUpgrade)
	end
end)

-- a new tycoon piece on your own base: client/BuildView drops it in, this throws the confetti when
-- the last part has landed
CollectionService:GetInstanceAddedSignal("BuildPiece"):Connect(function(inst: Instance)
	local at = inst:GetAttribute("BuiltAt")
	if not inst:IsA("Model") or type(at) ~= "number" or workspace:GetServerTimeNow() - at > 3 then
		return
	end
	local big = inst:GetAttribute("Big") == true
	task.wait(if big then 1.7 else 1.1)
	local plot = myPlot()
	if not inst.Parent or not plot or not inst:IsDescendantOf(plot) then
		return
	end
	local box, size = inst:GetBoundingBox()
	local top = box.Position + Vector3.new(0, math.min(size.Y / 2, 14), 0)
	SeaFx.chunks(top, PARTY, if big then 90 else 45, if big then 34 else 24)
	SeaFx.ring(box.Position - Vector3.new(0, size.Y / 2 - 0.3, 0), GOLD, math.clamp(math.max(size.X, size.Z) * 0.6, 8, 40), 0.7, 2)
	sound(if big then "bigReward" else "reward", { volume = 0.5 })
	if big then
		SeaFx.fireworks(top, 5)
	end
end)

---------------------------------------------------------------------------
-- Launching: the splash as your boat drops into the water
---------------------------------------------------------------------------
player:GetAttributeChangedSignal("Boating"):Connect(function()
	local root = rootPart()
	if player:GetAttribute("Boating") and root and not busy() then
		SeaFx.splash(root.Position, 1.5)
		Impact.fovKick(5, 0.6)
	end
end)

---------------------------------------------------------------------------
-- Studio: play one moment by itself (see the top of this file)
---------------------------------------------------------------------------
if RunService:IsStudio() then
	local TESTS: { [string]: () -> () } = {
		grab = function()
			local root = rootPart()
			if root then
				playGrab(root.Position - Vector3.new(0, 2, 0), "Legendary", "Normal", "Legendary Egg")
			end
		end,
		wake = function()
			playWake("Hammerhead Shark", nil)
		end,
		escaped = function()
			playEscape(7, 1)
		end,
		streak = function()
			playEscape(25, 10)
		end,
		caught = playCaught,
		cash = function()
			playCash(120, true)
		end,
		rebirth = function()
			playRebirth(3)
		end,
		boat = function()
			playBoat(4)
		end,
	}
	player:GetAttributeChangedSignal("TestMoment"):Connect(function()
		local test = TESTS[tostring(player:GetAttribute("TestMoment"))]
		if test then
			player:SetAttribute("TestMoment", nil)
			test()
		end
	end)
end

return Moments
