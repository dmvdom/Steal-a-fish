-- The show engine of the mini-games: short cutscenes and big readable effects.
--   * MiniShow.scene(...) plays a cutscene. It owns the camera, the letterbox bars and the SKIP
--     button, and always gives everything back: at the end, when skipped, when you reset or leave
--     the game, and when the script of the scene breaks.
--   * MiniShow.fx(gameId, playing) makes an effects kit that is safe while you play: it never takes
--     the camera away. MiniShow.clean(fx) removes everything it made.
-- What each mini-game does with it is in client/MiniActs/<Game>; client/MiniGames calls them.
-- While a scene runs the player attribute InTitle is true, like in client/Dimension: the HUD,
-- notices and other pop-ups wait. (No hatch can start in a round: client/Roll checks InMiniGame.)
-- Calm mode: no flash, shake, kick, roll or picture frames, and the camera hardly travels.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Lighting = game:GetService("Lighting")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local Layout = require(Shared.MGLayout)
local Look = require(Shared.Look)
local Mobs = require(Shared.Mobs)
local PropKit = require(Shared.PropKit)
local Ui = require(script.Parent.Ui)
local Impact = require(script.Parent.Impact)
local Effects = require(script.Parent.Effects)
local Music = require(script.Parent.Music)
local Sfx = require(script.Parent.Sfx)
local Title = require(script.Parent.Title)

local MiniShow = {}

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local LOW = Look.isLowEnd()
local V = Vector3.new
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local INK = rgb(24, 12, 40)
local GOLD = rgb(255, 220, 90)
local STEP = "MiniShowCamera"
local KEYS = "MiniShowSkip"
local MAX_BITS = if LOW then 90 else 240 -- small flying parts alive at once

local warned: { [string]: boolean } = {}
local function warnOnce(where: string, err: any)
	local text = "[MiniShow] " .. where .. ": " .. tostring(err)
	if not warned[text] then
		warned[text] = true
		warn(text)
	end
end

local function tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local t = TweenService:Create(inst, TweenInfo.new(math.max(seconds, 0.01), style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), goal)
	t:Play()
	return t
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

---------------------------------------------------------------------------
-- The screen: one gui, low while you play, on top of everything in a scene
---------------------------------------------------------------------------
local PLAY_ORDER, SCENE_ORDER = 7, 94
local gui = Ui.new("ScreenGui", { Name = "MiniShow", ResetOnSpawn = false, DisplayOrder = PLAY_ORDER, ScreenInsets = Enum.ScreenInsets.None, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = playerGui })
local function layer(name: string, z: number): Frame
	return Ui.new("Frame", { Name = name, BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = z, Parent = gui })
end
local edges = layer("Edges", 2)
local flashFrame = layer("Flash", 3)
local picture = layer("Picture", 4) -- impact frames, speed lines, confetti
local cover = layer("Cover", 7) -- s.black
cover.BackgroundColor3 = Color3.new(0, 0, 0)
-- everything written on the screen lives in a 1040 x 640 frame fitted to the device
local text = Ui.new("Frame", { Name = "Text", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(1040, 640), ZIndex = 9, Parent = gui })
local fit = Ui.new("UIScale", { Parent = text })
local bars: { Frame } = {}
for _, up in { true, false } do
	table.insert(bars, Ui.new("Frame", { Name = "Bar", BackgroundColor3 = Color3.new(0, 0, 0), BorderSizePixel = 0, AnchorPoint = Vector2.new(0, if up then 0 else 1), Position = UDim2.fromScale(0, if up then 0 else 1), Size = UDim2.fromScale(1, 0), ZIndex = 6, Parent = gui }))
end
-- takes the clicks during a scene, so nothing behind it reacts
local shield = Ui.new("TextButton", { Name = "Shield", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 1, Selectable = false, Visible = false, Parent = gui })
shield:SetAttribute("NoSfx", true)
local corner = Ui.new("Frame", { Name = "Corner", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1), Size = UDim2.fromOffset(200, 90), ZIndex = 12, Visible = false, Parent = gui })
local cornerFit = Ui.new("UIScale", { Parent = corner })
local skipButton = Ui.button({ Name = "Skip", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -18, 1, -14), Size = UDim2.fromOffset(164, 58), Text = "SKIP »", ZIndex = 12, Parent = corner }, rgb(90, 80, 150))

-- the vignette: four soft edges
local edgeFrames: { Frame } = {}
for i, e in { { 0, 0, 1, 0.3, 90 }, { 0, 0.7, 1, 0.3, 270 }, { 0, 0, 0.22, 1, 0 }, { 0.78, 0, 0.22, 1, 180 } } do
	local f = Ui.new("Frame", { Name = "Edge" .. i, BackgroundColor3 = WHITE, BackgroundTransparency = 1, BorderSizePixel = 0, Position = UDim2.fromScale(e[1], e[2]), Size = UDim2.fromScale(e[3], e[4]), ZIndex = 2, Parent = edges })
	Ui.new("UIGradient", { Rotation = e[5], Transparency = NumberSequence.new(0, 1), Parent = f })
	table.insert(edgeFrames, f)
end

local function fitScreen()
	local cam = workspace.CurrentCamera
	local v = if cam and cam.ViewportSize.Y > 10 then cam.ViewportSize else Vector2.new(1280, 720)
	fit.Scale = math.clamp(math.min(v.X / 1060, v.Y / 660), 0.3, 1.8)
	cornerFit.Scale = math.clamp(v.Y / 760, 0.85, 1.25) -- never smaller than a thumb
	local ok, _, right, bottom = pcall(Ui.safeGap, picture)
	if ok then
		corner.Position = UDim2.new(1, -(right or 0), 1, -(bottom or 0))
	end
end
fitScreen()
picture:GetPropertyChangedSignal("AbsoluteSize"):Connect(fitScreen)

---------------------------------------------------------------------------
-- One clock for everything that moves
---------------------------------------------------------------------------
type Job = { fn: (number, number) -> boolean?, t0: number, dead: boolean }
local jobs: { Job } = {}
-- runs fn(dt, t) every frame until it returns true or the returned function is called
local function every(fn: (number, number) -> boolean?): () -> ()
	local job: Job = { fn = fn, t0 = os.clock(), dead = false }
	table.insert(jobs, job)
	return function()
		job.dead = true
	end
end
RunService.RenderStepped:Connect(function(dt)
	if #jobs == 0 then
		return
	end
	local now = os.clock()
	for _, job in table.clone(jobs) do
		if not job.dead then
			local ok, over = pcall(job.fn, dt, now - job.t0)
			if not ok then
				warnOnce("tick", over)
			end
			if not ok or over == true then
				job.dead = true
			end
		end
	end
	for i = #jobs, 1, -1 do
		if jobs[i].dead then
			table.remove(jobs, i)
		end
	end
end)

---------------------------------------------------------------------------
-- Parts
---------------------------------------------------------------------------
local world = Instance.new("Folder")
world.Name = "MiniShowFx"
world.Parent = workspace

local FLAT = CFrame.Angles(0, 0, math.pi / 2) -- a cylinder lying flat like a coin
local pool: { Part } = {}
local bitsAlive = 0

local function resetPart(p: Part)
	p.Shape = Enum.PartType.Block
	p.Size = Vector3.one
	p.Color = WHITE
	p.Material = Enum.Material.SmoothPlastic
	p.Transparency = 0
	p.Reflectance = 0
	p.CastShadow = false
	p.Name = "Fx"
end
local function newPart(): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	return p
end
local function takePart(): Part
	local p = table.remove(pool) or newPart()
	resetPart(p)
	return p
end
local function givePart(p: Part)
	if #pool < 160 and pcall(function()
		p.Parent = nil
		p:ClearAllChildren()
	end) then
		table.insert(pool, p)
	else
		p:Destroy()
	end
end

---------------------------------------------------------------------------
-- Models: the real one when it is in the place, else a small block stand-in
---------------------------------------------------------------------------
-- another model that will do until the real one is uploaded
local FISH_FALLBACK = { ["Slam Shark"] = "Great White Shark", ["Queen Jelly"] = "Moon Jellyfish" }
local FALLBACK_SCALE = { ["Slam Shark"] = 1.4, ["Queen Jelly"] = 3 }
local PROP_FALLBACK = { ["Giant Pearl"] = "PearlOrb", ["Thief Crab"] = "CrabThief", ["Gold Coin"] = "Coin", ["Big Gem"] = "Gem", ["Treasure Chest"] = "GiftChest", ["Champion Cup"] = "Trophy" }

-- { size x y z, offset x y z, colour r g b, material?, shape? }
local N, G, M = Enum.Material.Neon, Enum.Material.Glass, Enum.Material.Metal
local BALL, TUBE = Enum.PartType.Ball, Enum.PartType.Cylinder
local STAND: { [string]: { { any } } } = {
	["Slam Shark"] = { { 3, 3, 8, 0, 0, 0, 105, 125, 160 }, { 2.4, 1, 7, 0, -1.4, 0, 240, 245, 250 }, { 0.5, 2.4, 2.4, 0, 2.4, 0.4, 85, 100, 135 }, { 7, 0.5, 2, 0, -0.4, 0, 85, 100, 135 }, { 0.5, 4.4, 1.8, 0, 0.4, 4.8, 85, 100, 135 } },
	["Mega Jaw"] = { { 20, 14, 20, 0, 5, 0, 70, 80, 110 }, { 18, 1.4, 18, 0, 12.4, 0, 170, 40, 60 }, { 16, 3, 1.4, 0, 14, -8, 255, 250, 235 }, { 16, 3, 1.4, 0, 14, 8, 255, 250, 235 }, { 1.4, 3, 14, -8, 14, 0, 255, 250, 235 }, { 1.4, 3, 14, 8, 14, 0, 255, 250, 235 } },
	["Golden Heart"] = { { 1.6, 1.6, 0.9, -0.8, 0.6, 0, 255, 215, 70, N }, { 1.6, 1.6, 0.9, 0.8, 0.6, 0, 255, 215, 70, N }, { 2, 1.2, 0.9, 0, -0.5, 0, 255, 190, 40, N }, { 0.9, 0.9, 0.9, 0, -1.4, 0, 255, 190, 40, N } },
	["Giant Pearl"] = { { 7, 7, 7, 0, 0, 0, 255, 240, 250, nil, BALL } },
	["Thief Crab"] = { { 4, 1.8, 3, 0, 0, 0, 235, 90, 70 }, { 4.1, 0.7, 0.4, 0, 0.5, -1.5, 40, 35, 55 }, { 1.4, 1.2, 1.2, -2.8, 0.2, -1, 235, 90, 70 }, { 1.4, 1.2, 1.2, 2.8, 0.2, -1, 235, 90, 70 } },
	["Pearl Throne"] = { { 10, 2, 10, 0, 1, 0, 210, 200, 185 }, { 10, 9, 2, 0, 5.5, 4, 255, 170, 220 } },
	["Ghost Galleon"] = { { 14, 8, 40, 0, 2, 0, 90, 170, 170, G }, { 1.4, 30, 1.4, 0, 20, -6, 90, 140, 150 }, { 18, 14, 0.6, 0, 22, -6, 190, 255, 245, G }, { 1.4, 24, 1.4, 0, 17, 10, 90, 140, 150 }, { 14, 11, 0.6, 0, 19, 10, 190, 255, 245, G } },
	["Cursed Chest"] = { { 4, 2.2, 2.6, 0, 1.1, 0, 60, 35, 90 }, { 4.1, 1, 2.7, 0, 2.7, 0, 95, 55, 140 }, { 0.8, 0.9, 0.3, 0, 2.2, -1.4, 120, 255, 140, N } },
	["Treasure Chest"] = { { 4, 2.2, 2.6, 0, 1.1, 0, 150, 90, 45 }, { 4.1, 1, 2.7, 0, 2.7, 0, 190, 120, 55 }, { 0.8, 0.9, 0.3, 0, 2.2, -1.4, 255, 220, 90, M } },
	["Gold Coin"] = { { 0.4, 2, 2, 0, 0, 0, 255, 215, 70, M, TUBE } },
	["Big Gem"] = { { 1.8, 1.8, 1.8, 0, 0, 0, 110, 225, 255, N }, { 1, 3, 1, 0, 0, 0, 200, 250, 255, G } },
	["Queen Jelly"] = { { 16, 8, 16, 0, 4, 0, 255, 140, 220, G }, { 11, 3, 11, 0, 9, 0, 255, 215, 90 }, { 1, 14, 1, -5, -7, -5, 255, 190, 240 }, { 1, 14, 1, 5, -7, -5, 255, 190, 240 }, { 1, 14, 1, -5, -7, 5, 255, 190, 240 }, { 1, 14, 1, 5, -7, 5, 255, 190, 240 } },
	["Jelly Star"] = { { 2.6, 0.9, 0.8, 0, 0.2, 0, 255, 230, 110, N }, { 0.9, 2.6, 0.8, 0, 0, 0, 255, 230, 110, N } },
	["Current Serpent"] = { { 6, 5, 9, 0, 0, 0, 40, 150, 170 }, { 5, 1.4, 8, 0, -2.6, -0.6, 200, 250, 230 }, { 1, 1, 1, -2, 2, -3, 255, 240, 90, N }, { 1, 1, 1, 2, 2, -3, 255, 240, 90, N } },
	["Boost Ring"] = { { 12, 1, 1, 0, 5.5, 0, 90, 240, 255, N }, { 12, 1, 1, 0, -5.5, 0, 90, 240, 255, N }, { 1, 12, 1, 5.5, 0, 0, 90, 240, 255, N }, { 1, 12, 1, -5.5, 0, 0, 90, 240, 255, N } },
	["Finish Arch"] = { { 3, 20, 3, -16.5, 10, 0, 255, 120, 90 }, { 3, 20, 3, 16.5, 10, 0, 255, 120, 90 }, { 36, 4, 3, 0, 21, 0, 255, 220, 90 } },
	["Champion Cup"] = { { 2.4, 0.8, 2.4, 0, 0.4, 0, 60, 90, 150 }, { 0.8, 1.6, 0.8, 0, 1.6, 0, 255, 205, 60, M }, { 2.6, 2.4, 2.6, 0, 3.5, 0, 255, 215, 70, M }, { 4, 0.6, 0.5, 0, 3.7, 0, 255, 190, 40, M } },
	["Podium Statue"] = { { 3, 1.2, 3, 0, 0.6, 0, 225, 230, 240 }, { 1.4, 5, 1.8, 0, 3.6, 0, 255, 210, 70, M }, { 0.4, 1.4, 1.6, 0, 4.4, 1.2, 255, 190, 40, M }, { 0.8, 0.8, 1.6, 0, 5.8, -1, 255, 210, 70, M } },
	["Firework Shell"] = { { 0.9, 2, 0.9, 0, 0, 0, 255, 90, 110 }, { 0.6, 0.8, 0.6, 0, 1.3, 0, 255, 230, 110, N } },
	["Boss Crown"] = { { 5, 1.4, 5, 0, 0.7, 0, 255, 210, 60, M }, { 1, 2, 1, -2, 2.2, -2, 255, 210, 60, M }, { 1, 2, 1, 2, 2.2, -2, 255, 210, 60, M }, { 1, 2, 1, -2, 2.2, 2, 255, 210, 60, M }, { 1, 2, 1, 2, 2.2, 2, 255, 210, 60, M }, { 0.9, 0.9, 0.3, 0, 0.8, -2.6, 255, 70, 110, N } },
	["Victory Horn"] = { { 1, 1, 4, 0, 0, 0.6, 255, 215, 90, M }, { 2.4, 2.4, 1, 0, 0, -1.8, 255, 230, 130, M } },
}

local function standIn(name: string): Model
	local model = Instance.new("Model")
	for i, d in STAND[name] or { { 3, 3, 3, 0, 0, 0, 120, 210, 255 } } do
		local p = newPart()
		resetPart(p)
		p.Name = "Block" .. i
		p.Size = V(d[1], d[2], d[3])
		p.CFrame = CFrame.new(d[4], d[5], d[6]) * (if d[11] == TUBE then CFrame.Angles(0, math.pi / 2, 0) else CFrame.identity)
		p.Color = rgb(d[7], d[8], d[9])
		p.Material = d[10] or Enum.Material.SmoothPlastic
		p.Shape = d[11] or Enum.PartType.Block
		if d[10] == G then
			p.Transparency = 0.35
		end
		p.Parent = model
	end
	model.WorldPivot = CFrame.identity
	return model
end

local function source(name: string): Model
	local minis = ReplicatedStorage:FindFirstChild("MiniModels")
	local mini = minis and minis:FindFirstChild(name)
	if mini and mini:IsA("Model") then
		return mini:Clone()
	end
	local fishName = if STAND[name] then FISH_FALLBACK[name] else name
	if fishName then
		local folder = ReplicatedStorage:FindFirstChild("FishModels")
		local spec = (Config :: any).FishByName[fishName] or (if (Mobs :: any).Specs[fishName] then Mobs.spec(fishName) else nil)
		if spec and folder and folder:FindFirstChild(fishName) then
			local ok, m = pcall(FishBuilder.buildSpec, spec, "Normal", FALLBACK_SCALE[name] or 1)
			if ok and m then
				return m
			end
		end
	end
	local prop = PROP_FALLBACK[name] or name
	if PropKit.data(prop) then
		local ok, m = pcall(PropKit.build, prop, CFrame.identity, { shadow = false, animate = false })
		if ok and m then
			return m
		end
	end
	return standIn(name)
end

-- { model, size, place(cf), pose(part, cf), scale(k), fade(gone, seconds), spin(degrees a second), destroy() }
local function buildModel(fx: any, name: string, at: CFrame?, startScale: number?): any
	local ok, model = pcall(source, name)
	if not ok or not model then
		warnOnce("model " .. name, model)
		model = standIn(name)
	end
	model.Name = name
	local parts: { BasePart } = {}
	local looks: { [BasePart]: number } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
			looks[d] = d.Transparency
			table.insert(parts, d)
		elseif d:IsA("WeldConstraint") or d:IsA("JointInstance") then
			d:Destroy()
		end
	end
	local pivot = model:GetPivot()
	local rels: { [BasePart]: CFrame } = {}
	for _, p in parts do
		rels[p] = pivot:ToObjectSpace(p.CFrame)
	end
	local groups: { [string]: { BasePart } } = {}
	local base = model:GetScale()
	local h: any = { model = model, size = model:GetExtentsSize(), gone = false }
	local cf, k, turning, turned = at or CFrame.identity, 1, 0, 0
	local poses: { [string]: CFrame } = {}

	local function group(part: string): { BasePart }
		local list = groups[part]
		if not list then
			list = {}
			for _, p in parts do
				if p.Name == part or string.sub(p.Name, 1, #part + 1) == part .. "_" then
					table.insert(list, p)
				end
			end
			table.sort(list, function(a, b)
				return #a.Name < #b.Name
			end)
			groups[part] = list
		end
		return list :: { BasePart }
	end
	local function show()
		if h.gone or not model.Parent then
			return
		end
		local now = cf * CFrame.Angles(0, turned, 0)
		model:PivotTo(now)
		for part, pose in poses do
			local list = group(part)
			local first = list[1]
			if first then
				-- turns round the pivot of the first part of that name (its hinge)
				local rest = rels[first] * first.PivotOffset.Rotation
				local hinge = CFrame.new((rels[first] * first.PivotOffset).Position * k) * rest.Rotation
				local move = now * hinge * pose * hinge:Inverse()
				for _, p in list do
					local r = rels[p]
					p.CFrame = move * CFrame.new(r.Position * k) * r.Rotation
				end
			end
		end
	end
	function h.place(new: CFrame)
		cf = new
		show()
	end
	function h.at(): CFrame
		return cf
	end
	function h.has(part: string): boolean
		return #group(part) > 0
	end
	function h.pose(part: string, pose: CFrame?)
		poses[part] = pose or CFrame.identity
		show()
	end
	function h.scale(new: number)
		k = math.max(new, 0.01)
		if not h.gone then
			pcall(function()
				model:ScaleTo(base * k)
			end)
			show()
		end
	end
	function h.fade(gone: number, seconds: number?)
		for _, p in parts do
			local goal = looks[p] + (1 - looks[p]) * math.clamp(gone, 0, 1)
			if (seconds or 0) > 0 then
				tween(p, seconds :: number, { Transparency = goal })
			else
				p.Transparency = goal
			end
		end
	end
	function h.color(color: Color3)
		for _, p in parts do
			p.Color = color
		end
	end
	local stop: (() -> ())? = nil
	function h.spin(degrees: number?)
		turning = math.rad(degrees or 90)
		if not stop then
			stop = every(function(dt)
				turned += turning * dt
				show()
				return h.gone
			end)
		end
	end
	function h.destroy()
		if not h.gone then
			h.gone = true
			model:Destroy()
		end
	end
	if fx.dead then
		h.gone = true
		return h
	end
	model.Parent = fx.folder
	h.scale(startScale or 1)
	table.insert(fx.trash, h.destroy)
	return h
end

---------------------------------------------------------------------------
-- Colour moods, vignette and flashes (one of each on the screen)
---------------------------------------------------------------------------
local moodFx = Instance.new("ColorCorrectionEffect")
moodFx.Name = "MiniMood"
moodFx.Enabled = false
moodFx.Parent = Lighting
local MOODS = {
	danger = { TintColor = rgb(255, 205, 200), Saturation = 0.08, Contrast = 0.12, Brightness = -0.03 },
	gold = { TintColor = rgb(255, 238, 196), Saturation = 0.15, Contrast = 0.05, Brightness = 0.03 },
	deep = { TintColor = rgb(180, 215, 255), Saturation = 0, Contrast = 0.12, Brightness = -0.06 },
	storm = { TintColor = rgb(200, 205, 235), Saturation = -0.2, Contrast = 0.16, Brightness = -0.07 },
	candy = { TintColor = rgb(255, 222, 246), Saturation = 0.2, Contrast = 0.04, Brightness = 0.03 },
}
local moodRun = 0
local function setMood(name: string?, seconds: number?)
	moodRun += 1
	local my = moodRun
	local goal = name and (MOODS :: any)[name]
	local secs = seconds or 0.8
	if goal then
		moodFx.Enabled = true
		tween(moodFx, secs, goal, Enum.EasingStyle.Sine)
	elseif moodFx.Enabled then
		tween(moodFx, secs, { TintColor = WHITE, Saturation = 0, Contrast = 0, Brightness = 0 }, Enum.EasingStyle.Sine)
		task.delay(secs + 0.05, function()
			if my == moodRun then
				moodFx.Enabled = false
			end
		end)
	end
end

local edgeRun = 0
local function setVignette(color: Color3?, amount: number, seconds: number?)
	edgeRun += 1
	local my = edgeRun
	local goal = 1 - math.clamp(amount, 0, 1) * 0.85
	for _, f in edgeFrames do
		if color then
			f.BackgroundColor3 = color
		end
		tween(f, 0.18, { BackgroundTransparency = goal })
	end
	if seconds then
		task.delay(0.18 + math.max(seconds - 0.6, 0), function()
			if my == edgeRun then
				for _, f in edgeFrames do
					tween(f, math.max(0.3, math.min(seconds, 0.6)), { BackgroundTransparency = 1 })
				end
			end
		end)
	end
end

local lastFlash, lastFrames, lastFreeze = -10, -10, -10

local function distance(pos: Vector3): number
	local cam = workspace.CurrentCamera
	return if cam then (cam.CFrame.Position - pos).Magnitude else 0
end

---------------------------------------------------------------------------
-- fx: the effects kit
---------------------------------------------------------------------------
local TURNED = {} -- functions of an fx that must not be wrapped twice

local function point(v: any): Vector3?
	if typeof(v) == "Vector3" then
		return v
	elseif typeof(v) == "CFrame" then
		return v.Position
	elseif type(v) == "function" then
		return point(v())
	elseif typeof(v) == "Instance" then
		if v:IsA("BasePart") then
			return if v.Parent then v.Position else nil
		elseif v:IsA("Player") then
			local root = v.Character and v.Character:FindFirstChild("HumanoidRootPart")
			return if root then (root :: BasePart).Position else nil
		elseif v:IsA("PVInstance") then
			return v:GetPivot().Position
		end
	end
	return nil
end

-- every function: never throws into the caller, only says so once
local function guard(kit: any)
	for name, f in kit do
		if type(f) == "function" and not TURNED[f] then
			local function safe(...)
				local r = table.pack(pcall(f, ...))
				if r[1] then
					return table.unpack(r, 2, r.n)
				end
				warnOnce(name, r[2])
				return nil
			end
			TURNED[safe] = true
			kit[name] = safe
		end
	end
end

local function newFx(id: string, playing: boolean): any
	local zone = Layout.zones[id] or Layout.zones.Dodge
	local folder = Instance.new("Folder")
	folder.Name = id
	folder.Parent = world
	local fx: any = { id = id, playing = playing, calm = Impact.calm(), low = LOW, zone = zone, folder = folder, dead = false, trash = {}, bits = {} }

	function fx.at(x: number, y: number, z: number): Vector3
		return zone.arena:PointToWorldSpace(V(x, y, z))
	end
	function fx.alive(): boolean
		return not fx.dead
	end
	function fx.tick(fn: (number, number) -> boolean?): () -> ()
		if fx.dead then
			return function() end
		end
		local stop = every(function(dt, t)
			return fx.dead or fn(dt, t) == true
		end)
		return stop
	end
	function fx.over(seconds: number, fn: (number) -> (), done: (() -> ())?): () -> ()
		return fx.tick(function(_, t)
			local k = math.min(t / math.max(seconds, 0.01), 1)
			fn(k)
			if k >= 1 and done then
				done()
			end
			return k >= 1
		end)
	end
	function fx.after(seconds: number, fn: () -> ())
		task.delay(seconds, function()
			if not fx.dead then
				local ok, err = pcall(fn)
				if not ok then
					warnOnce("after", err)
				end
			end
		end)
	end

	---- small parts ----
	local function bit(props: { [string]: any }): Part?
		if fx.dead or bitsAlive >= MAX_BITS then
			return nil
		end
		bitsAlive += 1
		local p = takePart()
		for k, v in props do
			(p :: any)[k] = v
		end
		fx.bits[p] = true
		p.Parent = folder
		return p
	end
	local function drop(p: Part)
		if fx.bits[p] then
			fx.bits[p] = nil
			bitsAlive -= 1
			givePart(p)
		end
	end
	-- a part for `seconds`; fn(part, k) moves it
	local function fly(seconds: number, props: { [string]: any }, fn: (Part, number) -> ())
		local p = bit(props)
		if p then
			fn(p, 0)
			fx.over(seconds, function(k)
				fn(p, k)
			end, function()
				drop(p)
			end)
		end
	end
	-- life = seconds: gone by itself after that; without it the part stays until the round is over
	function fx.part(props: { [string]: any }): Part
		local p = newPart()
		resetPart(p)
		local life = props.life
		for k, v in props do
			if k ~= "life" and k ~= "Parent" then
				(p :: any)[k] = v
			end
		end
		if not fx.dead then
			p.Parent = props.Parent or folder
			if life then
				task.delay(life, function()
					p:Destroy()
				end)
			end
			if props.Parent then
				table.insert(fx.trash, function()
					p:Destroy()
				end)
			end
		end
		return p
	end
	function fx.tween(inst: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
		return tween(inst, seconds, goal, style, dir)
	end
	function fx.model(name: string, at: CFrame?, scale: number?): any
		return buildModel(fx, name, at, scale)
	end

	---- the picture ----
	function fx.shake(strength: number, seconds: number)
		if not fx.dead then
			Impact.shake(math.clamp(strength, 0, 1) * 1.6, seconds or 0.4)
		end
	end
	function fx.kick(degrees: number, seconds: number)
		if not fx.dead then
			Impact.fovKick(math.clamp(degrees, -14, 14), seconds or 0.4)
		end
	end
	function fx.flash(color: Color3?, strength: number?, seconds: number?)
		-- at most two of these a second, and never on top of an impact frame
		local now = os.clock()
		if fx.dead or Impact.calm() or now - lastFlash < 0.5 or now - lastFrames < 0.7 then
			return
		end
		lastFlash = now
		flashFrame.BackgroundColor3 = color or WHITE
		flashFrame.BackgroundTransparency = 1 - math.clamp(strength or 0.4, 0, 0.6)
		tween(flashFrame, seconds or 0.35, { BackgroundTransparency = 1 })
	end
	function fx.vignette(color: Color3, amount: number, seconds: number?)
		if not fx.dead then
			setVignette(color, if Impact.calm() then amount * 0.5 else amount, seconds)
		end
	end
	function fx.freeze(seconds: number?)
		local now = os.clock()
		if fx.dead or now - lastFreeze < 0.6 or Impact.calm() then
			return
		end
		lastFreeze = now
		task.spawn(Impact.hitstop, gui, math.min(seconds or 0.07, 0.12))
	end
	local stopLines: (() -> ())? = nil
	local linesRun = 0
	function fx.speedLines(amount: number, seconds: number?)
		linesRun += 1
		local my = linesRun
		if stopLines then
			stopLines()
			stopLines = nil
		end
		if fx.dead or amount <= 0 then
			return
		end
		local stop = Impact.speedLines(picture, { density = 0.35 + 0.5 * math.min(amount, 1), inner = 1.25 - 0.45 * math.min(amount, 1), transparency = 0.8 - 0.35 * math.min(amount, 1), zIndex = 4 })
		stopLines = stop
		if seconds then
			task.delay(seconds, function()
				if my == linesRun and stopLines then
					stopLines()
					stopLines = nil
				end
			end)
		end
	end
	table.insert(fx.trash, function()
		if stopLines then
			stopLines()
			stopLines = nil
		end
	end)
	-- 2-3 stark drawn frames; rare on purpose
	function fx.frames(color: Color3?, count: number?)
		local now = os.clock()
		if fx.dead or Impact.calm() or now - lastFrames < 1.5 or now - lastFlash < 0.4 then
			return
		end
		lastFrames = now
		task.spawn(Impact.frames, picture, { color = color or GOLD, count = math.clamp(count or 2, 1, 3), strength = 0.8, zIndex = 5 })
	end

	---- things in the world ----
	function fx.sound(name: string, volume: number?, pitch: number?, at: any)
		if fx.dead then
			return
		end
		if string.sub(name, 1, 11) == "rbxasset://" then
			Effects.sound(name, volume or 0.5)
		elseif name == "slam" then
			Effects.sound("rbxasset://sounds/impact_explosion_03.mp3", (volume or 1) * 0.4)
		else
			Sfx.play(name, { volume = volume, pitch = pitch, at = if at then point(at) else nil })
		end
	end
	-- neon burns out to plain white when its colour is pale: keep the tint
	local function calmGlow(c: Color3, most: number): Color3
		local light = (c.R + c.G + c.B) / 3
		return if light > most then Color3.new(c.R * most / light, c.G * most / light, c.B * most / light) else c
	end
	function fx.ring(pos: Vector3, radius: number, color: Color3?, seconds: number?)
		if fx.dead or distance(pos) > 420 then
			return
		end
		local cf = CFrame.new(pos + V(0, 0.35, 0)) * FLAT
		fly(seconds or 0.5, { Shape = TUBE, Material = N, Color = calmGlow(color or WHITE, 0.5), CFrame = cf }, function(p, k)
			local e = 1 - (1 - k) ^ 3
			local d = math.max(1, radius * 2 * e)
			p.Size = V(0.25, d, d)
			p.Transparency = 0.72 + 0.28 * k
		end)
		-- the hard edge of the wave: blocks running outwards
		local n = if LOW then 8 else 16
		for i = 1, n do
			local turn = CFrame.new(pos + V(0, 0.8, 0)) * CFrame.Angles(0, i / n * math.pi * 2, 0)
			fly(seconds or 0.5, { Material = N, Color = calmGlow((color or WHITE):Lerp(WHITE, 0.25), 0.62) }, function(p, k)
				local r = math.max(0.5, radius * (1 - (1 - k) ^ 3))
				p.Size = V(math.max(0.5, r * math.pi * 1.3 / n), 0.4 - 0.25 * k, 0.4)
				p.CFrame = turn * CFrame.new(0, 0, -r)
				p.Transparency = 0.15 + 0.85 * k * k
			end)
		end
	end
	local function throw(pos: Vector3, color: Color3, count: number, speed: number, size: number, neon: boolean)
		for i = 1, count do
			local a = math.random() * math.pi * 2
			local v = V(math.cos(a) * (0.35 + math.random() * 0.65), 0.7 + math.random() * 0.9, math.sin(a) * (0.35 + math.random() * 0.65)) * speed
			local s = size * (0.5 + math.random() * 0.8)
			local axis = V(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 14
			local life = 0.55 + math.random() * 0.45
			fly(life, { Material = if neon then N else Enum.Material.SmoothPlastic, Color = if i % 3 == 0 then color:Lerp(WHITE, 0.4) else color:Lerp(INK, math.random() * 0.25) }, function(p, k)
				local t = k * life
				p.CFrame = CFrame.new(pos + v * t + V(0, -38 * t * t, 0)) * CFrame.Angles(axis.X * t, axis.Y * t, axis.Z * t)
				p.Size = V(s, s, s) * (1 - 0.75 * k * k)
			end)
		end
	end
	function fx.burst(pos: Vector3, color: Color3?, count: number?)
		if not fx.dead and distance(pos) < 350 then
			local n = count or 14
			throw(pos, color or GOLD, if LOW then math.ceil(n / 2) else n, 17, 0.75, true)
		end
	end
	function fx.impact(pos: Vector3, o: any)
		o = o or {}
		local d = distance(pos)
		if fx.dead or d > 420 then
			return
		end
		local size = o.size or 1
		local color = o.color or rgb(255, 235, 190)
		if o.ring ~= false then
			fx.ring(pos, 9 * size, color, 0.45 + 0.1 * size)
		end
		local n = o.debris or math.floor(9 * size + 3)
		if d > 160 then
			n = math.ceil(n / 3)
		end
		throw(pos + V(0, 0.6, 0), color, if LOW then math.ceil(n / 2) else n, 15 + 7 * size, 0.7 + 0.45 * size, false)
		-- dust: a few soft blocks puffing up and out
		for i = 1, if LOW then 3 else 6 do
			local a = i / 6 * math.pi * 2 + math.random()
			local out = V(math.cos(a), 0.25, math.sin(a)) * (4.5 * size)
			local s = (1.6 + math.random()) * size
			fly(0.7, { Color = rgb(245, 238, 222) }, function(p, k)
				local e = 1 - (1 - k) ^ 2
				p.CFrame = CFrame.new(pos + out * e + V(0, 0.8 + 1.6 * size * e, 0)) * CFrame.Angles(k, a, k * 0.7)
				p.Size = V(s, s, s) * (0.6 + 0.8 * e)
				p.Transparency = 0.25 + 0.75 * k
			end)
		end
		local near = math.clamp(1 - (d - 15) / 150, 0, 1)
		if near > 0 then
			Impact.shake(1.1 * size * near, 0.3 + 0.12 * size)
		end
		if o.frame and d < 190 then
			fx.frames(color, 2)
		end
		if o.sound ~= false then
			fx.sound(o.sound or (if size >= 1.6 then "boom" else "thud"), 0.5 + 0.25 * size, nil, pos)
		end
	end
	-- a glowing line between two places (Vector3, part, player or function: it follows them)
	function fx.beam(a: any, b: any, color: Color3?, seconds: number?, width: number?): any
		local p = fx.part({ Name = "Beam", Material = N, Color = color or GOLD, Transparency = 0.25 })
		local h: any = { part = p }
		local w = width or 0.5
		h.stop = fx.tick(function(_, t)
			local from, to = point(a), point(b)
			if not p.Parent or (seconds and t > seconds) then
				p:Destroy()
				return true
			end
			if from and to and (to - from).Magnitude > 0.1 then
				local fade = if seconds then math.clamp((seconds - t) / 0.2, 0, 1) else 1
				p.Size = V(w * fade, w * fade, (to - from).Magnitude)
				p.CFrame = CFrame.lookAt((from + to) / 2, to)
			else
				p.Size = V(0.05, 0.05, 0.05)
			end
			return false
		end)
		local stop = h.stop
		function h.stop()
			stop()
			p:Destroy()
		end
		function h.set(newA: any, newB: any)
			a, b = newA or a, newB or b
		end
		return h
	end
	function fx.column(pos: Vector3, color: Color3?, height: number?, seconds: number?)
		local tall = height or 40
		fly(seconds or 1, { Shape = TUBE, Material = N, Color = calmGlow(color or GOLD, 0.6), CFrame = CFrame.new(pos + V(0, tall / 2, 0)) * FLAT }, function(p, k)
			local w = 3.2 * math.min(k * 8, 1) * (1 - k * k) + 0.05
			p.Size = V(tall, w, w)
			p.Transparency = 0.55 + 0.45 * k * k
		end)
	end
	function fx.fireworks(pos: Vector3, colors: { Color3 }?, n: number?)
		local list = colors or { GOLD, rgb(255, 110, 150), rgb(110, 225, 255), rgb(150, 245, 150) }
		for i = 1, if LOW then math.ceil((n or 3) / 2) else n or 3 do
			fx.after((i - 1) * 0.42, function()
				local color = list[(i - 1) % #list + 1]
				local from = pos + V(math.random(-9, 9), 0, math.random(-9, 9))
				local top = from + V(math.random(-5, 5), 20 + math.random() * 9, math.random(-5, 5))
				local shell = fx.model("Firework Shell", CFrame.new(from), 0.8)
				fx.sound("whoosh", 0.35, 1.3, from)
				fx.over(0.55, function(k)
					local e = 1 - (1 - k) ^ 2
					shell.place(CFrame.new(from:Lerp(top, e)))
				end, function()
					shell.destroy()
					fx.sound("impact", 0.35, 1.2, top)
					local count = if LOW then 10 else 22
					for j = 1, count do
						-- evenly over a ball
						local y = 1 - 2 * (j - 0.5) / count
						local r = math.sqrt(1 - y * y)
						local a = j * 2.4
						local dir = V(math.cos(a) * r, y, math.sin(a) * r)
						fly(1.1, { Material = N, Color = if j % 4 == 0 then WHITE else color }, function(p, k)
							local e = 1 - (1 - k) ^ 3
							local s = 0.8 * (1 - k * k) + 0.05
							p.CFrame = CFrame.new(top + dir * 9 * e - V(0, 5 * k * k, 0)) * CFrame.Angles(a, k * 3, 0)
							p.Size = V(s, s, s)
						end)
					end
				end)
			end)
		end
	end
	function fx.confetti(colors: { Color3 }?, n: number?)
		if not fx.dead then
			Effects.confetti(picture, colors or { GOLD, rgb(255, 120, 150), rgb(110, 230, 255), WHITE }, n or 40)
		end
	end
	-- a soft light cone over somebody (a player, part or place); fx.spot(nil) puts it out
	local spot: any = nil
	function fx.spot(who: any)
		if spot then
			spot:Destroy()
			spot = nil
		end
		if not who or fx.dead then
			return
		end
		local target = if who == true then player else who
		local p = fx.part({ Name = "Spot", Shape = TUBE, Material = N, Color = rgb(255, 245, 200), Transparency = 0.82, Size = V(46, 9, 9) })
		local light = Instance.new("PointLight")
		light.Color = rgb(255, 240, 190)
		light.Range = 18
		light.Brightness = 2.5
		light.Parent = p
		spot = p
		fx.tick(function()
			local at = point(target)
			if at then
				p.CFrame = CFrame.new(at + V(0, 20, 0)) * FLAT
			end
			return p.Parent == nil
		end)
	end
	function fx.mood(name: string?, seconds: number?)
		if not fx.dead then
			setMood(name, seconds)
		end
	end

	---- words ----
	local function keep(inst: Instance): any
		table.insert(fx.trash, function()
			inst:Destroy()
		end)
		return inst
	end
	-- a word that slams in: returns its holder and scale
	local function slam(words: string, x: number, y: number, w: number, h: number, color: Color3, tilt: number?): (Frame, UIScale)
		local holder = keep(Ui.new("Frame", { Name = "Slam", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), Rotation = if fx.calm then 0 else tilt or 0, Parent = text }))
		local scale = Ui.new("UIScale", { Scale = if fx.calm then 0.94 else 2.1, Parent = holder })
		for i, off in { h * 0.07, 0 } do
			local l = Ui.label({ Position = UDim2.fromOffset(0, off), Size = UDim2.fromScale(1, 1), Text = words, TextColor3 = if i == 1 then color:Lerp(INK, 0.7) else WHITE, StrokeThickness = if h > 80 then 6 else 4, ZIndex = i, Parent = holder })
			local stroke = l:FindFirstChildOfClass("UIStroke")
			if stroke then
				stroke.Color = INK
			end
			if i == 2 then
				Ui.gradient(color:Lerp(WHITE, 0.65), color).Parent = l
			end
		end
		tween(scale, if fx.calm then 0.25 else 0.14, { Scale = 1 }, if fx.calm then Enum.EasingStyle.Sine else Enum.EasingStyle.Quint, if fx.calm then Enum.EasingDirection.Out else Enum.EasingDirection.In)
		return holder, scale
	end
	fx.slam = slam
	local function fadeOut(holder: Instance, seconds: number)
		for _, d in holder:GetDescendants() do
			if d:IsA("TextLabel") then
				tween(d, seconds, { TextTransparency = 1 })
			elseif d:IsA("UIStroke") then
				tween(d, seconds, { Transparency = 1 })
			end
		end
		task.delay(seconds + 0.02, function()
			holder:Destroy()
		end)
	end
	fx.fadeOut = fadeOut
	local slots: { [string]: Instance } = {}
	local function slot(name: string, holder: Instance, hold: number)
		if slots[name] then
			slots[name]:Destroy()
		end
		slots[name] = holder
		task.delay(hold, function()
			if slots[name] == holder and holder.Parent then
				slots[name] = nil :: any
				fadeOut(holder, 0.25)
			end
		end)
	end
	-- wipe the messages of the game itself, so they don't sit on top of a scene's title
	function fx.clearWords()
		for name, holder in slots do
			slots[name] = nil :: any
			holder:Destroy()
		end
	end
	function fx.banner(words: string, color: Color3?)
		if not fx.dead then
			slot("banner", (slam(words, 520, 205, 680, 72, color or GOLD, -2)), 1.9)
		end
	end
	function fx.score(words: any, color: Color3?)
		if not fx.dead then
			slot("score", (slam(tostring(words), 520, 122, 420, 84, color or GOLD)), 1)
		end
	end
	local HEAT = { rgb(255, 240, 150), rgb(255, 215, 80), rgb(255, 165, 50), rgb(255, 105, 60), rgb(255, 80, 150), rgb(200, 110, 255) }
	function fx.combo(n: number, words: string?, color: Color3?)
		if fx.dead then
			return
		end
		if not n or n <= 0 then
			if slots.combo then
				local old = slots.combo
				slots.combo = nil :: any
				fadeOut(old, 0.2)
			end
			return
		end
		local heat = color or HEAT[math.clamp(n, 1, #HEAT)]
		local grow = 1 + math.min(n - 1, 8) * 0.06
		local holder = slam("x" .. n, 905, 290, 200 * grow, 84 * grow, heat, 6)
		if words then
			Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 2), Size = UDim2.fromOffset(230, 34), Text = words, TextColor3 = heat:Lerp(WHITE, 0.4), ZIndex = 3, Parent = holder })
		end
		slot("combo", holder, 2.4)
	end
	function fx.float(pos: Vector3, words: string, color: Color3?)
		if fx.dead or distance(pos) > 200 then
			return
		end
		local a = fx.part({ Name = "Float", Transparency = 1, Size = V(0.2, 0.2, 0.2), CFrame = CFrame.new(pos + V(0, 2, 0)), life = 1.05 })
		local bb = Ui.new("BillboardGui", { Size = UDim2.fromOffset(200, 54), LightInfluence = 0, AlwaysOnTop = false, Parent = a })
		local l = Ui.label({ Size = UDim2.fromScale(1, 1), Text = words, TextColor3 = color or GOLD, Parent = bb })
		Ui.pop(l)
		tween(a, 1, { CFrame = a.CFrame + V(0, 5.5, 0) })
		tween(l, 1, { TextTransparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end

	guard(fx)
	return fx
end
MiniShow.fx = newFx

-- Everything this kit made is gone after this; the kit itself only does harmless nothing from now on.
function MiniShow.clean(fx: any)
	if fx.dead then
		return
	end
	fx.dead = true
	for _, fn in fx.trash do
		pcall(fn)
	end
	table.clear(fx.trash)
	for p in fx.bits do
		bitsAlive -= 1
		givePart(p)
	end
	table.clear(fx.bits)
	fx.folder:Destroy()
	setMood(nil, 0.5)
	setVignette(nil, 0)
end

---------------------------------------------------------------------------
-- The stage: the camera, the bars and the other guis
---------------------------------------------------------------------------
type Stage = { restoreGuis: () -> (), fov: number, prompts: boolean, deadline: number, conns: { RBXScriptConnection }, shot: (() -> (CFrame?, number?))?, swoopUntil: number? }
local stage: Stage? = nil
local current: any = nil -- the scene on the stage
local skipFn: (() -> ())? = nil

local function humanoidOf(): Humanoid?
	local c = player.Character
	return c and c:FindFirstChildOfClass("Humanoid")
end

local function cameraBack(fov: number)
	pcall(function()
		RunService:UnbindFromRenderStep(STEP)
	end)
	local cam = workspace.CurrentCamera
	if cam then
		cam.CameraType = Enum.CameraType.Custom
		cam.FieldOfView = fov
		local h = humanoidOf()
		if h then
			cam.CameraSubject = h
		end
	end
end

-- the screen back to normal (the camera may still be on its way)
local function screenBack(st: Stage)
	for _, c in st.conns do
		c:Disconnect()
	end
	table.clear(st.conns)
	pcall(function()
		ContextActionService:UnbindAction(KEYS)
	end)
	shield.Visible = false
	corner.Visible = false
	gui.DisplayOrder = PLAY_ORDER
	for _, bar in bars do
		tween(bar, 0.35, { Size = UDim2.fromScale(1, 0) }, Enum.EasingStyle.Quint, Enum.EasingDirection.In)
	end
	tween(cover, 0.3, { BackgroundTransparency = 1 })
	ProximityPromptService.Enabled = st.prompts
	pcall(st.restoreGuis)
	pcall(Music.unduck)
	player:SetAttribute("InTitle", false)
end

local function dropScene()
	local s = current
	current = nil
	skipFn = nil
	if s then
		MiniShow.clean(s)
	end
end

-- seconds > 0: the camera flies back behind you first
local function closeStage(seconds: number)
	dropScene()
	local st = stage
	if not st then
		return
	end
	if not st.swoopUntil then
		local ok, err = pcall(screenBack, st)
		if not ok then
			warnOnce("screenBack", err)
		end
	end
	local h = humanoidOf()
	if seconds > 0 and not st.swoopUntil and h and h.Health > 0 and h.RootPart then
		local cam = workspace.CurrentCamera
		local from, fov0 = cam.CFrame, cam.FieldOfView
		local t0 = os.clock()
		-- a long way back is a cut, not a flight
		if (from.Position - (h.RootPart :: BasePart).Position).Magnitude < 260 then
			st.swoopUntil = t0 + seconds
			st.deadline = t0 + seconds + 1
			st.shot = function()
				local k = smooth(math.clamp((os.clock() - t0) / seconds, 0, 1))
				return from:Lerp(Title.gameplayCF(), k), fov0 + (st.fov - fov0) * k
			end
			return
		end
		cam.CFrame = Title.gameplayCF()
	end
	stage = nil
	cameraBack(st.fov)
end

function MiniShow.active(): boolean
	return current ~= nil
end

-- Ends whatever plays, at once. Safe to call at any time.
function MiniShow.stop(seconds: number?)
	closeStage(seconds or 0)
end

local function step()
	local st = stage
	if not st then
		pcall(function()
			RunService:UnbindFromRenderStep(STEP)
		end)
		return
	end
	local now = os.clock()
	if now > st.deadline or (st.swoopUntil and now >= st.swoopUntil) then
		if st.swoopUntil then
			stage = nil
			cameraBack(st.fov)
		else
			closeStage(0.4) -- the server went quiet
		end
		return
	end
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	if cam.CameraType ~= Enum.CameraType.Scriptable then
		cam.CameraType = Enum.CameraType.Scriptable
	end
	if st.shot then
		local ok, cf, fov = pcall(st.shot)
		if ok and typeof(cf) == "CFrame" and cf.Position == cf.Position and cf.LookVector == cf.LookVector then
			cam.CFrame = cf
			cam.FieldOfView = math.clamp(fov or 60, 15, 110)
		elseif not ok then
			warnOnce("shot", cf)
			st.shot = nil
		end
	end
end

local function openStage(): boolean
	if stage and stage.swoopUntil then
		local fov = stage.fov
		stage = nil
		cameraBack(fov)
	end
	if stage then
		return true
	end
	local h = humanoidOf()
	local cam = workspace.CurrentCamera
	if not cam or not h or h.Health <= 0 or not player:GetAttribute("InMiniGame") or player:GetAttribute("InTitle") or player:GetAttribute("Arriving") then
		return false
	end
	pcall(Ui.closeWindows)
	local st: Stage = { restoreGuis = function() end, fov = 70, prompts = ProximityPromptService.Enabled, deadline = os.clock() + 12, conns = {}, shot = nil, swoopUntil = nil }
	stage = st
	player:SetAttribute("InTitle", true)
	local ok, restore = pcall(Title.hideGuis, gui)
	if ok then
		st.restoreGuis = restore
	else
		warnOnce("hideGuis", restore)
	end
	ProximityPromptService.Enabled = false
	pcall(Music.duck, 0.55, 14)
	gui.DisplayOrder = SCENE_ORDER
	shield.Visible = true
	for _, bar in bars do
		tween(bar, 0.35, { Size = UDim2.fromScale(1, 0.085) }, Enum.EasingStyle.Quint)
	end
	local function gone()
		closeStage(0)
	end
	table.insert(st.conns, h.Died:Connect(gone))
	table.insert(st.conns, player.CharacterRemoving:Connect(gone))
	for _, name in { "InMiniGame", "Arriving" } do
		table.insert(st.conns, player:GetAttributeChangedSignal(name):Connect(function()
			if not player:GetAttribute("InMiniGame") or player:GetAttribute("Arriving") then
				gone()
			end
		end))
	end
	RunService:BindToRenderStep(STEP, Enum.RenderPriority.Camera.Value + 1, step)
	-- should the render step itself ever be lost, this still gives the camera back
	task.spawn(function()
		while stage == st do
			task.wait(1)
			if stage == st and os.clock() > st.deadline + 1 then
				closeStage(0)
			end
		end
	end)
	return true
end

---------------------------------------------------------------------------
-- s: the cutscene context
---------------------------------------------------------------------------
local EASE = {
	linear = function(k: number)
		return k
	end,
	["in"] = function(k: number)
		return k * k
	end,
	out = function(k: number)
		return 1 - (1 - k) ^ 2
	end,
	inout = smooth,
	snap = function(k: number)
		return 1 - (1 - k) ^ 4
	end,
}

local function along(path: { any }, k: number): Vector3
	local n = #path
	local x = math.clamp(k, 0, 1) * (n - 1)
	local i = math.clamp(math.floor(x) + 1, 1, math.max(n - 1, 1))
	local t = x - (i - 1)
	local function p(j: number): Vector3
		return point(path[math.clamp(j, 1, n)]) or Vector3.zero
	end
	local a, b, c, d = p(i - 1), p(i), p(i + 1), p(i + 2)
	return ((b * 2) + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t * t * t) / 2
end

local function newScene(id: string, info: any, seconds: number): any
	local s: any = newFx(id, true)
	s.info = info
	s.skipped = false
	s.endsAt = os.clock() + seconds
	s.seconds = seconds
	s.screen = text
	local st = stage :: Stage

	s.players = {}
	for _, userId in info.players or {} do
		local p = type(userId) == "number" and Players:GetPlayerByUserId(userId)
		local char = p and p.Character
		local root = char and char:FindFirstChild("HumanoidRootPart")
		if p and char and root then
			local one = { player = p, char = char, root = root, name = p.DisplayName }
			table.insert(s.players, one)
			if p == player then
				s.me = one
			end
		end
	end

	local function live(): boolean
		return not s.dead and not s.skipped and os.clock() < s.endsAt
	end
	s.live = live
	function s.left(): number
		return if s.dead or s.skipped then 0 else math.max(0, s.endsAt - os.clock())
	end
	function s.beat(secs: number?): boolean
		local untilT = os.clock() + (secs or 0)
		while live() and os.clock() < untilT do
			RunService.Heartbeat:Wait()
		end
		return live()
	end

	local mid = s.zone.arena.Position + V(0, 6, 0)
	local function shoot(secs: number, o: any, where: (number) -> Vector3)
		local t0 = os.clock()
		local ease = if type(o.ease) == "function" then o.ease else EASE[o.ease or "inout"] or smooth
		if s.dead then
			return
		end
		st.shot = function()
			local k = math.clamp((os.clock() - t0) / math.max(secs, 0.01), 0, 1)
			local e = ease(k)
			local eye = where(if s.calm then 0.6 + (e - 0.5) * 0.3 else e)
			local look = if type(o.look) == "function" then point(o.look(k)) else point(o.look)
			look = look or mid
			local to = point(o.lookTo)
			if to then
				look = (look :: Vector3):Lerp(to, e)
			end
			if ((look :: Vector3) - eye).Magnitude < 0.05 then
				look = eye + V(0, 0, -1)
			end
			local cf = CFrame.lookAt(eye, look :: Vector3)
			if not s.calm and (o.roll or o.rollTo) then
				local r0 = o.roll or 0
				cf *= CFrame.Angles(0, 0, math.rad(r0 + ((o.rollTo or r0) - r0) * e))
			end
			local f0 = o.fov or 60
			return cf, f0 + ((o.fovTo or f0) - f0) * (if s.calm then 0.5 else e)
		end
	end
	function s.cam(secs: number, o: any)
		local path = o.path
		if path and #path >= 2 then
			shoot(secs, o, function(e)
				return along(path, e)
			end)
		else
			shoot(secs, o, function(e)
				local a = point(o.from) or mid + V(0, 30, 50)
				return a:Lerp(point(o.to) or a, e)
			end)
		end
	end
	-- a, b in degrees; 0 = the +z side (toward the plaza), 90 = the +x side
	function s.orbit(secs: number, o: any)
		local shotOpts = table.clone(o)
		shotOpts.ease = o.ease or "linear"
		shotOpts.look = o.look or function()
			return (point(o.at) or mid) + V(0, o.lift or 0, 0)
		end
		local a, b = o.a or 0, o.b or (o.a or 0) + 60
		shoot(secs, shotOpts, function(e)
			local at = point(o.at) or mid
			local r0, h0 = o.radius or 20, o.height or 8
			local r, h = r0 + ((o.radiusTo or r0) - r0) * e, h0 + ((o.heightTo or h0) - h0) * e
			local ang = math.rad(a + (b - a) * e)
			return at + s.zone.arena:VectorToWorldSpace(V(math.sin(ang) * r, h, math.cos(ang) * r))
		end)
	end

	local card: Instance? = nil
	-- hold = seconds until it fades away (nil = stays until the scene is over)
	function s.title(words: string, sub: string?, color: Color3?, hold: number?)
		if s.dead then
			return
		end
		if card then
			card:Destroy()
		end
		local tint = color or GOLD
		local holder = s.slam(words, 520, 128, 900, 112, tint, -2)
		card = holder
		if sub and sub ~= "" then
			local l = Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 6), Size = UDim2.fromOffset(780, 40), Text = sub, StrokeThickness = 4, ZIndex = 3, Parent = holder })
			l.Parent = holder
		end
		if hold then
			task.delay(hold, function()
				if card == holder and holder.Parent then
					card = nil
					s.fadeOut(holder, 0.25)
				end
			end)
		end
		s.sound("impact", 0.45)
		s.shake(0.35, 0.3)
	end
	local line: Instance? = nil
	function s.words(words: string, secs: number?, color: Color3?)
		if s.dead then
			return
		end
		if line then
			line:Destroy()
		end
		local l = Ui.label({ Name = "Words", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(520, 548), Size = UDim2.fromOffset(760, 46), Text = words, TextColor3 = color or WHITE, StrokeThickness = 4, Parent = text })
		line = l
		table.insert(s.trash, function()
			l:Destroy()
		end)
		Ui.pop(l)
		s.after(secs or 2, function()
			if line == l and l.Parent then
				line = nil
				tween(l, 0.25, { TextTransparency = 1 })
				local stroke = l:FindFirstChildOfClass("UIStroke")
				if stroke then
					tween(stroke, 0.25, { Transparency = 1 })
				end
			end
		end)
	end
	function s.black(amount: number, secs: number?)
		if not s.dead then
			tween(cover, secs or 0.3, { BackgroundTransparency = 1 - math.clamp(amount, 0, 1) }, Enum.EasingStyle.Sine)
		end
	end
	guard(s)
	return s
end

skipButton.Activated:Connect(function()
	if skipFn then
		skipFn()
	end
end)

-- Plays one scene. Does not yield. o = {
--   act = function(s, info)?      the scene itself; if it is missing or breaks, `default` plays
--   default = function(s, info)
--   seconds = number              the scene is cut here, whatever the act does
--   keep = number?                keep the last picture this long (another scene follows)
--   onSkip = function()?          shows the SKIP button; called when it is used
--   swoop = number?               seconds of the flight back to you
-- } Returns false when no scene can play now (you are dead, somebody else has the camera).
function MiniShow.scene(id: string, info: any, o: any): boolean
	dropScene()
	if not openStage() then
		return false
	end
	local seconds = math.clamp(o.seconds or 3, 0.3, 15)
	local st = stage :: Stage
	st.deadline = os.clock() + seconds + (o.keep or 0) + 1
	st.shot = nil
	local ok, s = pcall(newScene, id, info, seconds)
	if not ok then
		warnOnce("scene", s)
		closeStage(0)
		return false
	end
	current = s
	tween(cover, 0.3, { BackgroundTransparency = 1 })
	corner.Visible = o.onSkip ~= nil
	pcall(function()
		ContextActionService:UnbindAction(KEYS)
	end)
	if o.onSkip then
		skipFn = function()
			if current == s then
				s.skipped = true
				closeStage(0.4)
				o.onSkip()
			end
		end
		-- (movement keys are left alone: a key let go during the scene would stay "held")
		pcall(function()
			ContextActionService:BindActionAtPriority(KEYS, function(_, state)
				if state == Enum.UserInputState.Begin and skipFn then
					skipFn()
				end
				return Enum.ContextActionResult.Sink
			end, false, Enum.ContextActionPriority.High.Value + 1000, Enum.KeyCode.Return, Enum.KeyCode.Backspace, Enum.KeyCode.ButtonB)
		end)
	end
	-- something to look at until the act picks its first shot
	s.orbit(seconds, { radius = 60, radiusTo = 46, height = 26, a = 10, b = 40 })
	task.spawn(function()
		local fine, err = false, nil
		if o.act then
			fine, err = pcall(o.act, s, info)
			if not fine then
				warn("[MiniShow] " .. id .. " scene: " .. tostring(err))
			end
		end
		if not fine and s.live() and o.default then
			fine, err = pcall(o.default, s, info)
			if not fine then
				warnOnce("default scene", err)
			end
		end
		while s.live() do
			RunService.Heartbeat:Wait()
		end
		if current == s and not o.keep then
			closeStage(o.swoop or 0.45)
		end
	end)
	return true
end

return MiniShow
