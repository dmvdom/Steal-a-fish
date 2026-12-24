-- Impact feel, shared by every "big moment": manga impact frames, radial speed lines, camera
-- shake, FOV punch and hitstop. Everything is drawn in code, no uploaded pictures: the jagged
-- lines and ink splats are real triangles (wedge parts) inside a ViewportFrame, all white, and
-- ImageColor3 tints the whole layer. So a held frame only changes a few properties.
--
-- Comfort: with calm mode (or Roblox's Reduce Motion) on there is no shake, no freeze and no
-- strobing, only one soft flash. In normal mode at most 3 full-screen light/dark flips can
-- happen in any one second, whoever asks for them.
local RunService = game:GetService("RunService")
local GuiService = game:GetService("GuiService")
local Lighting = game:GetService("Lighting")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Look = require(ReplicatedStorage.Shared.Look)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)

local Impact = {}

local WHITE = Color3.new(1, 1, 1)
local PAPER = Color3.fromRGB(252, 247, 238) -- manga paper, a touch softer than pure white
local INK = Color3.fromRGB(14, 7, 18) -- black ink with a hint of the UI's plum

local LOW = Look.isLowEnd()

function Impact.calm(): boolean
	local state = Store.state
	local settings = state and state.settings
	if type(settings) == "table" and settings.calm == true then
		return true
	end
	local ok, reduced = pcall(function()
		return GuiService.ReducedMotionEnabled
	end)
	return ok and reduced == true
end

---------------------------------------------------------------------------
-- Ink shapes: flat white triangles in a ViewportFrame, 20 studs = the height of the frame
---------------------------------------------------------------------------
type Ink = { kind: string, vp: ViewportFrame, cam: Camera, parts: { BasePart }, groups: { { BasePart } } }

local INK_FOV = 20
local INK_TAN = math.tan(math.rad(INK_FOV / 2))
local INK_HEIGHT = 20
local FAR = 70 -- how far the lines reach, so they always leave the screen

local function flatPart(className: string, parent: Instance): BasePart
	local p = Instance.new(className) :: BasePart
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Material = Enum.Material.SmoothPlastic
	p.Color = WHITE
	p.Parent = parent
	return p
end

-- a filled triangle facing the camera, made of two wedges
local function triangle(parent: Instance, a: Vector3, b: Vector3, c: Vector3): { BasePart }
	local ab, ac, bc = b - a, c - a, c - b
	local abd, acd, bcd = ab:Dot(ab), ac:Dot(ac), bc:Dot(bc)
	-- the longest side has to be b-c
	if abd > acd and abd > bcd then
		c, a = a, c
	elseif acd > bcd and acd > abd then
		a, b = b, a
	end
	ab, ac, bc = b - a, c - a, c - b
	local right = ac:Cross(ab).Unit
	local up = bc:Cross(right).Unit
	local back = bc.Unit
	local height = math.abs(ab:Dot(up))
	local w1 = flatPart("WedgePart", parent)
	w1.Size = Vector3.new(0.05, height, math.abs(ab:Dot(back)))
	w1.CFrame = CFrame.fromMatrix((a + b) / 2, right, up, back)
	local w2 = flatPart("WedgePart", parent)
	w2.Size = Vector3.new(0.05, height, math.abs(ac:Dot(back)))
	w2.CFrame = CFrame.fromMatrix((a + c) / 2, -right, up, -back)
	return { w1, w2 }
end

local function disc(parent: Instance, x: number, y: number, radius: number): BasePart
	local p = flatPart("Part", parent) :: Part
	p.Shape = Enum.PartType.Cylinder
	p.Size = Vector3.new(0.05, radius * 2, radius * 2)
	p.CFrame = CFrame.new(x, y, 0) * CFrame.Angles(0, math.pi / 2, 0)
	return p
end

local function polar(angle: number, radius: number): Vector3
	return Vector3.new(math.cos(angle) * radius, math.sin(angle) * radius, 0)
end

local SHAPES: { [string]: (Instance) -> { { BasePart } } } = {}

-- radial manga lines: thin spikes whose tips stop short of the middle
SHAPES.lines = function(parent)
	local n = if LOW then 28 else 46
	local groups = {}
	for i = 1, n do
		local a = (i + (math.random() - 0.5) * 0.9) / n * math.pi * 2
		local half = math.rad(0.35 + math.random() ^ 2 * 2.3)
		local tip = 5.5 * (0.78 + math.random() * 0.7)
		table.insert(groups, triangle(parent, polar(a, tip), polar(a - half, FAR), polar(a + half, FAR)))
	end
	-- shuffled, so a lower density thins the lines out evenly
	for i = #groups, 2, -1 do
		local j = math.random(1, i)
		groups[i], groups[j] = groups[j], groups[i]
	end
	return groups
end

-- an ink splat: a blob with uneven spikes and a few stray drops
SHAPES.burst = function(parent)
	local groups = { { disc(parent, 0, 0, 4.3) } }
	local n = if LOW then 13 else 19
	for i = 1, n do
		local a = (i + (math.random() - 0.5) * 0.5) / n * math.pi * 2
		local reach = if i % 3 == 0 then 9.5 + math.random() * 3.5 elseif i % 3 == 1 then 6.8 + math.random() * 1.6 else 5.6 + math.random()
		local half = 0.2 + math.random() * 0.1
		table.insert(groups, triangle(parent, polar(a, reach), polar(a - half, 3.9), polar(a + half, 3.9)))
	end
	for _ = 1, if LOW then 6 else 12 do
		local p = polar(math.random() * math.pi * 2, 7.5 + math.random() * 6)
		table.insert(groups, { disc(parent, p.X, p.Y, 0.15 + math.random() ^ 2 * 0.7) })
	end
	return groups
end

-- a cartoon sunburst: wide even spokes from the middle to off the screen
SHAPES.rays = function(parent)
	local groups = {}
	for i = 1, 12 do
		local a = i / 12 * math.pi * 2
		local half = math.rad(if i % 2 == 0 then 7.5 else 4)
		table.insert(groups, triangle(parent, Vector3.zero, polar(a - half, FAR), polar(a + half, FAR)))
	end
	return groups
end

-- a spotlight cone from above the screen down to the middle
SHAPES.cone = function(parent)
	return {
		triangle(parent, Vector3.new(0, 17, 0), Vector3.new(-5.6, -5.4, 0), Vector3.new(5.6, -5.4, 0)),
		triangle(parent, Vector3.new(0, 17, 0), Vector3.new(-3.6, -5.4, 0), Vector3.new(3.6, -5.4, 0)),
	}
end

local pool: { [string]: { Ink } } = {}

local function buildInk(kind: string): Ink
	local vp = Instance.new("ViewportFrame")
	vp.Name = "Ink_" .. kind
	vp.BackgroundTransparency = 1
	vp.BorderSizePixel = 0
	vp.Size = UDim2.fromScale(1, 1)
	-- full white ambient and no lamp: a white part comes out exactly ImageColor3
	vp.Ambient = WHITE
	vp.LightColor = Color3.new(0, 0, 0)
	local cam = Instance.new("Camera")
	cam.FieldOfView = INK_FOV
	cam.Parent = vp
	vp.CurrentCamera = cam
	local groups = SHAPES[kind](vp)
	local parts = {}
	for _, g in groups do
		for _, p in g do
			table.insert(parts, p)
		end
	end
	return { kind = kind, vp = vp, cam = cam, parts = parts, groups = groups }
end

local function takeInk(kind: string): Ink
	local list = pool[kind]
	while list and #list > 0 do
		local ink = table.remove(list) :: Ink
		if ink.parts[1] and ink.parts[1].Parent == ink.vp then -- not destroyed along with an old parent
			return ink
		end
	end
	return buildInk(kind)
end

local function giveInk(ink: Ink)
	if not ink.parts[1] or ink.parts[1].Parent ~= ink.vp then
		return -- it was destroyed with its parent
	end
	local ok = pcall(function()
		ink.vp.Parent = nil
		ink.vp.ImageTransparency = 0
		ink.vp.Visible = true
		for _, p in ink.parts do
			p.Transparency = 0
		end
	end)
	if not ok then
		return
	end
	pool[ink.kind] = pool[ink.kind] or {}
	if #pool[ink.kind] < 3 then
		table.insert(pool[ink.kind], ink)
	else
		ink.vp:Destroy()
	end
end

-- share of the shape that is visible (1 = all of it)
local function setDensity(ink: Ink, share: number)
	local keep = math.max(1, math.floor(#ink.groups * math.clamp(share, 0, 1) + 0.5))
	for i, g in ink.groups do
		for _, p in g do
			p.Transparency = if i <= keep then 0 else 1
		end
	end
end

-- point the ink camera so the shape's middle sits at (fx, fy) of the frame, scaled and rolled
local function aim(ink: Ink, fx: number, fy: number, zoom: number, roll: number)
	local size = ink.vp.AbsoluteSize
	local aspect = if size.Y > 1 then size.X / size.Y else 16 / 9
	local h = INK_HEIGHT / math.max(zoom, 0.01)
	ink.cam.CFrame = CFrame.Angles(0, 0, roll) * CFrame.new(-(fx - 0.5) * h * aspect, (fy - 0.5) * h, h / 2 / INK_TAN)
end

local function fractions(root: GuiObject, center: UDim2?): (number, number)
	if not center then
		return 0.5, 0.5
	end
	local size = root.AbsoluteSize
	return center.X.Scale + center.X.Offset / math.max(size.X, 1), center.Y.Scale + center.Y.Offset / math.max(size.Y, 1)
end

-- have one of each shape ready, so the first egg does not hitch
task.delay(4, function()
	for _, kind in { "lines", "burst", "rays", "cone" } do
		if not pool[kind] then
			giveInk(buildInk(kind))
			task.wait(0.2)
		end
	end
end)

-- A tinted ink shape ("lines" | "burst" | "rays" | "cone") filling `parent`.
-- Returns a small handle: aim(zoom, roll), the ViewportFrame, and release().
function Impact.shape(parent: GuiObject, kind: string, opts: { color: Color3?, transparency: number?, center: UDim2?, zIndex: number?, zoom: number?, roll: number? }?)
	local o = opts or {} :: any
	local ink = takeInk(kind)
	ink.vp.ImageColor3 = o.color or WHITE
	ink.vp.ImageTransparency = o.transparency or 0
	ink.vp.ZIndex = o.zIndex or parent.ZIndex
	ink.vp.Parent = parent
	local handle = { frame = ink.vp }
	local released = false
	function handle.aim(zoom: number, roll: number)
		if not released then
			local fx, fy = fractions(parent, o.center)
			aim(ink, fx, fy, zoom, roll)
		end
	end
	function handle.release()
		if not released then
			released = true
			giveInk(ink)
		end
	end
	handle.aim(o.zoom or 1, o.roll or 0)
	return handle
end

---------------------------------------------------------------------------
-- Speed lines
---------------------------------------------------------------------------
-- density: 1 = all lines, 0.5 = half (a number above 4 is read as a line count).
-- inner: where the lines start, as a share of half the frame's height (default 0.6).
-- Also returns a second function, change(inner, transparency, color), to push them harder.
function Impact.speedLines(parent: GuiObject, opts: { color: Color3?, center: UDim2?, density: number?, inner: number?, transparency: number?, zIndex: number? }): (() -> (), (number?, number?, Color3?) -> ())
	local ink = takeInk("lines")
	local calm = Impact.calm()
	local share = opts.density or 1
	if share > 4 then
		share /= #ink.groups
	end
	setDensity(ink, if calm then share * 0.5 else share)
	local inner = math.clamp(opts.inner or 0.6, 0.12, 1.6)
	local goal = math.clamp(opts.transparency or 0.35, 0, 1)
	if calm then
		goal = math.max(goal, 0.75)
	end
	local alpha = 1
	ink.vp.ImageColor3 = opts.color or WHITE
	ink.vp.ImageTransparency = 1
	ink.vp.ZIndex = opts.zIndex or math.max(parent.ZIndex, 1) + 1
	ink.vp.Parent = parent

	local stopping = false
	local conn: RBXScriptConnection
	local step = if LOW then 0.11 else 0.066
	local nextAt = 0
	local shownInner = inner
	conn = RunService.RenderStepped:Connect(function(dt)
		if ink.vp.Parent ~= parent or not parent:IsDescendantOf(game) then
			conn:Disconnect()
			giveInk(ink)
			return
		end
		local target = if stopping then 1 else goal
		alpha += (target - alpha) * (1 - math.exp(-dt * (if stopping then 16 else 11)))
		ink.vp.ImageTransparency = alpha
		if stopping and alpha > 0.97 then
			conn:Disconnect()
			giveInk(ink)
			return
		end
		shownInner += (inner - shownInner) * (1 - math.exp(-dt * 10))
		local now = os.clock()
		if now >= nextAt then
			nextAt = now + step
			local fx, fy = fractions(parent, opts.center)
			-- a new random roll every few frames is what makes hand-drawn lines "run"
			local roll = if calm then now * 0.05 else math.random() * math.pi * 2
			local wobble = if calm then 1 else 0.94 + math.random() * 0.12
			aim(ink, fx, fy, shownInner / 0.6 * wobble, roll)
		end
	end)
	local function stop()
		stopping = true
	end
	local function change(newInner: number?, transparency: number?, color: Color3?)
		if newInner then
			inner = math.clamp(newInner, 0.12, 1.6)
		end
		if transparency then
			goal = math.clamp(if calm then math.max(transparency, 0.75) else transparency, 0, 1)
		end
		if color then
			ink.vp.ImageColor3 = color
		end
	end
	return stop, change
end

---------------------------------------------------------------------------
-- Impact frames
---------------------------------------------------------------------------
-- The flash limiter: every full-screen background change counts, 3 in any second at most.
local flips: { number } = {}
local function flipsLeft(): number
	local now = os.clock()
	while flips[1] and now - flips[1] > 1.05 do
		table.remove(flips, 1)
	end
	return 3 - #flips
end
local function useFlip(): boolean
	if flipsLeft() <= 0 then
		return false
	end
	table.insert(flips, os.clock())
	return true
end

-- A flat white copy of whatever a ViewportFrame shows (tint it with ImageColor3). Make it before
-- the big moment and pass it as `silhouette`, so nothing has to be cloned on the beat.
function Impact.silhouette(source: ViewportFrame): ViewportFrame
	local vp = Instance.new("ViewportFrame")
	vp.Name = "Silhouette"
	vp.BackgroundTransparency = 1
	vp.BorderSizePixel = 0
	vp.AnchorPoint = Vector2.new(0.5, 0.5)
	vp.Ambient = WHITE
	vp.LightColor = Color3.new(0, 0, 0)
	for _, child in source:GetChildren() do
		if child:IsA("Model") or child:IsA("BasePart") then
			local copy = child:Clone()
			if copy then
				copy.Parent = vp
			end
		end
	end
	for _, d in vp:GetDescendants() do
		if d:IsA("BasePart") then
			if d.Transparency < 0.9 then
				d.Transparency = 0
				d.Color = WHITE
				d.Material = Enum.Material.SmoothPlastic
				d.Reflectance = 0
				if d:IsA("MeshPart") then
					pcall(function()
						(d :: any).TextureID = ""
					end)
				end
			end
		elseif d:IsA("SurfaceAppearance") or d:IsA("Decal") or d:IsA("ParticleEmitter") or d:IsA("Light") then
			d:Destroy()
		end
	end
	local cam = Instance.new("Camera")
	if source.CurrentCamera then
		cam.CFrame = source.CurrentCamera.CFrame
		cam.FieldOfView = source.CurrentCamera.FieldOfView
	end
	cam.Parent = vp
	vp.CurrentCamera = cam
	return vp
end

type FrameOpts = {
	color: Color3,
	count: number?,
	center: UDim2?,
	viewport: ViewportFrame?, -- what to show as the silhouette
	strength: number?,
	silhouette: ViewportFrame?, -- one made earlier with Impact.silhouette (viewport still gives the place)
	text: string?, -- a big hand-lettered sound word
	zIndex: number?,
	cancelled: (() -> boolean)?, -- checked every frame, true = stop at once
	onCover: (() -> ())?, -- the screen is fully covered: swap what is underneath now
	onSmear: (() -> ())?, -- the last frame starts to tear away: start the reveal
}

local function once(cb: (() -> ())?): () -> ()
	local done = false
	return function()
		if cb and not done then
			done = true
			local ok, err = pcall(cb)
			if not ok then
				warn("[Impact] callback failed: " .. tostring(err))
			end
		end
	end
end

-- calm mode: one gentle swell of colour that hides the swap, nothing else
local function softFlash(parent: GuiObject, opts: FrameOpts, onCover: () -> (), onSmear: () -> ())
	local f = Ui.new("Frame", {
		Name = "SoftFlash",
		BackgroundColor3 = opts.color:Lerp(WHITE, 0.45),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Size = UDim2.fromScale(1, 1),
		ZIndex = opts.zIndex or 60,
		Parent = parent,
	})
	TweenService:Create(f, TweenInfo.new(0.22, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { BackgroundTransparency = 0.08 }):Play()
	Debris:AddItem(f, 1.2)
	local untilT = os.clock() + 0.24
	while os.clock() < untilT do
		RunService.Heartbeat:Wait()
		if opts.cancelled and opts.cancelled() then
			f:Destroy()
			return
		end
	end
	onCover()
	onSmear()
	TweenService:Create(f, TweenInfo.new(0.6, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { BackgroundTransparency = 1 }):Play()
end

-- which look each held frame has. Repeats of the same background are free (no light/dark flip).
local PLANS = {
	{ "white" },
	{ "white", "color" },
	{ "white", "black", "color" },
	{ "white", "white", "black", "color" },
	{ "white", "white", "black", "color", "color" },
}
local HOLDS = { 0.075, 0.055, 0.065, 0.075, 0.085 }

-- Plays the held frames, then tears the last one open. Yields until the screen is clear again.
function Impact.frames(parent: GuiObject, opts: FrameOpts)
	local onCover, onSmear = once(opts.onCover), once(opts.onSmear)
	local function cancelled(): boolean
		return opts.cancelled ~= nil and opts.cancelled() == true
	end
	local function dropSilhouette()
		if opts.silhouette then
			opts.silhouette:Destroy() -- it was made for this moment only
		end
	end
	if not parent or not parent:IsDescendantOf(game) then
		dropSilhouette()
		onCover()
		onSmear()
		return
	end
	local plan = PLANS[math.clamp(math.floor(opts.count or 3), 1, #PLANS)]
	if Impact.calm() or flipsLeft() < 1 then
		dropSilhouette()
		softFlash(parent, opts, onCover, onSmear)
		return
	end

	local color = opts.color
	local strength = math.clamp(opts.strength or 1, 0.4, 2)
	local z = opts.zIndex or 60
	local root = Ui.new("Frame", {
		Name = "ImpactFrames",
		BackgroundColor3 = PAPER,
		BorderSizePixel = 0,
		Size = UDim2.fromScale(1, 1),
		ClipsDescendants = true,
		ZIndex = z,
		Parent = parent,
	})
	local lines, burst: any = nil, nil
	local ownSil: ViewportFrame? = nil

	local ok, err = pcall(function()
		lines = takeInk("lines")
		burst = takeInk("burst")
		lines.vp.ZIndex = z + 1
		burst.vp.ZIndex = z + 2
		lines.vp.Parent = root
		burst.vp.Parent = root
		local fx, fy = fractions(root, opts.center)

		-- the silhouette sits exactly over the viewport it copies
		local sil = opts.silhouette
		if not sil and opts.viewport then
			sil = Impact.silhouette(opts.viewport)
		end
		ownSil = sil
		local silPos, silFov = Vector2.new(fx, fy), 40
		local silCam = sil and sil.CurrentCamera
		if sil then
			local src = opts.viewport
			if src and src.AbsoluteSize.X > 0 and root.AbsoluteSize.X > 0 then
				local mid = src.AbsolutePosition + src.AbsoluteSize / 2 - root.AbsolutePosition
				silPos = mid / root.AbsoluteSize
				sil.Size = UDim2.fromScale(src.AbsoluteSize.X / root.AbsoluteSize.X, src.AbsoluteSize.Y / root.AbsoluteSize.Y)
				if silCam and src.CurrentCamera then
					silCam.CFrame = src.CurrentCamera.CFrame
					silCam.FieldOfView = src.CurrentCamera.FieldOfView
				end
				if not opts.center then
					fx, fy = silPos.X, silPos.Y
				end
			else
				sil.Size = UDim2.fromScale(1, 1)
			end
			silFov = if silCam then silCam.FieldOfView else 40
			sil.ZIndex = z + 3
			sil.Parent = root
		end
		local function poseSil(dx: number, dy: number, scale: number, rot: number)
			if sil and silCam then
				sil.Position = UDim2.fromScale(silPos.X + dx, silPos.Y + dy)
				sil.Rotation = rot
				-- grow it with the camera, not the frame, so the frame never gets huge
				silCam.FieldOfView = math.clamp(math.deg(2 * math.atan(math.tan(math.rad(silFov / 2)) / scale)), 4, 110)
			end
		end

		local word: TextLabel? = nil
		if opts.text then
			word = Ui.label({
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(math.clamp(fx + 0.27, 0.2, 0.78), math.clamp(fy - 0.27, 0.16, 0.8)),
				Size = UDim2.fromScale(0.4, 0.24),
				Text = opts.text,
				StrokeThickness = 5,
				ZIndex = z + 4,
				Parent = root,
			})
		end

		local seen: string? = nil
		local paint = plan[1]
		for i, wanted in plan do
			-- a new background is a flip: if the limit is used up, keep the one that is showing
			if wanted ~= seen and (seen == nil or flipsLeft() > 0) then
				useFlip()
				paint = wanted
			end
			seen = paint
			if paint == "white" then
				root.BackgroundColor3 = PAPER
				lines.vp.ImageColor3 = INK
				burst.vp.ImageColor3 = PAPER
				if sil then
					sil.ImageColor3 = INK
				end
			elseif paint == "black" then
				root.BackgroundColor3 = INK
				lines.vp.ImageColor3 = color
				burst.vp.ImageColor3 = color
				if sil then
					sil.ImageColor3 = PAPER
				end
			else
				root.BackgroundColor3 = color
				lines.vp.ImageColor3 = color:Lerp(WHITE, 0.75)
				burst.vp.ImageColor3 = INK
				if sil then
					sil.ImageColor3 = color:Lerp(WHITE, 0.85)
				end
			end
			if word then
				local dark = paint == "white"
				word.TextColor3 = if dark then INK else PAPER
				local stroke = word:FindFirstChildOfClass("UIStroke")
				if stroke then
					stroke.Color = if dark then PAPER else INK
				end
				word.Rotation = -12 + (i % 2) * 7
			end
			-- every frame is a new drawing: turned, shifted and jumped in size
			local side = if i % 2 == 0 then 1 else -1
			local dx, dy = side * 0.012 * strength, (math.random() - 0.5) * 0.03 * strength
			local grow = 1 + (i - 1) * 0.13 * strength
			aim(lines, fx + dx, fy + dy, (if i % 2 == 0 then 0.8 else 1.05) * grow, math.random() * math.pi * 2)
			aim(burst, fx + dx, fy + dy, (if paint == "color" then 0.98 else 0.8) * grow, math.random() * math.pi * 2)
			poseSil(dx, dy, grow, side * (2 + i) * strength)

			local untilT = os.clock() + HOLDS[math.min(i, #HOLDS)] * math.clamp(strength, 0.8, 1.3)
			repeat
				RunService.Heartbeat:Wait()
				if cancelled() then
					return
				end
			until os.clock() >= untilT
			if i == 1 then
				onCover() -- the first frame is really on the screen by now
			end
		end

		-- the smear: everything rushes at the viewer and tears open
		onSmear()
		local t0 = os.clock()
		local roll = math.random() * math.pi * 2
		local dur = 0.16
		while true do
			local k = (os.clock() - t0) / dur
			if k >= 1 or cancelled() then
				break
			end
			local e = k * k
			root.BackgroundTransparency = k
			lines.vp.ImageTransparency = e
			burst.vp.ImageTransparency = e
			aim(lines, fx, fy, 1.2 + e * 2.4, roll + k * 0.12)
			aim(burst, fx, fy, 1.2 + e * 3.2, roll - k * 0.2)
			if sil then
				sil.ImageTransparency = e
			end
			poseSil(0, 0, 1.4 + e * 1.8, 0)
			if word then
				word.TextTransparency = k
				local stroke = word:FindFirstChildOfClass("UIStroke")
				if stroke then
					stroke.Transparency = k
				end
			end
			RunService.Heartbeat:Wait()
		end
	end)

	if lines then
		giveInk(lines)
	end
	if burst then
		giveInk(burst)
	end
	if ownSil then
		ownSil:Destroy()
	end
	root:Destroy()
	if not ok then
		warn("[Impact] frames failed: " .. tostring(err))
	end
	if not cancelled() then
		onCover()
		onSmear()
	end
end

---------------------------------------------------------------------------
-- Camera feel: shake, FOV punch, held camera
-- The offset is added after the camera scripts have run and taken off again at the start of the
-- next frame, so it never piles up, and it works on any camera: walking, sitting in a boat, etc.
---------------------------------------------------------------------------
local BIND_UNDO, BIND_APPLY = "ImpactCameraUndo", "ImpactCameraApply"
local shakes: { { mag: number, t0: number, dur: number } } = {}
local kick: { delta: number, t0: number, dur: number }? = nil
local holdUntil = 0
local holdCF: CFrame? = nil
local bound = false
local shownCam: Camera? = nil
local shownCF: CFrame? = nil
local plainCF = CFrame.identity
local shownFov: number? = nil
local plainFov = 70

local function undoCamera()
	local cam = shownCam
	if cam then
		-- only take it off if nobody else has moved the camera since
		if shownCF and cam.CFrame:FuzzyEq(shownCF, 1e-4) then
			cam.CFrame = plainCF
		end
		if shownFov and math.abs(cam.FieldOfView - shownFov) < 0.01 then
			cam.FieldOfView = plainFov
		end
	end
	shownCam, shownCF, shownFov = nil, nil, nil
end

local function unbindCamera()
	if bound then
		bound = false
		RunService:UnbindFromRenderStep(BIND_UNDO)
		RunService:UnbindFromRenderStep(BIND_APPLY)
	end
end

local function applyCamera()
	local cam = workspace.CurrentCamera
	local now = os.clock()
	local holding = holdCF ~= nil and now < holdUntil
	if not holding then
		holdCF = nil
	end
	for i = #shakes, 1, -1 do
		if now - shakes[i].t0 >= shakes[i].dur then
			table.remove(shakes, i)
		end
	end
	if kick and now - kick.t0 >= kick.dur then
		kick = nil
	end
	if not holding and #shakes == 0 and not kick then
		unbindCamera()
		return
	end
	if not cam then
		return
	end
	shownCam = cam
	if holding or #shakes > 0 then
		local m = 0
		for _, s in shakes do
			local left = 1 - (now - s.t0) / s.dur
			m = math.max(m, s.mag * left * left) -- the strongest one wins, they do not stack up
		end
		plainCF = cam.CFrame
		local cf = if holding then holdCF :: CFrame else plainCF
		if m > 0 then
			-- smooth noise at a high speed: a rattle, not single-frame jumps
			local x = math.noise(now * 21, 0.3) * m
			local y = math.noise(4.7, now * 23) * m
			local r = math.noise(now * 17, 9.1) * math.rad(math.min(m * 1.3, 5))
			cf = cf * CFrame.new(x, y, 0) * CFrame.Angles(0, 0, r)
		end
		cam.CFrame = cf
		shownCF = cam.CFrame
	end
	if kick then
		local k = math.clamp((now - kick.t0) / kick.dur, 0, 1)
		-- out fast, back slowly
		local amount = if k < 0.12 then k / 0.12 else (1 - (k - 0.12) / 0.88) ^ 2
		plainFov = cam.FieldOfView
		cam.FieldOfView = math.clamp(plainFov + kick.delta * amount, 10, 115)
		shownFov = cam.FieldOfView
	end
end

local function bindCamera()
	if not bound then
		bound = true
		RunService:BindToRenderStep(BIND_UNDO, Enum.RenderPriority.First.Value, undoCamera)
		RunService:BindToRenderStep(BIND_APPLY, Enum.RenderPriority.Last.Value, applyCamera)
	end
end

-- magnitude 0.5 = a bump, 1 = a good hit, 2+ = a boss landing
function Impact.shake(magnitude: number, duration: number)
	if Impact.calm() or not (magnitude > 0) or not (duration > 0) then
		return
	end
	if #shakes >= 8 then
		table.remove(shakes, 1)
	end
	table.insert(shakes, { mag = math.min(magnitude, 5), t0 = os.clock(), dur = math.min(duration, 6) })
	bindCamera()
end

-- delta > 0 widens the view (speed), < 0 punches in
function Impact.fovKick(delta: number, duration: number)
	if Impact.calm() or delta ~= delta or not (duration > 0) then
		return
	end
	kick = { delta = math.clamp(delta, -40, 40), t0 = os.clock(), dur = math.min(duration, 6) }
	bindCamera()
end

-- A short "freeze" for hits in the world: the camera holds still and the picture goes stark for a
-- moment (plus a thin bright frame around `gui` if you pass one). Yields for `seconds`.
function Impact.hitstop(gui: ScreenGui?, seconds: number)
	local secs = math.clamp(if seconds == seconds then seconds else 0, 0, 0.2)
	if secs <= 0 then
		return
	end
	if Impact.calm() then
		task.wait(secs)
		return
	end
	local cam = workspace.CurrentCamera
	if cam and holdCF == nil then
		holdCF = if shownCF then shownCF else cam.CFrame
		holdUntil = os.clock() + secs
		bindCamera()
	end
	local grade = Instance.new("ColorCorrectionEffect")
	grade.Name = "ImpactHitstop"
	grade.Contrast = 0.35
	grade.Saturation = -0.45
	grade.Parent = Lighting
	local edge: Frame? = nil
	if gui and gui.Parent then
		edge = Ui.new("Frame", { Name = "HitstopEdge", BackgroundTransparency = 1, Size = UDim2.new(1, -12, 1, -12), Position = UDim2.fromOffset(6, 6), ZIndex = 50, Parent = gui })
		Ui.new("UIStroke", { Thickness = 12, Color = PAPER, Transparency = 0.25, Parent = edge })
	end
	task.wait(secs)
	if edge then
		edge:Destroy()
	end
	TweenService:Create(grade, TweenInfo.new(0.15), { Contrast = 0, Saturation = 0 }):Play()
	Debris:AddItem(grade, 0.25)
end

return Impact
