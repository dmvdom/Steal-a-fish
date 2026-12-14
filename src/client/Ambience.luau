-- Ambience (lively world chat): cheap client-only moving parts around the home beach.
--   * palms sway and the Shell Square shop signs bob (only near the camera)
--   * spray from the Golden Egg Fountain
--   * seagulls circling over the beach, flapping
--   * red/white buoys bobbing off the pier
--   * now and then a fish jumps or a whale spouts out at sea
-- One Heartbeat loop (throttled), parts built here, nothing on the server. Low graphics: fewer of each.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Look = require(ReplicatedStorage.Shared.Look)

local low = Look.isLowEnd()
local NEAR = 220 -- studs: palms/signs closer than this to the camera move
local SEA_Y = 0.8 -- water surface
local BEACH = Vector3.new(0, 0, 40)

local folder = Instance.new("Folder")
folder.Name = "Ambience"
folder.Parent = workspace

local function part(props: { [string]: any }): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	for k, v in props do
		(p :: any)[k] = v
	end
	p.Parent = props.Parent or folder
	return p
end

---------------------------------------------------------------------------
-- palms + signs
---------------------------------------------------------------------------
type Mover = { inst: Instance, base: CFrame, kind: string, phase: number }
local movers: { Mover } = {}

local function collect()
	local map = workspace:WaitForChild("Map", 60)
	if not map then
		return
	end
	local hub = map:WaitForChild("Hub", 30)
	local decor = hub and hub:WaitForChild("Decor", 30)
	if decor then
		for _, m in decor:GetChildren() do
			if m:IsA("Model") and m.Name:sub(1, 4) == "Palm" then
				table.insert(movers, { inst = m, base = m:GetPivot(), kind = "palm", phase = math.random() * 6 })
			end
		end
	end
	local sq = map:WaitForChild("ShellSquare", 30)
	if sq then
		for _, s in sq:GetChildren() do
			if s:IsA("BasePart") and s.Name == "Sign" then
				table.insert(movers, { inst = s, base = s.CFrame, kind = "sign", phase = math.random() * 6 })
			end
		end
	end
end
task.spawn(collect)

---------------------------------------------------------------------------
-- fountain spray
---------------------------------------------------------------------------
task.spawn(function()
	local map = workspace:WaitForChild("Map", 60)
	local sq = map and map:WaitForChild("ShellSquare", 30)
	local f = sq and sq:WaitForChild("GoldenEggFountain", 30)
	local basin = f and f:FindFirstChild("PlazaFountain")
	if not basin then
		return
	end
	local pos = (basin :: any):IsA("Model") and (basin :: Model):GetPivot().Position or (basin :: BasePart).Position
	local nozzle = part({ Name = "FountainSpray", Transparency = 1, Size = Vector3.new(6, 1, 6), CFrame = CFrame.new(pos + Vector3.new(0, 5, 0)) })
	local e = Instance.new("ParticleEmitter")
	e.Color = ColorSequence.new(Color3.fromRGB(200, 240, 255))
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.3), NumberSequenceKeypoint.new(1, 1) })
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 0.9) })
	e.Lifetime = NumberRange.new(0.9, 1.3)
	e.Speed = NumberRange.new(9, 12)
	e.SpreadAngle = Vector2.new(22, 22)
	e.Acceleration = Vector3.new(0, -26, 0)
	e.Rate = if low then 25 else 60
	e.LightEmission = 0.3
	e.Shape = Enum.ParticleEmitterShape.Disc
	e.Parent = nozzle
end)

---------------------------------------------------------------------------
-- seagulls
---------------------------------------------------------------------------
type Gull = { body: Part, wl: Part, wr: Part, r: number, h: number, speed: number, a: number, c: Vector3 }
local gulls: { Gull } = {}
local WHITE, GREY = Color3.fromRGB(245, 245, 240), Color3.fromRGB(150, 155, 165)
for i = 1, if low then 3 else 6 do
	local body = part({ Name = "Gull", Size = Vector3.new(0.9, 0.8, 2.4), Color = WHITE })
	part({ Name = "Beak", Size = Vector3.new(0.3, 0.3, 0.6), Color = Color3.fromRGB(255, 170, 60), CFrame = body.CFrame * CFrame.new(0, 0, -1.4), Parent = body })
	local wl = part({ Name = "WingL", Size = Vector3.new(2.6, 0.15, 1), Color = GREY, Parent = body })
	local wr = part({ Name = "WingR", Size = Vector3.new(2.6, 0.15, 1), Color = GREY, Parent = body })
	table.insert(gulls, {
		body = body,
		wl = wl,
		wr = wr,
		r = 60 + math.random() * 100,
		h = 40 + math.random() * 25,
		speed = (0.12 + math.random() * 0.1) * (if i % 2 == 0 then 1 else -1),
		a = math.random() * math.pi * 2,
		c = BEACH + Vector3.new(math.random(-60, 60), 0, math.random(-80, 0)),
	})
end

---------------------------------------------------------------------------
-- buoys off the pier
---------------------------------------------------------------------------
type Buoy = { model: Part, pos: Vector3, phase: number }
local buoys: { Buoy } = {}
local BUOY_SPOTS = {
	Vector3.new(-40, SEA_Y, -45), Vector3.new(40, SEA_Y, -45), Vector3.new(-110, SEA_Y, -70),
	Vector3.new(110, SEA_Y, -70), Vector3.new(-190, SEA_Y, -60), Vector3.new(190, SEA_Y, -60),
}
for _, pos in BUOY_SPOTS do
	local b = part({ Name = "Buoy", Shape = Enum.PartType.Cylinder, Size = Vector3.new(3, 2.6, 2.6), Color = Color3.fromRGB(230, 60, 55) })
	part({ Name = "Stripe", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.8, 2.7, 2.7), Color = WHITE, Parent = b })
	local top = part({ Name = "Top", Size = Vector3.new(0.6, 0.6, 0.6), Color = Color3.fromRGB(255, 230, 120), Material = Enum.Material.Neon, Parent = b })
	if not low then
		local l = Instance.new("PointLight")
		l.Color = Color3.fromRGB(255, 220, 140)
		l.Range = 10
		l.Brightness = 1.5
		l.Parent = top
	end
	table.insert(buoys, { model = b, pos = pos, phase = math.random() * 6 })
end

---------------------------------------------------------------------------
-- jumping fish + whale spouts
---------------------------------------------------------------------------
local splashPart = part({ Name = "Splash", Transparency = 1, Size = Vector3.new(3, 0.2, 3) })
local splash = Instance.new("ParticleEmitter")
splash.Color = ColorSequence.new(Color3.fromRGB(225, 245, 255))
splash.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) })
splash.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.6), NumberSequenceKeypoint.new(1, 1.4) })
splash.Lifetime = NumberRange.new(0.6, 1)
splash.Speed = NumberRange.new(8, 14)
splash.SpreadAngle = Vector2.new(25, 25)
splash.Acceleration = Vector3.new(0, -30, 0)
splash.EmissionDirection = Enum.NormalId.Top
splash.Rate = 0
splash.Parent = splashPart

local spout = splash:Clone()
spout.Speed = NumberRange.new(22, 30)
spout.SpreadAngle = Vector2.new(8, 8)
spout.Lifetime = NumberRange.new(1.2, 1.6)
spout.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(1, 2.5) })
spout.Parent = splashPart

local function burst(pos: Vector3, e: ParticleEmitter, n: number)
	splashPart.CFrame = CFrame.new(pos)
	e:Emit(n)
end

local FISH_COLORS = { Color3.fromRGB(255, 150, 60), Color3.fromRGB(90, 200, 230), Color3.fromRGB(250, 210, 80) }
local function jumpFish(at: Vector3, dir: Vector3)
	local fish = part({ Name = "JumpFish", Size = Vector3.new(0.9, 1.1, 2.4), Color = FISH_COLORS[math.random(#FISH_COLORS)] })
	part({ Name = "Tail", Size = Vector3.new(0.3, 1.3, 0.8), Color = fish.Color, Parent = fish })
	local tail = fish:FindFirstChild("Tail") :: Part
	local dist, height, t = 14 + math.random() * 8, 6 + math.random() * 4, 1.1
	burst(at, splash, 14)
	local t0 = os.clock()
	local conn
	conn = RunService.Heartbeat:Connect(function()
		local k = (os.clock() - t0) / t
		if k >= 1 then
			conn:Disconnect()
			fish:Destroy()
			burst(at + dir * dist, splash, 14)
			return
		end
		local p = at + dir * dist * k + Vector3.new(0, 4 * height * k * (1 - k), 0)
		local vel = dir * dist + Vector3.new(0, 4 * height * (1 - 2 * k), 0)
		local cf = CFrame.lookAt(p, p + vel)
		fish.CFrame = cf
		tail.CFrame = cf * CFrame.new(0, 0, 1.5) * CFrame.Angles(0, math.sin(k * 30) * 0.5, 0)
	end)
end

local function whale(at: Vector3)
	local back = part({ Name = "WhaleBack", Shape = Enum.PartType.Ball, Size = Vector3.new(14, 14, 14), Color = Color3.fromRGB(60, 80, 120), CFrame = CFrame.new(at - Vector3.new(0, 7, 0)) })
	task.spawn(function()
		for i = 1, 30 do
			local k = i / 30
			back.CFrame = CFrame.new(at + Vector3.new(0, -9 + math.sin(k * math.pi) * 4.5, 0))
			if i == 12 or i == 18 then
				burst(at + Vector3.new(0, 2, 0), spout, 30)
			end
			task.wait(0.08)
		end
		back:Destroy()
	end)
end

task.spawn(function()
	while true do
		task.wait(if low then 10 + math.random() * 8 else 4 + math.random() * 5)
		local cam = workspace.CurrentCamera
		local cp = cam and cam.CFrame.Position
		-- only from the beach / sea surface, looking out at the home ocean
		if cp and cp.Y > -4 and cp.Z > -700 then
			local look = cam.CFrame.LookVector * Vector3.new(1, 0, 1)
			look = if look.Magnitude > 0.1 then look.Unit else Vector3.new(0, 0, -1)
			local at = cp + look * (70 + math.random() * 120) + cam.CFrame.RightVector * math.random(-60, 60)
			at = Vector3.new(at.X, SEA_Y, math.min(at.Z, -40)) -- never on the sand
			if math.random() < 0.2 then
				whale(at + look * 60)
			else
				local a = math.random() * math.pi * 2
				jumpFish(at, Vector3.new(math.cos(a), 0, math.sin(a)))
			end
		end
	end
end)

---------------------------------------------------------------------------
-- the one loop (30 Hz)
---------------------------------------------------------------------------
local acc = 0
RunService.Heartbeat:Connect(function(dt)
	acc += dt
	if acc < 1 / 30 then
		return
	end
	local step = acc
	acc = 0
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local cp = cam.CFrame.Position
	local t = os.clock()
	local nearBeach = (cp - BEACH).Magnitude < 600

	if not low then
		for _, m in movers do
			if (m.base.Position - cp).Magnitude < NEAR then
				if m.kind == "palm" then
					local s = math.sin(t * 0.9 + m.phase)
					local cf = m.base * CFrame.Angles(math.rad(2.2 * s), 0, math.rad(1.6 * math.sin(t * 0.7 + m.phase)))
					;(m.inst :: Model):PivotTo(cf)
				else
					(m.inst :: BasePart).CFrame = m.base * CFrame.new(0, 0.25 * math.sin(t * 1.6 + m.phase), 0) * CFrame.Angles(0, 0, math.rad(1.5 * math.sin(t * 1.1 + m.phase)))
				end
			end
		end
	end

	for _, g in gulls do
		g.a += g.speed * step
		local p = g.c + Vector3.new(math.cos(g.a) * g.r, g.h + math.sin(t * 0.5 + g.r) * 3, math.sin(g.a) * g.r)
		local fwd = Vector3.new(-math.sin(g.a), 0, math.cos(g.a)) * math.sign(g.speed)
		local cf = CFrame.lookAt(p, p + fwd) * CFrame.Angles(0, 0, -0.25 * math.sign(g.speed))
		g.body.CFrame = cf
		local beak = g.body:FindFirstChild("Beak") :: BasePart
		beak.CFrame = cf * CFrame.new(0, 0, -1.4)
		if nearBeach then
			local flap = math.sin(t * 7 + g.r) * 0.5
			g.wl.CFrame = cf * CFrame.Angles(0, 0, flap) * CFrame.new(-1.6, 0, 0)
			g.wr.CFrame = cf * CFrame.Angles(0, 0, -flap) * CFrame.new(1.6, 0, 0)
		end
	end

	if nearBeach then
		for _, b in buoys do
			local cf = CFrame.new(b.pos + Vector3.new(0, 0.5 + 0.45 * math.sin(t * 1.3 + b.phase), 0))
				* CFrame.Angles(math.rad(7 * math.sin(t * 1.1 + b.phase)), 0, math.rad(7 * math.cos(t * 0.9 + b.phase)))
			local body = cf * CFrame.Angles(0, 0, math.rad(90))
			b.model.CFrame = body
			;(b.model:FindFirstChild("Stripe") :: BasePart).CFrame = body * CFrame.new(0.3, 0, 0)
			;(b.model:FindFirstChild("Top") :: BasePart).CFrame = cf * CFrame.new(0, 1.8, 0)
		end
	end
end)

return {}
