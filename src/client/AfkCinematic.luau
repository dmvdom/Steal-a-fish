-- AFK cinematic: while you auto-run on your base's treadmill (Boat Workshop runway, World.luau)
-- with no input for IDLE_SECONDS, the camera goes cinematic: it orbits you running on the treadmill
-- in front of your Big Tank, rises to sweep over the beach, Shell Square and the sea, and comes back.
-- Letterbox, "AFK · earning $X/s", HUD hidden. Any input, or leaving the treadmill, ends it.
-- Client-only and cheap: the camera, two bars and a caption. It never fakes input, so Roblox's
-- own 20-minute idle kick still happens; earnings are the server's as always.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Format = require(ReplicatedStorage.Shared.Format)
local Look = require(ReplicatedStorage.Shared.Look)
local Store = require(script.Parent.Store)
local World = require(script.Parent.World)

local player = Players.LocalPlayer
local camera = workspace.CurrentCamera

local IDLE_SECONDS = 75
local LOOP = 40 -- seconds: orbit 12, rise 5, sweep 15, return 8
local TANK_Z = 34.75 -- plot space, tank centre (see server/TankTierService)

local AfkCinematic = {}

---------------------------------------------------------------------------
-- UI: letterbox + caption
---------------------------------------------------------------------------
local gui = Instance.new("ScreenGui")
gui.Name = "AfkCinematic"
gui.ResetOnSpawn = false
gui.ScreenInsets = Enum.ScreenInsets.None
gui.DisplayOrder = 50
gui.Enabled = false
gui.Parent = player:WaitForChild("PlayerGui")

local function bar(top: boolean): Frame
	local f = Instance.new("Frame")
	f.BackgroundColor3 = Color3.new(0, 0, 0)
	f.BorderSizePixel = 0
	f.Size = UDim2.new(1, 0, 0.11, 0)
	f.AnchorPoint = Vector2.new(0, if top then 1 else 0)
	f.Position = UDim2.fromScale(0, if top then 0 else 1)
	f.Parent = gui
	return f
end
local topBar, botBar = bar(true), bar(false)

local caption = Instance.new("TextLabel")
caption.BackgroundTransparency = 1
caption.AnchorPoint = Vector2.new(0.5, 0.5)
caption.Position = UDim2.fromScale(0.5, 0.5)
caption.Size = UDim2.fromScale(0.8, 0.45)
caption.Font = Enum.Font.FredokaOne
caption.TextScaled = true
caption.TextColor3 = Color3.fromRGB(230, 245, 255)
caption.TextTransparency = 1
caption.Text = ""
caption.Parent = botBar
local capLimit = Instance.new("UITextSizeConstraint")
capLimit.MaxTextSize = 26
capLimit.Parent = caption

local fade = Instance.new("Frame")
fade.BackgroundColor3 = Color3.new(0, 0, 0)
fade.BackgroundTransparency = 1
fade.BorderSizePixel = 0
fade.Size = UDim2.fromScale(1, 1)
fade.ZIndex = 5
fade.Parent = gui

---------------------------------------------------------------------------
-- idle tracking
---------------------------------------------------------------------------
local lastInput = os.clock()
local active = false
local stopRequested = false

local function poke()
	lastInput = os.clock()
	if active then
		stopRequested = true
	end
end

UserInputService.InputBegan:Connect(poke)
UserInputService.TouchStarted:Connect(poke)
UserInputService.InputChanged:Connect(function(input)
	local t = input.UserInputType
	if t == Enum.UserInputType.MouseMovement then
		if input.Delta.Magnitude > 2 then
			poke()
		end
	elseif t == Enum.UserInputType.MouseWheel or t == Enum.UserInputType.Touch then
		poke()
	elseif input.KeyCode == Enum.KeyCode.Thumbstick1 or input.KeyCode == Enum.KeyCode.Thumbstick2 then
		if input.Position.Magnitude > 0.25 then
			poke()
		end
	end
end)

---------------------------------------------------------------------------
-- scene helpers
---------------------------------------------------------------------------
local function myPlot(): Model?
	local idx = player:GetAttribute("PlotIndex")
	local map = workspace:FindFirstChild("Map")
	local plots = map and map:FindFirstChild("Plots")
	return idx and plots and plots:FindFirstChild("Plot" .. idx) :: Model?
end

local function tankOrigin(plot: Model): CFrame?
	local floor = plot:FindFirstChild("Floor") :: BasePart?
	if not floor then
		return nil
	end
	return CFrame.new(floor.Position.X, floor.Position.Y + floor.Size.Y / 2, floor.Position.Z + TANK_Z)
end

local function canStart(): boolean
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not hum or hum.Health <= 0 or hum.SeatPart ~= nil then
		return false -- dead or in a boat
	end
	if not World.isOnTreadmill() then
		return false -- only while auto-running on the treadmill
	end
	local wheel = player.PlayerGui:FindFirstChild("SpinWheel")
	if wheel and wheel:IsA("ScreenGui") and wheel.Enabled then
		return false -- the Daily Spin window is open
	end
	if camera.CameraType ~= Enum.CameraType.Custom then
		return false -- another cinematic (hatch reveal, mini-game) owns the camera
	end
	local plot = myPlot()
	return plot ~= nil and plot:FindFirstChild("BigTank") ~= nil
end

local hiddenGuis: { ScreenGui } = {}
local hiddenCore = false
local function hideHud(hide: boolean)
	if hide then
		for _, g in player.PlayerGui:GetChildren() do
			if g:IsA("ScreenGui") and g ~= gui and g.Enabled then
				g.Enabled = false
				table.insert(hiddenGuis, g)
			end
		end
		hiddenCore = pcall(function()
			game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.PlayerList, false)
		end)
	else
		for _, g in hiddenGuis do
			if g.Parent then
				g.Enabled = true
			end
		end
		table.clear(hiddenGuis)
		if hiddenCore then
			pcall(function()
				game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.PlayerList, true)
			end)
			hiddenCore = false
		end
	end
end

-- flyover points over the map (whatever exists in this place), world positions
local function sweepPoints(origin: CFrame): { Vector3 }
	local pts = {}
	local map = workspace:FindFirstChild("Map")
	local function add(inst: Instance?, up: number)
		if inst and (inst:IsA("Model") or inst:IsA("BasePart")) then
			local cf = if inst:IsA("Model") then inst:GetBoundingBox() else inst.CFrame
			table.insert(pts, cf.Position + Vector3.new(0, up, 0))
		end
	end
	add(map and map:FindFirstChild("Plots"), 70) -- the beach of bases
	add((map and map:FindFirstChild("Plaza")) or (map and map:FindFirstChild("Hub")), 55) -- Shell Square
	local biomes = map and map:FindFirstChild("Biomes")
	if biomes then
		local list = biomes:GetChildren()
		table.sort(list, function(a, b)
			return a.Name < b.Name
		end)
		for k = 1, math.min(2, #list) do
			add(list[k], 80) -- the sea and its zones
		end
	end
	if #pts == 0 then
		pts = { origin.Position + Vector3.new(0, 80, -120), origin.Position + Vector3.new(120, 80, -200) }
	end
	return pts
end

local function smooth(t: number): number
	t = math.clamp(t, 0, 1)
	return t * t * (3 - 2 * t)
end

---------------------------------------------------------------------------
-- the cinematic
---------------------------------------------------------------------------
local function run()
	local plot = myPlot()
	local origin = plot and tankOrigin(plot)
	if not origin then
		return
	end
	active = true
	stopRequested = false
	local lowEnd = Look.isLowEnd()

	-- you, running on the treadmill in front of the tank
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	local treadmill = plot:FindFirstChild("Treadmill")
	local belt = treadmill and treadmill:FindFirstChild("Belt") :: BasePart?
	local ownTrack: AnimationTrack? = nil
	if root and hum and belt then
		-- stand on the belt's top surface, centred, facing the way the treadmill runs (same spot
		-- World.lockOn holds you at, so its AlignPosition agrees)
		local height = if hum.RigType == Enum.HumanoidRigType.R6 then 3 else hum.HipHeight + root.Size.Y / 2
		local target = belt.CFrame * CFrame.new(0, belt.Size.Y / 2 + height, 0)
		if (root.Position - target.Position).Magnitude > 0.75 then
			root.CFrame = target
			root.AssemblyLinearVelocity = Vector3.zero
		end
		-- make sure the run animation is playing on the belt
		local animator = hum:FindFirstChildOfClass("Animator")
		local animate = char:FindFirstChild("Animate")
		local runFolder = animate and animate:FindFirstChild("run")
		local anim = runFolder and runFolder:FindFirstChildOfClass("Animation")
		local running = false
		if animator and anim then
			for _, t in animator:GetPlayingAnimationTracks() do
				if t.Animation and t.Animation.AnimationId == anim.AnimationId then
					running = true
				end
			end
			if not running then
				ownTrack = animator:LoadAnimation(anim)
				ownTrack.Looped = true
				ownTrack.Priority = Enum.AnimationPriority.Action
				ownTrack:Play(0.2)
			end
		end
	end
	local runnerPos = if root then root.Position else origin.Position + Vector3.new(0, 3, -25)
	local focus = runnerPos:Lerp(origin.Position + Vector3.new(0, 8, 0), 0.3)
	local sweep = if lowEnd then {} else sweepPoints(origin)
	local high = origin.Position + Vector3.new(0, 55, -75)

	local savedType = camera.CameraType
	local savedCF = camera.CFrame
	camera.CameraType = Enum.CameraType.Scriptable
	hideHud(true)
	gui.Enabled = true
	topBar.Position = UDim2.fromScale(0, 0)
	botBar.Position = UDim2.fromScale(0, 1)
	TweenService:Create(topBar, TweenInfo.new(1.2, Enum.EasingStyle.Quad), { Position = UDim2.fromScale(0, 0.11) }):Play()
	TweenService:Create(botBar, TweenInfo.new(1.2, Enum.EasingStyle.Quad), { Position = UDim2.fromScale(0, 0.89) }):Play()
	TweenService:Create(caption, TweenInfo.new(2), { TextTransparency = 0.15 }):Play()

	local function orbitCF(a: number): CFrame
		local pos = focus + Vector3.new(math.sin(a) * 30, 6 + math.sin(a * 0.5) * 2, -math.cos(a) * 30)
		return CFrame.lookAt(pos, focus)
	end
	local orbitStart, orbitEnd = math.rad(-55), math.rad(55)
	local function shot(t: number): CFrame
		if lowEnd then
			-- phones on low graphics: a slow back-and-forth orbit only
			return orbitCF(orbitStart + (orbitEnd - orbitStart) * (0.5 - 0.5 * math.cos(t / LOOP * math.pi * 2)))
		end
		if t < 12 then
			return orbitCF(orbitStart + (orbitEnd - orbitStart) * smooth(t / 12))
		elseif t < 17 then
			local a = orbitCF(orbitEnd)
			local b = CFrame.lookAt(high, origin.Position + Vector3.new(0, 8, 0))
			return a:Lerp(b, smooth((t - 12) / 5))
		elseif t < 32 then
			-- glide from point to point, always looking a little ahead and down
			local u = (t - 17) / 15 * #sweep
			local i = math.clamp(math.floor(u) + 1, 1, #sweep)
			local from = if i == 1 then high else sweep[i - 1]
			local to = sweep[i]
			local p = from:Lerp(to, smooth(u - (i - 1)))
			local ahead = (sweep[i + 1] or to) - p
			local dir = if ahead.Magnitude > 1 then ahead.Unit else (to - from).Unit
			return CFrame.lookAt(p, p + dir * 60 + Vector3.new(0, -45, 0))
		else
			local last = sweep[#sweep]
			local a = CFrame.lookAt(last, last + Vector3.new(0, -45, 60))
			local b = orbitCF(orbitStart)
			-- go up and over on the way home
			local s = smooth((t - 32) / 8)
			local cf = a:Lerp(b, s)
			return cf + Vector3.new(0, math.sin(s * math.pi) * 25, 0)
		end
	end

	local t0 = os.clock()
	local blendIn = 1.5
	local fromCF = camera.CFrame
	local conn
	conn = RunService.RenderStepped:Connect(function()
		local t = (os.clock() - t0) % LOOP
		local cf = shot(t)
		local age = os.clock() - t0
		if age < blendIn then
			cf = fromCF:Lerp(cf, smooth(age / blendIn))
		end
		camera.CFrame = cf
		local state = Store.state
		caption.Text = if state then "AFK  ·  earning " .. Format.cash(state.income or 0) .. "/s" else "AFK"
	end)

	while not stopRequested do
		task.wait(0.1)
		local char = player.Character
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		if not hum or hum.Health <= 0 or myPlot() ~= plot or not World.isOnTreadmill() then
			break
		end
	end

	-- end smoothly: quick dip to black, everything back, bars slide away
	TweenService:Create(fade, TweenInfo.new(0.25), { BackgroundTransparency = 0 }):Play()
	task.wait(0.25)
	conn:Disconnect()
	if ownTrack then
		ownTrack:Stop(0.2)
	end
	camera.CameraType = savedType
	if savedType == Enum.CameraType.Scriptable then
		camera.CFrame = savedCF
	end
	hideHud(false)
	caption.TextTransparency = 1
	TweenService:Create(fade, TweenInfo.new(0.35), { BackgroundTransparency = 1 }):Play()
	TweenService:Create(topBar, TweenInfo.new(0.35), { Position = UDim2.fromScale(0, 0) }):Play()
	TweenService:Create(botBar, TweenInfo.new(0.35), { Position = UDim2.fromScale(0, 1) }):Play()
	task.wait(0.4)
	if not active then
		return
	end
	gui.Enabled = false
	active = false
	lastInput = os.clock()
end

-- for testing: start right away (from the command bar: require(...).start())
function AfkCinematic.start()
	if not active then
		task.spawn(run)
	end
end
AfkCinematic.isActive = function()
	return active
end

task.spawn(function()
	while true do
		task.wait(1)
		if not active and os.clock() - lastInput >= IDLE_SECONDS then
			if canStart() then
				task.spawn(run)
			else
				lastInput = os.clock() - IDLE_SECONDS + 5 -- try again in a few seconds
			end
		end
	end
end)

-- debug hook so a playtest can trigger it without waiting
player:GetAttributeChangedSignal("AfkCinematicTest"):Connect(function()
	if player:GetAttribute("AfkCinematicTest") then
		AfkCinematic.start()
	end
end)

return AfkCinematic
