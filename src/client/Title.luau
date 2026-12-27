-- Title screen: when you join, the camera glides over the sea, the beach and Shell Square behind a
-- big bouncing "STEAL A FISH" logo and a PLAY button. Any key, tap or gamepad button starts: the
-- camera swoops down to your character and the HUD slides in (client/Hud listens to InTitle).
--
-- The player attribute InTitle is true while it is up (client only; the server never waits for it).
-- The camera always goes back to the player: finish() runs once whatever happens, and a timer
-- calls it if the swoop goes wrong. The path uses fixed positions from HubLayout, so it works while
-- the map is still streaming in.
--
-- Require this first in init.client.luau, so the other guis never flash up before it.
-- Studio only: attribute workspace.SkipTitle = true skips it; attribute ReplayTitle on the player
-- shows it again.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local StarterGui = game:GetService("StarterGui")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local HubLayout = require(Shared:WaitForChild("HubLayout"))
local Look = require(Shared:WaitForChild("Look"))
local Ui = require(script.Parent.Ui)

local player = Players.LocalPlayer
local T = Ui.T
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local CAMERA_STEP = "TitleCamera"
local PLAY_ACTION = "TitlePlay"
local FOV = 62
local LOAD_MAX = 8 -- seconds behind the loading colour before we show the world anyway

local Title = {}
local active = false
local leaveNow: (() -> ())? = nil -- set while the title is up

function Title.isActive(): boolean
	return active
end

local function sibling(name: string): any
	-- other client modules load after this one (some are optional), so look them up when needed
	local m = script.Parent:FindFirstChild(name)
	if not m then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok and type(mod) == "table" then mod else nil
end

local function skipped(): boolean
	return RunService:IsStudio() and workspace:GetAttribute("SkipTitle") == true
end

local function calm(): boolean
	if GuiService.ReducedMotionEnabled then
		return true
	end
	local Store = sibling("Store")
	local state = Store and Store.state
	return state ~= nil and state.settings ~= nil and state.settings.calm == true
end

local function tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?)
	TweenService:Create(inst, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), goal):Play()
end

---------------------------------------------------------------------------
-- The flight: a closed loop round Shell Square (camera position, point it looks at)
---------------------------------------------------------------------------
local C = HubLayout.center
local PATH: { { Vector3 } } = {
	{ C + Vector3.new(-125, 36, -140), C + Vector3.new(0, 8, 0) }, -- out over the sea, the beach ahead
	{ C + Vector3.new(-35, 24, -112), C + Vector3.new(0, 9, -6) }, -- low over the waves to the arch
	{ C + Vector3.new(66, 34, -58), C + Vector3.new(0, 5, 2) }, -- past the shoreline
	{ C + Vector3.new(98, 42, 24), C + Vector3.new(-14, 3, -12) }, -- along the beach
	{ C + Vector3.new(8, 54, 50), C + Vector3.new(0, 0, -120) }, -- over the square, looking out to sea
	{ C + Vector3.new(-104, 40, 2), C + Vector3.new(-6, 6, -30) }, -- and round the other side
}
local LEG = 7.5 -- seconds from one point to the next

local function spline(k: number, which: number): Vector3
	local n = #PATH
	local i = math.floor(k)
	local t = k - i
	local a, b, c, d = PATH[(i - 1) % n + 1][which], PATH[i % n + 1][which], PATH[(i + 1) % n + 1][which], PATH[(i + 2) % n + 1][which]
	return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t)
end
local function flightCF(seconds: number): CFrame
	local k = seconds / LEG
	return CFrame.lookAt(spline(k, 1), spline(k, 2))
end

-- where the normal camera sits: behind and a little above the character (or the spawn point)
local function gameplayCF(): CFrame
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local at = if root then root.CFrame else HubLayout.spawn
	local ahead = Vector3.new(at.LookVector.X, 0, at.LookVector.Z)
	ahead = if ahead.Magnitude > 0.05 then ahead.Unit else Vector3.new(0, 0, -1)
	local head = at.Position + Vector3.new(0, 1.5, 0)
	return CFrame.lookAt(head - ahead * 12 + Vector3.new(0, 4, 0), head)
end

---------------------------------------------------------------------------
-- The logo. Letter widths are DenkOne's at size 100; each row is scaled up from that.
---------------------------------------------------------------------------
local WIDTHS = { S = 46, T = 38, E = 36, A = 43, L = 32, F = 36, I = 24, H = 49 }
local ROWS = {
	{ text = "STEAL A", y = 78, scale = 1.5, top = WHITE, bottom = rgb(120, 226, 240), stroke = 5.5, gap = 7 },
	{ text = "FISH", y = 268, scale = 2.7, top = rgb(255, 244, 170), bottom = rgb(255, 138, 92), stroke = 4, gap = 6 },
}
type Letter = { frame: Frame, x: number, y: number, delay: number, landed: boolean }

local function buildLogo(stage: Frame): { Letter }
	local letters: { Letter } = {}
	for _, row in ROWS do
		local holder = Ui.new("Frame", { Name = row.text, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, row.y), Size = UDim2.fromOffset(10, 10), Parent = stage })
		Ui.new("UIScale", { Scale = row.scale, Parent = holder })
		local total = 0
		for i = 1, #row.text do
			total += (WIDTHS[string.sub(row.text, i, i)] or 18) + row.gap
		end
		local x = -total / 2
		for i = 1, #row.text do
			local ch = string.sub(row.text, i, i)
			local w = (WIDTHS[ch] or 18) + row.gap
			if ch ~= " " then
				local f = Ui.new("Frame", { Name = ch, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(w, 100), Position = UDim2.fromOffset(0, -2000), Parent = holder })
				-- a thick dark copy underneath gives the letter its chunky side
				for layer = 1, 2 do
					local back = layer == 1
					local l = Ui.new("TextLabel", {
						BackgroundTransparency = 1,
						AnchorPoint = Vector2.new(0.5, 0.5),
						Position = UDim2.new(0.5, 0, 0.5, if back then 7 else 0),
						Size = UDim2.fromOffset(140, 140),
						Font = Ui.FONT,
						Text = ch,
						TextSize = 100,
						TextColor3 = if back then rgb(58, 20, 52) else WHITE,
						ZIndex = if back then 1 else 2,
						Parent = f,
					})
					Ui.new("UIStroke", { Thickness = row.stroke, Color = if back then rgb(58, 20, 52) else T.INK, LineJoinMode = Enum.LineJoinMode.Round, Parent = l })
					if not back then
						Ui.new("UIGradient", { Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, row.top), ColorSequenceKeypoint.new(0.42, row.top), ColorSequenceKeypoint.new(0.68, row.bottom), ColorSequenceKeypoint.new(1, row.bottom) }), Rotation = 90, Parent = l })
					end
				end
				table.insert(letters, { frame = f, x = x + w / 2, y = 0, delay = 0.25 + #letters * 0.075, landed = false })
			end
			x += w
		end
	end
	return letters
end

local function outBack(k: number): number
	local u = k - 1
	return 1 + 2.4 * u * u * u + 1.4 * u * u
end

---------------------------------------------------------------------------
-- Hiding the other guis: each one goes back to exactly what it asked for
---------------------------------------------------------------------------
local function hideGuis(keep: ScreenGui): () -> ()
	local hidden: { [ScreenGui]: { want: boolean, conn: RBXScriptConnection? } } = {}
	local open = true
	local playerGui = player:WaitForChild("PlayerGui")
	local function hide(g: Instance)
		if not open or not g:IsA("ScreenGui") or g == keep or hidden[g] then
			return
		end
		local entry = { want = g.Enabled, conn = nil :: RBXScriptConnection? }
		hidden[g] = entry
		g.Enabled = false
		entry.conn = g:GetPropertyChangedSignal("Enabled"):Connect(function()
			if open and g.Enabled then
				entry.want = true -- its owner wants it on: remember that for later
				g.Enabled = false
			end
		end)
	end
	for _, g in playerGui:GetChildren() do
		hide(g)
	end
	local added = playerGui.ChildAdded:Connect(hide)

	local core: { [Enum.CoreGuiType]: boolean } = {}
	for _, kind in { Enum.CoreGuiType.PlayerList, Enum.CoreGuiType.Chat } do
		pcall(function()
			local was = StarterGui:GetCoreGuiEnabled(kind)
			StarterGui:SetCoreGuiEnabled(kind, false)
			core[kind] = was
		end)
	end

	return function()
		open = false
		added:Disconnect()
		for g, entry in hidden do
			if entry.conn then
				entry.conn:Disconnect()
			end
			if g.Parent and entry.want then
				g.Enabled = true
			end
		end
		for kind, was in core do
			pcall(function()
				StarterGui:SetCoreGuiEnabled(kind, was)
			end)
		end
	end
end

---------------------------------------------------------------------------
-- Keys that start the game (menu, chat and screenshot keys are left alone)
---------------------------------------------------------------------------
local PLAY_KEYS: { Enum.KeyCode } = {
	Enum.KeyCode.Space, Enum.KeyCode.Return, Enum.KeyCode.KeypadEnter, Enum.KeyCode.Backspace, Enum.KeyCode.LeftShift, Enum.KeyCode.LeftControl,
	Enum.KeyCode.Up, Enum.KeyCode.Down, Enum.KeyCode.Left, Enum.KeyCode.Right,
	Enum.KeyCode.One, Enum.KeyCode.Two, Enum.KeyCode.Three, Enum.KeyCode.Four, Enum.KeyCode.Five, Enum.KeyCode.Six, Enum.KeyCode.Seven, Enum.KeyCode.Eight, Enum.KeyCode.Nine, Enum.KeyCode.Zero,
	Enum.KeyCode.ButtonA, Enum.KeyCode.ButtonB, Enum.KeyCode.ButtonX, Enum.KeyCode.ButtonY, Enum.KeyCode.ButtonR1, Enum.KeyCode.ButtonL1, Enum.KeyCode.ButtonR2, Enum.KeyCode.ButtonL2,
	Enum.KeyCode.DPadUp, Enum.KeyCode.DPadDown, Enum.KeyCode.DPadLeft, Enum.KeyCode.DPadRight,
}
for i = string.byte("A"), string.byte("Z") do
	table.insert(PLAY_KEYS, (Enum.KeyCode :: any)[string.char(i)])
end

-- the arrival scene (client/Dimension) hides and hands back everything the same way
Title.hideGuis = hideGuis
Title.gameplayCF = gameplayCF
Title.KEYS = PLAY_KEYS

---------------------------------------------------------------------------
-- The show
---------------------------------------------------------------------------
local function start()
	if active then
		return
	end
	active = true
	player:SetAttribute("InTitle", true)

	local lowEnd = Look.isLowEnd()
	local gui = Ui.new("ScreenGui", { Name = "Title", ResetOnSpawn = false, ScreenInsets = Enum.ScreenInsets.None, DisplayOrder = 100, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = player:WaitForChild("PlayerGui") })
	local restoreGuis = hideGuis(gui)
	local conns: { RBXScriptConnection } = {}

	-- music: "title" now, back to the area's own when we leave (the module may still be loading)
	local mood: string? = "title"
	local music: any = nil
	task.defer(function()
		music = sibling("Music")
		if music and music.setMood then
			pcall(music.setMood, mood)
		end
	end)
	local function setMood(m: string?)
		mood = m
		if music and music.setMood then
			pcall(music.setMood, m)
		end
	end

	-- ask for the parts of the map we fly over
	task.spawn(function()
		for _, p in { C, C + Vector3.new(0, 0, -140), C + Vector3.new(-120, 0, -30), C + Vector3.new(120, 0, 0) } do
			pcall(function()
				player:RequestStreamAroundAsync(p, 4)
			end)
			if not active then
				break
			end
		end
	end)

	---- layers ----
	-- a tap or click anywhere counts as PLAY
	local anywhere = Ui.new("TextButton", { Name = "Anywhere", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 1, Selectable = false, Parent = gui })
	-- soft dark edges so the logo and button read over any view
	local shades = {}
	for _, up in { true, false } do
		local f = Ui.new("Frame", { BackgroundColor3 = rgb(12, 22, 54), BorderSizePixel = 0, AnchorPoint = Vector2.new(0, if up then 0 else 1), Position = UDim2.fromScale(0, if up then 0 else 1), Size = UDim2.fromScale(1, if up then 0.55 else 0.42), ZIndex = 2, Parent = gui })
		Ui.new("UIGradient", { Rotation = 90, Transparency = if up then NumberSequence.new(0.45, 1) else NumberSequence.new(1, 0.3), Parent = f })
		table.insert(shades, f)
	end
	-- the loading colour, over the world until it's there
	local cover = Ui.new("Frame", { Name = "Cover", BackgroundColor3 = WHITE, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = gui })
	Ui.new("UIGradient", { Rotation = 90, Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, rgb(255, 170, 130)), ColorSequenceKeypoint.new(0.45, rgb(60, 170, 180)), ColorSequenceKeypoint.new(1, rgb(18, 50, 98)) }), Parent = cover })

	-- bubbles drifting up behind the logo
	type Bubble = { frame: Frame, x: number, size: number, speed: number, phase: number }
	local bubbles: { Bubble } = {}
	local rng = Random.new()
	for i = 1, if lowEnd then 8 else 16 do
		local size = rng:NextInteger(14, 58)
		local f = Ui.new("Frame", { Name = "Bubble", AnchorPoint = Vector2.new(0.5, 0.5), BackgroundColor3 = rgb(200, 245, 255), BackgroundTransparency = 0.82, BorderSizePixel = 0, Size = UDim2.fromOffset(size, size), Position = UDim2.fromScale(0.5, 1.2), ZIndex = 4, Parent = gui })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
		Ui.new("UIStroke", { Thickness = 2, Color = WHITE, Transparency = 0.35, Parent = f })
		local glint = Ui.new("Frame", { Position = UDim2.fromScale(0.2, 0.18), Size = UDim2.fromScale(0.24, 0.24), BackgroundColor3 = WHITE, BackgroundTransparency = 0.15, BorderSizePixel = 0, ZIndex = 4, Parent = f })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = glint })
		-- spread across the width, bigger ones rise faster
		table.insert(bubbles, { frame = f, x = (i - 0.5) / (if lowEnd then 8 else 16) + rng:NextNumber(-0.03, 0.03), size = size, speed = 0.05 + size / 900, phase = rng:NextNumber(0, 20) })
	end

	local logo = Ui.new("Frame", { Name = "Logo", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.37), Size = UDim2.fromOffset(700, 440), ZIndex = 6, Parent = gui })
	local logoScale = Ui.new("UIScale", { Parent = logo })
	local letters = buildLogo(logo)
	local tagline = Ui.label({ Name = "Tagline", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 414), Size = UDim2.fromOffset(640, 34), Text = "Grab eggs!  Outrun sharks!  Build your aquarium!", TextTransparency = 1, StrokeThickness = 2.5, Parent = logo })
	local taglineStroke = tagline:FindFirstChildOfClass("UIStroke") :: UIStroke
	taglineStroke.Transparency = 1

	-- PLAY: the holder fits the screen, the middle frame pulses, the button has its own spring
	local playHolder = Ui.new("Frame", { Name = "Play", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.82), Size = UDim2.fromOffset(330, 104), Visible = false, ZIndex = 7, Parent = gui })
	local playScale = Ui.new("UIScale", { Parent = playHolder })
	local pulseFrame = Ui.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), Parent = playHolder })
	local pulse = Ui.new("UIScale", { Parent = pulseFrame })
	local playBtn = Ui.button({ Name = "PlayButton", Size = UDim2.fromScale(1, 1), Text = "PLAY", TextColor3 = WHITE, Parent = pulseFrame }, rgb(80, 214, 120))
	local corner = playBtn:FindFirstChildOfClass("UICorner")
	if corner then
		corner.CornerRadius = UDim.new(0, 34)
	end
	local border = playBtn:FindFirstChildOfClass("UIStroke")
	if border then
		border.Thickness = 5
	end
	Ui.shadow(playBtn, { Name = "Halo", Color = rgb(150, 255, 180), Transparency = 0.35, BlurRadius = UDim.new(0, 34), ZIndex = -2 })
	local hint = Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 14), Size = UDim2.fromOffset(300, 24), TextColor3 = T.CREAM, StrokeThickness = 2, Parent = playHolder })
	local function paintHint()
		local input = UserInputService.PreferredInput
		hint.Text = if input == Enum.PreferredInput.Touch then "Tap anywhere" elseif input == Enum.PreferredInput.Gamepad then "Press A" else "or press any key"
	end
	paintHint()
	table.insert(conns, UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(paintHint))

	---- camera and animation, once per frame while the title is up ----
	local camera = workspace.CurrentCamera
	local savedFov = if camera then camera.FieldOfView else 70
	local t0 = os.clock()
	local swoopAt: number? = nil
	local swoopFrom = CFrame.new()
	local SWOOP = 1.45
	local still = false -- calm mode: hold the picture and fade instead of swooping
	local viewSize = Vector2.zero
	local fitted = 1
	local finish: () -> ()

	local function step()
		local now = os.clock()
		local t = now - t0
		local cam = workspace.CurrentCamera
		if not cam then
			return
		end
		-- respawning puts the camera back to Custom: keep hold of it until we hand it over
		if cam.CameraType ~= Enum.CameraType.Scriptable then
			cam.CameraType = Enum.CameraType.Scriptable
		end
		if swoopAt and not still then
			local k = math.clamp((now - swoopAt) / SWOOP, 0, 1)
			local s = if k < 0.5 then 8 * k ^ 4 else 1 - (-2 * k + 2) ^ 4 / 2
			local goal = gameplayCF()
			-- a curve that comes in from the side and above, clear of the fountain
			local mid = goal.Position + goal.RightVector * 34 + Vector3.new(0, 26, 0)
			local a = swoopFrom.Position:Lerp(mid, s)
			local pos = a:Lerp(mid:Lerp(goal.Position, s), s)
			cam.CFrame = CFrame.new(pos) * swoopFrom:Lerp(goal, s).Rotation
			cam.FieldOfView = FOV + (savedFov - FOV) * s + math.sin(k * math.pi) * 22
			if k >= 1 then
				finish()
				return
			end
		elseif not swoopAt then
			cam.CFrame = flightCF(t)
			cam.FieldOfView = FOV
		end

		if cam.ViewportSize ~= viewSize then
			viewSize = cam.ViewportSize
			fitted = math.clamp(math.min(viewSize.X / 860, viewSize.Y / 740), 0.3, 1.7)
			playScale.Scale = math.clamp(fitted, 0.56, 1.4)
			local bubbleScale = math.clamp(viewSize.Y / 720, 0.5, 1.6)
			for _, b in bubbles do
				b.frame.Size = UDim2.fromOffset(b.size * bubbleScale, b.size * bubbleScale)
			end
		end
		-- the logo breathes with the music
		local beat = 0
		if music and music.level and not still then
			local ok, level = pcall(music.level)
			beat = if ok and type(level) == "number" then math.clamp(level, 0, 1) else 0
		end
		logoScale.Scale = fitted * (1 + beat * 0.045)
		for i, l in letters do
			local k = math.clamp((t - l.delay) / 0.6, 0, 1)
			if k > 0 then
				local drop = (1 - outBack(k)) * -330
				local wave = math.sin(t * 2.3 - i * 0.55) * 4.2
				l.frame.Position = UDim2.fromOffset(l.x, l.y + drop + wave)
				l.frame.Rotation = math.sin(t * 1.7 - i * 0.7) * 3.2 + (1 - k) * (if i % 2 == 0 then 40 else -40)
				if k > 0.55 and not l.landed then
					l.landed = true
					Ui.sound("bubble", { volume = 0.5, pitch = 0.85 + i * 0.06 })
				end
			end
		end
		for _, b in bubbles do
			local rise = ((t + b.phase) * b.speed) % 1.3
			b.frame.Position = UDim2.fromScale(b.x + math.sin(t * 0.9 + b.phase) * 0.012, 1.12 - rise)
		end
	end

	---- the end: runs once, whatever got us here ----
	local finished = false
	local stopLines: any = nil
	function finish()
		if finished then
			return
		end
		finished = true
		leaveNow = nil
		pcall(function()
			RunService:UnbindFromRenderStep(CAMERA_STEP)
		end)
		pcall(function()
			ContextActionService:UnbindAction(PLAY_ACTION)
		end)
		for _, c in conns do
			c:Disconnect()
		end
		-- the camera goes back to the player
		local cam = workspace.CurrentCamera
		local function handOver(character: Model?): boolean
			local humanoid = character and character:FindFirstChildOfClass("Humanoid")
			local current = workspace.CurrentCamera
			if humanoid and current then
				current.CameraSubject = humanoid
				return true
			end
			return false
		end
		if cam then
			cam.FieldOfView = savedFov
			cam.CameraType = Enum.CameraType.Custom
		end
		if not handOver(player.Character) then
			-- no character yet (slow join, or between respawns): do it when one arrives
			local once: RBXScriptConnection
			once = player.CharacterAdded:Connect(function(character)
				once:Disconnect()
				if character:WaitForChild("Humanoid", 15) and player.Character == character then
					handOver(character)
				end
			end)
		end
		restoreGuis()
		active = false
		player:SetAttribute("InTitle", false) -- Hud slides in and shows what it kept back
		if stopLines then
			pcall(stopLines)
		end
		task.delay(0.6, function()
			gui:Destroy()
		end)
	end

	local leaving = false
	local function leave()
		if leaving or finished then
			return
		end
		leaving = true
		setMood(nil)
		pcall(function()
			ContextActionService:UnbindAction(PLAY_ACTION)
		end)
		anywhere.Visible = false
		-- whatever happens in the swoop, the player gets the camera back
		task.delay(3.5, finish)

		-- the button squashes away, the logo jumps up and out
		tween(playHolder, 0.28, { Position = UDim2.fromScale(0.5, 1.25) }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
		tween(logo, 0.5, { Position = UDim2.fromScale(0.5, -0.75) }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
		for _, f in shades do
			tween(f, 0.6, { BackgroundTransparency = 1 })
		end
		for _, b in bubbles do
			b.speed *= 5
			tween(b.frame, 0.7, { BackgroundTransparency = 1 })
			for _, d in b.frame:GetChildren() do
				if d:IsA("UIStroke") then
					tween(d, 0.7, { Transparency = 1 })
				elseif d:IsA("Frame") then
					tween(d, 0.7, { BackgroundTransparency = 1 })
				end
			end
		end
		Ui.sound("whoosh")

		local cam = workspace.CurrentCamera
		swoopFrom = if cam then cam.CFrame else flightCF(os.clock() - t0)
		if calm() then
			-- a gentle fade in place of the swoop
			still = true
			swoopAt = os.clock()
			cover.BackgroundTransparency = 1
			cover.Visible = true
			tween(cover, 0.45, { BackgroundTransparency = 0 })
			task.delay(0.5, function()
				finish()
				tween(cover, 0.45, { BackgroundTransparency = 1 })
			end)
			return
		end
		cover.Visible = false
		swoopAt = os.clock()
		task.delay(0.15, function()
			local Impact = sibling("Impact")
			if Impact and Impact.speedLines and not finished then
				local sheet = Ui.new("Frame", { Name = "SpeedLines", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 5, Parent = gui })
				local ok, stop = pcall(Impact.speedLines, sheet, { color = WHITE, inner = 0.55, density = 0.7 })
				if ok and type(stop) == "function" then
					if finished then
						pcall(stop)
					else
						stopLines = stop
					end
				end
			end
		end)
	end
	leaveNow = leave

	RunService:BindToRenderStep(CAMERA_STEP, Enum.RenderPriority.Camera.Value + 1, step)

	---- waiting for the world, then the PLAY button ----
	task.spawn(function()
		local began = os.clock()
		while not finished and not leaving and os.clock() - began < LOAD_MAX do
			local map = workspace:FindFirstChild("Map")
			if game:IsLoaded() and map and (map:FindFirstChild("Plaza") or map:FindFirstChild("Hub")) and os.clock() - began > 1.6 then
				break
			end
			task.wait(0.1)
		end
		if finished or leaving then
			return
		end
		tween(cover, 0.9, { BackgroundTransparency = 1 }, Enum.EasingStyle.Sine)
		task.delay(0.95, function()
			if not leaving then
				cover.Visible = false
			end
		end)
		tween(tagline, 0.6, { TextTransparency = 0 })
		tween(taglineStroke, 0.6, { Transparency = 0 })
		task.wait(0.35)
		if finished or leaving then
			return
		end
		playHolder.Visible = true
		pulse.Scale = 0.3
		tween(pulse, 0.45, { Scale = 1 }, Enum.EasingStyle.Back)
		table.insert(conns, playBtn.Activated:Connect(leave))
		table.insert(conns, anywhere.Activated:Connect(leave))
		-- Sink: the key that starts the game mustn't also open Mini-Games (G) or jump
		pcall(function()
			ContextActionService:BindActionAtPriority(PLAY_ACTION, function(_, state)
				if state == Enum.UserInputState.Begin and not GuiService.MenuIsOpen then
					leave()
				end
				return Enum.ContextActionResult.Sink
			end, false, Enum.ContextActionPriority.High.Value + 1000, table.unpack(PLAY_KEYS))
		end)
		task.wait(0.5)
		if not leaving then
			TweenService:Create(pulse, TweenInfo.new(0.75, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Scale = 1.07 }):Play()
		end
		while not leaving and not finished do
			Ui.shine(playBtn, 34, 0.7, 0.6)
			task.wait(2.6)
		end
	end)
end

if skipped() then
	player:SetAttribute("InTitle", false)
else
	start()
end

if RunService:IsStudio() then
	workspace:GetAttributeChangedSignal("SkipTitle"):Connect(function()
		if skipped() and leaveNow then
			leaveNow()
		end
	end)
	player:GetAttributeChangedSignal("ReplayTitle"):Connect(function()
		if player:GetAttribute("ReplayTitle") then
			player:SetAttribute("ReplayTitle", nil)
			start()
		end
	end)
end

return Title
