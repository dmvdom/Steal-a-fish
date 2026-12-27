-- Opening a gift chest (mini-games, Daily Chest, Daily Spin): it drops in and lands hard, hops and
-- rattles while light leaks out from under the lid, the lock flies off, then ink impact frames cover the
-- screen and the lid is thrown open in a fountain of coins with the prize rising out of it.
-- Better chests rattle longer and get more frames. A tap during the build-up skips to the opening.
-- It is all in one ViewportFrame over the game; the character is never moved or frozen.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local ClamBuilder = require(Shared.ClamBuilder)
local Look = require(Shared.Look)
local Effects = require(script.Parent.Effects)
local Impact = require(script.Parent.Impact)
local Sfx = require(script.Parent.Sfx)
local Ui = require(script.Parent.Ui)

local ChestShow = {}

local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.new(0, 0, 0)
local M = Enum.Material
local LOW = Look.isLowEnd()

local STYLE = {
	Bronze = { wood = rgb(150, 92, 50), metal = rgb(222, 142, 84), gem = rgb(255, 176, 90), hops = 2, frames = 2, coins = 16, rays = 10, confetti = 25, label = "BRONZE CHEST", word = "POP!", open = "reward" },
	Silver = { wood = rgb(66, 92, 140), metal = rgb(222, 232, 246), gem = rgb(90, 205, 255), hops = 3, frames = 3, coins = 26, rays = 14, confetti = 45, label = "SILVER CHEST", word = "CRACK!", open = "bigReward" },
	Gold = { wood = rgb(176, 44, 66), metal = rgb(255, 200, 60), gem = rgb(255, 80, 150), hops = 4, frames = 4, coins = 40, rays = 18, confetti = 80, label = "GOLD CHEST", word = "BOOM!", open = "jackpot" },
}

local W, H, D, ARCH = 4.4, 2.1, 2.9, 1.25 -- chest: width, body height, depth, height of the round lid
local HINGE = CFrame.new(0, H, D / 2) -- back top edge; the front faces -Z

type Bit = { part: BasePart, rel: CFrame }
type Fly = { part: BasePart, pos: Vector3, vel: Vector3, rot: CFrame, spin: CFrame, life: number }

---------------------------------------------------------------------------
-- the chest
---------------------------------------------------------------------------
local function build(parent: Instance, style): ({ Bit }, { Bit }, { Bit })
	local body: { Bit }, lid: { Bit }, lock: { Bit } = {}, {}, {}
	local function add(list: { Bit }, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material?, shape: Enum.PartType?)
		local p = Instance.new("Part")
		p.Anchored = true
		p.CanCollide = false
		p.Size = size
		p.Color = color
		p.Material = mat or M.SmoothPlastic
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		if shape then
			p.Shape = shape
		end
		p.Parent = parent
		table.insert(list, { part = p, rel = if list == body then cf else HINGE:Inverse() * cf })
	end
	local wood, metal = style.wood, style.metal
	local dark = wood:Lerp(BLACK, 0.45)
	local shine = metal:Lerp(WHITE, 0.45)

	-- body: planks in three shades over a dark box, open at the top
	add(body, Vector3.new(W - 0.2, 0.3, D - 0.2), CFrame.new(0, 0.15, 0), dark)
	for i = 0, 2 do
		local y, shade = 0.36 + i * 0.68, wood:Lerp(if i == 1 then WHITE else BLACK, 0.06 + i * 0.03)
		for _, s in { -1, 1 } do
			add(body, Vector3.new(W, 0.62, 0.3), CFrame.new(0, y, s * (D / 2 - 0.15)), shade)
			add(body, Vector3.new(0.3, 0.62, D - 0.3), CFrame.new(s * (W / 2 - 0.15), y, 0), shade)
		end
	end
	for _, s in { -1, 1 } do
		add(body, Vector3.new(W - 0.1, H, 0.16), CFrame.new(0, H / 2, s * (D / 2 - 0.2)), dark)
		add(body, Vector3.new(0.16, H, D - 0.1), CFrame.new(s * (W / 2 - 0.2), H / 2, 0), dark)
	end
	-- metal: feet, rims, two bands, corners, rivets, side rings
	add(body, Vector3.new(W + 0.16, 0.28, D + 0.16), CFrame.new(0, 0.14, 0), metal)
	for _, s in { -1, 1 } do
		add(body, Vector3.new(W + 0.14, 0.24, 0.36), CFrame.new(0, H - 0.12, s * (D / 2 - 0.1)), metal)
		add(body, Vector3.new(0.36, 0.24, D + 0.14), CFrame.new(s * (W / 2 - 0.1), H - 0.12, 0), metal)
		add(body, Vector3.new(0.5, 0.35, 0.35), CFrame.new(s * 1.15, H / 2, -D / 2 - 0.02) * CFrame.Angles(0, 0, math.rad(45)), style.gem, M.Neon)
		add(body, Vector3.new(0.4, H + 0.02, D + 0.1), CFrame.new(s * (W / 2 - 0.1), H / 2, 0), metal)
		for _, y in { 0.5, 1.05, 1.6 } do
			add(body, Vector3.one * 0.2, CFrame.new(s * (W / 2 - 0.1), y, -D / 2 - 0.06), shine, nil, Enum.PartType.Ball)
		end
		for _, z in { -1, 1 } do
			add(body, Vector3.new(0.55, 0.4, 0.55), CFrame.new(s * (W / 2 - 0.1), -0.05, z * (D / 2 - 0.1)), metal:Lerp(BLACK, 0.2))
		end
	end
	-- the light inside and a heap of treasure on it
	add(body, Vector3.new(W - 0.5, 0.1, D - 0.5), CFrame.new(0, H - 0.35, 0), metal:Lerp(rgb(255, 246, 200), 0.7), M.Neon)
	local rng = Random.new(7)
	for i = 1, 22 do
		local x, z = rng:NextNumber(-1.6, 1.6), rng:NextNumber(-0.95, 0.95)
		local y = H - 0.3 + 0.34 * (1 - math.abs(x) / 2)
		add(body, Vector3.new(0.12, 0.5, 0.5), CFrame.new(x, y, z) * CFrame.Angles(rng:NextNumber(0, 6), rng:NextNumber(0, 6), 1.3), if i % 6 == 0 then style.gem else rgb(255, 204, 60), nil, Enum.PartType.Cylinder)
	end

	-- lid: six slabs round an arch, with the same bands over it and closed ends
	local N = 6
	local function rim(k: number, grow: number): Vector3
		local a = math.pi * k / N
		return Vector3.new(0, H + math.sin(a) * (ARCH + grow), math.cos(a) * (D / 2 + grow))
	end
	local function slab(k: number, x: number, w: number, thick: number, grow: number, color: Color3, mat: Enum.Material?)
		local a, b = rim(k, grow), rim(k + 1, grow)
		local mid = (a + b) / 2
		local up = (mid - Vector3.new(0, H, 0)).Unit
		add(lid, Vector3.new(w, thick, (a - b).Magnitude + 0.1), CFrame.lookAt(mid + Vector3.new(x, 0, 0), mid + Vector3.new(x, 0, 0) + (b - a), up), color, mat)
	end
	for k = 0, N - 1 do
		slab(k, 0, W, 0.22, -0.06, wood:Lerp(if k % 2 == 0 then BLACK else WHITE, 0.08))
		for _, x in { -W / 2 + 0.12, W / 2 - 0.12 } do
			slab(k, x, 0.42, 0.26, 0.05, metal)
		end
		slab(k, 0, 0.62, 0.24, 0.03, metal)
	end
	for _, s in { -1, 1 } do
		for i = 0, 2 do
			local y = (i + 0.5) * ARCH / 3
			local half = D / 2 * math.sqrt(math.max(0, 1 - ((i + 0.75) * 0.31) ^ 2))
			add(lid, Vector3.new(0.18, ARCH / 3, half * 2), CFrame.new(s * (W / 2 - 0.14), H + y, 0), dark)
		end
	end
	add(lid, Vector3.new(W + 0.16, 0.2, 0.3), CFrame.new(0, H + 0.1, -D / 2), metal)
	if style.frames >= 4 then -- the gold chest wears a little crown
		add(lid, Vector3.new(1.5, 0.25, 0.9), CFrame.new(0, H + ARCH + 0.2, 0), metal)
		for i = -1, 1 do
			add(lid, Vector3.new(0.34, 0.6 + (1 - math.abs(i)) * 0.3, 0.34), CFrame.new(i * 0.52, H + ARCH + 0.55, 0), metal)
			add(lid, Vector3.one * 0.32, CFrame.new(i * 0.52, H + ARCH + 0.95 + (1 - math.abs(i)) * 0.15, 0), style.gem, M.Neon, Enum.PartType.Ball)
		end
	end

	-- the lock, which flies off
	add(lock, Vector3.new(0.95, 1, 0.26), CFrame.new(0, H - 0.18, -D / 2 - 0.2), metal)
	add(lock, Vector3.new(0.7, 0.2, 0.2), CFrame.new(0, H + 0.42, -D / 2 - 0.2), shine)
	add(lock, Vector3.new(0.2, 0.34, 0.12), CFrame.new(0, H - 0.22, -D / 2 - 0.36), rgb(30, 18, 34))
	add(lock, Vector3.one * 0.28, CFrame.new(0, H, -D / 2 - 0.34), style.gem, M.Neon, Enum.PartType.Ball)
	return body, lid, lock
end

---------------------------------------------------------------------------
-- the show. gift = { tier, kind, text, where?, rarity?, variant?, world? }; yields until it is closed.
-- `quick`: more chests are waiting, so the build-up is shorter
---------------------------------------------------------------------------
function ChestShow.play(gui: ScreenGui, gift: any, tierColor: Color3, quick: boolean?)
	local style = STYLE[gift.tier] or STYLE.Bronze
	local alive, skip, opened = true, false, false

	local overlay = Ui.new("TextButton", { Name = "ChestReveal", Text = "", AutoButtonColor = false, Position = UDim2.fromOffset(0, -80), Size = UDim2.new(1, 0, 1, 80), BackgroundColor3 = rgb(8, 12, 32), BackgroundTransparency = 1, ZIndex = 40, Parent = gui }) -- 80: also behind the top bar
	overlay:SetAttribute("NoSfx", true)
	TweenService:Create(overlay, TweenInfo.new(0.3), { BackgroundTransparency = 0.14 }):Play()
	-- where the chest's mouth is: rays and glow stand behind it
	local stage = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0.56, 0), Size = UDim2.fromScale(0.7, 0.7), SizeConstraint = Enum.SizeConstraint.RelativeYY, BackgroundTransparency = 1, ZIndex = 41, Parent = overlay })
	local leak = Ui.glow(stage, tierColor, 42)
	local leakScale = Ui.new("UIScale", { Scale = 0.02, Parent = leak })
	leak.AnchorPoint, leak.Position = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)

	local vp = Ui.new("ViewportFrame", { Name = "Chest", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Ambient = rgb(170, 168, 190), LightColor = rgb(255, 246, 226), LightDirection = Vector3.new(0.5, -1, 0.9), ZIndex = 43, Parent = overlay })
	local cam = Instance.new("Camera")
	cam.FieldOfView = 40
	cam.Parent = vp
	vp.CurrentCamera = cam
	local world = Instance.new("Model")
	world.Parent = vp
	local body, lid, lock = build(world, style)

	-- numbers the loop draws from; `to` eases one of them
	local v: { [string]: number } = { y = 9, turn = 0.9, tilt = 0, open = 0, zoom = 1, rattle = 0, leak = 0.02, kick = 0 }
	local eases: { [string]: { from: number, to: number, t0: number, t: number, style: Enum.EasingStyle, dir: Enum.EasingDirection } } = {}
	local function to(key: string, goal: number, secs: number, easing: Enum.EasingStyle?, dir: Enum.EasingDirection?)
		eases[key] = { from = v[key], to = goal, t0 = os.clock(), t = secs, style = easing or Enum.EasingStyle.Quad, dir = dir or Enum.EasingDirection.Out }
	end
	local flying: { Fly } = {}
	local rng = Random.new()
	local function throw(part: BasePart, pos: Vector3, vel: Vector3, life: number)
		part.Anchored, part.CanCollide = true, false
		part.Parent = world
		table.insert(flying, { part = part, pos = pos, vel = vel, rot = CFrame.Angles(rng:NextNumber(0, 6), rng:NextNumber(0, 6), 0), spin = CFrame.Angles(rng:NextNumber(-9, 9), rng:NextNumber(-9, 9), rng:NextNumber(-9, 9)), life = life })
	end
	local egg: Model? = nil
	local eggY, eggScale = 1.4, 1

	local t0 = os.clock()
	local loop = RunService.PreRender:Connect(function(dt)
		local now = os.clock()
		for key, e in eases do
			local k = math.clamp((now - e.t0) / e.t, 0, 1)
			v[key] = e.from + (e.to - e.from) * TweenService:GetValue(k, e.style, e.dir)
			if k >= 1 then
				eases[key] = nil
			end
		end
		local s = now - t0
		-- the chest, shaking on its spot
		local r = v.rattle
		local root = CFrame.new(math.sin(s * 71) * 0.09 * r, v.y, 0) * CFrame.Angles(math.sin(s * 53) * 0.03 * r, v.turn + math.sin(s * 0.9) * 0.1, v.tilt + math.sin(s * 64) * 0.055 * r)
		for _, b in body do
			b.part.CFrame = root * b.rel
		end
		local flap = if opened then 0 else math.abs(math.sin(s * 34)) * 0.05 * r
		local top = root * HINGE * CFrame.Angles(math.rad(98) * v.open + flap, 0, 0)
		for _, b in lid do
			b.part.CFrame = top * b.rel
		end
		for _, b in lock do
			b.part.CFrame = root * HINGE * b.rel
		end
		leakScale.Scale = math.max(0.02, v.leak * (1 + 0.06 * math.sin(s * 9)))
		-- coins, dust and the lock
		for i = #flying, 1, -1 do
			local f = flying[i]
			f.life -= dt
			f.vel -= Vector3.new(0, 26 * dt, 0)
			f.pos += f.vel * dt
			f.rot *= CFrame.new():Lerp(f.spin, math.min(dt, 0.1))
			if f.life <= 0 or f.pos.Y < -5 then
				f.part:Destroy()
				table.remove(flying, i)
			else
				f.part.CFrame = CFrame.new(f.pos) * f.rot
			end
		end
		if egg and egg.Parent then
			egg:PivotTo(CFrame.new(0, eggY + math.sin(s * 2.2) * 0.12, -0.7) * CFrame.Angles(0, math.pi + s * 1.4, 0))
		end
		-- the camera: further back on a tall phone screen, with a kick on every hit
		local size = vp.AbsoluteSize
		local wide = if size.Y > 0 then size.X / size.Y else 1.6
		local back = 14.5 / v.zoom * math.max(1, 0.95 / math.max(wide, 0.3))
		local shake = if Impact.calm() then 0 else v.kick
		cam.CFrame = CFrame.lookAt(Vector3.new(0, 5.4, -back), Vector3.new(0, 2.9, 0)) * CFrame.new(math.sin(s * 47) * 0.35 * shake, math.cos(s * 59) * 0.35 * shake, 0) * CFrame.Angles(0, 0, math.sin(s * 41) * 0.03 * shake)
	end)
	overlay.Destroying:Once(function()
		alive = false
		loop:Disconnect()
	end)

	overlay.Activated:Connect(function()
		skip = true
	end)
	-- waits, but not when the player has tapped to skip
	local function hold(secs: number)
		local till = os.clock() + secs
		while alive and not skip and os.clock() < till do
			RunService.Heartbeat:Wait()
		end
	end
	local function hit(power: number, secs: number)
		v.kick = power
		to("kick", 0, secs, Enum.EasingStyle.Quad)
	end
	local function ring(thick: number, size: number, secs: number)
		local f = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.2, 0.2), BackgroundTransparency = 1, ZIndex = 42, Parent = stage })
		Ui.new("UICorner", { CornerRadius = UDim.new(1, 0), Parent = f })
		local line = Ui.new("UIStroke", { Thickness = thick, Color = tierColor:Lerp(WHITE, 0.5), Parent = f })
		local info = TweenInfo.new(secs, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
		TweenService:Create(f, info, { Size = UDim2.fromScale(size, size) }):Play()
		TweenService:Create(line, info, { Thickness = 0, Transparency = 1 }):Play()
		task.delay(secs, f.Destroy, f)
	end
	local function puff(count: number, color: Color3, speed: number)
		for i = 1, if LOW then count // 2 else count do
			local a = i / count * math.pi * 2
			local p = Instance.new("Part")
			p.Shape = Enum.PartType.Ball
			p.Size = Vector3.one * rng:NextNumber(0.25, 0.6)
			p.Color = color
			p.Material = M.SmoothPlastic
			throw(p, Vector3.new(math.cos(a) * 2, 0.1, math.sin(a) * 1.4), Vector3.new(math.cos(a) * speed, rng:NextNumber(3, 6), math.sin(a) * speed), 0.55)
		end
	end

	-----------------------------------------------------------------------
	-- 1. it drops in and lands hard
	-----------------------------------------------------------------------
	local title = Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.1, 40), Size = UDim2.new(0.8, 0, 0.085, 0), Text = style.label, TextColor3 = tierColor, StrokeThickness = 4, ZIndex = 45, Parent = overlay })
	Ui.pop(title)
	Sfx.play("whoosh", { volume = 0.6 })
	to("y", 0, 0.34, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	to("turn", 0, 0.5, Enum.EasingStyle.Back)
	hold(0.34)
	eases.y = nil
	v.y = 0
	Sfx.play("thud", { volume = 0.9 })
	hit(1.3, 0.35)
	ring(8, 1.3, 0.45)
	puff(14, rgb(214, 204, 196), 9)
	hold(0.38)

	-----------------------------------------------------------------------
	-- 2. something in there wants out: every hop is bigger and lets out more light
	-----------------------------------------------------------------------
	local stopLines, setLines = Impact.speedLines(overlay, { color = tierColor:Lerp(WHITE, 0.55), center = UDim2.fromScale(0.5, 0.56), density = 0.55, inner = 1.2, transparency = 1, zIndex = 42 })
	overlay.Destroying:Once(stopLines)
	local hops = if quick then 1 else style.hops
	for i = 1, hops do
		if skip then
			break
		end
		local k = i / hops
		v.rattle = 0.5 + k
		to("y", 0.35 + 0.55 * k, 0.12, Enum.EasingStyle.Quad)
		to("tilt", (if i % 2 == 0 then 1 else -1) * (0.05 + 0.08 * k), 0.12)
		to("open", 0.05 + 0.1 * k, 0.1)
		to("leak", 0.35 + 0.65 * k, 0.12)
		to("zoom", 1 + 0.13 * k, 0.25)
		setLines(0.92 - 0.35 * k, 1.2 - 0.25 * k)
		Sfx.play("bonk", { volume = 0.45 + 0.2 * k, pitch = 0.75 + 0.35 * k })
		hold(0.13)
		to("y", 0, 0.11, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		to("tilt", 0, 0.11)
		to("open", 0.02, 0.12)
		hold(0.11)
		hit(0.35 + 0.5 * k, 0.2)
		puff(6, rgb(214, 204, 196), 5 + 3 * k)
		to("leak", 0.2 + 0.3 * k, 0.2)
		v.rattle = 0.25 * k
		hold(0.26 - 0.1 * k)
	end

	-----------------------------------------------------------------------
	-- 3. the lock flies off and everything winds up
	-----------------------------------------------------------------------
	if not skip then
		Sfx.play("snip", { volume = 0.9 })
		for _, b in lock do
			throw(b.part, b.part.Position, Vector3.new(rng:NextNumber(-4, 4), rng:NextNumber(9, 13), -7), 1.2)
		end
		lock = {}
		hit(0.6, 0.2)
		Sfx.play("riser", { volume = 0.8, pitch = 1.5 })
		to("rattle", 2.2, 0.5)
		to("leak", 1.25, 0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		to("zoom", 1.32, 0.55, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		to("open", 0.1, 0.5)
		setLines(0.35, 0.8)
		hold(if quick then 0.35 else 0.55)
	end
	for _, b in lock do -- skipped: it is simply gone
		b.part:Destroy()
	end
	lock = {}

	-----------------------------------------------------------------------
	-- 4. impact frames, and out of the last one the lid is thrown open
	-----------------------------------------------------------------------
	local stopRays: (() -> ())? = nil
	local function burst()
		if opened or not alive then
			return
		end
		opened = true
		stopLines()
		v.rattle, v.y, v.tilt = 0, 0, 0
		eases.rattle, eases.y, eases.tilt = nil, nil, nil
		to("open", 1, 0.55, Enum.EasingStyle.Back)
		v.zoom = 1.4
		to("zoom", 1, 0.7, Enum.EasingStyle.Quint)
		v.leak = 1.9
		to("leak", 1.05, 0.8)
		hit(1.6, 0.6)
		TweenService:Create(title, TweenInfo.new(0.2), { TextTransparency = 1 }):Play() -- the prize goes there
		local edge = title:FindFirstChildOfClass("UIStroke")
		if edge then
			TweenService:Create(edge, TweenInfo.new(0.2), { Transparency = 1 }):Play()
		end
		stopRays = Effects.rays(stage, tierColor, style.rays)
		ring(18, 2.6, 0.7)
		task.delay(0.12, function()
			if alive then
				ring(10, 2, 0.7)
			end
		end)
		Effects.confetti(overlay, { tierColor, WHITE, style.gem, rgb(120, 230, 255) }, style.confetti)
		Sfx.play("boom", { volume = 0.7 })
		Sfx.play(style.open)
		-- a fountain of coins and gems, in two waves
		local function coins(n: number)
			for i = 1, if LOW then n // 2 else n do
				local p = Instance.new("Part")
				if i % 5 == 0 then
					p.Size = Vector3.one * 0.34
					p.Color, p.Material = style.gem, M.Neon
				else
					p.Shape = Enum.PartType.Cylinder
					p.Size = Vector3.new(0.12, 0.55, 0.55)
					p.Color, p.Material = rgb(255, 204, 60), M.SmoothPlastic
				end
				throw(p, Vector3.new(rng:NextNumber(-1.4, 1.4), H, rng:NextNumber(-0.8, 0.8)), Vector3.new(rng:NextNumber(-8, 8), rng:NextNumber(10, 19), rng:NextNumber(-6, 2)), 2.4)
			end
		end
		coins(style.coins)
		task.delay(0.22, function()
			if alive then
				coins(style.coins // 2)
			end
		end)

		-- the prize
		if gift.kind == "egg" then
			local ok, made = pcall(ClamBuilder.build, gift.rarity, gift.variant, 0.8, false, gift.world)
			if ok and made then
				for _, d in made:GetDescendants() do
					if d:IsA("BasePart") then
						d.Anchored = true
					end
				end
				local _, box = made:GetBoundingBox()
				eggScale = made:GetScale() * math.min(1.25, 2.7 / box.Y)
				made:ScaleTo(eggScale * 0.2)
				made:PivotTo(CFrame.new(0, eggY, -0.7))
				made.Parent = vp
				egg = made
				local rise = Instance.new("NumberValue")
				rise.Changed:Connect(function(k)
					if alive and made.Parent then
						eggY = 1.4 + 3.2 * k
						made:ScaleTo(eggScale * math.max(0.2, k))
					end
				end)
				TweenService:Create(rise, TweenInfo.new(0.75, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Value = 1 }):Play()
			end
		else
			local sprite = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.6), Size = UDim2.fromScale(0.05, 0.05), SizeConstraint = Enum.SizeConstraint.RelativeYY, Rotation = -40, BackgroundTransparency = 1, ZIndex = 44, Parent = overlay })
			local halo = Ui.glow(sprite, tierColor, 44)
			halo.Size, halo.AnchorPoint, halo.Position = UDim2.fromScale(1.9, 1.9), Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)
			Ui.icon({ Size = UDim2.fromScale(1, 1), ZIndex = 45, Parent = sprite }, if gift.kind == "cash" then "💵" else "🐚")
			TweenService:Create(sprite, TweenInfo.new(0.75, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = UDim2.fromScale(0.5, 0.26), Size = UDim2.fromScale(0.22, 0.22), Rotation = 0 }):Play()
			task.delay(0.76, function()
				if alive then
					TweenService:Create(sprite, TweenInfo.new(0.9, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Position = UDim2.fromScale(0.5, 0.235), Rotation = 6 }):Play()
				end
			end)
		end
		-- its name is stamped on
		task.delay(0.28, function()
			if not alive then
				return
			end
			local prize = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.84), Size = UDim2.fromScale(0.86, 0.1), Text = gift.text, TextColor3 = tierColor:Lerp(WHITE, 0.2), StrokeThickness = 5, ZIndex = 46, Parent = overlay })
			local stamp = Ui.new("UIScale", { Scale = 2.4, Parent = prize })
			TweenService:Create(stamp, TweenInfo.new(0.2, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Scale = 1 }):Play()
			task.wait(0.2)
			if alive then
				Sfx.play("thud", { volume = 0.5, pitch = 1.3 })
				hit(0.7, 0.25)
				Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.925), Size = UDim2.fromScale(0.86, 0.042), Text = (if gift.where then gift.where .. "  -  " else "") .. "tap to continue", TextColor3 = rgb(230, 235, 245), ZIndex = 46, Parent = overlay })
			end
		end)
	end
	Sfx.play("impact")
	Impact.frames(overlay, {
		color = tierColor,
		count = style.frames,
		center = UDim2.fromScale(0.5, 0.56),
		viewport = vp,
		strength = 0.6 + style.frames * 0.15,
		text = style.word,
		zIndex = 60,
		onSmear = burst,
	})
	burst() -- (in case the frames were cut short)

	-----------------------------------------------------------------------
	-- 5. close on a tap or after a few seconds
	-----------------------------------------------------------------------
	task.wait(0.7)
	skip = false
	hold(4)
	if stopRays then
		stopRays()
	end
	to("zoom", 0.5, 0.22, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	for _, d in overlay:GetChildren() do
		if d:IsA("TextLabel") or d.Name == "Chest" then
			TweenService:Create(d, TweenInfo.new(0.2), if d:IsA("TextLabel") then { TextTransparency = 1 } else { ImageTransparency = 1 }):Play()
		end
	end
	TweenService:Create(overlay, TweenInfo.new(0.25), { BackgroundTransparency = 1 }):Play()
	task.wait(0.25)
	overlay:Destroy()
end

return ChestShow
