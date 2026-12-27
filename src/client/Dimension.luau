-- The Lost Dimension's opening show, in two scenes:
--   1. THE GATE (home beach), as soon as the new ocean is open (a rebirth + an egg from every zone):
--      the ground shakes, one light for every zone you finished flies into the old stone gate, the
--      gate bursts open, title, gift, and ENTER NOW / LATER.
--   2. THE ARRIVAL, the first time you walk through: a warp tunnel with the creatures you are about to
--      meet, out over Dragonbone Beach, a dive through all eight zones cut to the music, the Star
--      Eater, and down to your own back.
-- The server (DimensionService) remembers what you have seen (state.dimension), gives the gift and
-- loads the ocean ahead (player attribute Arriving). The SKIP button is always there. Calm mode: fewer
-- and slower shots, soft fades, no shaking. The Explorer's Log on the beach plays the arrival again.
--
-- While a scene runs the player attribute InTitle is true: the HUD, notices and other pop-ups wait.
-- Studio: Debug "dimension" 0 forgets both scenes; workspace attribute DimensionTest = "gate" plays the
-- first one straight away, whatever the save says.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local TextService = game:GetService("TextService")
local TweenService = game:GetService("TweenService")
local Lighting = game:GetService("Lighting")

local Shared = ReplicatedStorage.Shared
local ClamBuilder = require(Shared.ClamBuilder)
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local Look = require(Shared.Look)
local Mobs = require(Shared.Mobs)
local BoxMob = require(script.Parent.BoxMob)
local Effects = require(script.Parent.Effects)
local Hud = require(script.Parent.Hud)
local Impact = require(script.Parent.Impact)
local LostSeaFx = require(script.Parent.LostSeaFx)
local Music = require(script.Parent.Music)
local MysticPortal = require(script.Parent.MysticPortal)
local SeaFx = require(script.Parent.SeaFx)
local Sfx = require(script.Parent.Sfx)
local Sky = require(script.Parent.Sky)
local Store = require(script.Parent.Store)
local Title = require(script.Parent.Title)
local Ui = require(script.Parent.Ui)

local Dimension = {}

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local LOW = Look.isLowEnd()
local WORLD = 4
local world = Config.Worlds[WORLD]

local rgb = Color3.fromRGB
local V = Vector3.new
local NEON = Enum.Material.Neon
local WHITE = Color3.new(1, 1, 1)
local CYAN = rgb(80, 230, 255)
local PINK = rgb(255, 90, 220)
local LIME = rgb(150, 255, 70)
local VIOLET = rgb(150, 90, 255)
local GOLD = rgb(255, 205, 90)
local SPACE = rgb(8, 4, 24)
local PARTY = { CYAN, PINK, LIME, GOLD, VIOLET }

-- quiet piano for seven seconds, then the whole orchestra: the second scene is cut to it
local FLIGHT_SONG = { id = 9039919334, gain = 0.78, drop = 7.2, over = 20.8 } -- "Resistance Rising Tag"
-- starts at full power: the gate has just burst open
local GATE_SONG = { id = 9038612583, gain = 1.05 } -- "Unbeatable Valor 30 Second Promo"

local STEP = "DimensionCamera"
local KEYS = "DimensionKeys"

local active = false

---------------------------------------------------------------------------
-- Little helpers
---------------------------------------------------------------------------
local function tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local t = TweenService:Create(inst, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), goal)
	t:Play()
	return t
end

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function piece(parent: Instance, props: { [string]: any }): BasePart
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Material = NEON
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	for k, v in props do
		(p :: any)[k] = v
	end
	p.Parent = parent
	return p
end

-- a soft shine around something bright
local function glow(part: BasePart, color: Color3, size: number)
	Ui.new("ParticleEmitter", {
		Texture = "rbxasset://textures/particles/explosion01_implosion_main.dds",
		Color = ColorSequence.new(color),
		LightEmission = 1,
		LightInfluence = 0,
		Size = NumberSequence.new(size * 0.8, size),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.3, 0.45), NumberSequenceKeypoint.new(1, 1) }),
		Lifetime = NumberRange.new(0.6),
		Rate = 8,
		Speed = NumberRange.new(0),
		Rotation = NumberRange.new(0, 360),
		LockedToPart = true,
		ZOffset = 0.5,
		Parent = part,
	})
end

-- a smooth path through points { camera, looked-at }, k = 0..1
local function along(path: { { Vector3 } }, k: number): CFrame
	local n = #path
	local f = math.clamp(k, 0, 1) * (n - 1)
	local i = math.min(math.floor(f), n - 2)
	local t = f - i
	local function at(which: number): Vector3
		local a, b = path[math.max(i, 1)][which], path[i + 1][which]
		local c, d = path[i + 2][which], path[math.min(i + 3, n)][which]
		return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t)
	end
	return CFrame.lookAt(at(1), at(2))
end

---------------------------------------------------------------------------
-- The scene's own song (the area music is turned down meanwhile); it follows the music slider
---------------------------------------------------------------------------
local songs: { [number]: AudioPlayer } = {}
local speakers: AudioDeviceOutput? = nil

local function song(track: any): AudioPlayer
	local p = songs[track.id]
	if not p then
		if not speakers then
			local out = Instance.new("AudioDeviceOutput")
			out.Name = "DimensionSpeakers"
			out.Parent = SoundService
			speakers = out
		end
		p = Instance.new("AudioPlayer")
		p.Name = "DimensionSong"
		p.Asset = "rbxassetid://" .. track.id
		p.Parent = SoundService
		local w = Instance.new("Wire")
		w.SourceInstance = p
		w.TargetInstance = speakers
		w.Parent = p
		songs[track.id] = p
	end
	return p
end

local function songLevel(track: any): number
	local s = Store.state and Store.state.settings
	local v = s and s.music
	return track.gain * (if type(v) == "number" and v == v then math.clamp(v, 0, 1) else 0.5)
end

local function playSong(track: any, from: number?)
	local p = song(track)
	Music.duck(0, 40)
	p.Volume = songLevel(track)
	p.TimePosition = from or 0
	p:Play()
end

local function stopSong(track: any, seconds: number)
	local p = songs[track.id]
	if p then
		tween(p, seconds, { Volume = 0 })
		task.delay(seconds + 0.1, function()
			p:Stop()
		end)
	end
end

---------------------------------------------------------------------------
-- The stage: takes the camera and the screen, and always gives them back
---------------------------------------------------------------------------
type Stage = {
	gui: ScreenGui,
	folder: Folder,
	text: Frame,
	cover: Frame,
	skipped: boolean,
	closed: boolean,
	zero: number,
	calm: boolean,
	shoot: ((number, number) -> (CFrame?, number?)) -> (),
	tick: ((number) -> ()) -> (() -> ()),
	wait: (number) -> boolean,
	at: (number) -> boolean,
	fade: (Color3, number, number) -> (),
	close: () -> (),
	onKey: ((string) -> ())?,
	skipButton: TextButton,
}

local function openStage(): Stage
	Ui.closeWindows()
	player:SetAttribute("InTitle", true)
	local gui = Ui.new("ScreenGui", { Name = "Dimension", ResetOnSpawn = false, ScreenInsets = Enum.ScreenInsets.None, DisplayOrder = 96, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = playerGui })
	local restoreGuis = Title.hideGuis(gui)
	local folder = Instance.new("Folder")
	folder.Name = "DimensionScene"
	folder.Parent = workspace

	-- a click anywhere stops here, so nothing behind it reacts
	Ui.new("TextButton", { Name = "Shield", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 1, Selectable = false, Parent = gui }):SetAttribute("NoSfx", true)
	local bars = {}
	for _, up in { true, false } do
		local bar = Ui.new("Frame", { Name = "Bar", BackgroundColor3 = Color3.new(0, 0, 0), BorderSizePixel = 0, AnchorPoint = Vector2.new(0, if up then 0 else 1), Position = UDim2.fromScale(0, if up then 0 else 1), Size = UDim2.fromScale(1, 0), ZIndex = 6, Parent = gui })
		tween(bar, 0.5, { Size = UDim2.fromScale(1, 0.085) }, Enum.EasingStyle.Quint)
		table.insert(bars, bar)
	end
	local cover = Ui.new("Frame", { Name = "Cover", BackgroundColor3 = WHITE, BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 7, Parent = gui })
	-- everything written on the screen lives in a 1040 x 640 frame that is fitted to the device
	local text = Ui.new("Frame", { Name = "Text", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(1040, 640), ZIndex = 9, Parent = gui })
	local fit = Ui.new("UIScale", { Parent = text })
	local skip = Ui.button({ Name = "Skip", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -24, 0.085, 12), Size = UDim2.fromOffset(112, 46), Text = "SKIP »", BackgroundTransparency = 0.25, ZIndex = 10, Parent = gui }, rgb(60, 50, 96))

	local camera = workspace.CurrentCamera
	local savedFov = camera.FieldOfView
	local shot: ((number, number) -> (CFrame?, number?))? = nil
	local shotAt = 0
	local ticks: { (number) -> () } = {}
	local viewSize = Vector2.zero
	local promptsOn = ProximityPromptService.Enabled
	ProximityPromptService.Enabled = false

	-- hold the character still (not in a boat or on the treadmill, they have their own hold)
	local held: BasePart? = nil
	do
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if root and humanoid and not humanoid.SeatPart and not root.Anchored and not root:FindFirstChildOfClass("AlignPosition") then
			root.AssemblyLinearVelocity = Vector3.zero
			root.Anchored = true
			held = root
		end
	end

	local stage: Stage = {
		gui = gui,
		folder = folder,
		text = text,
		cover = cover,
		skipButton = skip,
		skipped = false,
		closed = false,
		zero = os.clock(),
		calm = Impact.calm(),
	} :: any

	function stage.shoot(fn)
		shot = fn
		shotAt = os.clock()
	end
	function stage.tick(fn)
		table.insert(ticks, fn)
		return function()
			local i = table.find(ticks, fn)
			if i then
				table.remove(ticks, i)
			end
		end
	end
	-- both return false when the player skipped (or the stage is gone)
	function stage.wait(seconds: number): boolean
		local untilT = os.clock() + seconds
		while os.clock() < untilT and not stage.skipped and not stage.closed do
			RunService.Heartbeat:Wait()
		end
		return not stage.skipped and not stage.closed
	end
	function stage.at(t: number): boolean
		return stage.wait(math.max(0, stage.zero + t - os.clock()))
	end
	-- the full-screen colour: from its look now to `transparency`
	function stage.fade(color: Color3, transparency: number, seconds: number)
		cover.BackgroundColor3 = color
		if seconds <= 0 then
			cover.BackgroundTransparency = transparency
		else
			tween(cover, seconds, { BackgroundTransparency = transparency }, Enum.EasingStyle.Sine)
		end
	end
	function stage.close()
		if stage.closed then
			return
		end
		stage.closed = true
		pcall(function()
			RunService:UnbindFromRenderStep(STEP)
		end)
		pcall(function()
			ContextActionService:UnbindAction(KEYS)
		end)
		if held and held.Parent then
			held.Anchored = false
		end
		ProximityPromptService.Enabled = promptsOn
		local cam = workspace.CurrentCamera
		if cam then
			cam.FieldOfView = savedFov
			cam.CameraType = Enum.CameraType.Custom
			local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
			if humanoid then
				cam.CameraSubject = humanoid
			end
		end
		LostSeaFx.sky(nil)
		Sky.hold(nil, 4)
		Music.unduck()
		restoreGuis()
		player:SetAttribute("InTitle", false)
		folder:Destroy()
		skip.Visible = false
		for _, bar in bars do
			tween(bar, 0.4, { Size = UDim2.fromScale(1, 0) }, Enum.EasingStyle.Quint, Enum.EasingDirection.In)
		end
		tween(cover, 0.4, { BackgroundTransparency = 1 })
		text.Visible = false
		task.delay(0.6, function()
			gui:Destroy()
		end)
	end

	skip.Activated:Connect(function()
		stage.skipped = true
	end)
	-- the keys do nothing behind the scene; Enter / A and Backspace / B answer the question at the gate
	pcall(function()
		ContextActionService:BindActionAtPriority(KEYS, function(_, state, input)
			if state == Enum.UserInputState.Begin and stage.onKey then
				local code = input.KeyCode
				if code == Enum.KeyCode.Return or code == Enum.KeyCode.KeypadEnter or code == Enum.KeyCode.ButtonA then
					stage.onKey("yes")
				elseif code == Enum.KeyCode.Backspace or code == Enum.KeyCode.ButtonB then
					stage.onKey("no")
				end
			end
			return Enum.ContextActionResult.Sink
		end, false, Enum.ContextActionPriority.High.Value + 1000, table.unpack(Title.KEYS))
	end)

	RunService:BindToRenderStep(STEP, Enum.RenderPriority.Camera.Value + 1, function(dt)
		local cam = workspace.CurrentCamera
		if not cam then
			return
		end
		if cam.CameraType ~= Enum.CameraType.Scriptable then
			cam.CameraType = Enum.CameraType.Scriptable
		end
		if shot then
			local ok, cf, fov = pcall(shot, os.clock() - shotAt, dt)
			if ok and typeof(cf) == "CFrame" and cf.Position == cf.Position then
				cam.CFrame = cf
				cam.FieldOfView = math.clamp(fov or 62, 20, 115)
			end
		end
		for _, fn in table.clone(ticks) do
			local ok, err = pcall(fn, dt)
			if not ok then
				local i = table.find(ticks, fn)
				if i then
					table.remove(ticks, i)
				end
				warn("[Dimension] " .. tostring(err))
			end
		end
		if cam.ViewportSize ~= viewSize then
			viewSize = cam.ViewportSize
			fit.Scale = math.clamp(math.min(viewSize.X / 1060, viewSize.Y / 660), 0.3, 1.8)
		end
	end)
	return stage
end

-- fly the camera down to where the normal one takes over
local function swoop(stage: Stage, seconds: number)
	local cam = workspace.CurrentCamera
	local from, fov0 = cam.CFrame, cam.FieldOfView
	stage.shoot(function(t)
		local k = smooth(t / seconds)
		local goal = Title.gameplayCF()
		local lift = V(0, math.sin(k * math.pi) * 5, 0)
		return CFrame.new(from.Position:Lerp(goal.Position, k) + lift) * from:Lerp(goal, k).Rotation, fov0 + (70 - fov0) * k
	end)
	local untilT = os.clock() + seconds
	while os.clock() < untilT and not stage.closed do
		RunService.Heartbeat:Wait()
	end
end

---------------------------------------------------------------------------
-- Words
---------------------------------------------------------------------------
-- a line in the lower part of the picture
local function caption(stage: Stage, words: string, seconds: number, color: Color3?, quick: boolean?)
	local fadeIn, fadeOut = if quick then 0.08 else 0.35, if quick then 0.1 else 0.3
	local l = Ui.label({ Name = "Caption", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 512), Size = UDim2.fromOffset(980, 56), Text = words, TextColor3 = color or WHITE, TextTransparency = 1, StrokeThickness = 4, Parent = stage.text })
	local stroke = l:FindFirstChildOfClass("UIStroke") :: UIStroke
	stroke.Transparency = 1
	tween(l, fadeIn, { TextTransparency = 0 })
	tween(stroke, fadeIn, { Transparency = 0 })
	task.delay(seconds, function()
		if l.Parent then
			tween(l, fadeOut, { TextTransparency = 1 })
			tween(stroke, fadeOut, { Transparency = 1 })
			task.wait(fadeOut + 0.05)
			l:Destroy()
		end
	end)
end

-- One row of huge letters that slam in one after the other. Returns the seconds it takes.
local function slam(stage: Stage, parent: Instance, words: string, y: number, size: number, top: Color3, bottom: Color3): number
	local holder = Ui.new("Frame", { Name = words, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, y), Size = UDim2.fromOffset(10, 10), ZIndex = 2, Parent = parent })
	local widths, total = {}, 0
	for i = 1, #words do
		local ch = string.sub(words, i, i)
		local w = if ch == " " then size * 0.3 else TextService:GetTextSize(ch, 100, Ui.FONT, Vector2.new(1000, 1000)).X * size / 100 + size * 0.075
		widths[i] = w
		total += w
	end
	local x, n = -total / 2, 0
	for i = 1, #words do
		local ch = string.sub(words, i, i)
		if ch ~= " " then
			n += 1
			local my = n
			local f = Ui.new("Frame", { Name = ch, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x + widths[i] / 2, 0), Size = UDim2.fromOffset(widths[i], size), Visible = false, Parent = holder })
			local grow = Ui.new("UIScale", { Scale = if stage.calm then 1 else 3.2, Parent = f })
			for layer = 1, 2 do
				local back = layer == 1
				local l = Ui.new("TextLabel", {
					BackgroundTransparency = 1,
					AnchorPoint = Vector2.new(0.5, 0.5),
					Position = UDim2.new(0.5, 0, 0.5, if back then size * 0.07 else 0),
					Size = UDim2.fromOffset(size * 1.5, size * 1.5),
					Font = Ui.FONT,
					Text = ch,
					TextSize = math.min(size, 100),
					TextColor3 = if back then rgb(30, 10, 70) else WHITE,
					ZIndex = layer,
					Parent = f,
				})
				Ui.new("UIStroke", { Thickness = math.max(3, size * 0.045), Color = rgb(30, 10, 70), LineJoinMode = Enum.LineJoinMode.Round, Parent = l })
				if size > 100 then -- text stops at 100: the rest is scaled up
					Ui.new("UIScale", { Scale = size / 100, Parent = l })
				end
				if not back then
					Ui.new("UIGradient", { Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, top), ColorSequenceKeypoint.new(0.4, top), ColorSequenceKeypoint.new(0.68, bottom), ColorSequenceKeypoint.new(1, bottom) }), Rotation = 90, Parent = l })
				end
			end
			task.delay((n - 1) * 0.055, function()
				f.Visible = true
				tween(grow, 0.16, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				task.wait(0.15)
				if my % 2 == 1 and not stage.closed then
					Ui.sound("thud", { volume = 0.4, pitch = 0.9 + my * 0.03 })
					Impact.shake(0.35, 0.16)
				end
			end)
		end
		x += widths[i]
	end
	-- then it breathes, letter by letter
	local t0 = os.clock()
	local kids = holder:GetChildren()
	stage.tick(function()
		if stage.calm then
			return
		end
		local t = os.clock() - t0
		for i, f in kids do
			(f :: any).Rotation = math.sin(t * 1.9 - i * 0.6) * 2.2
		end
	end)
	return n * 0.055 + 0.2
end

---------------------------------------------------------------------------
-- Scene 1: the gate
---------------------------------------------------------------------------
local function gateParts(): (BasePart?, Instance?)
	local map = workspace:FindFirstChild("Map")
	local portals = map and map:FindFirstChild("Portals")
	local portal = portals and portals:FindFirstChild("Portal" .. WORLD)
	local core = portal and portal:FindFirstChild("PortalCore")
	return if core and core:IsA("BasePart") then core else nil, portal
end

-- the galaxy that turns inside the open gate
local function galaxy(stage: Stage, mid: CFrame, radius: number)
	local n = if LOW then 34 else 70
	local dots: { BasePart }, where = {}, {}
	for i = 1, n do
		local k = i / n
		local arm = i % 2
		local size = 0.3 + (1 - k) * 0.55
		dots[i] = piece(stage.folder, { Name = "Star", Shape = Enum.PartType.Ball, Size = Vector3.one * size, Color = if k < 0.25 then rgb(255, 236, 180) elseif arm == 0 then CYAN:Lerp(VIOLET, k) else PINK:Lerp(VIOLET, k) })
		where[i] = { r = radius * (0.06 + 0.94 * k), a = arm * math.pi + k * 5.2, wob = math.random() * 6 }
	end
	local cfs = table.create(n)
	local t0 = os.clock()
	stage.tick(function()
		local t = os.clock() - t0
		local open = smooth(t / 0.7)
		for i, w in where do
			local a = w.a - t * (1.5 - 0.7 * w.r / radius)
			cfs[i] = mid * CFrame.new(math.cos(a) * w.r * open, math.sin(a) * w.r * open, math.sin(t * 2 + w.wob) * 0.35)
		end
		workspace:BulkMoveTo(dots, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end)
end

local function gift(stage: Stage)
	local row = Ui.new("Frame", { Name = "Gift", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 408), Size = UDim2.fromOffset(620, 128), ZIndex = 3, Parent = stage.text })
	local G = Config.DimensionGift
	local cards = {
		{ x = -156, title = "+" .. G.gems, sub = "Seashells" },
		{ x = 156, title = ClamBuilder.displayName(G.egg, nil, Config.GALACTIC), sub = "Alien fish inside!" },
	}
	for i, c in cards do
		local card = Ui.panel({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, c.x, 0.5, 0), Size = UDim2.fromOffset(296, 120), Visible = false, Parent = row }, rgb(44, 32, 92))
		if i == 1 then
			Ui.icon({ Position = UDim2.fromOffset(12, 14), Size = UDim2.fromOffset(92, 92), TextScaled = true, Parent = card }, Ui.SHELL)
		else
			local ok, egg = pcall(ClamBuilder.build, G.egg, "Normal", 1, false, Config.GALACTIC)
			if ok and egg then
				Ui.viewport({ Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(106, 108), ZIndex = 2, Parent = card }, egg, { yaw = 20, pitch = 6, zoom = 2.2 })
			end
		end
		Ui.label({ Position = UDim2.fromOffset(114, 24), Size = UDim2.fromOffset(172, 42), Text = c.title, TextColor3 = GOLD, TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 2, Parent = card })
		Ui.label({ Position = UDim2.fromOffset(114, 66), Size = UDim2.fromOffset(172, 28), Text = c.sub, TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 2, Parent = card })
		task.delay((i - 1) * 0.3, function()
			card.Visible = true
			Ui.pop(card)
			Ui.sound(if i == 1 then "reward" else "bigReward", { volume = 0.7 })
		end)
	end
	return row
end

-- returns true when the player wants to go in right now
local function gateScene(stage: Stage, core: BasePart, portal: Instance): boolean
	local calm = stage.calm
	local C = core.Position
	local front = -core.CFrame.LookVector -- the side that looks at the plaza
	local side = V(-front.Z, 0, front.X)
	local up = V(0, 1, 0)

	-- the dragon gate (client/MysticPortal): the scene plays it like an instrument
	local gate: any = nil
	local function wake()
		if gate or stage.closed then
			return
		end
		gate = MysticPortal.get()
		if gate then
			gate.scripted = true
			gate.goal, gate.power, gate.circle, gate.gather = 0, 0, 0, 0
			for i in MysticPortal.SIGNS do
				gate.light(i, false)
			end
			stage.folder.Destroying:Once(function()
				MysticPortal.release(gate)
			end)
		end
	end
	wake()

	-- asleep until the last light is in
	local swirl = core:FindFirstChildOfClass("ParticleEmitter")
	local plain = portal:GetAttribute("GateScale") == nil -- without the dragons: a glowing sheet in a stone frame
	if plain then
		core.Color = rgb(40, 32, 60)
		core.Transparency = 0.35
	end
	if swirl then
		swirl.Enabled = false
	end
	-- its sign stays blank until it is open
	local signs = {}
	for _, s in portal:GetDescendants() do
		if s:IsA("SurfaceGui") and s.Enabled then
			s.Enabled = false
			table.insert(signs, s)
		end
	end
	local function showSigns()
		for _, s in signs do
			s.Enabled = true
		end
	end
	stage.folder.Destroying:Once(showSigns)
	local grade = Ui.new("ColorCorrectionEffect", { Name = "DimensionGrade", Parent = Lighting })
	stage.folder.Destroying:Once(function()
		grade:Destroy()
	end)
	song(GATE_SONG) -- start loading it
	pcall(function()
		player:RequestStreamAroundAsync(C, 2)
	end)

	-- 0.0  something is happening, right where you stand
	Music.duck(0.15, 40)
	stage.zero = os.clock()
	Sfx.play("rumble", { volume = 1 })
	Impact.shake(0.6, 1.6)
	caption(stage, "Something is waking up...", 1.5)
	tween(grade, 1.6, { Brightness = -0.02, Saturation = 0.05, TintColor = rgb(226, 212, 255) })
	Sky.hold(0.82, 2.6) -- the day runs out in fast motion

	local lights: { any } = {}
	local spin, pull = 0, 0
	local R = 9.4 -- the ring of lights stands in front of the arch
	local mid = CFrame.lookAt(C, C + front)

	stage.at(1.5)
	wake() -- (it may only have streamed in just now)
	local s: number = if gate then gate.s else 0
	local GROUND = V(C.X, 1.6, C.Z)
	if not stage.skipped and not stage.closed then
		-- 1.5  the gate
		Ui.sound("whoosh", { volume = 0.6 })
		stage.shoot(function(t)
			local k = t / 5
			local e = smooth(k)
			if gate then
				-- up the walk from the bases, the dragons growing against the sky
				local pos = GROUND + front * (53 - 17 * e) + side * (3 - 8 * e) + up * (2.4 + 1.6 * e)
				return CFrame.lookAt(pos, GROUND + up * (15 + 1.5 * e)), 60 + 6 * e
			end
			-- (this side stays clear of the bait shack and the palms)
			local pos = C + front * (45 - 17 * e) - side * (17 - 14 * e) - up * (1.5 + e)
			return CFrame.lookAt(pos, C + up * (5 - 1.5 * e)), 62 - 8 * e
		end)
		-- stones lift off the sand
		local stones = {}
		for i = 1, if gate then 0 elseif LOW then 7 else 14 do
			local a = i * 2.4
			local w = 0.7 + (i % 4) * 0.45
			stones[i] = {
				part = piece(stage.folder, { Name = "Stone", Material = Enum.Material.Slate, Color = rgb(96, 86, 78), Size = V(w, w * 0.8, w * 1.1) }),
				at = C + side * (math.cos(a) * (10 + i % 5 * 2)) + front * (math.sin(a) * 7) - up * 7,
				rise = 5 + (i * 3.7) % 9,
				phase = i,
			}
		end
		local s0 = os.clock()
		stage.tick(function()
			local t = os.clock() - s0
			for _, st in stones do
				local k = smooth((t - st.phase * 0.12) / 3)
				st.part.CFrame = CFrame.new(st.at + up * (st.rise * k + math.sin(t * 1.4 + st.phase) * 0.4 * k)) * CFrame.Angles(t * 0.5 + st.phase, t * 0.7, 0)
			end
		end)

		-- one light for each zone of the first ocean, then a golden one for the rebirth
		local zones = {}
		for _, b in Config.Biomes do
			if b.world == world.needs then
				table.insert(zones, { name = b.name, color = b.accent })
			end
		end
		table.insert(zones, { name = "REBIRTH", color = GOLD, last = true })
		local gap = 3.4 / #zones
		for i, z in zones do
			local ball = piece(stage.folder, { Name = "Light", Shape = Enum.PartType.Ball, Size = Vector3.one * (if z.last then 2.3 else 1.7), Color = z.color, Transparency = 1 })
			Ui.new("PointLight", { Color = z.color, Range = 12, Brightness = 0.5, Parent = ball })
			glow(ball, z.color, if z.last then 8 else 6)
			local a0, a1 = Ui.new("Attachment", { Position = V(0, 0.6, 0), Parent = ball }), Ui.new("Attachment", { Position = V(0, -0.6, 0), Parent = ball })
			Ui.new("Trail", { Attachment0 = a0, Attachment1 = a1, Lifetime = 0.55, LightEmission = 1, LightInfluence = 0, Color = ColorSequence.new(z.color, z.color), Transparency = NumberSequence.new(0.15, 1), WidthScale = NumberSequence.new(1, 0), Parent = ball })
			lights[i] = {
				ball = ball,
				angle = math.pi / 2 - (i - 1) / #zones * 2 * math.pi,
				from = C - front * 110 + side * (((i * 37) % 90) - 45) + up * (16 + (i * 23) % 40),
				start = i * gap - 0.75,
				landed = false,
				zone = z,
			}
		end
		local l0 = os.clock()
		stage.tick(function(dt)
			local t = os.clock() - l0
			spin += dt * (0.25 + pull * 11)
			for i, l in lights do
				local k = math.clamp((t - l.start) / 0.75, 0, 1)
				if k > 0 and not (l.landed and gate) then
					l.ball.Transparency = 0
					local a = l.angle + spin
					local r = R * (1 - pull * 0.94)
					local home = C + side * (math.cos(a) * r) + up * (math.sin(a) * r + 5.5 * (1 - pull)) + front * (5 - 4 * pull)
					if gate then
						home = gate.stoneAt(i) -- each light has its own rune tablet
					end
					local e = 1 - (1 - k) ^ 3
					l.ball.Position = l.from:Lerp(home, e) + up * (math.sin(e * math.pi) * 14)
					if k >= 1 and not l.landed then
						l.landed = true
						Ui.sound("chime", { volume = 0.6, pitch = 0.75 + i * 0.09 })
						SeaFx.spark(l.ball.Position, l.zone.color, 14, 10)
						Impact.shake(0.25, 0.2)
						if gate then
							-- the sign takes the light, and the whirlpool stirs a little more
							gate.light(i, true)
							gate.goal = i / #lights * 0.42
							l.ball.Transparency = 1
							for _, c in l.ball:GetChildren() do
								if c:IsA("ParticleEmitter") or c:IsA("PointLight") then
									c.Enabled = false
								end
							end
						end
						caption(stage, if l.zone.last then l.zone.name .. "!" else string.upper(l.zone.name) .. "  ✓", gap - 0.12, l.zone.color:Lerp(WHITE, 0.35), true)
					end
				end
			end
		end)
	end

	-- 5.2  round and round, into the middle
	if stage.at(5.2) then
		Ui.sound("riser", { volume = 0.9 })
		local p0 = os.clock()
		stage.tick(function()
			pull = smooth((os.clock() - p0) / 1.25) ^ 1.6
			if gate and #lights > 0 then
				gate.gather = pull
				gate.goal = 0.42 + pull * 0.5
			end
		end)
		Impact.shake(0.8, 1.3)
	end
	stage.at(6.5)

	-- 6.5  open!
	local skipped = stage.skipped
	stage.skipped = false
	stage.skipButton.Visible = false
	Store.request("Dimension", "unlocked") -- the gift is yours, whatever happens from here
	playSong(GATE_SONG)
	local function burst()
		for _, l in lights do
			l.ball:Destroy()
		end
		table.clear(lights)
		if gate then
			-- the tablets are flung out again and circle it from now on
			for i in MysticPortal.SIGNS do
				gate.light(i, true)
			end
			gate.goal, gate.power, gate.speed = 1, 3.2, 0.45
			local g0 = os.clock()
			stage.tick(function()
				gate.gather = 1 - smooth((os.clock() - g0) / 0.9)
			end)
		elseif plain then
			core.Color = world.color
			core.Transparency = 0.2
			galaxy(stage, mid * CFrame.new(0, 0, -0.9), 5.6)
		end
		if swirl then
			swirl.Enabled = true
		end
		grade.Brightness, grade.Saturation, grade.TintColor = 0.12, 0.25, WHITE
		tween(grade, 1.8, { Brightness = -0.02, Saturation = 0.12, TintColor = rgb(232, 222, 255) })
		-- a pillar of light, straight up
		local base = if gate then GROUND + up * (MysticPortal.HEART.Y * s) else C
		for i, w in { { 5, CYAN, 0.55 }, { 2.4, WHITE, 0.1 } } do
			local beam = piece(stage.folder, { Name = "Beam", Shape = Enum.PartType.Cylinder, Size = V(700, 0.2, 0.2), CFrame = CFrame.new(base + up * 350) * CFrame.Angles(0, 0, math.pi / 2), Color = w[2], Transparency = w[3] })
			tween(beam, 0.35, { Size = V(700, w[1], w[1]) }, Enum.EasingStyle.Back)
			local t0 = os.clock()
			stage.tick(function()
				local t = os.clock() - t0
				if t > 0.4 then
					local d = w[1] * (1 + math.sin(t * 5 + i) * 0.1)
					beam.Size = V(700, d, d)
				end
			end)
		end
		for i = 1, 3 do
			task.delay((i - 1) * 0.16, function()
				if not stage.closed then
					SeaFx.ring(if gate then GROUND else C - up * 5.6, if i == 2 then PINK else CYAN, 34 + i * 12, 0.9, 3.4 - i * 0.6)
				end
			end)
		end
		SeaFx.chunks(C + front * 2, PARTY, if LOW then 40 else 90, 36)
		-- another world's planet comes up behind the gate
		LostSeaFx.sky({ dir = -front * 1 + side * (if gate then 0.78 else 0.34), rise = if gate then 0.62 else 0.5, seconds = 2.6 })
		stage.shoot(function(t)
			local e = 1 - (1 - math.clamp(t / 1.5, 0, 1)) ^ 3
			local turn = math.sin(t * 0.22) * 4
			if gate then
				-- first only the gate: out of the whirlpool, round the dragons, then back for the title
				local k = smooth(t / 3.4)
				local eye = GROUND + front * (17 + 31 * k) + side * (13 * math.sin(k * math.pi) - 4 * k + turn) + up * (5 + 7 * math.sin(k * math.pi) + 0.5 * k)
				return CFrame.lookAt(eye, GROUND + up * (8.5 + 9.5 * k)), 60 + 10 * k
			end
			local pos = C + front * (17 + 23 * e) - side * (3 + 5 * e + turn) - up * (1.5 + 1.5 * e)
			pos = V(pos.X, math.max(pos.Y, 3), pos.Z)
			return CFrame.lookAt(pos, C + up * (1 + 9 * e)), 54 + 16 * e
		end)
	end
	Sfx.stop("rumble")
	Sfx.play("impact")
	Sfx.play("boom", { volume = 1 })
	if skipped then
		burst()
	else
		Impact.shake(2.4, 0.9)
		Impact.frames(stage.gui, { color = VIOLET, count = 4, strength = 1.2, zIndex = 5, onCover = burst })
	end

	-- the title
	Impact.fovKick(14, 1)
	Effects.confetti(stage.gui, PARTY, 90)
	SeaFx.fireworks(C + up * 6, 9)
	if gate and not skipped then
		stage.wait(2.9) -- let them look at it
	end
	local shade = Ui.new("Frame", { Name = "Shade", BackgroundColor3 = SPACE, BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 4, Parent = stage.gui })
	Ui.new("UIGradient", { Rotation = 90, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.55), NumberSequenceKeypoint.new(0.45, 0.8), NumberSequenceKeypoint.new(1, 0.3) }), Parent = shade })
	tween(shade, 0.8, { BackgroundTransparency = 0 })
	local head = Ui.label({ Name = "Head", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 92), Size = UDim2.fromOffset(800, 46), Text = "NEW DIMENSION UNLOCKED!", TextColor3 = LIME, StrokeThickness = 4, Parent = stage.text })
	Ui.pop(head)
	stage.wait(0.3)
	slam(stage, stage.text, "THE LOST", 172, 96, WHITE, CYAN)
	stage.wait(0.42)
	slam(stage, stage.text, "DIMENSION", 284, 140, rgb(255, 236, 170), PINK)
	stage.wait(1)
	Sfx.play("fanfare", { volume = 0.5 })
	gift(stage)
	stage.wait(0.9)

	-- go now, or later?
	local answer: string? = nil
	local buttons = Ui.new("Frame", { Name = "Answer", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 552), Size = UDim2.fromOffset(640, 92), ZIndex = 3, Parent = stage.text })
	local pulseBox = Ui.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, -84, 0.5, 0), Size = UDim2.fromOffset(380, 88), Parent = buttons })
	local pulse = Ui.new("UIScale", { Parent = pulseBox })
	local go = Ui.button({ Name = "Enter", Size = UDim2.fromScale(1, 1), Text = "ENTER NOW!", TextColor3 = WHITE, Parent = pulseBox }, rgb(80, 214, 120), function()
		answer = answer or "yes"
	end)
	Ui.shadow(go, { Name = "Halo", Color = LIME, Transparency = 0.3, BlurRadius = UDim.new(0, 34), ZIndex = -2 })
	Ui.button({ Name = "Later", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 222, 0.5, 0), Size = UDim2.fromOffset(180, 66), Text = "Later", Parent = buttons }, rgb(96, 84, 150), function()
		answer = answer or "no"
	end)
	stage.onKey = function(what)
		answer = answer or what
	end
	Ui.pop(buttons)
	if not calm then
		TweenService:Create(pulse, TweenInfo.new(0.7, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.07 }):Play()
	end
	local asked = os.clock()
	local shineAt = 0
	while not answer and not stage.closed and os.clock() - asked < 60 do
		if os.clock() > shineAt then
			shineAt = os.clock() + 2.4
			Ui.shine(go, 30, 0.7, 0.6)
		end
		RunService.Heartbeat:Wait()
	end
	stage.onKey = nil
	buttons.Visible = false
	if answer ~= "yes" then
		stopSong(GATE_SONG, 1)
		tween(shade, 0.5, { BackgroundTransparency = 1 })
		stage.text.Visible = false
		swoop(stage, 1.5)
		return false
	end

	-- into the light
	Ui.sound("whoosh")
	Sfx.play("riser", { volume = 0.8 })
	stopSong(GATE_SONG, 1.1)
	stage.text.Visible = false
	tween(shade, 0.3, { BackgroundTransparency = 1 })
	local cam = workspace.CurrentCamera
	local from = cam.CFrame
	stage.shoot(function(t)
		local k = math.clamp(t / 0.95, 0, 1) ^ 2.4
		local goal = CFrame.lookAt(C + front * 0.6, C - front * 10)
		return CFrame.new(from.Position:Lerp(goal.Position, k)) * from:Lerp(goal, math.min(1, k * 2.2)).Rotation, 70 + 34 * k
	end)
	stage.wait(0.62)
	stage.fade(WHITE, 0, 0.3)
	stage.wait(0.34)
	return true
end

---------------------------------------------------------------------------
-- Scene 2: the arrival
---------------------------------------------------------------------------
-- who drifts past in the tunnel: { seconds, fish, size in studs, side -1..1, height -1..1 }
local PARADE = {
	{ 0.5, "Gloop Fry", 7, -0.7, 0.1 },
	{ 1.2, "UFO Flounder", 12, 0.75, 0.35 },
	{ 2.0, "Tri-Eye Tetra", 7, -0.5, -0.5 },
	{ 2.5, "Robo Shark", 15, -0.8, 0.2 },
	{ 3.3, "Alien Queen Jelly", 13, 0.7, -0.1 },
	{ 4.1, "Tiny Planet Puffer", 11, -0.65, 0.5 },
	{ 4.7, "Starship Whale", 24, 0.85, -0.35 },
	{ 5.5, "Galaxy Serpent", 22, -0.85, -0.1 },
	{ 6.1, "Cosmic Overlord", 18, 0.6, 0.5 },
}

local function tunnel(stage: Stage, drop: number): (number, number) -> (CFrame?, number?)
	local box = Instance.new("Folder")
	box.Name = "Tunnel"
	local O = V(0, 3000, world.originZ)
	local FAR = 170
	for _, w in { { V(0, 0, -FAR), V(360, 360, 2) }, { V(0, 0, 60), V(360, 360, 2) }, { V(120, 0, -55), V(2, 360, 240) }, { V(-120, 0, -55), V(2, 360, 240) }, { V(0, 120, -55), V(360, 2, 240) }, { V(0, -120, -55), V(360, 2, 240) } } do
		piece(box, { Name = "Dark", Position = O + w[1], Size = w[2], Color = SPACE })
	end
	local COLORS = { CYAN, PINK, VIOLET, WHITE, rgb(90, 120, 255), LIME }
	local slowness = if stage.calm then 0.35 else 1
	local parts: { BasePart }, data, cfs = {}, {}, {}
	for i = 1, if LOW then 46 else 110 do
		local long = 10 + (i * 7) % 26
		local a, r = i * 2.39996, 9 + ((i * 13) % 37)
		table.insert(parts, piece(box, { Name = "Streak", Size = V(0.32, 0.32, long), Color = COLORS[i % #COLORS + 1] }))
		table.insert(data, { p = V(math.cos(a) * r, math.sin(a) * r, 0), z = -((i * 29) % 220), speed = 0.8 + (i % 5) * 0.13, spin = 0 })
	end
	for ring = 1, if LOW then 3 else 5 do
		for k = 1, 16 do
			local a = k / 16 * 2 * math.pi
			table.insert(parts, piece(box, { Name = "Hoop", Size = V(0.7, 9.4, 0.7), Color = COLORS[ring % #COLORS + 1] }))
			table.insert(data, { p = V(math.cos(a) * 23.5, math.sin(a) * 23.5, 0), z = -ring * 44, speed = 0.72, spin = a, hoop = true })
		end
	end
	-- the way out: a star that grows
	local light = piece(box, { Name = "Exit", Shape = Enum.PartType.Ball, Size = Vector3.one, Position = O + V(0, 0, -FAR + 20), Color = WHITE })
	-- the box keeps the sun out: without a lamp the fish fly by as dark blue shapes
	for _, x in { -12, 12 } do
		local lamp = piece(box, { Name = "Lamp", Size = Vector3.one, Position = O + V(x, 14, 2), Transparency = 1 })
		Ui.new("PointLight", { Range = 60, Brightness = 2, Color = rgb(255, 244, 232), Shadows = false, Parent = lamp })
	end
	local parade = {}
	for _, f in PARADE do
		local ok, model = pcall(FishBuilder.build, f[2], "Normal", 1)
		if ok and model then
			for _, p in model:GetDescendants() do
				if p:IsA("BasePart") then
					p.Anchored = true
					p.CanCollide = false
					p.CanQuery = false
					p.CanTouch = false
				end
			end
			local size = model:GetExtentsSize()
			model:ScaleTo(model:GetScale() * f[3] / math.max(size.X, size.Y, size.Z))
			table.insert(parade, { model = model, t = f[1], x = f[4] * 17, y = f[5] * 11, shown = false })
		end
	end
	box.Parent = stage.folder

	local travelled = 0
	local done = false
	stage.tick(function(dt)
		if done then
			return
		end
		local t = os.clock() - stage.zero
		if t > drop + 0.5 then
			done = true
			box:Destroy()
			return
		end
		local rush = (90 + 330 * math.clamp(t / drop, 0, 1) ^ 1.7) * slowness
		travelled += rush * dt
		local roll = travelled * 0.0011
		for i, d in data do
			local z = (d.z + travelled * d.speed + 180) % 220 - 190
			local cf = CFrame.new(O) * CFrame.Angles(0, 0, if d.hoop then roll * 1.6 else roll) * CFrame.new(d.p.X, d.p.Y, z)
			cfs[i] = if d.hoop then cf * CFrame.Angles(0, 0, d.spin) else cf
		end
		workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		light.Size = Vector3.one * (1 + 60 * math.clamp((t - drop * 0.35) / (drop * 0.65), 0, 1) ^ 3)
		for _, f in parade do
			local k = (t - f.t) / 1.7
			if k > 0 and k < 1 then
				if not f.shown then
					f.shown = true
					f.model.Parent = box
					Ui.sound("whoosh", { volume = 0.35, pitch = 0.8 + math.random() * 0.4 })
				end
				local z = -135 + 150 * k ^ 1.6
				local at = O + V(f.x, f.y + math.sin(t * 3 + f.x) * 1.2, z)
				-- swims at you, turned a little so you see its side
				f.model:PivotTo(CFrame.lookAt(at, at + V(-f.x * 0.055, 0, 1)) * CFrame.Angles(0, math.sin(t * 9) * 0.12, math.sin(t * 2 + f.x) * 0.25))
			elseif f.shown and k >= 1 then
				f.model.Parent = nil
			end
		end
	end)
	return function(t)
		local k = math.clamp(t / drop, 0, 1)
		local sway = if stage.calm then 0 else 1
		local cf = CFrame.new(O + V(math.sin(t * 1.3) * 2.2 * sway, math.cos(t * 1.7) * 1.5 * sway, 0)) * CFrame.Angles(0, 0, math.sin(t * 0.8) * 0.22 * sway)
		return cf, 66 + (if stage.calm then 6 else 34) * k ^ 2
	end
end

-- how each zone is filmed: what to look for, and whether the camera flies through it
local SHOTS: { [string]: { hero: { string }, through: boolean?, high: number? } } = {
	["Starship Graveyard"] = { hero = { "StarFreighter", "CrashedSaucer", "EngineRing" } }, -- round it: the wreck lies in two halves, straight on you fly through the gap
	["Fossil Lagoon"] = { hero = { "SeaDinoSkeleton", "AmmoniteFossil" } },
	["Frostbite Bay"] = { hero = { "IceArch", "FrozenShip" }, through = true },
	["Sunken City"] = { hero = { "Temple", "CityGate" }, through = true },
	["Ghost Harbor"] = { hero = { "GhostShip", "SkullRock" } },
	["Thunder Reef"] = { hero = { "ThunderArch", "StormSpire" }, through = true },
	["Dragon's Deep"] = { hero = { "DragonGate", "DragonStatue" }, through = true },
	["Galaxy's Edge"] = { hero = { "StarGate", "CosmicTree" }, through = true },
}

local function heroOf(index: number, names: { string }): (Model?, string?)
	local map = workspace:FindFirstChild("Map")
	local biomes = map and map:FindFirstChild("Biomes")
	local area = biomes and biomes:FindFirstChild("Biome" .. index)
	local scenery = area and area:FindFirstChild("Scenery")
	for _, name in names do
		local best: Model?, near = nil, math.huge
		for _, m in scenery and scenery:GetChildren() or {} do
			if m.Name == name and m:IsA("Model") and m:FindFirstChildWhichIsA("BasePart", true) then
				local x = math.abs(m:GetPivot().X)
				if x < near then
					best, near = m, x
				end
			end
		end
		if best then
			return best, name
		end
	end
	return nil, nil
end

-- the camera move for one zone, `seconds` long
local function zoneShot(index: number, seconds: number, calm: boolean): (number, number) -> (CFrame?, number?)
	local b = Config.Biomes[index]
	local plan = SHOTS[b.name]
	local hero = plan and heroOf(index, plan.hero)
	local roof, ground = Config.WATER_Y - 2.5, b.floorY + 4
	local function keep(p: Vector3): Vector3
		return V(p.X, math.clamp(p.Y, ground, roof), p.Z)
	end
	local flip = if index % 2 == 0 then 1 else -1
	if not hero then
		local z0 = (b.zStart + b.zEnd) / 2 + 60
		local y = b.floorY + math.min(26, (Config.WATER_Y - b.floorY) * 0.5)
		return function(t)
			local k = t / seconds
			local pos = keep(V(flip * (20 - 30 * k), y, z0 - 80 * k))
			return CFrame.lookAt(pos, pos + V(-flip * 0.25, -0.12, -1)), 78
		end
	end
	local box, size = hero:GetBoundingBox()
	local at = hero:GetPivot().Position -- the middle of its foot
	if plan.through then
		local y = at.Y + size.Y * (plan.high or 0.33)
		local face = hero:GetPivot().LookVector -- it looks at the beach, but half the gates are turned round
		local yaw = V(face.X, 0, face.Z).Unit * (if face.Z < 0 then -1 else 1) -- always fly in from the beach
		local aim = V(at.X, y, at.Z)
		local start, stop = size.Z / 2 + (if calm then 40 else 58), -size.Z / 2 + 6 -- cut while still inside: behind it is only sand
		return function(t)
			local k = math.clamp(t / seconds, 0, 1)
			local d = start + (stop - start) * k
			local bend = V(flip * 9 * (1 - k) ^ 2, 5 * (1 - k) ^ 2, 0)
			local pos = keep(aim + yaw * d + bend)
			local look = keep(aim + yaw * (d - 40))
			return CFrame.lookAt(pos, V(look.X, look.Y + 1, look.Z)) * CFrame.Angles(0, 0, if calm then 0 else flip * 0.16 * math.sin(k * math.pi)), 74 + 14 * k
		end
	end
	local reach = math.min(math.max(size.X, size.Z), 70)
	return function(t)
		local k = t / seconds
		local a = math.rad(flip * (50 - 74 * k))
		local d = reach * 0.62 + 22 - 9 * k
		local pos = keep(box.Position + V(math.sin(a) * d, size.Y * (0.12 - 0.1 * k), math.cos(a) * d))
		return CFrame.lookAt(pos, keep(box.Position + V(0, size.Y * 0.05, 0))), 70
	end
end

local function zoneCard(stage: Stage, number: number, total: number, b: any, seconds: number)
	local card = Ui.new("Frame", { Name = "Zone", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, -60, 0, 566), Size = UDim2.fromOffset(760, 92), Parent = stage.text })
	local color = b.accent:Lerp(WHITE, 0.25)
	Ui.label({ Size = UDim2.fromOffset(300, 26), Text = "ZONE " .. number .. " OF " .. total, TextColor3 = WHITE, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 3, Parent = card })
	Ui.label({ Position = UDim2.fromOffset(0, 26), Size = UDim2.fromOffset(760, 62), Text = string.upper(b.name), TextColor3 = color, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 5, Parent = card })
	tween(card, 0.22, { Position = UDim2.new(0, 10, 0, 566) }, Enum.EasingStyle.Back)
	task.delay(seconds, function()
		card:Destroy()
	end)
end

local function counts(): (number, number, number)
	local fish = 0
	for _, f in Config.Fish do
		if f.world == WORLD or f.world == Config.GALACTIC then
			fish += 1
		end
	end
	local zones, guardians = 0, 0
	for i, b in Config.Biomes do
		if b.world == WORLD then
			zones += 1
			guardians += #(Mobs.ByArea[i] or {}) + (if Mobs.Bosses[i] then 1 else 0)
		end
	end
	return zones, guardians, fish
end

local function arrivalScene(stage: Stage)
	local calm = stage.calm
	local S = FLIGHT_SONG
	-- behind the white (or a quick fade when you walked in): get the song ready
	stage.fade(WHITE, 0, 0)
	local track = song(S)
	local began = os.clock()
	while not track.IsReady and os.clock() - began < 2 do
		RunService.Heartbeat:Wait()
	end
	stage.text.Visible = true
	for _, c in stage.text:GetChildren() do
		if c:IsA("GuiObject") then
			c:Destroy()
		end
	end
	stage.skipButton.Visible = true
	stage.skipped = false

	Sky.hold(0.3, 0) -- daylight in the tunnel: the night's blue would swallow the colours of the fish

	-- 0.0  the tunnel
	stage.zero = os.clock()
	stage.shoot(tunnel(stage, S.drop))
	playSong(S)
	Sfx.play("starship", { volume = 0.8 })
	stage.fade(WHITE, 1, 0.7)
	local stopLines: any = nil
	if not calm then
		local sheet = Ui.new("Frame", { Name = "Lines", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = stage.gui })
		local ok, stop = pcall(Impact.speedLines, sheet, { color = WHITE, inner = 0.9, density = 0.5, transparency = 0.45 })
		stopLines = if ok then stop else nil
	end
	local function lines(off: boolean)
		if off and type(stopLines) == "function" then
			pcall(stopLines)
			stopLines = nil
		end
	end

	-- the boss waits at the very end; built now, so nothing hitches later
	local bossName = if BoxMob.has("Star Eater") then "Star Eater" elseif BoxMob.has("Elder Sea Dragon") then "Elder Sea Dragon" else nil
	local bossModel: Model?, boss: any = nil, nil

	local list = {}
	for i, b in Config.Biomes do
		if b.world == WORLD then
			table.insert(list, i)
		end
	end

	if stage.at(0.7) then
		caption(stage, "Everything the sea has ever lost...", 2.6)
	end
	if stage.at(2) and bossName then
		local ok, m, mob = pcall(BoxMob.build, bossName, 1)
		if ok then
			bossModel, boss = m, mob
		end
	end
	if stage.at(4) then
		caption(stage, "...ended up in one place.", 2.4)
	end
	if stage.at(S.drop - 1.38) then
		Sfx.play("riser", { volume = 0.8 })
	end
	if stage.at(S.drop - 0.25) then
		stage.fade(WHITE, 0, 0.24)
	end

	-- 7.2  out over Dragonbone Beach, down the dragon's ribs and across the water
	if stage.at(S.drop) then
		lines(true)
		Sfx.play("boom", { volume = 0.8 })
		Impact.shake(1.2, 0.5)
		LostSeaFx.sky({})
		Sky.hold(0.82, 0)
		local z = world.safeZ
		local path = {
			{ V(46, 86, z + 178), V(-40, 96, z - 160) },
			{ V(24, 48, z + 150), V(0, 34, z - 60) },
			{ V(0, 13, z + 112), V(0, 12, z + 20) },
			{ V(0, 8, z + 40), V(0, 9, z - 60) },
			{ V(0, 5, z - 22), V(0, 6, z - 120) },
		}
		stage.shoot(function(t)
			local k = t / 2.9
			return along(path, k * k * 0.35 + k * 0.65), 74 + 10 * k
		end)
		stage.fade(WHITE, 1, 0.55)
	end

	-- 10.1  all the zones, one cut after the other
	local first, last = S.drop + 2.9, S.over - 1.7
	local shown = {}
	for k, index in list do
		if not calm or k % 2 == 1 or k == #list then
			table.insert(shown, { k = k, index = index })
		end
	end
	local each = (last - first) / #shown
	for n, s in shown do
		if not stage.at(first + (n - 1) * each) then
			break
		end
		local b = Config.Biomes[s.index]
		stage.shoot(zoneShot(s.index, each, calm))
		zoneCard(stage, s.k, #list, b, each)
		if n == 1 then
			Sky.hold(0.3, 0)
		end
		if calm then
			stage.fade(SPACE, 0, 0)
			stage.fade(SPACE, 1, 0.4)
		else
			-- a flick of the zone's own colour instead of a white flash
			stage.fade(b.accent, 0.35, 0)
			stage.fade(b.accent, 1, 0.22)
			Ui.sound("whoosh", { volume = 0.4, pitch = 0.9 + n * 0.04 })
			Impact.fovKick(10, 0.35)
			if n == 1 then
				Ui.sound("splash", { volume = 0.6 })
			end
		end
	end

	-- 19.1  and what lives at the end of it
	if stage.at(last) then
		local b = Config.Biomes[list[#list]]
		local depth = Config.WATER_Y - b.floorY
		local eye = V(0, b.floorY + depth * 0.42, b.zEnd + 96)
		stage.fade(SPACE, 0, 0)
		stage.fade(SPACE, 1, 0.25)
		local long = S.over - last
		stage.shoot(function(t)
			return CFrame.lookAt(eye - V(0, 3, 0), eye + V(0, 3 + t, -40)), 66 + 10 * (t / long)
		end)
		local model, mob = bossModel, boss
		if model and mob then
			local size = model:GetExtentsSize()
			local half = size.Y / 2
			local e = Mobs.Bosses[list[#list]]
			caption(stage, string.upper(bossName :: string), long - 0.35, if e and e.glow then e.glow:Lerp(WHITE, 0.3) else PINK)
			model.Parent = stage.folder
			mob:play("Chase")
			local hit = (mob.hitTime and mob.hitTime("Attack")) or 0.5
			local bit = false
			local b0 = os.clock()
			stage.tick(function(dt)
				local t = os.clock() - b0
				if not bit and t > long - hit then
					bit = true
					mob:playOnce("Attack", "Chase")
				end
				local k = math.clamp(t / long, 0, 1)
				local away = size.Z / 2 + 92 - 86 * k ^ 2.2
				local at = eye + V(math.sin(t * 2) * 3 * (1 - k), 1.5 - k * 2, -away)
				mob:step(dt, CFrame.lookAt(at, eye) * CFrame.new(0, -half, 0), 1.2)
			end)
		end
		Sfx.play("roar", { volume = 1 })
		Impact.shake(1.8, long)
	end

	-- 20.8  snap: dark, and the name
	if stage.at(S.over) then
		Sfx.play("impact", { volume = 1 })
		stage.fade(SPACE, 0, 0)
		Sky.hold(0.82, 0)
		if bossModel then
			bossModel:Destroy()
		end
		for _, c in stage.text:GetChildren() do
			if c:IsA("GuiObject") then
				c:Destroy()
			end
		end
		slam(stage, stage.text, "THE LOST", 214, 96, WHITE, CYAN)
		slam(stage, stage.text, "DIMENSION", 326, 140, rgb(255, 236, 170), PINK)
		if stage.wait(0.75) then
			local zones, guardians, fish = counts()
			local l = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 440), Size = UDim2.fromOffset(900, 44), Text = string.format("%d zones   •   %d new guardians   •   %d new fish", zones, guardians, fish), TextColor3 = LIME, StrokeThickness = 3, Parent = stage.text })
			Ui.pop(l)
			Ui.sound("reveal", { volume = 0.6 })
		end
		stage.wait(1.55)
	end

	-- home: down to your own shoulders on the beach
	lines(true)
	if stage.skipped then
		stopSong(S, 0.8)
		stage.fade(SPACE, 0, 0.25)
		task.wait(0.27)
	else
		stopSong(S, 3)
	end
	stage.skipButton.Visible = false
	stage.text.Visible = false
	local tunnelLeft = stage.folder:FindFirstChild("Tunnel")
	if tunnelLeft then
		tunnelLeft:Destroy()
	end
	local goal = Title.gameplayCF()
	-- above the beach on the sea side: the waterfall cliff stands right behind the player
	local high = goal * CFrame.new(14, 22, -10)
	workspace.CurrentCamera.CFrame = CFrame.lookAt(high.Position, goal.Position + goal.LookVector * 30)
	stage.shoot(function()
		return CFrame.lookAt(high.Position, goal.Position + goal.LookVector * 30), 78
	end)
	RunService.RenderStepped:Wait()
	stage.fade(SPACE, 1, 0.5)
	swoop(stage, 1.7)
end

---------------------------------------------------------------------------
-- Running them
---------------------------------------------------------------------------
-- whatever goes wrong in a scene, the player gets the camera and the HUD back
local function run(body: (Stage) -> ())
	if active then
		return
	end
	active = true
	local stage = openStage()
	local guard = task.delay(120, function()
		stage.close()
	end)
	local ok, err = xpcall(body, debug.traceback, stage)
	if not ok then
		warn("[Dimension] " .. tostring(err))
	end
	pcall(task.cancel, guard)
	for _, track in { GATE_SONG, FLIGHT_SONG } do
		if not ok then
			stopSong(track, 0.4)
		end
	end
	stage.close()
	active = false
end

local function flight(stage: Stage)
	arrivalScene(stage)
	Store.request("Dimension", "arrived")
end

function Dimension.gate()
	run(function(stage)
		local core, portal = gateParts()
		if not core or not portal then
			return
		end
		if gateScene(stage, core, portal) then
			Store.request("Dimension", "enter")
			local asked = os.clock()
			while not player:GetAttribute("Arriving") and os.clock() - asked < 4 do
				RunService.Heartbeat:Wait()
			end
			if player:GetAttribute("Arriving") then
				flight(stage)
			else
				stage.fade(WHITE, 1, 0.5) -- been there already, or it did not work: just carry on
			end
		end
	end)
end

function Dimension.arrive()
	run(flight)
end

function Dimension.isActive(): boolean
	return active
end

player:GetAttributeChangedSignal("Arriving"):Connect(function()
	if player:GetAttribute("Arriving") and not active then
		Dimension.arrive()
	end
end)

-- a good moment for the gate scene: on your feet on the home beach, nothing else on the screen
local function idle(): boolean
	for _, name in { "InTitle", "Carrying", "InMiniGame", "Arriving" } do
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
	if Config.worldAtZ(root.Position.Z) ~= 1 or Config.biomeAtZ(root.Position.Z) then
		return false
	end
	local cam = workspace.CurrentCamera
	if not cam or cam.CameraType ~= Enum.CameraType.Custom or not Hud.gui.Enabled then
		return false
	end
	local roll = playerGui:FindFirstChild("Roll")
	return not (roll and roll:IsA("ScreenGui") and roll.Enabled)
end

-- the Explorer's Log beside the camp on Dragonbone Beach: see the arrival again
local log: BasePart? = nil
local function placeLog(show: boolean)
	if not show then
		if log then
			log:Destroy()
			log = nil
		end
		return
	end
	if log then
		return
	end
	local at = V(76, 0, world.safeZ + 62)
	local foot = CFrame.new(at) * CFrame.Angles(0, math.rad(62), 0)
	local desk = piece(workspace, { Name = "ExplorersLog", Material = Enum.Material.Wood, Color = rgb(120, 82, 52), Size = V(3, 3.2, 1.6), CFrame = foot * CFrame.new(0, 1.9, 0), CastShadow = true })
	local book = piece(desk, { Name = "Book", Material = Enum.Material.SmoothPlastic, Color = rgb(250, 240, 214), Size = V(2.4, 0.25, 1.7), CFrame = foot * CFrame.new(0, 3.75, 0.1) * CFrame.Angles(math.rad(-22), 0, 0) })
	piece(desk, { Name = "Mark", Color = CYAN, Size = V(0.2, 0.3, 1.75), CFrame = book.CFrame * CFrame.new(0.3, 0.02, 0) })
	local prompt = Ui.new("ProximityPrompt", { ObjectText = "Explorer's Log", ActionText = "Watch the arrival again", HoldDuration = 0.4, MaxActivationDistance = 11, RequiresLineOfSight = false, Parent = book })
	prompt.Triggered:Connect(function()
		if not active then
			Store.request("Dimension", "replay")
		end
	end)
	log = desk
end

local gatePlayed = false
task.spawn(function()
	local since: number? = nil
	while true do
		task.wait(0.4)
		local state = Store.state
		if not state or active then
			since = nil
			continue
		end
		local seen = state.dimension or 0
		local open = Config.worldUnlocked(state, WORLD)
		if open and seen < 2 then
			song(FLIGHT_SONG) -- so they are loaded by the time they are needed
			if seen < 1 then
				song(GATE_SONG)
			end
		end
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		placeLog(seen >= 2 and root ~= nil and root:IsA("BasePart") and Config.worldAtZ(root.Position.Z) == WORLD)
		if open and seen < 1 and not gatePlayed and idle() then
			since = since or os.clock()
			if os.clock() - (since :: number) > 3.6 then -- let the rebirth or escape party finish first
				gatePlayed = true
				Dimension.gate()
			end
		else
			since = nil
			if seen >= 1 then
				gatePlayed = false -- (Studio: Debug "dimension" 0 plays it again)
			end
		end
	end
end)

if RunService:IsStudio() then
	workspace:GetAttributeChangedSignal("DimensionTest"):Connect(function()
		if workspace:GetAttribute("DimensionTest") == "gate" then
			workspace:SetAttribute("DimensionTest", nil)
			Dimension.gate()
		end
	end)
end

return Dimension
