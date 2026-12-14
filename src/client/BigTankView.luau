-- Draws the fish living in every base's Big Tank and makes them swim around inside it.
-- The server publishes each plot's tank fish as JSON in the plot's "TankFish" attribute;
-- everything here is local (so hundreds of swimming fish cost the server nothing).
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local Animator = require(script.Parent.Animator)

local BigTankView = {}

local MAX_SHOWN = 45 -- per tank
local MAX_GLOWS = 6 -- rarity lights per tank (lights stack into a white glare)
local RANGE = 170
-- longest side of a fish in studs by rarity, so gigantic fish really are gigantic
local SIZE = { Common = 4, Uncommon = 4.5, Rare = 5.2, Epic = 6.3, Legendary = 7.8, Mythic = 9.5, Secret = 12 }

local folder = Instance.new("Folder")
folder.Name = "BigTankFish"
folder.Parent = workspace

-- Download the Blender fish meshes up front, so the first time one is shown (tank, menu,
-- hatch screen) it isn't drawn half-loaded.
task.spawn(function()
	local models = ReplicatedStorage:WaitForChild("FishModels", 30)
	if models then
		pcall(function()
			game:GetService("ContentProvider"):PreloadAsync({ models })
		end)
	end
end)

type Swimmer = {
	model: Model,
	half: Vector3, -- half extents (after fitting)
	pos: Vector3, -- position in the water's local space
	look: Vector3,
	target: Vector3,
	speed: number,
	faceOn: boolean,
	phase: number,
}
type Tank = { plot: Model, fish: { [string]: Swimmer }, raw: string? }
local tanks: { [Model]: Tank } = {}
local rng = Random.new()

local function waterOf(plot: Model): BasePart?
	local big = plot:FindFirstChild("BigTank")
	return big and big:FindFirstChild("Water") :: BasePart?
end

local function randomPoint(water: BasePart, half: Vector3, faceOn: boolean): Vector3
	local s = water.Size / 2
	local mx = math.max(0.5, s.X - half.X - 0.5)
	local my = math.max(0.2, s.Y - half.Y - 0.5)
	local mz = math.max(0.2, s.Z - half.Z - 0.5)
	local y = rng:NextNumber(-my, my)
	if faceOn then
		y = rng:NextNumber(-my, my * 0.2) -- crabs, octopuses and jellies stay lower down
	end
	return Vector3.new(rng:NextNumber(-mx, mx), y, rng:NextNumber(-mz, mz))
end

local function clampInside(water: BasePart, half: Vector3, p: Vector3): Vector3
	local s = water.Size / 2
	local mx = math.max(0, s.X - half.X - 0.3)
	local my = math.max(0, s.Y - half.Y - 0.3)
	local mz = math.max(0, s.Z - half.Z - 0.3)
	return Vector3.new(math.clamp(p.X, -mx, mx), math.clamp(p.Y, -my, my), math.clamp(p.Z, -mz, mz))
end

local function makeSwimmer(water: BasePart, name: string, mutation: string): Swimmer?
	local spec = Config.FishByName[name]
	if not spec then
		return nil
	end
	local model = FishBuilder.build(name, mutation)
	local _, size = model:GetBoundingBox()
	local want = (SIZE[spec.rarity] or 3) * math.clamp(spec.scale or 1, 1, 1.8) ^ 0.5
	-- never wider than the tank is deep, so it can turn around
	want = math.min(want, water.Size.Z * 0.75, water.Size.Y * 0.8)
	local biggest = math.max(size.X, size.Y, size.Z)
	if biggest > 0 then
		model:ScaleTo(model:GetScale() * (want / biggest))
	end
	local _, fitted = model:GetBoundingBox()
	local faceOn = model:GetAttribute("FaceOn") == true
	-- the swim path turns the fish, so plan for its length on every axis
	local long = math.max(fitted.X, fitted.Z) / 2
	local half = if faceOn then fitted / 2 else Vector3.new(long, fitted.Y / 2, long)
	local pos = randomPoint(water, half, faceOn)
	local look = Vector3.new(if rng:NextNumber() < 0.5 then -1 else 1, 0, 0)
	model:PivotTo(water.CFrame * CFrame.lookAt(pos, pos + look))
	CollectionService:AddTag(model, "SwimFish")
	model:SetAttribute("SwimSpeed", 3)
	model.Parent = folder
	Animator.register(model)
	return {
		model = model,
		half = half,
		pos = pos,
		look = look,
		target = randomPoint(water, half, faceOn),
		speed = rng:NextNumber(2.2, 3.4) * (if faceOn then 0.5 else 1) * math.clamp(want / 3.5, 0.8, 1.6),
		faceOn = faceOn,
		phase = rng:NextNumber(0, 10),
	}
end

local function sync(t: Tank)
	local raw = t.plot:GetAttribute("TankFish")
	if raw == t.raw then
		return
	end
	local water = waterOf(t.plot)
	if not water then
		return -- not streamed in yet; try again next tick
	end
	t.raw = raw
	local ok, list = pcall(HttpService.JSONDecode, HttpService, raw or "[]")
	if not ok or type(list) ~= "table" then
		list = {}
	end
	local keep = {}
	for i, f in list do
		if i > MAX_SHOWN then
			break
		end
		local key = tostring(f.id) .. ":" .. tostring(f.n) .. ":" .. tostring(f.m)
		keep[key] = true
		if not t.fish[key] then
			local s = makeSwimmer(water, f.n, f.m)
			if s then
				t.fish[key] = s
			end
		end
		-- the list comes richest first: only the top few keep their rarity light and bubbles, so a
		-- tank full of Mythics stays readable instead of blooming into one white glare
		local s = t.fish[key]
		if s then
			local root = s.model.PrimaryPart
			local glow = root and root:FindFirstChild("RarityGlow") :: PointLight?
			local bubbles = root and root:FindFirstChild("RarityBubbles") :: ParticleEmitter?
			if glow then
				glow.Enabled = i <= MAX_GLOWS
			end
			if bubbles then
				bubbles.Enabled = i <= MAX_GLOWS
			end
		end
	end
	for key, s in t.fish do
		if not keep[key] then
			s.model:Destroy()
			t.fish[key] = nil
		end
	end
end

local function watch(plot: Instance)
	if not plot:IsA("Model") or tanks[plot] then
		return
	end
	local t: Tank = { plot = plot, fish = {}, raw = nil }
	tanks[plot] = t
	plot:GetAttributeChangedSignal("TankFish"):Connect(function()
		sync(t)
	end)
	sync(t)
end

task.spawn(function()
	local plots = workspace:WaitForChild("Map"):WaitForChild("Plots")
	plots.ChildAdded:Connect(watch)
	for _, p in plots:GetChildren() do
		watch(p)
	end
	-- catch tanks that streamed in after their attribute was set
	while true do
		task.wait(1)
		for _, t in tanks do
			sync(t)
		end
	end
end)

RunService.RenderStepped:Connect(function(dt)
	dt = math.min(dt, 0.1)
	local now = os.clock()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for _, t in tanks do
		local water = waterOf(t.plot)
		if not water or (water.Position - camPos).Magnitude > RANGE + water.Size.X / 2 then
			continue
		end
		local base = water.CFrame
		for _, s in t.fish do
			local to = s.target - s.pos
			if to.Magnitude < 1.2 then
				s.target = randomPoint(water, s.half, s.faceOn)
				to = s.target - s.pos
			end
			local cf
			if s.faceOn then
				-- front-facing creatures drift around while keeping their face to the glass
				s.pos = clampInside(water, s.half, s.pos + to.Unit * s.speed * dt)
				cf = CFrame.new(s.pos) * CFrame.Angles(0, math.sin(now * 0.8 + s.phase) * 0.35, 0)
			else
				-- turn smoothly toward the target, keeping the fish mostly level
				-- (yaw and pitch steer separately, so a U-turn never tips the fish nose-up)
				local yaw = math.atan2(-s.look.X, -s.look.Z)
				local pitch = math.asin(math.clamp(s.look.Y, -1, 1))
				local flat = Vector2.new(to.X, to.Z).Magnitude
				local wantYaw = math.atan2(-to.X, -to.Z)
				local wantPitch = math.clamp(math.atan2(to.Y, math.max(flat, 0.01)), -0.3, 0.3)
				local dYaw = (wantYaw - yaw + math.pi) % (2 * math.pi) - math.pi
				yaw += math.clamp(dYaw, -1.6 * dt, 1.6 * dt)
				pitch += math.clamp(wantPitch - pitch, -0.6 * dt, 0.6 * dt)
				s.look = (CFrame.Angles(0, yaw, 0) * CFrame.Angles(pitch, 0, 0)).LookVector
				s.pos = clampInside(water, s.half, s.pos + s.look * s.speed * dt)
				cf = CFrame.new(s.pos) * CFrame.Angles(0, yaw, 0) * CFrame.Angles(pitch, 0, 0) * CFrame.new(0, math.sin(now * 1.7 + s.phase) * 0.12, 0)
			end
			s.model:PivotTo(base * cf)
		end
	end
end)

return BigTankView
